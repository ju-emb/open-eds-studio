'''
Created on Dec 17, 2026

@author: jgnoss
'''
from __future__ import annotations
from pathlib import Path
import sqlite3
from typing import Any, Dict, List, Optional, Tuple
from eds_studio.core.eds_model import CanObject, SubObject
from eds_studio.db.schema import SCHEMA_SQL, SpecObjectEntry
from eds_studio.db.seed_data import seed_database

class CiaSpecDatabase:
    """Repository querying normalized CiA 301/401/402/404 specification rules."""

    def __init__(self, db_path: str | Path = ":memory:"):
        self.db_path = str(db_path)
        self.conn = sqlite3.connect(self.db_path)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON;")
        with self.conn:
            self.conn.executescript(SCHEMA_SQL)
            if self.conn.execute("SELECT COUNT(*) FROM profiles").fetchone()[0] == 0:
                seed_database(self.conn)

    def close(self) -> None:
        self.conn.close()

    def get_profiles(self) -> List[Dict[str, Any]]:
        rows = self.conn.execute("SELECT code, name, device_type_hex FROM profiles ORDER BY code").fetchall()
        return [dict(r) for r in rows]

    def query_objects(
        self,
        profile_code: int,
        mandatory_only: Optional[bool] = None,
        search: str = "",
    ) -> List[SpecObjectEntry]:
        sql = "SELECT * FROM v_profile_catalog WHERE profile_code = ?"
        params: List[Any] = [profile_code]
        if mandatory_only is not None:
            sql += " AND mandatory = ?"
            params.append(1 if mandatory_only else 0)
        if search.strip():
            sql += " AND (LOWER(object_name) LIKE ? OR LOWER(description) LIKE ? OR PRINTF('0x%04x', object_idx) LIKE ?)"
            q = f"%{search.strip().lower()}%"
            params.extend([q, q, q])
        sql += " ORDER BY category_order, object_idx"

        return [
            SpecObjectEntry(
                profile_code=r["profile_code"],
                category_name=r["category_name"],
                object_idx=r["object_idx"],
                object_name=r["object_name"],
                description=r["description"],
                object_type_code=r["object_type_code"],
                object_type_name=r["object_type_name"],
                data_type_code=r["data_type_code"],
                data_type_name=r["data_type_name"],
                bit_length=r["bit_length"] or 0,
                access_code=r["access_code"],
                pdo_allowed=bool(r["pdo_allowed"]),
                pin_side=r["pin_side"],
                mandatory=bool(r["mandatory"]),
                default_value=r["default_value"],
            )
            for r in self.conn.execute(sql, params)
        ]

    def get_subindex_specs(self, object_idx: int) -> List[Dict[str, Any]]:
        sql = """
        SELECT s.sub_idx, s.name, s.data_type_code, dt.name AS data_type_name, dt.bit_length,
               ar.code AS access_code, ar.pdo_allowed, s.default_value, s.mandatory, s.repeatable_template
        FROM subindices s
        JOIN data_types dt ON s.data_type_code = dt.code
        JOIN access_rules ar ON s.access_rule_id = ar.id
        WHERE s.object_idx = ?
        ORDER BY s.sub_idx
        """
        return [dict(r) for r in self.conn.execute(sql, (object_idx,))]

    def get_enum_values(self, object_idx: int, sub_idx: Optional[int] = None) -> List[Tuple[str, str]]:
        if sub_idx is None:
            rows = self.conn.execute(
                "SELECT raw_value, label FROM enum_values WHERE object_idx = ? AND sub_idx IS NULL",
                (object_idx,),
            ).fetchall()
        else:
            rows = self.conn.execute(
                "SELECT raw_value, label FROM enum_values WHERE object_idx = ? AND sub_idx = ?",
                (object_idx, sub_idx),
            ).fetchall()
        return [(r["raw_value"], r["label"]) for r in rows]

    def validate_value(self, object_idx: int, raw_value: str, sub_idx: Optional[int] = None) -> Optional[str]:
        enums = self.get_enum_values(object_idx, sub_idx)
        if not enums:
            return None
        if raw_value.strip() not in {val for val, _ in enums}:
            labels = ", ".join(f"{v} ({lbl})" for v, lbl in enums)
            return f"Value '{raw_value}' violates CiA spec for 0x{object_idx:04X}. Allowed: {labels}"
        return None

    def instantiate_object(self, object_idx: int, include_optional_subs: bool = False) -> CanObject:
        row = self.conn.execute(
            """SELECT o.idx, o.name, o.object_type_code, o.data_type_code, o.default_value,
                      ar.code AS access_code, ar.pdo_allowed
               FROM objects o
               JOIN access_rules ar ON o.access_rule_id = ar.id
               WHERE o.idx = ?""",
            (object_idx,),
        ).fetchone()
        if not row:
            raise KeyError(f"Object 0x{object_idx:04X} not found in CiA specification DB.")

        if row["object_type_code"] == 0x07:
            return CanObject(
                index=row["idx"],
                parameter_name=row["name"],
                object_type=0x07,
                data_type=row["data_type_code"],
                access_type=row["access_code"],
                default_value=row["default_value"],
                pdo_mapping=bool(row["pdo_allowed"]),
            )

        sub_map: Dict[int, SubObject] = {}
        for sr in self.get_subindex_specs(object_idx):
            if not sr["mandatory"] and not include_optional_subs:
                continue
            sub_map[sr["sub_idx"]] = SubObject(
                subindex=sr["sub_idx"],
                parameter_name=sr["name"],
                data_type=sr["data_type_code"],
                access_type=sr["access_code"],
                default_value=sr["default_value"],
                pdo_mapping=bool(sr["pdo_allowed"]),
            )

        if 0 in sub_map and len(sub_map) > 1:
            sub_map[0].default_value = str(max(k for k in sub_map if k > 0))

        return CanObject(
            index=row["idx"],
            parameter_name=row["name"],
            object_type=row["object_type_code"],
            subindices=sub_map,
        )
