# Who Decides Next? Pilot and Acceptance

Gandolfi Insight. Ed1.0, Dec. 1, 2026. The leadership version of this material is 03_Pilot_Run_Sheet in the package root; this file is the developer's view: what each case proves and which tests prove it in the model.

## The pilot in one paragraph

Ninety days on the Houston Ocean Import desk (HOU-01) and one Europe to Houston FCL lane with its origin export desk (ORG-01). Week zero settles what Kinward Freight's CargoWise does; weeks 1 and 2 measure the desk as it is; the standard then runs in shadow mode beside the current practice, first on model data, then on approved anonymized replays. Any live or customer-visible step needs its own authorization. At Day 90 the executive sponsor chooses to expand, redesign or stop.

## Acceptance cases

{.small cols 20,46,18,10,6}
| Case | What must happen | Reviewer | Week zero | Tests |
|---|---|---|---|---|
| **R01** Conflicting submissions stay one order | One order candidate holds both receipts. The trade-term conflict blocks acceptance and booking until the customer confirms in writing and any required approval is recorded. | Order Acceptance Holder with the Account Owner | W0-02, W0-03 | 6 |
| **R02** A wrong pickup never becomes a customer fact | The report stays unverified and out of the customer view. One owned exception opens with assignee, deputy and a due time before the cut-off. The next update states the last verified fact. | Origin Shipment Owner with the Houston Desk Lead | W0-04 | 5 |
| **R02b** A dead feed is an IT incident | A failing feed opens one IT incident that names every affected shipment. A quiet but healthy feed leaves an overdue milestone with Operations. The customer status stays at the last verified fact. | IT integration owner with the Houston Desk Lead | W0-04, W0-09 | 3 |
| **R03** An absence leaves nothing unowned | Every critical item has an owner inside the window: a successful transfer, a time-out to the named interim owner and a deputy who escalates a decision above his limit. | Branch sponsor with the Desk Lead | W0-05 | 6 |
| **R04** Finance releases each invoice event | Finance releases each invoice event only after its own prerequisites. An operations user, an unauthorized actor and an unintended recipient are refused. Billing-ready creates a task, not an invoice. | Finance reviewer | W0-07 | 6 |
| **R05** One customer voice | Only the current Shipment Owner sends the operational update, and it matches the job, the action and the next update time. A second draft on the same fact goes to review. A retry creates no second customer fact. | Account Owner with the Desk Lead | W0-04, W0-09 | 6 |

## Each case and its tests

Every case points to the tests that prove it in the reference implementation. `test_trace_links_resolve` fails if a link breaks; `TESTS_RUN.md` records the outcome of each test.

{.small cols 8,92}
| Case | Tests that prove it in the reference implementation |
|---|---|
| R01 | `test_R01_conflict_opens_on_material_field`, `test_R01_open_conflict_blocks_acceptance`, `test_R01_confirmation_resolves_and_acceptance_follows`, `test_R01_edi_cannot_accept`, `test_R01_booking_waits_for_acceptance`, `test_R01_replay_outcomes` |
| R02 | `test_R02_wrong_pickup_is_quarantined`, `test_R02_one_exception_with_due_before_cutoff`, `test_R02_customer_view_keeps_last_verified_fact`, `test_R02_corrected_cmr_verifies_and_closes`, `test_R02_replay_outcomes` |
| R02b | `test_R02b_dead_feed_routes_to_it`, `test_R02b_quiet_healthy_feed_stays_with_operations`, `test_R02b_one_incident_names_all_shipments` |
| R03 | `test_R03_absence_moves_files_to_interim_owner`, `test_R03_deputy_accepts_inside_window`, `test_R03_window_timeout_names_interim_owner`, `test_R03_deputy_escalates_above_own_limit`, `test_R03_deputy_does_not_inherit_primary_limit`, `test_R03_replay_outcomes` |
| R04 | `test_R04_destination_event_waits_for_delivery_and_pod`, `test_R04_ready_creates_task_not_invoice`, `test_R04_operator_cannot_release`, `test_R04_wrong_recipient_refused`, `test_R04_release_is_once`, `test_R04_replay_outcomes` |
| R05 | `test_R05_only_owner_may_speak`, `test_R05_second_draft_goes_to_review`, `test_R05_retry_creates_no_second_fact`, `test_R05_unverified_fact_blocked`, `test_R05_commercial_content_blocked`, `test_R05_replay_outcomes` |

## The model shipment, step by step

`python -m who_decides replay` (run from `07_Reference_Implementation/src`) prints these 42 steps. `tests/test_scenario.py` holds one test per step, generated from `canon/timeline.json`. Times are shown on the desk where the step happens.

{.small cols 6,18,15,49,12}
| Step | Desk time | Who | What happens | Outcome |
|---|---|---|---|---|
| T01 | Jan. 6, 2027, 10:15 a.m. CST | Houston pricing specialist | Pricing drafts version 2 from the default rate family. The peak season surcharge is missing, so the draft cannot be issued. | BLOCKED |
| T02 | Jan. 7, 2027, 9:05 a.m. CST | Houston pricing specialist | Pricing adds the surcharge with its source and files version 3 with the internal calculation as a price exception. | PREPARED |
| T03 | Jan. 7, 2027, 9:40 a.m. CST | Houston pricing approver | An independent Pricing Approver approves the exception, reads back the filed version and issues it. | ALLOWED |
| T04 | Jan. 11, 2027, 9:12 a.m. CET | Northline Components | Northline's buyer emails: proceed on Q-1844 v3, PO NL-44821, FCA Venlo. | CANDIDATE_OPENED |
| T05 | Jan. 11, 2027, 11:40 a.m. CET | Northline Components | Northline's system sends an EDI order with the same PO and DAP terms. It links to the same candidate and opens a conflict. | CONFLICT |
| T06 | Jan. 11, 2027, 8:05 a.m. CST | Houston order intake specialist | Intake verifies the account and both references and routes the conflict to the accepting desk. The account manager is told because the trade term is commercial. | ALLOWED |
| T07 | Jan. 11, 2027, 8:20 a.m. CST | Houston order intake specialist | Intake sends one receipt notice. | SENT |
| T08 | Jan. 11, 2027, 8:30 a.m. CST | Houston desk lead | An attempt to accept while the conflict is open is refused. | DENIED |
| T09 | Jan. 12, 2027, 8:30 a.m. CST | Northline Components | Northline confirms FCA in writing, as quoted. | RESOLVED |
| T10 | Jan. 12, 2027, 9:05 a.m. CST | Houston desk lead | The Order Acceptance Holder accepts the order against Q-1844 v3. | ALLOWED |
| T11 | Jan. 12, 2027, 9:30 a.m. CST | Houston desk lead | The shipment opens with three legs. The origin export specialist is Shipment Owner until Houston accepts the file. | OPENED |
| T12 | Jan. 13, 2027, 10:20 a.m. CET | Origin export specialist | The carrier confirms the booking for the ocean leg. Only now is the shipment booked. | ALLOWED |
| T13 | Jan. 14, 2027, 2:10 p.m. CET | Venmaas Haulage | The trucker reports a Venlo pickup at 2:10 p.m. The release and container belong to another movement. The event is held and one exception opens for the Shipment Owner. | QUARANTINED |
| T14 | Jan. 14, 2027, 3:05 p.m. CET | Origin export specialist | The Shipment Owner books a recovery truck for 6 a.m. Friday at USD 180, inside the USD 250 limit. | ALLOWED |
| T15 | Jan. 14, 2027, 3:20 p.m. CET | Origin export specialist | The Shipment Owner sends the one operational update. | SENT |
| T16 | Jan. 15, 2027, 6:40 a.m. CET | Venmaas Haulage | The corrected CMR matches the container, leg 1, Venlo and the actual time. Pickup is verified and the exception closes. | VERIFIED |
| T17 | Jan. 15, 2027, 10:15 a.m. CET | Terminal | The container gates in at Antwerp before the noon cut-off. | VERIFIED |
| T18 | Jan. 16, 2027, 9 p.m. CET | Ashbar Wake Ocean | The carrier reports the departure from Antwerp. | VERIFIED |
| T19 | Jan. 18, 2027, 1 p.m. CET | Origin export specialist | Export sends the file to Houston with a complete checklist. Houston is closed, so the window runs to 10 a.m. Houston time. | SENT |
| T20 | Jan. 18, 2027, 8:50 a.m. CST | Northline's usual import specialist | Northline's usual import specialist accepts the checklist inside the window and becomes Shipment Owner. John Doe is her deputy. | ACCEPTED |
| T21 | Jan. 18, 2027, 10:30 a.m. CST | Houston billing specialist | The freight event is billing-ready: departure verified, charges inside the accepted scope, accruals matched. Finance gets a task, not an invoice. | READY |
| T22 | Jan. 19, 2027, 11 a.m. CST | Houston finance approver | Finance releases the freight invoice for USD 4,405 to the authorized billing contact. | RELEASED |
| T23 | Feb. 1, 2027, 7:30 a.m. CST | Northline's usual import specialist | Northline's usual specialist calls in sick at 7:30 a.m. | NOTED |
| T24 | Feb. 1, 2027, 8:05 a.m. CST | Houston duty lead | The Duty Lead marks her unavailable. The open file and its critical task move to the Duty Lead as interim owner. | INTERIM |
| T25 | Feb. 1, 2027, 8:10 a.m. CST | Houston duty lead | The Duty Lead assigns John Doe from the roster. His acceptance window runs to 10:10 a.m. | ALLOWED |
| T26 | Feb. 1, 2027, 8:20 a.m. CST | Houston duty lead | Northline calls. The Duty Lead answers from the record. | ANSWERED |
| T27 | Feb. 1, 2027, 8:35 a.m. CST | John Doe | John Doe accepts the checklist and becomes Shipment Owner. | ACCEPTED |
| T28 | Feb. 1, 2027, 8:55 a.m. CST | John Doe | He books Wednesday's 9 a.m. delivery before the trucker's 10 a.m. cut-off. | DONE |
| T29 | Feb. 1, 2027, 9 a.m. CST | John Doe | He approves and sends the one customer update. | SENT |
| T30 | Feb. 1, 2027, 9:40 a.m. CST | John Doe | Northline asks for a Tuesday-night delivery at a USD 480 premium. That is above his USD 250 limit and the customer would pay, so he escalates to the account manager. | ESCALATED |
| T31 | Feb. 2, 2027, 5:10 a.m. CST | Ashbar Wake Ocean | The carrier reports the arrival in Houston. | VERIFIED |
| T32 | Feb. 2, 2027, 9:30 a.m. CST | Terminal | The terminal reports the container discharged. | VERIFIED |
| T33 | Feb. 2, 2027, 10:15 a.m. CST | Houston customs and trade compliance specialist | The authorized customs route records a documentation hold. The deputy does not talk the box off the terminal. | ALLOWED |
| T34 | Feb. 2, 2027, 11 a.m. CST | John Doe | One update on the hold. | SENT |
| T35 | Feb. 2, 2027, 3:10 p.m. CST | Houston customs and trade compliance specialist | The authorized route records the release after a corrected commercial invoice. | ALLOWED |
| T36 | Feb. 2, 2027, 4 p.m. CST | John Doe | One update on the release. | SENT |
| T37 | Feb. 3, 2027, 9:52 a.m. CST | Fenlug Cartage | The trucker's delivery confirmation matches the container, leg 3, the distribution center and the time. | VERIFIED |
| T38 | Feb. 3, 2027, 2:10 p.m. CST | Fenlug Cartage | The signed POD arrives as a document. Received is not yet verified. | RECEIVED |
| T39 | Feb. 3, 2027, 3 p.m. CST | John Doe | John Doe checks the POD against the delivery event. | VERIFIED |
| T40 | Feb. 3, 2027, 3:05 p.m. CST | John Doe | He releases the POD to the customer view. | ALLOWED |
| T41 | Feb. 3, 2027, 3:30 p.m. CST | Houston billing specialist | The destination event is billing-ready: delivery and POD verified, charges inside scope, the trucker's invoice matched to its accrual. | READY |
| T42 | Feb. 4, 2027, 10 a.m. CST | Houston finance approver | Finance releases the destination invoice for USD 1,215. | RELEASED |

## Week-zero demonstrations

{.small cols 7,18,35,26,14}
| ID | Question for the administrator | Proof | Fallback | Owner |
|---|---|---|---|---|
| W0-01 | Which template applies? | Show the selected template on the pilot FCL case and non-selection on a nearby out-of-scope case. | Resolve overlapping templates before live deployment. | CargoWise administrator |
| W0-02 | Does the issued quote survive conversion? | Read back the exact issued quote and calculation after order and shipment creation. | Prove an approved linked record, or hold firm quote automation. | CargoWise administrator with Pricing |
| W0-03 | Can a second channel create or advance the wrong order? | Replay conflicting email and EDI. Both sources kept, conflict flagged, booking waits for accepted scope. | A staffed checkpoint with its limits recorded. Early visibility only if the authorized customer can read back the saved order. | Integration owner with the Order Acceptance Holder |
| W0-04 | Can a cartage event complete or publish pickup directly? | Inject a wrong leg or container and an out-of-order event. Portal and actual stay at the last verified state; the exception goes to Operations. Test a quiet healthy feed and a dead feed separately. | Pickup milestone completed by a person only, unpublished. | CargoWise administrator with the integration owner |
| W0-05 | Can a deputy accept and work the handover? | Group routing, named reassignment, read-back of acceptance, permitted actions and a refusal outside delegation. | Manual roster control by the Duty Lead, documented. | Desk Lead with the CargoWise administrator |
| W0-06 | Can POD complete a different milestone or be exposed early? | Upload the expected eDoc type and near misses. Delivery, POD receipt, verification and external release stay independent. | POD milestone completed by a person; publication off. | CargoWise administrator |
| W0-07 | Can the right role release the right invoice event? | A Finance user and an Operations user. Readiness prerequisite, scoped recipient and release audit for each model invoice event. A readiness trigger may create a billing task only. | Finance releases by checklist; the trigger stays off. | Finance reviewer with the CargoWise administrator |
| W0-08 | Does the lane cross legal entities or CargoWise Enterprises? | Records and permissions at both ends. If systems differ, a controlled read-back and an acknowledged handover across the boundary. | Re-scope or pause if one workable proof cannot be run. | CargoWise administrator with IT |
| W0-09 | Can staff see a trigger failure and recover? | The diagnostic, the alert and the affected jobs. Rollback to the approved prior configuration and reconciliation of jobs already changed. | Pause the trigger; reverse outward effects through the authorized process. | CargoWise administrator with IT |

## Day 90

{.small cols 16,84}
| Day 90 choice | Evidence to bring to the sponsor |
|---|---|
| **Expand** | All critical controls passed. No unowned critical item past the window, no unauthorized release, no false customer milestone and no improper access in scope. First-pass handover improves, billing first pass holds or improves, and the deputies can explain their limits. |
| **Redesign** | Review burden outweighs the benefit, deputy authority is unclear, or the handover rule fails outside the service window. |
| **Pause or stop** | Coverage, access, publication integrity or the agreed billing rules fail. |

The pilot never claims total margin movement, a touchless rate as success, customer retention turned into dollars or a group return built by multiplying one lane by every station.
