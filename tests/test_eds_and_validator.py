'''
Created on Dec 16, 2026

@author: jgnoss
'''
from pathlib import Path
from eds_studio.core.eds_model import CanObject, EdsDocument, SubObject
from eds_studio.core.validator import validate_eds
from eds_studio.plugins.templates.cia401 import create_cia401_io_device
from eds_studio.plugins.templates.cia402 import create_cia402_drive


def test_pdo_mapping_encode_decode_roundtrip():
    hex_val = EdsDocument.encode_pdo_mapping(0x607A, 0x00, 32)
    assert hex_val == "0x607A0020"
    idx, sub, bits = EdsDocument.decode_pdo_mapping(hex_val)
    assert (idx, sub, bits) == (0x607A, 0x00, 32)


def test_cia401_save_load_roundtrip(tmp_path: Path):
    doc = create_cia401_io_device("Test 4-In 4-Out", num_digital_in=4, num_digital_out=4)
    assert validate_eds(doc) == []

    eds_file = tmp_path / "test_io.eds"
    doc.save(eds_file)

    reloaded = EdsDocument.load(eds_file)
    assert reloaded.device_info.product_name == "Test 4-In 4-Out"
    assert reloaded.file_info.file_name == "test_io.eds"
    assert 0x6002 in reloaded.objects  # Input Polarity
    assert 0x6202 in reloaded.objects  # Output Polarity
    assert validate_eds(reloaded) == []


def test_cia402_drive_validates_cleanly():
    doc = create_cia402_drive("Bergerda Servo2CAN", include_servo2can_mfg=True)
    assert validate_eds(doc) == []
    assert 0x2000 in doc.objects
    assert len(doc.objects[0x2000].subindices) == 8  # Sub 0 + 7 axis parameters


def test_validator_catches_oversized_pdo():
    doc = create_cia402_drive("Overstuffed PDO Drive")
    # Add a third 32-bit mapping to RPDO1 (16 + 32 + 32 = 80 bits > 64-bit CAN limit)
    rpdo1_map = doc.objects[0x1600]
    rpdo1_map.subindices[0].default_value = "3"
    rpdo1_map.subindices[3] = SubObject(
        3, "Extra 32-bit var", 0x0007, "rw", EdsDocument.encode_pdo_mapping(0x6081, 0, 32)
    )
    issues = validate_eds(doc)
    assert any("64" in issue.message or "exceeds" in issue.message.lower() for issue in issues)
