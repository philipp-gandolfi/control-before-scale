# Every Handoff Has a Home · offline reference

Ed1.0 | MODEL only | Python 3.10+

From this folder, run `python -B -m unittest discover -s tests -t .`. Allow five minutes to read the model
and run the suite. No network or CargoWise connection is used. Optional
`jsonschema` enables the independent schema cross-check.

| Where | Use |
|---|---|
| `canon/` | Single source for scope, facts, identity, route, time, labels, access, cases and OPEN points |
| `src/handoff_home/` | Model rules, normalization, projections and the SQLite store |
| `schemas/`, `fixtures/` | Contracts and model input. See `fixtures/MANIFEST.csv`. |
| `tests/`, `baseline/` | Main suite and the unchanged review sketch with its provenance |
| `docs/`, `copy/` | Checked parity, fix-to-test map and copy generated from templates |
| `exports/`, `run_sheet/` | Working CSVs and the H0 result form |
| `tools/` | Generation, check, test recording, mutation and packaging |
| `TESTS_RUN.md`, `COVERAGE.txt`, `RULE_MUTANTS.md` | Dated recorded evidence |

## Replay the three pickup paths

```sh
python -B -m unittest tests.test_readback tests.test_parity tests.test_coalescing -v
python -B tools/build_all.py --check
python -B tools/build_all.py --release
```

Open `docs/PARITY_RECORD.md` for eleven normalized values and the expected
hash. The work items, exact rules and test references are in the kit's
`02_Technical_Design.md` and `03_Pilot_and_Acceptance.md`.

## Decisions

| Decision | Rule | Reason | Offline test |
| --- | --- | --- | --- |
| D-01 | CargoWise stays the system of record. The reference holds identity, evidence and publication state only. | A portal or an adapter that computes its own status drifts from CargoWise and becomes a second record. | test_three_paths_share_one_parity_hash |
| D-02 | Two identities, never mixed. Order key: verified organization, namespace, customer order ID. Transport key: verified organization, channel and transport message ID for customers; authenticated source, path and transport message ID for partners. | A message ID is private and only unique inside its sender's scope. Keying it alone swallowed a second organization's order (GAP-01). | test_same_transport_id_in_second_org_keeps_both_orders |
| D-03 | The organization and the partner come from the channel envelope, never from the payload. A payload claim must match or the message is held. | The envelope is set by the adapter that authenticated the sender. The payload is content. | test_payload_org_claim_must_match_verified_org; test_payload_source_must_match_authenticated_source |
| D-04 | Saved requires a listed reader, the order's scope and shipping entitlement, the observed order key, the stored facts hash and a time at or after receipt and strictly before the earliest booking. A replay must match the original check. | H0-S1 requires evidence that the customer can see the saved order before booking (GAP-09). | test_readback_requires_the_observed_order_key; test_readback_reference_replays_only_the_same_check; test_readback_at_or_after_first_booking_is_refused |
| D-05 | Partner events bind through the booking. The booking assigns one partner to one leg of one order. The event must come from that authenticated partner, on that leg, for the ordered container, at the agreed place. | Partners know the booking they received, not the customer's order. The booking is also what makes a source authorized (GAP-03). | test_assigned_partner_pickup_at_agreed_facility_verifies; test_pickup_at_another_facility_is_rejected_for_basel_desk |
| D-06 | The evidence ID is derived from the physical event: order key, leg, container, event, classifier, place and minute in UTC. Source and path are excluded. | The same pickup on three paths must be one fact with one notice (GAP-02). Each observation keeps its own IDs for audit. | test_same_pickup_on_three_paths_publishes_once; test_each_observation_is_kept_for_audit |
| D-07 | Parity compares eleven normalized fields and hashes them. Path, transport message ID, path reference, receive time and raw payload are excluded. | These are what decide what the customer sees. The excluded fields differ by design (GAP-06). | test_three_paths_share_one_parity_hash; test_parity_excludes_transport_identity |
| D-08 | Exchanged times are ISO 8601 UTC with a Z, compared at minute precision. Explicit offsets convert. A time without a zone is refused as one work item. | A local portal time is normal. Guessing a zone is not (GAP-07). | test_offset_and_compact_times_normalize_to_utc_minute; test_time_without_zone_is_rejected_with_one_item |
| D-09 | Customer facts and their outbox rows commit together. A verified pickup can wait internally for Saved. Dispatch checks pause before each attempt and uses a stable retry token. | A crash between two writes must not leave a customer fact without its notice (GAP-05). | test_failure_after_evidence_rolls_back_evidence_and_outbox; test_retry_token_is_stable_and_downstream_dedupes |
| D-10 | The pilot publishes Saved and Picked up under the same order. Picked up waits for the prebooking Saved receipt. Later-module events stay as internal evidence. | Publication stays within the evidence and stage Kinward Freight can prove. | test_shipping_view_shows_only_the_pilot_facts; test_verified_pickup_waits_for_prebooking_receipt_before_publication |
| D-11 | Holds recover by rule where the rule can tell. OUT_OF_ORDER and RELEASE_MISSING are promoted once the missing fact arrives. DELIVERY_UNVERIFIED upgrades when the proof arrives. CONFLICTING_ACTUAL and TIME_ORDER wait for Operations. | Recovery must be testable. Only the desk can choose between two real-world claims. | test_held_event_is_promoted_when_predecessors_verify; test_conflicting_actual_is_held_for_operations |
| D-12 | Unusable partner payloads get a work item with an owner and deputy. A rejected message can be retried under the same transport ID. Verification closes its rejection work. | A message that does not bind is a work item, not a lost message and not a crash (GAP-08). | test_replayed_rejection_opens_no_second_item; test_rejected_pickup_can_be_resent_after_booking; test_rejected_wrong_container_can_be_corrected_on_same_message |
| D-13 | Planned and estimated reports are stored as planned. They never publish and open no item. | Estimates are normal in partner feeds. They also set the reference time for the overdue check. | test_planned_pickup_is_stored_without_a_milestone |
| D-14 | Feed failures open one incident per outage at a configurable threshold (PROPOSAL: 3). A valid empty reply resets the count and keeps the last verified record. The next good reply closes the incident. | One incident per feed, not one ticket per container. | test_failures_open_one_incident_at_the_threshold; test_overdue_pickup_waits_for_affected_feed_to_recover |
| D-15 | Two projections. The shipping projection has no invoice field and never reads the invoices table. The billing view shows invoices after a Finance release. | A null field is still a field (GAP-04). Billing and shipping are different people. | test_shipping_projection_has_no_invoice_field_after_release; test_only_finance_can_release_an_invoice |
| D-16 | Decision rights come from canon/access.json and are enforced in code: pause and resume, invoice release, order acceptance, booking. | The role card is only real if the system refuses the calls a role may not make. | test_decision_rights_hold; test_lead_can_pause_and_resume_publication; test_pause_during_first_send_stops_remaining_notices |
| D-17 | Language per component: Python with the standard library for rules, normalizers, tests and tools; SQL for the store; JSON Schema 2020-12 for contracts; CSV for working files; Markdown for copy. | Each is the best fit for its job. Python runs offline with one command. SQL constraints are what survive a restart and port to the store IT names. JSON Schema can be validated from any language a path is built in. | test_every_message_has_a_generated_schema; test_full_journey_messages_validate |
| D-18 | The canon is the single source. Schemas, working files, the run sheet, the parity record, the fix map, the fixture manifest and the copy are generated. Fixtures are validated against the timeline. A test fails on any drift. | Three documents that each type a time will eventually disagree. | test_generated_files_are_current; test_copy_times_and_ids_come_from_canon |

## Edit and record

Edit the canon or `copy/templates/`. Run `python -B tools/build_all.py`.
Run the suite. To record a verified edition, install the optional coverage,
jsonschema and pytest packages and run `python -B tools/record_run.py`
with `--python` for each supported interpreter installed. If the recorded
counts change, regenerate and rerun until `--check` and the record agree.

Build the working documents with `python -B tools/build_kit_docs.py PACKAGE_FOLDER`.
Use `python -B tools/make_zip.py --help` for package staging and checksums.
