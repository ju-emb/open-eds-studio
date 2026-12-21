'''
Created on Dec 17, 2026

@author: jgnoss
'''
from __future__ import annotations
import sqlite3
from typing import List, Optional, Tuple
from eds_studio.core.eds_model import CIA301_DATATYPES

def seed_database(conn: sqlite3.Connection) -> None:
    conn.executemany(
        "INSERT INTO profiles (code, name, device_type_hex) VALUES (?, ?, ?)",
        [
            (301, "CiA 301 Base Communication", "0x00000000"),
            (401, "CiA 401 Generic I/O Module", "0x00030191"),
            (402, "CiA 402 Drives & Motion Control", "0x00020192"),
            (404, "CiA 404 Process & PID Controller", "0x00000194"),
        ],
    )
    conn.executemany(
        "INSERT INTO categories (name, sort_order) VALUES (?, ?)",
        [
            ("Core Communication", 10),
            ("Digital I/O", 20),
            ("Analog I/O", 30),
            ("Motion Control", 40),
            ("Process & PID", 50),
        ],
    )
    conn.executemany(
        "INSERT INTO object_types (code, name) VALUES (?, ?)",
        [(0x07, "VAR"), (0x08, "ARRAY"), (0x09, "RECORD")],
    )
    conn.executemany(
        "INSERT INTO data_types (code, name, bit_length) VALUES (?, ?, ?)",
        [(code, name, bits) for code, (name, bits) in CIA301_DATATYPES.items() if bits > 0],
    )
    conn.executemany(
        "INSERT INTO access_rules (code, pdo_allowed, default_pin_side) VALUES (?, ?, ?)",
        [
            ("const", 0, "internal"),
            ("ro", 1, "right"),
            ("rw", 0, "internal"),
            ("rww", 1, "left"),
        ],
    )

    cat_map = dict(conn.execute("SELECT name, id FROM categories").fetchall())
    acc_map = dict(conn.execute("SELECT code, id FROM access_rules").fetchall())
    prof_map = dict(conn.execute("SELECT code, id FROM profiles").fetchall())

    def add_obj(
        idx: int, cat: str, otype: int, dtype: Optional[int], acc: str,
        name: str, desc: str, default_val: str = "",
        profiles: List[Tuple[int, int, Optional[str]]] = (),
        subs: List[Tuple[int, str, int, str, str, int, int]] = (),
    ) -> None:
        conn.execute(
            """INSERT INTO objects
               (idx, category_id, object_type_code, data_type_code, access_rule_id, default_value, name, description)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (idx, cat_map[cat], otype, dtype, acc_map[acc], default_val, name, desc),
        )
        for p_code, mand, pin_override in profiles:
            conn.execute(
                "INSERT INTO profile_objects (profile_id, object_idx, mandatory, override_pin_side) VALUES (?, ?, ?, ?)",
                (prof_map[p_code], idx, mand, pin_override),
            )
        for sub_idx, sname, sdtype, sacc, sdef, smand, srep in subs:
            conn.execute(
                """INSERT INTO subindices
                   (object_idx, sub_idx, name, data_type_code, access_rule_id, default_value, mandatory, repeatable_template)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (idx, sub_idx, sname, sdtype, acc_map[sacc], sdef, smand, srep),
            )

    all_mand = [(301, 1, None), (401, 1, None), (402, 1, None), (404, 1, None)]
    all_opt = [(301, 0, None), (401, 0, None), (402, 0, None), (404, 0, None)]

    # CiA 301 Base Objects
    add_obj(0x1000, "Core Communication", 0x07, 0x0007, "ro", "Device Type", "Identifies CiA profile.", "0x00000000", all_mand)
    add_obj(0x1001, "Core Communication", 0x07, 0x0005, "ro", "Error Register", "Active fault bitmask.", "0", all_mand)
    add_obj(0x1017, "Core Communication", 0x07, 0x0006, "rw", "Producer Heartbeat Time", "Heartbeat interval (ms).", "1000", all_opt)
    add_obj(0x1018, "Core Communication", 0x09, None, "ro", "Identity Object", "Vendor, Product, Revision & Serial.", "", all_mand, [
        (0, "Highest Sub-index Supported", 0x0005, "const", "4", 1, 0),
        (1, "Vendor-ID", 0x0007, "ro", "0x00000000", 1, 0),
        (2, "Product Code", 0x0007, "ro", "0x00000001", 1, 0),
        (3, "Revision Number", 0x0007, "ro", "0x00010000", 1, 0),
        (4, "Serial Number", 0x0007, "ro", "0x00000001", 0, 0),
    ])
    add_obj(0x1010, "Core Communication", 0x08, None, "rw", "Store Parameters", "EEPROM non-volatile save ('save').", "", all_opt, [
        (0, "Highest Sub-index Supported", 0x0005, "const", "1", 1, 0),
        (1, "Save All Parameters", 0x0007, "rw", "0x00000001", 1, 0),
    ])
    add_obj(0x1011, "Core Communication", 0x08, None, "rw", "Restore Default Parameters", "Restores factory default parameters when 'load' (0x64616F6C) is written.", "", [(301, 0, "internal"), (401, 0, "internal"), (402, 0, "internal"), (404, 0, "internal")], [
        (0, "Highest Sub-index Supported", 0x0005, "const", "1", 1, 0),
        (1, "Restore All Default Parameters", 0x0007, "rw", "0x00000001", 1, 0),
    ])
    # CiA 401 Generic I/O
    add_obj(0x6000, "Digital I/O", 0x08, None, "ro", "Read Digital Input 8-Bit", "8-bit digital input banks.", "", [(401, 0, "right")], [
        (0, "Highest Sub-index Supported", 0x0005, "const", "1", 1, 0),
        (1, "Digital Inputs Bank 1", 0x0005, "ro", "0", 1, 1),
    ])
    add_obj(0x6002, "Digital I/O", 0x08, None, "rw", "Polarity Input 8-Bit", "Input logic polarity inversion.", "", [(401, 0, "internal")], [
        (0, "Highest Sub-index Supported", 0x0005, "const", "1", 1, 0),
        (1, "Polarity Inputs Bank 1", 0x0005, "rw", "0", 1, 1),
    ])
    add_obj(0x6200, "Digital I/O", 0x08, None, "rww", "Write Digital Output 8-Bit", "8-bit digital output banks.", "", [(401, 0, "left")], [
        (0, "Highest Sub-index Supported", 0x0005, "const", "1", 1, 0),
        (1, "Digital Outputs Bank 1", 0x0005, "rww", "0", 1, 1),
    ])
    add_obj(0x6202, "Digital I/O", 0x08, None, "rw", "Change Polarity Output 8-Bit", "Output logic polarity inversion.", "", [(401, 0, "internal")], [
        (0, "Highest Sub-index Supported", 0x0005, "const", "1", 1, 0),
        (1, "Polarity Outputs Bank 1", 0x0005, "rw", "0", 1, 1),
    ])
    add_obj(0x6206, "Digital I/O", 0x08, None, "rw", "Error Mode Output 8-Bit", "Output fault mode on CAN bus error (1 = apply Error Value).", "", [(401, 0, "internal")], [
        (0, "Highest Sub-index Supported", 0x0005, "const", "1", 1, 0),
        (1, "Error Mode Outputs Bank 1", 0x0005, "rw", "0xFF", 1, 0),
    ])
    add_obj(0x6207, "Digital I/O", 0x08, None, "rw", "Error Value Output 8-Bit", "Safe fallback output state on CAN bus error.", "", [(401, 0, "internal")], [
        (0, "Highest Sub-index Supported", 0x0005, "const", "1", 1, 0),
        (1, "Error Value Outputs Bank 1", 0x0005, "rw", "0", 1, 0),
    ])
    add_obj(0x6401, "Analog I/O", 0x08, None, "ro", "Read Analog Input 16-Bit", "16-bit analog inputs.", "", [(401, 0, "right")], [
        (0, "Highest Sub-index Supported", 0x0005, "const", "2", 1, 0),
        (1, "Analog Input 1", 0x0003, "ro", "0", 1, 1),
        (2, "Analog Input 2", 0x0003, "ro", "0", 0, 1),
    ])
    add_obj(0x6411, "Analog I/O", 0x08, None, "rww", "Write Analog Output 16-Bit", "16-bit analog outputs.", "", [(401, 0, "left")], [
        (0, "Highest Sub-index Supported", 0x0005, "const", "2", 1, 0),
        (1, "Analog Output 1", 0x0003, "rww", "0", 1, 1),
        (2, "Analog Output 2", 0x0003, "rww", "0", 0, 1),
    ])

    # CiA 402 Motion & Servo Drive
    add_obj(0x6040, "Motion Control", 0x07, 0x0006, "rww", "Controlword", "CiA 402 state-machine command.", "0", [(402, 1, "left")])
    add_obj(0x6041, "Motion Control", 0x07, 0x0006, "ro", "Statusword", "CiA 402 state-machine status.", "0", [(402, 1, "right")])
    add_obj(0x6060, "Motion Control", 0x07, 0x0002, "rww", "Modes of Operation", "Active drive mode (1, 3, 6, 8).", "1", [(402, 0, "left")])
    add_obj(0x6061, "Motion Control", 0x07, 0x0002, "ro", "Modes of Operation Display", "Reported active drive mode.", "1", [(402, 0, "right")])
    add_obj(0x6064, "Motion Control", 0x07, 0x0004, "ro", "Position Actual Value", "Feedback position.", "0", [(402, 0, "right")])
    add_obj(0x607A, "Motion Control", 0x07, 0x0004, "rww", "Target Position", "Commanded target position.", "0", [(402, 0, "left")])
    add_obj(0x6081, "Motion Control", 0x07, 0x0007, "rw", "Profile Velocity", "Max cruise velocity.", "10000", [(402, 0, "internal")])
    add_obj(0x6083, "Motion Control", 0x07, 0x0007, "rw", "Profile Acceleration", "Acceleration ramp.", "50000", [(402, 0, "internal")])
    add_obj(0x6098, "Motion Control", 0x07, 0x0002, "rw", "Homing Method", "Homing method code.", "35", [(402, 0, "internal")])
    add_obj(0x60FD, "Digital I/O", 0x07, 0x0007, "ro", "Digital Inputs (Drive)", "32-bit drive limit/home inputs.", "0", [(402, 0, "right")])
    add_obj(0x60FE, "Digital I/O", 0x08, None, "rww", "Digital Outputs (Drive)", "32-bit drive physical outputs.", "", [(402, 0, "left")], [
        (0, "Highest Sub-index Supported", 0x0005, "const", "2", 1, 0),
        (1, "Physical Outputs", 0x0007, "rww", "0", 1, 0),
        (2, "Bit Mask", 0x0007, "rw", "0xFFFFFFFF", 0, 0),
    ])

    # CiA 404 Process & PID Controller
    add_obj(0x6130, "Process & PID", 0x08, None, "ro", "Process Value (Scaled)", "Scaled sensor measurement.", "", [(404, 0, "right")], [
        (0, "Highest Sub-index Supported", 0x0005, "const", "1", 1, 0),
        (1, "Process Value 1", 0x0008, "ro", "0.0", 1, 1),
    ])
    add_obj(0x6300, "Process & PID", 0x08, None, "ro", "PID Control Output", "Controller output (0..100%).", "", [(404, 0, "right")], [
        (0, "Highest Sub-index Supported", 0x0005, "const", "1", 1, 0),
        (1, "Control Output 1", 0x0008, "ro", "0.0", 1, 1),
    ])
    add_obj(0x6310, "Process & PID", 0x08, None, "rww", "PID Setpoint", "Target closed-loop setpoint.", "", [(404, 0, "left")], [
        (0, "Highest Sub-index Supported", 0x0005, "const", "1", 1, 0),
        (1, "Setpoint 1", 0x0008, "rww", "0.0", 1, 1),
    ])
    add_obj(0x6320, "Process & PID", 0x08, None, "rw", "PID Proportional Gain (Kp)", "Proportional gain tuning.", "", [(404, 0, "internal")], [
        (0, "Highest Sub-index Supported", 0x0005, "const", "1", 1, 0),
        (1, "Kp Channel 1", 0x0008, "rw", "1.0", 1, 1),
    ])

    conn.executemany(
        "INSERT INTO enum_values (object_idx, sub_idx, raw_value, label) VALUES (?, ?, ?, ?)",
        [
            (0x6060, None, "1", "Profile Position Mode (PP)"),
            (0x6060, None, "3", "Profile Velocity Mode (PV)"),
            (0x6060, None, "6", "Homing Mode (HM)"),
            (0x6060, None, "8", "Cyclic Synchronous Position (CSP)"),
        ],
    )
