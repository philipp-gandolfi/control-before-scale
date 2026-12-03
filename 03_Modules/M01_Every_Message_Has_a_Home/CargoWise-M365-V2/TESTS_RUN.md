# TESTS_RUN · increment C7 v2

Run on 2026-11-30 09:57 UTC with Python 3.13.18 on Linux. Everything below is the real output of `python3 -I tools/tests_run.py`, every gate, the tools beyond Python included.

| Gate | Result | Last line |
|---|---|---|
| pytest under coverage.py | pass | `1554 passed in 143.67s (0:02:23)` |
| branch coverage >= 95 % | pass | `branches 100.0% (2586/2586), total 100.0%, gate 95%` |
| ruff check | pass | `All checks passed!` |
| ruff format --check | pass | `263 files already formatted` |
| mypy --strict | pass | `Success: no issues found in 127 source files` |
| import-linter (layers) | pass | `Contracts: 3 kept, 0 broken.` |
| bicep build and lint | pass | `main.bicep, 8 modules and 3 parameter files: built, linted, no warning` |
| PSScriptAnalyzer | pass | `findings: 0` |
| Pester | pass | `Pester 5.9.1: 20 passed, 0 failed` |
| gitleaks (tree and history) | pass | `tree: no leaks found; history: no leaks found` |
| supply chain: lock | pass | `Resolved 114 packages in 1ms` |
| supply chain: requirements | pass | `app/requirements.txt matches uv.lock: 44 pinned packages with hashes` |
| supply chain: sbom | pass | `SBOM.cdx.json matches the requirements: 44 components` |
| supply chain: pip-audit | pass | `No known vulnerabilities found` |
| supply chain: bandit | pass | `No issues identified in 14207 lines of src and app` |
| supply chain: check-jsonschema | pass | `ok -- validation done: 8 files` |
| supply chain: domains | pass | `331 files: every address and host is RFC 2606 or a service of V2` |

**Versions:** pydantic 2.14.4, jsonschema 4.26.0, PyYAML 6.0.4, pytest 9.2.0, hypothesis 6.170.23, coverage 7.17.5, mutmut 3.9.0, mypy 2.4.1, types-PyYAML 6.0.12.20261122, types-jsonschema 4.26.0.20261006, httpx 0.29.0, import-linter 2.17, opentelemetry-sdk 1.45.2, azure-functions 2.4.0, bandit 1.9.4, pip-audit 2.10.1, cyclonedx-bom 9.0.0, check-jsonschema 0.40.0, ruff 0.16.10, Bicep 0.49.2 (b34271ac51), PowerShell 7.6.10, gitleaks 8.30.1, uv 0.13.10 (x86_64-unknown-linux-gnu)

## Branch coverage per module (coverage.py, `branch = true`)

Branch percent counts branches only; total is coverage.py's figure for statements and branches together. The gate needs both at 95 percent or more.

| Module | Statements | Missed | Branches | Covered | Partial | Branch % | Total % | Missing |
|---|---|---|---|---|---|---|---|---|
| `app/function_app.py` | 282 | 0 | 32 | 32 | 0 | 100.0 | 100.0 | – |
| `src/emh/__init__.py` | 1 | 0 | 0 | 0 | 0 | 100.0 | 100.0 | – |
| `src/emh/adapters/__init__.py` | 0 | 0 | 0 | 0 | 0 | 100.0 | 100.0 | – |
| `src/emh/adapters/cargowise/__init__.py` | 0 | 0 | 0 | 0 | 0 | 100.0 | 100.0 | – |
| `src/emh/adapters/cargowise/edocs_mock.py` | 9 | 0 | 0 | 0 | 0 | 100.0 | 100.0 | – |
| `src/emh/adapters/cargowise/export_reader.py` | 92 | 0 | 32 | 32 | 0 | 100.0 | 100.0 | – |
| `src/emh/adapters/fakes/__init__.py` | 0 | 0 | 0 | 0 | 0 | 100.0 | 100.0 | – |
| `src/emh/adapters/fakes/filing.py` | 62 | 0 | 10 | 10 | 0 | 100.0 | 100.0 | – |
| `src/emh/adapters/fakes/targets.py` | 270 | 0 | 56 | 56 | 0 | 100.0 | 100.0 | – |
| `src/emh/adapters/files/__init__.py` | 0 | 0 | 0 | 0 | 0 | 100.0 | 100.0 | – |
| `src/emh/adapters/files/local.py` | 34 | 0 | 10 | 10 | 0 | 100.0 | 100.0 | – |
| `src/emh/adapters/graph/__init__.py` | 0 | 0 | 0 | 0 | 0 | 100.0 | 100.0 | – |
| `src/emh/adapters/graph/client.py` | 96 | 0 | 22 | 22 | 0 | 100.0 | 100.0 | – |
| `src/emh/adapters/graph/subscriptions.py` | 112 | 0 | 32 | 32 | 0 | 100.0 | 100.0 | – |
| `src/emh/adapters/graph/writers.py` | 321 | 0 | 84 | 84 | 0 | 100.0 | 100.0 | – |
| `src/emh/adapters/memory.py` | 57 | 0 | 10 | 10 | 0 | 100.0 | 100.0 | – |
| `src/emh/adapters/sharepoint/__init__.py` | 0 | 0 | 0 | 0 | 0 | 100.0 | 100.0 | – |
| `src/emh/adapters/sharepoint/library.py` | 50 | 0 | 16 | 16 | 0 | 100.0 | 100.0 | – |
| `src/emh/adapters/sql/__init__.py` | 0 | 0 | 0 | 0 | 0 | 100.0 | 100.0 | – |
| `src/emh/adapters/sql/azure.py` | 70 | 0 | 14 | 14 | 0 | 100.0 | 100.0 | – |
| `src/emh/adapters/sql/sqlite.py` | 32 | 0 | 0 | 0 | 0 | 100.0 | 100.0 | – |
| `src/emh/adapters/sql/state.py` | 213 | 0 | 46 | 46 | 0 | 100.0 | 100.0 | – |
| `src/emh/adapters/sql/statements.py` | 7 | 0 | 0 | 0 | 0 | 100.0 | 100.0 | – |
| `src/emh/adapters/sql/store.py` | 314 | 0 | 44 | 44 | 0 | 100.0 | 100.0 | – |
| `src/emh/app/__init__.py` | 0 | 0 | 0 | 0 | 0 | 100.0 | 100.0 | – |
| `src/emh/app/cli.py` | 309 | 0 | 46 | 46 | 0 | 100.0 | 100.0 | – |
| `src/emh/app/evaluation.py` | 180 | 0 | 34 | 34 | 0 | 100.0 | 100.0 | – |
| `src/emh/app/handlers.py` | 129 | 0 | 44 | 44 | 0 | 100.0 | 100.0 | – |
| `src/emh/app/probe.py` | 31 | 0 | 6 | 6 | 0 | 100.0 | 100.0 | – |
| `src/emh/app/settings.py` | 125 | 0 | 46 | 46 | 0 | 100.0 | 100.0 | – |
| `src/emh/app/subscriptions.py` | 131 | 0 | 36 | 36 | 0 | 100.0 | 100.0 | – |
| `src/emh/app/sweeps.py` | 138 | 0 | 40 | 40 | 0 | 100.0 | 100.0 | – |
| `src/emh/app/wake.py` | 49 | 0 | 18 | 18 | 0 | 100.0 | 100.0 | – |
| `src/emh/app/webhook.py` | 156 | 0 | 54 | 54 | 0 | 100.0 | 100.0 | – |
| `src/emh/app/worker.py` | 150 | 0 | 26 | 26 | 0 | 100.0 | 100.0 | – |
| `src/emh/app/writers.py` | 48 | 0 | 16 | 16 | 0 | 100.0 | 100.0 | – |
| `src/emh/contracts/__init__.py` | 119 | 0 | 58 | 58 | 0 | 100.0 | 100.0 | – |
| `src/emh/domain/__init__.py` | 0 | 0 | 0 | 0 | 0 | 100.0 | 100.0 | – |
| `src/emh/domain/branch_calendar.py` | 112 | 0 | 44 | 44 | 0 | 100.0 | 100.0 | – |
| `src/emh/domain/client_tier.py` | 53 | 0 | 20 | 20 | 0 | 100.0 | 100.0 | – |
| `src/emh/domain/enums.py` | 200 | 0 | 0 | 0 | 0 | 100.0 | 100.0 | – |
| `src/emh/domain/errors.py` | 4 | 0 | 0 | 0 | 0 | 100.0 | 100.0 | – |
| `src/emh/domain/facts.py` | 153 | 0 | 74 | 74 | 0 | 100.0 | 100.0 | – |
| `src/emh/domain/keys.py` | 170 | 0 | 60 | 60 | 0 | 100.0 | 100.0 | – |
| `src/emh/domain/linking.py` | 117 | 0 | 56 | 56 | 0 | 100.0 | 100.0 | – |
| `src/emh/domain/model.py` | 377 | 0 | 84 | 84 | 0 | 100.0 | 100.0 | – |
| `src/emh/domain/normalize.py` | 70 | 0 | 14 | 14 | 0 | 100.0 | 100.0 | – |
| `src/emh/domain/quotes.py` | 31 | 0 | 10 | 10 | 0 | 100.0 | 100.0 | – |
| `src/emh/domain/readmodel.py` | 57 | 0 | 18 | 18 | 0 | 100.0 | 100.0 | – |
| `src/emh/domain/refs/__init__.py` | 0 | 0 | 0 | 0 | 0 | 100.0 | 100.0 | – |
| `src/emh/domain/refs/awb.py` | 17 | 0 | 4 | 4 | 0 | 100.0 | 100.0 | – |
| `src/emh/domain/refs/cw_job.py` | 12 | 0 | 0 | 0 | 0 | 100.0 | 100.0 | – |
| `src/emh/domain/refs/iso6346.py` | 29 | 0 | 10 | 10 | 0 | 100.0 | 100.0 | – |
| `src/emh/domain/refs/labeled.py` | 32 | 0 | 10 | 10 | 0 | 100.0 | 100.0 | – |
| `src/emh/domain/refs/recognize.py` | 46 | 0 | 10 | 10 | 0 | 100.0 | 100.0 | – |
| `src/emh/domain/rules.py` | 110 | 0 | 30 | 30 | 0 | 100.0 | 100.0 | – |
| `src/emh/domain/states.py` | 5 | 0 | 0 | 0 | 0 | 100.0 | 100.0 | – |
| `src/emh/domain/timestamps.py` | 38 | 0 | 14 | 14 | 0 | 100.0 | 100.0 | – |
| `src/emh/domain/validators.py` | 177 | 0 | 96 | 96 | 0 | 100.0 | 100.0 | – |
| `src/emh/domain/window.py` | 77 | 0 | 14 | 14 | 0 | 100.0 | 100.0 | – |
| `src/emh/effects/__init__.py` | 0 | 0 | 0 | 0 | 0 | 100.0 | 100.0 | – |
| `src/emh/effects/dispatch.py` | 231 | 0 | 66 | 66 | 0 | 100.0 | 100.0 | – |
| `src/emh/effects/fence.py` | 25 | 0 | 10 | 10 | 0 | 100.0 | 100.0 | – |
| `src/emh/effects/outbox.py` | 51 | 0 | 18 | 18 | 0 | 100.0 | 100.0 | – |
| `src/emh/filing/__init__.py` | 0 | 0 | 0 | 0 | 0 | 100.0 | 100.0 | – |
| `src/emh/filing/controlled.py` | 51 | 0 | 18 | 18 | 0 | 100.0 | 100.0 | – |
| `src/emh/filing/ews_inventory.py` | 67 | 0 | 22 | 22 | 0 | 100.0 | 100.0 | – |
| `src/emh/filing/invoices.py` | 23 | 0 | 6 | 6 | 0 | 100.0 | 100.0 | – |
| `src/emh/filing/matrix.py` | 112 | 0 | 18 | 18 | 0 | 100.0 | 100.0 | – |
| `src/emh/filing/propose.py` | 241 | 0 | 94 | 94 | 0 | 100.0 | 100.0 | – |
| `src/emh/filing/pst/__init__.py` | 0 | 0 | 0 | 0 | 0 | 100.0 | 100.0 | – |
| `src/emh/filing/pst/import_plan.py` | 99 | 0 | 14 | 14 | 0 | 100.0 | 100.0 | – |
| `src/emh/filing/pst/inventory.py` | 73 | 0 | 24 | 24 | 0 | 100.0 | 100.0 | – |
| `src/emh/filing/pst/manifest.py` | 26 | 0 | 0 | 0 | 0 | 100.0 | 100.0 | – |
| `src/emh/filing/pst/reconcile.py` | 25 | 0 | 0 | 0 | 0 | 100.0 | 100.0 | – |
| `src/emh/filing/retention.py` | 55 | 0 | 18 | 18 | 0 | 100.0 | 100.0 | – |
| `src/emh/filing/review_folder.py` | 50 | 0 | 12 | 12 | 0 | 100.0 | 100.0 | – |
| `src/emh/filing/routing.py` | 61 | 0 | 32 | 32 | 0 | 100.0 | 100.0 | – |
| `src/emh/inbound/__init__.py` | 0 | 0 | 0 | 0 | 0 | 100.0 | 100.0 | – |
| `src/emh/inbound/capture.py` | 162 | 0 | 46 | 46 | 0 | 100.0 | 100.0 | – |
| `src/emh/inbound/deadlines.py` | 59 | 0 | 10 | 10 | 0 | 100.0 | 100.0 | – |
| `src/emh/inbound/draft.py` | 61 | 0 | 20 | 20 | 0 | 100.0 | 100.0 | – |
| `src/emh/inbound/edge.py` | 26 | 0 | 8 | 8 | 0 | 100.0 | 100.0 | – |
| `src/emh/inbound/followup.py` | 42 | 0 | 20 | 20 | 0 | 100.0 | 100.0 | – |
| `src/emh/inbound/identity.py` | 93 | 0 | 16 | 16 | 0 | 100.0 | 100.0 | – |
| `src/emh/inbound/intent.py` | 36 | 0 | 6 | 6 | 0 | 100.0 | 100.0 | – |
| `src/emh/inbound/mime.py` | 269 | 0 | 88 | 88 | 0 | 100.0 | 100.0 | – |
| `src/emh/inbound/pipeline.py` | 320 | 0 | 86 | 86 | 0 | 100.0 | 100.0 | – |
| `src/emh/inbound/ports.py` | 39 | 0 | 0 | 0 | 0 | 100.0 | 100.0 | – |
| `src/emh/inbound/proposals.py` | 9 | 0 | 0 | 0 | 0 | 100.0 | 100.0 | – |
| `src/emh/inbound/quote_cycle.py` | 42 | 0 | 14 | 14 | 0 | 100.0 | 100.0 | – |
| `src/emh/inbound/references.py` | 19 | 0 | 6 | 6 | 0 | 100.0 | 100.0 | – |
| `src/emh/inbound/risk.py` | 124 | 0 | 60 | 60 | 0 | 100.0 | 100.0 | – |
| `src/emh/inbound/separate.py` | 214 | 0 | 78 | 78 | 0 | 100.0 | 100.0 | – |
| `src/emh/inbound/settings.py` | 35 | 0 | 0 | 0 | 0 | 100.0 | 100.0 | – |
| `src/emh/inbound/threads.py` | 45 | 0 | 6 | 6 | 0 | 100.0 | 100.0 | – |
| `src/emh/inbound/trust.py` | 28 | 0 | 12 | 12 | 0 | 100.0 | 100.0 | – |
| `src/emh/measure/__init__.py` | 0 | 0 | 0 | 0 | 0 | 100.0 | 100.0 | – |
| `src/emh/measure/baseline.py` | 87 | 0 | 30 | 30 | 0 | 100.0 | 100.0 | – |
| `src/emh/measure/charter.py` | 65 | 0 | 10 | 10 | 0 | 100.0 | 100.0 | – |
| `src/emh/measure/corpus.py` | 96 | 0 | 32 | 32 | 0 | 100.0 | 100.0 | – |
| `src/emh/measure/evaluate.py` | 255 | 0 | 90 | 90 | 0 | 100.0 | 100.0 | – |
| `src/emh/measure/publish.py` | 62 | 0 | 6 | 6 | 0 | 100.0 | 100.0 | – |
| `src/emh/measure/render.py` | 62 | 0 | 14 | 14 | 0 | 100.0 | 100.0 | – |
| `src/emh/measure/scorecard.py` | 142 | 0 | 40 | 40 | 0 | 100.0 | 100.0 | – |
| `src/emh/measure/weeks.py` | 27 | 0 | 2 | 2 | 0 | 100.0 | 100.0 | – |
| `src/emh/notify/__init__.py` | 0 | 0 | 0 | 0 | 0 | 100.0 | 100.0 | – |
| `src/emh/notify/count.py` | 73 | 0 | 20 | 20 | 0 | 100.0 | 100.0 | – |
| `src/emh/obs/__init__.py` | 0 | 0 | 0 | 0 | 0 | 100.0 | 100.0 | – |
| `src/emh/obs/alarms.py` | 19 | 0 | 4 | 4 | 0 | 100.0 | 100.0 | – |
| `src/emh/obs/catalog.py` | 55 | 0 | 20 | 20 | 0 | 100.0 | 100.0 | – |
| `src/emh/obs/logs.py` | 34 | 0 | 4 | 4 | 0 | 100.0 | 100.0 | – |
| `src/emh/obs/metrics.py` | 28 | 0 | 10 | 10 | 0 | 100.0 | 100.0 | – |
| `src/emh/obs/redact.py` | 52 | 0 | 16 | 16 | 0 | 100.0 | 100.0 | – |
| `src/emh/obs/telemetry.py` | 57 | 0 | 6 | 6 | 0 | 100.0 | 100.0 | – |
| `src/emh/ports/__init__.py` | 0 | 0 | 0 | 0 | 0 | 100.0 | 100.0 | – |
| `src/emh/ports/docs.py` | 19 | 0 | 0 | 0 | 0 | 100.0 | 100.0 | – |
| `src/emh/ports/effects.py` | 31 | 0 | 4 | 4 | 0 | 100.0 | 100.0 | – |
| `src/emh/ports/files.py` | 18 | 0 | 0 | 0 | 0 | 100.0 | 100.0 | – |
| `src/emh/ports/journal.py` | 32 | 0 | 0 | 0 | 0 | 100.0 | 100.0 | – |
| `src/emh/ports/layout.py` | 13 | 0 | 0 | 0 | 0 | 100.0 | 100.0 | – |
| `src/emh/ports/queue.py` | 20 | 0 | 0 | 0 | 0 | 100.0 | 100.0 | – |
| `src/emh/ports/store.py` | 52 | 0 | 10 | 10 | 0 | 100.0 | 100.0 | – |
| `src/emh/templates/__init__.py` | 0 | 0 | 0 | 0 | 0 | 100.0 | 100.0 | – |
| `src/emh/templates/apply.py` | 46 | 0 | 16 | 16 | 0 | 100.0 | 100.0 | – |
| `src/emh/templates/drift.py` | 32 | 0 | 12 | 12 | 0 | 100.0 | 100.0 | – |
| `src/emh/templates/plan.py` | 57 | 0 | 12 | 12 | 0 | 100.0 | 100.0 | – |
| **total** | 9721 | 0 | 2586 | 2586 | 0 | **100.0** | **100.0** | |

`window.py` lines 48 and 49, the `ZoneInfoNotFoundError` guard that the zone set above it makes unreachable, carry `pragma: no cover`, which coverage.py honors.

## Property tests (hypothesis, profile `ci`)

| Test | Passing examples | Failing | Stopped because |
|---|---|---|---|
| `test_a_sanitized_name_is_allowed_capped_and_stable` | 200 | 0 | settings.max_examples=200 |
| `test_the_lines_of_the_new_part_give_the_new_part_again` | 200 | 0 | settings.max_examples=200 |
| `test_no_field_lets_an_address_through` | 200 | 0 | settings.max_examples=200 |
| `test_key_equality_sensitivity_and_no_shifting` | 200 | 0 | settings.max_examples=200 |
| `test_window_matches_the_local_iso_calendar` | 200 | 0 | settings.max_examples=200 |
| `test_every_minute_of_a_tricky_day_has_exactly_one_window[2026-11-01]` | 200 | 0 | settings.max_examples=200 |
| `test_every_minute_of_a_tricky_day_has_exactly_one_window[2027-03-14]` | 200 | 0 | settings.max_examples=200 |
| `test_every_minute_of_a_tricky_day_has_exactly_one_window[2026-12-31]` | 200 | 0 | settings.max_examples=200 |
| `test_every_minute_of_a_tricky_day_has_exactly_one_window[2027-01-03]` | 200 | 0 | settings.max_examples=200 |
| `test_every_minute_of_a_tricky_day_has_exactly_one_window[2027-01-04]` | 200 | 0 | settings.max_examples=200 |
| `test_iso6346_detects_every_single_substitution_unless_a_remainder_is_ten` | 200 | 0 | settings.max_examples=200 |
| `test_awb_pass_rates_are_one_in_ten_and_one_in_seven` | 200 | 0 | settings.max_examples=200 |
| `test_a_passed_check_digit_alone_never_links` | 200 | 0 | settings.max_examples=200 |
| `test_invisible_or_wide_characters_never_link` | 200 | 0 | settings.max_examples=200 |
| `test_recognition_normalization_is_idempotent` | 200 | 0 | settings.max_examples=200 |
| `test_resolved_implies_the_strict_rule` | 200 | 0 | settings.max_examples=200 |
| `test_every_sequence_keeps_the_contract` | 200 | 0 | settings.max_examples=200 |
| `test_every_state_and_fact_pair` | 200 | 0 | settings.max_examples=200 |
| `test_a_reference_only_in_the_quote_never_links` | 200 | 0 | settings.max_examples=200 |
| `test_the_new_part_beats_the_quote` | 200 | 0 | settings.max_examples=200 |
| `test_an_unsplittable_message_never_links` | 200 | 0 | settings.max_examples=200 |
| `test_any_sequence_of_duplicate_and_shuffled_deliveries_gives_one_item_and_one_effect` | 200 | 0 | settings.max_examples=200 |
| `test_line_numbers_round_trip_as_ranges` | 200 | 0 | settings.max_examples=200 |
| `test_ent26_pareto_properties` | 200 | 0 | settings.max_examples=200 |

## Mutation gate

No `mutants/` directory in this tree: run `python3 -I tools/mutation_gate.py run` (see MUTANTS.md).

## Test groups

| Group | Directory | Tests |
|---|---|---|
| adapters | `tests/adapters/` | 35 |
| app | `tests/app/` | 216 |
| clock | `tests/clock/` | 15 |
| contract | `tests/contract/` | 11 |
| effects | `tests/effects/` | 199 |
| eval | `tests/eval/` | 84 |
| fault | `tests/fault/` | 29 |
| filing | `tests/filing/` | 117 |
| inbound | `tests/inbound/` | 249 |
| measure | `tests/measure/` | 27 |
| obs | `tests/obs/` | 31 |
| property | `tests/property/` | 19 |
| release | `tests/release/` | 35 |
| static | `tests/static/` | 64 |
| store | `tests/store/` | 49 |
| unit | `tests/unit/` | 369 |
| v1risks | `tests/v1risks/` | 5 |

## Gates this run does not do

- Bicep what-if, which needs Azure (deploy.yml keeps it as an artifact); the T-SQL schema on SQL Server, which
  the CI job `sql-server` runs (O16); the tenant tests of Design 5.10
- the scorecard sweep clock tests (C6)

## coverage report

```
Name                                          Stmts   Miss Branch BrPart   Cover   Missing
------------------------------------------------------------------------------------------
app/function_app.py                             282      0     32      0  100.0%
src/emh/__init__.py                               1      0      0      0  100.0%
src/emh/adapters/__init__.py                      0      0      0      0  100.0%
src/emh/adapters/cargowise/__init__.py            0      0      0      0  100.0%
src/emh/adapters/cargowise/edocs_mock.py          9      0      0      0  100.0%
src/emh/adapters/cargowise/export_reader.py      92      0     32      0  100.0%
src/emh/adapters/fakes/__init__.py                0      0      0      0  100.0%
src/emh/adapters/fakes/filing.py                 62      0     10      0  100.0%
src/emh/adapters/fakes/targets.py               270      0     56      0  100.0%
src/emh/adapters/files/__init__.py                0      0      0      0  100.0%
src/emh/adapters/files/local.py                  34      0     10      0  100.0%
src/emh/adapters/graph/__init__.py                0      0      0      0  100.0%
src/emh/adapters/graph/client.py                 96      0     22      0  100.0%
src/emh/adapters/graph/subscriptions.py         112      0     32      0  100.0%
src/emh/adapters/graph/writers.py               321      0     84      0  100.0%
src/emh/adapters/memory.py                       57      0     10      0  100.0%
src/emh/adapters/sharepoint/__init__.py           0      0      0      0  100.0%
src/emh/adapters/sharepoint/library.py           50      0     16      0  100.0%
src/emh/adapters/sql/__init__.py                  0      0      0      0  100.0%
src/emh/adapters/sql/azure.py                    70      0     14      0  100.0%
src/emh/adapters/sql/sqlite.py                   32      0      0      0  100.0%
src/emh/adapters/sql/state.py                   213      0     46      0  100.0%
src/emh/adapters/sql/statements.py                7      0      0      0  100.0%
src/emh/adapters/sql/store.py                   314      0     44      0  100.0%
src/emh/app/__init__.py                           0      0      0      0  100.0%
src/emh/app/cli.py                              309      0     46      0  100.0%
src/emh/app/evaluation.py                       180      0     34      0  100.0%
src/emh/app/handlers.py                         129      0     44      0  100.0%
src/emh/app/probe.py                             31      0      6      0  100.0%
src/emh/app/settings.py                         125      0     46      0  100.0%
src/emh/app/subscriptions.py                    131      0     36      0  100.0%
src/emh/app/sweeps.py                           138      0     40      0  100.0%
src/emh/app/wake.py                              49      0     18      0  100.0%
src/emh/app/webhook.py                          156      0     54      0  100.0%
src/emh/app/worker.py                           150      0     26      0  100.0%
src/emh/app/writers.py                           48      0     16      0  100.0%
src/emh/contracts/__init__.py                   119      0     58      0  100.0%
src/emh/domain/__init__.py                        0      0      0      0  100.0%
src/emh/domain/branch_calendar.py               112      0     44      0  100.0%
src/emh/domain/client_tier.py                    53      0     20      0  100.0%
src/emh/domain/enums.py                         200      0      0      0  100.0%
src/emh/domain/errors.py                          4      0      0      0  100.0%
src/emh/domain/facts.py                         153      0     74      0  100.0%
src/emh/domain/keys.py                          170      0     60      0  100.0%
src/emh/domain/linking.py                       117      0     56      0  100.0%
src/emh/domain/model.py                         377      0     84      0  100.0%
src/emh/domain/normalize.py                      70      0     14      0  100.0%
src/emh/domain/quotes.py                         31      0     10      0  100.0%
src/emh/domain/readmodel.py                      57      0     18      0  100.0%
src/emh/domain/refs/__init__.py                   0      0      0      0  100.0%
src/emh/domain/refs/awb.py                       17      0      4      0  100.0%
src/emh/domain/refs/cw_job.py                    12      0      0      0  100.0%
src/emh/domain/refs/iso6346.py                   29      0     10      0  100.0%
src/emh/domain/refs/labeled.py                   32      0     10      0  100.0%
src/emh/domain/refs/recognize.py                 46      0     10      0  100.0%
src/emh/domain/rules.py                         110      0     30      0  100.0%
src/emh/domain/states.py                          5      0      0      0  100.0%
src/emh/domain/timestamps.py                     38      0     14      0  100.0%
src/emh/domain/validators.py                    177      0     96      0  100.0%
src/emh/domain/window.py                         77      0     14      0  100.0%
src/emh/effects/__init__.py                       0      0      0      0  100.0%
src/emh/effects/dispatch.py                     231      0     66      0  100.0%
src/emh/effects/fence.py                         25      0     10      0  100.0%
src/emh/effects/outbox.py                        51      0     18      0  100.0%
src/emh/filing/__init__.py                        0      0      0      0  100.0%
src/emh/filing/controlled.py                     51      0     18      0  100.0%
src/emh/filing/ews_inventory.py                  67      0     22      0  100.0%
src/emh/filing/invoices.py                       23      0      6      0  100.0%
src/emh/filing/matrix.py                        112      0     18      0  100.0%
src/emh/filing/propose.py                       241      0     94      0  100.0%
src/emh/filing/pst/__init__.py                    0      0      0      0  100.0%
src/emh/filing/pst/import_plan.py                99      0     14      0  100.0%
src/emh/filing/pst/inventory.py                  73      0     24      0  100.0%
src/emh/filing/pst/manifest.py                   26      0      0      0  100.0%
src/emh/filing/pst/reconcile.py                  25      0      0      0  100.0%
src/emh/filing/retention.py                      55      0     18      0  100.0%
src/emh/filing/review_folder.py                  50      0     12      0  100.0%
src/emh/filing/routing.py                        61      0     32      0  100.0%
src/emh/inbound/__init__.py                       0      0      0      0  100.0%
src/emh/inbound/capture.py                      162      0     46      0  100.0%
src/emh/inbound/deadlines.py                     59      0     10      0  100.0%
src/emh/inbound/draft.py                         61      0     20      0  100.0%
src/emh/inbound/edge.py                          26      0      8      0  100.0%
src/emh/inbound/followup.py                      42      0     20      0  100.0%
src/emh/inbound/identity.py                      93      0     16      0  100.0%
src/emh/inbound/intent.py                        36      0      6      0  100.0%
src/emh/inbound/mime.py                         269      0     88      0  100.0%
src/emh/inbound/pipeline.py                     320      0     86      0  100.0%
src/emh/inbound/ports.py                         39      0      0      0  100.0%
src/emh/inbound/proposals.py                      9      0      0      0  100.0%
src/emh/inbound/quote_cycle.py                   42      0     14      0  100.0%
src/emh/inbound/references.py                    19      0      6      0  100.0%
src/emh/inbound/risk.py                         124      0     60      0  100.0%
src/emh/inbound/separate.py                     214      0     78      0  100.0%
src/emh/inbound/settings.py                      35      0      0      0  100.0%
src/emh/inbound/threads.py                       45      0      6      0  100.0%
src/emh/inbound/trust.py                         28      0     12      0  100.0%
src/emh/measure/__init__.py                       0      0      0      0  100.0%
src/emh/measure/baseline.py                      87      0     30      0  100.0%
src/emh/measure/charter.py                       65      0     10      0  100.0%
src/emh/measure/corpus.py                        96      0     32      0  100.0%
src/emh/measure/evaluate.py                     255      0     90      0  100.0%
src/emh/measure/publish.py                       62      0      6      0  100.0%
src/emh/measure/render.py                        62      0     14      0  100.0%
src/emh/measure/scorecard.py                    142      0     40      0  100.0%
src/emh/measure/weeks.py                         27      0      2      0  100.0%
src/emh/notify/__init__.py                        0      0      0      0  100.0%
src/emh/notify/count.py                          73      0     20      0  100.0%
src/emh/obs/__init__.py                           0      0      0      0  100.0%
src/emh/obs/alarms.py                            19      0      4      0  100.0%
src/emh/obs/catalog.py                           55      0     20      0  100.0%
src/emh/obs/logs.py                              34      0      4      0  100.0%
src/emh/obs/metrics.py                           28      0     10      0  100.0%
src/emh/obs/redact.py                            52      0     16      0  100.0%
src/emh/obs/telemetry.py                         57      0      6      0  100.0%
src/emh/ports/__init__.py                         0      0      0      0  100.0%
src/emh/ports/docs.py                            19      0      0      0  100.0%
src/emh/ports/effects.py                         31      0      4      0  100.0%
src/emh/ports/files.py                           18      0      0      0  100.0%
src/emh/ports/journal.py                         32      0      0      0  100.0%
src/emh/ports/layout.py                          13      0      0      0  100.0%
src/emh/ports/queue.py                           20      0      0      0  100.0%
src/emh/ports/store.py                           52      0     10      0  100.0%
src/emh/templates/__init__.py                     0      0      0      0  100.0%
src/emh/templates/apply.py                       46      0     16      0  100.0%
src/emh/templates/drift.py                       32      0     12      0  100.0%
src/emh/templates/plan.py                        57      0     12      0  100.0%
------------------------------------------------------------------------------------------
TOTAL                                          9721      0   2586      0  100.0%
```

## pytest output (last lines)

```
.................... [ 18%]
........................................................................ [ 23%]
........................................................................ [ 27%]
........................................................................ [ 32%]
........................................................................ [ 37%]
........................................................................ [ 41%]
........................................................................ [ 46%]
........................................................................ [ 50%]
........................................................................ [ 55%]
........................................................................ [ 60%]
........................................................................ [ 64%]
........................................................................ [ 69%]
........................................................................ [ 74%]
........................................................................ [ 78%]
........................................................................ [ 83%]
........................................................................ [ 88%]
........................................................................ [ 92%]
........................................................................ [ 97%]
..........................................                               [100%]
1554 passed in 143.67s (0:02:23)
```
