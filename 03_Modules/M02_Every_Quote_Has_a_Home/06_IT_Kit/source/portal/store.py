"""Portal tables in the same SQLite file as the C2 and C3 journal."""

from contextlib import closing, contextmanager
from pathlib import Path
import sqlite3


SCHEMA = """
CREATE TABLE IF NOT EXISTS portal_account (
    customer_code TEXT PRIMARY KEY,
    organization TEXT NOT NULL,
    business_area TEXT NOT NULL,
    company TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS portal_account_user (
    customer_code TEXT NOT NULL REFERENCES portal_account(customer_code),
    email TEXT NOT NULL,
    PRIMARY KEY (customer_code, email)
);
CREATE TABLE IF NOT EXISTS portal_guest (
    id TEXT PRIMARY KEY,
    email TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    company TEXT NOT NULL,
    created_at TEXT NOT NULL,
    last_seen_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS portal_challenge (
    id TEXT PRIMARY KEY,
    door TEXT NOT NULL CHECK (door IN ('customer', 'guest')),
    email TEXT NOT NULL,
    customer_code TEXT,
    guest_name TEXT,
    guest_company TEXT,
    code_hash TEXT,
    created_at TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0,
    used_at TEXT
);
CREATE TABLE IF NOT EXISTS portal_session (
    token_hash TEXT PRIMARY KEY,
    door TEXT NOT NULL CHECK (door IN ('customer', 'guest')),
    organization TEXT NOT NULL,
    business_area TEXT NOT NULL,
    email TEXT NOT NULL,
    label TEXT NOT NULL,
    created_at TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    revoked_at TEXT
);
CREATE TABLE IF NOT EXISTS portal_rate_event (
    bucket TEXT NOT NULL,
    at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS portal_rate_event_bucket ON portal_rate_event (bucket, at);
CREATE TABLE IF NOT EXISTS portal_quote_request (
    organization TEXT NOT NULL,
    business_area TEXT NOT NULL,
    idempotency_key TEXT NOT NULL,
    intention_id TEXT NOT NULL,
    door TEXT NOT NULL,
    email TEXT NOT NULL,
    reference TEXT UNIQUE,
    created_at TEXT NOT NULL,
    PRIMARY KEY (organization, business_area, idempotency_key)
);
CREATE TABLE IF NOT EXISTS portal_accept (
    order_reference TEXT PRIMARY KEY,
    quote_reference TEXT NOT NULL,
    organization TEXT NOT NULL,
    business_area TEXT NOT NULL,
    email TEXT NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS portal_lead (
    reference TEXT NOT NULL,
    kind TEXT NOT NULL CHECK (kind IN ('QUOTE', 'ONBOARDING')),
    guest_id TEXT NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY (reference, kind)
);
CREATE TABLE IF NOT EXISTS portal_outbox (
    id TEXT PRIMARY KEY,
    kind TEXT NOT NULL CHECK (kind IN ('CODE', 'QUOTE', 'LEAD', 'ONBOARDING', 'BOOKING')),
    recipient TEXT NOT NULL,
    subject TEXT NOT NULL,
    body TEXT NOT NULL,
    reference TEXT,
    organization TEXT,
    business_area TEXT,
    created_at TEXT NOT NULL,
    state TEXT NOT NULL CHECK (state IN ('PENDING', 'SENDING', 'SENT', 'SEND_UNKNOWN', 'HELD')),
    claimed_at TEXT,
    sent_at TEXT,
    message_id TEXT NOT NULL UNIQUE
);
"""


class PortalStore:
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
