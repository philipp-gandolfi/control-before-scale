"""Persistent ledger for the offline workflow. Each action uses a fresh connection."""

from contextlib import closing, contextmanager
from pathlib import Path
import sqlite3


SCHEMA = """
CREATE TABLE IF NOT EXISTS family (
    id TEXT PRIMARY KEY,
    organization TEXT NOT NULL,
    business_area TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS intention (
    id TEXT PRIMARY KEY,
    family_id TEXT NOT NULL REFERENCES family(id),
    origin TEXT NOT NULL CHECK(origin IN ('initial_quote', 'reoffer')),
    source_reference TEXT REFERENCES edition(reference)
);
CREATE TABLE IF NOT EXISTS edition (
    reference TEXT PRIMARY KEY,
    intention_id TEXT NOT NULL UNIQUE REFERENCES intention(id),
    family_id TEXT NOT NULL REFERENCES family(id),
    version INTEGER NOT NULL,
    input_sha256 TEXT NOT NULL,
    submitted_at TEXT NOT NULL,
    kind TEXT NOT NULL CHECK(kind IN ('firm', 'budget', 'unavailable')),
    accept_by TEXT,
    state TEXT NOT NULL,
    customer_pdf BLOB,
    customer_pdf_sha256 TEXT,
    pricing_snapshot BLOB NOT NULL,
    pricing_snapshot_sha256 TEXT NOT NULL,
    archived_at TEXT,
    published_at TEXT,
    technical_outage INTEGER NOT NULL DEFAULT 0,
    UNIQUE(family_id, version)
);
CREATE TABLE IF NOT EXISTS attempt (
    organization TEXT NOT NULL,
    business_area TEXT NOT NULL,
    id TEXT NOT NULL,
    reference TEXT NOT NULL REFERENCES edition(reference),
    PRIMARY KEY(organization, business_area, id)
);
"""


class QuoteJournal:
    def __init__(self, path: Path):
        self.path = path
        with closing(sqlite3.connect(path)) as connection, connection:
            connection.executescript(SCHEMA)

    @contextmanager
    def transaction(self):
        with closing(sqlite3.connect(self.path, timeout=10)) as connection, connection:
            connection.row_factory = sqlite3.Row
            connection.execute("PRAGMA foreign_keys = ON")
            connection.execute("BEGIN IMMEDIATE")
            yield connection
