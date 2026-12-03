# Tests run

Run on 2026-12-01 with Python 3.13.18 on Linux. Command: `python tools/tests_run.py --write`, which runs the same suite as `python -m unittest discover -s tests -t .` and measures branch coverage.

**Result: 398 tests, 398 passed, 0 failed, 0 skipped. Branch coverage 100.0 percent.**

## Tests by file

| File | Tests |
|---|---|
| tests/test_authority.py | 84 |
| tests/test_billing.py | 16 |
| tests/test_cli.py | 6 |
| tests/test_clock.py | 40 |
| tests/test_contracts.py | 19 |
| tests/test_export.py | 10 |
| tests/test_notices.py | 12 |
| tests/test_office_script.py | 3 |
| tests/test_orders.py | 21 |
| tests/test_review_findings.py | 26 |
| tests/test_roster.py | 34 |
| tests/test_scenario.py | 61 |
| tests/test_shipments.py | 30 |
| tests/test_trace.py | 10 |
| tests/test_work.py | 26 |

## Branch coverage by module

| Module | Statements | Missed | Branches | Partial | Covered |
|---|---|---|---|---|---|
| __init__.py | 2 | 0 | 0 | 0 | 100.0% |
| __main__.py | 2 | 0 | 0 | 0 | 100.0% |
| authority.py | 186 | 0 | 100 | 0 | 100.0% |
| billing.py | 85 | 0 | 28 | 0 | 100.0% |
| canon.py | 17 | 0 | 0 | 0 | 100.0% |
| cli.py | 48 | 0 | 14 | 0 | 100.0% |
| contracts.py | 93 | 0 | 52 | 0 | 100.0% |
| deskclock.py | 72 | 0 | 18 | 0 | 100.0% |
| export.py | 59 | 0 | 2 | 0 | 100.0% |
| notices.py | 75 | 0 | 28 | 0 | 100.0% |
| orders.py | 133 | 0 | 26 | 0 | 100.0% |
| roster.py | 143 | 0 | 52 | 0 | 100.0% |
| scenario.py | 205 | 0 | 36 | 0 | 100.0% |
| shipments.py | 162 | 0 | 44 | 0 | 100.0% |
| timefmt.py | 21 | 0 | 6 | 0 | 100.0% |
| work.py | 146 | 0 | 46 | 0 | 100.0% |
| TOTAL | 1449 | 0 | 452 | 0 | 100.0% |

## Acceptance cases and their tests

| Case | Test | Outcome |
|---|---|---|
| R01 | test_R01_conflict_opens_on_material_field | passed |
| R01 | test_R01_open_conflict_blocks_acceptance | passed |
| R01 | test_R01_confirmation_resolves_and_acceptance_follows | passed |
| R01 | test_R01_edi_cannot_accept | passed |
| R01 | test_R01_booking_waits_for_acceptance | passed |
| R01 | test_R01_replay_outcomes | passed |
| R02 | test_R02_wrong_pickup_is_quarantined | passed |
| R02 | test_R02_one_exception_with_due_before_cutoff | passed |
| R02 | test_R02_customer_view_keeps_last_verified_fact | passed |
| R02 | test_R02_corrected_cmr_verifies_and_closes | passed |
| R02 | test_R02_replay_outcomes | passed |
| R02b | test_R02b_dead_feed_routes_to_it | passed |
| R02b | test_R02b_quiet_healthy_feed_stays_with_operations | passed |
| R02b | test_R02b_one_incident_names_all_shipments | passed |
| R03 | test_R03_absence_moves_files_to_interim_owner | passed |
| R03 | test_R03_deputy_accepts_inside_window | passed |
| R03 | test_R03_window_timeout_names_interim_owner | passed |
| R03 | test_R03_deputy_escalates_above_own_limit | passed |
| R03 | test_R03_deputy_does_not_inherit_primary_limit | passed |
| R03 | test_R03_replay_outcomes | passed |
| R04 | test_R04_destination_event_waits_for_delivery_and_pod | passed |
| R04 | test_R04_ready_creates_task_not_invoice | passed |
| R04 | test_R04_operator_cannot_release | passed |
| R04 | test_R04_wrong_recipient_refused | passed |
| R04 | test_R04_release_is_once | passed |
| R04 | test_R04_replay_outcomes | passed |
| R05 | test_R05_only_owner_may_speak | passed |
| R05 | test_R05_second_draft_goes_to_review | passed |
| R05 | test_R05_retry_creates_no_second_fact | passed |
| R05 | test_R05_unverified_fact_blocked | passed |
| R05 | test_R05_commercial_content_blocked | passed |
| R05 | test_R05_replay_outcomes | passed |

## Skipped

None.
