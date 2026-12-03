# Who Decides Next? Technical Design

Gandolfi Insight. Ed1.0, Dec. 1, 2026. Every case, name and number in this design is MODEL data unless marked otherwise. Claims about Kinward Freight's current systems and practice are OPEN until the week-zero demonstrations settle them.

## 1. What this design does

It turns one operating standard into rules a system can enforce and a test can prove. At every moment that changes cost, risk or service, from the firm quote to the released invoice, the design names who decides, who covers, the limit and the evidence that must exist first. The reference implementation in 07_Reference_Implementation executes every rule on one model shipment and 398 tests prove it.

The design does not replace CargoWise or Outlook. It decides which record holds which state and which check must pass before a state changes. Where CargoWise can enforce a rule natively, the pilot uses it. Where week zero shows it cannot, a named manual control takes over (section 7).

## 2. Objects, owners and records

| Object | Owner at any time | Authoritative record | Contract |
|---|---|---|---|
| Quote version | Pricing Approver issues; author drafts | CargoWise quote, exact version | `quote_version.v1` |
| Order receipt | Order intake | CargoWise order candidate | `order_receipt.v1` |
| Order acceptance | Order Acceptance Holder | CargoWise order | `order_acceptance.v1` |
| Shipment | One Shipment Owner, one qualified deputy | CargoWise shipment | `shipment.v1` |
| Leg evidence | Evidence checker or Shipment Owner | CargoWise milestone actuals and evidence links | `leg_evidence.v1` |
| Task | Named assignee with deputy and due time; a group item is owned by the Duty Lead | Operational queue (CargoWise tasks where qualified) | `task.v1` |
| Handover | Sender until acceptance; receiver after; receiving Duty Lead at expiry | Handover log in the queue | `handover.v1` |
| Customer notice | Current Shipment Owner, approved by the sender | Shared mailbox and notice log | `customer_notice.v1` |
| Invoice event | Billing preparer marks ready; Finance Approver releases | CargoWise financials and billing task | `invoice_event_release.v1` |
| Roster row | Branch sponsor signs; Duty Lead keeps current | Roster workbook, checked by Office Script | `roster_row.v1` |
| Desk calendar | Branch | Desk calendar file | `desk_calendar.v1` |
| Channel | Process Owner | Channel register | `channel.v1` |

Outlook carries the correspondence and never a status. Teams carries internal notices. One authoritative state per work item; a second record that disagrees is a defect.

## 3. The flow

```mermaid
flowchart LR
  Q[Firm quote<br/>Pricing Approver] --> R[Receipt<br/>Order intake]
  R -->|conflict| C{Conflict open?}
  C -->|yes| H[Hold: customer confirms in writing<br/>or Pricing approves new scope]
  H --> C
  C -->|no| A[Acceptance<br/>Order Acceptance Holder]
  A --> S[Shipment opened<br/>accepting desk]
  S --> B[Booking confirmed<br/>Shipment Owner]
  B --> E[Leg evidence verified<br/>evidence checker]
  E --> X[Handover between desks<br/>on a clock]
  X --> D[Delivery and POD verified]
  E --> F1[Freight event ready<br/>after departure]
  D --> F2[Destination event ready<br/>after delivery and POD]
  F1 --> FR[Finance release]
  F2 --> FR
```

```mermaid
stateDiagram-v2
  [*] --> SENT: owner sends with full checklist
  SENT --> ACCEPTED: receiver reads back, inside the window
  SENT --> SENT: read-back mismatch or refused receiver
  SENT --> EXPIRED: window ends
  EXPIRED --> [*]: receiving Duty Lead holds interim custody
  ACCEPTED --> [*]: receiver owns the file
```

## 4. States and transitions

**Quote version.** `budgetary` is never firm. A firm version is issued only by a Pricing Approver, with every required charge present, the calculation filed and the issued version read back. The author cannot approve a price exception on the same quote. In the model, version 2 was withdrawn because the peak season surcharge was missing; version 3 was issued at $5,620.

**Order candidate.** Every submission for the same customer and purchase order links to one candidate. A material field that differs between submissions (incoterm, named place, equipment, quote version) opens a conflict. Open conflicts block acceptance; a written customer confirmation resolves a conflict in favor of the quoted scope, and a changed scope goes to Pricing. A receipt that arrives after acceptance links to the order and does not reopen it. The same receipt links once.

**Shipment.** Opened only from an accepted order by the accepting desk. One owner and one deputy at any time; the history records every owner, interim owner and deputy. Milestones change only on verified evidence.

**Leg evidence.** An inbound event must name this shipment or its booking; an event that names neither, or names another, is held. It is verified only when container, leg, assigned partner, place and time also match and the milestone it depends on is already verified and earlier. An event without a leg is attributed to the one leg its kind belongs to and must still come from that leg's assigned partner at that leg's place. A mismatch quarantines the event and opens one exception, due two business hours after receipt or 60 minutes before the leg's cut-off, whichever is earlier. A repeat of the same fact from the same source is a duplicate and opens nothing.

**Task.** Opened with an assignee, a deputy, a due time and an optional dedupe key; an open task with the same key is returned instead of a new one. A group item or an item whose assignee is unavailable is owned by the desk's interim custodian: the rostered Duty Lead, then the Desk Lead, then Branch Operations, then the lane's named fallback (E-17). Only the owner closes a task, and only with evidence. An item is overdue only after its due time, and overdue items go to the Duty Lead.

**Handover.** See the state diagram. The window ends two business hours after the later of the send time and the receiving desk's opening, on the receiving desk's calendar. Acceptance at the window end still counts. At expiry the interim custodian takes the file; if nobody on the receiving side is available, the sender keeps custody, the record says so once and the next check tries again.

**Customer notice.** Drafted by the current Shipment Owner with the shipment's own last verified fact, taken from the record, the action underway and a next update time in the future; the duplicate key is derived from that fact. Commercial content, including any amount of money in the text, is blocked and routed to the Account Owner. A different draft on the same fact goes to review; the same draft again returns the first one. Only the sender approves and sends; a notice goes out once. Only order intake sends a receipt notice.

**Invoice event.** Freight: order accepted and departure verified. Destination: delivery verified and proof of delivery verified (a released POD counts). Billing reads the event's own shipment, never one the caller hands in. Ready requires the prerequisites, every charge matching the accepted quote for that event and an accrual matched within tolerance for every charge that carries a supplier cost (a missing accrual is a mismatch); ready creates one Finance task and records the first readiness time. Finance releases once, to the authorized billing contact; a released event stays released.

## 5. Decision rights in code

The module `authority.py` answers one question for 15 decision rights: may this person take this action now, and if not, who decides instead. Every answer is `ALLOWED`, `ESCALATED` with named people or `DENIED`. The matrix in 03A and the working file Decision_Rights_Matrix.csv carry the same rights.

{.small cols 22,46,32}
| Moment | Who decides | Cover |
|---|---|---|
| Firm quote | Pricing Approver | Named second approver |
| Commercial commitment | Account Owner; Commercial Duty Owner for unassigned spot business | Named alternate account manager |
| Order received | Order intake specialist or trained desk assignee | Duty Lead |
| Order accepted | Order Acceptance Holder | Senior specialist with the acceptance mandate |
| Booking confirmed | Shipment Owner or delegated booking operator | Qualified deputy |
| Recovery spend | Shipment Owner within own limit | Deputy under the deputy's own limit |
| Partner evidence verified | Inland coordinator or Shipment Owner | Desk deputy |
| Customer update | Current Shipment Owner or explicitly delegated deputy | Deputy only after accepting the file |
| Handover accepted | Receiving owner; at expiry the receiving Duty Lead | Rostered deputy |
| Work assigned or absence covered | Rostered Duty Lead | Desk Lead |
| Regulated release | Authorized customs route | Equivalently authorized specialist or broker route |
| Proof of delivery released | Current Shipment Owner | Qualified deputy |
| Billing ready | Freight billing specialist | Trained finance peer |
| Invoice released | Finance Approver | Second finance approver |
| Credit note | Finance Approver within limit | Second finance approver |

Three pairs never sit with one person on the same quote or shipment:

{.small cols 30,12,58}
| Never with one person | On the same | Why |
|---|---|---|
| Quote Author and Pricing Approver | quote | No one approves the exception on a quote they wrote. |
| Shipment Owner and Finance Release | shipment | The operator of the file does not release its invoice. |
| Shipment Owner and Trade Release | shipment | A regulated release stays with the authorized route, not the colleague who knows the broker. |

A deputy always acts under the deputy's own mandate and limit (E-08). Every deputy named in an escalation holds a mandate of its own, so the person named can decide, and an escalation never names the person who was refused (E-18). When the holder of a Finance or customs mandate is also the operator of the file, the decision escalates to the mandate's deputy; a desk lead above the desk's limit escalates to Branch Operations; a credit note above the Finance limit waits for the Freight Controller.

## 6. Time

Records keep absolute UTC timestamps. Each desk has a calendar with a fixed UTC offset, business days and hours: HOU-01 at UTC minus 6, ORG-01 at UTC plus 1, both 8 a.m. to 5 p.m. on weekdays. The offsets are valid only inside the model window, Nov. 2, 2026, to March 13, 2027, which avoids daylight saving changes; outside it the clock refuses to compute (D-05). Holidays count as business days until the branch names them (open point O-07); a test shows the effect of naming Jan. 18, 2027.

## 7. CargoWise and Microsoft 365: propositions to test, gaps to control

WiseTech publicly describes configurable CargoWise workflows with milestones, exceptions, triggers and automated tasks (fact sheet F01); its liner and agency page describes triggers that advise customers or send documents (F02). Kinward Freight's enabled capabilities, rights, templates, event mappings, portal publication and menu paths are OPEN. Every proposition below is OPEN: it is a tenant test for week zero or a pilot case, and each gap keeps a manual control until its test passes.

{.small cols 6,13,26,22,25,8}
| ID | Rule | CargoWise proposition to test | Limit | Manual control | Test |
|---|---|---|---|---|---|
| G-01 | Shipment Owner | An operations staff field on the job, plus tasks for that staff code | A field is not a mandate: no deputy, limit or acceptance | Roster and handover log kept by the Duty Lead | W0-05 |
| G-02 | Desk queue | Tasks assigned to a group survive an absence | No Duty Lead and no time-zone window | Duty Lead triage at desk opening | W0-05 |
| G-03 | Dynamic assignment | Automatic task assignment rules in the workflow | Not tested at Kinward Freight; an automatic assignment can hide an absence | Group assignment and human triage only | W0-05 |
| G-04 | Received is not accepted | Separate process types and an Accepted milestone | A label unless security or a task blocks the next step | Staffed acceptance checkpoint; booking tasks withheld | W0-03 |
| G-05 | Quote version | Quote module with its own workflow | Issued version and calculation together are unconfirmed | Read-back of the filed version before release | W0-02 |
| G-06 | Bad pickup never a fact | Pickup milestone not completed by the first cartage event and not published | Whether a first cartage event completes or publishes the pickup at Kinward Freight is not known | Person completes pickup verified; unpublished | W0-04 |
| G-07 | Delivery is not POD | Delivery event and a document milestone for the POD eDoc type | Useless if an arrival trigger already emailed the customer | Triggers to customers off | W0-06 |
| G-08 | Billing-ready gate | Internal milestone with conditions; Finance security on the receivable | A workflow condition does not replace the right to post | Finance releases by checklist | W0-07 |
| G-09 | One customer voice | No dedicated one-voice control is known | Document and email actions can write to customers | Outbound triggers off; human-approved drafts | R05 |
| G-10 | Separated authorities | Security groups, tolerances and customs module rights | A deputy does not inherit a limit by being assigned a task | Mandate register with limits | W0-07 |
| G-11 | Dead feed versus late shipment | Late-milestone exceptions | Whether a failed feed shows apart from late milestones is not known | Integration health check before routing | W0-04 |

### Automation backlog

{.small cols 6,15,16,22,15,13,13}
| ID | Item | Trigger | Output | Authority | Exception to | Support |
|---|---|---|---|---|---|---|
| BL-01 | Shared mailbox provisioning and template drift | Approved provisioning request; weekly drift check | Dry run, then folders and categories; drift report to the Desk Lead | Desk Lead approves; Microsoft 365 administrator applies | Desk Lead for drift; Microsoft 365 administrator for errors | Microsoft 365 & Exchange Administrator |
| BL-02 | Match and review | New message in the desk mailbox | Proposed job match and class in shadow mode; review item for uncertain matches, identity conflicts and sensitive changes | No automatic filing in shadow mode; the desk assignee decides | Review queue, triaged by the Duty Lead | IT Integration Engineer |
| BL-03 | Duty roster and overdue assignment | Absence recorded; task overdue; group item unassigned at desk opening | Alert to the Duty Lead and an interim custody record; a person reassigns | Duty Lead | Desk Lead | CargoWise Application Specialist; Microsoft 365 administrator for the Teams notice |
| BL-04 | Quote expiry reminders | Issued quote with a validity date | Reminders to the owner on day 7 of the validity and two business days before it ends, never after it; an Expired outcome the day after | Pricing owner | Review list when the validity date is missing | CargoWise Application Specialist |
| BL-05 | Verified-event checks | Partner, carrier or terminal event | Verified milestone, unpublished until the rules allow; or quarantine with one exception; or a feed incident | Shipment Owner for the exception; IT for the feed | Shipment Owner; IT incident queue for a dead feed | IT Integration Engineer with the CargoWise Application Specialist |
| BL-06 | Billing readiness | The event's evidence is verified: departure for freight, delivery and POD for destination | A billing task for Finance; never an invoice | Billing preparer marks ready; Finance Approver releases | Finance Approver; the cost owner for an accrual mismatch | CargoWise Application Specialist with Finance |

### Channels

{.small cols 8,15,16,12,9,40}
| ID | Purpose | Medium | Owner | Status | Note |
|---|---|---|---|---|---|
| CH-01 | customer update | shared mailbox | HOU-DESK | approved | Desk sender identity; drafts approved by the Shipment Owner |
| CH-02 | order intake | shared mailbox | HOU-INT | approved | Email orders; receipts linked to one candidate |
| CH-03 | order intake | EDI | HOU-INT | approved | EDI orders are receipts, never acceptances |
| CH-04 | partner evidence | partner message | ORG-INL | approved | Pickup evidence verified against leg 1 |
| CH-05 | partner evidence | carrier feed | HOU-DESK | approved | Departure and arrival; publication only for trusted event codes |
| CH-06 | partner evidence | terminal feed | HOU-DESK | approved | Gate-in and discharge |
| CH-07 | partner evidence | partner message | HOU-DESK | approved | Delivery confirmation and POD |
| CH-08 | billing | approved billing channel | HOU-FAP | approved | Invoices only to the authorized billing contact |
| CH-09 | customer update | cargowise trigger email | HOU-CW | blocked | Workflow triggers do not write to customers in the pilot |

Pilot workflow actions are limited to internal reminders and tasks. Outbound customer notification, document sending and external shipment or event messages stay behind separate authorization (E-13). Example macro paths, codes and action names are version-sensitive and are confirmed in week zero.

## 8. Design decisions

{.small cols 6,56,38}
| ID | Decision | Proof |
|---|---|---|
| E-01 | One authoritative owner and state per work item: the queue holds ownership, CargoWise holds the facts, Outlook carries the words. | `test_E01_one_owner_per_shipment` |
| E-02 | Received, accepted and booked are three states with three owners. | `test_R01_booking_waits_for_acceptance` |
| E-03 | A material-field conflict between submissions blocks acceptance; a PO match never accepts. | `test_R01_open_conflict_blocks_acceptance` |
| E-04 | A partner event is an observation until it names this shipment or its booking and matches leg, container, partner, place and time; an event without a leg is attributed to the one leg its kind belongs to; a mismatch opens one exception. | `test_R02_wrong_pickup_is_quarantined` |
| E-05 | Feed health decides the route: a dead feed is one IT incident naming the shipments; a quiet healthy feed is Operations work. | `test_R02b_dead_feed_routes_to_it` |
| E-06 | The sender keeps custody until the receiver accepts the checklist; at the end of the window the receiving Duty Lead holds interim custody. | `test_R03_window_timeout_names_interim_owner` |
| E-07 | The window is two business hours after the later of the send time and the receiving desk's opening, on the receiving desk's calendar. | `test_clock_window_after_opening` |
| E-08 | A deputy acts under the deputy's own mandate and limit. | `test_R03_deputy_does_not_inherit_primary_limit` |
| E-09 | Only the current Shipment Owner sends operational updates, stating the shipment's own last verified fact; the duplicate key comes from that fact; an amount of money makes a draft commercial and sends it to the Account Owner; a second draft on the same fact goes to review. | `test_R05_second_draft_goes_to_review` |
| E-10 | Each invoice event has its own prerequisites on its own shipment; charges must match the accepted quote and every charge with a supplier cost needs a matched accrual; billing-ready creates a task, never an invoice; only Finance releases, once. | `test_R04_ready_creates_task_not_invoice` |
| E-11 | Separation of duties: quote author and exception approver; file operator and invoice releaser; file operator and regulated release. | `test_sod_pairs` |
| E-12 | Records keep absolute UTC timestamps; local time is display and clock input only. | `test_timefmt_round_trip` |
| E-13 | Pilot workflow actions are internal reminders and tasks only; outbound customer messages, documents and external events need separate authorization. | `test_channel_register_blocks_trigger_email` |
| E-14 | Templates: a copied, versioned test template with deterministic selection and an overlap check; never edit the system template. | `W0-01` |
| E-15 | Customer-facing drafts are approved by their sender in the pilot. | `test_notice_needs_sender_approval` |
| E-16 | MODEL data only; production integration is a separately approved step. | `test_canon_is_marked_model` |
| E-17 | Interim custody never falls on nobody: the Duty Lead, then the Desk Lead, then Branch Operations, then the lane's named fallback; if no one on the receiving side is available, the sender keeps custody and the record says so. | `test_GR01_expiry_with_both_leads_away_goes_to_branch_operations` |
| E-18 | An escalation names a person who can decide: every named deputy holds a mandate of its own, and an escalation never names the person who was refused. | `test_GR03_finance_deputy_named_by_the_refusal_can_release` |

## 9. Not in this design

Production adapters, changes to the live CargoWise system template, workflow messages to customers, job titles and grades, and any real customer data. Each is a separate decision after the pilot.
