# Keep CargoWise as the order record
<!-- kicker: Part B | IT and developers -->
<!-- deck: One order identity and one evidence rule for all paths -->

A single intake boundary puts each order message and partner observation in context. CargoWise remains the system of record. The reference holds identity, evidence, work items and notices.

| Role | What changes in the pilot |
|---|---|
| Shipping | **Saved** after an authorized readback before booking. **Picked up** when Saved is visible and the actual report verifies. An empty response keeps both facts. |
| Operations | The Duisburg export and Houston import desks retain acceptance, amendments, bookings and the choice between conflicting actuals. |
| Partners | An assigned partner can use an existing supported path. Identity comes from the authenticated envelope. |
| Finance | Billing sees an invoice after Finance releases it. The shipping projection has no invoice field. |
| IT and integration lead | IT owns credentials, permissions, maps and the store. The lead owns the test evidence and can pause outbound publication under the agreed procedure. |

The model example uses purchase order **PO-MODEL-8801** and evidence ID **EV-32993425AB28**. Kinward Freight must verify the actual customer view and each path in its test company.

Start with `06_Technical_Package_Ed1.0/00_Start_Here.txt`. The reference implementation runs offline with the model fixtures.

<!-- page -->
# One booking binds every pickup report
<!-- kicker: Part B | The boundary -->

A customer's order key combines the verified organization, namespace and customer order ID. A partner observation follows its booking to the assigned order and leg.

<!-- figure: boundary -->
| Step | Customer side | Partner side |
|---|---|---|
| Attachments · OPEN | Registered EDI, portal or authorized email extraction | Native CargoWise, agreed API or EDI, portal capture |
| Transport identity | Organization + channel + transport message ID | Authenticated source + path + transport message ID |
| Binding | Order key + authorized readback | Booking + assigned partner + leg + container + place |
| Shared rule | Verified fact | Held or rejected observation |
| Transaction | Customer fact + outbox row | Work item + owner + deputy |
| Views and work | Org-scoped shipping or Finance billing | Desk or IT work queue |

*Figure B1. One boundary for messages and evidence. Pickup publication waits for prebooking Saved. Source: canon/access.json, channels.json, promises.json and work_items.json.*

IT maps the native path first. Use a thin adapter only after documenting the gap and showing that the alternative can pass the same evidence test. Attachment points remain OPEN until H0.

<!-- page -->
# Three pickup messages become one fact
<!-- kicker: Part B | Parity -->
 
Compare the same 11 normalized fields across each model payload. The paths label time differently. After conversion, the same event is **2027-01-13T06:10:00Z**, or **Jan. 13, 2027, 6:10 a.m. UTC** on the card.

<!-- figure: parity -->
| Path | MODEL time field | Raw occurrence time |
|---|---|---|
| Native CargoWise | EventTimeUTC | 2027-01-13T06:10:27Z |
| API or EDI | event_datetime + event_tz | 202701130610 UTC |
| Portal capture | local_time + utc_offset | 2027-01-13T07:10 +01:00 |

*Figure B2. Three representations of one pickup produce one evidence record and one notice row. Source: the pickup fixtures and docs/PARITY_RECORD.md.*

| Compared | Kept for audit |
|---|---|
| Organization, namespace, purchase order, booking, leg, container, actual event, place, classifier, UTC minute and authenticated source. | Path, transport message ID, path reference, receive time and raw payload details. |

The pickup evidence ID is **EV-32993425AB28**. An outbox retry reuses the same token. One notice at the customer depends on downstream deduplication, which IT must confirm.

The kit's `02D_Contracts.md` and `07_Reference_Implementation/copy/developer_examples.md` contain the contracts and complete model payloads.

<!-- page -->
# Prove the path before it goes live
<!-- kicker: Part B | The test ladder -->

H0 has 2 success checks and 21 guardrail cases. Start with the saved order before booking. Then prove one pickup on a path the assigned partner can use.

<!-- figure: ladder -->
| Stage | What Kinward Freight records |
|---|---|
| Offline reference | MODEL passes from the standard-library suite |
| H0 in the test company | 2 success checks and 21 guardrails, OPEN before execution |
| G1 | Separate approval before a customer sees the record |
| One customer trial | One order read by one shipping contact, with agreed measures |
| Production support | IT owns the feed and store. The desks own exceptions. The lead owns publication. |

*Figure B3. The test ladder. Source: canon/cases.json, access.json and open_points.json.*

For each path, enter PASS, FAIL or OPEN in `03_H0_Run_Sheet.md`. Record the test company, date, operator, evidence IDs and parity hash where relevant. Stop if every usable customer view fails H0-S1. Fix and rerun any guardrail failure before G1.

A later handoff needs its own test. A terminal arrival, release or gate-out cannot satisfy final delivery.
