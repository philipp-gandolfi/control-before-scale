# Every Order Has a Home

Pilot and acceptance | Gandolfi Insight | Edition 1.2 | November 2026

The proposal starts with one full-container-load (FCL) lane, one carrier and one CargoWise Enterprise. Hamburg to Houston is the MODEL route. Kinward Freight chooses the real lane by customer demand, confirmed carrier evidence and ownership at both ends. The test uses two model organizations. A later live pilot uses one approved customer organization, subject to the release gate.

| Gate | Decides | Signed by |
|---|---|---|
| G0 Authority | The test scope, the pilot owner and who runs A0 | Leadership sponsor; the CargoWise administrator confirms access |
| A0 Two proofs | The path: existing customer entry point, CargoWise Neo or one bounded change | Pilot owner, on the A0 result |
| G1 Release | That an approved customer may see the order | Pilot owner (operating scope and fallback), IT (integration, recovery and access), Finance (invoice release and document scope) |
| G2 Review | The next lane, a repair or a stop | Leadership sponsor, on measured evidence |

## G0. Give the test an owner

The leadership sponsor names a pilot owner who can pause the pilot, and decides whether Gandolfi Insight runs Stage 1 or Kinward Freight runs A0 with its own team (Decision_Register D01, D02). The pilot owner names the desk lead, its deputy, the CargoWise administrator, the carrier integration owner, the data steward and the Finance release owner. Kinward Freight approves the test environment, test accounts, permitted operations and the evidence location.

Before the session, answer the blocking questions in `06_Questions_and_A0_Checklist.md`, fill `CargoWise_Mapping.csv` and `Carrier_Profile.csv` as far as known, and work through the preparation checklist (section 9.1 of the same file). Schedule collection of comparable baseline data during current operations.

## A0. Two proofs on one order

Allow half a day for the joint session after preparation (run sheet: section 9.2 of `06_Questions_and_A0_Checklist.md`). The CargoWise administrator operates the test system. The pilot owner and the integration owner review the records with a Kinward Freight developer. If Kinward Freight commissions Stage 1, Gandolfi Insight prepares the model order and facilitates. Record every row of `05_Working_Files/Acceptance_Matrix.csv` and keep exact evidence references in Kinward Freight's workspace. A model row describes an expected outcome. A dated observation and approved evidence are needed to pass, and a row observed in a MODEL environment never passes.

**The result rule.** A0 passes when every must-pass row passes. One must-pass failure fails it. Anything else leaves it open. `python -m eoh.acceptance 05_Working_Files/Acceptance_Matrix.csv` applies this rule to the filled file, so the developer and the CargoWise administrator read the same result.

### A0-1. The order reaches the right customer

| Row | Action | Pass evidence |
|---|---|---|
| A0-1.1 | Create EO-MODEL-0241 for organization A through the approved intake operation. Hold every carrier confirmation back. | One durable reference, customer order ID PO-MODEL-4711, organization, channel and receipt time, each in a named field |
| A0-1.2 | Read the order back as the Org A shipping contact before any carrier confirmation. | Received, with reference, receipt time and the owning desk; visible time recorded |
| A0-1.3 | Send the same purchase order by email; then a copy with a changed ready date. | One order, two receipts, one receipt notice; the changed copy is one change in review |
| A0-1.4 | Accept against Q-MODEL-1044 edition 2; send an order that names edition 1. | The customer retrieves edition 2 under the same reference; the edition 1 order stays In clarification |
| A0-1.5 | Link S1 (two containers) and S2 (one container). | The customer identifies each shipment and its own state |
| A0-1.6 | As Org B, search the exact reference, open detail and document links, check notices. | Org B sees no reference, title, count, document or notice |
| A0-1.7 | Draft a test invoice, then release it through the Finance test role. | Draft internal; released invoice visible to the billing contact only |
| A0-1.8 | Record model delivery for S1 through the last-mile role; separately post a gate-out. | Only the last-mile confirmation changes S1 to delivered; the POD has its own state |

### A0-2. The carrier supplies the facts

| Row | Action | Pass evidence |
|---|---|---|
| A0-2.1 | Record provider, interface and version, profile revision, account scope and route. | `Carrier_Profile.csv` filled; no credential in any file |
| A0-2.2 | Bind S1 to one carrier booking reference on the intended lane. | The reference is linked to S1 and its leg only |
| A0-2.3 | Receive one booking confirmation through the approved route. | It reaches S1 only, with source event ID, event time and receipt time |
| A0-2.4 | Receive one transport or equipment event. | It reaches the right leg with classifier, source and the three times |
| A0-2.5 | Run a retrieval that succeeds with no new matching events. | Last success recorded; view and estimate unchanged; no item |
| A0-2.6 | Force failures with a shortened test failure window (record the value); fail once more after it. | One IT incident listing the affected references; the further failure updates it; the view does not change |
| A0-2.7 | With the feed answering, let an expected milestone window pass and reconcile. | One Operations item for the shipment owner; no IT incident |
| A0-2.8 | Only if the carrier offers push: receive one authenticated notification. | Subscription and signature verified before any effect; otherwise N/A, and push stays out of the path |

If the provider supplies read-only samples instead of a sandbox, mark the unverified integration step OPEN. Booking and tracking may come through separate approved routes.

### Decide the path

Use the existing customer surface if it passes A0 and offers an acceptable supported operating arrangement. Evaluate Neo against the same evidence if a gap remains or the existing path is unsuitable. Where both meet the need, compare license, support ownership and the cost of operating the path. If a must-pass row fails, write its exact gap, the smallest supported change, its cost driver and the repeat test. Kinward Freight chooses one bounded change, a different lane or a pause (Decision_Register D07). Every path keeps one authoritative order model and the rules of the Technical Design.

## G1. Release only what has evidence

Run the cases below in the Kinward Freight test environment on the selected path. Where the carrier offers one delivery method, test it and record the scope. Before the first live publication, run a two-week shadow comparison on the approved pilot scope: Kinward Freight observes the proposed view, reconciles the source records and resolves discrepancies. Sign the baseline, measures, targets and windows before release (D08, D09).

| Case | What must hold |
|---|---|
| R01 Duplicate and amendment | Replaying the same purchase order through EDI and email creates one order and one receipt notice. A proposed change stays on that order and waits for a decision against the accepted edition. An added line gets its own shipment, a removed line leaves the view and its booking goes to the owner to cancel, and a line whose goods have moved cannot be removed. |
| R02 Data validation | An invalid location or an unmapped sender stays in the intake queue with a reason. The data steward and the branch intake lead each see their part. Nothing is shown to a customer. |
| R03 Feed versus missing evidence | A valid empty answer, a failed feed past the failure window and a healthy feed with a missing milestone each have their own outcome: nothing, one IT incident, one Operations item. The customer sees the last supported status. |
| R04 Recovery and replay | Replay an event, send an older estimate after a newer one, interrupt a write after commitment and, if paged, interrupt between pages: safe readback, one effective event, one notice, every page processed once in effect. A retrieval result recorded late neither ends an outage nor moves the failure window. |
| R05 Account and billing rights | Search, detail, document links and notices for two organizations and a non-billing role. Drafts stay internal; the released invoice reaches the billing role only. |
| R06 Split and delivery | S1 can be delivered while S2 stays open. Discharge or gate-out never counts as delivery. POD and invoice show their own state. |
| R07 Hold and restore | The pilot owner can pause publication for a scope, the desk uses the approved channel, and publication resumes only with recorded evidence and approval. |
| R08 Quote edition | Orders naming a superseded, an expired, an unknown or another organization's quote each stay In clarification with their own reason, and the customer text never reveals another organization's quote. |
| R09 Change after booking | An accepted change shows the affected leg as awaiting carrier confirmation, next to its loaded status where it has one. A confirmation created before the acceptance, or one without a creation time, does not end the change. |
| R10 Containers | One of two containers loaded shows as progress, never as the shipment loaded or departed, even after the vessel leaves; once loading is overdue, the shipment owner gets one Operations item. |

**Stop rule.** Any confirmed cross-account exposure, false binding status or duplicate effective booking pauses publication for that scope. The desk directs the customer to the approved channel while staff reconcile the case.

## Measurement charter

Use `05_Working_Files/Pilot_Scorecard.csv` and show counts as well as rates.

| Measure | Definition |
|---|---|
| Time to visible receipt (K01) | From durable intake of an eligible request to the first customer-visible confirmation of receipt. Today's baseline is the first acknowledgment by email, telephone or portal. Median and 90th percentile by channel, with count and coverage. Unassigned receipts separately. |
| Status inquiries per 100 active shipments (K02) | Customer status inquiries on the same desk across email, telephone and portal, divided by distinct active in-scope shipments in each comparable window, times 100. |
| Manual touches per completed order (K03) | Staff actions from intake to released invoice, including exceptions and partner follow-up, divided by completed in-scope orders, with the sample size. |
| Exceptions handled on time (K04) | Due exceptions acted on within their window, divided by all due exceptions. Integration incidents and shipment actions reported separately. |
| Evidence integrity (K05 to K07) | Unsupported binding statuses, cross-account exposures and duplicate effective orders or bookings in the reviewed sample. Target zero; one confirmed case triggers the stop rule. |
| Order flow (K08) | Orders received, delivered and invoiced in the window, as three counts, so the sample behind K03 is visible. |

The model order takes five weeks from receipt to a released invoice, and a real lane can take longer. The charter therefore proposes at least eight operating weeks after release and a minimum count of completed orders that Kinward Freight sets at G1 from the baseline volume. Extend the period if the count is not reached. Treat feedback from the first customer as case evidence.

## G2. Decide on the next lane

The sponsor can open a second comparable lane when the charter's customer and desk targets are met, the stop conditions stayed clear or were resolved under the agreed process, and Kinward Freight can operate the path. Fix a named gap and repeat its proof when the value remains plausible. Close the pilot when authorization, source evidence or operating ownership cannot be established. Transfer the approved mappings, scorecard and recovery record to Kinward Freight's named owner at G2 (D10).
