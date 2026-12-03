# ACCEPTANCE · increment C7 v2

Every function of C1 to C7 v2, with its source path, configuration key, tests, required tenant or CargoWise data and
known limits, is listed in `acceptance.csv` (Engineering Standard v2, section 7). Kinward Freight's acceptance status is `open`
for all of them.

- **C2 still touches no tenant.** The Graph read adapter exists and is tested only against the Graph fake, built from
  Microsoft's public examples, with no recordings. It reads; nothing is sent, moved or deleted. It is accepted with one
  pilot mailbox (Design 5.6) once T3 (RBAC for Applications) has passed.
- **Simulated:** nothing is marked `SIMULATION` in C2; there is no vendor stub. The in-memory journal and cursor store
  stand in for Azure SQL until increment C3.

## MODEL values that Kinward Freight or the tenant confirms

Each is configuration, not code. Until it is confirmed, the MODEL value stands and the function stays `open`.

| Setting | File and key | MODEL value | Who confirms | Question |
|---|---|---|---|---|
| tenant boundary for trust | `receiving-hou01.yaml` `own_authserv_id` | `mx.kinward-model.example.org` | IT of Kinward Freight, tenant test T28 (EM08-Q15) | Which `Authentication-Results` header does Exchange Online add for inbound mail, and do inbound copies survive? |
| security verdict header | `inbound/edge.py`, topmost `X-Forefront-Antispam-Report` | categories after Microsoft's public header documentation | IT of Kinward Freight, T28 | Is the topmost copy always the tenant's own? |
| internal domains | `receiving-hou01.yaml` `internal_domains` | `kinward-model.example.org` | IT of Kinward Freight | Which domains does Kinward Freight send from? |
| public suffixes | `receiving-hou01.yaml` `public_suffixes` | `example.com`, `example.net`, `example.org` | Kinward Freight, with the Public Suffix List | May the list be vendored and pinned like the Unicode file? |
| minimum quote for forwards | `receiving-hou01.yaml` `forward_min_quote_chars` | 200 | realism corpus (C6), then Kinward Freight | |
| provenance span | `receiving-hou01.yaml` `provenance_min_chars` | 64 (Design 2A.5) | realism corpus (C6) | |
| classes that open «they wait for us» | `receiving-hou01.yaml` `they_wait_classes` | status inquiry, document request, change request, quote request, booking | desk lead HOU-01 | Which classes does a client expect an answer to? |
| review list deadline | `receiving-hou01.yaml` `review_deadline_business_hours` | 8 | desk lead HOU-01 | |
| draft rate limit | `receiving-hou01.yaml` `draft.per_sender_per_day` | 3 per sender domain and day | desk lead HOU-01 | |
| portal hint in drafts | `receiving-hou01.yaml` `draft.portal_hint_url` | `https://portal.kinward-model.example.org/track` | Kinward Freight | Which tracking address do clients get? |
| client assignment and rotation | `receiving-hou01.yaml` `owner` | two MODEL clients, three MODEL staff references | CargoWise (W21) | |
| quote markers and disclaimers | `quote-markers.yaml` | EN, ES, FR active; DE, PT prepared | realism corpus (C6), desk | Which languages does HOU-01 receive? |
| requested document names | `inbound/followup.py` `DOCUMENT_NAMES` | six MODEL types, the terminal sheet of EM03 F07 among them | CargoWise document types (W2) | |
| exception routes | `ocean-import-clerk.v5.yaml` `routing` | delays, damages, demurrage to `2 Shipments`; a customs hold to `40 Customs and compliance` (EM16 G-F48) | desk lead HOU-01 | Where does the desk want exception mail? |
| persistent file IDs | `filing/pst/inventory.py` `metadata(persistent=…)` | no root confirmed: every volume is keyed by its path | IT of Kinward Freight (O24) | Which shares keep a file's ID across a remount? |
| branch holidays | not in the calendar contract (O12) | none | Kinward Freight HOU-01 | Which days are not business days? Until then a holiday counts as a business day, for deadlines and for ENT28. |
| reminder before the validity end | `ocean-import-clerk.v3.yaml` `quotes.reminder_before_end_business_days` | 2 (ENT28) | decided by Gandolfi Insight | – |
| hidden HTML | `inbound/mime.py` `hides`, `_CSS_HIDING` | `hidden`, `aria-hidden="true"`; inline `display: none`, `visibility: hidden`, `mso-hide: all`, zero opacity, font size or maximum size; a stylesheet that can hide content stops an automatic link (EM12 G-F05) | realism corpus (C6) | Which hiding do real messages of HOU-01 use (U14)? |
| plain and HTML alternatives | `inbound/pipeline.py` | the new parts of both must name the same references and give the same intent (EM12 G-F02) | realism corpus (C6), desk lead HOU-01 | How often do the two parts of a real message name different references? |
| closings | `quote-markers.yaml` `closing` | the MODEL list; other punctuation after a closing is tolerated (EM12 G-F03) | realism corpus (C6), desk | Which other closings does HOU-01 receive? |
| pilot and control mailboxes | `infra/params/*.bicepparam` `mailboxes`, `controlMailboxes`; `EMH_MAILBOXES`, `EMH_CONTROL_MAILBOXES` | MODEL codes with MODEL directory IDs | IT of Kinward Freight (T3) | Which shared mailboxes form the pilot, and which mailbox proves the refusal? |
| notification host | `EMH_PUBLIC_URL` | the Function app's own host name | IT of Kinward Freight | May Graph call the default host name, or is there a custom domain or gateway in front? The validation must still answer within 10 s. |
| subscription lifetime and renewal | `src/emh/app/subscriptions.py` `KeeperSettings` | 3 days, renewed within 36 hours | the keeper's tenant test | |
| freshness window | `src/emh/app/handlers.py` `Mailboxes.delta_window` | 30 minutes | desk lead HOU-01 | How long may a mailbox go without a delta run before someone is called? |
| clock skew | `src/emh/app/handlers.py` `MAX_SKEW_S` | 2 s, the lease inequality's assumption | IT of Kinward Freight (O21) | |
| on-call address and backlog | `alertEmail`, `backlogThreshold` per environment | MODEL addresses; 50 held rows (dev, test), 25 (prod) | IT of Kinward Freight | Who is on call, and how many held rows are too many? |
| SQL administrators and firewall | `sqlAdminGroupName`, `sqlAdminGroupObjectId`, `sqlFirewallRules` | a MODEL group and ID; no firewall rule | IT of Kinward Freight | |
| client-state secret | Key Vault secrets `emh-client-state` and, during a rotation, `emh-client-state-previous` | none in the package; at least 32 characters | IT of Kinward Freight | Who rotates it, and how often (runbook)? |
| notice threshold | `noticeThreshold` per environment | 20 repeats of one code within an hour | IT of Kinward Freight | When should a repeated notice page someone? |
| retirement of an old subscription | `src/emh/app/subscriptions.py` `RETIRE` | 1 hour (Graph's minimum is 45 minutes) | the keeper's tenant test | |
| database backups | `sqlBackupRetentionDays`, `sqlLongTermWeeklyRetention` (`main.bicep`) | 35 days of point-in-time restore on zone-redundant storage; no weekly long-term backups | IT of Kinward Freight; Records and Legal for the long-term (EM20-Q09, EM20-Q10) | How much data may a restore lose, how long may it take, and is a regional outage covered? |
| database alerts | `storageAlertPercent`, `connectionFailedThreshold` (`infra/modules/sql.bicep`) | 80 percent of the data space; 5 failed connections of one kind in 15 minutes; any deadlock within an hour, as a notice | IT of Kinward Freight with on-call (EM20-Q05) | Which thresholds page someone, and who verifies recovery? |
| receiving configuration | `receiving/` of the tagged commit; `receivingDir`; `emh receiving check` | none in the package: the MODEL examples stay in `config/examples` | the configuration's owner at Kinward Freight signs its digest (EM20-Q04) | Who owns the seven files (since C6 v1 with the filing matrix) and signs the digest the change record names? |
| the timer watching the store | `EMH_PAGE_WORKER`, from `pageWorker` | `false` until the worker is switched on | IT of Kinward Freight | |

## Tenant tests that C2's functions wait for

- T3: a call to a mailbox outside the pilot is refused after the RBAC propagation time.
- T28 (EM08-Q15): the trusted `Authentication-Results` and `X-Forefront-Antispam-Report` headers, also for journal
  reports and connector mail. EM12 adds two questions: does Exchange Online ever write a space after `CAT:` (V2 now
  reads it either way), and can the tenant's own topmost `Authentication-Results` carry a second `dmarc=` inside a
  comment (V2 now removes comments and lets the worst result count)? On a message whose sender forged both headers,
  which copy is index 0 in `$value`?
- EM05-Q03 and EM08-Q14: before drafts leave the proposal stage (L2, C3).
- O14 (EM13 G-F11): Gandolfi Insight's assessment is that Kinward Freight's signature has no disclaimer with a high-risk phrase; the
  realism corpus in C6 confirms it. V2 scans a quoted line the thread does not hold.
- U16: a CargoWise export or event written with `-00:00` is read in the branch zone; confirm with Kinward Freight's IT that the
  export's times are branch local time when they carry no offset.
- One pilot mailbox: delta per folder, immutable IDs, `syncStateNotFound` and throttling behave as the fake does.

## Quality gates (C7 v2)

The full table is in `README.md`, section Gates, and the real output of every gate in `TESTS_RUN.md`.

| Gate | Result (November 30, 2026) | Threshold |
|---|---|---|
| tests | 1,486 passed (C6 v2: 1,477) | all |
| branch coverage, coverage.py, `src/emh` and `app` | branches 100.0 percent (2456 of 2456), total 100.0 percent | 95 percent, both |
| mutation score, mutmut on `src/emh/domain` | not run since C2 v3 (ENT30); C2 v3: MS 100.0 percent, strict 93.1 percent | 80 percent |
| mypy --strict; ruff check and format | clean, 125 files; clean, 255 files | clean |
| import-linter; Bicep; PSScriptAnalyzer and Pester | 3 contracts kept; no warning; no finding, 20 tests passed | all |
| gitleaks, pip-audit, bandit; requirements and SBOM | none; 44 packages with hashes, matching `uv.lock` | none; match |
| T-SQL without SQL Server | 80 T-SQL statements parsed and checked against the schema; SQLite compiles its 79 | all |
| contracts | 115 rejecting cases rejected (66 by the pydantic mirror too); 14 examples valid | all |
| the evaluation of the realism corpus | no harmful error (n = 181, 57, 7; no draft and no closed wait); accuracy 86 of 193 (policy version 2); over-caution 70 of 161 | harmful: 0 |

The release gates for the receiving end are named tests in `tests/release/test_release_gates.py`; the V1 risks C2
touches are in `tests/v1risks/`, fault injection for capture and cursor in `tests/fault/`, the clock tests of the
deadline sweep in `tests/clock/`, the two-process tests per effect in `tests/effects/`, the sweeps and the scorecard in
`tests/app/test_app_sweeps.py` and `tests/measure/` (C6 v1), the evaluation against the realism corpus, the baseline and
the notification scenarios in `tests/eval/` (C6 v2). The holdout's one measurement waits for Gandolfi Insight's OK.

## Increment C3: effects and templates (C3 v3)

Every function below is built and tested against fakes; none is accepted in Kinward Freight's tenant. Each needs the tenant
test of Design 5.10 before its stage is switched on; the configuration contract refuses a stage whose test has not
passed. The rows are also in `acceptance.csv`.

| Function | Where | Tenant or CargoWise test that accepts it | Status |
|---|---|---|---|
| SQL store | `adapters/sql/sqlite.py`; `docs/sql/azure-sql.v1.sql` | the two-process tests against Azure SQL (O16, C5) | OPEN |
| outbox and admission | `effects/outbox.py` | the configuration contract with the tenant results (Design 5.10) | OPEN |
| dispatcher, fencing, reconcile | `effects/dispatch.py`, `effects/fence.py` | per target, with the real adapter (below) | OPEN |
| category on a message (L1) | fake `CategoryTarget` | T25, EM08-Q02: concurrent edits keep other labels | OPEN |
| master categories | fake `MasterCategoryTarget` | T25: names reconcile by name | OPEN |
| folders and renames (L3) | fake `FolderTarget` | T26 and the property written in the creating call | OPEN |
| moves (L3) | fake `MoveTarget` | a clean shadow run; `parentFolderId` read first | OPEN |
| drafts (L2) | fake `DraftTarget` | EM05-Q03, EM08-Q14: the token survives every client and send route | OPEN |
| List items | fakes `ListCreateTarget`, `ListReviseTarget` | EM05-Q02, EM08-Q08: simultaneous creates leave one item | OPEN |
| scorecard file | fake `ScorecardFileTarget` | the SharePoint path per week (EM08-Q19) | OPEN |
| scorecard mail draft and send | fakes `DraftTarget`, `MailSendTarget` | the lost-response test on the service mailbox (P1, EM08-Q14) | OPEN |
| eDocs attach | fake `EdocsTarget`, SIMULATION | W3, EM08-Q13 | SIMULATION |
| read-model loader | `adapters/cargowise/export_reader.py` | the export definition and a sample (W2, W2a, EM08-Q11); U16 | OPEN |
| notice counting | `notify/count.py` | the matrix confirmed by the CargoWise administrator (W8); N01 to N20 (O17) | OPEN |
| template plan, apply, drift | `templates/` | W21 (the desk's client list); T25, T26 | OPEN |
| admission at the claim, frozen mailboxes | `effects/dispatch.py` | the configuration in force per sweep (O19, C5) | OPEN |
| 429 and `Retry-After` | `effects/dispatch.py`; `ports/effects.py` `CallThrottledError` | what each real target returns when throttled (O18) | OPEN |
| the snapshot in force | `adapters/sql/sqlite.py` `snapshot`; `adapters/cargowise/export_reader.py` `restore` | Azure SQL (O16) | OPEN |

**What every real target must show before its stage is switched on (O18, EM14):**

- how long after a call its effect can still be invisible to the read it is reconciled with, measured in a loop on a
  pilot mailbox or site (`visibility_seconds`)
- whether an absent read after that window proves the call did not take effect (`absence_is_decisive`); a search index
  or a filter on an extended property may lag
- the timeout after which the adapter aborts a call and a read (`call_timeout_seconds`), and what a 429 returns; the
  adapter raises `CallThrottledError` only for a request the target did not process (EM15)
- the clock offset of the hosts, against the 2 s the lease inequality assumes (O21)
- for moves, that every request carries `Prefer: IdType="ImmutableId"`; a read of a message ID that is not found is
  unreadable, never absent
- for folders, which status Graph returns for a sibling with the same display name, and whether names differ by case
- for master categories, whether names are unique without case

## Increment C4: filing (C4 v2)

Every function below is built and tested against fakes and MODEL data. In the pilot, V2 files nothing but moves in
`limited` L3: records stay `shadow` until ENT2, controlled documents are only proposed, no PST is imported. The ten
filing cases of EM03 are the acceptance tests of the filing matrix (Design 4.1); Records Management signs the
classes, and Kinward Freight's compliance sets their lengths. The rows are also in `acceptance.csv`.

| Function | Where | Tenant, CargoWise or Kinward Freight test that accepts it | Status |
|---|---|---|---|
| IN8 record proposals | `filing/propose.py` | ENT2 and W3, EM08-Q13: the eDocs interface | OPEN |
| IN8 moves (L3) | `filing/propose.py`; fake `MoveTarget` | a clean shadow run; `parentFolderId` read first; T26 | OPEN |
| filing matrix | `filing/matrix.py`; `filing-matrix.yaml` | Records Management signs the classes; F01 to F10 | OPEN |
| retention and the archive rule | `filing/retention.py` | each pilot mailbox's MRM policy inspected (EM08-31, EM08-Q05) | OPEN |
| review folder and decisions | `filing/review_folder.py`; template version 4 | the desk lead of HOU-01 agrees to `91 Duplicates and noise` | OPEN |
| fail-open | `filing/review_folder.py` `FailOpen`; table `fail_open_episode` | the review-list deadline of the desk (M25); Azure SQL (O16) | OPEN |
| AP versions | `filing/invoices.py` | AP of Kinward Freight decides the current version (EM03 F04) | OPEN |
| eDocs read port | `ports/docs.py`; `adapters/cargowise/edocs_mock.py` | W3, EM08-Q13 | SIMULATION |
| SharePoint library reader | `adapters/sharepoint/library.py`; `GraphReader.get_json` | the library's columns and approval field (O25); `Sites.Selected` | OPEN |
| controlled documents | `filing/controlled.py` | document control of HOU-01 (O23) | OPEN |
| filing journal | `ports/journal.py`; `filing_journal` | Azure SQL with append-only grants (O16) | OPEN |
| PST inventory | `filing/pst/inventory.py`; `adapters/files/local.py` | IT runs it read-only on the shares; owners on Windows (O26) | OPEN |
| PST import plan and reconciliation | `filing/pst/import_plan.py`, `reconcile.py`, `manifest.py` | an approved PST lister (O24); the Purview import service | OPEN |
| EWS inventory | `filing/ews_inventory.py` | IT's export of app registrations; the script shares | OPEN |

**What C4's tenant tests must show (with O18):**

- a move of a message that a person filed elsewhere in the meantime is refused without a write, and so is a reversal
  of a message a person moved on; the read of a message ID that is not found is unreadable
- whether a move can be made conditional (`If-Match` with the `changeKey`), what an unknown destination returns, and
  whether a person's drag in Outlook in a shared mailbox keeps the immutable ID (EM16, O18)
- the folder property of a template folder is found after a person renamed the folder (T26)
- the library returns one item per document-control number and its versions; a version waiting for approval is not
  current
- the PST inventory changes nothing on the share: no timestamp, no lock left behind

## Increment C5: operations (C5 v5)

Every function below is built and tested without Azure: the app against fakes of Graph, Service Bus and the database,
Bicep compiled and linted, the PowerShell module against stand-ins for the Exchange cmdlets. None is accepted in
Kinward Freight's tenant or subscription. Since C5 v3 the page worker and the sweeper are wired to the SQL store; they stay
deployed off (`OFF`, Bicep `pageWorker`) until the CI job `sql-server` is green, the database tests below have passed
in a test environment with synthetic mail, and lines 9 to 11 of the runbook's "Before the pilot" hold. The rows are
also in `acceptance.csv`.

| Function | Where | Tenant or Azure test that accepts it | Status |
|---|---|---|---|
| webhook and lifecycle endpoint | `src/emh/app/webhook.py`; `app/function_app.py` | Graph's validation within 10 s and 202 within 3 s on a pilot mailbox; a forged clientState refused | OPEN |
| wake-ups and the queue | `src/emh/app/wake.py`; `ServiceBusWakeQueue` | duplicate detection drops a repeated cause; one session per mailbox | OPEN |
| keeper and subscription writer | `src/emh/app/subscriptions.py`; `adapters/graph/subscriptions.py` | create, renew, reauthorize on a pilot mailbox; the lifecycle events arrive; a mailbox outside the pilot is refused (T3) | OPEN |
| delta timer and freshness | `src/emh/app/handlers.py` `delta_timer`; table `delta_run` | Azure SQL (O16) | OPEN |
| SQL store on Azure SQL | `src/emh/adapters/sql/store.py`, `azure.py`, `statements.py`; `docs/sql/azure-sql.v1.sql` | the CI job `sql-server` green; the schema and the runtime user in the pilot database; the conformance suite against it once | OPEN |
| receiving state in the store | `src/emh/adapters/sql/state.py`; ADR-019 | the database tenant tests of the runbook: one work item per message across mailboxes, a re-read thread, a deleted earlier message to review, a restart between messages | OPEN |
| one item, one transaction | `src/emh/inbound/capture.py` `Capture.atomic` | a stopped host in the middle of a page in test: no half item, the retry is new | OPEN |
| Graph reads before the item's transaction (C5 v4) | `src/emh/app/worker.py` `item_steps`, `Prefetched`; `Receiver.prefetch`; `Capture.prepare` | the lock held by the DBA for 40 seconds in test: the item waits, fails with `store_unavailable` and is handled once on the next wake-up | OPEN |
| a dead letter per message (C5 v4, v5) | `src/emh/inbound/capture.py`; table `dead_letter` | a poison MODEL message in test: dead-lettered with its received time on the second failure, also when it is flagged between the two (EM21 G-F80); the page goes on, the desk finds it in Outlook | OPEN |
| the database out of reach (C5 v4) | `StoreUnavailableError`; `app/function_app.py` `reach_store`; alarm `store.unavailable` | a firewall rule removed for ten minutes in test: the alarm reaches the on-call phone, capture resumes from its cursor, nothing is dead-lettered | OPEN |
| the timer on the store (C5 v4) | `app/function_app.py` `delta_timer`; `worker.readmodel_age`; `EMH_PAGE_WORKER` | with the worker on in test, `capture.no_delta` for a mailbox without a round and `readmodel.stale` for an old snapshot; with it off, neither | OPEN |
| loading the read model (C5 v4) | `emh readmodel load`, `emh readmodel show`; role `emh_loader` | the export operator brings a MODEL export into force in the test database as themselves, a refused export leaves it in force, `--verify` passes after a restart | OPEN |
| the receiving configuration's digest (C5 v4) | `emh receiving check`; `worker.manifest`; `release.yml`; log `worker.configuration` | the digest the owner signed equals the one the deployed worker logs | OPEN |
| on-call's views and the roles (C5 v4) | `docs/sql/azure-sql.v1.sql` views `ops_*`; roles `emh_loader`, `emh_reader`; `azure-sql.v1.role-member.sql` | the schema checks of the runbook on the test database; `schema_test.sql` in the CI job | OPEN |
| backups and restore (C5 v4) | `infra/modules/sql.bicep`; runbook, The SQL store, step 12 | a timed point-in-time restore of the test database, cut over and resumed with the runbook's checks | OPEN |
| database alerts (C5 v4) | `infra/modules/sql.bicep` `metricAlerts` | each rule fires once in test and reaches the on-call address | OPEN |
| page worker | `src/emh/app/worker.py`; `app/function_app.py` `delta_page_worker` | the rows above; Kinward Freight's receiving configuration; then one pilot mailbox in `report` | OFF |
| outbox sweeper and clock probe | `src/emh/app/handlers.py` `outbox_sweeper` | the store; the skew on the pilot hosts (O21) | OFF |
| redaction and telemetry | `src/emh/obs/` | a query over a pilot day in Application Insights finds no field outside the catalog | OPEN |
| alarm catalog and rules | `src/emh/obs/catalog.yaml`; `infra/modules/monitor.bicep` | each rule fires once in test and reaches the on-call address | OPEN |
| infrastructure | `infra/` | what-if and deploy in a test subscription; the role assignments as in `docs/permissions.md` | OPEN |
| workflows | `.github/workflows/` | a run in Kinward Freight's GitHub with OIDC; the job `sql-server` green | OPEN |
| Exchange module | `exchange/EmhExchange` | every function with `-WhatIf` in the tenant, then by IT; T3 | OPEN |
| RBAC probe | `src/emh/app/probe.py`; `ops/rbac-probe` | 409 before the RBAC propagation, 200 after, 409 without a control mailbox | OPEN |
| rotation of the clientState secret | `src/emh/app/webhook.py` `Settings.previous`; keeper `RETIRE` | a planned rotation in test: no refused notification, every mailbox subscribed again within about 70 minutes | OPEN |
| request URLs without the validation token | `infra/modules/monitor.bicep` (DCR); `workspace-transforms.bicep` | a stored validation request in test holds no `validationToken`, also after a second deployment | OPEN |
| supply chain | `uv.lock`, `SBOM.cdx.json`, `tools/supply_chain.py` | Kinward Freight's own scanners agree with the SBOM | OPEN |
| CLI `emh` | `src/emh/app/cli.py` | none for the commands that read files; `readmodel` as in its row above | OPEN |
| runbook and permissions | `docs/runbook.md`, `docs/permissions.md` | IT of Kinward Freight walks every procedure in test; EM18 | OPEN |

**What C5's tenant tests must show:**

- Graph validates the notification URL within its 10 seconds after a cold start, with the instance kept ready
- no notification arrives for a mailbox outside the RBAC scope, and a subscription for it is refused (T3)
- `reauthorizationRequired` arrives before a subscription's access ends, and reauthorizing works with the app's rights
- a retry of Graph after the ten-minute duplicate window becomes a second wake-up, and the delta run makes it harmless
- Application Insights holds no address, subject or body after a pilot day
- the clock offset of the Function hosts against Azure SQL (O21)
- the `resource` string of a real `created` notification for a subscription on `users/{id}/mailFolders('inbox')/messages`
  (EM17 UNCERTAIN; V2 accepts the documented forms, decision 154)
- the `resource` that `GET /subscriptions` returns for such a subscription (EM17 UNCERTAIN; decision 165)
- whether Graph answers a second subscription of the same resource and change type with 409, as documented, or
  creates it (decision 164)
- whether the deployment accepts `alwaysReady` `http` and keeps one instance on the HTTP group (G-F62)
- whether the timer runs on one instance when the host cannot take its storage lock on Flex Consumption (EM17 UNCERTAIN)
- `Get-MessageTraceV2` and `Set-OwaMailboxPolicy -OutlookDataFile` on the pinned module version (EM17 UNCERTAIN)

**What C5's database tests must show** (runbook, Tenant tests; EM19, EM20-13, EM21):

- the CI job `sql-server` runs the schema with read-committed snapshot on, the deny probes as a user in `emh_runtime`
  alone, and `tests/store` as a login in `emh_runtime` and `emh_loader`, all green on the release's commit
- the schema runs once into the verified empty test database, with 16 tables, 5 views, 3 roles and the column grants
  of `docs/permissions.md`; the runtime user is bound to the identity's object ID and its SID is the client ID
- the Function app signs in with `ActiveDirectoryMsi` through Kinward Freight's network path (O29 or Security's exception) and
  logs `worker.done`; the packaged driver loads on a cold start
- `DATETIMEOFFSET` and `DATE` values come back from mssql-python as the instants and days they were, an UPDATE reports
  its row count after a filing entry in the same session, and an explicit transaction on the autocommit connection is
  invisible to a second session until it commits (EM19, uncertain points 2 to 4; the CI job covers them on SQL Server)
- a COMMIT whose session the CI job kills is rolled back, and the next item runs on a connection of its own without an
  error (EM21, uncertain point 2)
- two test mailboxes that receive the same message at once give one work item with two deliveries
- a reply to an earlier message is read again and decides like the first; after the earlier message became unreadable
  for the runtime (moved to another mailbox, or edited), the next reply goes to review with
  `archived_thread_reference`; how often that happens in the pilot
- one unchanged message read twice through `$value` gives the same `text_sha256` and `fingerprint`
  (`emh mime digest`; EM19, uncertain point 1)
- the longest immutable ID, change key and delta link the tenant returns (EM19, uncertain point 5); the store takes
  any length since C5 v4, so this is a record, not a gate
- a stopped host in the middle of a page leaves no half item; a lock held for 40 seconds makes the item wait and
  succeed on the next wake-up; a firewall rule removed for ten minutes raises `store.unavailable` and nothing is
  dead-lettered
- after a test day with unique MODEL markers in body, subject, sender and Message-ID, no table export and no audit
  record holds a marker in clear or base64
- a timed point-in-time restore, cut over and resumed

## Increment C7: the effect writers (C7 v1)

C7 v1 is built and tested without a tenant, against a MODEL Graph behind `httpx.MockTransport` and the dispatcher's
lost-response rules. Each writer is accepted by its tenant test in `docs/tenant-tests.md` and only then switched on
(`EMH_WRITERS`). The rows are also in `acceptance.csv`.

| Function | Where | Test in Kinward Freight's environment that accepts it | Status |
|---|---|---|---|
| categories on a copy | `src/emh/adapters/graph/writers.py` `CategoryWriter`; the locator | tenant test `category.set`, `category.remove`, G1 to G5 | OPEN |
| master categories | `MasterCategoryWriter` | tenant test `category.ensure` | OPEN |
| template folders | `FolderWriter` | tenant test `folder.ensure`, `folder.rename` | OPEN |
| moves and their reversal | `MoveWriter` | tenant test `folder.move`, `folder.move.reverse` | OPEN |
| reply drafts | `DraftWriter`; `src/emh/app/writers.py` `composer` | tenant test `draft.create`, the property after a send | OPEN |
| the scorecard's page | `ScorecardFileWriter` | tenant test `scorecard.publish` | OPEN |
| switching on per effect | `src/emh/app/settings.py`; `infra/` `writers`, `stages`, `scorecardDrive` | runbook, Mode change: one effect on, then off again, in a test environment | OPEN |
| the over-caution measure | `src/emh/measure/evaluate.py` `would_link` | the steward reads it in `emh eval` and EM06b's measurement | OPEN |

## Increment C6 v2: the dress rehearsal and the evaluation (C6 v2)

C6 v2 is built and tested without a tenant: the realism corpus and its read model, MODEL configuration, no database.
Its functions are accepted on Kinward Freight's side with Kinward Freight's own data, and the holdout's one measurement runs after
Gandolfi Insight's OK (README decision 245). The rows are also in `acceptance.csv`.

| Function | Where | Test in Kinward Freight's environment that accepts it | Status |
|---|---|---|---|
| the evaluation | `src/emh/measure/evaluate.py`, `corpus.py`; `src/emh/app/evaluation.py`; `emh eval`; `config/rules/eval-policy.v1.yaml` | the steward runs `emh eval --corpus realism` on the release's commit and gets the pinned figures; the result names no person | OPEN |
| the holdout's one measurement | `emh eval --register`, `emh eval --corpus holdout --registration` | Reviewer B's seal checked; the registration filed before the run; the figure recorded before `divergences.json` is opened (Design 6.6) | OPEN, after Gandolfi Insight's OK |
| the rules EM03 changed | `src/emh/inbound/risk.py`, `draft.py`, `pipeline.py`; `src/emh/domain/linking.py`; `workitem.v1` revision 7 | a test week with MODEL mail: a known partner not on the job is not high risk; a status draft only to the job's parties; a first message with the job in its subject links | OFF |
| the offline demo | `emh demo`; `demo/README.md` | a person who did not build V2 runs it from the README and gets `demo/out/` | OPEN |
| the Message Trace baseline | `src/emh/measure/baseline.py`; `emh baseline --from-trace` | Kinward Freight's collector exports a pilot mailbox's trace; data protection checks that the output holds counts only | OPEN |
| the notification scenarios | `corpus/realism/EM03_notifications_v1.json`; `tests/eval/test_notification_scenarios.py` | CargoWise's notification matrix for HOU-01 passes `check_matrix`, and a test week's notices count as the scenarios say | OPEN |

## Increment C6: measurement and the closed loop (C6 v1)

C6 v1 is built and tested without Azure and without Kinward Freight's data: the sweeps and the scorecard on SQLite against
MODEL work items, the charter and the catalog as MODEL files. Both sweepers are deployed off with the page worker
(`OFF`, Bicep `pageWorker`). Nothing is written outside V2: every row stays `shadow` until the writers exist (O18,
O19, O35). The rows are also in `acceptance.csv`.

| Function | Where | Test in Kinward Freight's environment that accepts it | Status |
|---|---|---|---|
| deadline sweep | `src/emh/app/sweeps.py` `deadline_sweep`; `app/function_app.py` `deadline_sweeper`; `WorkItemTable.due`, `.reschedule` | in the test environment, MODEL waits past their deadline: a wait on them escalates, a client wait gets OD and its desk lead once each; `deadline.backlog` above 500 | OFF |
| review list per mailbox | `sweeps.review_gauges`; metrics `emh.review.length`, `emh.review.age_s` | the metrics in Application Insights for the test mailbox match its review list | OFF |
| IN8 in the page worker | `src/emh/app/worker.py` `filer`, `filing_context`; config.v1 `steps.IN8` | Kinward Freight's filing matrix and desks in `receiving/`; a MODEL message in a desk mailbox gives one record and one move proposal, both `shadow`; a second copy takes the next filing number | OFF |
| the receiving configuration with the matrix | `worker.FILES` (seven files); `emh receiving check`; `release.yml` | the owner signs the digest of seven files, the deployed worker logs it | OPEN |
| the measurement charter | `src/emh/measure/charter.py`; `scorecard.yaml`, `metrics.yaml`; `emh scorecard check`; `release.yml` | the branch manager, the IT lead and data protection sign the charter (T11, P1) and its digest | OPEN |
| Monday 08:00 from UTC | `src/emh/measure/weeks.py`; `scorecard_sweeper` every ten minutes | a run in the test environment on a Monday across a change of daylight saving; `emh scorecard weeks` shows the same instants | OFF |
| the scorecard document | `src/emh/measure/scorecard.py`; `scorecard.v1`; catalog revision 3 | a test week with MODEL mail: counts checked by hand against the work items; a team under five and a small cell withheld | OFF |
| the page and its rows | `src/emh/measure/render.py`, `publish.py`; `emh scorecard show` | data protection reads a test page: teams and classes only; the SharePoint and draft writers after their tenant tests (O18, O19, O35) | OPEN |
| stale data | alarm `scorecard.stale`; `scorecard.quality` | a test Monday without a fresh round: the alarm, no row; the next fresh run records the week | OFF |
| the forward-only pointer | `ScorecardFileTarget` (fake); `publish.latest` | the SharePoint writer keeps it: a week caught up late does not replace the newest as the latest | OPEN |

**MODEL values of the charter** (`config/examples/scorecard-hou01.yaml`; Kinward Freight sets each when it signs):

| Setting | Key | MODEL value | Who sets it |
|---|---|---|---|
| charter version and signature | `charter_version`, `signed` | `model-1`, not signed | branch manager, IT lead, data protection |
| first report week and baseline weeks | `first_week`, `baseline_weeks` | 2026-W49; 2026-W49 and 2026-W50 | branch manager |
| smallest group and cell | `min_group`, `min_shipments` | 5 people; 20 shipments | data protection |
| people per team | `teams` | OCEAN-IMPORT: 9 | branch manager (T11) |
| comparison mailbox | `comparison_mailbox` | none yet | branch manager (Design 6.5, O33) |
| data quality | `min_coverage`, `max_backlog_minutes` | 0.95; 60 minutes | IT lead |
| page location and service mailbox | `site`, `service_mailbox` | `/sites/HOU01-Operations/Scorecards`; `OPS-REPORTS-HOU01` | IT lead, SharePoint owner |

## Questions for Kinward Freight IT (EM18)

Reviewer A's review of the runbook asks seventeen questions that only Kinward Freight can answer. The runbook names roles and
placeholders until they are answered; the pilot waits for them.

| ID | Subject |
|---|---|
| EM18-Q01 | owners of each environment; who approves platform, network, security, Exchange and Entra, mode and mailbox changes; who acts overnight |
| EM18-Q02 | the repository, release retention, who dispatches and approves, reviewer rules of the GitHub plan, variables and federated credentials of both environment names |
| EM18-Q03 | the Graph host or gateway; network paths to storage, Key Vault and SQL; who changes them and what evidence a change needs |
| EM18-Q04 | the paging route after hours, acknowledgment and escalation per severity, the incident system, just-in-time access to the host key |
| EM18-Q05 | who verifies the runtime identity, the pilot group and existing grants; the control mailboxes |
| EM18-Q06 | who sets and refreshes the secret, the approved methods, the allowed gap for a routine or an emergency rotation |
| EM18-Q07 | the authoritative pilot and control roster with codes and directory IDs; who approves freeze, thaw, enrolment and removal |
| EM18-Q08 | the test mailbox, delegates and recipient for T2 |
| EM18-Q09 | the tested stop and resume, the last compatible release, keeping a hold through a deployment |
| EM18-Q10 | who runs the end-to-end tests with synthetic Outlook mail and sees the sanitized evidence |
| EM18-Q11 | who approves O16 and O28 and supplies the SQL evidence, client and read-only views |
| EM18-Q12 | the thresholds per environment: freshness, backlog, repeated notices, clock |
| EM18-Q13 | the owner of the CargoWise export and of the desk's review list after hours |
| EM18-Q14 | who may reconcile, abandon or reverse an effect by its key |
| EM18-Q15 | who may read the queue's dead letters and decide their disposition |
| EM18-Q16 | the inventory and retirement path of the app's subscriptions, and its owner |
| EM18-Q17 | the provisioning drift report and its owner |

## Questions for Kinward Freight IT (EM20)

Reviewer A's review of the SQL store's procedures (EM20) asks ten more. Steps of the runbook that depend on an answer say
so; the worker stays off for real mail until they are answered.

| ID | Subject |
|---|---|
| EM20-Q01 | the Entra admin group, its just-in-time approval, the DBA's workstation or jump host and its egress address, the approved Go `sqlcmd` version; who handles Conditional Access and identity changes after hours |
| EM20-Q02 | whether O29 is required in full before the worker reads real mail, or Security approves a time-limited exception; which paths and evidence cover SQL, the DBA, DNS, Key Vault, Service Bus and the Function's storage after a restart or a scale-out |
| EM20-Q03 | who signs the exact-commit CI evidence, the what-if, the test-only enablement and the real-mail go-live; the approved MODEL test mailboxes, control mailbox, test database and release |
| EM20-Q04 | the owner of the receiving configuration and its digest; the CargoWise export operator, the loader's group, the input and control pair, the freshness limit and the after-hours contact |
| EM20-Q05 | the just-in-time read access of on-call to the `ops_*` views and the audit log; which capacity, failed-login, repeated-failure, missing-progress and clock thresholds page someone, and who verifies recovery |
| EM20-Q06 | who owns the synthetic cold-start, driver, lock-timeout, deadlock, lost-commit, sign-in and restart tests, and where IT records which alarm fired, whether the cursor moved and whether the item was retried |
| EM20-Q07 | who authorizes containment and resume, who works dead letters at the desk until a replay tool exists, and which size or age of a gap calls for a whole-app stop |
| EM20-Q08 | which US entities, licenses, privacy rules, contracts and legal holds cover the pilot; where the authoritative shipment and mail records are; who owns an access, retrieval or deletion request |
| EM20-Q09 | retention periods, time anchors, hold exceptions and disposal owners for the tables, the audit log, exports, mail and backups; who signs the disposition at the end of the pilot |
| EM20-Q10 | the acceptable data loss and time to restore; who may restore, validate and cut over; how a restored cursor, holds and approved deletions are reconciled before the cutover |
