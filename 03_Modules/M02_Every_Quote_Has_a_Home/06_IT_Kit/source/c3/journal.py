from c2.journal import QuoteJournal


BOOKING_SCHEMA = """
CREATE TABLE IF NOT EXISTS order_booking (
    reference TEXT PRIMARY KEY,
    quote_reference TEXT NOT NULL UNIQUE REFERENCES edition(reference),
    quote_version INTEGER NOT NULL,
    organization TEXT NOT NULL,
    business_area TEXT NOT NULL,
    shipment_sha256 TEXT NOT NULL,
    purchase_order TEXT,
    accepted_at TEXT NOT NULL,
    state TEXT NOT NULL,
    booking_number TEXT UNIQUE,
    capacity_evidence TEXT,
    UNIQUE (organization, purchase_order)
);
"""

DELIVERY_SCHEMA = """
CREATE TABLE IF NOT EXISTS order_delivery (
    organization TEXT NOT NULL,
    business_area TEXT NOT NULL,
    channel TEXT NOT NULL,
    principal TEXT NOT NULL,
    delivery_id TEXT NOT NULL,
    payload_sha256 TEXT NOT NULL,
    received_at TEXT NOT NULL,
    order_reference TEXT REFERENCES order_booking(reference),
    refusal_status TEXT,
    reason TEXT,
    CHECK (
        (order_reference IS NOT NULL AND refusal_status IS NULL AND reason IS NULL)
        OR (order_reference IS NULL AND refusal_status IS NOT NULL AND reason IS NOT NULL)
    ),
    PRIMARY KEY (organization, business_area, channel, principal, delivery_id)
);
"""

DELIVERY_KEY_WHERE = """
WHERE organization = ? AND business_area = ? AND channel = ? AND principal = ? AND delivery_id = ?
"""

QUOTE_LOOKUP = """
SELECT e.reference, e.version, e.family_id, e.input_sha256, e.kind, e.state,
       e.accept_by, e.archived_at, e.published_at
FROM edition AS e JOIN family AS f ON e.family_id = f.id
WHERE e.reference = ? AND f.organization = ? AND f.business_area = ?
"""


def initialize_bookings(journal: QuoteJournal) -> None:
    with journal.transaction() as db:
        db.execute(BOOKING_SCHEMA)
        db.execute(DELIVERY_SCHEMA)
