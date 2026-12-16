'''
Created on Dec 16, 2026

@author: jgnoss
'''
from __future__ import annotations
from typing import Any, List
from eds_studio.core.eds_model import CanObject, EdsDocument, SubObject
from eds_studio.plugins.contracts import FunctionalBlockPlugin, TemplateParam
from eds_studio.plugins.templates.cia402 import create_cia402_drive


class Cia402AxisBlock(FunctionalBlockPlugin):
    @property
    def plugin_id(self) -> str:
        return "builtin_cia402_axis"

    @property
    def title(self) -> str:
        return "Servo / Motion Axis (CiA 402)"

    @property
    def icon_badge(self) -> str:
        return "[MTR]"

    @property
    def singleton(self) -> bool:
        return True

    @property
    def sort_order(self) -> int:
        return 30

    @property
    def description(self) -> str:
        return "Adds 0x6040/0x6041 state machine, 0x6060 mode, 0x607A/0x6064 pos + RPDO1/TPDO1."

    def parameters(self) -> List[TemplateParam]:
        return [
            TemplateParam("default_mode", "Default Operation Mode:", "choice", 1, choices=[
                ("1 - Profile Position Mode (PP)", 1),
                ("3 - Profile Velocity Mode (PV)", 3),
                ("6 - Homing Mode (HM)", 6),
                ("8 - Cyclic Synchronous Position (CSP)", 8),
            ]),
            TemplateParam("include_mfg_2000", "Include 0x2000 Axis Tuning Block", "bool", True),
        ]

    def summary(self, config: dict[str, Any]) -> str:
        return f"Mode {config.get('default_mode', 1)}"

    def apply_to_document(self, doc: EdsDocument, config: dict[str, Any], context: dict[str, Any]) -> None:
        inc_mfg = bool(config.get("include_mfg_2000", True))
        drive_doc = create_cia402_drive(
            product_name=context.get("product_name", "Servo Drive"),
            default_mode=int(config.get("default_mode", 1)),
            heartbeat_ms=int(context.get("heartbeat_ms", 1000)),
            include_servo2can_mfg=inc_mfg,
        )
        for idx, obj in drive_doc.objects.items():
            if idx not in (0x1010, 0x1011):
                doc.add_object(obj)
        if inc_mfg and context.get("next_mfg_index", 0x2000) == 0x2000:
            context["next_mfg_index"] = 0x2001


class EepromSaveBlock(FunctionalBlockPlugin):
    @property
    def plugin_id(self) -> str:
        return "builtin_eeprom_save"

    @property
    def title(self) -> str:
        return "EEPROM Save / Restore (0x1010)"

    @property
    def icon_badge(self) -> str:
        return "[NVM]"

    @property
    def singleton(self) -> bool:
        return True

    @property
    def sort_order(self) -> int:
        return 40

    @property
    def description(self) -> str:
        return "Adds 0x1010 ('save') & 0x1011 ('load') non-volatile parameter storage."

    def apply_to_document(self, doc: EdsDocument, config: dict[str, Any], context: dict[str, Any]) -> None:
        doc.add_object(CanObject(0x1010, "Store Parameters", 0x08, subindices={
            0: SubObject(0, "Highest Sub-index Supported", 0x0005, "const", "1"),
            1: SubObject(1, "Save All Parameters", 0x0007, "rw", "0x00000001"),
        }))
        doc.add_object(CanObject(0x1011, "Restore Default Parameters", 0x08, subindices={
            0: SubObject(0, "Highest Sub-index Supported", 0x0005, "const", "1"),
            1: SubObject(1, "Restore All Default Parameters", 0x0007, "rw", "0x00000001"),
        }))


class CustomParamsBlock(FunctionalBlockPlugin):
    @property
    def plugin_id(self) -> str:
        return "builtin_mfg_params"

    @property
    def title(self) -> str:
        return "Custom Parameters (0x2000+)"

    @property
    def icon_badge(self) -> str:
        return "[CFG]"

    @property
    def sort_order(self) -> int:
        return 50

    @property
    def description(self) -> str:
        return "Adds custom SDO configuration parameters in the 0x2000 manufacturer range."

    def parameters(self) -> List[TemplateParam]:
        return [
            TemplateParam("param_count", "Parameter Count:", "int", 4, 1, 32),
        ]

    def summary(self, config: dict[str, Any]) -> str:
        return f"{config.get('param_count', 4)} parameters"

    def apply_to_document(self, doc: EdsDocument, config: dict[str, Any], context: dict[str, Any]) -> None:
        idx = int(context.get("next_mfg_index", 0x2000))
        cnt = int(config.get("param_count", 4))
        subs = {0: SubObject(0, "Highest Sub-index Supported", 0x0005, "const", str(cnt))}
        for i in range(1, cnt + 1):
            subs[i] = SubObject(i, f"Parameter {i}", 0x0007, "rw", "0", True)
        doc.add_object(CanObject(idx, f"Board Configuration (0x{idx:04X})", 0x09, subindices=subs))
        context["next_mfg_index"] = idx + 1
