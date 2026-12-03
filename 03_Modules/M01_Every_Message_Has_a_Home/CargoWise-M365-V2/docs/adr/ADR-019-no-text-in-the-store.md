# ADR-019 · No text in the store: earlier texts of a thread are read again from the mailbox (accepted in C5 v4)

- **Status:** proposed in C5 v3; reviewed in EM19 (Reviewer B) and EM20 (Reviewer A); accepted in C5 v4 with the changes below
  (marked C5 v4) and the data inventory at the end. Open: whether Graph gives an unchanged message the same text on
  every read (EM19, uncertain point 1), a tenant test in `ACCEPTANCE.md`.
- **Context:**
  - Design v3, storage (SQL, Blob): no body column; metadata only; the normalized Message-ID only in a protected
    column. Privacy: a body or an address in a log, telemetry or a store is a build-gate failure.
  - The receiving pipeline compares a new part with the earlier messages of its thread (Design 2A.5): a prose line of
    `provenance_min_chars` or more that an earlier message holds is quoted, references are read against the thread, and
    the high-risk scan reads what a sender put under a quote marker that no earlier message holds (EM13 G-F11). In
    memory (C2 to C5 v2) the thread memory kept those texts. O28 moves the pipeline's state into SQL, and the texts
    cannot go with it.
  - Graph gives a message's MIME by its immutable ID for as long as the message is in the mailbox, in any folder of it.
    A move to another mailbox, the online archive included, gives it a new immutable ID.
- **Decision:**
  - A thread entry in the store holds the SHA-256 of the normalized Message-ID as its key, the job, the work item, the
    owner, whether the message is ours, the mailbox and immutable ID it lies at, the lines of it V2 counted and the
    SHA-256 of that text. No text and no Message-ID in clear: the same holds for the identity, which was a hash already.
  - When a reply names the entry, V2 reads the message again (`Receiver._reread`): our own message counts whole, a
    received one with the lines of its new part, which `separate.split` gives as line numbers. The text must have the
    SHA-256 it had: otherwise it is not the text V2 decided on then.
  - A message that is gone (404), past the byte cap or the part cap, changed, or that names no place counts like a
    message V2 never saw, as a message in the archive does (F1): it gives the reply no text, no job (E1), no work item
    and no owner, and its ID is unknown; a reply that quotes it goes to a person with `archived_thread_reference` and
    never links automatically. C5 v4 (EM19 G-F76): before, the job and the owner still came from such an entry.
  - C5 v4 (EM19 G-F71): a message past the cap gets no thread entry at all, since V2 read nothing of it past its
    headers; before, it was kept as a known empty text. Its fingerprint is its sender, recipients, date and subject
    with a fixed marker for the body, the same for every delivery (G-F72).
  - C5 v4 (EM19 G-F74): a thread entry is written once. A second message with the same Message-ID, a collision, keeps
    the first one's locator, as the identity registry keeps its first entry; the table refuses a replacement, and both
    work items go to the review list with `identity_collision`.
  - C5 v4 (EM19 G-F73): the rereads happen before the item's transaction opens. `Receiver.prefetch` asks for the
    reply's thread view outside it, so the mail source reads the earlier texts then; inside the transaction the source
    is sealed and only looks them up. A thread entry another process added in between counts as unknown, the safe
    side. No Graph read runs while the transaction holds its locks.
  - In memory, the offline twin, an entry keeps its text, so the C2 release gates and the demo need no mailbox.
- **Consequences:**
  - A reply costs one Graph read per earlier message of its thread that it names, before its transaction.
  - A person who deletes or edits an earlier message, or moves it to another mailbox, sends later replies of the
    thread to the review list and takes the thread's owner with it. That is the safe side, and the pilot will show how
    often it happens (`ACCEPTANCE.md`). A delete into Deleted Items keeps the immutable ID and changes nothing.
  - If Graph regenerates an unchanged message's MIME so that its text differs, every reread counts as changed and
    every quoting reply goes to the review list. The tenant test with `emh mime digest` decides it before real mail.
  - The restart test runs the C2 release gates with the state in SQL and the receiver built again before every
    message; earlier texts come from a fake mailbox. Both must decide as one long run does.
- **Rejected:** keeping the texts in a protected column, which Design v3 forbids; keeping only a hash of each line,
  which loses the containment test of provenance (a line of the new part inside a longer earlier line); re-deriving a
  received message's new part without its own thread, which can count lines that its sender had quoted; in C5 v4,
  the last writer winning a collided thread entry (G-F74), and reading the earlier texts inside the transaction
  (G-F73).

## Data inventory (C5 v4, EM20-26 to EM20-29)

What V2 keeps, where, and what Kinward Freight decides about it. No column, log or export of V2 holds a message body, a subject,
an address or a Message-ID in clear. Identifiers and hashes can still be personal data where they can be linked to a
person: they are treated as sensitive.

| Where | What it holds | Kind | Time anchor |
|---|---|---|---|
| `dbo.workitem` | a work item as `workitem.v1`: states, job, owner (`staff:` reference), deadlines, deliveries with the immutable ID's SHA-256, review reason; since C6 v1 its state again and `sweep_at`, when a sweep looks at it next; since C6 v2 `sweep_key`, the state, the deadline in UTC and the round, so that a save keeps the time a sweep set (EM22 G-F81) | document of codes, times and hashes; `refuse_content` checks it | its history's times |
| `dbo.action` | proposals and their lifecycle: key hash, canonical tuple (business ID, target instance, window), status, mode, payload (`{"text_id": ...}`); since C6 v1 the payload of `scorecard.publish` holds the scorecard document and its page, counts per team and class with no person, and IN8's rows the immutable ID of the copy to move; since C6 v2 a sweep's proposal names its copy by mailbox code and the immutable ID's SHA-256 | hashes, codes, times; team-level counts | `created_at` |
| `dbo.journal` | one row per captured item and change: the mailbox, the SHA-256 of the immutable ID and of the change key, finished | hashes, codes | `received_at` (Graph's receivedDateTime) |
| `dbo.dead_letter` | an item V2 failed on twice: the mailbox, folder, immutable ID, received time and reason | identifier in clear, so a person can find the message | `received_at` |
| `dbo.delta_cursor` | each folder's delta link | Graph URL with its token: a credential for that folder's changes, sensitive | none; replaced by the next round |
| `dbo.crash` | crash counts of messages, by the SHA-256 of their key, the immutable ID (C5 v5) | hashes, counts | none |
| `dbo.snapshot` | the CargoWise export in force and its control document | business data of the export (jobs, organizations, phone references), no mail | `exported_at` |
| `dbo.thread_entry` | per Message-ID's SHA-256: job, work item, owner, mailbox, immutable ID, lines and the text's SHA-256 | identifier in clear (the locator), hashes | none in the row; its work item's times |
| `dbo.identity_entry`, `dbo.identity_delivery` | the Message-ID's SHA-256 or the fingerprint; deliveries by mailbox and the immutable ID's SHA-256 | hashes, codes | `received_at` of the delivery |
| `dbo.known_delivery`, `dbo.draft_count`, `dbo.open_request` | a forward's hashed key; drafts per sender domain's SHA-256 and day; the document type V2 asked for | hashes, counts, codes | the day; the work item |
| `dbo.filing_journal`, `dbo.fail_open_episode`, `dbo.delta_run` | filing metadata (append-only), review episodes, the last completed round | codes, hashes, times | `recorded_at`, `opened_at`, `completed_at` |
| backups of the database | all of the above, for `sqlBackupRetentionDays` (default 35); weekly long-term backups only if `sqlLongTermWeeklyRetention` says so (default none) | copies | the backup time |
| SQL audit (Log Analytics, `SQLSecurityAuditEvents`) | sign-ins and, with Azure's default action groups, the text of each batch with its parameters: the same hashes, identifiers and documents as the tables | log | the workspace's retention (`retentionDays`, MODEL 30) |
| Application Insights | V2's own telemetry after redaction (ADR-018): codes, mailbox codes, counts, hashes; the Functions host's request records without their query | log | the workspace's retention |

**Not a records system.** V2's store is operational state. Shipment records stay in CargoWise and mail stays in
Exchange; a hash or a Graph locator in V2 neither is a required record nor preserves a message that later becomes
unavailable. Whether 49 CFR 371.3 (property brokers, three years), 46 CFR 515.33 (ocean freight forwarders, five
years) or a litigation hold (Federal Rule 37(e)) applies to the pilot, and where the authoritative records are, is
Kinward Freight Records' and Legal's decision; a hold is applied in Exchange and CargoWise, and extends to V2's database, logs
and exports when Legal says so (EM20-27, EM20-Q08).

**Access and deletion requests.** Work item IDs, `staff:` references, immutable IDs and hashes can link to a person.
Kinward Freight Privacy decides whether California (Civil Code 1798.105, 1798.110, 1798.140) or Texas (Business and Commerce
Code chapter 541) rules apply to the pilot, verifies a requester and decides. The DBA finds linked rows by work item
ID, mailbox, the SHA-256 of a Message-ID or of an immutable ID, read-only; a deletion goes through the runbook's
approval row for rows of the database, never through the runtime. A restore brings deleted rows back: the deletions
recorded since the recovery point are applied again before the cutover (runbook, The SQL store, step 12) (EM20-28).

**Retention.** C5 has no row-level expiry (O32). For the pilot, Kinward Freight approves an end-of-pilot review and the
environment's disposition (database, backups, workspace), with Legal's sign-off and any hold. Row-level expiry later
needs a reviewed migration and a DBA-run job, because deleting deduplication state changes capture: a journal row
removed means its item is handled again when a resynchronization delivers it, and an identity row removed means a
second delivery becomes a new work item. The time anchors in the table above are what such a job would use; deletion
rights stay outside the runtime's role (EM20-29, EM20-Q09).
