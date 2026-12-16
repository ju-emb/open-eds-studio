'''
Created on Dec 16, 2026

@author: jgnoss
'''
from pathlib import Path
import sqlite3
import pytest
from eds_studio.core.product_catalog import (
    CatalogSchemaError,
    ProductCatalog,
    ProductRecord,
)
from eds_studio.plugins.templates.cia401 import create_cia401_io_device


def test_catalog_crud_and_eds_import(tmp_path: Path):
    db_file = tmp_path / "catalog.db"
    cat = ProductCatalog(db_file)
    eds_file = tmp_path / "board_a.eds"
    
    assert cat.next_product_code(vendor_id=0) == 1

    doc = create_cia401_io_device("Board A", 4, 4)
    doc.device_info.product_number = "0x00000005"
    doc.objects[0x1018].subindices[2].default_value = "0x00000005"
    doc.save(eds_file)


    imported = cat.import_eds_file(eds_file, notes="First prototype")
    assert imported.product_code == 5
    assert cat.next_product_code(vendor_id=0) == 6

    rows = cat.list_products(search="Board A")
    assert len(rows) == 1
    assert rows[0].notes == "First prototype"

    cat.delete_product(imported.id)
    assert cat.list_products() == []


def test_catalog_rejects_corrupt_or_incompatible_db(tmp_path: Path):
    bogus = tmp_path / "bogus.db"
    bogus.write_text("not a sqlite file", encoding="utf-8")
    with pytest.raises(CatalogSchemaError):
        ProductCatalog(bogus)

    wrong_schema = tmp_path / "wrong.db"
    with sqlite3.connect(wrong_schema) as conn:
        conn.execute("CREATE TABLE open_eds_studio_products (id INTEGER PRIMARY KEY, foo TEXT);")
    with pytest.raises(CatalogSchemaError):
        ProductCatalog(wrong_schema)

    with pytest.raises(CatalogSchemaError):
        ProductCatalog(tmp_path / "bad_ident.db", table_name="drop table; --")
