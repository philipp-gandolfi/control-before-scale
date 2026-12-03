# Every Order Has a Home: Questions, A0 checklist and order of takeover

*Deliverable 06 · Edition 1.2 · Nov. 30, 2026 · Gandolfi Insight*
*For the CargoWise administrator, the customer portal owner, the carrier integration owner, the branch operations lead, Finance, IT security and the pilot owner of Kinward Freight.*

## 1. How to use this list

Each question is tied to a design decision in `02_Technical_Design.md` and to the gate it blocks. Questions marked **blocking** need answer a) or b) before the A0 session can be scheduled. Record every answer, with the person and date, in the file named in the last column. "Don't know" is a valid answer; it names who will find out.

## 2. The two questions to answer first

**1. For the CargoWise administrator and the customer portal owner: Can the approved customer view show an order record, under its own reference, before any carrier confirms a booking?**

Why we ask: the first proof of A0 is that a customer can find the order while Kinward Freight is still checking it. That needs a CargoWise record that exists before booking and a customer view that can read it for the right organization only.

- a) Yes, in the existing customer entry point
- b) Yes, but only in CargoWise Neo (entitlement: ___)
- c) No, a record exists only after booking
- d) Don't know; who will find out: ___

Also: can the test Enterprise hold two model organizations with a shipping contact and a separate billing contact? Yes / No / Don't know

**2. For the carrier integration owner and the pilot desk: Which lane and carrier already deliver a booking confirmation and a transport event through an approved route, in a test or sample form we may use?**

Why we ask: the second proof is that the chosen route puts a confirmation and an event on the right leg. A route that delivers only one of the two still leaves the decision open.

- a) Yes, both, through the existing CargoWise connection (carrier: ___)
- b) Yes, both, through a direct carrier interface, for example DCSA Track & Trace 2.2.0 (carrier: ___)
- c) Only one of the two (which: ___)
- d) Don't know; who will find out: ___

A0 can be scheduled when both answers are a) or b).

## 3. CargoWise administrator and customer portal owner

| ID | Question | Why (design) | Answers | Blocks | Recorded in |
|---|---|---|---|---|---|
| Q-CW-01 | Which Enterprise, company and branch will the test use? | Scope (0.1) | Name the Enterprise and branch | **A0, blocking** | Decision_Register D03 |
| Q-CW-02 | Which record carries an order before booking: an order record, a booking record or another? | E-01, 3.1 | a) Order b) Booking c) Other: ___ d) Don't know | **A0, blocking** | CargoWise_Mapping row 2 |
| Q-CW-03 | Which field holds the customer order ID, and can it be made unique per organization? | E-03, 1.1 | a) Yes, field: ___ b) Yes with a rule: ___ c) No d) Don't know | **A0, blocking** | CargoWise_Mapping row 2 |
| Q-CW-04 | Which number does the customer see as Kinward Freight's reference, and does it stay the same from receipt to invoice? | 3.1 | a) Yes: ___ b) It changes at: ___ c) Don't know | A0 | CargoWise_Mapping row 3 |
| Q-CW-05 | Where are the channel, message key and receipt time of each receipt kept? | 1.4 | a) History b) Documents c) Custom field d) Nowhere today | A0 | CargoWise_Mapping row 4 |
| Q-CW-06 | How is the accepted quote edition linked to the order, and can the customer open that edition? | E-04, 2 | a) Linked and visible b) Linked, not visible c) Not linked d) Don't know | **A0, blocking** | CargoWise_Mapping row 5 |
| Q-CW-07 | How are shipments linked to order lines when one order splits, and what happens to them when an accepted change adds or removes a line or a container misses its vessel? | 3.3, 3.4 | a) Native link that follows changes b) Reference field, kept by hand c) Not supported | A0 | CargoWise_Mapping row 7 |
| Q-CW-08 | Which test operation creates an order as a customer would (portal entry, EDI test partner, other)? | A0-1.1 | Name the operation | **A0, blocking** | Acceptance_Matrix A0-1.1 |
| Q-CW-09 | Can portal or Neo permissions separate invoices from shipment data for two contacts of one organization? | E-11, 7 | a) Yes b) Only with configuration: ___ c) No d) Don't know | A0 | Access_Matrix |
| Q-CW-10 | Can the customer search, a document link or a notice ever reveal another organization's order? How is that tested today? | 7 | Describe the test | A0 | Acceptance_Matrix A0-1.6 |
| Q-CW-11 | Which license or entitlement does CargoWise Neo need in this Enterprise, and who confirms it with WiseTech? | 0.5 | a) In place b) To order: ___ c) Not planned | G0 | Decision_Register D03 |
| Q-CW-12 | Can publication to the customer be paused for one scope and resumed, and is the pause logged? | 7, R07 | a) Yes b) Only per organization c) No | G1 | CargoWise_Mapping row 15 |
| Q-CW-13 | Which existing work queue holds exceptions, and can it carry owner, backup, due time and closure? | 6 | Name the queue | A0 | CargoWise_Mapping row 14 |

## 4. Carrier integration owner

| ID | Question | Why (design) | Answers | Blocks | Recorded in |
|---|---|---|---|---|---|
| Q-CI-01 | Which carrier and lane, and which route: native CargoWise, approved EDI or direct provider? | 4.1 | Name them | **A0, blocking** | Carrier_Profile |
| Q-CI-02 | Which interface and version does the carrier serve, and which profile revision? (For DCSA: 2.2.0 or another) | E-07, 4.2 | Name version and revision | **A0, blocking** | Carrier_Profile "Interface and version" |
| Q-CI-03 | Which exact evidence marks a leg booked: a DCSA shipment event `CONF` with `BKG`, an EDI booking confirmation or a native booking? | 4.2 | Name it | **A0, blocking** | Carrier_Profile "Booking evidence" |
| Q-CI-04 | Which event classes and classifiers does the route supply: transport (`ARRI`, `DEPA`), equipment (`LOAD`, `DISC`, `GTOT`), actual, estimated, planned? | 4.2 | List them | A0 | Carrier_Profile, DCSA_Event_Map |
| Q-CI-05 | Does each event carry a stable event ID and the publisher's creation time, and where does it carry the UN/LOCODE: in the transport call, the event location or both? | 4.2, 4.4, 4.5 | a) Both b) ID only c) Neither; UN/LOCODE in: ___ | A0 | Carrier_Profile |
| Q-CI-06 | How are events filtered (booking reference, equipment, transport document), paged and resumed? | 4.6 | Describe | A0 | Carrier_Profile "Poll, cursor and overlap" |
| Q-CI-07 | What is the rate budget, and which polling interval fits it for the pilot scope? | 5.3 | Requests per period; interval | G1 | Carrier_Profile |
| Q-CI-08 | Does the carrier offer push? If so, how are the subscription and the signature verified? | 4.6, A0-2.8 | a) Yes, verified: ___ b) Yes, unverified c) No | A0 | Carrier_Profile "Push verification" |
| Q-CI-09 | Is there a sandbox with fixtures, or only read-only samples? | A0-2.4 | a) Sandbox b) Samples c) Neither | **A0, blocking** | Carrier_Profile |
| Q-CI-10 | Where are the credentials stored, and who rotates them? | 8 | Name the store and owner | A0 | Carrier_Profile "Reference permissions" |
| Q-CI-11 | Which test failure window will A0 use, and which window is proposed for release? | 5.2 | Minutes, both | A0 and G1 | Carrier_Profile "Failure window" |
| Q-CI-12 | When will the carrier publish Track & Trace 3.0.0, and who owns the migration? | 4.2 | Date or "not announced" | G2 | Carrier_Profile "Version migration" |

## 5. Branch operations

| ID | Question | Why (design) | Answers | Blocks | Recorded in |
|---|---|---|---|---|---|
| Q-OP-01 | Who owns the pilot desk at origin and destination, with a deputy for each? | 6 | Names | **G0, blocking** | Decision_Register D01 |
| Q-OP-02 | Who accepts an order against the quote edition, and how is the decision recorded today? | E-04 | Describe | A0 | CargoWise_Mapping row 6 |
| Q-OP-03 | How should a customer change by email be verified before a decision? | 1.4 | Describe | G1 | Exception_Routing |
| Q-OP-04 | What windows apply to loaded and arrived on the chosen lane, and when does the owner tell the customer? | 5.4 | Hours per milestone | G1 | Carrier_Profile "Expected milestone windows" |
| Q-OP-05 | At which two local times can the desk act on a reconciliation? | E-08 | Two times | G1 | Carrier_Profile "Two daily reconciliations" |
| Q-OP-06 | Which source confirms delivery on the chosen lane (destination operations, trucker POD, other), and who releases the POD? | E-10 | Name them | **A0, blocking** | Carrier_Profile "Delivery proof" |
| Q-OP-07 | Which customer would take part in the limited pilot after G1, and who asks them? | G1 | Name | G1 | Decision_Register D04 |
| Q-OP-08 | How are status inquiries counted today on the desk (email, telephone, portal)? | 11, K02 | Describe the source | G1 | Pilot_Scorecard K02 |

## 6. Finance

| ID | Question | Why (design) | Answers | Blocks | Recorded in |
|---|---|---|---|---|---|
| Q-FI-01 | Which state makes an invoice released, and who may set it? | E-11 | Name state and role | **A0, blocking** | CargoWise_Mapping row 12 |
| Q-FI-02 | Is an invoice linked to the order, the shipment or both? | 7 | a) Order b) Shipment c) Both | A0 | CargoWise_Mapping row 12 |
| Q-FI-03 | How is a new invoice version or a credit note released to the customer? | 7 | Describe | G1 | Access_Matrix |
| Q-FI-04 | Which test role can release an invoice in the test Enterprise? | A0-1.7 | Name it | **A0, blocking** | Acceptance_Matrix A0-1.7 |

## 7. IT security and access

| ID | Question | Why (design) | Answers | Blocks | Recorded in |
|---|---|---|---|---|---|
| Q-IT-01 | Who may create the two model organizations and their contacts in the test system? | A0 | Name | **G0, blocking** | Decision_Register D03 |
| Q-IT-02 | Where will A0 evidence with test data be kept, and who may read it? | 8 | Name the workspace | **G0, blocking** | Decision_Register D01 |
| Q-IT-03 | Which records-retention rule applies to receipts and carrier evidence? | 8 | Name the rule | G1 | Technical Design 13 |
| Q-IT-04 | Who signs the integration, recovery and access checks at G1? | 10 | Name | G1 | Decision_Register D08 |

## 8. Pilot owner and leadership

| ID | Question | Why (design) | Answers | Blocks | Recorded in |
|---|---|---|---|---|---|
| Q-PL-01 | Who is the pilot owner, with the authority to pause publication? | R07 | Name | **G0, blocking** | Decision_Register D01 |
| Q-PL-02 | Will Kinward Freight commission Stage 1 from Gandolfi Insight or run A0 with its own team? | Scope and Stages | a) Commission b) Own team c) Later | G0 | Decision_Register D02 |
| Q-PL-03 | What counts as success at G2, and what stops the pilot? | 11 | Charter draft | G1 | Decision_Register D09 |
| Q-PL-04 | Which baseline period is comparable to the pilot period? | 11 | Dates | G1 | Pilot_Scorecard |

## 9. A0 checklist

### 9.1 Before the session (owner, by when)

- [ ] Test Enterprise, branch and permitted operations confirmed (CargoWise administrator, five business days before)
- [ ] Model organizations A and B with a shipping contact each, and a billing contact for A (CargoWise administrator)
- [ ] Model quote Q-MODEL-1044, edition 1 superseded and edition 2 accepted, issued to organization A (branch operations lead)
- [ ] EDI test partner or portal entry ready to create PO-MODEL-4711 (CargoWise administrator)
- [ ] Verified email sender for organization A and an unverified one (IT)
- [ ] Carrier route, interface version, credentials in the secret store and a test or sample confirmation and event (integration owner)
- [ ] Shortened test failure window agreed and written down (integration owner)
- [ ] Model invoice ready in draft; Finance test role available (Finance)
- [ ] Destination role that can record a model delivery and a POD (destination operations)
- [ ] Evidence folder in Kinward Freight's workspace; naming agreed (IT)
- [ ] `CargoWise_Mapping.csv` and `Carrier_Profile.csv` filled as far as known (CargoWise administrator, integration owner)
- [ ] Reference implementation run once by a Kinward Freight developer: `python -m pytest`, `python -m eoh.replay` (Kinward Freight developer)

### 9.2 Session run sheet (half a day, MODEL timing)

| Time | Rows | What happens |
|---|---|---|
| 0:00 to 0:15 | Setup | Confirm environment, roles, evidence folder, clocks in UTC, the test failure window |
| 0:15 to 1:30 | A0-1.1 to A0-1.5 | Create, read back before confirmation, replay by email, accept against edition 2, link S1 and S2 |
| 1:30 to 2:00 | A0-1.6 to A0-1.8 | Org B sees nothing; draft and released invoice; delivery and POD |
| 2:00 to 2:15 | Break | |
| 2:15 to 3:30 | A0-2.1 to A0-2.7 | Profile, binding, confirmation, event, valid empty answer, failure window, overdue milestone |
| 3:30 to 3:45 | A0-2.8 | Push, only if offered |
| 3:45 to 4:00 | Read-out | Run `python -m eoh.acceptance` on the filled matrix; agree the result; name each gap and its repeat test |

### 9.3 Evidence naming

`EO-A0-<case>-<UTC time>-<n>`, for example `EO-A0-A0-1.2-20261215T1600Z-1`. Every PASS row has an evidence reference, an observer and an observation time in UTC. A row observed in a MODEL environment cannot pass.

### 9.4 After the session

Within three business days the dated evidence record, the path recommendation and the list of gaps with their repeat tests go to the pilot owner (Stage 1 deliverable). The pilot owner records the path decision in Decision_Register D07.

## 10. Order of takeover for Kinward Freight's developers

See section 12 of `02_Technical_Design.md`. In short: verify the checksums, run the reference implementation, read the design with the trace open, fill the two mapping files with the administrator, run A0, port only what configuration cannot cover, keep the tests, and replay the model order against the ported system.
