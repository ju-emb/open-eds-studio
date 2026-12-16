'''
Created on Dec 15, 2026

@author: jgnoss
'''
from __future__ import annotations
from typing import Any, List
from eds_studio.core.eds_model import CanObject, EdsDocument, SubObject
from eds_studio.plugins.contracts import DeviceTemplatePlugin, TemplateParam
from eds_studio.plugins.templates.cia301 import create_minimal_cia301

def create_cia402_drive(
    product_name: str = "CiA 402 Servo Drive",
    default_mode: int = 1,
    heartbeat_ms: int = 1000,
    inhibit_time_100us: int = 50,
    include_servo2can_mfg: bool = True,
) -> EdsDocument:
    device_type = 0x00020192
    doc = create_minimal_cia301(
        product_name=product_name,
        device_type=device_type,
        heartbeat_ms=heartbeat_ms,
        include_eeprom_save=True,
    )
    doc.device_info.nr_of_rx_pdo = 1
    doc.device_info.nr_of_tx_pdo = 1

    doc.add_object(CanObject(
        index=0x1400,
        parameter_name="RPDO1 Communication Parameter",
        object_type=0x09,
        subindices={
            0: SubObject(0, "Highest Sub-index Supported", 0x0005, "const", "2"),
            1: SubObject(1, "COB-ID Used by RPDO", 0x0007, "rw", "$NODEID+0x200"),
            2: SubObject(2, "Transmission Type", 0x0005, "rw", "254"),
        },
    ))
    doc.add_object(CanObject(
        index=0x1600,
        parameter_name="RPDO1 Mapping Parameter",
        object_type=0x09,
        subindices={
            0: SubObject(0, "Number of Mapped Application Objects", 0x0005, "rw", "2"),
            1: SubObject(1, "Mapped Controlword", 0x0007, "rw", EdsDocument.encode_pdo_mapping(0x6040, 0, 16)),
            2: SubObject(2, "Mapped Target Position", 0x0007, "rw", EdsDocument.encode_pdo_mapping(0x607A, 0, 32)),
        },
    ))

    doc.add_object(CanObject(
        index=0x1800,
        parameter_name="TPDO1 Communication Parameter",
        object_type=0x09,
        subindices={
            0: SubObject(0, "Highest Sub-index Supported", 0x0005, "const", "5"),
            1: SubObject(1, "COB-ID Used by TPDO", 0x0007, "rw", "$NODEID+0x180"),
            2: SubObject(2, "Transmission Type", 0x0005, "rw", "254"),
            3: SubObject(3, "Inhibit Time", 0x0006, "rw", str(inhibit_time_100us)),
            5: SubObject(5, "Event Timer", 0x0006, "rw", "0"),
        },
    ))
    doc.add_object(CanObject(
        index=0x1A00,
        parameter_name="TPDO1 Mapping Parameter",
        object_type=0x09,
        subindices={
            0: SubObject(0, "Number of Mapped Application Objects", 0x0005, "rw", "2"),
            1: SubObject(1, "Mapped Statusword", 0x0007, "rw", EdsDocument.encode_pdo_mapping(0x6041, 0, 16)),
            2: SubObject(2, "Mapped Position Actual Value", 0x0007, "rw", EdsDocument.encode_pdo_mapping(0x6064, 0, 32)),
        },
    ))

    doc.add_object(CanObject(0x6040, "Controlword", 0x07, 0x0006, "rww", "0", True))
    doc.add_object(CanObject(0x6041, "Statusword", 0x07, 0x0006, "ro", "0", True))
    doc.add_object(CanObject(0x6060, "Modes of Operation", 0x07, 0x0002, "rww", str(default_mode), True))
    doc.add_object(CanObject(0x6061, "Modes of Operation Display", 0x07, 0x0002, "ro", str(default_mode), True))
    doc.add_object(CanObject(0x6064, "Position Actual Value", 0x07, 0x0004, "ro", "0", True))
    doc.add_object(CanObject(0x606C, "Velocity Actual Value", 0x07, 0x0004, "ro", "0", True))
    doc.add_object(CanObject(0x607A, "Target Position", 0x07, 0x0004, "rww", "0", True))
    doc.add_object(CanObject(0x6081, "Profile Velocity", 0x07, 0x0007, "rw", "10000", True))
    doc.add_object(CanObject(0x6083, "Profile Acceleration", 0x07, 0x0007, "rw", "50000", True))
    doc.add_object(CanObject(0x6084, "Profile Deceleration", 0x07, 0x0007, "rw", "50000", True))
    doc.add_object(CanObject(0x6098, "Homing Method", 0x07, 0x0002, "rw", "1", False))
    doc.add_object(CanObject(
        index=0x6099,
        parameter_name="Homing Speeds",
        object_type=0x08,
        subindices={
            0: SubObject(0, "Highest Sub-index Supported", 0x0005, "const", "2"),
            1: SubObject(1, "Speed During Search for Switch", 0x0007, "rw", "5000", False),
            2: SubObject(2, "Speed During Search for Zero", 0x0007, "rw", "1000", False),
        },
    ))

    if include_servo2can_mfg:
        doc.add_object(CanObject(
            index=0x2000,
            parameter_name="Servo2CAN Axis Parameters",
            object_type=0x09,
            subindices={
                0: SubObject(0, "Highest Sub-index Supported", 0x0005, "const", "7"),
                1: SubObject(1, "Steps Per Millimeter", 0x0008, "rw", "1000.0", False),
                2: SubObject(2, "Step Pulse Time (ns)", 0x0006, "rw", "2000", False),
                3: SubObject(3, "Crawl Acceleration (mm/s2)", 0x0008, "rw", "100.0", False),
                4: SubObject(4, "Jerk Limit (mm/s3)", 0x0008, "rw", "5000.0", False),
                5: SubObject(5, "Jog Speed (mm/s)", 0x0008, "rw", "25.0", False),
                6: SubObject(6, "Jog Step Increment", 0x0004, "rw", "100", False),
                7: SubObject(7, "Servo Alarm Clear Command", 0x0005, "rw", "0", False),
            },
        ))

    return doc

class Cia402ServoDrivePlugin(DeviceTemplatePlugin):
    @property
    def plugin_id(self) -> str:
        return "cia402_servo_drive"

    @property
    def title(self) -> str:
        return "CiA 402 - Motion Drive / Servo2CAN"

    @property
    def default_product_name(self) -> str:
        return "Servo2CAN Axis Controller"

    @property
    def default_product_code(self) -> str:
        return "0x00000010"

    def parameters(self) -> List[TemplateParam]:
        return [
            TemplateParam("default_mode", "Default Operation Mode:", "choice", 1, choices=[
                ("1 - Profile Position Mode (PP)", 1),
                ("3 - Profile Velocity Mode (PV)", 3),
                ("6 - Homing Mode (HM)", 6),
                ("8 - Cyclic Synchronous Position (CSP)", 8),
            ]),
            TemplateParam("include_servo2can_mfg", "Include Servo2CAN Manufacturer Block (0x2000)", "bool", True),
        ]

    def build(self, product_name: str, heartbeat_ms: int, **kwargs: Any) -> EdsDocument:
        return create_cia402_drive(
            product_name=product_name,
            heartbeat_ms=heartbeat_ms,
            default_mode=int(kwargs.get("default_mode", 1)),
            include_servo2can_mfg=bool(kwargs.get("include_servo2can_mfg", True)),
        )
