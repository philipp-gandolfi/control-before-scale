-- Every Handoff Has a Home: durable identity store (MODEL reference)
--
-- SQL is the right language for this part: the uniqueness rules below are
-- what survive a restart, a replay or a second process. SQLite is the
-- offline stand-in. The production store is OPEN (owner: IT). The UNIQUE
-- and PRIMARY KEY constraints port to SQL Server or PostgreSQL as written.
-- Timestamps are ISO 8601 UTC text with a Z.

-- Business identity: the order key from Every Order Has a Home.
CREATE TABLE IF NOT EXISTS orders (
    org_id            TEXT NOT NULL,
    namespace         TEXT NOT NULL,
    customer_order_id TEXT NOT NULL,
    facts_json        TEXT NOT NULL,
    facts_hash        TEXT NOT NULL,
    created_at        TEXT NOT NULL,
    PRIMARY KEY (org_id, namespace, customer_order_id)
);

-- Transport identity: one row per customer message, scoped by the verified
-- organization and the intake context. Same ID in another organization is
-- another row.
CREATE TABLE IF NOT EXISTS transport_receipts (
    receipt_id            TEXT PRIMARY KEY,
    org_id                TEXT NOT NULL,
    intake_context        TEXT NOT NULL,
    transport_message_id  TEXT NOT NULL,
    payload_hash          TEXT NOT NULL,
    received_at           TEXT NOT NULL,
    disposition           TEXT NOT NULL CHECK (disposition IN ('created', 'copy', 'amendment', 'held')),
    reason                TEXT,
    order_org_id          TEXT,
    order_namespace       TEXT,
    order_customer_id     TEXT,
    submission_json       TEXT,
    UNIQUE (org_id, intake_context, transport_message_id)
);

CREATE TABLE IF NOT EXISTS amendments (
    amendment_id       TEXT PRIMARY KEY,
    org_id             TEXT NOT NULL,
    namespace          TEXT NOT NULL,
    customer_order_id  TEXT NOT NULL,
    proposed_facts     TEXT NOT NULL,
    proposed_hash      TEXT NOT NULL,
    proposed_at        TEXT NOT NULL,
    status             TEXT NOT NULL CHECK (status IN ('proposed')),
    UNIQUE (org_id, namespace, customer_order_id, proposed_hash)
);

CREATE TABLE IF NOT EXISTS readbacks (
    readback_ref       TEXT PRIMARY KEY,
    org_id             TEXT NOT NULL,
    namespace          TEXT NOT NULL,
    customer_order_id  TEXT NOT NULL,
    reader             TEXT NOT NULL,
    view_org           TEXT NOT NULL,
    entitlement        TEXT NOT NULL,
    facts_hash         TEXT NOT NULL,
    at                 TEXT NOT NULL,
    authorized         INTEGER NOT NULL CHECK (authorized IN (0, 1)),
    reason             TEXT
);

-- Saved: at most one customer receipt per order, and only after an
-- authorized readback.
CREATE TABLE IF NOT EXISTS customer_receipts (
    org_id             TEXT NOT NULL,
    namespace          TEXT NOT NULL,
    customer_order_id  TEXT NOT NULL,
    receipt_id         TEXT NOT NULL UNIQUE,
    saved_at           TEXT NOT NULL,
    readback_ref       TEXT NOT NULL REFERENCES readbacks (readback_ref),
    PRIMARY KEY (org_id, namespace, customer_order_id)
);

CREATE TABLE IF NOT EXISTS acceptances (
    org_id             TEXT NOT NULL,
    namespace          TEXT NOT NULL,
    customer_order_id  TEXT NOT NULL,
    accepted_at        TEXT NOT NULL,
    accepted_by        TEXT NOT NULL,
    quote_id           TEXT NOT NULL,
    quote_edition      INTEGER NOT NULL,
    PRIMARY KEY (org_id, namespace, customer_order_id)
);

-- A booking assigns one partner to one leg of one order. Partner events
-- bind to the order through it.
CREATE TABLE IF NOT EXISTS bookings (
    booking_ref        TEXT PRIMARY KEY,
    org_id             TEXT NOT NULL,
    namespace          TEXT NOT NULL,
    customer_order_id  TEXT NOT NULL,
    leg_id             TEXT NOT NULL,
    partner_id         TEXT NOT NULL,
    confirmed_at       TEXT NOT NULL,
    UNIQUE (org_id, namespace, customer_order_id, leg_id)
);

-- One physical event. The evidence ID is derived from the event, so every
-- path and every replay lands on the same row.
CREATE TABLE IF NOT EXISTS evidence (
    evidence_id        TEXT PRIMARY KEY,
    org_id             TEXT NOT NULL,
    namespace          TEXT NOT NULL,
    customer_order_id  TEXT NOT NULL,
    booking_ref        TEXT NOT NULL,
    leg_id             TEXT NOT NULL,
    equipment_id       TEXT NOT NULL,
    kind               TEXT NOT NULL,
    place              TEXT NOT NULL,
    classifier         TEXT NOT NULL,
    occurred_at        TEXT NOT NULL,
    source             TEXT NOT NULL,
    authorizer         TEXT NOT NULL,
    pod_id             TEXT NOT NULL,
    status             TEXT NOT NULL CHECK (status IN ('verified', 'held', 'planned')),
    reason             TEXT,
    parity_hash        TEXT NOT NULL,
    created_at         TEXT NOT NULL
);

-- Transport observation: one row per partner message per path, kept for
-- audit. Its identity is the authenticated source, the path and the
-- transport message ID.
CREATE TABLE IF NOT EXISTS observations (
    observation_id        TEXT PRIMARY KEY,
    source                TEXT NOT NULL,
    path                  TEXT NOT NULL,
    transport_message_id  TEXT NOT NULL,
    path_ref              TEXT,
    received_at           TEXT NOT NULL,
    payload_hash          TEXT NOT NULL,
    payload_json          TEXT NOT NULL,
    occurred_at_raw       TEXT,
    disposition           TEXT NOT NULL CHECK (disposition IN ('accepted', 'coalesced', 'rejected', 'held', 'planned')),
    reason                TEXT,
    evidence_id           TEXT REFERENCES evidence (evidence_id),
    org_id                TEXT,
    namespace             TEXT,
    customer_order_id     TEXT,
    UNIQUE (source, path, transport_message_id)
);

-- One internally verified milestone per order, leg, container and event kind.
-- Customer visibility and notices require a prebooking customer receipt.
CREATE TABLE IF NOT EXISTS milestones (
    org_id             TEXT NOT NULL,
    namespace          TEXT NOT NULL,
    customer_order_id  TEXT NOT NULL,
    leg_id             TEXT NOT NULL,
    equipment_id       TEXT NOT NULL,
    kind               TEXT NOT NULL,
    evidence_id        TEXT NOT NULL UNIQUE REFERENCES evidence (evidence_id),
    verified_at        TEXT NOT NULL,
    PRIMARY KEY (org_id, namespace, customer_order_id, leg_id, equipment_id, kind)
);

CREATE TABLE IF NOT EXISTS releases (
    org_id             TEXT NOT NULL,
    namespace          TEXT NOT NULL,
    customer_order_id  TEXT NOT NULL,
    kind               TEXT NOT NULL CHECK (kind IN ('customs', 'line', 'terminal')),
    released_at        TEXT NOT NULL,
    reference          TEXT NOT NULL,
    source             TEXT NOT NULL,
    PRIMARY KEY (org_id, namespace, customer_order_id, kind)
);

-- Outbox: written in the same transaction as the fact it announces. The
-- token is the stable retry token. One row per order, kind and subject.
CREATE TABLE IF NOT EXISTS outbox (
    token              TEXT PRIMARY KEY,
    org_id             TEXT NOT NULL,
    namespace          TEXT NOT NULL,
    customer_order_id  TEXT NOT NULL,
    publication_kind   TEXT NOT NULL,
    subject            TEXT NOT NULL,
    evidence_ref       TEXT NOT NULL,
    created_at         TEXT NOT NULL,
    payload_json       TEXT NOT NULL,
    attempts           INTEGER NOT NULL DEFAULT 0,
    dispatched_at      TEXT,
    UNIQUE (org_id, namespace, customer_order_id, publication_kind, subject)
);

CREATE TABLE IF NOT EXISTS work_items (
    work_id            TEXT PRIMARY KEY,
    dedupe_key         TEXT NOT NULL UNIQUE,
    kind               TEXT NOT NULL,
    owner_role         TEXT NOT NULL,
    deputy_role        TEXT NOT NULL,
    org_id             TEXT,
    namespace          TEXT,
    customer_order_id  TEXT,
    detail             TEXT NOT NULL,
    opened_at          TEXT NOT NULL,
    status             TEXT NOT NULL CHECK (status IN ('open', 'closed')),
    closed_at          TEXT,
    resolution         TEXT
);

CREATE TABLE IF NOT EXISTS feeds (
    feed_id            TEXT PRIMARY KEY,
    streak             INTEGER NOT NULL,
    incidents          INTEGER NOT NULL,
    open_incident      TEXT,
    last_result        TEXT NOT NULL,
    last_at            TEXT NOT NULL,
    affected_json      TEXT NOT NULL
);

-- One incident per feed outage, not one per container.
CREATE TABLE IF NOT EXISTS feed_incidents (
    incident_id        TEXT PRIMARY KEY,
    feed_id            TEXT NOT NULL,
    number             INTEGER NOT NULL,
    opened_at          TEXT NOT NULL,
    failures           INTEGER NOT NULL,
    affected_json      TEXT NOT NULL,
    status             TEXT NOT NULL CHECK (status IN ('open', 'closed')),
    closed_at          TEXT,
    UNIQUE (feed_id, number)
);

-- Billing only. No shipping projection reads this table.
CREATE TABLE IF NOT EXISTS invoices (
    org_id             TEXT NOT NULL,
    namespace          TEXT NOT NULL,
    customer_order_id  TEXT NOT NULL,
    invoice_ref        TEXT NOT NULL,
    released_at        TEXT NOT NULL,
    released_by        TEXT NOT NULL,
    PRIMARY KEY (org_id, namespace, customer_order_id, invoice_ref)
);

CREATE TABLE IF NOT EXISTS publication_pauses (
    org_id             TEXT PRIMARY KEY,
    paused_at          TEXT NOT NULL,
    paused_by          TEXT NOT NULL,
    reason             TEXT NOT NULL
);
