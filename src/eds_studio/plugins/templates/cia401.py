'''
Created on Dec 15, 2026

@author: jgnoss
'''
from __future__ import annotations
from typing import Any, List
from eds_studio.core.eds_model import CanObject, EdsDocument, SubObject
from eds_studio.plugins.contracts import DeviceTemplatePlugin, TemplateParam
from eds_studio.plugins.templates.cia301 import create_minimal_cia301

def create_cia401_io_device(
    product_name: str = "CiA 401 Digital I/O Module",
    num_digital_in: int = 4,
    num_digital_out: int = 4,
    heartbeat_ms: int = 1000,
    inhibit_time_100us: int = 100,
    include_polarity: bool = True,
    include_failsafe_and_masks: bool = True,
) -> EdsDocument:
    in_bytes = (num_digital_in + 7) // 8
    out_bytes = (num_digital_out + 7) // 8
    profile_flags = (0x01 if in_bytes > 0 else 0x00) | (0x02 if out_bytes > 0 else 0x00)
    device_type = (profile_flags << 16) | 0x0191

    doc = create_minimal_cia301(
        product_name=product_name,
        device_type=device_type,
        heartbeat_ms=heartbeat_ms,
        include_eeprom_save=True,
    )
    doc.device_info.nr_of_rx_pdo = 1 if out_bytes > 0 else 0
    doc.device_info.nr_of_tx_pdo = 1 if in_bytes > 0 else 0

    if out_bytes > 0:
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
        rpdo_map_subs = {0: SubObject(0, "Number of Mapped Application Objects", 0x0005, "rw", str(out_bytes))}
        out_subs = {0: SubObject(0, "Highest Sub-index Supported", 0x0005, "const", str(out_bytes))}
        pol_out_subs = {0: SubObject(0, "Highest Sub-index Supported", 0x0005, "const", str(out_bytes))}
        err_mode_subs = {0: SubObject(0, "Highest Sub-index Supported", 0x0005, "const", str(out_bytes))}
        err_val_subs = {0: SubObject(0, "Highest Sub-index Supported", 0x0005, "const", str(out_bytes))}

        for b in range(1, out_bytes + 1):
            ch_start = (b - 1) * 8 + 1
            ch_end = min(b * 8, num_digital_out)
            out_subs[b] = SubObject(b, f"Digital Outputs {ch_start}..{ch_end}", 0x0005, "rww", "0", pdo_mapping=True)
            pol_out_subs[b] = SubObject(b, f"Polarity Outputs {ch_start}..{ch_end}", 0x0005, "rw", "0", pdo_mapping=False)
            err_mode_subs[b] = SubObject(b, f"Error Mode Outputs {ch_start}..{ch_end}", 0x0005, "rw", "0xFF", pdo_mapping=False)
            err_val_subs[b] = SubObject(b, f"Error Value Outputs {ch_start}..{ch_end}", 0x0005, "rw", "0", pdo_mapping=False)
            rpdo_map_subs[b] = SubObject(
                b, f"Mapped Output Byte {b}", 0x0007, "rw",
                EdsDocument.encode_pdo_mapping(0x6200, b, 8),
            )

        doc.add_object(CanObject(index=0x1600, parameter_name="RPDO1 Mapping Parameter", object_type=0x09, subindices=rpdo_map_subs))
        doc.add_object(CanObject(index=0x6200, parameter_name="Write Digital Output 8-Bit", object_type=0x08, subindices=out_subs))
        if include_polarity:
            doc.add_object(CanObject(index=0x6202, parameter_name="Change Polarity Output 8-Bit", object_type=0x08, subindices=pol_out_subs))
        if include_failsafe_and_masks:
            doc.add_object(CanObject(index=0x6206, parameter_name="Error Mode Output 8-Bit", object_type=0x08, subindices=err_mode_subs))
            doc.add_object(CanObject(index=0x6207, parameter_name="Error Value Output 8-Bit", object_type=0x08, subindices=err_val_subs))

    if in_bytes > 0:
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
        tpdo_map_subs = {0: SubObject(0, "Number of Mapped Application Objects", 0x0005, "rw", str(in_bytes))}
        in_subs = {0: SubObject(0, "Highest Sub-index Supported", 0x0005, "const", str(in_bytes))}
        pol_in_subs = {0: SubObject(0, "Highest Sub-index Supported", 0x0005, "const", str(in_bytes))}
        irq_mask_subs = {0: SubObject(0, "Highest Sub-index Supported", 0x0005, "const", str(in_bytes))}

        for b in range(1, in_bytes + 1):
            ch_start = (b - 1) * 8 + 1
            ch_end = min(b * 8, num_digital_in)
            in_subs[b] = SubObject(b, f"Digital Inputs {ch_start}..{ch_end}", 0x0005, "ro", "0", pdo_mapping=True)
            pol_in_subs[b] = SubObject(b, f"Polarity Inputs {ch_start}..{ch_end}", 0x0005, "rw", "0", pdo_mapping=False)
            irq_mask_subs[b] = SubObject(b, f"Interrupt Mask Any Change {ch_start}..{ch_end}", 0x0005, "rw", "0xFF", pdo_mapping=False)
            tpdo_map_subs[b] = SubObject(
                b, f"Mapped Input Byte {b}", 0x0007, "rw",
                EdsDocument.encode_pdo_mapping(0x6000, b, 8),
            )

        doc.add_object(CanObject(index=0x1A00, parameter_name="TPDO1 Mapping Parameter", object_type=0x09, subindices=tpdo_map_subs))
        doc.add_object(CanObject(index=0x6000, parameter_name="Read Digital Input 8-Bit", object_type=0x08, subindices=in_subs))
        if include_polarity:
            doc.add_object(CanObject(index=0x6002, parameter_name="Polarity Input 8-Bit", object_type=0x08, subindices=pol_in_subs))
        if include_failsafe_and_masks:
            doc.add_object(CanObject(0x6005, "Global Interrupt Enable Digital", 0x07, 0x0005, "rw", "1", False))
            doc.add_object(CanObject(index=0x6006, parameter_name="Interrupt Mask Any Change 8-Bit", object_type=0x08, subindices=irq_mask_subs))

    return doc

class Cia401DigitalIoPlugin(DeviceTemplatePlugin):
    @property
    def plugin_id(self) -> str:
        return "cia401_digital_io"

    @property
    def title(self) -> str:
        return "CiA 401 - Generic Digital I/O Module"

    @property
    def default_product_name(self) -> str:
        return "STM32G0B1 4-In 4-Out I/O"

    @property
    def default_product_code(self) -> str:
        return "0x00000002"

    def parameters(self) -> List[TemplateParam]:
        return [
            TemplateParam("num_digital_in", "Digital Inputs:", "int", 4, 0, 64),
            TemplateParam("num_digital_out", "Digital Outputs:", "int", 4, 0, 64),
            TemplateParam("inhibit_time_100us", "TPDO1 Inhibit Time:", "int", 100, 0, 65535, " (x100 µs)"),
            TemplateParam("include_polarity", "Include Input/Output Polarity (0x6002 / 0x6202)", "bool", True),
            TemplateParam("include_failsafe_and_masks", "Include Interrupt Masks & Fail-Safe Outputs", "bool", True),
        ]

    def build(self, product_name: str, heartbeat_ms: int, **kwargs: Any) -> EdsDocument:
        return create_cia401_io_device(
            product_name=product_name,
            heartbeat_ms=heartbeat_ms,
            num_digital_in=int(kwargs.get("num_digital_in", 4)),
            num_digital_out=int(kwargs.get("num_digital_out", 4)),
            inhibit_time_100us=int(kwargs.get("inhibit_time_100us", 100)),
            include_polarity=bool(kwargs.get("include_polarity", True)),
            include_failsafe_and_masks=bool(kwargs.get("include_failsafe_and_masks", True)),
        )
