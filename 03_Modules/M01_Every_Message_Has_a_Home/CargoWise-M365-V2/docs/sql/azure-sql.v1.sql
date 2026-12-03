-- Every Message Has a Home, V2 · the SQL store on Azure SQL (Design 3.3, 3.4; O16, O28) · schema of C5 v4
-- The same tables and columns as src/emh/adapters/sql/schema.sql (SQLite); the static tests compare both, and check
-- the syntax of this file, the legal length of every type, the width of every key, the tables and columns every
-- statement of emh.adapters.sql.statements names, and that the runtime may update exactly the columns they set.
-- Run once, on a database verified empty, by a person in the Entra admin group of the server, with sqlcmd (the GO lines
-- end its batches): docs/runbook.md, "The SQL store". It is a baseline, never run twice: on an error, stop and follow
-- the runbook. The runtime identity never holds DDL rights. Database users join their role with
-- docs/sql/azure-sql.v1.runtime-user.sql and docs/sql/azure-sql.v1.role-member.sql (docs/permissions.md).
-- Still schema v1: C5 v4 changed the text of C5 v3 before any database was made from it (O16 closed in code only).
-- Not run against Azure SQL here: the CI job `sql-server` runs this file and the conformance suite against SQL Server
-- in a container, with read-committed snapshot on as Azure SQL Database has it; the tenant test runs it once against
-- the pilot database (ACCEPTANCE.md).
-- Azure SQL caps a clustered key at 900 bytes (F48): the action's primary key is the SHA-256 of the canonical tuple,
-- and the tuple is stored beside it and compared on every insert. Graph publishes no maximum length for an immutable
-- ID, a change key or a delta link (EM19 G-F79): a key holds their SHA-256, and a column that holds one is MAX.
-- No column holds a message body, a subject, an address or a Message-ID in clear (Design 5.7); what each column holds,
-- and how long, is in docs/adr/ADR-019-no-text-in-the-store.md, "Data inventory".
-- Three roles (docs/permissions.md): emh_runtime, the Function's identity; emh_loader, the export operator, who
-- brings a CargoWise export into force with `emh readmodel load`; emh_reader, on-call, the ops_* views only.
CREATE ROLE emh_runtime;
CREATE ROLE emh_loader;
CREATE ROLE emh_reader;
GO
CREATE TABLE dbo.action (
  key_hash CHAR(64) NOT NULL CONSTRAINT pk_action PRIMARY KEY,
  canonical_tuple VARBINARY(6144) NOT NULL,  -- action.v1 caps canonical_tuple_b64 at 8192 characters: 6144 bytes
  effect VARCHAR(32) NOT NULL,
  business_id VARCHAR(300) NOT NULL,
  target_instance NVARCHAR(256) NOT NULL,
  window_id VARCHAR(80) NOT NULL,
  key_label CHAR(36) NOT NULL,
  status VARCHAR(16) NOT NULL CONSTRAINT ck_action_status
    CHECK (status IN ('shadow', 'intended', 'calling', 'published', 'outcome_unknown', 'reversed')),
  fence BIGINT NOT NULL CONSTRAINT ck_action_fence CHECK (fence >= 0),
  calls TINYINT NOT NULL CONSTRAINT ck_action_calls CHECK (calls BETWEEN 0 AND 2),
  rule_id VARCHAR(64) NOT NULL,
  rule_version VARCHAR(64) NOT NULL,
  mode VARCHAR(8) NOT NULL CONSTRAINT ck_action_mode CHECK (mode IN ('report', 'shadow', 'limited', 'write')),
  stage CHAR(2) NULL CONSTRAINT ck_action_stage CHECK (stage IN ('L1', 'L2', 'L3')),
  target_native_id_hash CHAR(64) NULL,
  reconcile_attempts INT NULL CONSTRAINT ck_action_attempts CHECK (reconcile_attempts >= 0),
  reconcile_last_result VARCHAR(12) NULL
    CONSTRAINT ck_action_last CHECK (reconcile_last_result IN ('present', 'absent', 'unreadable', 'several')),
  created_at DATETIMEOFFSET(6) NOT NULL,
  updated_at DATETIMEOFFSET(6) NULL,
  lease_until DATETIMEOFFSET(6) NULL,
  not_before DATETIMEOFFSET(6) NULL,
  payload NVARCHAR(MAX) NOT NULL CONSTRAINT ck_action_payload CHECK (ISJSON(payload) = 1),
  CONSTRAINT ck_action_published CHECK (status <> 'published' OR target_native_id_hash IS NOT NULL),
  CONSTRAINT ck_action_shadow CHECK (status <> 'shadow' OR calls = 0),
  CONSTRAINT ck_action_calling CHECK (status <> 'calling' OR lease_until IS NOT NULL)
);
CREATE INDEX ix_action_due ON dbo.action (status, lease_until) INCLUDE (created_at, not_before);
CREATE INDEX ix_action_label ON dbo.action (key_label);
CREATE TABLE dbo.workitem (  -- `seq` keeps the order in which work items arrived, for a sweep that sorts by deadline
  seq BIGINT IDENTITY(1, 1) NOT NULL CONSTRAINT pk_workitem PRIMARY KEY,
  id CHAR(36) NOT NULL CONSTRAINT ux_workitem_id UNIQUE,
  doc NVARCHAR(MAX) NOT NULL CONSTRAINT ck_workitem_doc CHECK (ISJSON(doc) = 1),
  state VARCHAR(32) NOT NULL,  -- the document's state, and when a sweep looks at the item next (C6 v1, O30)
  sweep_at DATETIMEOFFSET(6) NULL,
  sweep_key VARCHAR(128) NULL  -- the wait sweep_at belongs to: state, deadline and wait cycle (C6 v2, EM22 G-F81)
);
CREATE INDEX ix_workitem_sweep ON dbo.workitem (state, sweep_at);
CREATE TABLE dbo.journal (  -- one row per item and change: the SHA-256 of its immutable ID and of its change key
  mailbox VARCHAR(32) NOT NULL,
  immutable_id_hash CHAR(64) NOT NULL CONSTRAINT ck_journal_id
    CHECK (immutable_id_hash COLLATE Latin1_General_BIN NOT LIKE '%[^0-9a-f]%'),
  change_key_hash CHAR(64) NOT NULL CONSTRAINT ck_journal_change
    CHECK (change_key_hash COLLATE Latin1_General_BIN NOT LIKE '%[^0-9a-f]%'),
  received_at VARCHAR(64) NOT NULL,  -- receivedDateTime as Graph gave it: the time anchor for retention (EM20-29)
  finished BIT NOT NULL,
  CONSTRAINT pk_journal PRIMARY KEY (mailbox, immutable_id_hash, change_key_hash)
);
CREATE TABLE dbo.dead_letter (  -- an item the pipeline failed on twice, so a person can find it and handle it (EM20-17)
  seq BIGINT IDENTITY(1, 1) NOT NULL CONSTRAINT pk_dead_letter PRIMARY KEY,
  mailbox VARCHAR(32) NOT NULL,
  folder VARCHAR(64) NOT NULL,
  immutable_id VARCHAR(MAX) NOT NULL,
  received_at VARCHAR(64) NOT NULL,
  reason VARCHAR(256) NOT NULL
);
CREATE TABLE dbo.delta_cursor (  -- CURSOR is a reserved word of T-SQL; C5 v3 renamed the table in both schemas
  mailbox VARCHAR(32) NOT NULL,
  folder VARCHAR(64) NOT NULL,
  link NVARCHAR(MAX) NULL,
  CONSTRAINT pk_delta_cursor PRIMARY KEY (mailbox, folder)
);
CREATE TABLE dbo.crash (  -- crashes of an item's pipeline, counted until the second dead-letters it
  mailbox VARCHAR(32) NOT NULL,
  folder VARCHAR(64) NOT NULL,
  key_hash CHAR(64) NOT NULL,  -- the SHA-256 of the message's crash key, its immutable ID (emh.inbound.capture.crash_key)
  count INT NOT NULL CONSTRAINT ck_crash_count CHECK (count >= 1),
  CONSTRAINT pk_crash PRIMARY KEY (mailbox, folder, key_hash)
);
CREATE TABLE dbo.snapshot (
  environment VARCHAR(16) NOT NULL CONSTRAINT pk_snapshot PRIMARY KEY
    CONSTRAINT ck_snapshot_environment CHECK (environment IN ('production', 'fixture')),
  export VARBINARY(MAX) NOT NULL,
  control NVARCHAR(MAX) NOT NULL CONSTRAINT ck_snapshot_control CHECK (ISJSON(control) = 1)
);
CREATE TABLE dbo.filing_journal (  -- C4: metadata only, appended and never changed (EM03 F08)
  seq BIGINT IDENTITY(1, 1) NOT NULL CONSTRAINT pk_filing_journal PRIMARY KEY,
  kind VARCHAR(12) NOT NULL CONSTRAINT ck_filing_kind
    CHECK (kind IN ('proposal', 'kept', 'review', 'decision', 'approval', 'receipt', 'locator', 'correction')),
  code VARCHAR(48) NOT NULL CONSTRAINT ck_filing_code
    CHECK (LEN(code) >= 2 AND code COLLATE Latin1_General_BIN LIKE '[a-z]%' AND code COLLATE Latin1_General_BIN NOT LIKE '%[^a-z0-9_]%'),
  recorded_at DATETIMEOFFSET(6) NOT NULL,
  workitem_id CHAR(36) NULL CONSTRAINT ck_filing_item CHECK (LEN(workitem_id) = 36),
  job VARCHAR(32) NULL CONSTRAINT ck_filing_job CHECK (LEN(job) >= 3 AND job COLLATE Latin1_General_BIN NOT LIKE '%[^A-Z0-9]%'),
  mailbox_code VARCHAR(32) NULL CONSTRAINT ck_filing_mailbox
    CHECK (LEN(mailbox_code) >= 2 AND mailbox_code COLLATE Latin1_General_BIN NOT LIKE '%[^A-Z0-9-]%'),
  data_type VARCHAR(48) NULL CONSTRAINT ck_filing_data_type
    CHECK (LEN(data_type) >= 2 AND data_type COLLATE Latin1_General_BIN NOT LIKE '%[^a-z0-9_]%'),
  key_label CHAR(36) NULL CONSTRAINT ck_filing_label CHECK (LEN(key_label) = 36),
  ref_hash CHAR(64) NULL CONSTRAINT ck_filing_ref CHECK (ref_hash COLLATE Latin1_General_BIN NOT LIKE '%[^0-9a-f]%'),
  supersedes BIGINT NULL CONSTRAINT fk_filing_supersedes REFERENCES dbo.filing_journal (seq),
  CONSTRAINT ck_filing_correction
    CHECK ((kind = 'correction' AND supersedes IS NOT NULL) OR (kind <> 'correction' AND supersedes IS NULL)),
  CONSTRAINT ck_filing_subject CHECK (workitem_id IS NOT NULL OR job IS NOT NULL)
);
CREATE UNIQUE INDEX ux_filing_supersedes ON dbo.filing_journal (supersedes) WHERE supersedes IS NOT NULL;
CREATE INDEX ix_filing_item ON dbo.filing_journal (workitem_id);
CREATE INDEX ix_filing_job ON dbo.filing_journal (job);
GO
-- Append-only in the database itself, as SQLite has it (EM16 G-F55): a trigger refuses every update and removal, and the
-- role of the runtime identity gets INSERT and SELECT only. A correction is a new row that names the one it supersedes,
-- and a row is superseded at most once. CREATE TRIGGER must open its batch, hence the GO lines.
CREATE TRIGGER dbo.tr_filing_journal_append_only ON dbo.filing_journal INSTEAD OF UPDATE, DELETE AS
BEGIN
  THROW 51000, 'the filing journal is append-only', 1;
END;
GO
CREATE TABLE dbo.fail_open_episode (  -- C4 v2 (EM16 G-F51): one open episode per mailbox; closed, never removed
  seq BIGINT IDENTITY(1, 1) NOT NULL CONSTRAINT pk_fail_open_episode PRIMARY KEY,
  mailbox VARCHAR(32) NOT NULL CONSTRAINT ck_fail_open_mailbox
    CHECK (LEN(mailbox) >= 2 AND mailbox COLLATE Latin1_General_BIN NOT LIKE '%[^A-Z0-9-]%'),
  opened_at DATETIMEOFFSET(6) NOT NULL,
  closed_at DATETIMEOFFSET(6) NULL,
  CONSTRAINT ck_fail_open_order CHECK (closed_at IS NULL OR closed_at >= opened_at)
);
CREATE UNIQUE INDEX ux_fail_open_one ON dbo.fail_open_episode (mailbox) WHERE closed_at IS NULL;
CREATE TABLE dbo.delta_run (  -- C5: the last completed delta round per folder, for capture.no_delta and the delta age
  mailbox VARCHAR(32) NOT NULL CONSTRAINT ck_delta_run_mailbox
    CHECK (LEN(mailbox) >= 2 AND mailbox COLLATE Latin1_General_BIN NOT LIKE '%[^A-Z0-9-]%'),
  folder VARCHAR(64) NOT NULL CONSTRAINT ck_delta_run_folder
    CHECK (LEN(folder) >= 1 AND folder COLLATE Latin1_General_BIN NOT LIKE '%[^A-Za-z0-9_-]%'),
  completed_at DATETIMEOFFSET(6) NOT NULL,
  CONSTRAINT pk_delta_run PRIMARY KEY (mailbox, folder)
);
-- C5 v3 (O28): the state of the receiving pipeline between messages. Hashes, identifiers and codes only, never a body,
-- a subject, an address or a Message-ID in clear (Design 5.7, ADR-019): a thread entry names where its message lies and
-- which of its lines V2 counted, and the text is read again from the mailbox when a reply needs it.
CREATE TABLE dbo.identity_entry (
  value_hash CHAR(64) NOT NULL CONSTRAINT ck_identity_value
    CHECK (value_hash COLLATE Latin1_General_BIN NOT LIKE '%[^0-9a-f]%'),
  ordinal INT NOT NULL CONSTRAINT ck_identity_ordinal CHECK (ordinal >= 0),
  workitem_id CHAR(36) NOT NULL CONSTRAINT ux_identity_item UNIQUE,
  kind VARCHAR(24) NOT NULL CONSTRAINT ck_identity_kind CHECK (kind IN ('internet_message_id', 'fingerprint')),
  fingerprint CHAR(64) NOT NULL CONSTRAINT ck_identity_fingerprint
    CHECK (fingerprint COLLATE Latin1_General_BIN NOT LIKE '%[^0-9a-f]%'),
  collision_id CHAR(36) NULL,
  CONSTRAINT pk_identity_entry PRIMARY KEY (value_hash, ordinal)
);
CREATE TABLE dbo.identity_delivery (
  workitem_id CHAR(36) NOT NULL CONSTRAINT fk_identity_delivery REFERENCES dbo.identity_entry (workitem_id),
  ordinal INT NOT NULL CONSTRAINT ck_delivery_ordinal CHECK (ordinal >= 0),
  mailbox VARCHAR(32) NOT NULL CONSTRAINT ck_delivery_mailbox
    CHECK (LEN(mailbox) >= 2 AND mailbox COLLATE Latin1_General_BIN NOT LIKE '%[^A-Z0-9-]%'),
  immutable_id_hash CHAR(64) NOT NULL CONSTRAINT ck_delivery_hash
    CHECK (immutable_id_hash COLLATE Latin1_General_BIN NOT LIKE '%[^0-9a-f]%'),
  received_at DATETIMEOFFSET(6) NOT NULL,
  CONSTRAINT pk_identity_delivery PRIMARY KEY (workitem_id, ordinal),
  CONSTRAINT ux_identity_delivery UNIQUE (workitem_id, mailbox, immutable_id_hash)
);
CREATE TABLE dbo.known_delivery (  -- a forward's quote and attachments, hashed together (ADR-014)
  key_hash CHAR(64) NOT NULL CONSTRAINT pk_known_delivery PRIMARY KEY,
  workitem_id CHAR(36) NOT NULL
);
CREATE TABLE dbo.thread_entry (
  message_hash CHAR(64) NOT NULL CONSTRAINT pk_thread_entry PRIMARY KEY,  -- the SHA-256 of the normalized Message-ID
  ours BIT NOT NULL,
  job VARCHAR(32) NULL CONSTRAINT ck_thread_job CHECK (LEN(job) >= 3 AND job COLLATE Latin1_General_BIN NOT LIKE '%[^A-Z0-9]%'),
  workitem_id CHAR(36) NULL,
  owner_ref CHAR(22) NULL CONSTRAINT ck_thread_owner CHECK (owner_ref COLLATE Latin1_General_BIN LIKE 'staff:%'),
  mailbox VARCHAR(32) NULL CONSTRAINT ck_thread_mailbox
    CHECK (LEN(mailbox) >= 2 AND mailbox COLLATE Latin1_General_BIN NOT LIKE '%[^A-Z0-9-]%'),
  immutable_id VARCHAR(MAX) NULL,
  lines VARCHAR(MAX) NULL CONSTRAINT ck_thread_lines CHECK (lines COLLATE Latin1_General_BIN NOT LIKE '%[^0-9,-]%'),
  text_sha256 CHAR(64) NULL CONSTRAINT ck_thread_text CHECK (text_sha256 COLLATE Latin1_General_BIN NOT LIKE '%[^0-9a-f]%')
);
CREATE TABLE dbo.locator (  -- a copy's immutable ID beside its hash, for the writers that act on it (C7, ADR-019)
  mailbox VARCHAR(32) NOT NULL CONSTRAINT ck_locator_mailbox
    CHECK (LEN(mailbox) >= 2 AND mailbox COLLATE Latin1_General_BIN NOT LIKE '%[^A-Z0-9-]%'),
  id_hash CHAR(64) NOT NULL CONSTRAINT ck_locator_hash CHECK (id_hash COLLATE Latin1_General_BIN NOT LIKE '%[^0-9a-f]%'),
  immutable_id VARCHAR(MAX) NOT NULL,
  CONSTRAINT pk_locator PRIMARY KEY (mailbox, id_hash)
);
CREATE TABLE dbo.draft_count (  -- drafts per sender domain and day; the domain only as its SHA-256
  domain_hash CHAR(64) NOT NULL,
  day DATE NOT NULL,
  count INT NOT NULL CONSTRAINT ck_draft_count CHECK (count >= 0),
  CONSTRAINT pk_draft_count PRIMARY KEY (domain_hash, day)
);
CREATE TABLE dbo.open_request (  -- our request for a document: the type it asked for, until the answer comes
  workitem_id CHAR(36) NOT NULL CONSTRAINT pk_open_request PRIMARY KEY,
  document_type VARCHAR(48) NOT NULL CONSTRAINT ck_request_type
    CHECK (LEN(document_type) >= 2 AND document_type COLLATE Latin1_General_BIN NOT LIKE '%[^a-z0-9_]%')
);
GO
-- On-call reads these views and nothing else (role emh_reader, EM20-11): counts, times and codes, never a locator, a
-- delta link or a hash of a message. The views and the tables have one owner, so a SELECT on a view needs no right on
-- its tables.
CREATE VIEW dbo.ops_progress AS  -- the last completed delta round of each folder
SELECT mailbox, folder, completed_at FROM dbo.delta_run;
GO
CREATE VIEW dbo.ops_journal AS  -- items per mailbox, finished or not, with their oldest and newest receivedDateTime
SELECT mailbox, finished, COUNT_BIG(*) AS items, MIN(received_at) AS first_received, MAX(received_at) AS last_received
FROM dbo.journal GROUP BY mailbox, finished;
GO
CREATE VIEW dbo.ops_actions AS  -- outbox rows by effect, status, mode and calls: in report and shadow, calls stay 0
SELECT effect, status, mode, calls, COUNT_BIG(*) AS actions, MIN(created_at) AS first_created,
  MAX(created_at) AS last_created
FROM dbo.action GROUP BY effect, status, mode, calls;
GO
CREATE VIEW dbo.ops_dead_letters AS  -- what the desk needs to find a message by hand, without its immutable ID
SELECT seq, mailbox, folder, received_at, reason FROM dbo.dead_letter;
GO
CREATE VIEW dbo.ops_store AS  -- the counts of the state, and the snapshot in force with its export time and hash
SELECT
  (SELECT COUNT_BIG(*) FROM dbo.workitem) AS work_items,
  (SELECT COUNT_BIG(*) FROM dbo.identity_entry WHERE ordinal = 0) AS identities,
  (SELECT COUNT_BIG(*) FROM dbo.thread_entry) AS thread_entries,
  (SELECT COUNT_BIG(*) FROM dbo.dead_letter) AS dead_letters,
  (SELECT JSON_VALUE(control, '$.exported_at') FROM dbo.snapshot WHERE environment = 'production') AS snapshot_exported_at,
  (SELECT JSON_VALUE(control, '$.sha256') FROM dbo.snapshot WHERE environment = 'production') AS snapshot_sha256;
GO
-- The role of the runtime identity (docs/permissions.md): it reads every table, inserts where V2 writes, updates only
-- the columns its statements set (EM20-23; a static test derives the lists from emh.adapters.sql.statements), deletes
-- nothing and holds no DDL. Snapshots are read only: the export operator brings one into force (emh_loader). The filing
-- journal is append-only; dead letters, the capture journal's keys and a thread entry are never changed by V2.
GRANT SELECT, INSERT ON dbo.action TO emh_runtime;
GRANT UPDATE (status, mode, stage, payload, updated_at, fence, calls, lease_until, not_before, target_native_id_hash,
  reconcile_attempts, reconcile_last_result) ON dbo.action TO emh_runtime;
GRANT SELECT, INSERT ON dbo.workitem TO emh_runtime;
GRANT UPDATE (doc, state, sweep_at, sweep_key) ON dbo.workitem TO emh_runtime;
GRANT SELECT, INSERT ON dbo.journal TO emh_runtime;
GRANT UPDATE (finished) ON dbo.journal TO emh_runtime;
GRANT SELECT, INSERT ON dbo.dead_letter TO emh_runtime;
GRANT SELECT, INSERT ON dbo.delta_cursor TO emh_runtime;
GRANT UPDATE (link) ON dbo.delta_cursor TO emh_runtime;
GRANT SELECT, INSERT ON dbo.crash TO emh_runtime;
GRANT UPDATE (count) ON dbo.crash TO emh_runtime;
GRANT SELECT ON dbo.snapshot TO emh_runtime;
DENY UPDATE, DELETE ON dbo.filing_journal TO emh_runtime;
GRANT INSERT, SELECT ON dbo.filing_journal TO emh_runtime;
GRANT SELECT, INSERT ON dbo.fail_open_episode TO emh_runtime;
GRANT UPDATE (closed_at) ON dbo.fail_open_episode TO emh_runtime;
GRANT SELECT, INSERT ON dbo.delta_run TO emh_runtime;
GRANT UPDATE (completed_at) ON dbo.delta_run TO emh_runtime;
GRANT SELECT, INSERT ON dbo.identity_entry TO emh_runtime;
GRANT UPDATE (collision_id) ON dbo.identity_entry TO emh_runtime;
GRANT SELECT, INSERT ON dbo.identity_delivery TO emh_runtime;
GRANT SELECT, INSERT ON dbo.known_delivery TO emh_runtime;
GRANT SELECT, INSERT ON dbo.locator TO emh_runtime;
GRANT UPDATE (workitem_id) ON dbo.known_delivery TO emh_runtime;
GRANT SELECT, INSERT ON dbo.thread_entry TO emh_runtime;
GRANT SELECT, INSERT ON dbo.draft_count TO emh_runtime;
GRANT UPDATE (count) ON dbo.draft_count TO emh_runtime;
GRANT SELECT, INSERT ON dbo.open_request TO emh_runtime;
GRANT UPDATE (document_type) ON dbo.open_request TO emh_runtime;
-- The export operator (EM20-10): the snapshot table only, read, inserted and replaced as the loader's checks allow.
GRANT SELECT, INSERT, UPDATE ON dbo.snapshot TO emh_loader;
-- On-call: the views above.
GRANT SELECT ON dbo.ops_progress TO emh_reader;
GRANT SELECT ON dbo.ops_journal TO emh_reader;
GRANT SELECT ON dbo.ops_actions TO emh_reader;
GRANT SELECT ON dbo.ops_dead_letters TO emh_reader;
GRANT SELECT ON dbo.ops_store TO emh_reader;
-- Isolation: READ COMMITTED, which Azure SQL Database runs as read-committed snapshot by default. A conditional UPDATE
-- takes its row lock, and the loser sees @@ROWCOUNT = 0. A read that decides a write carries WITH (UPDLOCK, HOLDLOCK),
-- so a second process waits for the first one's commit (emh.adapters.sql.statements). Never SNAPSHOT isolation: there
-- a conflict raises error 3960 instead of updating no row (EM14, section 2.3). Each session sets NOCOUNT OFF (upserts
-- read the row count), XACT_ABORT ON (a lock timeout, 1222, ends the transaction as a deadlock, 1205, does) and a lock
-- timeout of 30 seconds (EM20-14). No Graph read runs inside a transaction (EM19 G-F73).
-- Times come from the caller (O13), as DATETIMEOFFSET. The one read of the database's clock is the skew probe of C5
-- (O21): SELECT SYSUTCDATETIME().
