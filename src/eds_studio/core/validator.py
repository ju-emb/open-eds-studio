'''
Created on Dec 13, 2026

@author: jgnoss
'''
from __future__ import annotations
from dataclasses import dataclass
from typing import List
from .eds_model import CIA301_DATATYPES, EdsDocument

@dataclass
class ValidationIssue:
    severity: str       # "ERROR" or "WARNING"
    index: int          # 0x0000 if document-level
    subindex: int       # -1 if object-level
    message: str

    def format_text(self) -> str:
        loc = "General" if self.index == 0 else (
            f"0x{self.index:04X}" if self.subindex < 0 else f"0x{self.index:04X}:{self.subindex:02X}"
        )
        return f"[{self.severity}] ({loc}) {self.message}"

def validate_eds(doc: EdsDocument) -> List[ValidationIssue]:
    """Validate an EdsDocument against CiA 301/306 rules and Lely requirements."""
    issues: List[ValidationIssue] = []

    # 1. Check mandatory CiA 301 objects
    for req_idx, name in [
        (0x1000, "Device Type"),
        (0x1001, "Error Register"),
        (0x1018, "Identity Object"),
    ]:
        if req_idx not in doc.objects:
            issues.append(ValidationIssue("ERROR", req_idx, -1, f"Missing mandatory object: {name}."))

    # 2. Validate individual objects & subindices
    for idx, obj in sorted(doc.objects.items()):
        if not obj.parameter_name.strip():
            issues.append(ValidationIssue("WARNING", idx, -1, "ParameterName is empty."))

        if obj.is_var:
            if obj.data_type not in CIA301_DATATYPES:
                issues.append(ValidationIssue("ERROR", idx, -1, f"Unknown DataType 0x{obj.data_type:04X}."))
        else:
            if 0 not in obj.subindices:
                issues.append(ValidationIssue("ERROR", idx, 0, "ARRAY/RECORD object must define subindex 0x00 (Highest Sub-index)."))
            for sub_idx, sub in sorted(obj.subindices.items()):
                if sub.data_type not in CIA301_DATATYPES:
                    issues.append(ValidationIssue("ERROR", idx, sub_idx, f"Unknown DataType 0x{sub.data_type:04X}."))

    # 3. Validate RPDO (0x1600..0x17FF) and TPDO (0x1A00..0x1BFF) mappings
    for map_idx, obj in sorted(doc.objects.items()):
        is_rpdo = 0x1600 <= map_idx <= 0x17FF
        is_tpdo = 0x1A00 <= map_idx <= 0x1BFF
        if not (is_rpdo or is_tpdo):
            continue

        comm_idx = map_idx - 0x0200
        if comm_idx not in doc.objects:
            issues.append(ValidationIssue("ERROR", map_idx, -1, f"Missing matching communication parameter 0x{comm_idx:04X}."))

        count_sub = obj.subindices.get(0)
        try:
            mapped_count = int(count_sub.default_value, 0) if count_sub else 0
        except ValueError:
            mapped_count = 0
            issues.append(ValidationIssue("ERROR", map_idx, 0, "Invalid mapped object count."))

        total_bits = 0
        for slot in range(1, mapped_count + 1):
            entry = obj.subindices.get(slot)
            if not entry:
                issues.append(ValidationIssue("ERROR", map_idx, slot, f"Missing mapping slot {slot}."))
                continue
            try:
                target_idx, target_sub, bit_len = EdsDocument.decode_pdo_mapping(entry.default_value)
            except ValueError:
                issues.append(ValidationIssue("ERROR", map_idx, slot, f"Invalid 32-bit PDO mapping hex '{entry.default_value}'."))
                continue

            total_bits += bit_len
            target_obj = doc.objects.get(target_idx)
            if not target_obj:
                issues.append(ValidationIssue("ERROR", map_idx, slot, f"Mapped object 0x{target_idx:04X} does not exist."))
                continue

            if target_obj.is_var:
                if not target_obj.pdo_mapping:
                    issues.append(ValidationIssue("ERROR", map_idx, slot, f"0x{target_idx:04X} has PDOMapping=0."))
            else:
                t_sub = target_obj.subindices.get(target_sub)
                if not t_sub:
                    issues.append(ValidationIssue("ERROR", map_idx, slot, f"Mapped subindex 0x{target_idx:04X}:{target_sub:02X} does not exist."))
                elif not t_sub.pdo_mapping:
                    issues.append(ValidationIssue("ERROR", map_idx, slot, f"0x{target_idx:04X}:{target_sub:02X} has PDOMapping=0."))

        if total_bits > 64:
            issues.append(ValidationIssue("ERROR", map_idx, -1, f"PDO payload is {total_bits} bits (exceeds 64-bit Classic CAN limit)."))

    return issues
