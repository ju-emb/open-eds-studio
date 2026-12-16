'''
Created on Dec 16, 2026

@author: jgnoss
'''
from __future__ import annotations
from dataclasses import dataclass, field
import json
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional
import yaml
from eds_studio.core.eds_model import EdsDocument

@dataclass
class PdoPort:
    """Represents a single TPDO (output) or RPDO (input) pin on a node symbol."""
    direction: Literal["TPDO", "RPDO"]
    pdo_num: int                 # 1..4
    cob_id: int                  # Resolved 11-bit COB-ID for this node_id
    bit_length: int              # Total mapped payload bits (0..64)
    signal_summary: str          # e.g. "Digital Inputs 1..8 (8b)"
    yaml_mapping: List[Dict[str, int]] = field(default_factory=list)

@dataclass
class SchematicNode:
    """Represents a physical CANopen device placed on the schematic canvas."""
    node_id: int
    alias: str
    eds_path: str
    product_name: str
    profile_label: str           # e.g. "CiA 401", "CiA 402", "CiA 301"
    revision_number: int = 0x00010000
    serial_number: int = 0x00000001
    heartbeat_ms: int = 1000
    x: float = 0.0
    y: float = 0.0
    capabilities: List[str] = field(default_factory=list)   # e.g. ["[DI]", "[DO]", "[NVM]"]
    tpdo_pins: List[PdoPort] = field(default_factory=list)
    rpdo_pins: List[PdoPort] = field(default_factory=list)

    @classmethod
    def from_eds(
        cls,
        eds_path: str | Path,
        node_id: int,
        alias: Optional[str] = None,
        x: float = 0.0,
        y: float = 0.0,
        heartbeat_ms: int = 1000,
    ) -> "SchematicNode":
        p = Path(eds_path).resolve()
        doc = EdsDocument.load(p)
        di = doc.device_info

        # Detect CiA profile & hardware capability badges from Object Dictionary
        dev_type_raw = doc.objects[0x1000].default_value if 0x1000 in doc.objects else "0"
        dev_type = int(dev_type_raw, 0) & 0xFFFF
        if dev_type == 0x0192:
            prof = "CiA 402"
        elif dev_type == 0x0191:
            prof = "CiA 401"
        else:
            prof = "CiA 301"

        caps: List[str] = []
        if 0x6000 in doc.objects or 0x60FD in doc.objects:
            caps.append("[DI]")
        if 0x6200 in doc.objects or 0x60FE in doc.objects:
            caps.append("[DO]")
        if 0x6401 in doc.objects:
            caps.append("[AI]")
        if 0x6411 in doc.objects:
            caps.append("[AO]")
        if 0x6040 in doc.objects:
            caps.append("[MTR]")
        if 0x1010 in doc.objects:
            caps.append("[NVM]")
        if any(0x2000 <= idx <= 0x5FFF for idx in doc.objects):
            caps.append("[CFG]")

        rev_str = di.revision_number
        if 0x1018 in doc.objects and 3 in doc.objects[0x1018].subindices:
            rev_str = doc.objects[0x1018].subindices[3].default_value or rev_str

        node = cls(
            node_id=node_id,
            alias=alias or f"node_{node_id}",
            eds_path=str(p),
            product_name=di.product_name or p.stem,
            profile_label=prof,
            revision_number=int(rev_str, 0),
            heartbeat_ms=heartbeat_ms,
            x=x,
            y=y,
            capabilities=caps,
        )
        node.extract_ports(doc)
        return node

    def extract_ports(self, doc: EdsDocument) -> None:
        self.tpdo_pins.clear()
        self.rpdo_pins.clear()

        for num in range(1, 5):
            # TPDO (0x1800+ / 0x1A00+)
            t_comm = 0x1800 + num - 1
            t_map = 0x1A00 + num - 1
            if t_comm in doc.objects and 1 in doc.objects[t_comm].subindices:
                cob = _resolve_cob_id(doc.objects[t_comm].subindices[1].default_value, self.node_id)
                bits, summary, ymap = _summarize_mapping(doc, t_map)
                self.tpdo_pins.append(PdoPort("TPDO", num, cob, bits, summary, ymap))

            # RPDO (0x1400+ / 0x1600+)
            r_comm = 0x1400 + num - 1
            r_map = 0x1600 + num - 1
            if r_comm in doc.objects and 1 in doc.objects[r_comm].subindices:
                cob = _resolve_cob_id(doc.objects[r_comm].subindices[1].default_value, self.node_id)
                bits, summary, ymap = _summarize_mapping(doc, r_map)
                self.rpdo_pins.append(PdoPort("RPDO", num, cob, bits, summary, ymap))

@dataclass
class PdoWire:
    """Directed peer-to-peer connection from a Sender TPDO pin to a Receiver RPDO pin."""
    src_alias: str
    src_tpdo: int
    dst_alias: str
    dst_rpdo: int

@dataclass
class BusProject:
    """Complete schematic topology for a CANopen network (.canproj) -> master.yml."""
    master_node_id: int = 1
    baudrate: int = 500
    heartbeat_multiplier: float = 3.0
    sync_period: int = 0
    nodes: Dict[str, SchematicNode] = field(default_factory=dict)
    wires: List[PdoWire] = field(default_factory=list)

    def add_node(self, node: SchematicNode) -> None:
        if any(n.node_id == node.node_id for n in self.nodes.values()):
            raise ValueError(f"Node-ID {node.node_id} is already assigned on the bus.")
        if node.alias in self.nodes:
            raise ValueError(f"Alias '{node.alias}' is already in use.")
        self.nodes[node.alias] = node

    def remove_node(self, alias: str) -> None:
        self.nodes.pop(alias, None)
        self.wires = [w for w in self.wires if w.src_alias != alias and w.dst_alias != alias]

    def connect_pdo(self, src_alias: str, src_tpdo: int, dst_alias: str, dst_rpdo: int) -> PdoWire:
        if src_alias == dst_alias:
            raise ValueError("Cannot wire a node's TPDO directly to its own RPDO.")
        if src_alias not in self.nodes or dst_alias not in self.nodes:
            raise ValueError("Both source and destination nodes must exist on the bus.")

        # Replace any existing wire feeding the same destination RPDO antenna
        self.wires = [
            w for w in self.wires
            if not (w.dst_alias == dst_alias and w.dst_rpdo == dst_rpdo)
        ]
        wire = PdoWire(src_alias, src_tpdo, dst_alias, dst_rpdo)
        self.wires.append(wire)
        return wire

    def disconnect_pdo(self, dst_alias: str, dst_rpdo: int) -> None:
        self.wires = [
            w for w in self.wires
            if not (w.dst_alias == dst_alias and w.dst_rpdo == dst_rpdo)
        ]

    def to_master_dict(self, yaml_dir: Optional[Path] = None) -> Dict[str, Any]:
        data: Dict[str, Any] = {
            "master": {
                "node_id": self.master_node_id,
                "baudrate": self.baudrate,
                "vendor_id": 0x00000000,
                "product_code": 0x00000000,
                "revision_number": 0x00010000,
                "serial_number": 0x00000001,
                "heartbeat_multiplier": float(self.heartbeat_multiplier),
                "sync_period": self.sync_period,
            }
        }

        rpdo_overrides: Dict[str, Dict[int, dict]] = {}
        for w in self.wires:
            src_node = self.nodes.get(w.src_alias)
            dst_node = self.nodes.get(w.dst_alias)
            if not src_node or not dst_node:
                continue
            src_port = next((p for p in src_node.tpdo_pins if p.pdo_num == w.src_tpdo), None)
            dst_port = next((p for p in dst_node.rpdo_pins if p.pdo_num == w.dst_rpdo), None)
            if not src_port or not dst_port:
                continue

            cfg: Dict[str, Any] = {
                "enabled": True,
                "cob_id": src_port.cob_id,
                "transmission": 254,
            }
            if dst_port.yaml_mapping:
                cfg["mapping"] = dst_port.yaml_mapping
            rpdo_overrides.setdefault(dst_node.alias, {})[dst_port.pdo_num] = cfg

        for alias, node in sorted(self.nodes.items(), key=lambda kv: kv[1].node_id):
            raw_eds = Path(node.eds_path)
            if yaml_dir:
                try:
                    dcf_ref = str(raw_eds.relative_to(yaml_dir))
                except ValueError:
                    dcf_ref = str(raw_eds)
            else:
                dcf_ref = str(raw_eds)

            entry: Dict[str, Any] = {
                "dcf": dcf_ref,
                "node_id": node.node_id,
                "revision_number": node.revision_number,
                "serial_number": node.serial_number,
            }
            if node.heartbeat_ms > 0:
                entry["options"] = {"heartbeat_producer": node.heartbeat_ms}
            if alias in rpdo_overrides:
                entry["rpdo"] = rpdo_overrides[alias]
            data[alias] = entry

        return data

    def to_master_yaml(self, yaml_dir: Optional[Path] = None) -> str:
        return yaml.safe_dump(self.to_master_dict(yaml_dir), sort_keys=False)

    def save_project(self, path: str | Path) -> None:
        p = Path(path).resolve()
        payload = {
            "master_node_id": self.master_node_id,
            "baudrate": self.baudrate,
            "heartbeat_multiplier": self.heartbeat_multiplier,
            "sync_period": self.sync_period,
            "nodes": [
                {
                    "node_id": n.node_id,
                    "alias": n.alias,
                    "eds_path": n.eds_path,
                    "heartbeat_ms": n.heartbeat_ms,
                    "x": n.x,
                    "y": n.y,
                }
                for n in self.nodes.values()
            ],
            "wires": [
                {
                    "src_alias": w.src_alias,
                    "src_tpdo": w.src_tpdo,
                    "dst_alias": w.dst_alias,
                    "dst_rpdo": w.dst_rpdo,
                }
                for w in self.wires
            ],
        }
        p.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    @classmethod
    def load_project(cls, path: str | Path) -> "BusProject":
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        proj = cls(
            master_node_id=int(raw.get("master_node_id", 1)),
            baudrate=int(raw.get("baudrate", 500)),
            heartbeat_multiplier=float(raw.get("heartbeat_multiplier", 3.0)),
            sync_period=int(raw.get("sync_period", 0)),
        )
        for nd in raw.get("nodes", []):
            node = SchematicNode.from_eds(
                eds_path=nd["eds_path"],
                node_id=int(nd["node_id"]),
                alias=nd["alias"],
                x=float(nd.get("x", 0.0)),
                y=float(nd.get("y", 0.0)),
                heartbeat_ms=int(nd.get("heartbeat_ms", 1000)),
            )
            proj.add_node(node)
        for wd in raw.get("wires", []):
            proj.connect_pdo(
                wd["src_alias"],
                int(wd["src_tpdo"]),
                wd["dst_alias"],
                int(wd["dst_rpdo"]),
            )
        return proj


def _resolve_cob_id(raw_cob: str, node_id: int) -> int:
    s = raw_cob.strip().upper().replace(" ", "")
    if s.startswith("$NODEID+"):
        return int(s.split("+", 1)[1], 0) + node_id
    return int(s, 0) & 0x1FFFFFFF


def _summarize_mapping(doc: EdsDocument, map_idx: int) -> tuple[int, str, List[Dict[str, int]]]:
    map_obj = doc.objects.get(map_idx)
    if not map_obj or 0 not in map_obj.subindices:
        return 0, "Unmapped", []
    count = int(map_obj.subindices[0].default_value, 0)
    total_bits = 0
    parts: List[str] = []
    ymap: List[Dict[str, int]] = []
    for slot in range(1, count + 1):
        if slot not in map_obj.subindices:
            continue
        idx, sub, bits = EdsDocument.decode_pdo_mapping(map_obj.subindices[slot].default_value)
        total_bits += bits
        ymap.append({"index": idx, "sub_index": sub})
        obj = doc.objects.get(idx)
        label = obj.parameter_name if obj else f"0x{idx:04X}"
        parts.append(f"{label} ({bits}b)")
    return total_bits, (", ".join(parts) or "Empty"), ymap
