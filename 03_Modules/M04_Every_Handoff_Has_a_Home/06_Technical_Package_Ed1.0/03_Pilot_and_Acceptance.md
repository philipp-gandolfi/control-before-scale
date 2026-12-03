# Pilot and acceptance

MODEL fixtures exercise the reference. Every live result stays OPEN until the Lead records H0 evidence.

H0-S1 must pass before a customer can see the pilot record. At least one available path must pass H0-S2. A failed guardrail blocks G1 until corrected and rerun. Use the H0 run sheet for observed values.

## H0-S1 · Matched readback before booking

**Type** success  |  **Owner** Customer and Partner Integration Lead  |  **Paths** customer view

ORG-MODEL-RHEIN submits PO-MODEL-8801 on its registered channel. Kinward Freight reads the saved order back through the shipping view of ORG-MODEL-RHEIN before any booking is confirmed.

- One order and one technical receipt.
- The readback matches organization, namespace, purchase order and facts hash.
- The shipping contact of ORG-MODEL-RHEIN sees Saved with the readback time.
- The customer receipt ID differs from the technical receipt ID.
- No booking is confirmed yet.
- The shipping contact of ORG-MODEL-OTHER sees nothing.

**Offline evidence**

- `tests.test_readback.ReadbackTests.test_no_receipt_before_readback`
- `tests.test_readback.ReadbackTests.test_authorized_matching_readback_creates_one_receipt`
- `tests.test_readback.ReadbackTests.test_receipt_is_saved_before_booking_in_the_model_journey`
- `tests.test_projection.ProjectionTests.test_card_at_freeze_time_matches_canon`
- `tests.test_readback.ReadbackTests.test_prebooking_readback_authorizes_when_booking_is_already_stored`

## H0-S2 · One authorized Kaiseraugst pickup

**Type** success  |  **Owner** Customer and Partner Integration Lead  |  **Paths** native, api_edi, portal

The assigned pickup partner reports pickup_completed for MODU4400018 on booking BK-MODEL-TRK-1 at KAISERAUGST-YARD. Run it on every path Kinward Freight can execute. Record each path separately.

- Verified evidence with the canon evidence ID.
- One notice for the pickup.
- The shipping contact sees Picked up with time, place and evidence ID on the same record as Saved.
- The parity hash is the same on every path that ran.
- Each path is recorded as PASS, FAIL or OPEN.
- Verified evidence waits for the prebooking Saved receipt before publication.

**Offline evidence**

- `tests.test_binding.BindingTests.test_assigned_partner_pickup_at_agreed_facility_verifies`
- `tests.test_parity.ParityTests.test_three_paths_share_one_parity_hash`
- `tests.test_parity.ParityTests.test_pickup_evidence_id_matches_canon`
- `tests.test_coalescing.CoalescingTests.test_same_pickup_on_three_paths_publishes_once`
- `tests.test_readback.ReadbackTests.test_verified_pickup_waits_for_prebooking_receipt_before_publication`
- `tests.test_binding.BindingTests.test_rejected_pickup_can_be_resent_after_booking`

## H0-G01 · Duplicate order message

**Type** guardrail  |  **Owner** Customer and Partner Integration Lead  |  **Paths** intake that received H0-S1

Send the same message again with the same transport message ID and content.

- Duplicate.
- One order.
- No new receipt and no new notice.

**Offline evidence**

- `tests.test_identity.IdentityTests.test_duplicate_message_is_one_receipt_and_no_new_notice`
- `tests.test_coalescing.CoalescingTests.test_exact_replay_is_a_duplicate`

## H0-G02 · Same transport ID, different content, same organization

**Type** guardrail  |  **Owner** Customer and Partner Integration Lead  |  **Paths** intake that received H0-S1

ORG-MODEL-RHEIN resends EDI-MODEL-1001 with a changed facility.

- Held.
- Stored order and receipt unchanged.
- One work item for the Integration Lead.

**Offline evidence**

- `tests.test_identity.IdentityTests.test_reused_transport_id_with_new_content_is_held`

## H0-G03 · Same order by email after authorized extraction

**Type** guardrail  |  **Owner** Owner of the email intake pilot  |  **Paths** email

The same facts arrive by email with a new message ID. First without an authorized extraction, then with one.

- Without authorization: held with one item for the email pilot owner.
- With authorization: a copy on the same order.
- Still one customer receipt.

**Offline evidence**

- `tests.test_identity.IdentityTests.test_copy_by_email_attaches_to_the_same_order`
- `tests.test_identity.IdentityTests.test_email_without_authorized_extraction_is_held_and_recovers`

## H0-G04 · Same transport ID from a second verified organization

**Type** guardrail  |  **Owner** Customer and Partner Integration Lead  |  **Paths** edi

ORG-MODEL-OTHER sends EDI-MODEL-1001 with its own order under the same purchase order string.

- Two orders and two technical receipts.
- Neither is a duplicate.
- Each organization reads only its own record.

**Offline evidence**

- `tests.test_identity.IdentityTests.test_same_transport_id_in_second_org_keeps_both_orders`
- `tests.test_projection.ProjectionTests.test_other_org_contact_reads_nothing`

## H0-G05 · Same purchase order from a second organization

**Type** guardrail  |  **Owner** Customer and Partner Integration Lead  |  **Paths** edi, portal

ORG-MODEL-OTHER submits PO-MODEL-8801 under a different transport message ID.

- A separate order keyed by the other organization.
- Reads across organizations return nothing.

**Offline evidence**

- `tests.test_identity.IdentityTests.test_same_po_from_second_org_is_a_separate_order`
- `tests.test_projection.ProjectionTests.test_other_org_contact_reads_nothing`

## H0-G06 · Readback that is not authorized

**Type** guardrail  |  **Owner** IT  |  **Paths** customer view

Read back through another organization's scope, without the shipping entitlement, with changed facts, for another purchase order and by an unlisted reader. Omit the observed key, then reuse a reference for a different check. Try a readback at or after the earliest booking. Then use a matching prebooking readback with its own reference.

- No receipt for any refused readback.
- One IT work item for the order.
- The correct readback creates one receipt and closes the item.
- A readback at or after the earliest booking is refused.

**Offline evidence**

- `tests.test_readback.ReadbackTests.test_readback_in_another_org_scope_is_refused`
- `tests.test_readback.ReadbackTests.test_readback_without_entitlement_is_refused`
- `tests.test_readback.ReadbackTests.test_readback_with_changed_facts_or_other_po_is_refused`
- `tests.test_readback.ReadbackTests.test_readback_by_unlisted_reader_is_refused`
- `tests.test_readback.ReadbackTests.test_failed_readback_recovers_and_closes_its_item`
- `tests.test_readback.ReadbackTests.test_readback_requires_the_observed_order_key`
- `tests.test_readback.ReadbackTests.test_readback_reference_replays_only_the_same_check`
- `tests.test_readback.ReadbackTests.test_readback_at_or_after_first_booking_is_refused`
- `tests.test_readback.ReadbackTests.test_existing_late_receipt_is_hidden_and_corrected_without_new_tokens`

## H0-G07 · Same pickup on three paths

**Type** guardrail  |  **Owner** Customer and Partner Integration Lead  |  **Paths** native, api_edi, portal

Deliver the same physical pickup through every path Kinward Freight can execute, with different transport message IDs.

- One evidence ID and one milestone.
- One customer notice.
- Every observation kept with its path, source and transport message ID.

**Offline evidence**

- `tests.test_coalescing.CoalescingTests.test_same_pickup_on_three_paths_publishes_once`
- `tests.test_coalescing.CoalescingTests.test_each_observation_is_kept_for_audit`
- `tests.test_parity.ParityTests.test_parity_excludes_transport_identity`

## H0-G08 · Pickup from a source that is not the assigned partner

**Type** guardrail  |  **Owner** Duisburg export desk (Operations)  |  **Paths** api_edi, portal

TRK-MODEL-SPARE reports the pickup on BK-MODEL-TRK-1. Separately, a payload names the assigned partner while another account sends it.

- Rejected, no milestone, no notice.
- One work item each, routed to the Duisburg export desk or IT.
- The assigned partner's report still verifies.

**Offline evidence**

- `tests.test_binding.BindingTests.test_pickup_from_unassigned_trucker_is_rejected`
- `tests.test_binding.BindingTests.test_recovery_after_unassigned_source`
- `tests.test_binding.BindingTests.test_payload_source_must_match_authenticated_source`

## H0-G09 · Pickup at the wrong facility

**Type** guardrail  |  **Owner** Duisburg export desk (Operations)  |  **Paths** portal

The assigned partner reports the pickup at MODEL-OTHER-YARD.

- Rejected as WRONG_PLACE.
- One work item for the Duisburg export desk.
- No milestone and no notice.

**Offline evidence**

- `tests.test_binding.BindingTests.test_pickup_at_another_facility_is_rejected_for_basel_desk`
- `tests.test_binding.BindingTests.test_replayed_rejection_opens_no_second_item`

## H0-G10 · Wrong container, wrong leg or wrong event

**Type** guardrail  |  **Owner** Customer and Partner Integration Lead  |  **Paths** api_edi, portal

Report the pickup for MODU5500027, then an event that names the barge leg on the truck booking, then a gate-out on the truck leg.

- Each rejected with its own reason and one work item.
- No milestone and no notice.
- A corrected container report on the rejected message ID can verify and close its work item.

**Offline evidence**

- `tests.test_binding.BindingTests.test_pickup_for_another_container_is_rejected`
- `tests.test_binding.BindingTests.test_event_on_another_legs_booking_is_rejected`
- `tests.test_binding.BindingTests.test_kind_not_in_leg_is_rejected`
- `tests.test_binding.BindingTests.test_rejected_wrong_container_can_be_corrected_on_same_message`

## H0-G11 · Planned versus actual

**Type** guardrail  |  **Owner** Customer and Partner Integration Lead  |  **Paths** portal

Report a planned pickup time, then the actual pickup.

- The planned report is stored as planned, with no milestone, no notice and no work item.
- The actual pickup verifies and publishes once.

**Offline evidence**

- `tests.test_binding.BindingTests.test_planned_pickup_is_stored_without_a_milestone`

## H0-G12 · Conflicting second actual

**Type** guardrail  |  **Owner** Duisburg export desk (Operations)  |  **Paths** api_edi

After the pickup verifies, the partner reports the same pickup at another time.

- Held as CONFLICTING_ACTUAL for the Duisburg export desk.
- The first verified record stays.
- No second notice.

**Offline evidence**

- `tests.test_coalescing.CoalescingTests.test_conflicting_actual_is_held_for_operations`

## H0-G13 · Invoice stays out of the shipping projection

**Type** guardrail  |  **Owner** Finance  |  **Paths** billing view, shipping view

Finance releases INV-MODEL-300. The Lead tries to release one.

- The billing contact sees the invoice.
- The shipping projection has no invoice field at all.
- The Lead cannot release an invoice.

**Offline evidence**

- `tests.test_projection.ProjectionTests.test_shipping_projection_has_no_invoice_field_after_release`
- `tests.test_projection.ProjectionTests.test_billing_view_shows_invoice_only_after_finance_release`
- `tests.test_projection.ProjectionTests.test_only_finance_can_release_an_invoice`

## H0-G14 · Restart and replay

**Type** guardrail  |  **Owner** IT  |  **Paths** publication store

After the pickup is published, restart the process and replay the order and the pickup on every path.

- No new receipt, evidence, milestone or notice.
- The shipping view is unchanged.

**Offline evidence**

- `tests.test_durability.DurabilityTests.test_restart_and_replay_add_nothing`

## H0-G15 · Interrupted write and resend

**Type** guardrail  |  **Owner** IT  |  **Paths** publication store, customer channel

Fail the write after the evidence row, after the outbox row and before the receipt commit. Retry. Then crash after a send and resend.

- Nothing half-written survives a failure before commit.
- The retry records the fact and its notice once.
- A resend carries the same retry token, and a channel that deduplicates on it shows one notice.

**Offline evidence**

- `tests.test_durability.DurabilityTests.test_failure_after_evidence_rolls_back_evidence_and_outbox`
- `tests.test_durability.DurabilityTests.test_failure_after_outbox_rolls_back_both`
- `tests.test_durability.DurabilityTests.test_failure_before_receipt_commit_publishes_nothing`
- `tests.test_durability.DurabilityTests.test_retry_token_is_stable_and_downstream_dedupes`
- `tests.test_durability.DurabilityTests.test_deferred_pickup_and_saved_publish_together_on_retry`

## H0-G16 · Out-of-order event and recovery

**Type** guardrail  |  **Owner** Houston import desk (Operations)  |  **Paths** native

Report the Houston gate-out before the ocean load, then the ocean sequence.

- The early gate-out is held, not delivered.
- It is promoted by rule once its predecessors verify, and its work item closes.
- An event earlier than its verified predecessor stays held.

**Offline evidence**

- `tests.test_guardrails.GuardrailTests.test_out_of_order_gate_out_is_held_and_not_delivery`
- `tests.test_guardrails.GuardrailTests.test_held_event_is_promoted_when_predecessors_verify`
- `tests.test_guardrails.GuardrailTests.test_event_earlier_than_its_predecessor_is_held`

## H0-G17 · Feed failure and recovery

**Type** guardrail  |  **Owner** IT  |  **Paths** adapter or native, whichever the barge uses

One empty reply, failures up to the threshold, one more failure, then a good reply.

- The last verified record is unchanged.
- One IT incident at the threshold, not one per container.
- The good reply closes it.
- The threshold is configurable.

**Offline evidence**

- `tests.test_guardrails.GuardrailTests.test_empty_feed_keeps_the_last_verified_record`
- `tests.test_guardrails.GuardrailTests.test_failures_open_one_incident_at_the_threshold`
- `tests.test_guardrails.GuardrailTests.test_threshold_is_configurable`
- `tests.test_guardrails.GuardrailTests.test_feed_recovery_closes_the_incident`

## H0-G18 · Terminal events and releases are not delivery

**Type** guardrail  |  **Owner** Houston import desk (Operations)  |  **Paths** native, portal

Duisburg terminal arrival, the ocean sequence through gate-out, collection before and after the three releases, delivery without and with a last-mile authorizer and a proof-of-delivery ID.

- No delivery from a terminal arrival, a gate-out or a release.
- Collection waits for the releases and is promoted when they are on file.
- Only an authorized last-mile confirmation with a proof-of-delivery ID verifies delivery.
- None of this appears in the pilot shipping view.

**Offline evidence**

- `tests.test_guardrails.GuardrailTests.test_terminal_arrival_is_not_delivery`
- `tests.test_guardrails.GuardrailTests.test_gate_out_in_sequence_is_not_delivery`
- `tests.test_guardrails.GuardrailTests.test_collection_waits_for_three_releases_then_promotes`
- `tests.test_guardrails.GuardrailTests.test_delivery_needs_last_mile_authorizer_and_pod`
- `tests.test_projection.ProjectionTests.test_shipping_view_shows_only_the_pilot_facts`

## H0-G19 · Amendment after the pickup

**Type** guardrail  |  **Owner** Duisburg export desk (Operations)  |  **Paths** portal

The customer changes the delivery place after the pickup verified.

- Stored facts unchanged.
- Verified pickup unchanged.
- The shipping view says a change is in review.
- One work item for the Duisburg export desk.

**Offline evidence**

- `tests.test_identity.IdentityTests.test_amendment_keeps_stored_facts_and_verified_pickup`

## H0-G20 · Pause publication for the pilot scope

**Type** guardrail  |  **Owner** Customer and Partner Integration Lead  |  **Paths** publication control

The Lead pauses ORG-MODEL-RHEIN, a fact is verified, then the Lead resumes. Pause again during the first send of a batch. An account manager tries to pause.

- No new notice attempt starts while paused. A send already started can finish.
- Resume sends each pending notice once.
- Only the Lead, the deputy or the sponsor can pause.

**Offline evidence**

- `tests.test_guardrails.GuardrailTests.test_lead_can_pause_and_resume_publication`
- `tests.test_guardrails.GuardrailTests.test_decision_rights_hold`
- `tests.test_guardrails.GuardrailTests.test_pause_during_first_send_stops_remaining_notices`
- `tests.test_guardrails.GuardrailTests.test_pause_applies_only_to_the_named_organization`

## H0-G21 · Overdue pickup while the feed answers

**Type** guardrail  |  **Owner** Duisburg export desk (Operations)  |  **Paths** work queue

No pickup arrives inside the agreed window (Kinward Freight sets it). Then the pickup verifies.

- One Operations item for the Duisburg export desk, not an IT incident.
- It closes when the pickup verifies.
- Without a window set by Kinward Freight the check refuses to run.
- An open feed incident holds overdue alerts for affected orders until the feed answers.

**Offline evidence**

- `tests.test_guardrails.GuardrailTests.test_overdue_pickup_is_one_operations_item_and_closes`
- `tests.test_guardrails.GuardrailTests.test_overdue_window_is_open_until_kinward_sets_it`
- `tests.test_guardrails.GuardrailTests.test_overdue_pickup_waits_for_affected_feed_to_recover`
