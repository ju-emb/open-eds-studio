'''
Created on Dec 16, 2026

@author: jgnoss
'''
from pathlib import Path
from eds_studio.core.schematic_model import BusProject, SchematicNode
from eds_studio.plugins.templates.cia401 import create_cia401_io_device

def test_schematic_nodes_wires_and_canproj_roundtrip(tmp_path: Path):
    eds_10 = tmp_path / "io_10.eds"
    create_cia401_io_device("Node 10 IO", 8, 10).save(eds_10)

    eds_12 = tmp_path / "io_12.eds"
    create_cia401_io_device("Node 12 IO", 4, 4).save(eds_12)

    proj = BusProject(baudrate=500)
    n10 = SchematicNode.from_eds(eds_10, node_id=10, alias="io_board_10", x=100, y=120)
    n12 = SchematicNode.from_eds(eds_12, node_id=12, alias="io_board_12", x=480, y=120)

    assert n10.profile_label == "CiA 401"
    assert "[DI]" in n10.capabilities and "[DO]" in n10.capabilities
    assert n10.tpdo_pins[0].cob_id == 0x18A

    proj.add_node(n10)
    proj.add_node(n12)
    proj.connect_pdo("io_board_10", 1, "io_board_12", 1)

    master_dict = proj.to_master_dict(yaml_dir=tmp_path)
    assert master_dict["io_board_12"]["rpdo"][1]["cob_id"] == 0x18A

    canproj_file = tmp_path / "sawmill_line1.canproj"
    proj.save_project(canproj_file)

    reloaded = BusProject.load_project(canproj_file)
    assert reloaded.nodes["io_board_10"].x == 100
    assert len(reloaded.wires) == 1
    assert reloaded.wires[0].dst_alias == "io_board_12"
