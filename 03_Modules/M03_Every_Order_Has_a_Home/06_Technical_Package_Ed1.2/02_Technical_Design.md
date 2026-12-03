# Every Order Has a Home: Technical Design

*Deliverable 02 · Edition 1.2 · Nov. 30, 2026 · Gandolfi Insight*
*For the CargoWise administrator, Kinward Freight's developers, the carrier integration owner, the branch operations lead, Finance and IT security of Kinward Freight.*

The design follows **EO-MODEL-0241** from the first saved receipt to the released invoice. Business records and states are named here; the Kinward Freight administrator maps them to supported CargoWise objects, fields and operations at A0 (`05_Working_Files/CargoWise_Mapping.csv`). Every rule in this document runs as code in `07_Reference_Implementation`, where 348 tests and 47 rule mutants hold it in place. Marks: **MODEL** is an invented example, **OPEN** is an answer Kinward Freight supplies, **PROPOSAL** is a rule for Kinward Freight to adopt, **SOURCED** is a fact checked at a named public source (`08_Fact_Sheet.md`).

## Summary

A customer should find an order while Kinward Freight is still checking it, and the same reference should carry the order through every shipment, milestone, proof of delivery and released invoice. Three things make that safe:

1. **One order per business identity.** The verified organization and the customer's order ID decide what an order is. Message IDs only recognize a resend, and only when it carries the same order and the same facts. A second copy by another channel becomes a second receipt on the same record; a different copy becomes a change that waits for a decision.
2. **Every status has a source.** Received, accepted, booked, loaded, arrived and delivered each need named evidence. A carrier confirmation binds to one leg. A shipment counts as loaded only with its last container, and a vessel's departure or arrival speaks for it only once every container is loaded. Delivery comes only from an authorized last-mile source. An accepted change after booking shows on the affected leg until the carrier confirms it, the legs follow the accepted lines, and no change can rewrite what the carrier has already reported.
3. **The feed is watched apart from the shipment.** A valid empty answer is a success. A failing feed becomes one IT incident after an agreed failure window. A milestone that is overdue while the feed answers becomes one Operations item for the shipment owner. The customer view does not change in any of the three cases until there is evidence or the owner sets the next update.

A0 tests the two proofs that decide the path on one order: the approved customer view shows the saved reference before any carrier confirmation, and the chosen carrier route puts a confirmation and a transport event on the right leg. The A0 record is a filled `Acceptance_Matrix.csv`; `python -m eoh.acceptance` states the result by one rule, so the developer and the CargoWise administrator read the same answer.

## 0. Overview

### 0.1 Scope

| In scope for the pilot | Outside the pilot |
|---|---|
| One full-container-load ocean lane (MODEL: Hamburg to a Houston door), one carrier, one CargoWise Enterprise | Air, less-than-container-load, customs brokerage, other lanes and carriers until G2 |
| Order receipt by portal, EDI and email; acceptance against the accepted quote edition | Quoting itself (Every Quote Has a Home) and inbox handling (Every Message Has a Home), except as inputs |
| Shipments and their carrier booking, transport and equipment evidence | Booking with the carrier on the customer's behalf by the customer |
| Delivery evidence, proof of delivery and invoice release for the customer view | Payment, disputes and collections |
| Work items for exceptions in Kinward Freight's existing queue | A new ticketing system |

### 0.2 Decisions in force

| ID | Decision | Mark |
|---|---|---|
| E-01 | CargoWise is the proposed authority for the operational order record. The customer surface reads a published view of it. | PROPOSAL |
| E-02 | Use the existing customer entry point if it passes both A0 proofs; evaluate CargoWise Neo against the same evidence; commission a bounded change only for a named, evidenced gap. | PROPOSAL |
| E-03 | The business key is organization, an agreed namespace and the normalized customer order ID. Message IDs are transport keys: a key recognizes a resend only with the same business key and facts. | PROPOSAL |
| E-04 | An order binds to the exact quote edition the customer accepted (carried forward from Every Quote Has a Home). | PROPOSAL |
| E-05 | Carrier evidence binds to a leg by the carrier booking reference, with location and container checks. A vessel event counts for a leg only when every container was loaded before it. | PROPOSAL |
| E-06 | Estimates are ordered by the publisher's creation time. Without one, an estimate is held for review. Two equally new estimates that disagree withdraw the date until one is confirmed. | PROPOSAL |
| E-07 | DCSA Track & Trace 2.2.0 is the public reference for a direct sea interface. The carrier's actual profile is pinned and validated at A0. | SOURCED, OPEN |
| E-08 | Two scheduled reconciliations a day on the pilot scope, at local times the desk can operate. Live events still apply as they arrive. | PROPOSAL |
| E-09 | One failure window per carrier connection decides when IT gets one incident. Milestone windows are separate and belong to Operations. | PROPOSAL |
| E-10 | Delivery state changes only on an authorized last-mile confirmation. Discharge and gate-out never count. | PROPOSAL |
| E-11 | Invoices reach the billing role only, and only after Finance releases them. | PROPOSAL |
| E-12 | No deletes, no messages sent by the service, no writes to CargoWise outside approved operations, no language model in the pilot. | PROPOSAL |
| E-13 | An accepted change sets the legs to the accepted lines and never rewrites what the carrier or destination operations have reported. | PROPOSAL |

### 0.3 Facts this design relies on

Checked Nov. 30, 2026; sources and wording in `08_Fact_Sheet.md`.

- DCSA published Track & Trace 3.0.0 on Sept. 30, 2026, first for DCSA members and DCSA+ partners, with the public release planned for the second half of 2027. Users of 2.2.0 have to plan a migration; 3.0.0 also changes how corrected or withdrawn events are communicated. (SOURCED)
- DCSA Track & Trace 2.2 added a subscription callback with subscription ID and notification signature headers. (SOURCED)
- Carrier products differ in scope. CMA CGM, for example, lists a Track and Trace API aligned with DCSA 2.2.0 whose public and private connections differ in event coverage. (SOURCED)
- WiseTech describes CargoWise Neo as giving a forwarder's customers live access to shipments, orders, declarations, invoices and documents. Kinward Freight's entitlement and configuration are OPEN until A0. (SOURCED, OPEN)

### 0.4 Components

```mermaid
flowchart LR
    subgraph Customer
      CS[Customer surface: existing entry point or CargoWise Neo]
    end
    subgraph Intake
      P[Portal] --> IN
      E[EDI trading partner] --> IN
      M[Email, verified sender] --> IN
      IN[Intake: identity, facts, quote edition]
    end
    subgraph Record
      CW[(CargoWise order record: shipments, documents, history)]
      WQ[Existing work queue]
    end
    subgraph Carrier
      CA[Carrier adapter: pinned profile] --> EV[Evidence: bind to leg, order facts]
      RC[Reconciliation, twice daily]
    end
    IN --> CW
    IN --> WQ
    EV --> CW
    EV --> WQ
    RC --> CW
    RC --> WQ
    CW --> PUB[Publication: snapshot, rights, notices] --> CS
```

Publication is the only way a fact reaches a customer. It reads the record, removes what the role may not see and sends at most one notice per subject per publication.

### 0.5 Paths and what each must prove

| Path | Passes when | Typical gap |
|---|---|---|
| Existing customer entry point | A0-1 and A0-2 pass and support and access arrangements are acceptable | No early view of an order record before booking; no billing-role separation |
| CargoWise Neo | The same proofs pass in the approved Enterprise with confirmed entitlement | License or configuration of order visibility and document rights |
| Bounded change | A specific missing operation has a supported way to close it and a named repeat test | Integration effort and support ownership |

On every path, one authoritative order model and the rules in this document stay the same.

### 0.6 What exists today

The reference implementation (`07_Reference_Implementation`, Python 3.13) states every rule here as code with no runtime dependency, eight JSON Schema contracts and a replay of the model order. At delivery: 348 tests pass; branch coverage is 100 percent; 47 rule mutants, each breaking one rule on purpose, are all caught. A second independent review ran ten scenarios against Edition 1.1; each exposed a gap, and each is now a test and closed (sections 1.4, 3.3, 3.4, 4.2, 4.4 and 5.2). Nothing has touched a Kinward Freight system; carriers and CargoWise are represented by MODEL data.

## 1. Order identity and intake

### 1.1 The business key

`(verified organization, namespace, customer order ID)`. The namespace is `PO` in the model; Kinward Freight adds branch or business-area scope where an agreement requires it (OPEN, row 2 of `CargoWise_Mapping.csv`). The customer order ID is normalized: upper case, no whitespace, printable ASCII only. The same order ID from another organization is another order.

### 1.2 Channels and organization

| Channel | Resolves to an organization by | When it fails |
|---|---|---|
| Portal | The authenticated account | Not possible: no account, no portal order |
| EDI | The approved trading-partner mapping | Intake item: sender not mapped to one verified organization |
| Email | The list of verified sender addresses for that organization | Intake item; the message can feed a draft, never a customer view |

A message that does not resolve to one organization never creates an order and is never shown to a customer.

### 1.3 Material facts

Two receipts with equal material facts are the same business order. Material: quote reference and edition, load and discharge location (UN/LOCODE), delivery address, and per line the container count, equipment type, ready date and pickup location. Not material: contact names, free text, attachment names. A header change affects every line; a line change affects that line's shipment only.

### 1.4 What intake does with each input

| Disposition | When | Record | Customer | Owner |
|---|---|---|---|---|
| `new_order` | First receipt for the key; quote edition valid | Order created, status Received | Visible after readback; one receipt notice | Branch intake lead until acceptance |
| `clarification` | First receipt; quote missing, unknown, other organization, superseded or expired | Order created, status In clarification | "In clarification. Kinward Freight needs …" | Branch intake lead |
| `duplicate` | Same key, equal facts, any channel | Receipt attached | Nothing new; no notice | None |
| `amendment_proposed` | Same key, different material facts | Change recorded; effective facts unchanged | "Change in review" | Shipment owner (or intake lead before acceptance) |
| `unresolved` | No organization, no order ID, unreadable facts or unknown location | No order | Nothing | Branch intake lead; data steward for locations |
| `retry` | Same channel and message key, carrying the same business key and facts | Nothing | Nothing | None |

A change that arrives by email is marked for verification: the owner confirms it with the customer before deciding. A later different change supersedes a pending one, and the record keeps both.

A message key never decides on its own. A reused key that carries another order ID is another message and is processed in full; one that carries the same order with other facts is a change. An input that could not be resolved is not recorded as processed: replayed after the mapping or the master data is fixed, it is read again, and its intake and data-steward items close with the outcome (`test_a_reused_message_key_with_another_order_id_is_another_order`, `test_an_unresolved_input_is_read_again_when_replayed_after_the_fix`).

### 1.5 Uncertain writes

When the system of record times out after a write, the service reads back by the business key before any second write, and repeats a write only with the same request identity. The model order gets one record, one receipt notice and one recovery entry in that case (`test_an_uncertain_write_is_resolved_by_readback_before_any_second_write`, and the not-committed case in `test_edges.py`).

### 1.6 Locations

Load and discharge locations are UN/LOCODE after Kinward Freight's approved alias list (UNECE Recommendation No. 16). A code outside the approved list keeps the input in intake and opens a data-steward item. Port, terminal and the physical pickup or delivery address stay distinct fields. The values used on the accepted order and on released documents are preserved when master data changes later.

## 2. The accepted quote edition

The order binds to the exact edition the customer accepted and Kinward Freight issued to that organization, valid on the order date. Each problem has its own reason and the same customer wording where needed:

| Reason | Customer reads | Note |
|---|---|---|
| `quote.missing` | Kinward Freight needs the quote reference | |
| `quote.unknown` | Kinward Freight needs a valid quote reference | |
| `quote.other_org` | Kinward Freight needs a valid quote reference | Same words as unknown: the answer never reveals another organization's quote |
| `quote.not_accepted_edition` | Kinward Freight needs the quote edition you accepted | For example, edition 1 after edition 2 was accepted |
| `quote.expired` | Kinward Freight needs a quote that is valid on the order date | |

A corrected order is a change on the same record. When the owner accepts it and the edition now binds, the order moves from In clarification to Received and the intake item closes. Acceptance re-checks the edition, so a quote withdrawn after receipt blocks acceptance (`tests/test_quote_edition.py`, `tests/test_edges.py`).

## 3. The order record and its states

### 3.1 Record

An order holds its business key, every receipt with channel, message key and time, every version of its material facts, the accepted quote edition, the named owner and deputy, its shipments, its changes and its documents. Contract: `order.v1` (Appendix D).

### 3.2 Customer-visible states

| Order state | Evidence | Customer reads |
|---|---|---|
| Not yet visible | Saved, not yet read back | Nothing |
| Received | Saved reference, verified organization, successful readback | "Received at 8:03 a.m. CT. Houston ocean import desk is checking the order." |
| In clarification | A scoped record with a known next action | What Kinward Freight needs |
| Accepted by Kinward Freight | The owner's recorded decision against the exact edition | Each shipment and its state; the accepted edition as a document |

| Shipment stage | Evidence | Customer reads |
|---|---|---|
| Awaiting carrier booking | Accepted, no booking requested | "awaiting carrier booking" |
| Awaiting carrier confirmation | Booking requested and bound to the leg | "awaiting carrier confirmation" |
| Booked | Approved confirmation for that leg | "booked", with an estimate if one exists |
| Change awaiting carrier confirmation | Accepted change affecting a requested or booked leg | "change awaiting carrier confirmation"; on a leg that already moves, after its stage: "loaded, change awaiting carrier confirmation" |
| Loaded, departed | Loaded: an actual event for every container. Departed: the vessel's departure, once every container was loaded before it | "loaded, ETA Jan. 4 (carrier, Dec. 12)"; "ETA under review" while two equally new estimates disagree |
| Arrived, discharged, out of terminal | Actual events at the discharge port | "arrived at Houston"; never "delivered" |
| Delivered | Authorized last-mile confirmation | "delivered, POD pending" or "POD available" |

The order headline follows from the shipments: Accepted by Kinward Freight, Partly booked (1 of 2), Booked, In transit, Partly delivered (1 of 2), Delivered. "Change in review" is added while a change waits for a decision.

### 3.3 Changes

A proposed change never alters the effective scope. The owner accepts or declines it against the accepted edition; the decision, its author and reason stay on the order and the customer gets one notice. An accepted change that affects a requested or booked leg sets that leg to "change awaiting carrier confirmation." A carrier confirmation then counts only if it was created after the acceptance; an older one is kept as history (`test_a_confirmation_created_before_the_change_does_not_restore_booked`), and one without a creation time is held for the shipment owner, because it cannot show that it covers the change. On a leg that already moves, the customer keeps the physical status and reads the change next to it: "loaded, change awaiting carrier confirmation." This is the rule that prevents the stop condition "false binding status."

An accepted change also sets the legs to the accepted lines:

| The change | What happens to the legs |
|---|---|
| Adds a line | The line gets its own leg, awaiting carrier booking. An order that read Delivered reads Partly delivered again. |
| Removes a line | Its leg leaves the order and the customer view. If it had a booking, the shipment owner gets one item to cancel it with the carrier; later carrier evidence for that booking goes to the owner and is not applied. |
| Changes the container count | A container milestone holds only while every container has it: a third container after two have loaded reads "booked (2 of 3 containers loaded)" until it loads. |
| Changes the origin or destination | The leg takes the new ports. Estimates for the old port no longer count, and a later arrival there goes to the owner; the customer sees no date until the carrier estimates the new port. |

A change can never rewrite what the carrier or destination operations have already reported. The owner can only decline a change that removes a line whose goods have moved, moves the origin of a leg with carrier evidence, moves the destination of a leg that has arrived, cuts a line below the containers the carrier reported, or adds containers to a leg whose vessel has left, and then settles the line with the customer (`test_a_change_cannot_rewrite_what_the_carrier_or_destination_already_reported`).

### 3.4 Split shipments and containers

The model's three containers travel as S1 (line 1, two containers, vessel A) and S2 (line 2, one container, vessel B). Every carrier fact binds to one shipment by its booking reference. Equipment events count per container: a shipment is loaded, discharged or out of terminal only when its last container is. Until then the customer sees progress, for example "booked (1 of 2 containers loaded)," never "loaded." The order reads Delivered only when every shipment has its own delivery confirmation.

A vessel's departure or arrival counts for a shipment only when every container was loaded no later than the vessel event. One container loaded and the vessel gone reads "booked (1 of 2 containers loaded)"; when loading falls due, the shipment owner gets one Operations item, and IT gets nothing while the feed answers. A container loaded after its vessel left travels on another sailing, so the leg reads "loaded," never "departed." The pilot carries one sailing per leg; how CargoWise splits or rebooks such a leg is a question for the administrator at A0 (Q-CW-07, row 7 of `CargoWise_Mapping.csv`).

## 4. Carrier evidence

### 4.1 The pinned profile

Before A0 the integration owner fills `Carrier_Profile.csv`: provider, route and account scope; interface and version with the carrier's profile revision; the exact booking evidence; supported event classes and classifiers; reference filters and authentication (credentials only in Kinward Freight's secret store); delivery mode; cursor, overlap and rate budget; the failure window; reconciliation times; milestone windows; the delivery-proof source; and the plan for version migration. Contract: `carrier-profile.v1`.

### 4.2 DCSA Track & Trace 2.2.0

For a direct sea interface the public reference is DCSA Track & Trace 2.2.0. `DCSA_Event_Map.csv` lists the events the pilot uses: a SHIPMENT event `CONF` with document type `BKG` for booked; TRANSPORT `DEPA` and `ARRI` with classifiers `PLN`, `EST` and `ACT`; EQUIPMENT `LOAD`, `DISC` and `GTOT` for laden containers. Everything else is refused with a reason and recorded, never guessed. The UN/LOCODE of an event is read from the transport call or, where only it carries one, from the event location; both are optional on a 2.2.0 equipment event. When both carry a code and the codes differ, the event is refused with that reason. The same business evidence can come from the carrier's EDI or a native CargoWise route; the profile names which source is authoritative for each assertion. Version 3.0.0 is outside the pilot: it reached members and DCSA+ partners on Sept. 30, 2026 and its public release is planned for the second half of 2027, and it changes the information exchanged, so it follows a separate migration with its own adapter version.

### 4.3 Binding to a leg

A booking reference binds to one shipment and leg when the desk requests the booking (A0-2.2). Evidence for an unbound reference goes to the IT integration owner. Evidence that does not fit the leg (wrong port, missing container number, more containers than the shipment carries) goes to the shipment owner and is not applied.

### 4.4 Three times

Each fact keeps the event time, the publisher's creation time (when supplied) and Kinward Freight's receipt time, each in UTC. The customer sees the estimate with its source and the local date it was issued: "ETA Jan. 4 (carrier, Dec. 12)." Estimates are ordered by creation time, never by arrival: a Jan. 2 estimate created Dec. 11 and published late does not replace a Jan. 4 estimate created Dec. 12. An estimate without a creation time is held for the shipment owner. Two equally new estimates that disagree withdraw the date: the customer reads "ETA under review," the owner gets one review item, and a newer estimate settles it and closes the item.

### 4.5 Exactly once

A fact is identified by publisher and event ID. A repeat changes nothing and sends nothing. An event without an ID is refused, because it cannot be applied once. Notices come from the difference between two published views, so a repeat, an older estimate or a catch-up read sends no notice.

### 4.6 Poll and push

For a poll adapter: use the carrier's filters and cursor, read an agreed overlap by creation time to catch late entries, and move the saved checkpoint only after every page and its effects are processed. After an interruption, resume from the previous checkpoint; exactly-once handling makes the replay harmless (`test_paging_moves_the_checkpoint_only_after_every_page`). For push: verify the subscription ID and the notification signature before any effect; a healthy poll does not prove push delivery. Push stays out of the selected path unless the carrier proves it at A0 (A0-2.8).

## 5. Feed health and reconciliation

### 5.1 Three cases

| Case | Detected by | System record | Customer view | Owner and next action | Closes when |
|---|---|---|---|---|---|
| Valid response, no new matching events | A successful retrieval | Last success updated for the scope | Unchanged: last verified milestone, estimate with source and date | None | Not applicable |
| Failed or unusable response | Each failed retrieval | Attempt and reason; first failure since the last success | Unchanged; the next update time if the owner promised one | After the failure window: one IT incident to the integration owner, listing every open leg in the scope; later failures update it | Retrieval restored and read from the checkpoint with overlap |
| Expected milestone missing while the feed answers | The reconciliation, for a due time the feed has answered after | One Operations item | Last verified status; "next update by …" once the owner sets it | Shipment owner verifies the leg with the carrier, informs the customer and records the disposition | The evidence arrives, or the owner records a disposition |

The three never mix. A failing feed opens no Operations item for a milestone that falls due during the outage; the incident lists the leg instead. A missing milestone with a healthy feed never reaches IT (`test_the_three_feed_cases_route_to_different_owners`).

### 5.2 The failure window

One term, one definition: **the time from the first failed retrieval after the last success until IT gets one incident.** Retries run inside it under the carrier's rate rules. A success resets it. MODEL value: 4 hours.

Results can be recorded out of order, for example by parallel workers or a late log. A failure stamped at or before the last success is kept as history and changes nothing. A success moves the last success forward, never back, and ends an outage only when it is later than the first failure. The window runs from the first to the latest failure after the last success, and a completed paged read counts as a success like a poll (`test_a_success_recorded_late_with_an_earlier_time_does_not_end_the_outage`, `test_a_failure_recorded_late_with_an_earlier_time_does_not_backdate_the_window`). For A0 the integration owner sets a shortened test window and records it (A0-2.6). The approved value is stored in the carrier profile before release.

### 5.3 Two reconciliations a day

At two local times the desk can operate (MODEL: 9 a.m. and 4 p.m. Central), the reconciliation (1) republishes any customer view that drifted from the record, (2) retrieves for the pilot scope with overlap, (3) checks expected evidence for every open leg, (4) records a report: retrieval result, facts applied, open legs, items opened, views republished. Live events and polls (MODEL: every 2 hours) apply between reconciliations; the reconciliation does not slow them. Milestone checks run only at reconciliation, so Operations items open in desk hours.

### 5.4 Expected milestone windows

Loaded is due at the planned departure plus the loaded window; arrived is due at the effective estimate plus the arrival window (MODEL: 12 hours each). The branch operations lead sets the real windows by leg and priority (OPEN, `Carrier_Profile.csv`).

### 5.5 Walkthrough on EO-MODEL-0241

| Step | Time (Central) | What happens | Customer | Internal |
|---|---|---|---|---|
| M11 | Dec. 11, 9 a.m. | Reconciliation; valid empty answer | S1 loaded, ETA Jan. 2 (carrier, Dec. 10) | Last success recorded |
| M12–M13 | Dec. 11, 11 a.m. and 1 p.m. | Two failed polls | Unchanged | Failures recorded; window running |
| M14 | Dec. 11, 3 p.m. | Third failure; window reached | Unchanged | One IT incident listing S1 and S2 |
| M15 | Dec. 11, 4 p.m. | Reconciliation fails | Unchanged | Same incident updated |
| M16 | Dec. 12, 7 a.m. | Restored; revised estimate | S1 ETA Jan. 4 (carrier, Dec. 12); one notice | Incident closed with the checkpoint read |
| M17 | Dec. 12, 9 a.m. | Overlap read returns an older Jan. 2 estimate | Unchanged; no notice | Kept in history by creation time |
| M18 | Dec. 13, 9 a.m. | Feed healthy; S2 loading overdue | Unchanged | One Operations item for the S2 owner |
| M19 | Dec. 13, 10:30 a.m. | Owner checks; vessel delayed | S2 booked, next update by Dec. 14, 10 a.m. CT; one notice | Disposition on the item |
| M20 | Dec. 13, 3 p.m. | S2 load and estimate arrive | S2 loaded, ETA Jan. 5 (carrier, Dec. 13); one notice | Item closed with the event as evidence |

## 6. Ownership and work items

Every exception is one item in Kinward Freight's existing queue with a reason, the affected references, opened time, an accountable owner, a backup, a due time, the next action and closure evidence. `Exception_Routing.csv` lists every situation, its owner, backup, MODEL due time, what the customer sees and what closes it. The branch intake lead owns the provisional record until the desk accepts the order; after that the named shipment owner and deputy own shipment matters. The customer can reach that desk from the order. Customer notices follow the contact's channel preference and the same order reference; the rights of every notice are checked like a view.

## 7. Access, documents and notices

The customer surface reads a published snapshot of each order. Rights are applied when a principal reads it (`Access_Matrix.csv`):

- Another organization gets nothing: no reference, title, count, document or notice, even when it searches the exact reference.
- The accepted quote edition and a released proof of delivery are visible to the shipping and billing contacts.
- A draft invoice is visible to no customer role. A released invoice is visible to the billing contact only, and only Finance releases one.
- A new invoice version is a new draft until Finance releases it.

Notices come from the difference between the last published snapshot and the new one: at most one notice per subject per publication, and none for a repeat, a late older estimate or a catch-up read. The pilot owner can pause publication for a scope; the view and notices freeze, staff use the approved desk channel, and resuming needs recorded evidence and approval (R07).

## 8. Security and privacy

| Threat | Control | Test |
|---|---|---|
| A sender poses as a customer by email | Only verified senders resolve; an email change needs verification before it takes effect | `test_a_materially_different_email_copy_is_a_change_to_verify_not_a_second_order` |
| An unmapped EDI partner submits an order | Trading-partner mapping required; no order, no view | `test_unresolved_input_stays_in_the_intake_queue_and_is_never_shown` |
| One organization sees another's order | Organization check in the service and again in the view layer | `test_org_b_never_sees_a_reference_a_title_a_count_a_document_or_a_notice`, rule mutant M08 |
| Quote probing reveals another organization's quote | Same customer text for unknown and other-organization quotes | `test_unknown_and_other_organization_quotes_read_the_same_to_the_customer` |
| A forged push notification | Subscription ID and HMAC signature checked before any effect | `tests/test_push.py`, rule mutant M19 |
| Replay of carrier events | Publisher and event ID; repeats change nothing | `test_applying_any_event_twice_changes_nothing` |
| A reused message key hides a second order | A key recognizes a resend only with the same business key and facts | `test_a_reused_message_key_with_another_order_id_is_another_order` |
| Credentials leak through configuration | The profile holds a pointer into the secret store; the contract refuses a secret value | `test_a_secret_value_cannot_take_the_place_of_a_secret_reference` |
| A false booking or delivery status | Evidence per state; change-pending rule; last-mile rule; pause on any confirmed case | `tests/test_amendments.py`, `tests/test_split_delivery.py`, R07 |

Real payloads and evidence stay in Kinward Freight's approved workspace. The customer view contract carries no internal owner, work item or draft (`test_customer_views_satisfy_their_contract_and_carry_no_internal_fields`). Retention of receipts and evidence follows Kinward Freight's records policy (OPEN).

## 9. Failure modes

| What fails | Detected by | Customer effect | Owner | Recovery |
|---|---|---|---|---|
| Write to the system of record times out | Uncertain-write handling | None | Kinward Freight developers | Readback by business key; one record |
| Carrier feed down | Failure window | None; last supported status | IT integration owner | Restore; checkpoint read with overlap |
| Carrier publishes late | Overlap read | None; older facts stay in history | None | Automatic |
| Paging interrupted | Checkpoint not moved | None | IT integration owner | Resume from the previous checkpoint |
| Customer surface misses an update | Reconciliation drift check | Short delay | IT | Republished at the next reconciliation |
| Wrong leg or port in carrier data | Binding and location checks | None | Shipment owner or integration owner | Correct binding; replay |
| A container misses its vessel | Expected loading check at reconciliation | "booked (1 of 2 containers loaded)" | Shipment owner | Split or rebook the leg in CargoWise; set the next update |
| Feed results recorded out of order | Comparison with the last success | None | None | Automatic |
| A confirmed false status or cross-account exposure | Scorecard K05 to K07, desk report | Publication paused for the scope | Pilot owner | Reconcile, record evidence, resume |

## 10. Acceptance and release

A0 has 16 rows (`A0-1.1` to `A0-1.8`, `A0-2.1` to `A0-2.8`); G1 has 10 (`R01` to `R10`). Every row names the reference test that shows the rule on the model order. A model row describes an expected outcome; only a dated observation in Kinward Freight's environment with an evidence reference passes. `python -m eoh.acceptance` states each gate: PASS when every must-pass row passes, FAIL on one must-pass failure, otherwise OPEN. The trace replay is itself an acceptance check: after porting, the ported system must produce the same views and notices row by row.

## 11. Measurement

`Pilot_Scorecard.csv` defines K01 to K08. Today's baseline for K01 is the time from durable receipt to the first customer-visible confirmation of receipt by email, telephone or portal. K05 to K07 have a target of zero, and one confirmed case pauses publication for the scope. On an ocean lane of about three weeks' transit, an order received in the pilot needs five to seven weeks to reach a released invoice; K03 therefore counts only completed orders, and K08 shows how many were received, delivered and invoiced, so the sample is visible. The measurement charter sets the minimum period and count; Edition 1.2 proposes at least eight operating weeks after release.

## 12. Order of takeover for Kinward Freight's developers

1. Verify the package: `sha256sum -c SHA256SUMS.txt`.
2. Run the reference implementation: `python -m pytest` and `python -m eoh.replay`.
3. Read this design with `MODEL_Order_Trace.csv` open.
4. With the CargoWise administrator, fill `CargoWise_Mapping.csv` and `Carrier_Profile.csv` before the session.
5. Run A0 on the selected path; record every row; run `python -m eoh.acceptance`.
6. Port the rules that A0 shows are not covered by configuration, keeping the tests; run the replay against the ported system.
7. Keep these rules unchanged on any path: E-03 to E-06, E-09 to E-11, E-13 and the stop conditions.

## 13. Open items

| Item | Owner | Gate |
|---|---|---|
| Enterprise, license and entitlement for the customer surface | CargoWise administrator | G0 |
| The record that carries the reference before booking (`CargoWise_Mapping.csv` rows 1 to 7), including how a line added or removed after booking and a container that misses its vessel are recorded | CargoWise administrator | A0 |
| Carrier, route, interface version and profile revision | Integration owner | A0 |
| Failure window, milestone windows, reconciliation times | IT, branch operations lead, pilot owner | G1 |
| Billing-role separation and invoice release in the customer surface | IT access owner, Finance | A0 |
| Retention of receipts and evidence | Records owner | G1 |
| Baseline sources and the measurement charter | Pilot owner | G1 |

Appendix D, the data contracts, is in `02D_Contracts.md`.
