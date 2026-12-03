# Every Order Has a Home · Reference implementation

**Version 0.2.0 · Edition 1.2 · November 30, 2026 · synthetic data only (MODEL)**

This folder states the order rules of the package as code that runs, so a Kinward Freight developer and the CargoWise administrator can see each rule work on the model order before A0, and check their own result against it afterward. It is a reference, not a product. CargoWise remains the proposed authority for the operational record. At A0, the administrator maps each business record here to a supported CargoWise object, field and operation (`../05_Working_Files/CargoWise_Mapping.csv`). Every rule must survive that mapping. The code it is written in does not have to.

Nothing here reads a clock, a network, a mailbox or a Kinward Freight system. Every time is passed in. Every company, person, reference, container and time is invented. Domains use the reserved `.example` suffix.

## What it proves on EO-MODEL-0241

The replay runs the 28 steps of the model order and writes `../05_Working_Files/MODEL_Order_Trace.csv`. It shows what the Org A shipping contact, the Org A billing contact and Org B see after every step, and which notices go out. The test suite compares that file with the replay byte for byte, so the trace and the rules cannot drift apart.

| Rule | Where | Proof |
|---|---|---|
| One business order per verified organization and customer order ID. Message IDs are transport keys only | `service.receive` | `tests/test_identity.py` |
| A message key recognizes a resend only with the same business key and facts. An unresolved input is read again when replayed after the fix | `service.receive` | `test_a_reused_message_key_with_another_order_id_is_another_order`, `test_an_unresolved_input_is_read_again_when_replayed_after_the_fix` |
| An equivalent copy by another channel is a second receipt, never a second order or a second notice | `service._repeat` | `test_edi_then_email_copy_is_one_order_with_two_receipts_and_one_receipt_notice` |
| A materially different copy is a change on the same order. A change that arrives by email needs verification | `service._repeat` | `test_a_materially_different_email_copy_is_a_change_to_verify_not_a_second_order` |
| An uncertain write is resolved by readback on the business key before any second write | `service._insert` | `test_an_uncertain_write_is_resolved_by_readback_before_any_second_write` |
| The order binds to the exact quote edition the customer accepted. Otherwise it stays In clarification | `quotes.py` | `tests/test_quote_edition.py` |
| An unknown quote and another organization's quote read the same to the customer | `quotes.NEEDS` | `test_unknown_and_other_organization_quotes_read_the_same_to_the_customer` |
| An accepted change after booking shows the affected leg as awaiting carrier confirmation, next to its stage once it moves. An older or undated confirmation never ends it | `service.decide_amendment`, `service._apply`, `view._phrase` | `tests/test_amendments.py` |
| The legs follow the accepted lines: an added line gets a leg, a removed line loses it and its booking goes to the owner to cancel, a new container count or route resets what no longer holds | `service._reconcile_legs`, `service._settle_equipment` | `test_an_added_line_gets_its_own_leg_and_the_order_is_no_longer_delivered`, `test_a_removed_line_leaves_the_view_and_its_booking_goes_to_the_owner_to_cancel` |
| A change can never rewrite what the carrier or destination operations have reported | `service._change_problem` | `test_a_change_cannot_rewrite_what_the_carrier_or_destination_already_reported` |
| Carrier evidence reaches the bound leg once. Location, leg and equipment must fit | `service.apply_evidence` | `tests/test_evidence.py` |
| A shipment reaches a container milestone only with its last container. Until then the customer sees progress | `service._apply`, `view._progress` | `test_one_of_two_containers_loaded_is_shown_as_progress_never_as_loaded` |
| A vessel departure or arrival counts for a leg only when every container was loaded before it | `Shipment.counts` | `test_a_departure_with_one_of_two_containers_loaded_leaves_the_leg_booked_and_operations_gets_the_gap`, `test_a_vessel_event_never_moves_a_leg_past_a_container_that_has_not_loaded` |
| Estimates are ordered by the publisher's creation time. An estimate without one is held for review. Two equally new estimates that disagree withdraw the date until one is confirmed | `Shipment.current_estimates`, `service._estimate` | `test_estimates_are_ordered_by_creation_time_not_by_arrival`, `test_two_equally_new_estimates_that_disagree_withdraw_the_eta_until_a_newer_one_settles_it` |
| A valid empty answer is a success that changes nothing else | `service.poll` | `test_a_valid_empty_answer_is_a_success_and_changes_nothing_else` |
| A failed feed opens one IT incident after the failure window. Later failures update it. Restoration closes it | `service.poll` | `test_failures_inside_the_window_open_nothing_and_the_window_opens_one_incident` |
| Results recorded out of order never move the last success back, backdate the window or end an outage early | `service.poll`, `service._record_success` | `test_a_success_recorded_late_with_an_earlier_time_does_not_end_the_outage` |
| The UN/LOCODE comes from the transport call or the event location; two different codes refuse the event | `adapters/dcsa_tnt_220._location` | `test_the_locode_is_read_from_the_transport_call_or_the_event_location` |
| An overdue milestone while the feed answers is an Operations item for the shipment owner, never an IT incident | `service.check_expected` | `test_an_overdue_milestone_with_a_healthy_feed_is_an_operations_item_not_an_incident` |
| Two reconciliations a day repair drift first, then retrieve, then check expected evidence | `service.reconcile` | `test_reconciliation_republishes_a_drifted_customer_view` |
| Only an authorized last-mile source changes delivery. Discharge and gate-out never do | `service.confirm_delivery` | `tests/test_split_delivery.py` |
| A draft invoice is internal. A released invoice reaches the billing role only. Only Finance releases | `view._may_see`, `service.release_invoice` | `tests/test_access.py` |
| Org B never sees a reference, a title, a count, a document or a notice | `service.view`, `view.customer_view` | `test_org_b_never_sees_a_reference_a_title_a_count_a_document_or_a_notice` |
| A hold freezes the customer view and notices. Resuming needs recorded evidence | `service.pause_publication` | `tests/test_hold.py` |
| One notice per subject per publication. A repeated or older fact gives none | `view.changes` | `tests/test_model_trace.py`, `tests/test_properties.py` |

## How to run

Python 3.13, as in Every Message Has a Home.

```
python -m pip install -e ".[dev]"
python -m pytest                                   # 348 tests
python -m eoh.replay                               # print the model order, step by step
python -m eoh.replay --check ../05_Working_Files/MODEL_Order_Trace.csv
python -m eoh.acceptance ../05_Working_Files/Acceptance_Matrix.csv
python tools/tests_run.py                          # all gates, writes TESTS_RUN.md
python tools/rule_mutants.py                       # breaks each rule on purpose, writes RULE_MUTANTS.md
```

The domain has no runtime dependency. `jsonschema` is needed only to validate the contracts.

## Gates (last run)

See `TESTS_RUN.md` and `RULE_MUTANTS.md`. At delivery: 348 tests pass, branch coverage is 100 percent (1,641 statements, 532 branches), and all 47 rule mutants are killed. Each mutant breaks one business rule in a copy of the code and must make a test fail. M16 and M20 survived their first run. M20 exposed a real gap: a restored feed kept its old failure start, so the next short outage would have opened an IT incident at once. A test now covers it. M16 exposed a redundant guard, which was removed.

A second independent review then ran ten scenarios against Edition 1.1, and every one exposed a real gap: a removed or added line left the legs as they were; an accepted change of destination left the old port in force; a change on a loaded leg disappeared from the view; a vessel departure counted for a partly loaded leg; more containers after loading kept "loaded"; a reused message key swallowed a second order and blocked the replay of an unresolved input; feed results recorded out of order closed an incident or backdated the window; a UN/LOCODE given only in the event location was lost; an undated confirmation ended a pending change; and of two equally new estimates the customer saw the first. Each scenario is now a test, each fix has a rule mutant (M23 to M47), and the model order's trace did not change.

## Layout

| Path | What it holds |
|---|---|
| `src/eoh/model.py` | Records and states |
| `src/eoh/keys.py` | Identity and normalization: order IDs, UN/LOCODE, facts |
| `src/eoh/quotes.py` | The accepted-edition rule and what the customer is asked for |
| `src/eoh/service.py` | Intake, acceptance, bookings, changes, evidence, feed health, reconciliation, delivery, documents, holds, publication |
| `src/eoh/view.py` | Published snapshot, rights per role, rendering, notices |
| `src/eoh/adapters/dcsa_tnt_220.py` | DCSA Track & Trace 2.2.0 events to evidence, or a refusal with a reason |
| `src/eoh/adapters/push.py` | Subscription and signature check for pushed notifications |
| `src/eoh/contracts/schemas/` | Eight JSON Schema contracts (Draft 2020-12) |
| `src/eoh/scenario.py` | The MODEL world and the 28 steps of EO-MODEL-0241 |
| `src/eoh/replay.py`, `src/eoh/acceptance.py` | The two commands above |
| `fixtures/dcsa_tnt_220_model_events.json` | The 15 MODEL carrier events in DCSA 2.2.0 shape, for the integration lead |
| `tests/` | 18 test files, including property tests (hypothesis), static checks and a traceability check from every acceptance case to its test |
| `tools/` | Test record and rule mutants |

## Contracts

`receipt.v1`, `order.v1`, `carrier-evidence.v1`, `feed-health.v1`, `work-item.v1`, `customer-view.v1`, `carrier-profile.v1` and `acceptance-record.v1`. They are the language-neutral part of the package. A .NET or CargoWise-side team can implement against them without this Python code. Appendix D of the Technical Design (`../02D_Contracts.md`) prints each one with an example. Every time is UTC with a literal `Z`. Every object refuses unknown properties. A carrier profile holds a pointer into Kinward Freight's secret store, never a secret. An acceptance record observed in a MODEL environment never passes.

## Porting to the selected path

1. Keep the rules and their tests. Replace `OrderStore` with the approved CargoWise operations (for example eAdaptor or a native workflow), and replace `scenario.py` with Kinward Freight's own test data.
2. Map each business record with `../05_Working_Files/CargoWise_Mapping.csv`. A rule that cannot be mapped to a supported operation is a gap for the A0 record, never a reason to drop the rule.
3. Implement the carrier adapter for the pinned profile. DCSA Track & Trace 2.2.0 is the public reference for a direct sea interface. A carrier's EDI or native CargoWise route can supply the same evidence (`../05_Working_Files/DCSA_Event_Map.csv`).
4. Run the replay against the ported system. Each row of the trace is an acceptance check.

## Decisions taken in this version

| ID | Decision |
|---|---|
| D-01 | The business key is organization, namespace `PO` and the normalized customer order ID. Branch scope can be added to the namespace where the agreement requires it |
| D-02 | Material facts are quote reference and edition, origin, destination, delivery address and each line (containers, equipment, ready date, pickup). Anything else is not material |
| D-03 | A change by email is recorded and marked for verification. It never takes effect without the owner's decision |
| D-04 | A later different change supersedes a pending one, and the superseded change is recorded |
| D-05 | Missing-milestone checks run at reconciliation, during desk hours, and only for a due time the feed has answered after |
| D-06 | The failure window runs from the first failure after the last success. A success resets it |
| D-07 | The customer view does not change on a failed feed. The difference between a quiet feed and a failed feed is internal |
| D-08 | Delivery state comes only from an authorized last-mile source. The POD has its own release |
| D-09 | Shipments follow the purchase order lines (S1 = line 1, S2 = line 2) in the model. Kinward Freight can split otherwise at acceptance |
| D-10 | Notices come from the difference between two published snapshots: at most one per subject per publication |
| D-11 | One leg is one sailing. A container loaded after its vessel left keeps the leg at loaded; how CargoWise splits or rebooks such a leg is settled at A0 |
| D-12 | When the carrier confirms an accepted change on a leg that already moves, the customer gets the booking notice again; the stage itself does not repeat its notice |

## Open until A0

The values marked MODEL in `scenario.py` are placeholders that Kinward Freight replaces: the failure window (4 hours), the milestone windows (12 hours), the reconciliation times (9 a.m. and 4 p.m. Central), the polling interval (2 hours), the due times of work items and every owner. `../05_Working_Files/Carrier_Profile.csv` and `../06_Questions_and_A0_Checklist.md` record who supplies each value.

## What this code does not do

It sends no message, books nothing with a carrier, writes nothing to CargoWise, deletes nothing and uses no language model. It does not replace the CargoWise Neo or portal evaluation in A0. It makes the rules that evaluation must confirm testable.
