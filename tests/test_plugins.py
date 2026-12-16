'''
Created on Dec 16, 2026

@author: jgnoss
'''
from pathlib import Path
from eds_studio.core.validator import validate_eds
from eds_studio.plugins.loader import (
    load_block_plugins,
    load_exporter_plugins,
    load_template_plugins,
)
from eds_studio.plugins.templates.cia301 import create_minimal_cia301


def test_builtin_plugins_discovered():
    templates = {t.plugin_id: t for t in load_template_plugins()}
    assert {"cia301_minimal", "cia401_digital_io", "cia402_servo_drive"} <= set(templates.keys())

    exporters = {e.plugin_id: e for e in load_exporter_plugins()}
    assert "lely_c_static_device" in exporters

    blocks = {b.plugin_id: b for b in load_block_plugins()}
    assert {
        "builtin_dig_in",
        "builtin_dig_out",
        "builtin_ana_in",
        "builtin_ana_out",
        "builtin_cia402_axis",
        "builtin_eeprom_save",
        "builtin_mfg_params",
    } <= set(blocks.keys())


def test_external_user_block_plugin_discovery(tmp_path: Path):
    blocks_dir = tmp_path / "blocks"
    blocks_dir.mkdir(parents=True)
    plugin_file = blocks_dir / "custom_sensor.py"
    plugin_file.write_text(
        """
from eds_studio.core.eds_model import CanObject
from eds_studio.plugins.contracts import FunctionalBlockPlugin

class CustomSensorBlock(FunctionalBlockPlugin):
    @property
    def plugin_id(self) -> str:
        return "test_ext_sensor"

    @property
    def title(self) -> str:
        return "External Test Sensor"

    def apply_to_document(self, doc, config, context):
        idx = context["next_mfg_index"]
        doc.add_object(CanObject(idx, "External Sensor Value", 0x07, 0x0006, "ro", "42", True))
        context["next_mfg_index"] = idx + 1
""",
        encoding="utf-8",
    )

    discovered = {b.plugin_id: b for b in load_block_plugins(tmp_path)}
    assert "test_ext_sensor" in discovered

    doc = create_minimal_cia301("Plugin Test Device")
    ctx = {"has_402": False, "next_mfg_index": 0x2000, "product_name": "Plugin Test Device", "heartbeat_ms": 1000}
    discovered["test_ext_sensor"].apply_to_document(doc, {}, ctx)
    assert 0x2000 in doc.objects
    assert ctx["next_mfg_index"] == 0x2001


def test_block_dio_adapts_between_cia401_and_cia402():
    blocks = {b.plugin_id: b for b in load_block_plugins()}

    # 1. Pure I/O board -> uses CiA 401 (0x6000 / TPDO1)
    doc_401 = create_minimal_cia301("Pure IO", device_type=0x00030191)
    ctx_401 = {"has_402": False, "next_mfg_index": 0x2000}
    blocks["builtin_dig_in"].apply_to_document(doc_401, {"channels": 4, "polarity": True}, ctx_401)
    assert 0x6000 in doc_401.objects
    assert 0x1A00 in doc_401.objects
    assert validate_eds(doc_401) == []

    # 2. Motion board (has_402=True) -> adapts to CiA 402 (0x60FD / TPDO2)
    doc_402 = create_minimal_cia301("Motion + IO", device_type=0x00020192)
    ctx_402 = {"has_402": True, "next_mfg_index": 0x2000, "product_name": "Motion + IO", "heartbeat_ms": 1000}
    blocks["builtin_cia402_axis"].apply_to_document(doc_402, {}, ctx_402)
    blocks["builtin_dig_in"].apply_to_document(doc_402, {"channels": 4}, ctx_402)
    assert 0x60FD in doc_402.objects
    assert 0x1A01 in doc_402.objects
    assert validate_eds(doc_402) == []
