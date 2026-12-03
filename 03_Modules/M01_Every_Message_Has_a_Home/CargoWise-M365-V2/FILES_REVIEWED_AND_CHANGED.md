# FILES_REVIEWED_AND_CHANGED · increment C7 v2

Compared file by file with C7 v1 (`L03_CargoWise-M365-V2_C7_v1.zip`, SHA-256 `6a33d3edc52e4e66e9627ca33612141e4abade7e1978235df3553c3c2f541be9`). Every changed and new file was reviewed against Design v3, sections 3.4 and 5.10, review EM25 and README decisions 280 to 283.

Counts: 19 changed in C7 v2, 0 new in C7 v2, 0 removed in C7 v2, 312 unchanged.

| File | Status | C7 v1 | C7 v2 | Purpose and reason |
|---|---|---|---|---|
| `.github/workflows/ci.yml` | unchanged | `e9dba286cb22` | `e9dba286cb22` | the job sql-server: schema, the runtime role's login, the role checks and the conformance suite as that login |
| `.github/workflows/deploy.yml` | unchanged | `f85ffee1d66c` | `f85ffee1d66c` | the deploy: what-if, then an approved apply, OIDC |
| `.github/workflows/nightly-mutation.yml` | unchanged | `fb2568de7f85` | `fb2568de7f85` | the mutation gate every night |
| `.github/workflows/release.yml` | unchanged | `988fae15e89a` | `988fae15e89a` | the release uploads scorecard.check, which it hashes into SHA256SUMS (EM22 G-F87) |
| `.gitignore` | unchanged | `e152aa87d464` | `e152aa87d464` | demo/out/ and eval/out/, the outputs of emh demo and emh eval, stay out of the package |
| `.gitleaks.toml` | unchanged | `8a723b947dce` | `8a723b947dce` | the default rules and two allowlists, each for one exact value that is no secret |
| `ACCEPTANCE.md` | changed in C7 v2 | `f2791682548f` | `bc1e82d47b43` | C7 v2 in the title and the gate table |
| `CHANGELOG.md` | changed in C7 v2 | `1288096e139b` | `cf30634ee769` | version 0.7.0.dev2: C7 v2, review EM25 |
| `FILES_REVIEWED_AND_CHANGED.md` | changed in C7 v2 | `ac239d9ce28c` | this file | this comparison with C7 v1 |
| `MUTANTS.md` | changed in C7 v2 | `32198807ca68` | `cc7419858576` | C7 v2 changes nothing in the domain; no mutation run (ENT30) |
| `PORTING.md` | unchanged | `19ae5c2cef60` | `19ae5c2cef60` | the effect writers are the Graph form of the fakes; their MODEL tenant |
| `README.md` | changed in C7 v2 | `cb07c66d37fd` | `02e099080acd` | version 0.7.0.dev2; C7 v2 at the top; what changed in C7 v2; decisions 280 to 283; gates |
| `SBOM.cdx.json` | unchanged | `d7a45a08ed43` | `d7a45a08ed43` | mssql-python 1.16.0 with mssql-python-odbc and mssql-python-rs in the app's requirements |
| `SHA256SUMS` | changed in C7 v2 | `1fe456b969e9` | computed last | the checksums of this package |
| `TESTS_RUN.md` | changed in C7 v2 | `b528a1abf771` | `8364984fc3c8` | the gates of C7 v2 |
| `acceptance.csv` | unchanged | `16c5e4186e48` | `16c5e4186e48` | eight rows for the writers, the locator and the over-caution measure |
| `app/.funcignore` | unchanged | `4a7ac99a2c61` | `4a7ac99a2c61` | keeps tests, caches and local settings out of the app package |
| `app/function_app.py` | changed in C7 v2 | `5bb4ef229c27` | `357c8af178cd` | the writers get the monotonic clock for the deadline of one call (EM25 G-F114; O13) |
| `app/host.json` | unchanged | `d2bde72d4e6f` | `d2bde72d4e6f` | maxAutoLockRenewalDuration 00:11:00, past the function timeout (G-F68) |
| `app/requirements.txt` | unchanged | `8a195f70882d` | `8a195f70882d` | mssql-python 1.16.0 and its two packages, from uv.lock with hashes |
| `config/examples/filing-matrix.yaml` | unchanged | `8e5872bf5bf5` | `8e5872bf5bf5` | revision 2: remittances to finance (G-F47); exceptions as correspondence, certificate of origin and terminal sheet as shipment documents (G-F48) |
| `config/examples/metrics.yaml` | unchanged | `21fcf089f7fe` | `21fcf089f7fe` | catalog revision 3: the scorecard's metrics; only unit ratio may exceed its denominator |
| `config/examples/pilot-hou01.yaml` | unchanged | `095a7fe1a2b8` | `095a7fe1a2b8` | binds template version 5 |
| `config/examples/quote-markers.yaml` | unchanged | `c430db73578e` | `c430db73578e` | REF is no French reply prefix (EM23 G-F94) |
| `config/examples/receiving-hou01.yaml` | unchanged | `34ca3a5662bc` | `34ca3a5662bc` | MODEL receiving settings (receiving.v1, local to the package): authserv-id, suffixes, minimum lengths, they-wait classes, draft limits, owner |
| `config/examples/scorecard-hou01.yaml` | unchanged | `eba464937c68` | `eba464937c68` | the MODEL measurement charter (scorecard.v1-settings), not signed |
| `config/examples/templates/ocean-import-clerk.v3.yaml` | unchanged | `da09ba449589` | `da09ba449589` | MODEL template version 3: version 2 plus `reminder_before_end_business_days: 2` (ENT28) |
| `config/examples/templates/ocean-import-clerk.v4.yaml` | unchanged | `eee54da4a379` | `eee54da4a379` | MODEL template version 4: the review folder 91 Duplicates and noise; auto-replies and delivery reports routed there |
| `config/examples/templates/ocean-import-clerk.v5.yaml` | unchanged | `0d78dc7f4e64` | `0d78dc7f4e64` | MODEL template version 5: exceptions routed, a customs hold to 40 Customs and compliance (G-F48) |
| `config/rules/eval-policy.v1.yaml` | unchanged | `e9d7671e07a7` | `e9d7671e07a7` | version 2: P14 for a failed delivery report; P09 only for a party (EM23 G-F96, G-F97) |
| `config/rules/intent-model.v1.yaml` | unchanged | `e09991195e37` | `e09991195e37` | MODEL rule set, unchanged: a reviewed set needs the realism regression in shadow (C6) |
| `corpus/README.md` | unchanged | `bafb1e5ff023` | `bafb1e5ff023` | the seal and the scenario file; the holdout's registration and its one measurement |
| `corpus/realism/EM03_corpus_v1.jsonl` | unchanged | `47b33a8efd95` | `47b33a8efd95` | realism data (EM03) or its README, unchanged |
| `corpus/realism/EM03_notifications_v1.json` | unchanged | `a081d417e99a` | `a081d417e99a` | N01 to N20 of EM03 as data (O17, decision 248) |
| `corpus/realism/EM03_readmodel_v1.json` | unchanged | `1fce4a0428d7` | `1fce4a0428d7` | realism data (EM03) or its README, unchanged |
| `corpus/realism/SHA256SUMS` | unchanged | `ea7fada521f8` | `ea7fada521f8` | the seal of the realism corpus and its read model, as emh eval checks it |
| `data/unicode/18.0.0/confusables.txt` | unchanged | `6ed3ee967c9d` | `6ed3ee967c9d` | Unicode data, unchanged, pinned (O5) |
| `data/unicode/README.md` | unchanged | `9e001cbc4091` | `9e001cbc4091` | Unicode data, unchanged, pinned (O5) |
| `demo/README.md` | unchanged | `f654fe4a9e06` | `f654fe4a9e06` | the offline demo: what emh demo does and writes (decision 249) |
| `docs/adr/ADR-015-contracts-mirror.md` | unchanged | `a62fcfc9650f` | `a62fcfc9650f` | decision record, unchanged; its readmodel.v1 mirror for C2 is open as O11 |
| `docs/adr/ADR-016-webhook-without-sql.md` | unchanged | `45b3a5bf8178` | `45b3a5bf8178` | addendum C5 v2: resource forms, notices, rotation, validation token |
| `docs/adr/ADR-017-writers-from-the-app.md` | unchanged | `68754907ea96` | `68754907ea96` | addendum C5 v2: no reauthorize; the protected contract |
| `docs/adr/ADR-018-redaction-by-allowlist.md` | unchanged | `913f0e326aa7` | `913f0e326aa7` | addendum C5 v2: the host's request telemetry; the severity property |
| `docs/adr/ADR-019-no-text-in-the-store.md` | unchanged | `a1d310c737ba` | `a1d310c737ba` | the sweep key in the work item table; a sweep's proposal names its copy |
| `docs/adr/ADR-020-the-locator.md` | unchanged | `beaffffce5d3` | `beaffffce5d3` | the locator: a copy's immutable ID beside its hash |
| `docs/permissions.md` | unchanged | `1d4b620eb26b` | `1d4b620eb26b` | Mail.ReadWrite, MailboxSettings.ReadWrite and Sites.Selected for the writers, each after its tenant test |
| `docs/runbook.md` | changed in C7 v2 | `b13147311832` | `c25ab09b5a14` | the header names C7 v2 |
| `docs/sql/azure-sql.v1.role-member.sql` | unchanged | `149ed381a93e` | `149ed381a93e` | new: an Entra group of people as a user in emh_loader or emh_reader, bound by its object ID, with checks |
| `docs/sql/azure-sql.v1.runtime-user.sql` | unchanged | `1b329d487a6c` | `1b329d487a6c` | checks before any change, the user bound by its object ID, removed again unless its SID is the client ID; the record of the result (EM20-04, EM20-05) |
| `docs/sql/azure-sql.v1.sql` | unchanged | `257dbe29d65e` | `257dbe29d65e` | the locator table and its grant (ADR-020) |
| `docs/tenant-tests.md` | changed in C7 v2 | `475e6fa05261` | `152b5ff42db2` | the draft holds the text and no quote; a category added during a call; the pointer after a stop; the folder walk |
| `exchange/EmhExchange/EmhExchange.psd1` | unchanged | `284277a3a405` | `284277a3a405` | the module manifest, eleven functions |
| `exchange/EmhExchange/EmhExchange.psm1` | unchanged | `2335f3e66af3` | `2335f3e66af3` | Set-EmhRbacForApplication stops on a foreign scope or assignment; the pilot group by DN (G-F64) |
| `exchange/PSScriptAnalyzerSettings.psd1` | unchanged | `9f46c13539be` | `9f46c13539be` | the analyzer rules |
| `exchange/data/pilot.model.psd1` | unchanged | `3c0fc4203dde` | `3c0fc4203dde` | MODEL pilot data |
| `exchange/data/pins.model.psd1` | unchanged | `020a1776da8f` | `020a1776da8f` | MODEL module pins |
| `exchange/tests/EmhExchange.Tests.ps1` | unchanged | `b0ba00bafd88` | `b0ba00bafd88` | two Pester tests for G-F64; existing grants as objects |
| `infra/bicepconfig.json` | unchanged | `36b21de8e37e` | `36b21de8e37e` | strict linter rules |
| `infra/main.bicep` | unchanged | `c5b47c0bc97a` | `c5b47c0bc97a` | writers, stages and scorecardDrive; limited and write allowed with a writer |
| `infra/modules/functions.bicep` | unchanged | `5cd34700c2a9` | `5cd34700c2a9` | EMH_WRITERS, EMH_STAGES and EMH_SCORECARD_DRIVE, empty by default |
| `infra/modules/identity.bicep` | unchanged | `4cb79cdf0ff0` | `4cb79cdf0ff0` | the managed identity of the runtime |
| `infra/modules/keyvault.bicep` | unchanged | `b8f756324e72` | `b8f756324e72` | Key Vault with RBAC; the runtime reads secrets |
| `infra/modules/monitor.bicep` | unchanged | `aced7eaf1353` | `aced7eaf1353` | the heartbeats deadline.silent and scorecard.silent, only with pageWorker (EM22 G-F86) |
| `infra/modules/servicebus.bicep` | unchanged | `7c6917cde548` | `7c6917cde548` | Service Bus Standard, sessions, duplicate detection, the wake queue |
| `infra/modules/sql.bicep` | unchanged | `91e553324271` | `91e553324271` | the header says what Bicep does and does not (EM20-25); short- and long-term backup policies (EM20-30); four metric alerts (EM20-20) |
| `infra/modules/storage.bicep` | unchanged | `31acc6ebbb01` | `31acc6ebbb01` | the storage of the Function app |
| `infra/modules/workspace-transforms.bicep` | unchanged | `7bb0525af239` | `7bb0525af239` | links the transformation to the workspace (G-F67) |
| `infra/params/dev.bicepparam` | unchanged | `cd5e905d93f1` | `cd5e905d93f1` | MODEL values for dev |
| `infra/params/prod.bicepparam` | unchanged | `96ec0607038f` | `96ec0607038f` | MODEL values for prod |
| `infra/params/test.bicepparam` | unchanged | `7d985893f901` | `7d985893f901` | MODEL values for test |
| `pyproject.toml` | changed in C7 v2 | `79b926c8a375` | `aeaf9f372dca` | version 0.7.0.dev2 |
| `src/emh/__init__.py` | changed in C7 v2 | `eaeeb28a4453` | `5b20aefd1128` | version 0.7.0.dev2 |
| `src/emh/adapters/__init__.py` | unchanged | `91f957210093` | `91f957210093` | the adapter layer (C2) |
| `src/emh/adapters/cargowise/__init__.py` | unchanged | `ae13c3ca31e2` | `ae13c3ca31e2` | the CargoWise package |
| `src/emh/adapters/cargowise/edocs_mock.py` | unchanged | `5a200a5e39d2` | `5a200a5e39d2` | the eDocs read port as a SIMULATION on the fake world |
| `src/emh/adapters/cargowise/export_reader.py` | unchanged | `ee249750238d` | `ee249750238d` | C-06 with Reviewer B's refinement; readmodel.unknown_org; the stored snapshot and restore (G-F25, G-F26) |
| `src/emh/adapters/fakes/__init__.py` | unchanged | `8e9a882931b8` | `8e9a882931b8` | the fakes package |
| `src/emh/adapters/fakes/filing.py` | unchanged | `98989753e221` | `98989753e221` | change stamps, a rewrite with or without a stamp, the device of the fake (G-F52, G-F53) |
| `src/emh/adapters/fakes/targets.py` | unchanged | `281786b65605` | `281786b65605` | ScorecardFileTarget moves the latest pointer forward only |
| `src/emh/adapters/files/__init__.py` | unchanged | `49c6d609ec6b` | `49c6d609ec6b` | package of the read-only file adapter |
| `src/emh/adapters/files/local.py` | unchanged | `e41e5e5c42e0` | `e41e5e5c42e0` | modification and change stamps in nanoseconds; no change stamp on Windows (G-F52) |
| `src/emh/adapters/graph/__init__.py` | unchanged | `67505141a7b2` | `67505141a7b2` | the Graph read side (C2) |
| `src/emh/adapters/graph/client.py` | unchanged | `c7118198b4b7` | `c7118198b4b7` | a 404 keeps Graph's error.code and nothing else of the body (EM19 G-F75) |
| `src/emh/adapters/graph/subscriptions.py` | unchanged | `58c4b927ce52` | `58c4b927ce52` | no reauthorize (G-F66); 409 is ConflictError (EM18-17); next links only to /v1.0/subscriptions (G-F69) |
| `src/emh/adapters/graph/writers.py` | changed in C7 v2 | `a90b2d794bb5` | `a0595aebc723` | EM25 G-F111 to G-F114: the draft body, the pointer with If-Match, categories with If-Match, the bounded folder walk |
| `src/emh/adapters/memory.py` | unchanged | `ca033d7aa4ec` | `ca033d7aa4ec` | the journal's done and its item dead letters; crashes by key |
| `src/emh/adapters/sharepoint/__init__.py` | unchanged | `3287484cc8ba` | `3287484cc8ba` | package of the SharePoint reader |
| `src/emh/adapters/sharepoint/library.py` | unchanged | `c8e040e08e12` | `c8e040e08e12` | site, list, column and item IDs checked before a path or query (G-F57) |
| `src/emh/adapters/sql/__init__.py` | unchanged | `b335ef707058` | `b335ef707058` | names the store's modules |
| `src/emh/adapters/sql/azure.py` | unchanged | `26996d925f21` | `26996d925f21` | every driver error but integrity and data errors is StoreUnavailableError, by class and fixed description; a failed connect too; the session's settings; an operator's sign-in for the CLI |
| `src/emh/adapters/sql/schema.sql` | unchanged | `0a959ce2323d` | `0a959ce2323d` | the locator table (ADR-020) |
| `src/emh/adapters/sql/sqlite.py` | unchanged | `81928f29dd55` | `81928f29dd55` | a session that cannot open closes its connection (decision 279) |
| `src/emh/adapters/sql/state.py` | unchanged | `ebd63ab9cccc` | `ebd63ab9cccc` | sweep_key: a save keeps the time a sweep set while the key is unchanged (EM22 G-F81) |
| `src/emh/adapters/sql/statements.py` | unchanged | `48ebac94e8d0` | `48ebac94e8d0` | locator.insert and locator.get |
| `src/emh/adapters/sql/store.py` | unchanged | `e50a9b6dfea7` | `e50a9b6dfea7` | remember and locate (ADR-020) |
| `src/emh/app/__init__.py` | unchanged | `b5a600fa36c3` | `b5a600fa36c3` | the package emh.app (C5) |
| `src/emh/app/cli.py` | unchanged | `ea4d66cdd97d` | `ea4d66cdd97d` | emh baseline prints no digest of the trace (EM23 G-F105) |
| `src/emh/app/evaluation.py` | unchanged | `23718e41ed0b` | `23718e41ed0b` | the replay records the sender's party jobs; only EM03 runs without a registration (EM23 G-F97, G-F98) |
| `src/emh/app/handlers.py` | unchanged | `cc904d200280` | `cc904d200280` | the timer survives a database it cannot reach; guarded wraps the step; store.unavailable, capture.dead_letter by item and capture.gone from a run |
| `src/emh/app/probe.py` | unchanged | `832e80ca961a` | `832e80ca961a` | fails without a control mailbox (G-F65) |
| `src/emh/app/settings.py` | unchanged | `89ecd914cab6` | `89ecd914cab6` | EMH_WRITERS, EMH_STAGES, EMH_SCORECARD_DRIVE; limited and write need a writer |
| `src/emh/app/subscriptions.py` | unchanged | `c783ae143ffe` | `c783ae143ffe` | reauthorization as one PATCH (G-F66); retirement of an earlier generation, 409 as waiting, subscription.conflict and retire_failed (EM18-17); no creates while V2's URL sits on an unreadable resource; wider inbox forms |
| `src/emh/app/sweeps.py` | unchanged | `22469eef2d50` | `22469eef2d50` | the stale alarm names a mailbox past the charter backlog (EM24 G-F110) |
| `src/emh/app/wake.py` | unchanged | `a613de93cd04` | `a613de93cd04` | wake-ups: stamps, message IDs from the cause, strict encoding |
| `src/emh/app/webhook.py` | unchanged | `e05d30f82426` | `e05d30f82426` | the documented resource forms and the tenant suffix (G-F61); the previous secret (EM18-17); notices before the clientState matched (G-F63) |
| `src/emh/app/worker.py` | unchanged | `ade9aa1294ea` | `ade9aa1294ea` | the page worker keeps the locator; the draft payload carries its language |
| `src/emh/app/writers.py` | changed in C7 v2 | `a351529c1e1f` | `e9bb4d9eeb7e` | the folder writer takes the clock from the app (EM25 G-F114; O13) |
| `src/emh/contracts/__init__.py` | unchanged | `328d0b350f5c` | `328d0b350f5c` | the format check accepts `-00:00`, which is RFC 3339 (U16) |
| `src/emh/contracts/schemas/action.v1.json` | unchanged | `5002afa60fd5` | `5002afa60fd5` | revision 6: `x-revision: 6`; business IDs `[!-~]{1,256}` (C-04) |
| `src/emh/contracts/schemas/config.v1.json` | unchanged | `928b2ccbbb44` | `928b2ccbbb44` | revision 6: `x-revision: 6` |
| `src/emh/contracts/schemas/corpus-message.v1.json` | unchanged | `319e1c64a045` | `319e1c64a045` | revision 6: `x-revision: 6` |
| `src/emh/contracts/schemas/event.v1.json` | unchanged | `53fe363d0094` | `53fe363d0094` | revision 6: `x-revision: 6` |
| `src/emh/contracts/schemas/metrics.v1.json` | unchanged | `ad36916d0ef8` | `ad36916d0ef8` | revision 6: `x-revision: 6` |
| `src/emh/contracts/schemas/readmodel.v1.json` | unchanged | `9b47fc1dff0c` | `9b47fc1dff0c` | revision 6: `x-revision: 6` |
| `src/emh/contracts/schemas/scorecard.v1.json` | unchanged | `95daa5817e91` | `95daa5817e91` | x-revision 7 (EM22 G-F92) |
| `src/emh/contracts/schemas/template.v1.json` | unchanged | `60c06614c3d0` | `60c06614c3d0` | revision 6: `x-revision: 6` |
| `src/emh/contracts/schemas/workitem.v1.json` | unchanged | `f3d74bfbd575` | `f3d74bfbd575` | revision 7: E2 in a thread's first subject, a strict link on it, no thread parent beside it (decision 238) |
| `src/emh/domain/__init__.py` | unchanged | `127442ecb208` | `127442ecb208` | unchanged |
| `src/emh/domain/branch_calendar.py` | unchanged | `e3edc88a59e3` | `e3edc88a59e3` | new: the branch calendar, business days and hours in the branch zone, for deadlines and ENT28 |
| `src/emh/domain/client_tier.py` | unchanged | `39bada45fd8e` | `39bada45fd8e` | unchanged |
| `src/emh/domain/enums.py` | unchanged | `b8358e6a3389` | `b8358e6a3389` | `ReviewReason.SECURITY_VERDICT` (O10) |
| `src/emh/domain/errors.py` | unchanged | `52ef24736721` | `52ef24736721` | unchanged |
| `src/emh/domain/facts.py` | unchanged | `db85736e3e10` | `db85736e3e10` | unchanged |
| `src/emh/domain/keys.py` | unchanged | `7bcf6e51ba6c` | `7bcf6e51ba6c` | job_fact_id takes visible ASCII that fits the business ID (EM13 G-F15) |
| `src/emh/domain/linking.py` | unchanged | `e1b2eda25f4c` | `e1b2eda25f4c` | evidence_for(fresh_subject=): E2 in the subject of a message that starts a thread (decision 238) |
| `src/emh/domain/model.py` | unchanged | `c6ce21a6c559` | `c6ce21a6c559` | the mirror of workitem.v1 revision 7: the subject may carry E2, and then no thread parent (decision 238) |
| `src/emh/domain/normalize.py` | unchanged | `be3ef0ebd5f0` | `be3ef0ebd5f0` | unchanged |
| `src/emh/domain/quotes.py` | unchanged | `1d5675508166` | `1d5675508166` | ENT28: `Reminder` and the reminder before the end in `reminder_dates`, counted in the branch calendar |
| `src/emh/domain/readmodel.py` | unchanged | `4a745d05c085` | `4a745d05c085` | unchanged |
| `src/emh/domain/refs/__init__.py` | unchanged | `a4f4e2b6a269` | `a4f4e2b6a269` | unchanged |
| `src/emh/domain/refs/awb.py` | unchanged | `651b390b0f0d` | `651b390b0f0d` | unchanged |
| `src/emh/domain/refs/cw_job.py` | unchanged | `cd660109eb1d` | `cd660109eb1d` | unchanged |
| `src/emh/domain/refs/iso6346.py` | unchanged | `fbe477014ef1` | `fbe477014ef1` | unchanged |
| `src/emh/domain/refs/labeled.py` | unchanged | `8fd32a3b2745` | `8fd32a3b2745` | unchanged |
| `src/emh/domain/refs/recognize.py` | unchanged | `54c184f91cc9` | `54c184f91cc9` | unchanged |
| `src/emh/domain/rules.py` | unchanged | `c1e112d1bcf1` | `c1e112d1bcf1` | unchanged |
| `src/emh/domain/states.py` | unchanged | `2db56562a1fd` | `2db56562a1fd` | unchanged |
| `src/emh/domain/timestamps.py` | unchanged | `0882d7385c89` | `0882d7385c89` | `-00:00` in the zone of its environment, refused without one (U16) |
| `src/emh/domain/validators.py` | unchanged | `f280fb9627fd` | `f280fb9627fd` | scorecard_domain bounds every metric but a declared ratio by its denominator (decision 210) |
| `src/emh/domain/window.py` | unchanged | `a94018d2c694` | `a94018d2c694` | C-04: ASCII digits and whole-value matches |
| `src/emh/effects/__init__.py` | unchanged | `7440604bfe41` | `7440604bfe41` | the effects package |
| `src/emh/effects/dispatch.py` | unchanged | `14951355d300` | `14951355d300` | a refusal by a person who acted first raises effect.superseded |
| `src/emh/effects/fence.py` | unchanged | `7eabc96f549f` | `7eabc96f549f` | the lease holds three call timeouts and the clock skew (G-F18) |
| `src/emh/effects/outbox.py` | unchanged | `ed7489e5b2ca` | `ed7489e5b2ca` | promotion takes the new payload (G-F31) |
| `src/emh/filing/__init__.py` | unchanged | `5251e6548c48` | `5251e6548c48` | Track 3: filing (C4) |
| `src/emh/filing/controlled.py` | unchanged | `604e44569517` | `604e44569517` | controlled documents proposed to document control (EM03 F02) |
| `src/emh/filing/ews_inventory.py` | unchanged | `75cb06d8e962` | `75cb06d8e962` | more patterns and script types, the permission IDs (G-F60) |
| `src/emh/filing/invoices.py` | unchanged | `60e5f1d2b873` | `60e5f1d2b873` | AP versions: promotion, withdrawal, the current version (G-F58) |
| `src/emh/filing/matrix.py` | unchanged | `f0802a1d0dde` | `f0802a1d0dde` | the filing matrix and its model (Design 4.1) |
| `src/emh/filing/propose.py` | unchanged | `da013c4b2013` | `da013c4b2013` | record takes any iterable of work items for the gate |
| `src/emh/filing/pst/__init__.py` | unchanged | `6dfee90596e1` | `6dfee90596e1` | PSTs in the pilot |
| `src/emh/filing/pst/import_plan.py` | unchanged | `8663066b6dc1` | `8663066b6dc1` | unidentified items never new (G-F54); verify_source and verify (G-F52) |
| `src/emh/filing/pst/inventory.py` | unchanged | `ee06967343b0` | `ee06967343b0` | volume IDs without the device, file IDs only for confirmed roots, change stamps (G-F52, G-F53) |
| `src/emh/filing/pst/manifest.py` | unchanged | `e66d005ad053` | `e66d005ad053` | the source listing of a PST, Message-IDs hashed on the way in |
| `src/emh/filing/pst/reconcile.py` | unchanged | `21e76cd497aa` | `21e76cd497aa` | the reconciliation of a probe or an import |
| `src/emh/filing/retention.py` | unchanged | `c52e61bf340d` | `c52e61bf340d` | the archive check by folder identity; a chosen tag refused on a managed folder (G-F46) |
| `src/emh/filing/review_folder.py` | unchanged | `a0af59acbe85` | `a0af59acbe85` | security_cleared; fail-open episodes in the store (G-F50, G-F51) |
| `src/emh/filing/routing.py` | unchanged | `9466dc8c6af3` | `9466dc8c6af3` | the template folder of a class, keyed like provisioning |
| `src/emh/inbound/__init__.py` | unchanged | `f49c5667fc3a` | `f49c5667fc3a` | new: the receiving end, IN1 to IN7 (Design 2A, increment C2) |
| `src/emh/inbound/capture.py` | unchanged | `a7462df95d76` | `a7462df95d76` | crash_key is the immutable ID alone: failures count per message across change keys (EM21 G-F80) |
| `src/emh/inbound/deadlines.py` | unchanged | `33e612728d90` | `33e612728d90` | the desk lead counts from the creation when an item has no history (EM22 G-F89) |
| `src/emh/inbound/draft.py` | unchanged | `7d3e34f9482d` | `7d3e34f9482d` | status_text, shared by the proposal and the draft writer (O18) |
| `src/emh/inbound/edge.py` | unchanged | `3ff7d8d34471` | `3ff7d8d34471` | EM12, section 4: `CAT:` with spaces or in lower case |
| `src/emh/inbound/followup.py` | unchanged | `3f1d615df50f` | `3f1d615df50f` | the MODEL document type terminal_sheet (EM03 F07, G-F58) |
| `src/emh/inbound/identity.py` | unchanged | `b507d1a898b8` | `b507d1a898b8` | the registry and the known deliveries in mappings, written back on every change; one key per forward |
| `src/emh/inbound/intent.py` | unchanged | `57fbe599ad6d` | `57fbe599ad6d` | new: the receiving end, IN1 to IN7 (Design 2A, increment C2) |
| `src/emh/inbound/mime.py` | unchanged | `1037eed3be69` | `1037eed3be69` | the References header is kept, so its presence blocks a fresh subject (EM23 G-F103) |
| `src/emh/inbound/pipeline.py` | unchanged | `f5f819a3fae3` | `f5f819a3fae3` | a fresh subject needs a plain body and no References header (EM23 G-F93, G-F103) |
| `src/emh/inbound/ports.py` | unchanged | `cba36deef103` | `cba36deef103` | GoneError carries Graph's code; ITEM_NOT_FOUND; Journal.done and dead_letter by item; CursorStore by key |
| `src/emh/inbound/proposals.py` | unchanged | `ce4909e4df95` | `ce4909e4df95` | new: the receiving end, IN1 to IN7 (Design 2A, increment C2) |
| `src/emh/inbound/quote_cycle.py` | unchanged | `febbf1102e8c` | `febbf1102e8c` | new: the receiving end, IN1 to IN7 (Design 2A, increment C2) |
| `src/emh/inbound/references.py` | unchanged | `9e5c54ce3ba7` | `9e5c54ce3ba7` | extract(fresh_subject=) (decision 238) |
| `src/emh/inbound/risk.py` | unchanged | `a8420af2a400` | `a8420af2a400` | weak change words only beside the account; predicate order; IBAN lines; release requests with their object (EM24 G-F106 to G-F108) |
| `src/emh/inbound/separate.py` | unchanged | `ce9ab4fb1bc9` | `ce9ab4fb1bc9` | the line numbers of the new part (new_lines) and select |
| `src/emh/inbound/settings.py` | unchanged | `78667d7292e8` | `78667d7292e8` | max_page_crashes counts per item |
| `src/emh/inbound/threads.py` | unchanged | `103c5385a410` | `103c5385a410` | add keeps the first entry; an unreadable entry gives no text, job, work item or owner (EM19 G-F74, G-F76) |
| `src/emh/inbound/trust.py` | unchanged | `28c3c5595486` | `28c3c5595486` | EM12, section 4: comments removed, the worst DMARC result counts |
| `src/emh/measure/__init__.py` | unchanged | `bb82c6df92c4` | `bb82c6df92c4` | new: the measurement package of C6 |
| `src/emh/measure/baseline.py` | unchanged | `aed39a3efea2` | `aed39a3efea2` | a group expansion row is no recipient (EM23 G-F102) |
| `src/emh/measure/charter.py` | unchanged | `4b36245fcc51` | `4b36245fcc51` | teams of one at least; baseline weeks distinct and within reach (EM22 G-F91) |
| `src/emh/measure/corpus.py` | unchanged | `03dc3b646beb` | `03dc3b646beb` | the report type without quotes; the first failure is the status; no recipient is unknown@example.net (EM24 G-F109) |
| `src/emh/measure/evaluate.py` | unchanged | `84cff6f8c739` | `84cff6f8c739` | Observed.suggested and would_link, the over-caution measure (decision 272) |
| `src/emh/measure/publish.py` | unchanged | `fae8a41313ea` | `fae8a41313ea` | mail_admission, promotable and promote (EM22 G-F82) |
| `src/emh/measure/render.py` | unchanged | `a9912b508d49` | `a9912b508d49` | new: the scorecard as one self-contained page |
| `src/emh/measure/scorecard.py` | unchanged | `006d7ed70e47` | `006d7ed70e47` | Quality.late_backlog (EM24 G-F110) |
| `src/emh/measure/weeks.py` | unchanged | `6e25e43458c3` | `6e25e43458c3` | reportable returns every due week (EM22 G-F83) |
| `src/emh/notify/__init__.py` | unchanged | `f6931faea247` | `f6931faea247` | the notices package |
| `src/emh/notify/count.py` | unchanged | `e22ce85f4986` | `e22ce85f4986` | matrix words without case; one fact per instant (G-F27, G-F28); G-F29 not adopted |
| `src/emh/obs/__init__.py` | unchanged | `3d5734cdb91e` | `3d5734cdb91e` | the package emh.obs (C5) |
| `src/emh/obs/alarms.py` | unchanged | `d6eca7f8469e` | `d6eca7f8469e` | alarms by catalog; unknown codes, hashed keys |
| `src/emh/obs/catalog.py` | unchanged | `832a568ec35a` | `832a568ec35a` | the alarm and metric catalog, parsed and cached |
| `src/emh/obs/catalog.yaml` | unchanged | `b0b45a803488` | `b0b45a803488` | config.missing, charter.invalid, deadline.silent, scorecard.silent (EM22 G-F86) |
| `src/emh/obs/logs.py` | unchanged | `696b2ec0c014` | `696b2ec0c014` | JSON logs with the correlation ID, fields through the redaction |
| `src/emh/obs/metrics.py` | unchanged | `154224c39020` | `154224c39020` | metrics by catalog with checked attributes |
| `src/emh/obs/redact.py` | unchanged | `6d4269906dc6` | `6d4269906dc6` | the allowlist of fields with their kinds; URL templates; exception types (ADR-018) |
| `src/emh/obs/telemetry.py` | unchanged | `1975f4bb0112` | `1975f4bb0112` | spans, redacting span and log exporters, the OpenTelemetry log handler |
| `src/emh/ports/__init__.py` | unchanged | `00e3d4d0eb1e` | `00e3d4d0eb1e` | the ports package |
| `src/emh/ports/docs.py` | unchanged | `3bfc5a71e6ab` | `3bfc5a71e6ab` | read ports for eDocs and a SharePoint library |
| `src/emh/ports/effects.py` | unchanged | `5e5086529904` | `5e5086529904` | CallSupersededError |
| `src/emh/ports/files.py` | unchanged | `880b0310b278` | `880b0310b278` | FileMeta carries modification and change stamps (G-F52) |
| `src/emh/ports/journal.py` | unchanged | `2edff77bca03` | `2edff77bca03` | the Episodes port (G-F51) |
| `src/emh/ports/layout.py` | unchanged | `b52bde8e7977` | `b52bde8e7977` | what provisioning and drift read from a mailbox |
| `src/emh/ports/queue.py` | unchanged | `5a7363015659` | `5a7363015659` | the wake-up port: Wake, WakeReason, WakeQueue, QueueError |
| `src/emh/ports/store.py` | unchanged | `4210f357ae2d` | `4210f357ae2d` | StoreUnavailableError |
| `src/emh/templates/__init__.py` | unchanged | `27e2ce752bdb` | `27e2ce752bdb` | the templates package |
| `src/emh/templates/apply.py` | unchanged | `8d79120ae9af` | `8d79120ae9af` | dry run and apply (Design 2B.2) |
| `src/emh/templates/drift.py` | unchanged | `995052553d00` | `995052553d00` | the drift check; reads only |
| `src/emh/templates/plan.py` | unchanged | `55eef1e3bd07` | `55eef1e3bd07` | C-05 folds accents; area collisions without case (G-F30) |
| `tests/adapters/test_graph_writers.py` | changed in C7 v2 | `e07c3744d384` | `08ca79e77b49` | a test per EM25 finding |
| `tests/app/conftest.py` | unchanged | `d0db91ff36b8` | `d0db91ff36b8` | the parts fixture of the Function app |
| `tests/app/test_app_cli.py` | unchanged | `1ab9de717086` | `1ab9de717086` | the filing matrix in the receiving folder; scorecard check, weeks and show |
| `tests/app/test_app_function_app.py` | unchanged | `3101e2bf332f` | `3101e2bf332f` | the sweeper wires the tested writers, the draft writer only with a read model |
| `tests/app/test_app_handlers.py` | unchanged | `9bb6f65df19b` | `9bb6f65df19b` | steps for capture; an item dead letter with a key collision; what a run tells on-call; the timer without its database |
| `tests/app/test_app_probe.py` | unchanged | `e84c6099c1dd` | `e84c6099c1dd` | the probe fails without a control mailbox (G-F65) |
| `tests/app/test_app_runs.py` | unchanged | `d1ec2abcaa15` | `d1ec2abcaa15` | delta runs in memory and SQLite |
| `tests/app/test_app_settings.py` | unchanged | `bfd0d2edf49e` | `bfd0d2edf49e` | the refusals of the writer settings |
| `tests/app/test_app_subscriptions.py` | unchanged | `477066ed9e65` | `477066ed9e65` | no reauthorize, 409, next links (G-F66, G-F69); retirement, waiting, conflict, unattributed resources, inbox forms, lifecycle (EM18-17) |
| `tests/app/test_app_sweeps.py` | unchanged | `7347be9bc99f` | `7347be9bc99f` | a missing export names the run (EM23 G-F101) |
| `tests/app/test_app_wake.py` | unchanged | `fe345d19b6ab` | `fe345d19b6ab` | wake-ups and their IDs |
| `tests/app/test_app_webhook.py` | unchanged | `1362f23e48b9` | `1362f23e48b9` | the resource forms (G-F61); the previous secret (EM18-17); notices (G-F63) |
| `tests/app/test_app_worker.py` | unchanged | `1d90961343c1` | `1d90961343c1` | the draft payload with its language |
| `tests/app/test_app_writers.py` | changed in C7 v2 | `ea2eb19d0e3c` | `27d05cf28c4e` | the wiring with the clock |
| `tests/clock/test_deadline_sweep.py` | unchanged | `77f5c6e0eb94` | `77f5c6e0eb94` | the escalation with its category (EM22) |
| `tests/conftest.py` | unchanged | `f624c30c5e6b` | `f624c30c5e6b` | a 4 GiB address-space cap in the mutants/ copy, so a runaway mutant gets a verdict (MUTANTS.md) |
| `tests/contract/test_contracts.py` | unchanged | `f56e0cedd8ab` | `f56e0cedd8ab` | the revision stamps; 115 rejecting cases with W33 |
| `tests/effects/test_effects_dispatch.py` | unchanged | `e6ca2bfbcdf4` | `e6ca2bfbcdf4` | the move folder for moves |
| `tests/effects/test_effects_fakes.py` | unchanged | `d4ba917f1e78` | `d4ba917f1e78` | a move and its reversal read absent at their start |
| `tests/effects/test_effects_outbox.py` | unchanged | `33054a7b15a1` | `33054a7b15a1` | promote with its payload |
| `tests/effects/test_effects_store.py` | unchanged | `8368837946d0` | `8368837946d0` | promote: only the scorecard's effects in report and shadow |
| `tests/effects/test_effects_two_process.py` | unchanged | `90d3363556a3` | `90d3363556a3` | the move folder for moves |
| `tests/effects/test_em14.py` | unchanged | `5dba571dae40` | `5dba571dae40` | the crash table's key_hash |
| `tests/effects/test_em15.py` | unchanged | `a46a59ae3539` | `a46a59ae3539` | one test or more per EM15 finding |
| `tests/effects/test_notify_templates.py` | unchanged | `07dcf8db71e6` | `07dcf8db71e6` | admission in the wiring; C-05 tests and the sanitize property |
| `tests/effects/test_readmodel_loader.py` | unchanged | `38267487143b` | `38267487143b` | C-06 tests, with the same bytes again |
| `tests/eval/test_baseline.py` | unchanged | `a3bad75dfd10` | `a3bad75dfd10` | expansion and mixed; no trace digest (EM23 G-F102, G-F105) |
| `tests/eval/test_evaluation.py` | unchanged | `cf7380f3d9cf` | `cf7380f3d9cf` | G-F109 and the would_link measure |
| `tests/eval/test_notification_scenarios.py` | unchanged | `e5f7a85d6d57` | `e5f7a85d6d57` | O17: N01 to N20 against the counting rule and the matrix |
| `tests/fault/test_capture_and_cursor_faults.py` | unchanged | `d1b022e98b7a` | `d1b022e98b7a` | a poison item whose change key changes between two attempts is dead-lettered on its second failure |
| `tests/filing/conftest.py` | unchanged | `fbe25b85a6ea` | `fbe25b85a6ea` | store and world fixtures, closed after each test |
| `tests/filing/test_controlled.py` | unchanged | `9537ade03831` | `9537ade03831` | checked SharePoint values (G-F57) |
| `tests/filing/test_ews.py` | unchanged | `3bce9e776f4f` | `3bce9e776f4f` | more EWS patterns and the permission IDs (G-F60) |
| `tests/filing/test_f01_f10.py` | unchanged | `bc7635092970` | `bc7635092970` | F04 promotion and withdrawal, F07 the typed terminal sheet, F10 verify_source (G-F52, G-F58) |
| `tests/filing/test_invoices.py` | unchanged | `23553f5f56a7` | `23553f5f56a7` | AP versions (G-F58) |
| `tests/filing/test_journal.py` | unchanged | `f58deae5fd44` | `f58deae5fd44` | the T-SQL journal text (G-F55); the store fixture of conftest |
| `tests/filing/test_matrix.py` | unchanged | `13565b2f7789` | `13565b2f7789` | matrix revision 2 (G-F47, G-F48) |
| `tests/filing/test_moves.py` | unchanged | `05d3df7e47f9` | `05d3df7e47f9` | a lost move response and a message put back (G-F45) |
| `tests/filing/test_propose.py` | unchanged | `2b449b476ec3` | `2b449b476ec3` | G-F47 to G-F50 and G-F59; fail-open with SqliteEpisodes |
| `tests/filing/test_pst.py` | unchanged | `f8f9250ed96b` | `f8f9250ed96b` | persistent roots, remount, duplicate IDs, rewrite stamps, unidentified items, verify (G-F52 to G-F54) |
| `tests/filing/test_retention.py` | unchanged | `832afdb64743` | `832afdb64743` | the archive check by identity (G-F46) |
| `tests/filing/test_review_folder.py` | unchanged | `4acaa015b027` | `4acaa015b027` | fail-open across processes, restarts and a clock behind (G-F51) |
| `tests/filing/test_routing.py` | unchanged | `ac8f9118c159` | `ac8f9118c159` | the routes of template version 5 (G-F48) |
| `tests/fixtures/confusables_subset.txt` | unchanged | `aea2ebebec19` | `aea2ebebec19` | unchanged |
| `tests/inbound/test_c6_sweep_and_outcome.py` | unchanged | `c2d9f8094fa7` | `c2d9f8094fa7` | the desk lead from the creation (EM22 G-F89) |
| `tests/inbound/test_capture_steps.py` | unchanged | `16c9ff6c1469` | `16c9ff6c1469` | the crash key ignores the change key; a later version of a dead-lettered message that fails is dead-lettered at once |
| `tests/inbound/test_em12.py` | unchanged | `e379c358efc9` | `e379c358efc9` | G-F04 history test: history is what the thread holds (EM13 G-F11) |
| `tests/inbound/test_em13.py` | unchanged | `1885bce84e06` | `1885bce84e06` | subjects without the job where a test reads the body alone (decision 238) |
| `tests/inbound/test_em23.py` | unchanged | `9af00aa75d68` | `9af00aa75d68` | EM23: the fresh subject, the prefix, the account and release phrases |
| `tests/inbound/test_em24.py` | unchanged | `1977de8b7f72` | `1977de8b7f72` | EM24: the account and release sentences |
| `tests/inbound/test_in1_edge_mime.py` | unchanged | `8e24346c4d34` | `8e24346c4d34` | new: tests of IN1 to IN7 and the pipeline |
| `tests/inbound/test_in3_identity.py` | unchanged | `d4415b568ed3` | `d4415b568ed3` | new: tests of IN1 to IN7 and the pipeline |
| `tests/inbound/test_in4_separate_refs.py` | unchanged | `e316f9a0d906` | `e316f9a0d906` | new: tests of IN1 to IN7 and the pipeline |
| `tests/inbound/test_in5_trust_risk_intent.py` | unchanged | `d29a88b0c851` | `d29a88b0c851` | new: tests of IN1 to IN7 and the pipeline |
| `tests/inbound/test_in6_in7_units.py` | unchanged | `bd5e3cdbecf4` | `bd5e3cdbecf4` | the party flag and not_a_party (decision 237) |
| `tests/inbound/test_pipeline.py` | unchanged | `cca7ae7b1714` | `cca7ae7b1714` | new: tests of IN1 to IN7 and the pipeline |
| `tests/inbound/test_thread_reread.py` | unchanged | `5a4c8e036ae8` | `5a4c8e036ae8` | past the cap never known, one fingerprint, collisions keep the first entry, unreadable entries give nothing, the part cap |
| `tests/measure/test_render_and_publish.py` | unchanged | `917908780e1a` | `917908780e1a` | new: the page, the rows, once per week, the admission, the forward-only pointer |
| `tests/measure/test_scorecard.py` | unchanged | `811f2c441272` | `811f2c441272` | G-F110: a backlog past the charter inside the delta window |
| `tests/measure/test_weeks_and_charter.py` | unchanged | `fb70c34106ec` | `fb70c34106ec` | a long outage and the charter's checks (EM22 G-F83, G-F91) |
| `tests/obs/test_obs_alarms.py` | unchanged | `9ff0826a7185` | `9ff0826a7185` | the two heartbeat alarms of Azure Monitor |
| `tests/obs/test_obs_logs.py` | unchanged | `7431c59ae57c` | `7431c59ae57c` | JSON logs and correlation |
| `tests/obs/test_obs_redact.py` | unchanged | `32cf37cf4655` | `32cf37cf4655` | the allowlist; a property test: no field lets an address through |
| `tests/obs/test_obs_telemetry.py` | unchanged | `bcacbf7b3ad6` | `bcacbf7b3ad6` | the export through the redaction, forced Graph errors |
| `tests/property/test_properties.py` | unchanged | `8b05a40416e1` | `8b05a40416e1` | unchanged |
| `tests/property/test_receiving_properties.py` | unchanged | `775a7755538a` | `775a7755538a` | new: hypothesis properties of the quote separation and of delivery sequences |
| `tests/release/test_release_gates.py` | unchanged | `b7a38aa13798` | `b7a38aa13798` | the strict rule with a thread's first subject and a reply's subject; body shapes without the job in the subject |
| `tests/release/test_restart_equivalence.py` | unchanged | `243f0bce42bb` | `243f0bce42bb` | new: the C2 release gates with a restart before every message; a scripted thread as one long run |
| `tests/sql/prepare.sql` | unchanged | `e406f14941e1` | `e406f14941e1` | read-committed snapshot on, as Azure SQL Database runs (EM19 G-F78) |
| `tests/sql/runtime_ci.sql` | unchanged | `ec953d8fbbe6` | `ec953d8fbbe6` | emh_ci also in emh_loader; users without a login for the runtime and on-call |
| `tests/sql/schema_test.sql` | unchanged | `a56160936df8` | `a56160936df8` | the deny of UPDATE and DELETE; every deny probed as the runtime alone, refused for a permission; on-call reads the views and no table |
| `tests/static/test_clock_and_randomness.py` | unchanged | `59f75406b81a` | `59f75406b81a` | dynamic imports, names as strings, more clocks (EM13 G-F16) |
| `tests/static/test_infra.py` | unchanged | `75e8675d343e` | `75e8675d343e` | the writer settings are written, empty |
| `tests/static/test_layers.py` | unchanged | `6feb985365f1` | `6feb985365f1` | a protected contract reports an import from outside (G-F70) |
| `tests/static/test_never_delete.py` | unchanged | `63bcc149813e` | `63bcc149813e` | the effect writers beside the subscription writer |
| `tests/static/test_permissions.py` | unchanged | `bf7d5e7516b4` | `bf7d5e7516b4` | the permissions against Bicep, scripts and code |
| `tests/static/test_read_only_files.py` | unchanged | `aa0efbc3c18e` | `aa0efbc3c18e` | called names, imports and banned modules (G-F56) |
| `tests/static/test_runbook.py` | unchanged | `a246a1bffaeb` | `a246a1bffaeb` | six answers per alarm; no unsafe shortcut (EM18) |
| `tests/static/test_static.py` | unchanged | `f0c99c15eaf9` | `f0c99c15eaf9` | the effect writers: their network imports, their methods and their paths |
| `tests/static/test_tsql.py` | unchanged | `6d70c8d4b58d` | `6d70c8d4b58d` | the locator table: select and insert only |
| `tests/static/test_workflows.py` | unchanged | `24112ae4ea3d` | `24112ae4ea3d` | the release uploads every file it writes |
| `tests/store/conftest.py` | unchanged | `dfc634a4a502` | `dfc634a4a502` | sessions for two-session tests |
| `tests/store/test_azure_adapter.py` | unchanged | `3075b883b072` | `3075b883b072` | the session's settings, driver errors as the store unavailable, a failed commit, the operator's sign-in, no driver when every class is given |
| `tests/store/test_item_transaction.py` | unchanged | `3b9ee60a82ab` | `3b9ee60a82ab` | the same on the SQL store: one dead letter, nothing left by the first attempt |
| `tests/store/test_receiving_state.py` | unchanged | `9fdeea8fa8a6` | `9fdeea8fa8a6` | a day from either driver |
| `tests/store/test_store_conformance.py` | unchanged | `2a1f31dad1c1` | `2a1f31dad1c1` | done and item dead letters; Graph values of any length |
| `tests/store/test_sweep_columns.py` | unchanged | `a1bc0014dc4d` | `a1bc0014dc4d` | a saved wait keeps its sweep time; crowding (EM22 G-F81) |
| `tests/store/test_two_sessions.py` | unchanged | `ab3806e7de18` | `ab3806e7de18` | the database exists before two threads open sessions; a failed open leaves no connection (decision 279) |
| `tests/support/app_support.py` | unchanged | `87c03d4cfbb1` | `87c03d4cfbb1` | the fake API answers 409 for chosen mailboxes and has no reauthorize |
| `tests/support/dispatch_support.py` | unchanged | `f0224f9c5503` | `f0224f9c5503` | the move folder for moves |
| `tests/support/effects_runner.py` | unchanged | `c2617e454f85` | `c2617e454f85` | admission in the wiring; the new target properties |
| `tests/support/effects_support.py` | unchanged | `2bb78c18f422` | `2bb78c18f422` | the move payload of C4 (message, source, folder label); ready and with_folder |
| `tests/support/filing_support.py` | unchanged | `1326504ca40a` | `1326504ca40a` | template version 5; version 4 kept for the upgrade test |
| `tests/support/graph_fake.py` | unchanged | `590e784c7cc2` | `590e784c7cc2` | new: MODEL mails, the Graph fake and a wired receiver for the tests |
| `tests/support/graph_write_fake.py` | changed in C7 v2 | `cac1bb56447f` | `439859b2a612` | versions, conditional writes, the reply quote and planned refusals in the MODEL tenant |
| `tests/support/mails.py` | unchanged | `a1c2d3a3cba7` | `a1c2d3a3cba7` | HTML-only MODEL messages (`text=None`) |
| `tests/support/measure_support.py` | unchanged | `96c07460b2eb` | `96c07460b2eb` | new: MODEL work items, read model and charter for the C6 tests |
| `tests/support/receiving.py` | unchanged | `4fe76fa01423` | `4fe76fa01423` | a receiver on a SQL state with a mailbox |
| `tests/support/store_support.py` | unchanged | `0f507aea719d` | `0f507aea719d` | new: values of their own for each test of the conformance suite |
| `tests/unit/test_c04.py` | unchanged | `6531e2b7b2e5` | `6531e2b7b2e5` | G-F15 tests; ECMA `$` vectors for \r and U+2028 (EM13 G-F14) |
| `tests/unit/test_decisions.py` | unchanged | `d849dca70855` | `d849dca70855` | ENT27 tests with ENT28's reminder; `test_ent26_pareto_properties` on hypothesis |
| `tests/unit/test_edges.py` | unchanged | `b4ba01f5e4d5` | `b4ba01f5e4d5` | unchanged |
| `tests/unit/test_em09.py` | unchanged | `efe80044e0c7` | `efe80044e0c7` | unchanged |
| `tests/unit/test_em11.py` | unchanged | `5a8c530c0983` | `5a8c530c0983` | unchanged |
| `tests/unit/test_ent28.py` | unchanged | `b870b0ccd971` | `b870b0ccd971` | new: ENT28 and the quote cycle |
| `tests/unit/test_facts.py` | unchanged | `6742aed0dc88` | `6742aed0dc88` | unchanged |
| `tests/unit/test_gates.py` | unchanged | `6b24d560969a` | `6b24d560969a` | unchanged |
| `tests/unit/test_keys.py` | unchanged | `377c4799ed63` | `377c4799ed63` | unchanged |
| `tests/unit/test_linking.py` | unchanged | `8b29bcd3b166` | `8b29bcd3b166` | unchanged |
| `tests/unit/test_o3_mutation.py` | unchanged | `246674c5b9af` | `246674c5b9af` | the scorecard bounds: a share at and above one, a ratio above one, a misspelt unit, an unknown metric, a suppressed row |
| `tests/unit/test_o3_mutation_c2.py` | unchanged | `bdbf753873f0` | `bdbf753873f0` | one more test since C2 v2: a looping mutant of `decode_tuple` is killed at once in every run |
| `tests/unit/test_refs.py` | unchanged | `e77298338c72` | `e77298338c72` | unchanged |
| `tests/unit/test_rules.py` | unchanged | `65db343379d2` | `65db343379d2` | unchanged |
| `tests/unit/test_u16.py` | unchanged | `0312cd188abb` | `0312cd188abb` | Gandolfi Insight's decision U16 as tests |
| `tests/unit/test_validators.py` | unchanged | `701bc6412e5a` | `701bc6412e5a` | unchanged |
| `tests/unit/test_window.py` | unchanged | `6e6f44fa4c88` | `6e6f44fa4c88` | unchanged |
| `tests/v1risks/test_v1_risks.py` | unchanged | `ed0adf857be3` | `ed0adf857be3` | new: the V1 risks C2 touches (Design 5.1) |
| `tools/build_contracts.py` | unchanged | `665dd87ce5c3` | `665dd87ce5c3` | workitem.v1 revision 7, the rejecting case W33, D.R7 |
| `tools/lint_layers.py` | unchanged | `68536a843e26` | `68536a843e26` | new: import-linter on the package from src/, in isolated mode |
| `tools/mutation_gate.py` | unchanged | `1aa9ff49bb5a` | `1aa9ff49bb5a` | unchanged |
| `tools/supply_chain.py` | unchanged | `3f5648c3257b` | `3f5648c3257b` | management.azure.com among the service hosts: the runbook refreshes Key Vault references there (EM18-16) |
| `tools/tests_run.py` | changed in C7 v2 | `471fa7b3f352` | `db34892c9403` | the title names C7 v2 |
| `uv.lock` | changed in C7 v2 | `efe2f31afc7c` | `ef54bdfe5eba` | the project version 0.7.0.dev2 |
