"""Every statement of the SQL store, one table per dialect (Design 3.3, 3.4; C5 v3, O16, O28).

Most statements are portable SQL that SQLite and Azure SQL both run. An upsert is an UPDATE and, when it changed no row,
an INSERT, in one transaction; an insert-if-absent is `INSERT ... SELECT ... WHERE NOT EXISTS`. `{lock}` marks the table
reference whose read decides a write: empty on SQLite, where `BEGIN IMMEDIATE` already serializes the writers, and
`WITH (UPDLOCK, HOLDLOCK)` on Azure SQL. There READ COMMITTED SNAPSHOT returns the last committed row without waiting,
so without the hint a second process would decide on what it read before the first one committed; with it, the second
waits for the commit and reads the row (EM14, 2.3). A few statements differ by dialect: the transaction, the first rows
of `due`, the sequence number of an appended filing entry and the database's clock.

Every statement is fixed text. Values are always bound, never formatted in; the only text added at run time is a list
of `?` placeholders for an IN list (ruff S608, bandit B608). The syntax and the names of every T-SQL statement are
checked against `docs/sql/azure-sql.v1.sql` (tests/static/test_tsql.py).
"""

from collections.abc import Mapping

TSQL_LOCK = " WITH (UPDLOCK, HOLDLOCK)"

PORTABLE: Mapping[str, str] = {
    # --- actions (Design 3.3): conditional updates name the status and the fence they expect
    "action.tuple": "SELECT canonical_tuple FROM action{lock} WHERE key_hash = ?",
    "action.insert": (
        "INSERT INTO action (key_hash, canonical_tuple, effect, business_id, target_instance, window_id, key_label, "
        "status, fence, calls, rule_id, rule_version, mode, stage, target_native_id_hash, reconcile_attempts, "
        "reconcile_last_result, created_at, updated_at, lease_until, not_before, payload) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, NULL, ?)"
    ),
    "action.get": (
        "SELECT canonical_tuple, effect, business_id, target_instance, window_id, key_label, status, fence, calls, "
        "rule_id, rule_version, mode, stage, target_native_id_hash, reconcile_attempts, reconcile_last_result, "
        "created_at, updated_at, lease_until, payload, not_before FROM action WHERE key_hash = ?"
    ),
    "action.by_label": "SELECT key_hash FROM action WHERE key_label = ?",
    "action.status": "SELECT status FROM action WHERE key_hash = ?",  # without the payload (C6 v2, the scorecard sweep)
    "action.promote": (
        "UPDATE action SET status = 'intended', mode = ?, stage = ?, payload = ?, updated_at = ? "
        "WHERE key_hash = ? AND status = 'shadow' AND calls = 0"
    ),
    "action.claim": (
        "UPDATE action SET status = 'calling', fence = ?, calls = calls + 1, lease_until = ?, not_before = NULL, "
        "updated_at = ? WHERE key_hash = ? AND status = 'intended' AND fence = ? AND calls = 0"
    ),
    "action.holds": "SELECT status, fence, lease_until FROM action WHERE key_hash = ?",
    "action.release": (
        "UPDATE action SET status = 'intended', calls = 0, lease_until = NULL, not_before = ?, updated_at = ? "
        "WHERE key_hash = ? AND status = 'calling' AND fence = ? AND calls IN (1, 2)"
    ),
    "action.take_over": (
        "UPDATE action SET fence = ?, lease_until = ?, updated_at = ? "
        "WHERE key_hash = ? AND status = 'calling' AND fence = ? AND lease_until < ?"
    ),
    "action.count_call": (
        "UPDATE action SET calls = calls + 1, updated_at = ? "
        "WHERE key_hash = ? AND status = 'calling' AND fence = ? AND calls < 2 AND lease_until > ?"
    ),
    "action.finish": (
        "UPDATE action SET status = ?, target_native_id_hash = ?, reconcile_attempts = ?, reconcile_last_result = ?, "
        "lease_until = NULL, updated_at = ? WHERE key_hash = ? AND status = 'calling' AND fence = ?"
    ),
    "action.held": "SELECT count(*), min(created_at) FROM action WHERE status = 'intended'{where}",
    # --- work items: the decision that commits with its rows; `seq` keeps the order in which they arrived
    "workitem.get": "SELECT doc FROM workitem{lock} WHERE id = ?",
    # `state` repeats the document's; `sweep_at` is when a sweep looks at the item next: a wait's deadline, then the
    # desk lead's time for a client wait, a review item's deadline for the fail-open gate (C6 v1, O30). `sweep_key`
    # names the wait it belongs to; a save of the same wait keeps the sweep's progress (C6 v2, EM22 G-F81)
    "workitem.update": (
        "UPDATE workitem{lock} SET doc = ?, state = ?, "
        "sweep_at = CASE WHEN sweep_key = ? THEN sweep_at ELSE ? END, sweep_key = ? WHERE id = ?"
    ),
    "workitem.insert": "INSERT INTO workitem (doc, state, sweep_at, sweep_key, id) VALUES (?, ?, ?, ?, ?)",
    "workitem.reschedule": "UPDATE workitem{lock} SET sweep_at = ? WHERE id = ?",
    "workitem.keys": "SELECT id FROM workitem ORDER BY seq",
    "workitem.count": "SELECT count(*) FROM workitem",
    # --- the capture journal, dead letters, cursors and crashes (the ports of `emh.inbound.ports`)
    # The journal keys on the SHA-256 of the immutable ID and of the change key: Graph publishes no maximum length for
    # either (EM19 G-F79). Its time anchor is the item's receivedDateTime as Graph gave it (EM20-29).
    "journal.begin": (
        "INSERT INTO journal (mailbox, immutable_id_hash, change_key_hash, received_at, finished) "
        "SELECT ?, ?, ?, ?, 0 WHERE NOT EXISTS "
        "(SELECT 1 FROM journal{lock} WHERE mailbox = ? AND immutable_id_hash = ? AND change_key_hash = ?)"
    ),
    "journal.finished": ("SELECT finished FROM journal WHERE mailbox = ? AND immutable_id_hash = ? AND change_key_hash = ?"),
    "journal.finish": ("UPDATE journal SET finished = 1 WHERE mailbox = ? AND immutable_id_hash = ? AND change_key_hash = ?"),
    # an item the pipeline failed on twice, with what a person needs to find the message (EM20-17)
    "dead_letter.insert": ("INSERT INTO dead_letter (mailbox, folder, immutable_id, received_at, reason) VALUES (?, ?, ?, ?, ?)"),
    "dead_letter.all": "SELECT mailbox, folder, immutable_id, received_at, reason FROM dead_letter ORDER BY seq",
    "cursor.get": "SELECT link FROM delta_cursor WHERE mailbox = ? AND folder = ?",
    "cursor.update": "UPDATE delta_cursor{lock} SET link = ? WHERE mailbox = ? AND folder = ?",
    "cursor.insert": "INSERT INTO delta_cursor (mailbox, folder, link) VALUES (?, ?, ?)",
    "crash.get": "SELECT count FROM crash WHERE mailbox = ? AND folder = ? AND key_hash = ?",
    "crash.update": "UPDATE crash{lock} SET count = count + 1 WHERE mailbox = ? AND folder = ? AND key_hash = ?",
    "crash.insert": "INSERT INTO crash (mailbox, folder, key_hash, count) VALUES (?, ?, ?, 1)",
    # --- delta rounds (C5): a completed round never moves the time back
    "delta.update": "UPDATE delta_run{lock} SET completed_at = ? WHERE mailbox = ? AND folder = ? AND completed_at < ?",
    "delta.insert": (
        "INSERT INTO delta_run (mailbox, folder, completed_at) SELECT ?, ?, ? WHERE NOT EXISTS "
        "(SELECT 1 FROM delta_run{lock} WHERE mailbox = ? AND folder = ?)"
    ),
    "delta.of": "SELECT folder, completed_at FROM delta_run WHERE mailbox = ?",
    # --- the snapshot in force (Design 3.2, EM14 G-F26)
    "snapshot.update": "UPDATE snapshot{lock} SET export = ?, control = ? WHERE environment = ?",
    "snapshot.insert": "INSERT INTO snapshot (environment, export, control) VALUES (?, ?, ?)",
    "snapshot.get": "SELECT export, control FROM snapshot WHERE environment = ?",
    "snapshot.control": "SELECT control FROM snapshot WHERE environment = ?",
    # --- the filing journal (C4, EM03 F08): appended, never changed
    "filing.by_item": (
        "SELECT seq, kind, code, recorded_at, workitem_id, job, mailbox_code, data_type, key_label, ref_hash, supersedes "
        "FROM filing_journal WHERE workitem_id = ? ORDER BY seq"
    ),
    "filing.by_item.current": (
        "SELECT seq, kind, code, recorded_at, workitem_id, job, mailbox_code, data_type, key_label, ref_hash, supersedes "
        "FROM filing_journal WHERE workitem_id = ? "
        "AND seq NOT IN (SELECT supersedes FROM filing_journal WHERE supersedes IS NOT NULL) ORDER BY seq"
    ),
    "filing.by_job": (
        "SELECT seq, kind, code, recorded_at, workitem_id, job, mailbox_code, data_type, key_label, ref_hash, supersedes "
        "FROM filing_journal WHERE job = ? ORDER BY seq"
    ),
    "filing.by_job.current": (
        "SELECT seq, kind, code, recorded_at, workitem_id, job, mailbox_code, data_type, key_label, ref_hash, supersedes "
        "FROM filing_journal WHERE job = ? "
        "AND seq NOT IN (SELECT supersedes FROM filing_journal WHERE supersedes IS NOT NULL) ORDER BY seq"
    ),
    # --- fail-open episodes (M25, EM16 G-F51): one open episode per mailbox
    "episode.open": (
        "INSERT INTO fail_open_episode (mailbox, opened_at) SELECT ?, ? WHERE NOT EXISTS "
        "(SELECT 1 FROM fail_open_episode{lock} WHERE mailbox = ? AND closed_at IS NULL)"
    ),
    "episode.close": (
        # another host's clock may run behind the one that opened it: an episode never closes before it opened
        "UPDATE fail_open_episode SET closed_at = CASE WHEN ? > opened_at THEN ? ELSE opened_at END "
        "WHERE mailbox = ? AND closed_at IS NULL"
    ),
    "episode.all": "SELECT opened_at, closed_at FROM fail_open_episode WHERE mailbox = ? ORDER BY seq",
    # --- the state of the receiving pipeline (C5 v3, O28): hashes, identifiers and codes, never content. An UPDATE
    #     and its INSERT take the same arguments in the same order: the values first, then the key.
    "identity.entries": (
        "SELECT ordinal, workitem_id, kind, fingerprint, collision_id FROM identity_entry{lock} "
        "WHERE value_hash = ? ORDER BY ordinal"
    ),
    "identity.deliveries": (
        "SELECT ordinal, mailbox, immutable_id_hash, received_at FROM identity_delivery{lock} "
        "WHERE workitem_id = ? ORDER BY ordinal"
    ),
    "identity.collision": "UPDATE identity_entry SET collision_id = ? WHERE value_hash = ? AND ordinal = ?",
    "identity.insert": (
        "INSERT INTO identity_entry (value_hash, ordinal, workitem_id, kind, fingerprint, collision_id) VALUES (?, ?, ?, ?, ?, ?)"
    ),
    "identity.delivery": (
        "INSERT INTO identity_delivery (workitem_id, ordinal, mailbox, immutable_id_hash, received_at) VALUES (?, ?, ?, ?, ?)"
    ),
    "identity.keys": "SELECT value_hash FROM identity_entry WHERE ordinal = 0 ORDER BY value_hash",
    "identity.count": "SELECT count(*) FROM identity_entry WHERE ordinal = 0",
    "known.get": "SELECT workitem_id FROM known_delivery{lock} WHERE key_hash = ?",
    "known.update": "UPDATE known_delivery{lock} SET workitem_id = ? WHERE key_hash = ?",
    "known.insert": "INSERT INTO known_delivery (workitem_id, key_hash) VALUES (?, ?)",
    "known.keys": "SELECT key_hash FROM known_delivery ORDER BY key_hash",
    "known.count": "SELECT count(*) FROM known_delivery",
    # A thread entry is written once and never changed (EM19 G-F74): the first message with a Message-ID keeps it, and
    # a read takes no lock, so a reply's view of its thread waits for nobody.
    "thread.get": (
        "SELECT ours, job, workitem_id, owner_ref, mailbox, immutable_id, lines, text_sha256 "
        "FROM thread_entry WHERE message_hash = ?"
    ),
    "thread.insert": (
        "INSERT INTO thread_entry (ours, job, workitem_id, owner_ref, mailbox, immutable_id, lines, text_sha256, "
        "message_hash) SELECT ?, ?, ?, ?, ?, ?, ?, ?, ? WHERE NOT EXISTS "
        "(SELECT 1 FROM thread_entry{lock} WHERE message_hash = ?)"
    ),
    "thread.keys": "SELECT message_hash FROM thread_entry ORDER BY message_hash",
    "thread.count": "SELECT count(*) FROM thread_entry",
    "draft.get": "SELECT count FROM draft_count{lock} WHERE domain_hash = ? AND day = ?",
    "draft.update": "UPDATE draft_count{lock} SET count = ? WHERE domain_hash = ? AND day = ?",
    "draft.insert": "INSERT INTO draft_count (count, domain_hash, day) VALUES (?, ?, ?)",
    "draft.keys": "SELECT domain_hash, day FROM draft_count ORDER BY domain_hash, day",
    "draft.count": "SELECT count(*) FROM draft_count",
    "open_request.get": "SELECT document_type FROM open_request{lock} WHERE workitem_id = ?",
    "open_request.update": "UPDATE open_request{lock} SET document_type = ? WHERE workitem_id = ?",
    "open_request.insert": "INSERT INTO open_request (document_type, workitem_id) VALUES (?, ?)",
    "open_request.keys": "SELECT workitem_id FROM open_request ORDER BY workitem_id",
    "open_request.count": "SELECT count(*) FROM open_request",
    "locator.insert": (  # the first locator stays: an immutable ID does not change, a second write is the same row (C7)
        "INSERT INTO locator (mailbox, id_hash, immutable_id) SELECT ?, ?, ? "
        "WHERE NOT EXISTS (SELECT 1 FROM locator WHERE mailbox = ? AND id_hash = ?)"
    ),
    "locator.get": "SELECT immutable_id FROM locator WHERE mailbox = ? AND id_hash = ?",
}

SQLITE: Mapping[str, str] = {
    "begin": "BEGIN IMMEDIATE",
    "commit": "COMMIT",
    "rollback": "ROLLBACK",
    "action.due": (
        "SELECT key_hash FROM action WHERE effect IN ({kinds}){held} "
        "AND ((status = 'intended' AND (not_before IS NULL OR not_before <= ?)) "
        "OR (status = 'calling' AND lease_until < ?)) ORDER BY created_at, key_hash LIMIT ?"
    ),
    "filing.append": (
        "INSERT INTO filing_journal (kind, code, recorded_at, workitem_id, job, mailbox_code, data_type, key_label, "
        "ref_hash, supersedes) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?) RETURNING seq"
    ),
    "clock": "SELECT strftime('%Y-%m-%dT%H:%M:%f+00:00', 'now')",
    "workitem.due": (
        "SELECT doc FROM workitem WHERE state IN ('waiting_on_us', 'waiting_on_them') AND sweep_at <= ? "
        "ORDER BY sweep_at, seq LIMIT ?"
    ),
    "workitem.review": "SELECT doc FROM workitem WHERE state = 'review' ORDER BY sweep_at, seq LIMIT ?",
    "workitem.page": "SELECT seq, doc FROM workitem WHERE seq > ? ORDER BY seq LIMIT ?",
}

TSQL: Mapping[str, str] = {
    # Sent without parameters, so the driver runs it as a batch and the settings stay for the session: row counts on,
    # since an upsert reads them (EM19, uncertain point 2); a run-time error, 1222 included, ends the whole
    # transaction (EM20-14); a lock waits at most 30 seconds, the wait SQLite's busy timeout allows.
    "session": "SET NOCOUNT OFF; SET XACT_ABORT ON; SET LOCK_TIMEOUT 30000",
    "begin": "BEGIN TRANSACTION",
    "commit": "COMMIT TRANSACTION",
    "rollback": "IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION",  # a deadlock victim's transaction is gone already
    "action.due": (
        "SELECT TOP (?) key_hash FROM action WHERE effect IN ({kinds}){held} "
        "AND ((status = 'intended' AND (not_before IS NULL OR not_before <= ?)) "
        "OR (status = 'calling' AND lease_until < ?)) ORDER BY created_at, key_hash"
    ),
    "filing.append": (
        # OUTPUT is refused on a table with a trigger (error 334); SCOPE_IDENTITY in the same batch names this row. No SET
        # NOCOUNT ON: the store reads past the INSERT's count to the row (`AzureSqlStore._execute`), and the setting
        # would stay for the session and hide the row counts every upsert decides by (EM19, uncertain point 2).
        "INSERT INTO filing_journal (kind, code, recorded_at, workitem_id, job, mailbox_code, data_type, key_label, "
        "ref_hash, supersedes) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?); SELECT CAST(SCOPE_IDENTITY() AS BIGINT)"
    ),
    "clock": "SELECT SYSUTCDATETIME()",
    "workitem.due": (
        "SELECT TOP (?) doc FROM workitem WHERE state IN ('waiting_on_us', 'waiting_on_them') AND sweep_at <= ? "
        "ORDER BY sweep_at, seq"
    ),
    "workitem.review": "SELECT TOP (?) doc FROM workitem WHERE state = 'review' ORDER BY sweep_at, seq",
    "workitem.page": "SELECT TOP (?) seq, doc FROM workitem WHERE seq > ? ORDER BY seq",
}


def table(dialect: Mapping[str, str], lock: str) -> dict[str, str]:
    """The statements of one dialect: the portable ones with its lock hint, then its own."""
    return {name: sql.replace("{lock}", lock) for name, sql in PORTABLE.items()} | dict(dialect)
