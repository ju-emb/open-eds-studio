'''
Created on Dec 17, 2026

@author: jgnoss
'''
from eds_studio.core.validator import validate_eds
from eds_studio.db.spec_repository import CiaSpecDatabase
from eds_studio.plugins.templates.cia301 import create_minimal_cia301

def test_normalized_profile_queries_and_pin_sides():
    db = CiaSpecDatabase()

    for prof in (301, 401, 402, 404):
        mand = {e.object_idx: e for e in db.query_objects(prof, mandatory_only=True)}
        assert {0x1000, 0x1001, 0x1018} <= set(mand.keys())

    io_entries = {e.object_idx: e for e in db.query_objects(401)}
    assert io_entries[0x6000].pin_side == "right"
    assert io_entries[0x6200].pin_side == "left"
    assert io_entries[0x6002].pin_side == "internal"

    drive_all = {e.object_idx: e for e in db.query_objects(402)}
    assert drive_all[0x60FD].pin_side == "right"
    assert drive_all[0x60FE].pin_side == "left"

def test_enum_validation_and_object_instantiation():
    db = CiaSpecDatabase()

    assert db.validate_value(0x6060, "6") is None
    err = db.validate_value(0x6060, "99")
    assert err is not None and "0x6060" in err

    doc = create_minimal_cia301("DB-Built Drive", device_type=0x00020192)
    doc.add_object(db.instantiate_object(0x6040))
    doc.add_object(db.instantiate_object(0x6041))
    doc.add_object(db.instantiate_object(0x60FE, include_optional_subs=False))

    assert len(doc.objects[0x60FE].subindices) == 2
    assert validate_eds(doc) == []
