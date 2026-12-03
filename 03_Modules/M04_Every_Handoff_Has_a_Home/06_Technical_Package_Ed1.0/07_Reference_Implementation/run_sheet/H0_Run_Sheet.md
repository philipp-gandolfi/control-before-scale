# H0 run sheet: first Kinward Freight test of Every Handoff Has a Home

Generated from canon/cases.json by tools/build_all.py. Do not edit by hand.

| Field | Value |
|---|---|
| Authorized test company | OPEN (named at G0 by the CargoWise administrator) |
| Model organizations | ORG-MODEL-RHEIN, ORG-MODEL-OTHER |
| Model order | ORG-MODEL-RHEIN / PO / PO-MODEL-8801, one 40HC container MODU4400018 |
| Readers | CON-MODEL-RHEIN-SHIP, CON-MODEL-OTHER-SHIP, CON-MODEL-RHEIN-BILL |
| Paths to record separately | native, api_edi, portal |
| Date | ________ |
| Operator | ________ |
| Deputy present | ________ |

## Before H0

1. G0 record: the sponsor named the Lead and the deputy and authorized this scope.
2. The CargoWise administrator named the test company and created both model organizations.
3. IT granted the shipping-view entitlement for each model organization and the billing view for one billing contact.
4. The Lead registered each customer channel and partner path to test (exports/channel_register.csv).
5. For H0-S2, test booking BK-MODEL-TRK-1 assigns TRK-MODEL-ALB to the truck leg.
   Capture H0-S1 first. A modeled booking in the test company creates no carrier instruction.
6. Nothing writes to production. Any write in test uses only an operation IT named (OP-07).

## How to record

- Compare normalized evidence, not screenshots. Record the parity hash for each path that ran.
- PASS: the observed fields match the expected column. FAIL: they do not. OPEN: the path or case could not run.
- An offline pass is never an H0 pass. A case Kinward Freight cannot execute stays OPEN.
- Every exception names its work item, owner and deputy.

## Decision rule

- H0-S1 fails on every customer view Kinward Freight can use: stop. There is no receipt to sell.
- H0-S1 passes and H0-S2 passes on a path the pickup partner can use: plan G1 for one customer trial on that path.
- A path that fails gets a thin adapter only after IT documents the gap and confirms the alternative meets the same evidence test.
- Any guardrail FAIL blocks G1 until it is fixed and run again.

## Cases

| Case | Path | Expected (offline model) | Expected IDs | Observed | Result | Date | Operator | Evidence IDs |
|---|---|---|---|---|---|---|---|---|
| H0-S1 Matched readback before booking | customer view | One order and one technical receipt. The readback matches organization, namespace, purchase order and facts hash. The shipping contact of ORG-MODEL-RHEIN sees Saved with the readback time. The customer receipt ID differs from the technical receipt ID. No booking is confirmed yet. The shipping contact of ORG-MODEL-OTHER sees nothing. | TR-058E59FF15E1 (technical), CR-E62C36A38DE6 (Saved), notice NT-FA05863E3FC9 |  | OPEN |  |  |  |
| H0-S2 One authorized Kaiseraugst pickup | native | Verified evidence with the canon evidence ID. One notice for the pickup. The shipping contact sees Picked up with time, place and evidence ID on the same record as Saved. The parity hash is the same on every path that ran. Each path is recorded as PASS, FAIL or OPEN. Verified evidence waits for the prebooking Saved receipt before publication. | EV-32993425AB28 (evidence), notice NT-B4C5129ADE40 |  | OPEN |  |  |  |
| H0-S2 One authorized Kaiseraugst pickup | api_edi | Verified evidence with the canon evidence ID. One notice for the pickup. The shipping contact sees Picked up with time, place and evidence ID on the same record as Saved. The parity hash is the same on every path that ran. Each path is recorded as PASS, FAIL or OPEN. Verified evidence waits for the prebooking Saved receipt before publication. | EV-32993425AB28 (evidence), notice NT-B4C5129ADE40 |  | OPEN |  |  |  |
| H0-S2 One authorized Kaiseraugst pickup | portal | Verified evidence with the canon evidence ID. One notice for the pickup. The shipping contact sees Picked up with time, place and evidence ID on the same record as Saved. The parity hash is the same on every path that ran. Each path is recorded as PASS, FAIL or OPEN. Verified evidence waits for the prebooking Saved receipt before publication. | EV-32993425AB28 (evidence), notice NT-B4C5129ADE40 |  | OPEN |  |  |  |
| H0-G01 Duplicate order message | intake that received H0-S1 | Duplicate. One order. No new receipt and no new notice. |  |  | OPEN |  |  |  |
| H0-G02 Same transport ID, different content, same organization | intake that received H0-S1 | Held. Stored order and receipt unchanged. One work item for the Integration Lead. |  |  | OPEN |  |  |  |
| H0-G03 Same order by email after authorized extraction | email | Without authorization: held with one item for the email pilot owner. With authorization: a copy on the same order. Still one customer receipt. |  |  | OPEN |  |  |  |
| H0-G04 Same transport ID from a second verified organization | edi | Two orders and two technical receipts. Neither is a duplicate. Each organization reads only its own record. |  |  | OPEN |  |  |  |
| H0-G05 Same purchase order from a second organization | edi | A separate order keyed by the other organization. Reads across organizations return nothing. |  |  | OPEN |  |  |  |
| H0-G05 Same purchase order from a second organization | portal | A separate order keyed by the other organization. Reads across organizations return nothing. |  |  | OPEN |  |  |  |
| H0-G06 Readback that is not authorized | customer view | No receipt for any refused readback. One IT work item for the order. The correct readback creates one receipt and closes the item. A readback at or after the earliest booking is refused. |  |  | OPEN |  |  |  |
| H0-G07 Same pickup on three paths | native | One evidence ID and one milestone. One customer notice. Every observation kept with its path, source and transport message ID. | EV-32993425AB28, one notice NT-B4C5129ADE40 |  | OPEN |  |  |  |
| H0-G07 Same pickup on three paths | api_edi | One evidence ID and one milestone. One customer notice. Every observation kept with its path, source and transport message ID. | EV-32993425AB28, one notice NT-B4C5129ADE40 |  | OPEN |  |  |  |
| H0-G07 Same pickup on three paths | portal | One evidence ID and one milestone. One customer notice. Every observation kept with its path, source and transport message ID. | EV-32993425AB28, one notice NT-B4C5129ADE40 |  | OPEN |  |  |  |
| H0-G08 Pickup from a source that is not the assigned partner | api_edi | Rejected, no milestone, no notice. One work item each, routed to the Duisburg export desk or IT. The assigned partner's report still verifies. |  |  | OPEN |  |  |  |
| H0-G08 Pickup from a source that is not the assigned partner | portal | Rejected, no milestone, no notice. One work item each, routed to the Duisburg export desk or IT. The assigned partner's report still verifies. |  |  | OPEN |  |  |  |
| H0-G09 Pickup at the wrong facility | portal | Rejected as WRONG_PLACE. One work item for the Duisburg export desk. No milestone and no notice. |  |  | OPEN |  |  |  |
| H0-G10 Wrong container, wrong leg or wrong event | api_edi | Each rejected with its own reason and one work item. No milestone and no notice. A corrected container report on the rejected message ID can verify and close its work item. |  |  | OPEN |  |  |  |
| H0-G10 Wrong container, wrong leg or wrong event | portal | Each rejected with its own reason and one work item. No milestone and no notice. A corrected container report on the rejected message ID can verify and close its work item. |  |  | OPEN |  |  |  |
| H0-G11 Planned versus actual | portal | The planned report is stored as planned, with no milestone, no notice and no work item. The actual pickup verifies and publishes once. |  |  | OPEN |  |  |  |
| H0-G12 Conflicting second actual | api_edi | Held as CONFLICTING_ACTUAL for the Duisburg export desk. The first verified record stays. No second notice. |  |  | OPEN |  |  |  |
| H0-G13 Invoice stays out of the shipping projection | billing view | The billing contact sees the invoice. The shipping projection has no invoice field at all. The Lead cannot release an invoice. |  |  | OPEN |  |  |  |
| H0-G13 Invoice stays out of the shipping projection | shipping view | The billing contact sees the invoice. The shipping projection has no invoice field at all. The Lead cannot release an invoice. |  |  | OPEN |  |  |  |
| H0-G14 Restart and replay | publication store | No new receipt, evidence, milestone or notice. The shipping view is unchanged. | EV-32993425AB28, CR-E62C36A38DE6 |  | OPEN |  |  |  |
| H0-G15 Interrupted write and resend | publication store | Nothing half-written survives a failure before commit. The retry records the fact and its notice once. A resend carries the same retry token, and a channel that deduplicates on it shows one notice. | retry token NT-B4C5129ADE40 |  | OPEN |  |  |  |
| H0-G15 Interrupted write and resend | customer channel | Nothing half-written survives a failure before commit. The retry records the fact and its notice once. A resend carries the same retry token, and a channel that deduplicates on it shows one notice. | retry token NT-B4C5129ADE40 |  | OPEN |  |  |  |
| H0-G16 Out-of-order event and recovery | native | The early gate-out is held, not delivered. It is promoted by rule once its predecessors verify, and its work item closes. An event earlier than its verified predecessor stays held. |  |  | OPEN |  |  |  |
| H0-G17 Feed failure and recovery | adapter or native, whichever the barge uses | The last verified record is unchanged. One IT incident at the threshold, not one per container. The good reply closes it. The threshold is configurable. |  |  | OPEN |  |  |  |
| H0-G18 Terminal events and releases are not delivery | native | No delivery from a terminal arrival, a gate-out or a release. Collection waits for the releases and is promoted when they are on file. Only an authorized last-mile confirmation with a proof-of-delivery ID verifies delivery. None of this appears in the pilot shipping view. |  |  | OPEN |  |  |  |
| H0-G18 Terminal events and releases are not delivery | portal | No delivery from a terminal arrival, a gate-out or a release. Collection waits for the releases and is promoted when they are on file. Only an authorized last-mile confirmation with a proof-of-delivery ID verifies delivery. None of this appears in the pilot shipping view. |  |  | OPEN |  |  |  |
| H0-G19 Amendment after the pickup | portal | Stored facts unchanged. Verified pickup unchanged. The shipping view says a change is in review. One work item for the Duisburg export desk. |  |  | OPEN |  |  |  |
| H0-G20 Pause publication for the pilot scope | publication control | No new notice attempt starts while paused. A send already started can finish. Resume sends each pending notice once. Only the Lead, the deputy or the sponsor can pause. |  |  | OPEN |  |  |  |
| H0-G21 Overdue pickup while the feed answers | work queue | One Operations item for the Duisburg export desk, not an IT incident. It closes when the pickup verifies. Without a window set by Kinward Freight the check refuses to run. An open feed incident holds overdue alerts for affected orders until the feed answers. |  |  | OPEN |  |  |  |
