# Every Handoff Has a Home

<!-- kicker: Leadership brief | Kinward Freight -->
<!-- deck: Two facts under the customer's purchase order -->
<!-- aside: 90 seconds | The decision on this page | About 10 minutes for the full brief -->
<!-- links: What your team gets|6; The decision for leadership|11 -->

A customer calls. “Did you get our order?” Before a carrier books it, the shipping contact has no answer on the record. The first truck can leave the yard and the customer may still have to call.

### Show two facts under the customer's purchase order

**Saved** means Kinward Freight opened the order again and verified the details for the right customer. **Picked up** means the assigned partner confirmed the collection at the agreed yard. Both facts appear under the same purchase order.

### Give the desk a record it can point to

The customer can look up each fact. A repeat report adds no second fact in the model. If a report does not match, the desk gets a work item with an owner. CargoWise remains the system of record.

<!-- panel: Decision -->
Authorize one test in Kinward Freight's test company. Name a lead and deputy. The test covers one 40-foot high-cube container and one pickup at the Kaiseraugst yard. The separate Stage 1 offer is USD 9,060.00 if commissioned.
<!-- /panel -->

**The condition.** Kinward Freight must prove that the authorized contact can see the saved order before booking. If every available view fails, stop. See the decision on page 11.

<!-- page -->
# The customer calls for an answer
<!-- kicker: The customer -->
<!-- aside: MODEL | One order through the pickup desk | The scene illustrates the problem -->

John Doe sends the order with his company's purchase order. Before he can plan the loading crew, he needs to know whether Kinward Freight has the details. An email reply that says the message arrived leaves the question open.

The desk can look up the order. But on the next call, about the truck, someone may have to find the partner's update and match it to the same order. The customer asked two questions. The desk had to look in two places.

### Each answer needs a record

A transport receipt says a message arrived. Kinward Freight can say **Saved** after it retrieves the order and verifies that the purchase order and the details match for that customer.

When the assigned pickup partner sends the actual time and place, Kinward Freight can say **Picked up**. The shipping contact should see both answers under the purchase order they sent.

> “Did you get our order?”

The model starts with that call. Kinward Freight will measure the frequency of these inquiries against its own baseline before claiming a reduction.

<!-- page -->
# Put each handoff under one reference
<!-- kicker: The idea -->
<!-- aside: PROPOSAL | Customer purchase order | The visible reference from the first read -->

Start with the purchase order the customer already knows. Keep the same order identity from *Every Order Has a Home*. The verified organization and the order type distinguish one customer's order from another with the same purchase order.

### Keep the promise short

| The contact sees | What Kinward Freight can point to |
|---|---|
| **Saved** | A read from the right customer's view that matched the purchase order and the saved details. |
| **Picked up** | An actual report from the assigned partner for the ordered container, on the agreed leg and at the agreed yard. |

CargoWise holds the order. The data exchange keeps the evidence and the notice for each fact. If two reports describe the same pickup, both remain available for audit under one evidence ID.

### Add the next handoff when it earns a place

A Duisburg terminal event, a vessel event, a Houston terminal release and final delivery each need their own proof. They stay off the pilot card. Finance controls the separate billing view.

<!-- page -->
# Two facts light up the route
<!-- kicker: How it works -->
<!-- aside: MODEL | From the yard to Houston | Filled stamps mark the pilot facts -->

Purchase order **PO-MODEL-8801** stays with the model shipment. Kinward Freight shows **Saved** before the first carrier booking and **Picked up** after the assigned partner's report verifies at the Kaiseraugst yard.

<!-- figure: compact-route -->
| Station | Place | Role | Stamp | Time | Evidence line |
|---|---|---|---|---|---|
| Before 1 | Your purchase order | Kinward Freight | Saved | Jan. 12, 2027, 7:15 a.m. UTC | Read back for your organization |
| 1 | Kaiseraugst yard | The pickup partner | Picked up | Jan. 13, 2027, 6:10 a.m. UTC | Evidence ID EV-32993425AB28 from the assigned pickup partner |
| 2 | Duisburg terminal | Onto the barge | none (light ink) | no time | Route context. A later module, with its own proof |
| 3 | Rotterdam | Onto the vessel | none (light ink) | no time | Route context. A later module, with its own proof |
| 4 | Houston terminal | Off the vessel | none (light ink) | no time | Route context. A later module, with its own proof |
| 5 | Houston consignee | The last mile | none (light ink) | no time | Route context. A later module, with its own proof |

*Figure 1. Filled stamps show the pilot facts. The later stations describe the model route. Source: canon/case.json, route.json and timeline.json.*

A terminal move does not establish delivery. A later module must verify final delivery with its own last-mile evidence.

### One event test, three paths

Kinward Freight can try a native CargoWise message, an agreed API or EDI profile and a portal capture. Each path must describe the same event in the same terms before Kinward Freight can use it for the pilot.

<!-- page -->
# What Kinward Freight can measure
<!-- kicker: Why it pays -->
<!-- aside: OPEN | Kinward Freight's baseline | Agree the window before comparing results -->

Kinward Freight can measure the benefit at the desk and at the customer. The model shows the checks that make the measurements possible.

| What Kinward Freight can gain | The evidence or measurement |
|---|---|
| Fewer calls to find the order | H0-S1 proves early visibility. Count order-status inquiries before and during the trial for comparable orders. |
| A clear pickup answer | H0-S2 uses the same purchase order, actual pickup time, place and evidence ID. |
| Fewer duplicate notices | H0-G07 coalesces all three model paths. IT confirms that the customer channel recognizes the same retry token. |
| Less time hunting for exceptions | H0-G08 through H0-G10 route each rejected pickup report to one owner and deputy. |
| A clean restart | H0-G14 and H0-G15 verify that a retry reuses the fact and its notice token. |
| Scope the change to one leg | CargoWise stays the record. Test the native path first and document the gap before building an adapter. |

G1 is where Kinward Freight agrees the baseline, the time window and the thresholds for the customer trial.

<!-- page -->
# What your team gets
<!-- kicker: The package -->
<!-- aside: OFFLINE | 113 tests | Measured in the reference implementation -->

Open `00_Start_Here.txt` in the ZIP. It points each reader to the first file they need.

| Who | Where to start |
|---|---|
| Sponsor and test lead | `03_H0_Run_Sheet.md` for 2 success checks and 21 guardrails. Record evidence, date and result by path. |
| Desks and account manager | `04_Working_Files/` for routes, channel scope, open decisions and exception routing. Use Part A of the companion prospectus for the invitation. |
| IT and developers | `06_Technical_Package_Ed1.0/00_Start_Here.txt` for design, contracts and the five-minute offline check. |

### Run the reference

From the technical kit, enter `07_Reference_Implementation/` and run the following command with Python 3.10 or later.

```text
python -B -m unittest discover -s tests -t .
```

The kit includes the model fixtures, schemas, SQLite design, tests and the recorded run. `TESTS_RUN.md` records 113 tests, 100% branch coverage and 56 rule mutants caught. The H0 cells stay OPEN until Kinward Freight runs the test.

<!-- page -->
# Give one lead the proof
<!-- kicker: Roles and effort -->
<!-- aside: OPEN | Kinward Freight staff time | Estimate when the view and test company are known -->

The North America operating sponsor names a Customer and Partner Integration Lead and a deputy. The lead owns the customer promise, the channel register, the test and its evidence. The account manager owns the customer invitation.

| Who | Work for the test |
|---|---|
| CargoWise administrator and IT | Name the test company and customer view. Set permissions and confirm the native field map or partner profile. |
| Duisburg export desk | Confirm how the assigned partner, truck leg, container and agreed yard match. Own pickup exceptions. |
| Houston import desk | Confirm the boundary between terminal activity and delivery. Own later-leg exceptions in the model. |
| Finance | Confirm that an invoice can appear only in the billing view after Finance releases it. |
| Lead and deputy | Run the checks, date the evidence and bring the recommendation to the sponsor. |

Stage 1 offers preparation, facilitation and the H0 evidence record for a fixed USD 9,060.00 if commissioned. Kinward Freight's own staff time and test permissions depend on the answers at G0.

<!-- page -->
# Stop a bad fact before it travels
<!-- kicker: What can go wrong -->
<!-- aside: PROPOSAL | Pause publication | The lead uses the agreed fallback channel -->

| Failure | What the pilot does | Owner |
|---|---|---|
| The saved order cannot be seen before booking. | Withhold Picked up. Record H0-S1 for each usable view and stop if all fail. | Sponsor with IT |
| A different organization sees the order. | Scope reads to the verified organization. A wrong read pauses publication. | Lead and IT |
| Two paths report the same pickup. | Keep both observations under one evidence ID. Reuse one notice token. | IT |
| The source, leg, container or place is wrong. | Refuse the pickup fact. Route one work item with a deputy. | Duisburg export desk, lead or IT |
| An update is absent. | A valid empty response keeps the last verified record. An overdue pickup on a healthy feed goes to the desk. | Duisburg export desk |
| The feed repeatedly fails. | At 3 successive failures, the model opens one incident for the feed. Kinward Freight sets the threshold. | IT |
| A terminal record is read as final delivery. | Keep later events off the pilot record. Final delivery requires last-mile evidence. | Houston import desk |

The dispatcher checks for a pause before each notice attempt. A send already started can finish. The outbox can resend the same notice token after a failure. IT and the Integration Lead check that the channel shows one notice per token before a customer trial.

<!-- page -->
# Run the test before inviting a customer
<!-- kicker: From offline to one customer -->
<!-- aside: OPEN | H0 | Model passes are separate from the Kinward Freight result -->

1. **G0.** The sponsor names the lead and deputy and authorizes the scope. IT names the test company and identifies the customer view.
2. **H0.** Observe the saved order before booking and one verified pickup on every usable path. Record PASS, FAIL or OPEN by case and path.
3. **G1.** If the early view and a usable pickup path pass, close the trial blockers and ask for separate approval for one customer. A guardrail failure blocks G1 until a repeat passes.
4. **One customer trial.** Use one order, one container and one named shipping contact. Agree the dates and compare results to Kinward Freight's baseline.
5. **G2.** The sponsor reviews the dated results and decides whether to add a handoff.

### What would justify the next handoff

Kinward Freight adds the next handoff only when the trial shows every in-scope order saved for the right organization before booking, every physical pickup either verified or held as one owned exception inside the agreed window, no second notice for one fact, no read across organizations and a shipping contact who used the record. Each measure is compared with Kinward Freight's own baseline.

The next candidate is the Duisburg terminal handoff. It has its own evidence test.

<!-- page -->
# Clear the questions that can stop H0
<!-- kicker: Kinward Freight's open decisions -->
<!-- aside: OPEN | 15 decisions | Full register in the technical kit -->

| At G0 or H0 | Evidence to record | Owner |
|---|---|---|
| **OP-01. Order view before booking.** | A matching readback through the authorized shipping view before any booking. | CargoWise administrator with IT. Sponsor decides. |
| **OP-09 and OP-10. Test company, lead and deputy.** | G0 authorization, named people and named test company. | Sponsor and CargoWise administrator |
| **OP-03 and OP-04. Native map and partner profile.** | A field map or partner profile and a separate result by path. | CargoWise integration team, lead and IT |
| **OP-05 and OP-15. Equipment, place and clock.** | The agreed facility mapping and a time with an explicit zone. | CargoWise administrator, Duisburg export desk, lead and IT |

The purchase order alone is enough for the customer display while Kinward Freight's own number remains open. Any test write requires IT to name the exact permitted operation.

Before G1, agree the publication store, channel deduplication, branch hours, exception windows and trial stop procedure. The checklist names the owner and the proof for every item.

<!-- page -->
# The decision for leadership
<!-- kicker: One decision -->
<!-- aside: PROPOSAL | Stage 1 | Prove the first handoff -->

<!-- panel: Approve one bounded H0 test -->
Name the Customer and Partner Integration Lead and deputy. Authorize H0 in Kinward Freight's test company for one 40-foot high-cube container and the truck leg from the Kaiseraugst yard. The model uses two organizations to check that each sees only its own order.
<!-- /panel -->

### OP-01. Can the customer see the order before booking?

The CargoWise administrator and IT check the existing customer view or CargoWise Neo. The sponsor records the decision at G0. At H0-S1, record what the authorized shipping contact could see, when and under which purchase order.

| What H0 shows | What Kinward Freight does next |
|---|---|
| Every usable customer view fails H0-S1. | Stop. There is no prebooking receipt to offer. |
| H0-S1 and H0-S2 pass on a usable path and the guardrails pass. | Prepare one customer trial for separate approval at G1. |
| A specific path or guardrail fails. | Record the gap and owner. Any proposed change must pass the same test before G1. |

The test stays in the authorized test company. A live trial needs separate permission. Stage 1 is a fixed USD 9,060.00 if commissioned under the Gandolfi Insight offer. Kinward Freight's staff time stays OPEN.

*Gandolfi Insight*

<!-- page -->
# Sources and terms
<!-- kicker: Reference -->
<!-- aside: SOURCED | 5 public facts | Checked Dec. 1, 2026 -->

**F01 · CargoWise describes Neo as a web portal for customer access to order and shipment information.** Checked Dec. 1, 2026. [CargoWise Neo](https://www.cargowise.com/solutions/cargowise-neo/)

**F02 · DEDUI identifies Duisburg, Germany.** Checked Dec. 1, 2026. [UNECE UN/LOCODE 2025-1, Germany](https://unlocode.unece.org/publications/)

**F03 · NLRTM identifies Rotterdam, Netherlands.** Checked Dec. 1, 2026. [UNECE UN/LOCODE 2025-1, Netherlands](https://unlocode.unece.org/publications/)

**F04 · USHOU identifies Houston, Texas.** Checked Dec. 1, 2026. [UNECE UN/LOCODE 2025-1, United States](https://unlocode.unece.org/publications/)

**F05 · The container check digit validates the recorded prefix and serial number.** Checked Dec. 1, 2026. [Bureau International des Containers, check digit calculator](https://www.bic-code.org/check-digit-calculator/)

### Where the other numbers come from

| Mark | Source |
|---|---|
| MODEL | `canon/case.json`, `route.json` and `timeline.json` for the container, route, times and evidence. `cases.json` and `open_points.json` for the case and decision counts. Dated Dec. 1, 2026 for this edition. |
| OFFLINE | `TESTS_RUN.md` for tests, branch coverage and rule mutants. The file records the run date and interpreters. |
| STATED | Approved commercial inputs of the Gandolfi Insight offer, Nov. 30, 2026 for the Stage 1 fee. |
| OPEN | Kinward Freight supplies native fields, entitlements, facility mapping, time windows and the operating baseline. |

**Readback** means opening the stored order through the customer's authorized view and matching the order details. **Evidence ID** identifies one physical event. **H0** is the first test in Kinward Freight's test company. **G1** is the separate decision to start one customer trial.
