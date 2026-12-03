-- The SQL store (Design 3.3, 3.4). SQLite form; docs/sql/azure-sql.v1.sql carries the same tables for Azure SQL.
-- No column holds a message body, a subject, an address or a Message-ID in clear (Design 5.7); the static test reads
-- this file and compares its tables and columns with the Azure SQL schema.
CREATE TABLE IF NOT EXISTS action (
  key_hash TEXT PRIMARY KEY CHECK (length(key_hash) = 64),
  canonical_tuple BLOB NOT NULL,
  effect TEXT NOT NULL,
  business_id TEXT NOT NULL,
  target_instance TEXT NOT NULL,
  window_id TEXT NOT NULL,
  key_label TEXT NOT NULL,
  status TEXT NOT NULL CHECK (status IN ('shadow', 'intended', 'calling', 'published', 'outcome_unknown', 'reversed')),
  fence INTEGER NOT NULL CHECK (fence >= 0),
  calls INTEGER NOT NULL CHECK (calls BETWEEN 0 AND 2),
  rule_id TEXT NOT NULL,
  rule_version TEXT NOT NULL,
  mode TEXT NOT NULL CHECK (mode IN ('report', 'shadow', 'limited', 'write')),
  stage TEXT CHECK (stage IN ('L1', 'L2', 'L3')),
  target_native_id_hash TEXT CHECK (target_native_id_hash IS NULL OR length(target_native_id_hash) = 64),
  reconcile_attempts INTEGER CHECK (reconcile_attempts IS NULL OR reconcile_attempts >= 0),
  reconcile_last_result TEXT CHECK (reconcile_last_result IN ('present', 'absent', 'unreadable', 'several')),
  created_at TEXT NOT NULL,
  updated_at TEXT,
  lease_until TEXT,
  not_before TEXT,
  payload TEXT NOT NULL,
  CHECK (status <> 'published' OR target_native_id_hash IS NOT NULL),
  CHECK (status <> 'shadow' OR calls = 0),
  CHECK (status <> 'calling' OR lease_until IS NOT NULL)
);
CREATE INDEX IF NOT EXISTS action_due ON action (status, lease_until);
CREATE INDEX IF NOT EXISTS action_label ON action (key_label);
CREATE TABLE IF NOT EXISTS workitem (
  seq INTEGER PRIMARY KEY AUTOINCREMENT, id TEXT NOT NULL UNIQUE, doc TEXT NOT NULL, state TEXT NOT NULL, sweep_at TEXT,
  sweep_key TEXT
);
CREATE INDEX IF NOT EXISTS workitem_sweep ON workitem (state, sweep_at);
CREATE TABLE IF NOT EXISTS journal (
  mailbox TEXT NOT NULL,
  immutable_id_hash TEXT NOT NULL CHECK (length(immutable_id_hash) = 64 AND immutable_id_hash NOT GLOB '*[^0-9a-f]*'),
  change_key_hash TEXT NOT NULL CHECK (length(change_key_hash) = 64 AND change_key_hash NOT GLOB '*[^0-9a-f]*'),
  received_at TEXT NOT NULL CHECK (length(received_at) <= 64),
  finished INTEGER NOT NULL CHECK (finished IN (0, 1)),
  PRIMARY KEY (mailbox, immutable_id_hash, change_key_hash)
);
CREATE TABLE IF NOT EXISTS dead_letter (
  seq INTEGER PRIMARY KEY AUTOINCREMENT,
  mailbox TEXT NOT NULL,
  folder TEXT NOT NULL,
  immutable_id TEXT NOT NULL,
  received_at TEXT NOT NULL CHECK (length(received_at) <= 64),
  reason TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS delta_cursor (
  mailbox TEXT NOT NULL,
  folder TEXT NOT NULL,
  link TEXT,
  PRIMARY KEY (mailbox, folder)
);
CREATE TABLE IF NOT EXISTS crash (
  mailbox TEXT NOT NULL,
  folder TEXT NOT NULL,
  key_hash TEXT NOT NULL CHECK (length(key_hash) = 64),
  count INTEGER NOT NULL CHECK (count >= 1),
  PRIMARY KEY (mailbox, folder, key_hash)
);
CREATE TABLE IF NOT EXISTS snapshot (
  environment TEXT PRIMARY KEY CHECK (environment IN ('production', 'fixture')),
  export BLOB NOT NULL,
  control TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS filing_journal (
  seq INTEGER PRIMARY KEY AUTOINCREMENT,
  kind TEXT NOT NULL CHECK (kind IN ('proposal', 'kept', 'review', 'decision', 'approval', 'receipt', 'locator', 'correction')),
  code TEXT NOT NULL CHECK (length(code) BETWEEN 2 AND 48 AND code GLOB '[a-z]*' AND code NOT GLOB '*[^a-z0-9_]*'),
  recorded_at TEXT NOT NULL,
  workitem_id TEXT CHECK (workitem_id IS NULL OR length(workitem_id) = 36),
  job TEXT CHECK (job IS NULL OR (length(job) BETWEEN 3 AND 32 AND job NOT GLOB '*[^A-Z0-9]*')),
  mailbox_code TEXT CHECK (mailbox_code IS NULL OR (length(mailbox_code) BETWEEN 2 AND 32 AND mailbox_code NOT GLOB '*[^A-Z0-9-]*')),
  data_type TEXT CHECK (data_type IS NULL OR (length(data_type) BETWEEN 2 AND 48 AND data_type NOT GLOB '*[^a-z0-9_]*')),
  key_label TEXT CHECK (key_label IS NULL OR length(key_label) = 36),
  ref_hash TEXT CHECK (ref_hash IS NULL OR (length(ref_hash) = 64 AND ref_hash NOT GLOB '*[^0-9a-f]*')),
  supersedes INTEGER UNIQUE REFERENCES filing_journal (seq),
  CHECK ((kind = 'correction') = (supersedes IS NOT NULL)),
  CHECK (workitem_id IS NOT NULL OR job IS NOT NULL)
);
CREATE INDEX IF NOT EXISTS filing_journal_item ON filing_journal (workitem_id);
CREATE INDEX IF NOT EXISTS filing_journal_job ON filing_journal (job);
CREATE TRIGGER IF NOT EXISTS filing_journal_append_only BEFORE UPDATE ON filing_journal
BEGIN SELECT RAISE(ABORT, 'the filing journal is append-only'); END;
CREATE TRIGGER IF NOT EXISTS filing_journal_kept BEFORE DELETE ON filing_journal
BEGIN SELECT RAISE(ABORT, 'the filing journal is append-only'); END;
CREATE TABLE IF NOT EXISTS fail_open_episode (
  seq INTEGER PRIMARY KEY AUTOINCREMENT,
  mailbox TEXT NOT NULL CHECK (length(mailbox) BETWEEN 2 AND 32 AND mailbox NOT GLOB '*[^A-Z0-9-]*'),
  opened_at TEXT NOT NULL,
  closed_at TEXT CHECK (closed_at IS NULL OR closed_at >= opened_at)
);
CREATE UNIQUE INDEX IF NOT EXISTS fail_open_one ON fail_open_episode (mailbox) WHERE closed_at IS NULL;
CREATE TABLE IF NOT EXISTS delta_run (
  mailbox TEXT NOT NULL CHECK (length(mailbox) BETWEEN 2 AND 32 AND mailbox NOT GLOB '*[^A-Z0-9-]*'),
  folder TEXT NOT NULL CHECK (length(folder) BETWEEN 1 AND 64 AND folder NOT GLOB '*[^A-Za-z0-9_-]*'),
  completed_at TEXT NOT NULL,
  PRIMARY KEY (mailbox, folder)
);
-- C5 v3 (O28): the state of the receiving pipeline between messages. Hashes, identifiers and codes only, never a body,
-- a subject, an address or a Message-ID in clear (Design 5.7, ADR-019): a thread entry names where its message lies and
-- which of its lines V2 counted, and the text is read again from the mailbox when a reply needs it.
CREATE TABLE IF NOT EXISTS identity_entry (
  value_hash TEXT NOT NULL CHECK (length(value_hash) = 64 AND value_hash NOT GLOB '*[^0-9a-f]*'),
  ordinal INTEGER NOT NULL CHECK (ordinal >= 0),
  workitem_id TEXT NOT NULL UNIQUE CHECK (length(workitem_id) = 36),
  kind TEXT NOT NULL CHECK (kind IN ('internet_message_id', 'fingerprint')),
  fingerprint TEXT NOT NULL CHECK (length(fingerprint) = 64 AND fingerprint NOT GLOB '*[^0-9a-f]*'),
  collision_id TEXT CHECK (collision_id IS NULL OR length(collision_id) = 36),
  PRIMARY KEY (value_hash, ordinal)
);
CREATE TABLE IF NOT EXISTS identity_delivery (
  workitem_id TEXT NOT NULL REFERENCES identity_entry (workitem_id),
  ordinal INTEGER NOT NULL CHECK (ordinal >= 0),
  mailbox TEXT NOT NULL CHECK (length(mailbox) BETWEEN 2 AND 32 AND mailbox NOT GLOB '*[^A-Z0-9-]*'),
  immutable_id_hash TEXT NOT NULL CHECK (length(immutable_id_hash) = 64 AND immutable_id_hash NOT GLOB '*[^0-9a-f]*'),
  received_at TEXT NOT NULL,
  PRIMARY KEY (workitem_id, ordinal),
  UNIQUE (workitem_id, mailbox, immutable_id_hash)
);
CREATE TABLE IF NOT EXISTS known_delivery (
  key_hash TEXT PRIMARY KEY CHECK (length(key_hash) = 64 AND key_hash NOT GLOB '*[^0-9a-f]*'),
  workitem_id TEXT NOT NULL CHECK (length(workitem_id) = 36)
);
CREATE TABLE IF NOT EXISTS thread_entry (
  message_hash TEXT PRIMARY KEY CHECK (length(message_hash) = 64 AND message_hash NOT GLOB '*[^0-9a-f]*'),
  ours INTEGER NOT NULL CHECK (ours IN (0, 1)),
  job TEXT CHECK (job IS NULL OR (length(job) BETWEEN 3 AND 32 AND job NOT GLOB '*[^A-Z0-9]*')),
  workitem_id TEXT CHECK (workitem_id IS NULL OR length(workitem_id) = 36),
  owner_ref TEXT CHECK (owner_ref IS NULL OR (length(owner_ref) = 22 AND owner_ref GLOB 'staff:*')),
  mailbox TEXT CHECK (mailbox IS NULL OR (length(mailbox) BETWEEN 2 AND 32 AND mailbox NOT GLOB '*[^A-Z0-9-]*')),
  immutable_id TEXT CHECK (immutable_id IS NULL OR length(immutable_id) >= 1),
  lines TEXT CHECK (lines IS NULL OR lines NOT GLOB '*[^0-9,-]*'),
  text_sha256 TEXT CHECK (text_sha256 IS NULL OR (length(text_sha256) = 64 AND text_sha256 NOT GLOB '*[^0-9a-f]*'))
);
CREATE TABLE IF NOT EXISTS locator (  -- a copy's immutable ID beside its hash, for the writers that act on it (C7)
  mailbox TEXT NOT NULL CHECK (length(mailbox) BETWEEN 2 AND 32 AND mailbox NOT GLOB '*[^A-Z0-9-]*'),
  id_hash TEXT NOT NULL CHECK (length(id_hash) = 64 AND id_hash NOT GLOB '*[^0-9a-f]*'),
  immutable_id TEXT NOT NULL CHECK (length(immutable_id) >= 1),
  PRIMARY KEY (mailbox, id_hash)
);
CREATE TABLE IF NOT EXISTS draft_count (
  domain_hash TEXT NOT NULL CHECK (length(domain_hash) = 64 AND domain_hash NOT GLOB '*[^0-9a-f]*'),
  day TEXT NOT NULL CHECK (length(day) = 10),
  count INTEGER NOT NULL CHECK (count >= 0),
  PRIMARY KEY (domain_hash, day)
);
CREATE TABLE IF NOT EXISTS open_request (
  workitem_id TEXT PRIMARY KEY CHECK (length(workitem_id) = 36),
  document_type TEXT NOT NULL CHECK (length(document_type) BETWEEN 2 AND 48 AND document_type NOT GLOB '*[^a-z0-9_]*')
);
