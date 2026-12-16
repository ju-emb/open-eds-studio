'''
Created on Dec 15, 2026

@author: jgnoss
'''
from __future__ import annotations
from pathlib import Path
import shutil
import subprocess
from typing import Dict, List, Tuple
import yaml
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox, QDoubleSpinBox, QFileDialog, QFormLayout, QGroupBox,
    QHBoxLayout, QHeaderView, QLabel, QLineEdit, QMessageBox,
    QPushButton, QSpinBox, QSplitter, QTableWidget, QTableWidgetItem,
    QTextEdit, QVBoxLayout, QWidget,
)
from eds_studio.core.eds_model import EdsDocument
from eds_studio.core.product_catalog import ProductCatalog, ProductRecord

class BusConfiguratorWidget(QWidget):
    """Assemble multi-node CANopen networks, wire peer-to-peer PDO links & run dcfgen."""

    def __init__(self, catalog: ProductCatalog, sysconfig: dict, parent=None):
        super().__init__(parent)
        self.catalog = catalog
        self.sysconfig = sysconfig
        self._build_ui()
        self.refresh_catalog_combo()

    def _build_ui(self):
        root = QVBoxLayout(self)

        # Top Section: Master Settings + Add Slave from Catalog
        top_split = QSplitter(Qt.Horizontal)
        root.addWidget(top_split)

        m_group = QGroupBox("1. CANopen Master Settings (master.yml)")
        m_form = QFormLayout(m_group)

        self.spn_master_id = QSpinBox()
        self.spn_master_id.setRange(1, 127)
        self.spn_master_id.setValue(1)

        self.cmb_baud = QComboBox()
        for kbps in (1000, 500, 250, 125, 50):
            self.cmb_baud.addItem(f"{kbps} kbps", kbps)
        self.cmb_baud.setCurrentText("500 kbps")

        self.dbl_hb_mult = QDoubleSpinBox()
        self.dbl_hb_mult.setRange(1.5, 10.0)
        self.dbl_hb_mult.setSingleStep(0.5)
        self.dbl_hb_mult.setValue(3.0)

        self.spn_sync_period = QSpinBox()
        self.spn_sync_period.setRange(0, 10000000)
        self.spn_sync_period.setSingleStep(1000)
        self.spn_sync_period.setValue(0)
        self.spn_sync_period.setSuffix(" µs (0=off)")

        m_form.addRow("Master Node-ID:", self.spn_master_id)
        m_form.addRow("Bus Bitrate:", self.cmb_baud)
        m_form.addRow("Heartbeat Multiplier:", self.dbl_hb_mult)
        m_form.addRow("SYNC Period:", self.spn_sync_period)
        top_split.addWidget(m_group)

        add_group = QGroupBox("2. Add Slave Node to Bus")
        add_form = QFormLayout(add_group)

        cat_row = QHBoxLayout()
        self.cmb_catalog = QComboBox()
        btn_reload_cat = QPushButton("Reload Catalog")
        btn_reload_cat.clicked.connect(self.refresh_catalog_combo)
        cat_row.addWidget(self.cmb_catalog, stretch=1)
        cat_row.addWidget(btn_reload_cat)

        self.spn_node_id = QSpinBox()
        self.spn_node_id.setRange(1, 127)
        self.spn_node_id.setValue(10)

        self.txt_alias = QLineEdit("io_board_10")
        self.spn_slave_hb = QSpinBox()
        self.spn_slave_hb.setRange(0, 60000)
        self.spn_slave_hb.setSingleStep(100)
        self.spn_slave_hb.setValue(1000)
        self.spn_slave_hb.setSuffix(" ms")

        btn_row = QHBoxLayout()
        btn_add_cat = QPushButton("+ Add from Catalog")
        btn_add_cat.setStyleSheet("font-weight: bold;")
        btn_add_cat.clicked.connect(self._on_add_from_catalog)
        btn_add_eds = QPushButton("+ Add .eds File...")
        btn_add_eds.clicked.connect(self._on_add_from_file)
        btn_row.addWidget(btn_add_cat)
        btn_row.addWidget(btn_add_eds)

        add_form.addRow("Catalog Product:", cat_row)
        add_form.addRow("Assigned Node-ID:", self.spn_node_id)
        add_form.addRow("YAML Node Alias:", self.txt_alias)
        add_form.addRow("Heartbeat Producer:", self.spn_slave_hb)
        add_form.addRow("", btn_row)
        top_split.addWidget(add_group)

        # Middle Section: Bus Nodes (Left) + Peer-to-Peer PDO Links (Right)
        mid_split = QSplitter(Qt.Horizontal)
        root.addWidget(mid_split, stretch=2)

        bus_group = QGroupBox("3. Configured CANopen Bus Nodes")
        bus_layout = QVBoxLayout(bus_group)

        self.tbl_nodes = QTableWidget(0, 6)
        self.tbl_nodes.setHorizontalHeaderLabels([
            "Node-ID", "YAML Alias", "Product Name", "Revision", "HB (ms)", "Linked .eds Path"
        ])
        self.tbl_nodes.setSelectionBehavior(QTableWidget.SelectRows)
        self.tbl_nodes.setSelectionMode(QTableWidget.SingleSelection)
        self.tbl_nodes.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.tbl_nodes.horizontalHeader().setSectionResizeMode(5, QHeaderView.Stretch)
        bus_layout.addWidget(self.tbl_nodes)

        node_btns = QHBoxLayout()
        btn_remove_node = QPushButton("Remove Selected Node")
        btn_remove_node.clicked.connect(self._on_remove_node)
        node_btns.addWidget(btn_remove_node)
        node_btns.addStretch()
        bus_layout.addLayout(node_btns)
        mid_split.addWidget(bus_group)

        # Peer-to-Peer PDO Links Box
        link_group = QGroupBox("4. Peer-to-Peer PDO Links (Sender TPDO -> Receiver RPDO)")
        link_layout = QVBoxLayout(link_group)

        link_form = QFormLayout()
        self.cmb_src_tpdo = QComboBox()
        self.cmb_dst_rpdo = QComboBox()
        btn_add_link = QPushButton("+ Link TPDO -> RPDO")
        btn_add_link.setStyleSheet("font-weight: bold;")
        btn_add_link.clicked.connect(self._on_add_pdo_link)
        link_form.addRow("Sender Station (TPDO):", self.cmb_src_tpdo)
        link_form.addRow("Receiver Antenna (RPDO):", self.cmb_dst_rpdo)
        link_form.addRow("", btn_add_link)
        link_layout.addLayout(link_form)

        self.tbl_links = QTableWidget(0, 4)
        self.tbl_links.setHorizontalHeaderLabels(["Sender (TPDO)", "COB-ID", "Receiver (RPDO)", "Mapped Data"])
        self.tbl_links.setSelectionBehavior(QTableWidget.SelectRows)
        self.tbl_links.setSelectionMode(QTableWidget.SingleSelection)
        self.tbl_links.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
        link_layout.addWidget(self.tbl_links)

        link_btns = QHBoxLayout()
        btn_del_link = QPushButton("Remove Link")
        btn_del_link.clicked.connect(self._on_remove_pdo_link)
        link_btns.addWidget(btn_del_link)
        link_btns.addStretch()
        link_layout.addLayout(link_btns)
        mid_split.addWidget(link_group)
        mid_split.setSizes([520, 520])

        # Action Bar + Bottom Console
        action_bar = QHBoxLayout()
        btn_preview = QPushButton("Preview master.yml")
        btn_preview.clicked.connect(self._on_preview_yaml)
        btn_save_yml = QPushButton("Save master.yml...")
        btn_save_yml.clicked.connect(self._on_save_yaml)
        btn_run_dcfgen = QPushButton("Generate master.dcf (dcfgen)...")
        btn_run_dcfgen.setStyleSheet("font-weight: bold;")
        btn_run_dcfgen.clicked.connect(self._on_run_dcfgen)
        action_bar.addStretch()
        action_bar.addWidget(btn_preview)
        action_bar.addWidget(btn_save_yml)
        action_bar.addWidget(btn_run_dcfgen)
        root.addLayout(action_bar)

        out_group = QGroupBox("Generated master.yml Preview & dcfgen Log")
        out_layout = QVBoxLayout(out_group)
        self.txt_output = QTextEdit()
        self.txt_output.setReadOnly(True)
        self.txt_output.setMaximumHeight(150)
        out_layout.addWidget(self.txt_output)
        root.addWidget(out_group, stretch=1)

    def refresh_catalog_combo(self) -> None:
        self.cmb_catalog.clear()
        for rec in self.catalog.list_products():
            label = f"0x{rec.product_code:08X} - {rec.product_name} (rev 0x{rec.revision_number:08X})"
            self.cmb_catalog.addItem(label, rec)

    def _next_free_node_id(self) -> int:
        used = {self.spn_master_id.value()}
        for r in range(self.tbl_nodes.rowCount()):
            used.add(int(self.tbl_nodes.item(r, 0).text()))
        for nid in range(10, 128):
            if nid not in used:
                return nid
        return 2

    def _append_node_row(self, node_id: int, alias: str, prod_name: str, rev_hex: str, hb_ms: int, eds_path: str) -> None:
        for r in range(self.tbl_nodes.rowCount()):
            if int(self.tbl_nodes.item(r, 0).text()) == node_id:
                QMessageBox.warning(self, "Duplicate Node-ID", f"Node-ID {node_id} is already assigned on this bus.")
                return

        row = self.tbl_nodes.rowCount()
        self.tbl_nodes.insertRow(row)
        self.tbl_nodes.setItem(row, 0, QTableWidgetItem(str(node_id)))
        self.tbl_nodes.setItem(row, 1, QTableWidgetItem(alias))
        self.tbl_nodes.setItem(row, 2, QTableWidgetItem(prod_name))
        self.tbl_nodes.setItem(row, 3, QTableWidgetItem(rev_hex))
        self.tbl_nodes.setItem(row, 4, QTableWidgetItem(str(hb_ms)))
        self.tbl_nodes.setItem(row, 5, QTableWidgetItem(eds_path))

        nxt = self._next_free_node_id()
        self.spn_node_id.setValue(nxt)
        self.txt_alias.setText(f"node_{nxt}")
        self._refresh_pdo_link_combos()
        self._on_preview_yaml()

    def _on_add_from_catalog(self) -> None:
        rec: ProductRecord | None = self.cmb_catalog.currentData()
        if not rec:
            QMessageBox.information(self, "Empty Catalog", "Add products to the SQLite catalog first or use 'Add .eds File...'.")
            return
        if not rec.eds_path or not Path(rec.eds_path).exists():
            QMessageBox.warning(self, "Missing .eds File", f"Linked .eds file not found:\n{rec.eds_path}")
            return

        nid = self.spn_node_id.value()
        alias = self.txt_alias.text().strip() or f"node_{nid}"
        self._append_node_row(
            node_id=nid,
            alias=alias,
            prod_name=rec.product_name,
            rev_hex=f"0x{rec.revision_number:08X}",
            hb_ms=self.spn_slave_hb.value(),
            eds_path=rec.eds_path,
        )

    def _on_add_from_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Select Slave .eds File", "", "CANopen EDS (*.eds *.dcf)")
        if not path:
            return
        doc = EdsDocument.load(path)
        nid = self.spn_node_id.value()
        alias = self.txt_alias.text().strip() or f"node_{nid}"
        self._append_node_row(
            node_id=nid,
            alias=alias,
            prod_name=doc.device_info.product_name or Path(path).stem,
            rev_hex=doc.device_info.revision_number or "0x00010000",
            hb_ms=self.spn_slave_hb.value(),
            eds_path=str(Path(path).resolve()),
        )

    def _on_remove_node(self) -> None:
        row = self.tbl_nodes.currentRow()
        if row >= 0:
            removed_alias = self.tbl_nodes.item(row, 1).text()
            self.tbl_nodes.removeRow(row)
            # Remove any PDO links referencing the removed node
            for lr in range(self.tbl_links.rowCount() - 1, -1, -1):
                link_data = self.tbl_links.item(lr, 0).data(Qt.UserRole)
                if link_data and (link_data["src_alias"] == removed_alias or link_data["dst_alias"] == removed_alias):
                    self.tbl_links.removeRow(lr)
            self._refresh_pdo_link_combos()
            self._on_preview_yaml()

    def _resolve_cob_id(self, raw_cob: str, node_id: int) -> int:
        s = raw_cob.strip().upper().replace(" ", "")
        if s.startswith("$NODEID+"):
            return int(s.split("+", 1)[1], 0) + node_id
        return int(s, 0) & 0x1FFFFFFF

    def _describe_pdo_mapping(self, doc: EdsDocument, map_idx: int) -> Tuple[str, List[Dict[str, int]]]:
        map_obj = doc.objects.get(map_idx)
        if not map_obj or 0 not in map_obj.subindices:
            return "Unmapped", []
        count = int(map_obj.subindices[0].default_value, 0)
        labels: List[str] = []
        yaml_map: List[Dict[str, int]] = []
        for slot in range(1, count + 1):
            if slot not in map_obj.subindices:
                continue
            idx, sub, _bits = EdsDocument.decode_pdo_mapping(map_obj.subindices[slot].default_value)
            yaml_map.append({"index": idx, "sub_index": sub})
            obj = doc.objects.get(idx)
            name = obj.parameter_name if obj else f"0x{idx:04X}"
            labels.append(f"0x{idx:04X}:{sub:02X} ({name})")
        return (", ".join(labels) or "Empty"), yaml_map

    def _refresh_pdo_link_combos(self) -> None:
        self.cmb_src_tpdo.clear()
        self.cmb_dst_rpdo.clear()

        for r in range(self.tbl_nodes.rowCount()):
            nid = int(self.tbl_nodes.item(r, 0).text())
            alias = self.tbl_nodes.item(r, 1).text()
            eds_path = self.tbl_nodes.item(r, 5).text()
            try:
                doc = EdsDocument.load(eds_path)
            except Exception:
                continue

            # Populate Sender TPDOs (0x1800..0x1803)
            for num in range(1, 5):
                comm_idx = 0x1800 + num - 1
                map_idx = 0x1A00 + num - 1
                if comm_idx in doc.objects and 1 in doc.objects[comm_idx].subindices:
                    cob_id = self._resolve_cob_id(doc.objects[comm_idx].subindices[1].default_value, nid)
                    desc, _ = self._describe_pdo_mapping(doc, map_idx)
                    label = f"{alias} (Node {nid}) -> TPDO{num} [0x{cob_id:03X}: {desc}]"
                    self.cmb_src_tpdo.addItem(label, {
                        "src_alias": alias, "src_nid": nid, "tpdo_num": num,
                        "cob_id": cob_id, "desc": desc,
                    })

            # Populate Receiver RPDOs (0x1400..0x1403)
            for num in range(1, 5):
                comm_idx = 0x1400 + num - 1
                map_idx = 0x1600 + num - 1
                if comm_idx in doc.objects:
                    desc, yaml_map = self._describe_pdo_mapping(doc, map_idx)
                    label = f"{alias} (Node {nid}) -> RPDO{num} [{desc}]"
                    self.cmb_dst_rpdo.addItem(label, {
                        "dst_alias": alias, "dst_nid": nid, "rpdo_num": num,
                        "desc": desc, "mapping": yaml_map,
                    })

    def _on_add_pdo_link(self) -> None:
        src = self.cmb_src_tpdo.currentData()
        dst = self.cmb_dst_rpdo.currentData()
        if not src or not dst:
            QMessageBox.information(self, "Missing Nodes", "Add both a sender node (with TPDO) and a receiver node (with RPDO) first.")
            return
        if src["src_alias"] == dst["dst_alias"]:
            QMessageBox.warning(self, "Self-Link", "Select two different nodes for a peer-to-peer PDO link.")
            return

        # Prevent duplicate link onto the exact same destination RPDO
        for r in range(self.tbl_links.rowCount()):
            existing = self.tbl_links.item(r, 0).data(Qt.UserRole)
            if existing["dst_alias"] == dst["dst_alias"] and existing["rpdo_num"] == dst["rpdo_num"]:
                QMessageBox.warning(
                    self, "RPDO Already Linked",
                    f"{dst['dst_alias']} RPDO{dst['rpdo_num']} is already tuned to a sender.",
                )
                return

        link_info = {
            "src_alias": src["src_alias"],
            "src_nid": src["src_nid"],
            "tpdo_num": src["tpdo_num"],
            "cob_id": src["cob_id"],
            "dst_alias": dst["dst_alias"],
            "dst_nid": dst["dst_nid"],
            "rpdo_num": dst["rpdo_num"],
            "mapping": dst["mapping"],
        }

        row = self.tbl_links.rowCount()
        self.tbl_links.insertRow(row)
        item_src = QTableWidgetItem(f"{src['src_alias']} TPDO{src['tpdo_num']}")
        item_src.setData(Qt.UserRole, link_info)
        self.tbl_links.setItem(row, 0, item_src)
        self.tbl_links.setItem(row, 1, QTableWidgetItem(f"0x{src['cob_id']:03X}"))
        self.tbl_links.setItem(row, 2, QTableWidgetItem(f"{dst['dst_alias']} RPDO{dst['rpdo_num']}"))
        self.tbl_links.setItem(row, 3, QTableWidgetItem(f"{src['desc']} -> {dst['desc']}"))
        self._on_preview_yaml()

    def _on_remove_pdo_link(self) -> None:
        row = self.tbl_links.currentRow()
        if row >= 0:
            self.tbl_links.removeRow(row)
            self._on_preview_yaml()

    def build_master_dict(self, yaml_dir: Path | None = None) -> Dict[str, object]:
        data: Dict[str, object] = {
            "master": {
                "node_id": self.spn_master_id.value(),
                "baudrate": int(self.cmb_baud.currentData()),
                "vendor_id": 0x00000000,
                "product_code": 0x00000000,
                "revision_number": 0x00010000,
                "serial_number": 0x00000001,
                "heartbeat_multiplier": float(self.dbl_hb_mult.value()),
                "sync_period": self.spn_sync_period.value(),
            }
        }

        # Group peer-to-peer RPDO overrides by destination node alias
        rpdo_overrides: Dict[str, Dict[int, dict]] = {}
        for r in range(self.tbl_links.rowCount()):
            lnk = self.tbl_links.item(r, 0).data(Qt.UserRole)
            rpdo_cfg: Dict[str, object] = {
                "enabled": True,
                "cob_id": lnk["cob_id"],
                "transmission": 254,
            }
            if lnk["mapping"]:
                rpdo_cfg["mapping"] = lnk["mapping"]
            rpdo_overrides.setdefault(lnk["dst_alias"], {})[lnk["rpdo_num"]] = rpdo_cfg

        for r in range(self.tbl_nodes.rowCount()):
            nid = int(self.tbl_nodes.item(r, 0).text())
            alias = self.tbl_nodes.item(r, 1).text().strip() or f"node_{nid}"
            rev_val = int(self.tbl_nodes.item(r, 3).text(), 0)
            hb_val = int(self.tbl_nodes.item(r, 4).text(), 0)
            raw_eds = Path(self.tbl_nodes.item(r, 5).text())

            if yaml_dir:
                try:
                    dcf_ref = str(raw_eds.relative_to(yaml_dir))
                except ValueError:
                    dcf_ref = str(raw_eds)
            else:
                dcf_ref = str(raw_eds)

            node_entry: Dict[str, object] = {
                "dcf": dcf_ref,
                "node_id": nid,
                "revision_number": rev_val,
                "serial_number": 0x00000001,
            }
            if hb_val > 0:
                node_entry["options"] = {"heartbeat_producer": hb_val}
            if alias in rpdo_overrides:
                node_entry["rpdo"] = rpdo_overrides[alias]
            data[alias] = node_entry

        return data

    def _render_yaml(self, yaml_dir: Path | None = None) -> str:
        return yaml.safe_dump(self.build_master_dict(yaml_dir), sort_keys=False)

    def _on_preview_yaml(self) -> None:
        self.txt_output.setPlainText(self._render_yaml())

    def _on_save_yaml(self) -> Path | None:
        path, _ = QFileDialog.getSaveFileName(self, "Save master.yml", "master.yml", "YAML File (*.yml *.yaml)")
        if not path:
            return None
        p = Path(path).resolve()
        text = self._render_yaml(yaml_dir=p.parent)
        p.write_text(text, encoding="utf-8")
        self.txt_output.setPlainText(f"# Saved to {p}\n\n{text}")
        return p

    def _find_dcfgen(self) -> str | None:
        custom = self.sysconfig.get("tools", {}).get("dcfgen_path", "").strip()
        if custom and Path(custom).is_file():
            return custom
        return shutil.which("dcfgen")

    def _on_run_dcfgen(self) -> None:
        dcfgen_bin = self._find_dcfgen()
        if not dcfgen_bin:
            QMessageBox.warning(
                self,
                "dcfgen Not Found",
                "Lely 'dcfgen' was not found on PATH.\n"
                "Launch Open EDS Studio from your lelyco_venv shell or set 'tools.dcfgen_path' in config.yaml.",
            )
            return

        if self.tbl_nodes.rowCount() == 0:
            QMessageBox.information(self, "No Slave Nodes", "Add at least one slave node before generating master.dcf.")
            return

        yml_path = self._on_save_yaml()
        if not yml_path:
            return

        proc = subprocess.run(
            [dcfgen_bin, "-r", yml_path.name],
            cwd=str(yml_path.parent),
            capture_output=True,
            text=True,
        )
        out = (proc.stdout + "\n" + proc.stderr).strip()
        if proc.returncode == 0:
            self.txt_output.setPlainText(
                f"[OK] dcfgen -r {yml_path.name} succeeded in {yml_path.parent}\n"
                f"Generated master.dcf + node .bin files!\n\n{out}"
            )
            QMessageBox.information(
                self,
                "master.dcf Generated",
                f"Successfully generated master.dcf in:\n{yml_path.parent}",
            )
        else:
            self.txt_output.setPlainText(f"[ERROR] dcfgen failed:\n{out}")
            QMessageBox.critical(self, "dcfgen Failed", f"dcfgen returned an error:\n{out}")
