# Changelog

## 0.7.0.dev2 · November 30, 2026 · increment C7 v2, review EM25

- **EM25 (Reviewer B), four findings adopted** (README decisions 280 to 283): `DraftWriter` sends the text as `message.body`,
  not `comment`; `ScorecardFileWriter._advance` with `If-Match`, the pointer in `read`, 404 on the mark uncertain;
  `CategoryWriter` writes with `If-Match`, 412 uncertain; `FolderWriter._by_label` ends at the call's deadline,
  `FolderWriter.folder_id` remembers a folder found once; the MODEL tenant with versions, conditional writes and
  Graph's reply quote.

## 0.7.0.dev1 · November 30, 2026 · increment C7 v1, ready for the tenant (review EM24)

- **The effect writers** (README decisions 265 to 271): `emh.adapters.graph.writers` with `Graph`, `CategoryWriter`,
  `MasterCategoryWriter`, `FolderWriter`, `MoveWriter`, `DraftWriter` and `ScorecardFileWriter`, protected by the
  import contract `writers-only-from-the-app`; `emh.app.writers` wires the effects of `EMH_WRITERS` into the outbox
  sweeper; `AppSettings.writers`, `.stages`, `.scorecard_drive`; `limited` and `write` need a writer; Bicep writes
  `EMH_WRITERS`, `EMH_STAGES` and `EMH_SCORECARD_DRIVE`, empty; `draft.status_text`; the draft payload carries its
  language; the `locator` table, `SqlStore.remember` and `.locate`, ADR-020; `docs/tenant-tests.md`.
- **EM24 (Reviewer B), five findings adopted** (decisions 273 to 277): `risk.WEAK` and `PREDICATE` with `_account_changes`;
  the IBAN and predicate phrases; the release lines with their object; `corpus.dsn` without quotes, first failure
  first, `unknown@example.net` for a report without recipients; `Quality.late_backlog` in the stale alarm.
- **The over-caution measure** (decision 272): `Observed.suggested` and the evaluation's `would_link`.
- **A SQLite session that cannot open closes its connection** (decision 279); the two-session test makes the database first.

## 0.6.0.dev3 · November 30, 2026 · increment C6 v3, review EM23

- **EM23 (Reviewer B), thirteen findings adopted** (README decisions 252 to 264): `fresh` needs a plain body and no References
  header (`mime.HEADER_NAMES` keeps `references`); `REF` leaves the French subject prefixes; `risk.ACCOUNT_NOUNS` and
  `CHANGE_WORDS` in one sentence replace the bare account nouns, "can be handed over" goes, handover and German release
  lines come; `corpus.dsn` and the replay's `multipart/report`; `eval-policy.v1.yaml` version 2 with P14 and the party
  test for P09; `evaluate` counts false noise from the state, `status_to_stranger`, `CLOSED = {done}`,
  `Observed.party_jobs` and `.not_a_party`; `evaluation.REALISM_SHA256`; the stale alarm names the run when the export
  fails; a group expansion row is no recipient; `emh baseline` prints no `trace_sha256`.

## 0.6.0.dev2 · November 30, 2026 · increment C6 v2, the dress rehearsal (ENT41, step 2; review EM22)

- **EM22 (Reviewer B), eleven of twelve findings adopted** (README decisions 224 to 235): `state.sweep_key` and the column
  `sweep_key` (`VARCHAR(128)` on Azure SQL, in the UPDATE grant), `workitem.update` keeps `sweep_at` while the key is
  unchanged, the statement `action.status`, `SqlStore.status_of`; the store's `promote` allows the scorecard's effects
  in `report` and `shadow`; `publish.mail_admission`, `promotable`, `promote`; `weeks.reportable` returns every due
  week, `sweeps.WEEKS_PER_RUN`; `scorecard.AT_REPORT`, `Quality.not_fresh`, the all-modes row suppressed with a mode;
  `charter.BASELINE_SPAN` and the charter's checks; `deadlines.desk_lead_at` from the creation; the alarms
  `config.missing`, `charter.invalid`, `deadline.silent` and `scorecard.silent`; `monitor.bicep` heartbeats; the release
  uploads `scorecard.check`; `scorecard.v1` at revision 7. G-F88 is not adopted (O39).
- **`emh eval`** (decisions 241 to 245): `emh.measure.corpus` (seal, contract, stream, MIME), `emh.measure.evaluate`
  (the policy, the observed action, the score, exact bounds), `emh.app.evaluation` (registration, replay, result);
  `config/rules/eval-policy.v1.yaml`; `corpus/realism/SHA256SUMS`.
- **The realism corpus as a regression set** (decisions 246, 247): `tests/eval/test_evaluation.py` pins its figures and
  answers U12 and O14 (closed).
- **Rules changed by EM03** (decisions 236 to 240): `risk.scan` takes a sender domain as a trigger only for a stranger
  to the job; `draft.refusal(party=)` and `not_a_party`; new release and account phrases, German and Portuguese among
  them; `Receiver.own_domains` with the read model's `internal` organizations; `linking.evidence_for(fresh_subject=)`,
  `references.extract(fresh_subject=)`; `workitem.v1` revision 7 in both layers and the rejecting case W33.
- **`emh demo`** (decision 249), **`emh baseline --from-trace`** (decision 250, `emh.measure.baseline`).
- **O17 closed** (decision 248): `corpus/realism/EM03_notifications_v1.json` and
  `tests/eval/test_notification_scenarios.py`.
- The test with two sessions opens both before the lock (decision 251); new open items O39 to O41.

## 0.6.0.dev1 · November 29, 2026 · increment C6 v1, the circle closes (ENT41, step 1)

- **Deadline sweep** (README decisions 208, 209): `WorkItemTable.due`, `.reschedule`, `.in_review`, `.pages` and
  `state.sweep_at`; the columns `state` and `sweep_at` with the index `workitem_sweep` (`ix_workitem_sweep` on Azure
  SQL) and `GRANT UPDATE (doc, state, sweep_at)`; the statements `workitem.due`, `workitem.review`, `workitem.page`
  and `workitem.reschedule`; `deadlines.desk_lead_at` and `deadlines.next_sweep`; `emh.app.sweeps.deadline_sweep`
  and `review_gauges`; the function `deadline_sweeper` (every five minutes) and its Bicep switch; the alarm
  `deadline.backlog` (2); the metrics `emh.sweep.due`, `emh.review.length` and `emh.review.age_s`.
- **IN8 in the page worker** (decisions 211 to 213): `worker.filer`, `filing_context`, `ReviewItems`,
  `Configuration.matrix` and `.rule_version`; `item_steps(file=)`; `FILES` has `filing-matrix.yaml` (seven files);
  `Outcome.internal` and `Outcome.delivered`; `filing.record(items=)` takes any iterable; the release copies seven
  receiving files.
- **Monday Scorecard** (decisions 214 to 222): the package `emh.measure` (`charter`, `weeks`, `scorecard`, `render`,
  `publish`); `config/examples/scorecard-hou01.yaml` (`scorecard.v1-settings`, MODEL); the catalog revision 3 with
  `share_linked_to_job`, `client_waits_overdue`, `requests_escalated`, `review_items_overdue` and `unit: share`;
  `emh.app.sweeps.scorecard_sweep`; the function `scorecard_sweeper` (every ten minutes) and its Bicep switch; the
  alarm `scorecard.stale` (2); the metric `emh.scorecard.recorded`; `emh scorecard check|weeks|show`; the release
  checks and copies `scorecard.yaml` and `metrics.yaml` (`scorecard.check` in SHA256SUMS); the fake
  `ScorecardFileTarget` moves a "latest" pointer forward only.
- **Contract** (decision 210): `validators.scorecard_domain` and the reference build bound every metric but a
  declared ratio (`unit: ratio`); S06 tests a share above one.
- The deadline and scorecard sweepers raise `store.unavailable` when the database is lost during a run; O38.
- `function_app.receiving_path`, `.measurement` and `.readmodel_in_force`; the import-linter layer
  `emh.templates | emh.filing | emh.measure`; new open items O33 to O37; O30 closed.

## 0.5.0.dev5 · November 29, 2026 · increment C5 v5, re-check EM21

- **EM21 (Reviewer B), G-F80 adopted** (README decision 207): `capture.crash_key` is `item:<immutable ID>`; an item's
  failures count per message across change keys, so a poison message that is changed between two attempts is still
  dead-lettered on its second failure. Tests: `tests/fault/test_capture_and_cursor_faults.py`,
  `tests/inbound/test_capture_steps.py`, `tests/store/test_item_transaction.py`.
- EM21 confirms G-F71 to G-F79. Its open points (a connection after a failed COMMIT, `DATE` from mssql-python, the
  stability of `$value`, the CI job on the release's commit) are tests in `ACCEPTANCE.md`; no code change.

## 0.5.0.dev4 · November 29, 2026 · increment C5 v4, reviews EM19 and EM20

- **EM19 (Reviewer B), all nine findings adopted** (README decisions 184 to 193):
  - G-F71: no thread entry for a message past the cap; `Receiver._reread` gives None past the byte or the part cap.
  - G-F72: `mime.BODY_NOT_READ` in the fingerprint of an oversized message.
  - G-F73: `Capture.prepare` and `journal.done`; `Receiver.prefetch`; `worker.item_steps` and `worker.Prefetched`
    (the former `item_handler`); `handlers.guarded` wraps the step. `thread.get` reads without a lock.
  - G-F74: `ThreadMemory.add` keeps the first entry; `ThreadTable` inserts if absent, refuses a replacement and has
    `setdefault`; the statement `thread.update` is gone.
  - G-F75: `GoneError(code)` with Graph's `error.code`; `ITEM_NOT_FOUND`; `RunResult.gone` and the alarm
    `capture.gone` (3).
  - G-F76: `ThreadMemory.view` takes no job, work item or owner from an entry whose text is out of reach.
  - G-F77: `SqlStore.transaction` rolls back when COMMIT fails (`_rollback`).
  - G-F78: `tests/sql/prepare.sql` turns read-committed snapshot on; `tests/sql/runtime_ci.sql` adds
    `emh_ci_runtime` and `emh_ci_reader`; `tests/sql/schema_test.sql` probes every deny by error number;
    `tests/store/test_two_sessions.py`; type lengths and key widths in `tests/static/test_tsql.py`.
  - G-F79: `journal` keyed by `immutable_id_hash` and `change_key_hash`, with `received_at`; `MAX` columns for links,
    IDs and JSON; `hash_key` (formerly `link_hash`); the crash table's `key_hash`.
  - Uncertain points: no `SET NOCOUNT ON` in `filing.append`; the session `SET NOCOUNT OFF; SET XACT_ABORT ON;
    SET LOCK_TIMEOUT 30000`; a write without a row count raises; `state._day` takes a datetime; `emh mime digest`.
- **EM20 (Reviewer A)** (decisions 194 to 206): `emh.ports.store.StoreUnavailableError`, raised by `SqlStore.run` for
  every driver error but integrity and data errors (`unavailable_errors`, `data_errors`), and by
  `AzureSqlStore.connect`; capture keeps the cursor for it and for Graph's transient errors; item-level dead letters
  (`Journal.dead_letter(mailbox, folder, item, reason)`, `RunResult.dead`, `crash_key`; `RunStatus.DEAD_LETTER` is
  gone; `max_page_crashes` counts per item); the alarm `store.unavailable` (1) and `function_app.reach_store`; the
  timer on the store with `EMH_PAGE_WORKER` (setting `page_worker`), `SqlStore.snapshot_control` and
  `worker.readmodel_age`; `emh readmodel load|show`, `emh receiving check`; `worker.manifest` and
  `Configuration.digest`, the log `worker.configuration`; `function_app.receiving_folder`. The schema's roles
  `emh_loader` and `emh_reader`, the views `ops_*`, UPDATE grants by column, `azure-sql.v1.role-member.sql`, and a
  runtime-user script with checks and `WITH OBJECT_ID`. Bicep: backup retention, weekly long-term backups, four metric
  alerts and the codes `sql.storage`, `sql.connection_failed`, `sql.login_failed`, `sql.deadlock`; the output
  `actionGroupId` of the monitor module; the header of the SQL module. `release.yml` carries `receiving/` and
  `receiving.check`. The runbook, the permissions, ADR-019 (accepted, with its data inventory) and `ACCEPTANCE.md`
  (EM20-Q01 to EM20-Q10) are rewritten where EM20 found them unusable.
- New open items O31 (a replay tool for dead letters) and O32 (row-level retention); O29 reconciled with the real-mail
  gate. Nothing in `src/emh/domain` changed; no mutation run.

## 0.5.0.dev3 · November 29, 2026 · increment C5 v3, the store (ENT38)

- **The receiving state in the store** (O28; README decisions 170 to 174): `Receiver`'s six kinds of state in
  `MutableMapping`s; `emh.adapters.sql.state` with `IdentityTable`, `KnownTable`, `ThreadTable`, `WorkItemTable`,
  `DraftCountTable`, `RequestTable` and `receiving_state`; `StateGrowsOnlyError`. `ThreadEntry` gains the mailbox, the
  immutable ID, `lines` and `text_sha256`; the thread memory keys by the Message-ID's SHA-256 and reads a missing text
  through `texts`; `Receiver.mail` and `_reread` (ADR-019). `separate.split` returns `new_lines`; `separate.select`.
  `KnownDeliveries.key`; the draft counter keys the domain's SHA-256. `Capture.atomic`.
- **The store on two databases** (O16; decisions 175 to 179): `emh.adapters.sql.store.SqlStore`, `Result`,
  `SqlJournal`, `SqlCursors`, `SqlFilingJournal`, `SqlEpisodes`, `SqlDeltaRuns` (the `Sqlite*` names stay as aliases);
  `emh.adapters.sql.statements`; `emh.adapters.sql.azure.AzureSqlStore` on mssql-python 1.16.0. The schemas: the
  table `delta_cursor`, `workitem.seq`, the state tables, `VARBINARY(6144)`, the role `emh_runtime` with its grants;
  `docs/sql/azure-sql.v1.runtime-user.sql`. sqlglot 30.35.0 (dev) checks the T-SQL.
- **Wired, off** (decisions 181 and 182): `emh.app.worker`; `delta_page_worker` and `outbox_sweeper` on the store;
  settings `EMH_SQL_SERVER`, `EMH_SQL_DATABASE`, `EMH_RECEIVING_DIR`, `EMH_MODE`; Bicep `pageWorker`, `mode`,
  `receivingDir`, the output `fqdn` of the SQL module. `GraphReader.mime` keeps the head of an oversized message;
  `GoneError` for 404.
- **Tests:** `tests/store` (the conformance suite, the receiving state, the Azure adapter, one item one transaction),
  `tests/static/test_tsql.py`, `tests/release/test_restart_equivalence.py`, `tests/inbound/test_thread_reread.py`,
  `tests/app/test_app_worker.py`; the CI job `sql-server` runs the suite as a login in `emh_runtime`. ADR-019. New
  open item O30; O16 closed in code, O28 closed. Nothing in `src/emh/domain` changed; no mutation run.

## 0.5.0.dev2 · November 29, 2026 · increment C5 v2, reviews EM17 and EM18

- **EM17 (Reviewer B), all ten findings adopted** (README decisions 154 to 163):
  - G-F61: `webhook.RESOURCE` accepts the documented forms; a tenant suffix must be Kinward Freight's.
  - G-F62: `alwaysReady` names `http`. G-F68: `maxAutoLockRenewalDuration` 00:11:00.
  - G-F63: `webhook.tenant` and `webhook.client_state` severity 3; the notice rule with `noticeThreshold`.
  - G-F64: `Set-EmhRbacForApplication` stops on a foreign scope or assignment; the pilot group by DN.
  - G-F65: `probe.rbac` fails with `control_set_empty`. G-F66: no `reauthorize`; one PATCH.
  - G-F67: workspace transformation DCR and `infra/modules/workspace-transforms.bicep`.
  - G-F69: `NEXT` for next links. G-F70: the contract `writers-only-from-the-app` is `protected`.
- **EM18 (Reviewer A)** (decisions 164 to 169): `ConflictError` (409); the keeper's `RETIRE`, `waiting`,
  `unattributed`; `Settings.previous` and `EMH_CLIENT_STATE_SECRET_PREVIOUS`; Bicep `clientStatePrevious`; alarms
  `subscription.conflict`, `subscription.retire_failed`, `queue.dead_letter`; `docs/runbook.md` rewritten;
  `docs/permissions.md` with the federated credentials and the roles of people; `storageDefaultAction` only `Allow`.
- ADR-016, ADR-017 and ADR-018 have addenda. New open item O29 (network isolation).
- Tests: 1,195 (1,158 in C5 v1); branch coverage 100.0% (1942 branches). No mutation run for C5 v2; nothing in
  `src/emh/domain` changed.

## 0.5.0.dev1 · November 29, 2026 · increment C5 v1, operations

- **Webhook and lifecycle** (`src/emh/app/webhook.py`): validation as plain text, clientState per mailbox in constant
  time, tenant and subscription checks, no resource data, 202 or 503; wake-ups on Service Bus, never SQL (ADR-016;
  README decisions 137 to 139).
- **Wake-ups** (`src/emh/app/wake.py`, `ports/queue.py`): `Wake`, `WakeReason`, message IDs from the cause, strict
  decoding.
- **Keeper and writer** (`src/emh/app/subscriptions.py`, `adapters/graph/subscriptions.py`): create, renew, reauthorize,
  lifecycle events, stale generations, subscriptions outside the list; GET, POST and PATCH only; the import-linter
  contract `writers-only-from-the-app` (ADR-017; decisions 140 and 141).
- **Handlers and functions** (`src/emh/app/handlers.py`, `app/function_app.py`, `app/host.json`, `src/emh/app/settings.py`):
  `delta_timer`, `delta_page_worker`, `outbox_sweeper` with the clock probe, the RBAC probe (`src/emh/app/probe.py`);
  worker and sweeper deployed off (decisions 144, 146, 149).
- **Store:** `DeltaRuns`, `MemoryDeltaRuns`, `SqliteDeltaRuns`, the table `delta_run` in both schemas,
  `database_time()`, `RunResult.oldest`.
- **Observability** (`src/emh/obs/`): `redact`, `logs`, `telemetry`, `catalog` with `catalog.yaml`, `alarms`, `metrics`
  (ADR-018; decisions 142 and 143).
- **Infrastructure** (`infra/`), **workflows** (`.github/workflows/`), **Exchange** (`exchange/EmhExchange`),
  `docs/permissions.md`, `docs/runbook.md` (decisions 145, 147, 148, 150, 152).
- **Supply chain** (O4, closed): `uv.lock`, `app/requirements.txt`, `SBOM.cdx.json`, `tools/supply_chain.py`,
  `.gitleaks.toml`; `tools/tests_run.py` runs Bicep, PSScriptAnalyzer, Pester, gitleaks and the supply chain, or the
  Python gates alone with `--python-only` (decision 151).
- **The CLI `emh`** (`src/emh/app/cli.py`) and the entry point in `pyproject.toml`.
- **Layers:** `emh.app` on top, `emh.obs` beside `emh.ports`; `emh.obs` in the no-network contract.
- **New open item O28:** the receiving pipeline's state lives in memory. O19 and O21 in part; O16 open.
- Tests: 1,158 (984 in C4 v2); branch coverage 100.0% (1916 branches) over `src/emh` and `app`. No mutation run for
  C5 v1; nothing in `src/emh/domain` changed.

## 0.4.0.dev2 · November 29, 2026 · increment C4 v2, review EM16

- **EM16 (Reviewer B), all sixteen findings adopted**, four with another fix and one in part (README decisions 121 to 136;
  the count read five in the package of C4 v2):
  - G-F45: a move's absence is not decisive; a lost response never leads to a second move.
  - G-F46: archive exceptions resolve to folder identity; a chosen tag is refused on a managed folder.
  - G-F47, G-F48: remittances are finance's; template version 5 routes the exceptions; a customs hold is
    correspondence; matrix revision 2; the document type `terminal_sheet`.
  - G-F49, G-F50: expired quotes in review stay; `ReviewDecision.security_cleared`.
  - G-F51: `Episodes`, table `fail_open_episode`, `MemoryEpisodes`, `SqliteEpisodes`.
  - G-F52 to G-F54: change stamps, `verify_source` and `import_plan.verify`, volume IDs without the device and with
    confirmed roots, unidentified items never new.
  - G-F55: the T-SQL journal with checks, trigger and grants. G-F56: the wider read-only scan. G-F57: checked
    SharePoint values. G-F58: `filing/invoices.py`; F04 and F07 rewritten. G-F59: a taken filing number is refused.
    G-F60: more EWS patterns, permission IDs.
- EM16 confirms the nine fixes of C3 v3 (G-F36 to G-F44).
- Tests: 984 (958 in C4 v1); branch coverage 100.0% (1642 branches). No mutation run for C4 v2.

## 0.4.0.dev1 · November 29, 2026 · increment C4 v1, filing

- **IN8 proposals** (`filing/propose.py`): records at the job, one per message and per filed attachment, `shadow`
  until ENT2; moves into the default inbox per copy; nothing by rule for spam, review, high risk or unsent mail;
  the quote expiry move and the reversal of any move (README decisions 99 to 110).
- **Filing matrix** (`filing/matrix.py`, `config/examples/filing-matrix.yaml`), **retention and the archive rule**
  (`filing/retention.py`), **routing** (`filing/routing.py`), **review folder and fail-open** (`filing/review_folder.py`).
- **Moves that read first:** the fake `MoveTarget` moves only from where the proposal saw the message, reverses only
  from where the move put it; `CallSupersededError` and the alarm `effect.superseded` in the dispatcher.
- **MODEL template version 4:** `91 Duplicates and noise` under `90 Read later`; auto-replies and delivery reports
  routed there. The pilot configuration names version 4.
- **Read ports:** `ports/docs.py` (eDocs, SharePoint library), `ports/files.py`; `adapters/cargowise/edocs_mock.py`
  (SIMULATION), `adapters/sharepoint/library.py`, `adapters/files/local.py`; `GraphReader.get_json`, GET only.
- **Filing journal:** `ports/journal.py`; table `filing_journal` in both schemas, append-only.
- **PSTs and EWS:** `filing/pst/` (inventory, manifest, import plan, reconciliation), `filing/ews_inventory.py`;
  fakes in `adapters/fakes/filing.py`.
- **Pipeline:** `Outcome.documents`, the type and SHA-256 of each attachment for IN8.
- **Layers:** `emh.filing` beside `emh.templates`; the no-network contract covers filing and the new adapters.
- Tests: 958 (864 in C3 v3), among them the ten filing cases of EM03; branch coverage 100.0% (1606 branches).
  No mutation run for C4 v1; nothing in `src/emh/domain` changed.

## 0.3.0.dev3 · November 29, 2026 · increment C3 v3, re-check EM15

- **EM15 (Reviewer B), all nine new findings adopted** (README decisions 90 to 98):
  - G-F36: after a decisive absence, a second call that cannot be made or is throttled gives the row back; `release`
    takes one or two counted calls.
  - G-F37: give-backs after 429 back off by generation, spread by key hash; a person after eight generations.
  - G-F38: a safe effect keeps its repeat when the target cannot vouch for an absence.
  - G-F39, G-F40: List revisions and moves into template folders wait; waiting rows take no place in a sweep; no
    wait for a row the dispatcher may not claim.
  - G-F41: more address keys; `to` and `from` only with a state. G-F42: `remove`, joined strings, constant names for
    `getattr`. G-F43: `effect.adapter_bug`, one read, no second call. G-F44: `Dispatcher.held()`.
- EM15 confirms twelve fixes of C3 v2 and the reasons for not adopting G-F29 and G-F33.
- `tests/effects/test_em15.py`; `tests/support/dispatch_support.py` holds the helpers of EM14 and EM15.
- Tests: 864 (843 in C3 v2); branch coverage 100.0% (1,332 branches). No mutation run for C3 v3.

## 0.3.0.dev2 · November 29, 2026 · increment C3 v2, review EM14 and own findings C-05 to C-07

- **EM14 (Reviewer B), sixteen of eighteen findings adopted** (README decisions 71 to 89):
  - G-F18: the last check before a call (own row, room in the lease); a row without room goes back untouched; the
    lease holds three call timeouts and the clock skew; `effect.late_result`.
  - G-F19: `absence_is_decisive` per target; a send is never repeated.
  - G-F20: `CallThrottledError`; a wait inside the lease, or the row back to the queue with `not_before`.
  - G-F21, G-F22: the claim asks the admission again; frozen mailboxes; no row without a target is due.
  - G-F23: a row waits for the row it builds on (parent folder, folder, draft).
  - G-F24: content keys refused at any depth of payloads and work items.
  - G-F25, G-F26: `readmodel.unknown_org`; the snapshot in force is stored and restored.
  - G-F27, G-F28, G-F30, G-F31: matrix words without case; one fact per instant; area collisions without case;
    promotion with the new payload.
  - G-F32: adapter faults read like lost responses; one broken row never stops a sweep.
  - G-F34: a successor never repeats a List revision. G-F35: crashes keyed on the link hash in both schemas, which a
    test holds to the same tables and columns.
  - Not adopted: G-F29 and G-F33 (decisions 82 and 83).

- **C-05** (`templates/plan.py`): a Latin letter keeps its base letter in a folder name; an accent falls away, never
  its letter. NFKC, then a small table for the letters Unicode does not decompose (written as escapes), then NFKD
  without the combining marks. A letter of another script falls away; the organization code still names the client.
- **C-06** (`adapters/cargowise/export_reader.py`): exports come into force in the order of their export time, not of
  their arrival. An older export, or another export of the same instant, is rejected with `readmodel.order` and an
  alarm; the same delivery again changes nothing; the same data exported later refreshes the snapshot. An unknown
  offset is read in the branch zone (U16).
- **C-07** (`tests/static/test_never_delete.py`): the delete and write scans see aliases, method references, imports,
  definitions and names in strings, SQL that removes rows or tables, and the Graph paths `/sendMail`,
  `/createReplyAll` and `/createForward`. `getattr`, `setattr` and `delattr` work only on `self`; the package has no
  `eval`, `exec` or `compile`.
- `tests/effects/test_em14.py`: the adopted findings, with Reviewer B's counterexamples adapted.
- Tests: 843 (799 in C3 v1); branch coverage 100.0% (1,316 branches). No mutation run for C3 v2.

## 0.3.0.dev1 · November 29, 2026 · increment C3 v1, effects and templates

- The SQL store on SQLite (`adapters/sql`): actions with their payload and lease, work items, the capture journal and
  cursors; conditional updates on status and generation; no column for a body, an address or a subject. The Azure SQL
  schema is prepared in `docs/sql/azure-sql.v1.sql` (O16).
- The outbox (`effects/outbox.py`): admission by mode, stage and tenant acceptance; one row per key; a shadow row is
  promoted when the mode allows its effect.
- The dispatcher (`effects/dispatch.py`, `effects/fence.py`): Design 3.4, rules 3 to 8; reconcile by the same
  generation; a successor reads first and calls again only where a second call is safe; a late predecessor writes
  nothing; the clock inequality is checked at wiring.
- Lost-response fakes of all 14 dispatchable effects in one shared SQLite world (`adapters/fakes`); Teams has none.
- Two-process tests for every effect (`tests/effects/test_effects_two_process.py`), with the week 50/49 and the
  folder-rename cases of Design 3.4.
- The read-model loader with control file (`adapters/cargowise/export_reader.py`) and the pydantic mirror of
  `readmodel.v1` (`domain/model.py`, O11 closed).
- Notice counting and the matrix check (`notify/count.py`).
- Templates: plan, dry run and apply, drift (`templates/`); O15 for a second rename of a folder.
- Layers: adapters over templates over effects, receiving end and notices over ports over contracts over the domain.
- Tests: 799 (665 in C2 v4); branch coverage 100.0%. No mutation run for C3 v1 yet.

## 0.2.0.dev4 · November 29, 2026 · increment C2 v4, Gandolfi Insight's decision U16

- U16: `timestamps.parse_date_time(value, local_zone=...)` reads `-00:00` as the wall time in the zone of its
  environment and raises `time.unknown_offset` without one; the contract layer checks the format only; the pydantic
  mirror takes the zone from `model.parse(..., local_zone=...)` (validation context); the read model's `exported_at` is
  read in the calendar's zone (`inbound/pipeline.py`).
- ENT29: no further review of C2 v3. O14: Gandolfi Insight's assessment, no disclaimer with a high-risk phrase; no code change.
- ENT30: no mutation run for C2 v4; MUTANTS.md keeps C2 v3's figures.
- Tests: 665 (659 in C2 v3); `tests/unit/test_u16.py`.

## 0.2.0.dev3 · November 29, 2026 · increment C2 v3, re-check EM13

Every finding reproduced on Python 3.13.18 against C2 v2 before it was changed; G-F14 did not reproduce.

- EM13 G-F07: a reply header wrapped over two or three lines is a reply header and cuts the quote; a mid-line marker
  wrapped over a line break makes the message unsplittable (`inbound/separate.py`, `_wrapped_header`).
- EM13 G-F08: inside a line, a reply header counts only with a year or a clock time in it, so `the shipper wrote:` stays
  prose. An HTML alternative that only a mid-line marker made unsplittable is compared with the plain body up to that
  marker (`Parts.inline_head`, `Receiver._compared`); any other unsplittable alternative is still a mismatch.
- EM13 G-F09: a closing with a name on the same line (`Best regards, Nella Vesper`) starts the signature; a name is one
  to six capitalized letter tokens or particles, at most 80 characters, so a sentence after `Thanks,` stays new.
- EM13 G-F10: the prepared German closings include `Viele Grü\u00dfe`, `Liebe/Beste/Herzliche Grü\u00dfe`, `Mit freundlichem
  Gru\u00df`, `Gru\u00df` and `MfG`; they make a message unsplittable like `Mit freundlichen Grü\u00dfen`.
- EM13 G-F11: the high-risk scan also reads every quoted line that no earlier message of the thread holds
  (`separate.unseen`), in the plain part, the HTML alternative and a forward: a bank change behind a quote marker of the
  sender's own reaches a person. What the thread already holds was scanned when it arrived.
- EM13 G-F12: CSS comments and escapes are decoded before hiding is judged (`mime.css_text`); a zero height or width
  with `overflow: hidden` or `clip` hides, inline and in a stylesheet.
- EM13 G-F13: `alt`, `title` and `aria-label` go to `hidden_text`: scanned for high risk, never read for references.
- EM13 G-F15: `keys.job_fact_id` takes visible ASCII only and checks that the whole ID fits `[!-~]{1,256}`.
- EM13 G-F16: the O13 check also flags `__import__`, `import_module`, banned names as strings (`getattr(x, "now")`) and
  monotonic, performance and process clocks, `getrandom`, `token_urlsafe`, `SystemRandom`.
- EM13 G-F17: the forward gate and the EN/ES/FR quote gate also send an HTML form whose line ends only at a `<div>`, so
  a break in the HTML path fails them (checked by removing `div` from the block tags).
- EM13 G-F14 not reproduced: ECMA-262 `$` is the end of input, as `\Z`; three golden vectors added.
- Tests: 659 (627 in C2 v2); `tests/inbound/test_em13.py` holds G-F07 to G-F13 with Reviewer B's controls.

## 0.2.0.dev2 · November 28, 2026 · increment C2 v2, review EM12, finding C-04 and open item O13

- EM12 G-F01: HTML text keeps its line breaks (`inbound/mime.py`), so a reply header inside a paragraph is found; a
  reply header, a forward or original separator, or three header labels inside a line of the new part make the message
  unsplittable (`inbound/separate.py`).
- EM12 G-F02: `mime.parse` keeps the HTML alternative of a plain body (`Parsed.alternative_text`); the pipeline separates
  both and sends the message to a person as `unsplittable` when their new parts name other references or another intent.
- EM12 G-F03: a closing counts with other punctuation after it (`Best regards.`, `Thanks!`); a prepared-language closing
  or disclaimer makes the message unsplittable.
- EM12 G-F04: the high-risk scan reads the new part, the signature, the disclaimer, the HTML alternative and hidden HTML,
  never the quoted history.
- EM12 G-F05: hidden HTML (attributes `hidden`, `aria-hidden="true"`; inline `display: none`, `visibility: hidden`,
  `mso-hide: all`, zero opacity, font size or maximum size) is kept apart (`Parsed.hidden_text`) and never read for
  references; a stylesheet that can hide content by selector stops an automatic link (`Parsed.style_hiding`). Elements
  are tracked on a stack, with the implied end of a paragraph or a list item.
- EM12 G-F06: the release gates assert exactly what they name; the quote, canary and high-risk gates also send the HTML
  shapes; `Outcome.forward_of` names the work item a forward was linked to. Still 17 gates.
- EM12, section 4: `CAT:` with spaces or in lower case is read (`inbound/edge.py`); RFC 5322 comments are removed
  before `dmarc=` is read, and of several DMARC results the worst counts (`inbound/trust.py`).
- C-04: `emh.contracts` reads every pattern as ECMA-262 (`python_pattern`: `$` is the very end, `.` stops at every
  line terminator, engine-dependent constructs are refused) and checks `date` and `date-time` with the RFC 3339 profile of
  the new `domain/timestamps.py`, which the pydantic mirror now calls too (`Rfc3339DateTime`, `Rfc3339Date`). Business IDs
  are `[!-~]{1,256}`. `domain/keys.py` and `domain/window.py` match whole values and ASCII digits only.
- Contracts: Appendix D revision 6 (`tools/build_contracts.py` is `build_contracts_v6.py`): 114 rejecting cases, the 106
  of revision 5 each rejected by the same layer for the same reason, plus 8 for C-04 (A26 to A29, W31, W32, E03, E04);
  65 for the pydantic mirror; the schemas carry `x-revision: 6`. The build carries its own copy of the translation and the
  profile, and a test checks that both agree.
- O13: `tests/static/test_clock_and_randomness.py`: `src/emh` reads neither the clock nor a random source.
- Mutation: 3,448 mutants in `src/emh/domain` (3,306 in C2 v1). The first run left 29 new survivors: 5 killed by new
  tests in `tests/unit/test_c04.py` (offsets with minutes, Python values through the mirror), 24 change only free text.
  A looping mutant of `decode_tuple` ended the second run with signal 9; a fast test in
  `tests/unit/test_o3_mutation_c2.py` now kills it in every run. Final run, the third: 3,171 killed, 277 equivalent
  (44 same behavior, 233 free text), MS 100.0 percent, strict 93.2 percent.
- `PORTING.md`: how to move the code to another language without losing quality, and where a port gains it.
- Tests: 627 (526 in C2 v1): `tests/inbound/test_em12.py` and `tests/unit/test_c04.py` hold every finding as a test
  that failed on C2 v1. `tests/support/mails.py` builds HTML-only messages (`text=None`).

## 0.2.0.dev1 · November 28, 2026 · increment C2 v1, the receiving end, with ENT28 and O10

- The receiving end, IN1 to IN7, in `src/emh/inbound/` (Design v2, sections 2A and 6.7): the security verdict, capture
  with cursor and journal, parsing with hard formats and caps, identity with collisions, forwards, the separation of
  quote, provenance and signature in EN, ES and FR, references, trust, the high-risk scan, intent, owner, deadlines with
  the deadline sweep, follow-up from facts, the quote cycle and draft proposals. Effects are shadow `action.v1` rows only.
- `src/emh/adapters/`: the Graph read adapter on httpx (GET only, immutable IDs, no link off Graph's host) and the
  in-memory journal and cursor store. A Graph fake in `tests/support/graph_fake.py`, from Microsoft's public examples.
- ENT28: `quotes.reminder_dates` adds the reminder two business days before the validity date, in the branch calendar
  (`domain/branch_calendar.py`); once only, never on or before the sending day, to the owner only. Key
  `quote:{no}|reminder:end:{date}`. Template `ocean-import-clerk` version 3 with `reminder_before_end_business_days: 2`;
  version 2 is retired from the package; the pilot configuration binds version 3.
- O10: review reason `security_verdict`; spam and phishing only from the verdict, in the inbox and on the review list,
  never noise, a wait or a link; in the schema, the pydantic model and the pipeline.
- Contracts: Appendix D revision 5 (`tools/build_contracts.py` is `build_contracts_v5.py`): 106 rejecting cases (91 of
  revision 4, each rejected by the same layer for the same reason, plus 10 for ENT28 and 5 for O10); 57 for the pydantic
  mirror. Finding C-03: the schemas now carry `x-revision: 5` (revision 4 said 3). EM06 is no longer an input.
- Gates: the C1 gates stay; new are 17 named release gates, property tests of the quote separation and of event
  sequences, fault injection for capture and cursor, tests for the V1 risks C2 touches, clock tests for the deadline
  sweep, «never delete» as a static test of the adapters, and import-linter with two contracts (`tools/lint_layers.py`,
  a gate in `tools/tests_run.py`). `test_ent26_pareto_properties` runs on hypothesis.
- Static network test: scoped to every module but the Graph adapter, which may import httpx and `urllib.parse` only.
- Mutation: 3,306 mutants in `src/emh/domain` (2,938 in C1 v4). The first run left 53 new survivors: 10 killed by `tests/unit/test_o3_mutation_c2.py`, 42 change only free text, one behaves the same. Final run: 3,053 killed, 253 equivalent (44 same behavior, 209 free text), MS 100.0 percent, strict 93.6 percent. No defect in the domain code.
- Tests: 526 (283 in C1 v4). Packages with exact versions: httpx 0.29.0 (runtime), import-linter 2.17 (dev).
- Domain changes, all for ENT28, O10 or C-03: `branch_calendar.py` (new), `quotes.py`, `keys.py`
  (`quote_reminder_end_id`), `enums.py` (`SECURITY_VERDICT`), `model.py` and `validators.py`. No C1 behavior changed
  otherwise.

## 0.1.0.dev4 · November 28, 2026 · increment C1 v4, open items O1, O2, O3 and O8

- O1: the eleven property tests (15 test cases) are hypothesis strategies. Profile `ci` in tests/conftest.py: derandomized, 200 examples per test, deadline 1 second, no example database; explicit examples for the DST and week-53 minutes, a refused step and one path into each of the ten states. `--hypothesis-profile=dev` runs 2,000 examples. The AWB test checks the exact rule behind its rates.
- O2: branch coverage with coverage.py (`branch = true`), gate `fail_under = 95` in pyproject.toml. tools/tests_run.py fails when the total or the branches alone fall below it and writes the values per module to TESTS_RUN.md: branches 100.0 percent of 512, total 100.0 percent.
- O3: mutation testing with mutmut 3.9.0 on src/emh/domain, gate 80 percent: tools/mutation_gate.py and MUTANTS.md. 2,938 mutants; the first run left 495 alive, each now killed by a new test or explained as equivalent. Final run: MS 100.0 percent, 94.2 percent if free-text mutants counted against it.
- O8: types-PyYAML and types-jsonschema; the mypy override for both libraries is gone, mypy --strict clean on 23 files.
- Dev packages with exact versions in `[project.optional-dependencies] dev`: hypothesis 6.170.23, coverage 7.17.5, mutmut 3.9.0, types-PyYAML 6.0.12.20261122, types-jsonschema 4.26.0.20261006.
- Tests: 283 (196 before). New: tests/unit/test_o3_mutation.py for the survivors of the first mutation run, tests/unit/test_gates.py for the two gates. `make_item` is session-scoped.
- acceptance.csv: one row per gate; the normalization row's configuration key is quoted (its comma split the row in 0.1.0.dev3).
- Tools: tools/linecov.py and linecov.json retired; tools/tests_run.py runs every Python tool with `-I` and takes ruff from its own interpreter; ruff skips `mutants/`.
- The domain is unchanged: no file under src/emh/domain differs from 0.1.0.dev3. No mutation showed a real defect (no finding C-03).

## 0.1.0.dev3 · November 28, 2026 · increment C1 v3, after review EM11

- EM11 G-E01: a token with several matches stores `matched_jobs`, one per match; a linked item must list its job among them. `matches_include_job` is gone.
- EM11 G-E02: a job number with one match resolves only to itself, in the model and in the stored contract.
- EM11 G-E03: a child folder is keyed by a stable purpose (`po`, `shipments`, `pod`, `billing`; `open`, `accepted`, `rejected`, `expired`), never by its position; `template_upgrade_errors` refuses a new version that renames a master category.
- EM11 G-E04, U9: a Teams post is keyed by its work item, like a draft.
- EM11 G-E05: the phone transition and the phone closure come together, in both directions (ENT25).
- EM11 G-E06: a house or master bill is compared without its own label on both sides; `HBL HOU-26-5401` and `HBL-HOU-26-5401` find the real bill.
- EM11 G-E07: reminder days 1 to 364 in the schema, the model and the helper.
- EM11 U10: no folder key reaches area 99; the unmanaged area has no children.
- C-02 and O5: the Unicode 18.0.0 confusables file ships pinned; recognition maps only characters outside ASCII, and drops targets newer than Python's Unicode data, so it stays idempotent on every entry (U6). The skeleton, case-folded, is for domains.
- Tests: the misnamed EM09 tests renamed; the time-zone alias check fails instead of skipping without `tzdata.zi` (escape hatch `EMH_ALLOW_NO_TZDATA=1`).
- Decision U8: only an E2 job number with no match stops a link; other tokens without a match are stored and do not block.
- Contracts: Appendix D, revision 4 (`tools/build_contracts.py` is `build_contracts_v4.py`); 91 rejecting cases.

## 0.1.0.dev2 · November 28, 2026 · increment C1 v2, after review EM09

- EM09 G-C01: every E2 job number must name exactly one job; a token with several matches must include the linked job.
- EM09 G-C02, G-C03, G-C10: report content types only; no rule emits spam or phishing; phrases match whole words.
- EM09 G-C04: a label never eats the start of a longer word.
- EM09 G-C05, G-C06: the party profile needs trust, no high risk and an agreeing thread; folding never suggests a job.
- EM09 G-C07: canonical branch zones only.
- EM09 G-C08: unassigned code points and lower-case job numbers and containers are found as folded, never lost.
- EM09 G-C09: a wait opens only with its deadline; a passed client reply target is a projection (U1).
- EM09 G-C11, G-C12: NFC in the canonical tuple; a corrupt stored tuple is a domain error.
- EM09 G-C13: the property tests check the package's own normalization and the strict rule with unmatched job numbers.
- EM09 U7: a business ID for every effect; only scorecard effects carry a window. Folder and category keys without template version.
- ENT25: `answered_by_phone` closes a client wait (`waiting_on_us -> done`, closure `person_answered_by_phone`).
- ENT26: `domain/client_tier.py`, tiers A to E by Pareto share; template `ocean-import-clerk` version 2.
- ENT27: `domain/quotes.py`; no validity default; review reason `quote_validity_missing`.
- Contracts: Appendix D, revision 3 (`tools/build_contracts.py` is `build_contracts_v3.py`); 79 rejecting cases.
- 179 tests; mypy --strict and ruff clean; line coverage 99.9 percent.

## 0.1.0.dev1 · November 28, 2026 · increment C1, the domain core

- Action key with length-prefixed tuple, SHA-256 primary key and UUIDv5 label; business IDs per effect.
- Window IDs for ISO weeks and days, closed-open, checked for real weeks and zones.
- Normalization with the mixed Unicode profile; confusables loaded from a pinned file.
- Recognizers: ISO 6346, AWB, CargoWise job numbers (format as data), labeled and read-model references.
- Read-model index; evidence levels; the strict link rule; the party profile as a shadow-only suggestion.
- The ordered fact function for work items.
- Rules as data with a closed vocabulary.
- Pydantic models for `action.v1`, `workitem.v1`, `event.v1`; domain validators; the nine schemas of Appendix D, revision 2.
- 123 tests; mypy --strict and ruff clean; line coverage 99.9 percent. Open items O1 to O8 in README.md.
