'''
Created on Dec 15, 2026

@author: jgnoss
'''
from __future__ import annotations
from typing import Any, List
from eds_studio.core.eds_model import CanObject, DeviceInfo, EdsDocument, FileInfo, SubObject
from eds_studio.plugins.contracts import DeviceTemplatePlugin, TemplateParam

def create_minimal_cia301(
    product_name: str = "Minimal CANopen Slave",
    device_type: int = 0x00000000,
    heartbeat_ms: int = 1000,
    include_eeprom_save: bool = True,
) -> EdsDocument:
    doc = EdsDocument(
        file_info=FileInfo(description=f"{product_name} EDS"),
        device_info=DeviceInfo(product_name=product_name, nr_of_rx_pdo=0, nr_of_tx_pdo=0),
    )
    doc.add_object(CanObject(0x1000, "Device Type", 0x07, 0x0007, "ro", f"0x{device_type:08X}", False))
    doc.add_object(CanObject(0x1001, "Error Register", 0x07, 0x0005, "ro", "0", True))
    doc.add_object(CanObject(0x1017, "Producer Heartbeat Time", 0x07, 0x0006, "rw", str(heartbeat_ms), False))
    doc.add_object(CanObject(
        index=0x1018,
        parameter_name="Identity Object",
        object_type=0x09,
        subindices={
            0: SubObject(0, "Highest Sub-index Supported", 0x0005, "const", "4"),
            1: SubObject(1, "Vendor-ID", 0x0007, "ro", "0x00000000"),
            2: SubObject(2, "Product Code", 0x0007, "ro", "0x00000001"),
            3: SubObject(3, "Revision Number", 0x0007, "ro", "0x00010000"),
            4: SubObject(4, "Serial Number", 0x0007, "ro", "0x00000001"),
        },
    ))
    if include_eeprom_save:
        doc.add_object(CanObject(
            index=0x1010,
            parameter_name="Store Parameters",
            object_type=0x08,
            subindices={
                0: SubObject(0, "Highest Sub-index Supported", 0x0005, "const", "1"),
                1: SubObject(1, "Save All Parameters", 0x0007, "rw", "0x00000001"),
            },
        ))
        doc.add_object(CanObject(
            index=0x1011,
            parameter_name="Restore Default Parameters",
            object_type=0x08,
            subindices={
                0: SubObject(0, "Highest Sub-index Supported", 0x0005, "const", "1"),
                1: SubObject(1, "Restore All Default Parameters", 0x0007, "rw", "0x00000001"),
            },
        ))
    return doc

class Cia301MinimalPlugin(DeviceTemplatePlugin):
    @property
    def plugin_id(self) -> str:
        return "cia301_minimal"

    @property
    def title(self) -> str:
        return "CiA 301 - Minimal CANopen Slave"

    @property
    def default_product_name(self) -> str:
        return "Minimal CANopen Slave"

    @property
    def default_product_code(self) -> str:
        return "0x00000003"

    def parameters(self) -> List[TemplateParam]:
        return [
            TemplateParam("include_eeprom_save", "Include EEPROM Store/Restore (0x1010 / 0x1011)", "bool", True),
        ]

    def build(self, product_name: str, heartbeat_ms: int, **kwargs: Any) -> EdsDocument:
        return create_minimal_cia301(
            product_name=product_name,
            heartbeat_ms=heartbeat_ms,
            include_eeprom_save=bool(kwargs.get("include_eeprom_save", True)),
        )
