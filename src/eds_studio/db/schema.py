'''
Created on Dec 17, 2026

@author: jgnoss
'''
from __future__ import annotations
from dataclasses import dataclass
from typing import Optional

SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS profiles (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    code            INTEGER NOT NULL UNIQUE,
    name            TEXT NOT NULL,
    device_type_hex TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS categories (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    name            TEXT NOT NULL UNIQUE,
    sort_order      INTEGER NOT NULL DEFAULT 50
);

CREATE TABLE IF NOT EXISTS object_types (
    code            INTEGER PRIMARY KEY,
    name            TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS data_types (
    code            INTEGER PRIMARY KEY,
    name            TEXT NOT NULL UNIQUE,
    bit_length      INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS access_rules (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    code             TEXT NOT NULL UNIQUE,
    pdo_allowed      INTEGER NOT NULL,
    default_pin_side TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS objects (
    idx              INTEGER PRIMARY KEY,
    category_id      INTEGER NOT NULL REFERENCES categories(id),
    object_type_code INTEGER NOT NULL REFERENCES object_types(code),
    data_type_code   INTEGER REFERENCES data_types(code),
    access_rule_id   INTEGER NOT NULL REFERENCES access_rules(id),
    default_value    TEXT NOT NULL DEFAULT '',
    name             TEXT NOT NULL,
    description      TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS profile_objects (
    profile_id        INTEGER NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
    object_idx        INTEGER NOT NULL REFERENCES objects(idx) ON DELETE CASCADE,
    mandatory         INTEGER NOT NULL DEFAULT 0,
    override_pin_side TEXT,
    PRIMARY KEY (profile_id, object_idx)
);

CREATE TABLE IF NOT EXISTS subindices (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    object_idx          INTEGER NOT NULL REFERENCES objects(idx) ON DELETE CASCADE,
    sub_idx             INTEGER NOT NULL,
    name                TEXT NOT NULL,
    data_type_code      INTEGER NOT NULL REFERENCES data_types(code),
    access_rule_id      INTEGER NOT NULL REFERENCES access_rules(id),
    default_value       TEXT NOT NULL DEFAULT '0',
    mandatory           INTEGER NOT NULL DEFAULT 1,
    repeatable_template INTEGER NOT NULL DEFAULT 0,
    UNIQUE (object_idx, sub_idx)
);

CREATE TABLE IF NOT EXISTS enum_values (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    object_idx  INTEGER NOT NULL REFERENCES objects(idx) ON DELETE CASCADE,
    sub_idx     INTEGER,
    raw_value   TEXT NOT NULL,
    label       TEXT NOT NULL,
    UNIQUE (object_idx, sub_idx, raw_value)
);

CREATE VIEW IF NOT EXISTS v_profile_catalog AS
SELECT
    p.code AS profile_code,
    p.name AS profile_name,
    p.device_type_hex,
    c.name AS category_name,
    c.sort_order AS category_order,
    o.idx AS object_idx,
    o.name AS object_name,
    o.description,
    ot.code AS object_type_code,
    ot.name AS object_type_name,
    dt.code AS data_type_code,
    dt.name AS data_type_name,
    dt.bit_length,
    ar.code AS access_code,
    ar.pdo_allowed,
    COALESCE(po.override_pin_side, ar.default_pin_side) AS pin_side,
    po.mandatory,
    o.default_value
FROM profile_objects po
JOIN profiles p      ON po.profile_id = p.id
JOIN objects o       ON po.object_idx = o.idx
JOIN categories c    ON o.category_id = c.id
JOIN object_types ot ON o.object_type_code = ot.code
JOIN access_rules ar ON o.access_rule_id = ar.id
LEFT JOIN data_types dt ON o.data_type_code = dt.code;
"""

@dataclass
class SpecObjectEntry:
    profile_code: int
    category_name: str
    object_idx: int
    object_name: str
    description: str
    object_type_code: int
    object_type_name: str
    data_type_code: Optional[int]
    data_type_name: Optional[str]
    bit_length: int
    access_code: str
    pdo_allowed: bool
    pin_side: str
    mandatory: bool
    default_value: str
