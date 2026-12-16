'''
Created on Dec 16, 2026

@author: jgnoss
'''
from __future__ import annotations
from typing import Any, List
from eds_studio.core.eds_model import CanObject, EdsDocument, SubObject
from eds_studio.plugins.contracts import FunctionalBlockPlugin, TemplateParam

class DigitalInputsBlock(FunctionalBlockPlugin):
    @property
    def plugin_id(self) -> str:
        return "builtin_dig_in"

    @property
    def title(self) -> str:
        return "Digital Inputs"

    @property
    def icon_badge(self) -> str:
        return "[DI]"

    @property
    def sort_order(self) -> int:
        return 10

    @property
    def description(self) -> str:
        return "Adds CiA 401 (0x6000 / TPDO1) or CiA 402 (0x60FD / TPDO2) digital inputs."

    def parameters(self) -> List[TemplateParam]:
        return [
            TemplateParam("channels", "Channel Count:", "int", 4, 1, 64),
            TemplateParam("polarity", "Include Polarity Inversion (0x6002)", "bool", True),
        ]

    def summary(self, config: dict[str, Any]) -> str:
        return f"{config.get('channels', 4)} channels"

    def apply_to_document(self, doc: EdsDocument, config: dict[str, Any], context: dict[str, Any]) -> None:
        if context.get("has_402"):
            doc.add_object(CanObject(0x1801, "TPDO2 Communication Parameter", 0x09, subindices={
                0: SubObject(0, "Highest Sub-index Supported", 0x0005, "const", "5"),
                1: SubObject(1, "COB-ID Used by TPDO", 0x0007, "rw", "$NODEID+0x280"),
                2: SubObject(2, "Transmission Type", 0x0005, "rw", "254"),
                3: SubObject(3, "Inhibit Time", 0x0006, "rw", "100"),
                5: SubObject(5, "Event Timer", 0x0006, "rw", "0"),
            }))
            doc.add_object(CanObject(0x1A01, "TPDO2 Mapping Parameter", 0x09, subindices={
                0: SubObject(0, "Number of Mapped Application Objects", 0x0005, "rw", "1"),
                1: SubObject(1, "Mapped Drive Digital Inputs", 0x0007, "rw", EdsDocument.encode_pdo_mapping(0x60FD, 0, 32)),
            }))
            doc.add_object(CanObject(0x60FD, "Digital Inputs (Drive)", 0x07, 0x0007, "ro", "0", True))
            return

        n_in = int(config.get("channels", 4))
        n_bytes = (n_in + 7) // 8
        doc.add_object(CanObject(0x1800, "TPDO1 Communication Parameter", 0x09, subindices={
            0: SubObject(0, "Highest Sub-index Supported", 0x0005, "const", "5"),
            1: SubObject(1, "COB-ID Used by TPDO", 0x0007, "rw", "$NODEID+0x180"),
            2: SubObject(2, "Transmission Type", 0x0005, "rw", "254"),
            3: SubObject(3, "Inhibit Time", 0x0006, "rw", "100"),
            5: SubObject(5, "Event Timer", 0x0006, "rw", "0"),
        }))
        tmap = {0: SubObject(0, "Number of Mapped Application Objects", 0x0005, "rw", str(n_bytes))}
        ins = {0: SubObject(0, "Highest Sub-index Supported", 0x0005, "const", str(n_bytes))}
        pol = {0: SubObject(0, "Highest Sub-index Supported", 0x0005, "const", str(n_bytes))}
        for b in range(1, n_bytes + 1):
            ins[b] = SubObject(b, f"Digital Inputs Byte {b}", 0x0005, "ro", "0", True)
            pol[b] = SubObject(b, f"Polarity Inputs Byte {b}", 0x0005, "rw", "0", False)
            tmap[b] = SubObject(b, f"Mapped Input Byte {b}", 0x0007, "rw", EdsDocument.encode_pdo_mapping(0x6000, b, 8))
        doc.add_object(CanObject(0x1A00, "TPDO1 Mapping Parameter", 0x09, subindices=tmap))
        doc.add_object(CanObject(0x6000, "Read Digital Input 8-Bit", 0x08, subindices=ins))
        if config.get("polarity", True):
            doc.add_object(CanObject(0x6002, "Polarity Input 8-Bit", 0x08, subindices=pol))


class DigitalOutputsBlock(FunctionalBlockPlugin):
    @property
    def plugin_id(self) -> str:
        return "builtin_dig_out"

    @property
    def title(self) -> str:
        return "Digital Outputs"

    @property
    def icon_badge(self) -> str:
        return "[DO]"

    @property
    def sort_order(self) -> int:
        return 11

    @property
    def description(self) -> str:
        return "Adds CiA 401 (0x6200 / RPDO1) or CiA 402 (0x60FE / RPDO2) digital outputs."

    def parameters(self) -> List[TemplateParam]:
        return [
            TemplateParam("channels", "Channel Count:", "int", 4, 1, 64),
            TemplateParam("polarity", "Include Polarity Inversion (0x6202)", "bool", True),
        ]

    def summary(self, config: dict[str, Any]) -> str:
        return f"{config.get('channels', 4)} channels"

    def apply_to_document(self, doc: EdsDocument, config: dict[str, Any], context: dict[str, Any]) -> None:
        if context.get("has_402"):
            doc.add_object(CanObject(0x1401, "RPDO2 Communication Parameter", 0x09, subindices={
                0: SubObject(0, "Highest Sub-index Supported", 0x0005, "const", "2"),
                1: SubObject(1, "COB-ID Used by RPDO", 0x0007, "rw", "$NODEID+0x300"),
                2: SubObject(2, "Transmission Type", 0x0005, "rw", "254"),
            }))
            doc.add_object(CanObject(0x1601, "RPDO2 Mapping Parameter", 0x09, subindices={
                0: SubObject(0, "Number of Mapped Application Objects", 0x0005, "rw", "1"),
                1: SubObject(1, "Mapped Drive Physical Outputs", 0x0007, "rw", EdsDocument.encode_pdo_mapping(0x60FE, 1, 32)),
            }))
            doc.add_object(CanObject(0x60FE, "Digital Outputs (Drive)", 0x08, subindices={
                0: SubObject(0, "Highest Sub-index Supported", 0x0005, "const", "2"),
                1: SubObject(1, "Physical Outputs", 0x0007, "rww", "0", True),
                2: SubObject(2, "Bit Mask", 0x0007, "rw", "0xFFFFFFFF", False),
            }))
            return

        n_out = int(config.get("channels", 4))
        n_bytes = (n_out + 7) // 8
        doc.add_object(CanObject(0x1400, "RPDO1 Communication Parameter", 0x09, subindices={
            0: SubObject(0, "Highest Sub-index Supported", 0x0005, "const", "2"),
            1: SubObject(1, "COB-ID Used by RPDO", 0x0007, "rw", "$NODEID+0x200"),
            2: SubObject(2, "Transmission Type", 0x0005, "rw", "254"),
        }))
        rmap = {0: SubObject(0, "Number of Mapped Application Objects", 0x0005, "rw", str(n_bytes))}
        outs = {0: SubObject(0, "Highest Sub-index Supported", 0x0005, "const", str(n_bytes))}
        pol = {0: SubObject(0, "Highest Sub-index Supported", 0x0005, "const", str(n_bytes))}
        for b in range(1, n_bytes + 1):
            outs[b] = SubObject(b, f"Digital Outputs Byte {b}", 0x0005, "rww", "0", True)
            pol[b] = SubObject(b, f"Polarity Outputs Byte {b}", 0x0005, "rw", "0", False)
            rmap[b] = SubObject(b, f"Mapped Output Byte {b}", 0x0007, "rw", EdsDocument.encode_pdo_mapping(0x6200, b, 8))
        doc.add_object(CanObject(0x1600, "RPDO1 Mapping Parameter", 0x09, subindices=rmap))
        doc.add_object(CanObject(0x6200, "Write Digital Output 8-Bit", 0x08, subindices=outs))
        if config.get("polarity", True):
            doc.add_object(CanObject(0x6202, "Change Polarity Output 8-Bit", 0x08, subindices=pol))


class AnalogInputsBlock(FunctionalBlockPlugin):
    @property
    def plugin_id(self) -> str:
        return "builtin_ana_in"

    @property
    def title(self) -> str:
        return "Analog Inputs 16-Bit (CiA 401)"

    @property
    def icon_badge(self) -> str:
        return "[AI]"

    @property
    def sort_order(self) -> int:
        return 20

    @property
    def description(self) -> str:
        return "Adds 0x6401 16-bit analog inputs + TPDO2 broadcast."

    def parameters(self) -> List[TemplateParam]:
        return [
            TemplateParam("channels", "16-Bit Channels (1..4):", "int", 2, 1, 4),
            TemplateParam("event_timer_ms", "Broadcast Timer:", "int", 100, 0, 65535, " ms"),
        ]

    def summary(self, config: dict[str, Any]) -> str:
        return f"{config.get('channels', 2)} channels"

    def apply_to_document(self, doc: EdsDocument, config: dict[str, Any], context: dict[str, Any]) -> None:
        ch = min(int(config.get("channels", 2)), 4)
        ev = int(config.get("event_timer_ms", 100))
        doc.add_object(CanObject(0x1801, "TPDO2 Communication Parameter", 0x09, subindices={
            0: SubObject(0, "Highest Sub-index Supported", 0x0005, "const", "5"),
            1: SubObject(1, "COB-ID Used by TPDO", 0x0007, "rw", "$NODEID+0x280"),
            2: SubObject(2, "Transmission Type", 0x0005, "rw", "254"),
            3: SubObject(3, "Inhibit Time", 0x0006, "rw", "100"),
            5: SubObject(5, "Event Timer", 0x0006, "rw", str(ev)),
        }))
        tmap = {0: SubObject(0, "Number of Mapped Application Objects", 0x0005, "rw", str(ch))}
        ains = {0: SubObject(0, "Highest Sub-index Supported", 0x0005, "const", str(ch))}
        for i in range(1, ch + 1):
            ains[i] = SubObject(i, f"Analog Input {i}", 0x0003, "ro", "0", True)
            tmap[i] = SubObject(i, f"Mapped Analog Input {i}", 0x0007, "rw", EdsDocument.encode_pdo_mapping(0x6401, i, 16))
        doc.add_object(CanObject(0x1A01, "TPDO2 Mapping Parameter", 0x09, subindices=tmap))
        doc.add_object(CanObject(0x6401, "Read Analog Input 16-Bit", 0x08, subindices=ains))


class AnalogOutputsBlock(FunctionalBlockPlugin):
    @property
    def plugin_id(self) -> str:
        return "builtin_ana_out"

    @property
    def title(self) -> str:
        return "Analog Outputs 16-Bit (CiA 401)"

    @property
    def icon_badge(self) -> str:
        return "[AO]"

    @property
    def sort_order(self) -> int:
        return 21

    @property
    def description(self) -> str:
        return "Adds 0x6411 16-bit analog outputs + RPDO2 listener."

    def parameters(self) -> List[TemplateParam]:
        return [
            TemplateParam("channels", "16-Bit Channels (1..4):", "int", 2, 1, 4),
        ]

    def summary(self, config: dict[str, Any]) -> str:
        return f"{config.get('channels', 2)} channels"

    def apply_to_document(self, doc: EdsDocument, config: dict[str, Any], context: dict[str, Any]) -> None:
        ch = min(int(config.get("channels", 2)), 4)
        doc.add_object(CanObject(0x1401, "RPDO2 Communication Parameter", 0x09, subindices={
            0: SubObject(0, "Highest Sub-index Supported", 0x0005, "const", "2"),
            1: SubObject(1, "COB-ID Used by RPDO", 0x0007, "rw", "$NODEID+0x300"),
            2: SubObject(2, "Transmission Type", 0x0005, "rw", "254"),
        }))
        rmap = {0: SubObject(0, "Number of Mapped Application Objects", 0x0005, "rw", str(ch))}
        aouts = {0: SubObject(0, "Highest Sub-index Supported", 0x0005, "const", str(ch))}
        for i in range(1, ch + 1):
            aouts[i] = SubObject(i, f"Analog Output {i}", 0x0003, "rww", "0", True)
            rmap[i] = SubObject(i, f"Mapped Analog Output {i}", 0x0007, "rw", EdsDocument.encode_pdo_mapping(0x6411, i, 16))
        doc.add_object(CanObject(0x1601, "RPDO2 Mapping Parameter", 0x09, subindices=rmap))
        doc.add_object(CanObject(0x6411, "Write Analog Output 16-Bit", 0x08, subindices=aouts))

