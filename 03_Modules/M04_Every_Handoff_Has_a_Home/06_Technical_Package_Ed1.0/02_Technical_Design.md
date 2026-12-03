# Technical design · Every Handoff Has a Home
Ed1.0 | PROPOSAL | MODEL reference

CargoWise is the system of record. The model holds the order key and a copy of the
facts needed to check identity, the evidence and publication state. There is
no production write. The order key is verified organization + namespace +
customer order ID. A transport receipt and an observation each keep their own
transport message ID for audit.

The ingest caller supplies a verified envelope. IT must establish authentication,
valid envelope fields and the entitled readback source for each live attachment.
The reference is a comparison engine with fixtures and an offline SQLite store.

## Decisions and verification

| Decision | Rule | Reason | Offline test |
| --- | --- | --- | --- |
| E-01 | CargoWise stays the system of record. The reference holds identity, evidence and publication state only. | A portal or an adapter that computes its own status drifts from CargoWise and becomes a second record. | test_three_paths_share_one_parity_hash |
| E-02 | Two identities, never mixed. Order key: verified organization, namespace, customer order ID. Transport key: verified organization, channel and transport message ID for customers; authenticated source, path and transport message ID for partners. | A message ID is private and only unique inside its sender's scope. Keying it alone swallowed a second organization's order (GAP-01). | test_same_transport_id_in_second_org_keeps_both_orders |
| E-03 | The organization and the partner come from the channel envelope, never from the payload. A payload claim must match or the message is held. | The envelope is set by the adapter that authenticated the sender. The payload is content. | test_payload_org_claim_must_match_verified_org; test_payload_source_must_match_authenticated_source |
| E-04 | Saved requires a listed reader, the order's scope and shipping entitlement, the observed order key, the stored facts hash and a time at or after receipt and strictly before the earliest booking. A replay must match the original check. | H0-S1 requires evidence that the customer can see the saved order before booking (GAP-09). | test_readback_requires_the_observed_order_key; test_readback_reference_replays_only_the_same_check; test_readback_at_or_after_first_booking_is_refused |
| E-05 | Partner events bind through the booking. The booking assigns one partner to one leg of one order. The event must come from that authenticated partner, on that leg, for the ordered container, at the agreed place. | Partners know the booking they received, not the customer's order. The booking is also what makes a source authorized (GAP-03). | test_assigned_partner_pickup_at_agreed_facility_verifies; test_pickup_at_another_facility_is_rejected_for_basel_desk |
| E-06 | The evidence ID is derived from the physical event: order key, leg, container, event, classifier, place and minute in UTC. Source and path are excluded. | The same pickup on three paths must be one fact with one notice (GAP-02). Each observation keeps its own IDs for audit. | test_same_pickup_on_three_paths_publishes_once; test_each_observation_is_kept_for_audit |
| E-07 | Parity compares eleven normalized fields and hashes them. Path, transport message ID, path reference, receive time and raw payload are excluded. | These are what decide what the customer sees. The excluded fields differ by design (GAP-06). | test_three_paths_share_one_parity_hash; test_parity_excludes_transport_identity |
| E-08 | Exchanged times are ISO 8601 UTC with a Z, compared at minute precision. Explicit offsets convert. A time without a zone is refused as one work item. | A local portal time is normal. Guessing a zone is not (GAP-07). | test_offset_and_compact_times_normalize_to_utc_minute; test_time_without_zone_is_rejected_with_one_item |
| E-09 | Customer facts and their outbox rows commit together. A verified pickup can wait internally for Saved. Dispatch checks pause before each attempt and uses a stable retry token. | A crash between two writes must not leave a customer fact without its notice (GAP-05). | test_failure_after_evidence_rolls_back_evidence_and_outbox; test_retry_token_is_stable_and_downstream_dedupes |
| E-10 | The pilot publishes Saved and Picked up under the same order. Picked up waits for the prebooking Saved receipt. Later-module events stay as internal evidence. | Publication stays within the evidence and stage Kinward Freight can prove. | test_shipping_view_shows_only_the_pilot_facts; test_verified_pickup_waits_for_prebooking_receipt_before_publication |
| E-11 | Holds recover by rule where the rule can tell. OUT_OF_ORDER and RELEASE_MISSING are promoted once the missing fact arrives. DELIVERY_UNVERIFIED upgrades when the proof arrives. CONFLICTING_ACTUAL and TIME_ORDER wait for Operations. | Recovery must be testable. Only the desk can choose between two real-world claims. | test_held_event_is_promoted_when_predecessors_verify; test_conflicting_actual_is_held_for_operations |
| E-12 | Unusable partner payloads get a work item with an owner and deputy. A rejected message can be retried under the same transport ID. Verification closes its rejection work. | A message that does not bind is a work item, not a lost message and not a crash (GAP-08). | test_replayed_rejection_opens_no_second_item; test_rejected_pickup_can_be_resent_after_booking; test_rejected_wrong_container_can_be_corrected_on_same_message |
| E-13 | Planned and estimated reports are stored as planned. They never publish and open no item. | Estimates are normal in partner feeds. They also set the reference time for the overdue check. | test_planned_pickup_is_stored_without_a_milestone |
| E-14 | Feed failures open one incident per outage at a configurable threshold (PROPOSAL: 3). A valid empty reply resets the count and keeps the last verified record. The next good reply closes the incident. | One incident per feed, not one ticket per container. | test_failures_open_one_incident_at_the_threshold; test_overdue_pickup_waits_for_affected_feed_to_recover |
| E-15 | Two projections. The shipping projection has no invoice field and never reads the invoices table. The billing view shows invoices after a Finance release. | A null field is still a field (GAP-04). Billing and shipping are different people. | test_shipping_projection_has_no_invoice_field_after_release; test_only_finance_can_release_an_invoice |
| E-16 | Decision rights come from canon/access.json and are enforced in code: pause and resume, invoice release, order acceptance, booking. | The role card is only real if the system refuses the calls a role may not make. | test_decision_rights_hold; test_lead_can_pause_and_resume_publication; test_pause_during_first_send_stops_remaining_notices |
| E-17 | Language per component: Python with the standard library for rules, normalizers, tests and tools; SQL for the store; JSON Schema 2020-12 for contracts; CSV for working files; Markdown for copy. | Each is the best fit for its job. Python runs offline with one command. SQL constraints are what survive a restart and port to the store IT names. JSON Schema can be validated from any language a path is built in. | test_every_message_has_a_generated_schema; test_full_journey_messages_validate |
| E-18 | The canon is the single source. Schemas, working files, the run sheet, the parity record, the fix map, the fixture manifest and the copy are generated. Fixtures are validated against the timeline. A test fails on any drift. | Three documents that each type a time will eventually disagree. | test_generated_files_are_current; test_copy_times_and_ids_come_from_canon |

## State and authority

| State | Evidence or authority | Effect |
| --- | --- | --- |
| Technical receipt | Authorized channel submitted a message; durable transport record | Internal; no Saved status |
| Customer receipt | Authorized readback with observed key, facts hash and time before the earliest booking | Saved in the organization-scoped shipping view |
| Accepted | Desk approves the order and quote edition | Internal desk decision; no milestone |
| Booked | Desk assigns a partner to an order leg and confirms a booking | Binds later observations; no milestone |
| Planned | Bound planned or estimated report | Internal planning evidence; no customer status |
| Held or rejected | Evidence or binding check fails | Work item, owner and deputy; no new status |
| Verified pickup | Assigned and authenticated partner reports the actual truck pickup for the ordered container at the agreed yard | Picked up after the prebooking Saved receipt is available |
| Verified later handoff | Actual event and required predecessors or releases are on file | Evidence only. A terminal event and a release cannot prove delivery. |
| Verified delivery | Last-mile event follows collection and carries the authorized proof of delivery | Later module; kept off the pilot card |
| Invoice released | Finance releases the invoice | Billing view only |

## Native path and alternatives

| Path | What attaches | When to use it |
| --- | --- | --- |
| Native CargoWise | Mapped and entitled event from the assigned partner | Test first. IT records the actual object and mapping. |
| Agreed API or EDI | Authenticated sender, agreed profile and transaction reference | Use a thin adapter for a documented native gap after the alternative passes. |
| Portal capture | Authenticated partner sign-in, capture reference and explicit offset | Compare the normalized event. Retain the source capture for audit. |

Each path must pass H0-S2 for the same eleven fields. Each result stays separate.
H0-S1 is a separate customer view check regardless of path. The native fields in
the fixtures are examples. Writes in test require the named operation in OP-07.

## Store

| Table | Identity | Purpose |
|---|---|---|
| orders | order key | Business identity and the stored facts with their hash |
| transport_receipts | verified org, channel, transport message ID | One row per customer message, with its disposition |
| amendments | order key, proposed facts hash | Proposed changes. Stored facts never change here |
| readbacks | readback reference | Every readback, authorized or refused, with its reason |
| customer_receipts | order key | Saved. At most one per order, after an authorized prebooking readback |
| acceptances | order key | The desk's acceptance against the quote edition. Not a milestone |
| bookings | booking reference; order key and leg | Assigns one partner to one leg. Binds partner events |
| observations | authenticated source, path, transport message ID | Every partner message for audit, with its disposition |
| evidence | evidence ID | One physical event: verified, held or planned |
| milestones | order key, leg, container, kind | One verified milestone per slot |
| releases | order key, kind | Customs, line and terminal release, each its own record |
| outbox | retry token; order key, kind, subject | One notice per fact, written with the fact |
| work_items | dedupe key | One exception with owner, deputy, status and resolution |
| feeds, feed_incidents | feed; feed and incident number | Failure count and one incident per outage |
| invoices | order key, invoice reference | Billing only |
| publication_pauses | organization | The Lead's pause control |

## Publication and scope control

Customer facts and their pending outbox rows commit together. A pickup can verify
internally before Saved is available. The authorized prebooking receipt then
releases the waiting pickup using the same retry token. Dispatch checks the
organization's pause before each attempt. A send already started can finish.
One customer notice depends on downstream deduplication (OP-06). IT and the Lead
must prove the live pause and resume procedure before G1 (OP-14).

The caller supplies the approved overdue window (OP-11). An open feed incident
suppresses overdue pickup alerts for its affected orders until the feed answers.
The desks own amendments and competing actuals. The Lead owns the pause and test
evidence. Finance alone controls invoice release.

## Edition decision record

E-04 requires an explicit observed order key, binds a reused readback
reference to its recorded check and refuses a readback at or after the earliest
booking. The regressions map to H0-G06. H0-S2 covers rejected-message recovery
and publication after Saved. H0-G20 covers a pause during a dispatch batch.
