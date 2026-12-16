'''
Created on Dec 13, 2026

@author: jgnoss
'''
from __future__ import annotations
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
import re
import sqlite3
from typing import List, Optional
from .eds_model import EdsDocument

DEFAULT_DB_PATH = Path.home() / ".config" / "open-eds-studio" / "catalog.db"
DEFAULT_TABLE_NAME = "open_eds_studio_products"
VALID_IDENT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")

REQUIRED_COLUMNS = {
    "id", "vendor_name", "vendor_id", "product_name",
    "product_code", "revision_number", "eds_path", "notes", "updated_at",
}

class CatalogSchemaError(Exception):
    """Raised when the SQLite file is invalid or lacks the expected products schema."""

@dataclass
class ProductRecord:
    id: Optional[int]
    vendor_name: str
    vendor_id: int          # e.g. 0x00000000
    product_name: str
    product_code: int       # e.g. 0x00000001
    revision_number: int    # e.g. 0x00010000 (v1.0)
    eds_path: str = ""
    notes: str = ""
    updated_at: str = ""

class ProductCatalog:
    """SQLite-backed product registry independent of Qt for CLI and external tool reuse."""

    def __init__(
        self,
        db_path: Path | str | None = None,
        table_name: str | None = None,
    ):
        resolved_table = table_name or DEFAULT_TABLE_NAME
        if not VALID_IDENT_RE.match(resolved_table):
            raise CatalogSchemaError(f"Invalid SQL table/view identifier: '{resolved_table}'")

        self.db_path = Path(db_path) if db_path else DEFAULT_DB_PATH
        self.table_name = resolved_table
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        schema_sql = f"""
        CREATE TABLE IF NOT EXISTS {self.table_name} (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            vendor_name     TEXT NOT NULL DEFAULT 'Open Hardware',
            vendor_id       INTEGER NOT NULL DEFAULT 0,
            product_name    TEXT NOT NULL,
            product_code    INTEGER NOT NULL,
            revision_number INTEGER NOT NULL DEFAULT 65536,
            eds_path        TEXT DEFAULT '',
            notes           TEXT DEFAULT '',
            updated_at      TEXT NOT NULL,
            UNIQUE(vendor_id, product_code, revision_number)
        );
        """
        try:
            with self._connect() as conn:
                conn.executescript(schema_sql)
                rows = conn.execute(f"PRAGMA table_info({self.table_name})").fetchall()
                found_cols = {r["name"] for r in rows}
                missing = REQUIRED_COLUMNS - found_cols
                if missing:
                    raise CatalogSchemaError(
                        f"Database '{self.db_path.name}' has an incompatible '{self.table_name}' table/view "
                        f"(missing columns: {', '.join(sorted(missing))})."
                    )
        except sqlite3.Error as exc:
            raise CatalogSchemaError(f"Cannot open '{self.db_path}': {exc}") from exc

    def next_product_code(self, vendor_id: int = 0) -> int:
        """Suggest the next unused 32-bit ProductCode for a given Vendor-ID."""
        with self._connect() as conn:
            row = conn.execute(
                f"SELECT MAX(product_code) AS max_code FROM {self.table_name} WHERE vendor_id = ?",
                (vendor_id,),
            ).fetchone()
            max_code = row["max_code"] if row and row["max_code"] is not None else 0
            return int(max_code) + 1

    def list_products(self, search: str = "") -> List[ProductRecord]:
        q = f"%{search.strip()}%"
        with self._connect() as conn:
            if search.strip():
                rows = conn.execute(
                    f"""
                    SELECT * FROM {self.table_name}
                    WHERE product_name LIKE ? OR vendor_name LIKE ? OR notes LIKE ?
                    ORDER BY vendor_id ASC, product_code ASC, revision_number DESC
                    """,
                    (q, q, q),
                ).fetchall()
            else:
                rows = conn.execute(
                    f"""
                    SELECT * FROM {self.table_name}
                    ORDER BY vendor_id ASC, product_code ASC, revision_number DESC
                    """
                ).fetchall()

        return [
            ProductRecord(
                id=r["id"],
                vendor_name=r["vendor_name"],
                vendor_id=r["vendor_id"],
                product_name=r["product_name"],
                product_code=r["product_code"],
                revision_number=r["revision_number"],
                eds_path=r["eds_path"] or "",
                notes=r["notes"] or "",
                updated_at=r["updated_at"],
            )
            for r in rows
        ]

    def upsert_product(self, rec: ProductRecord) -> int:
        """Insert or update a product record and return its row ID."""
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self._connect() as conn:
            if rec.id is not None:
                conn.execute(
                    f"""
                    UPDATE {self.table_name}
                    SET vendor_name = ?, vendor_id = ?, product_name = ?,
                        product_code = ?, revision_number = ?, eds_path = ?,
                        notes = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (
                        rec.vendor_name, rec.vendor_id, rec.product_name,
                        rec.product_code, rec.revision_number, rec.eds_path,
                        rec.notes, now_str, rec.id,
                    ),
                )
                return rec.id

            cur = conn.execute(
                f"""
                INSERT INTO {self.table_name}
                    (vendor_name, vendor_id, product_name, product_code, revision_number, eds_path, notes, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(vendor_id, product_code, revision_number) DO UPDATE SET
                    vendor_name = excluded.vendor_name,
                    product_name = excluded.product_name,
                    eds_path = excluded.eds_path,
                    notes = excluded.notes,
                    updated_at = excluded.updated_at
                """,
                (
                    rec.vendor_name, rec.vendor_id, rec.product_name,
                    rec.product_code, rec.revision_number, rec.eds_path,
                    rec.notes, now_str,
                ),
            )
            return int(cur.lastrowid or 0)

    def delete_product(self, record_id: int) -> None:
        with self._connect() as conn:
            conn.execute(f"DELETE FROM {self.table_name} WHERE id = ?", (record_id,))

    def import_eds_file(self, eds_path: Path | str, notes: str = "") -> ProductRecord:
        """Parse an .eds or .dcf file and upsert its identity into the SQLite catalog."""
        p = Path(eds_path).resolve()
        doc = EdsDocument.load(p)
        di = doc.device_info

        vid_str = di.vendor_number
        pcode_str = di.product_number
        rev_str = di.revision_number

        if 0x1018 in doc.objects:
            subs = doc.objects[0x1018].subindices
            if 1 in subs and subs[1].default_value:
                vid_str = subs[1].default_value
            if 2 in subs and subs[2].default_value:
                pcode_str = subs[2].default_value
            if 3 in subs and subs[3].default_value:
                rev_str = subs[3].default_value

        rec = ProductRecord(
            id=None,
            vendor_name=di.vendor_name or "Open Hardware",
            vendor_id=int(vid_str, 0),
            product_name=di.product_name or p.stem,
            product_code=int(pcode_str, 0),
            revision_number=int(rev_str, 0),
            eds_path=str(p),
            notes=notes or doc.file_info.description,
        )
        rec.id = self.upsert_product(rec)
        return rec


