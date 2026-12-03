# Who Decides Next? Open Questions and Week-Zero Checklist

Gandolfi Insight. Ed1.0, Dec. 1, 2026. W0 stands for week zero, the demonstrations that run before the pilot opens.

## Open questions

Every open point has an owner and a date. A point is **blocking** when the pilot cannot start, or a test cannot run, until it is settled; the column "Blocks" names what waits.

{.small cols 7,45,20,13,15}
| ID | Open point | Owner | By | Blocks |
|---|---|---|---|---|
| O-01 | Today's desk practice in Houston: roles, deputies, queue and absence cover | Branch sponsor | Kickoff | Baseline |
| O-02 | Houston's willingness, capacity and systems to host the pilot | Branch sponsor | Decision meeting | Start |
| O-03 | CargoWise edition, rights, templates, event mappings and portal publication at Kinward Freight | CargoWise administrator | Week zero | Configuration |
| O-04 | Legal entities and CargoWise Enterprises at both ends of the lane | CargoWise administrator with IT | Week zero | Lane scope |
| O-05 | Finance definitions: cohort, source, denominator, base period, billing-ready | Finance reviewer | Before kickoff | Any savings claim |
| O-06 | Numeric authority limits and deputies for the local annex | Branch sponsor with Finance and Pricing | Kickoff | Deputy authority |
| O-07 | HOU-01 holiday calendar (open point O12 in the message blueprint) | Branch sponsor | Kickoff | Clock accuracy on holidays |
| O-08 | Approval of the shared mailbox, sender identity and membership | Microsoft 365 administrator | Week zero | Customer updates from the desk |
| O-09 | Approved anonymized replays for validation | Branch sponsor with Records | Week zero | Validation beyond MODEL |
| O-10 | Local HR consultation for any later substantive job change | HR business partner | Before any change | Retitling, after the pilot |
| O-11 | Capacity estimate and any backfill request | Branch sponsor | Before the pilot opens | Start |
| O-12 | Customs broker route and authorization for the pilot entries | Trade compliance | Week zero | Regulated release steps T33 and T35 in a Kinward Freight replay |

Blocking before the pilot opens: O-02 (start), O-05 (any savings claim), O-06 (deputy authority), O-11 (start). Blocking for a test: O-03, O-04, O-08, O-09, O-12 (week zero). Not blocking the pilot: O-01 (measured in the baseline), O-07 (holidays count as business days until named), O-10 (after the pilot).

## Week-zero checklist

For each demonstration record: the CargoWise edition and environment observed, who demonstrated, the positive and negative cases, the evidence ID, the result (PASS, FAIL or OPEN) and the fallback if it failed.

| Done | ID | Question | Result | Evidence ID | Fallback agreed |
|---|---|---|---|---|---|
| [ ] | W0-01 | Which template applies? | | | |
| [ ] | W0-02 | Does the issued quote survive conversion? | | | |
| [ ] | W0-03 | Can a second channel create or advance the wrong order? | | | |
| [ ] | W0-04 | Can a cartage event complete or publish pickup directly? | | | |
| [ ] | W0-05 | Can a deputy accept and work the handover? | | | |
| [ ] | W0-06 | Can POD complete a different milestone or be exposed early? | | | |
| [ ] | W0-07 | Can the right role release the right invoice event? | | | |
| [ ] | W0-08 | Does the lane cross legal entities or CargoWise Enterprises? | | | |
| [ ] | W0-09 | Can staff see a trigger failure and recover? | | | |

The full proof and fallback for each demonstration:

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

## Diagnostic samples for week zero

- 10 recent exception threads: how many Kinward Freight roles communicated the same fact to the customer.
- 20 recent handovers: acceptance delays and duplicate handling.
- Five recent approval decisions: which waits came from an unavailable authority.

These samples are proposals; the branch sponsor approves what may be reviewed.
