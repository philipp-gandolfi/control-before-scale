# BK02 · Starter content

Kinward Freight Control Tower · Build Kit v4 · Gandolfi Insight · Nov. 26, 2026
Part 2 of 11. Load it after Part 1 and **before** any flow in Part 4 is switched on. A flow that is on would post once for every question in the starter FAQ.

## 1. What gets loaded

| List | Rows | Source |
|---|---:|---|
| Branches | 2 | HOU-01 Houston, and ALL for company roles. *Assumption: pilot branch HOU-01 (Tor A)* |
| Roles | 12 | The twelve roles of the Landscape Map, with the words of the approved prototype |
| ReasonCodes | 20 | Reason codes v1, Blueprint §4.3 |
| Milestones | 6 | The six gates and the program targets from the project basis. Day 60 and Day 90 are guides |
| Tasks | 72 | Six per role from CT03, with the Blueprint corrections. 50 need evidence. By responsible role: CEO 6, CTL 6, BM 6, RATES 6, CHAMP 6, CW 6, IT 18, OPS 12, FIN 6 |
| Questions and Answers | 27 each | The starter FAQ: CT03's 25 in the approved wording, plus two from the prototype (BK-12) |
| RoleHolders | 0 | Real people. The Branch Manager names the crew (task "Name the branch crew"); the template lists the rows |

The task texts, due days and evidence rules are proposals for the Control Tower Lead to confirm before Day 0 (CT03). Tasks for Customers, Carriers and the AI Intake Agent carry that prefix and sit with their custodian role: Customers with Operators, Carriers and AI Intake with IT & Integration.

Every starter task is booked by the person who runs the load, normally the Control Tower Lead. The desk shows the asking role, not that person.

The CSV files beside this part hold the same rows: `BK02_seed_Branches.csv`, `BK02_seed_Roles.csv`, `BK02_seed_ReasonCodes.csv`, `BK02_seed_Milestones.csv`, `BK02_seed_Tasks.csv`, `BK02_seed_FAQ.csv` and `BK02_seed_RoleHolders_template.csv`. Do not paste them into the lists by hand: the lookup and person columns do not paste reliably.

**Two ways to load.** The setup script in Part 9 reads these CSV files and loads every row in the same run that builds the lists, including the role holders if their file is filled in. That is the fast road. The Starter Load app below does the same from inside Power Apps and is the road if the script cannot run, for example because the app registration it needs is not allowed. Use one of them, not both. Either adds only missing rows, so neither loads a row twice.

## 2. The Starter Load app

The fallback. A throwaway canvas app. Build it, run it once, delete it.

1. make.powerapps.com, the environment from BK01 §1, Create, Blank canvas app, name `Control Tower Starter Load`, tablet format.
2. Add data: SharePoint, the Control Tower site, lists Branches, Roles, ReasonCodes, Milestones, Tasks, Questions, Answers.
3. Select App, property **Formulas**, and paste section 3.
4. Add six buttons, a label and nothing else. Paste the OnSelect formulas from section 4. Set each button's DisplayMode to `If(varBusy, DisplayMode.Disabled, DisplayMode.Edit)`, so a second tap waits for the first.
5. Before button 5: in the Branches list, set GoLive on HOU-01 to Day 0, with the time 6:00 AM.
6. Play the app. Press the buttons in order, 1 to 6. Each button adds only the rows that are missing, then checks that every seed row is in the list exactly once, and reports success only then. If one reports rows that are not right, tap it again: it adds what is missing. A row that is there twice is named; delete one copy in the list, then tap again. Button 5 first reads HOU-01 and the roles; if either read fails, or a role is missing, it writes nothing and says why.

**Scope.** The Starter Load app recognises a starter row by its key: BranchCode, RoleCode or Code, a task's title in HOU-01, a FAQ question in ALL. One IT person runs it once, before anyone works in the lists, with the seed files unchanged. A row renamed in use is no longer recognised as a starter row, so the app is never run after go-live; later branches come through the setup in Part 9.
7. Check the counts (section 5), then delete the app.

The person who presses the buttons becomes RequestedBy, AskedBy and AnsweredBy on the starter rows. Run it as the Control Tower Lead.

## 3. App.Formulas

```powerfx
LoaderEmail = Lower(User().Email);

LoaderPerson = {Claims: "i:0#.f|membership|" & LoaderEmail, DisplayName: User().FullName, Email: LoaderEmail, Department: "", JobTitle: "", Picture: ""};

seedBranches = Table(
    {BranchCode: "ALL", Title: "Kinward Freight", City: "", Country: "United States", Wave: "Pilot", Gate: "Booked", Active: false},
    {BranchCode: "HOU-01", Title: "Houston", City: "Houston", Country: "United States", Wave: "Pilot", Gate: "Booked", Active: true}
);

seedRoles = Table(
    {Code: "CEO", Title: "CEO", Short: "CEO", Holder: "CEO", Mission: "Owns the number. Clears the road.", Custodian: "", Layer: "Steering", Digital: false, External: false, Rank: 10},
    {Code: "CTL", Title: "Control Tower Lead", Short: "Control Tower", Holder: "Control Tower Lead", Mission: "Runs the change like a shipment.", Custodian: "", Layer: "Steering", Digital: false, External: false, Rank: 20},
    {Code: "BM", Title: "Branch Manager", Short: "Branch Manager", Holder: "Branch Manager", Mission: "Owns the branch's touchless rate.", Custodian: "", Layer: "Branch", Digital: false, External: false, Rank: 30},
    {Code: "RATES", Title: "Rates & Master Data", Short: "Rates", Holder: "Rates & Master Data", Mission: "The only one who creates a rate or a customer record.", Custodian: "", Layer: "Branch", Digital: false, External: false, Rank: 40},
    {Code: "CHAMP", Title: "Champions", Short: "Champions", Holder: "Champion", Mission: "First to try, first to teach.", Custodian: "", Layer: "Branch", Digital: false, External: false, Rank: 50},
    {Code: "CW", Title: "CargoWise Specialist", Short: "CargoWise", Holder: "CargoWise Specialist", Mission: "Turns the biggest reasons for manual work into rules.", Custodian: "", Layer: "Build", Digital: false, External: false, Rank: 60},
    {Code: "IT", Title: "IT & Integration", Short: "IT", Holder: "IT & Integration", Mission: "Keeps every lane to customers and carriers open and secure.", Custodian: "", Layer: "Build", Digital: false, External: false, Rank: 70},
    {Code: "AI", Title: "AI Intake Agent", Short: "AI Intake", Holder: "AI Intake Agent", Mission: "Reads what comes in. Hands a human only what needs one.", Custodian: "IT", Layer: "Operations", Digital: true, External: false, Rank: 80},
    {Code: "OPS", Title: "Operators", Short: "Operators", Holder: "Operator", Mission: "Work only what is stuck. Type nothing twice.", Custodian: "", Layer: "Operations", Digital: false, External: false, Rank: 90},
    {Code: "FIN", Title: "Finance & Billing", Short: "Finance", Holder: "Finance & Billing", Mission: "Invoices when the status says so. Matches costs automatically.", Custodian: "", Layer: "Operations", Digital: false, External: false, Rank: 100},
    {Code: "CUST", Title: "Customers", Short: "Customers", Holder: "Customers", Mission: "They keep ordering the way they like. Kinward Freight stops retyping.", Custodian: "OPS", Layer: "Outside", Digital: false, External: true, Rank: 110},
    {Code: "CARR", Title: "Carriers", Short: "Carriers", Holder: "Carriers", Mission: "Rates, schedules and status arrive by wire wherever they can.", Custodian: "IT", Layer: "Outside", Digital: false, External: true, Rank: 120}
);

seedReasons = Table(
    {Code: "IN01", Title: "Required order data missing", Step: "Order intake", Owner: "OPS", Rank: 10},
    {Code: "IN02", Title: "Document unreadable", Step: "Order intake", Owner: "OPS", Rank: 20},
    {Code: "IN03", Title: "Extraction uncertain", Step: "Order intake", Owner: "IT", Rank: 30},
    {Code: "IN04", Title: "Intake mapping missing", Step: "Order intake", Owner: "IT", Rank: 40},
    {Code: "IN05", Title: "Possible duplicate order", Step: "Order intake", Owner: "IT", Rank: 50},
    {Code: "MD01", Title: "Master record missing", Step: "Order intake", Owner: "RATES", Rank: 60},
    {Code: "MD02", Title: "Master record conflict", Step: "Order intake", Owner: "RATES", Rank: 70},
    {Code: "RT01", Title: "Rate missing or expired", Step: "Rate", Owner: "RATES", Rank: 80},
    {Code: "RT02", Title: "Rate terms incomplete", Step: "Rate", Owner: "RATES", Rank: 90},
    {Code: "RT03", Title: "Rate amendment conflict", Step: "Rate", Owner: "RATES", Rank: 100},
    {Code: "BK01", Title: "Booking needs a person", Step: "Carrier booking", Owner: "OPS", Rank: 110},
    {Code: "DC01", Title: "Document data conflict", Step: "Documents", Owner: "OPS", Rank: 120},
    {Code: "ST01", Title: "Status missing or late", Step: "Status", Owner: "IT", Rank: 130},
    {Code: "CU01", Title: "Customs review required", Step: "Customs data", Owner: "OPS", Rank: 140},
    {Code: "BL01", Title: "Invoice validation failed", Step: "Invoice", Owner: "FIN", Rank: 150},
    {Code: "BL02", Title: "Cost outside tolerance", Step: "Cost match", Owner: "FIN", Rank: 160},
    {Code: "SY01", Title: "Connection unavailable", Step: "Any step", Owner: "IT", Rank: 170},
    {Code: "WF01", Title: "Workflow rule gap", Step: "Any step", Owner: "CW", Rank: 180},
    {Code: "EX01", Title: "Approved special handling", Step: "Any step", Owner: "BM", Rank: 190},
    {Code: "OT01", Title: "Other reason", Step: "Any step", Owner: "CTL", Rank: 200}
);

seedMilestones = Table(
    {Title: "Booked", Code: "BOOKED", GateDay: 0, Total: "", GC: "", Note: ""},
    {Title: "Picked up", Code: "PICKEDUP", GateDay: 20, Total: "", GC: "", Note: "Baseline"},
    {Title: "In Transit", Code: "INTRANSIT", GateDay: 60, Total: "40%", GC: "55%", Note: "Guide"},
    {Title: "Arrived", Code: "ARRIVED", GateDay: 90, Total: "55%", GC: "72%", Note: "Guide"},
    {Title: "Delivered", Code: "DELIVERED", GateDay: 120, Total: "68%", GC: "84%", Note: ""},
    {Title: "Proof of Delivery", Code: "POD", GateDay: 365, Total: "95%", GC: "", Note: "Standard products"}
);

seedTasks = Table(
    {Owner: "CEO", Title: "Book the pilot", Notes: "Name the pilot branch and give the Control Tower Lead a full-time mandate.", Milestone: "BOOKED", DueDay: 0, ProofRequired: true, ProofHint: "Signed mandate and role assignment", AskedBy: "CTL"},
    {Owner: "CEO", Title: "State the promise", Notes: "Explain the targets and how people move from routine work to exceptions.", Milestone: "BOOKED", DueDay: 0, ProofRequired: true, ProofHint: "Approved staff message", AskedBy: "CTL"},
    {Owner: "CEO", Title: "Accept the starting number", Notes: "Review the baseline, scope and measurement rules before judging progress.", Milestone: "PICKEDUP", DueDay: 20, ProofRequired: true, ProofHint: "Recorded acceptance or correction request", AskedBy: "CTL"},
    {Owner: "CEO", Title: "Clear the next roadblock", Notes: "Review the Day 60 gate and decide escalated issues within 48 hours.", Milestone: "INTRANSIT", DueDay: 60, ProofRequired: false, ProofHint: "Decision log with owner and deadline", AskedBy: "CTL"},
    {Owner: "CEO", Title: "Check the arrival evidence", Notes: "Review the two sprint results and the remaining gap to the targets.", Milestone: "ARRIVED", DueDay: 90, ProofRequired: true, ProofHint: "Gate decision and any recovery instruction", AskedBy: "CTL"},
    {Owner: "CEO", Title: "Release or hold the next wave", Notes: "Decide Go or No-Go against the 68% total and 84% general cargo targets and the quality checks.", Milestone: "DELIVERED", DueDay: 120, ProofRequired: true, ProofHint: "Signed decision, scope and conditions", AskedBy: "CTL"},
    {Owner: "CTL", Title: "File the route", Notes: "Publish gate dates, named role holders and the escalation route.", Milestone: "BOOKED", DueDay: 0, ProofRequired: true, ProofHint: "Approved pilot plan", AskedBy: "CEO"},
    {Owner: "CTL", Title: "Agree what counts", Notes: "Fix the eight-step definition, cutoff, exclusions and weekly reporting rules.", Milestone: "PICKEDUP", DueDay: 10, ProofRequired: true, ProofHint: "Measurement contract approved by the CEO and the branch", AskedBy: "CEO"},
    {Owner: "CTL", Title: "Publish the baseline", Notes: "Issue the first reconciled weekly view and start the Friday backlog review.", Milestone: "PICKEDUP", DueDay: 20, ProofRequired: true, ProofHint: "Baseline pack and review record", AskedBy: "CEO"},
    {Owner: "CTL", Title: "Rank the reasons", Notes: "Use coded touches to propose the next sprint and prepare the AI intake buy-or-build decision.", Milestone: "INTRANSIT", DueDay: 60, ProofRequired: false, ProofHint: "Ranked backlog and decision brief", AskedBy: "CEO"},
    {Owner: "CTL", Title: "Prove two sprints", Notes: "Bring tested releases, adoption evidence and open risks to the Day 90 gate.", Milestone: "ARRIVED", DueDay: 90, ProofRequired: true, ProofHint: "Sprint evidence and gate pack", AskedBy: "CEO"},
    {Owner: "CTL", Title: "Pack the next wave", Notes: "Submit the Day 120 result, the exceptions and a proposed route in three or four waves.", Milestone: "DELIVERED", DueDay: 120, ProofRequired: true, ProofHint: "Rollout recommendation and gate pack", AskedBy: "CEO"},
    {Owner: "BM", Title: "Name the branch crew", Notes: "Confirm role holders, deputies and one or two champions per team.", Milestone: "BOOKED", DueDay: 0, ProofRequired: true, ProofHint: "Role roster", AskedBy: "CTL"},
    {Owner: "BM", Title: "Start the morning check", Notes: "Hold the 10-minute stand-up and route today's blockers to an owner.", Milestone: "PICKEDUP", DueDay: 5, ProofRequired: false, ProofHint: "", AskedBy: "CTL"},
    {Owner: "BM", Title: "Check every touch has a reason", Notes: "Compare sampled manual work with the coded log and repair the gaps.", Milestone: "PICKEDUP", DueDay: 20, ProofRequired: false, ProofHint: "Reconciliation of sampled manual work against the log", AskedBy: "CTL"},
    {Owner: "BM", Title: "Put the intake route to work", Notes: "Confirm each pilot customer has an approved intake lane in CargoWise.", Milestone: "INTRANSIT", DueDay: 60, ProofRequired: false, ProofHint: "Coverage summary; the customer mapping stays in CargoWise", AskedBy: "CTL"},
    {Owner: "BM", Title: "Test the flow on a busy day", Notes: "Check staffing, exception queues and the two sprint releases with the champions.", Milestone: "ARRIVED", DueDay: 90, ProofRequired: true, ProofHint: "Signed readiness findings", AskedBy: "CTL"},
    {Owner: "BM", Title: "Hand over a working branch", Notes: "Confirm sustained use, cover and unresolved service risks.", Milestone: "DELIVERED", DueDay: 120, ProofRequired: true, ProofHint: "Branch acceptance or documented hold", AskedBy: "CTL"},
    {Owner: "RATES", Title: "Set the rate desk rules", Notes: "Confirm the authorized rate and master-data owner and deputy.", Milestone: "BOOKED", DueDay: 0, ProofRequired: true, ProofHint: "Approved responsibility and access record", AskedBy: "BM"},
    {Owner: "RATES", Title: "Find the data gaps", Notes: "Identify expired rates, missing charges and duplicate records in the pilot scope.", Milestone: "PICKEDUP", DueDay: 20, ProofRequired: true, ProofHint: "Issue counts and cleanup plan, no rate or customer data", AskedBy: "BM"},
    {Owner: "RATES", Title: "Put pilot rates in CargoWise", Notes: "Load approved rates with validity, scope and surcharge rules before use.", Milestone: "INTRANSIT", DueDay: 45, ProofRequired: true, ProofHint: "Acceptance summary; the rates themselves stay in CargoWise", AskedBy: "BM"},
    {Owner: "RATES", Title: "Check the rate lanes", Notes: "Validate a feed, an API or an AI-read sheet against the approved source terms.", Milestone: "INTRANSIT", DueDay: 60, ProofRequired: false, ProofHint: "Comparison of a feed or sheet against the source terms", AskedBy: "BM"},
    {Owner: "RATES", Title: "Close repeat data faults", Notes: "Fix the recurring rate and master-data causes found in both sprints.", Milestone: "ARRIVED", DueDay: 90, ProofRequired: false, ProofHint: "Change references and retest summary", AskedBy: "BM"},
    {Owner: "RATES", Title: "Prove the rate rule holds", Notes: "Verify that quoted pilot rates are valid and held in CargoWise.", Milestone: "DELIVERED", DueDay: 120, ProofRequired: true, ProofHint: "Coverage and exceptions report, no copied rates", AskedBy: "CTL"},
    {Owner: "CHAMP", Title: "Walk your desk", Notes: "Open Teams on desktop and phone and check that the right program tasks appear.", Milestone: "BOOKED", DueDay: 3, ProofRequired: false, ProofHint: "", AskedBy: "BM"},
    {Owner: "CHAMP", Title: "Teach the first four actions", Notes: "Show a colleague My Desk, Mark delivered, Ask a role and Log a touch.", Milestone: "PICKEDUP", DueDay: 15, ProofRequired: true, ProofHint: "Training checklist", AskedBy: "BM"},
    {Owner: "CHAMP", Title: "Test the first release", Notes: "Run the agreed normal path and the exception cases before release.", Milestone: "INTRANSIT", DueDay: 50, ProofRequired: true, ProofHint: "Test results and open defects", AskedBy: "CW"},
    {Owner: "CHAMP", Title: "Report the daily friction", Notes: "Bring repeated taps, unclear labels and workarounds to the weekly champions' call.", Milestone: "INTRANSIT", DueDay: 60, ProofRequired: false, ProofHint: "Friction records and suggested fixes", AskedBy: "BM"},
    {Owner: "CHAMP", Title: "Check the second sprint at the desk", Notes: "Ask colleagues to show the changed flow without coaching.", Milestone: "ARRIVED", DueDay: 90, ProofRequired: false, ProofHint: "Observed results", AskedBy: "BM"},
    {Owner: "CHAMP", Title: "Prepare the next crew", Notes: "Build the short teach-back pack for branches that may join after Day 120.", Milestone: "DELIVERED", DueDay: 115, ProofRequired: true, ProofHint: "Approved guide and rehearsal record", AskedBy: "CTL"},
    {Owner: "CW", Title: "Map the eight steps", Notes: "Map order intake through cost match to the CargoWise records and events that show them.", Milestone: "BOOKED", DueDay: 5, ProofRequired: true, ProofHint: "Field and event mapping, with known gaps", AskedBy: "CTL"},
    {Owner: "CW", Title: "Make touches visible", Notes: "Test how manual work and automated outcomes can be told apart in the exports.", Milestone: "PICKEDUP", DueDay: 20, ProofRequired: true, ProofHint: "Measurement test, including the cases it cannot tell", AskedBy: "CTL"},
    {Owner: "CW", Title: "Build the first fixes", Notes: "Turn the highest-value approved reasons into workflows and validations.", Milestone: "INTRANSIT", DueDay: 60, ProofRequired: false, ProofHint: "Tested change records and rollback steps", AskedBy: "CTL"},
    {Owner: "CW", Title: "Deliver the second sprint", Notes: "Release the next approved fixes after champion and owner acceptance.", Milestone: "ARRIVED", DueDay: 90, ProofRequired: true, ProofHint: "Release log and acceptance results", AskedBy: "CTL"},
    {Owner: "CW", Title: "Check for side effects", Notes: "Review incidents and rework after each release and resolve regressions.", Milestone: "DELIVERED", DueDay: 105, ProofRequired: true, ProofHint: "Incident review and retest results", AskedBy: "CTL"},
    {Owner: "CW", Title: "Hand over the rulebook", Notes: "Document production rules, monitoring and recovery for the next wave.", Milestone: "DELIVERED", DueDay: 120, ProofRequired: true, ProofHint: "Maintained rulebook and handover acceptance", AskedBy: "CTL"},
    {Owner: "IT", Title: "Open the Teams door", Notes: "Confirm existing licenses, access groups and the standard-connector design.", Milestone: "BOOKED", DueDay: 5, ProofRequired: true, ProofHint: "Tenant check and approved access plan", AskedBy: "CTL"},
    {Owner: "IT", Title: "Put the cockpit on duty", Notes: "Test the lists, the app, the reminders and phone use with the build kit test plan.", Milestone: "PICKEDUP", DueDay: 20, ProofRequired: true, ProofHint: "Test record from the build kit", AskedBy: "CTL"},
    {Owner: "IT", Title: "Monitor the first direct lanes", Notes: "Prove acknowledgments, duplicate protection, alerts and recovery on selected connections.", Milestone: "INTRANSIT", DueDay: 55, ProofRequired: true, ProofHint: "Connection tests and recovery drill, no customer data", AskedBy: "CTL"},
    {Owner: "IT", Title: "Bring the AI intake choice", Notes: "Present buy-or-build options, total cost and the eAdaptor acceptance requirements.", Milestone: "INTRANSIT", DueDay: 60, ProofRequired: true, ProofHint: "Decision paper; no purchase is implied", AskedBy: "CTL"},
    {Owner: "IT", Title: "Prove the fallback", Notes: "Run an outage and a recovery without losing or duplicating work.", Milestone: "ARRIVED", DueDay: 90, ProofRequired: true, ProofHint: "Drill record and closed corrective actions", AskedBy: "CTL"},
    {Owner: "IT", Title: "Accept the support handover", Notes: "Confirm Kinward Freight ownership, deputies, monitoring and a route for incidents.", Milestone: "DELIVERED", DueDay: 120, ProofRequired: true, ProofHint: "Operational handover and open-risk list", AskedBy: "CTL"},
    {Owner: "IT", Title: "AI Intake · Declare the intake boundary", Notes: "List supported documents, required fields and the actions reserved for people.", Milestone: "BOOKED", DueDay: 10, ProofRequired: true, ProofHint: "Service specification approved by a person", AskedBy: "CTL"},
    {Owner: "IT", Title: "AI Intake · Read the trial pack", Notes: "Extract an approved test set and show errors and uncertain fields.", Milestone: "PICKEDUP", DueDay: 20, ProofRequired: true, ProofHint: "Field-level test results, anonymized", AskedBy: "CTL"},
    {Owner: "IT", Title: "AI Intake · Stop guessing", Notes: "Route missing or conflicting values to a person without changing master data.", Milestone: "INTRANSIT", DueDay: 50, ProofRequired: true, ProofHint: "Exception-path test accepted by Operators", AskedBy: "CTL"},
    {Owner: "IT", Title: "AI Intake · Prove the CargoWise handoff", Notes: "Show an authorized eAdaptor handoff and duplicate protection in a safe test environment.", Milestone: "INTRANSIT", DueDay: 60, ProofRequired: true, ProofHint: "Test acceptance; depends on the selected tool", AskedBy: "CTL"},
    {Owner: "IT", Title: "AI Intake · Leave a trace", Notes: "Show source reference, proposed values, human review and resulting action in the approved system.", Milestone: "ARRIVED", DueDay: 90, ProofRequired: true, ProofHint: "Audit-trail acceptance; the records stay outside the Control Tower", AskedBy: "CTL"},
    {Owner: "IT", Title: "AI Intake · Report what still needs people", Notes: "Compare extraction accuracy and review share with the accepted baseline.", Milestone: "DELIVERED", DueDay: 120, ProofRequired: true, ProofHint: "Measured service report, or a documented hold", AskedBy: "CTL"},
    {Owner: "OPS", Title: "Check your working queue", Notes: "Confirm that shipment exceptions stay in CargoWise and program tasks appear in Teams.", Milestone: "BOOKED", DueDay: 5, ProofRequired: false, ProofHint: "", AskedBy: "BM"},
    {Owner: "OPS", Title: "Give each touch a reason", Notes: "Use the agreed code whenever work needs a person.", Milestone: "PICKEDUP", DueDay: 20, ProofRequired: true, ProofHint: "Sampled logging reconciliation", AskedBy: "BM"},
    {Owner: "OPS", Title: "Review the flagged fields", Notes: "Correct uncertain intake fields in the approved work queue without retyping the whole order.", Milestone: "INTRANSIT", DueDay: 60, ProofRequired: false, ProofHint: "Observed test accepted by the branch", AskedBy: "BM"},
    {Owner: "OPS", Title: "Try the new rules", Notes: "Test normal work, missing information and conflicting values with the champions.", Milestone: "ARRIVED", DueDay: 85, ProofRequired: false, ProofHint: "Pass/fail results", AskedBy: "CW"},
    {Owner: "OPS", Title: "Route repeat trouble", Notes: "Report recurring exceptions to the owning role and keep the customer conversation in the approved system.", Milestone: "ARRIVED", DueDay: 90, ProofRequired: false, ProofHint: "Issue references and owner acknowledgment", AskedBy: "BM"},
    {Owner: "OPS", Title: "Prove the desk can run", Notes: "Show the released flow and the recovery path without a trainer beside you.", Milestone: "DELIVERED", DueDay: 120, ProofRequired: true, ProofHint: "Champion-observed teach-back", AskedBy: "BM"},
    {Owner: "FIN", Title: "Set the billing checks", Notes: "Define invoice triggers, cost tolerances and human approval limits.", Milestone: "BOOKED", DueDay: 10, ProofRequired: true, ProofHint: "Authorized rules; financial details stay in CargoWise", AskedBy: "CTL"},
    {Owner: "FIN", Title: "Measure the starting lag", Notes: "Establish invoice lag, automatic cost match rate and open evidence gaps.", Milestone: "PICKEDUP", DueDay: 20, ProofRequired: true, ProofHint: "Reconciled aggregate baseline", AskedBy: "CTL"},
    {Owner: "FIN", Title: "Test the invoice trigger", Notes: "Check that an eligible status produces the right invoice action in CargoWise.", Milestone: "INTRANSIT", DueDay: 60, ProofRequired: false, ProofHint: "End-to-end test without financial details", AskedBy: "CTL"},
    {Owner: "FIN", Title: "Test both sides of tolerance", Notes: "Confirm matching inside tolerance and a human queue outside it.", Milestone: "ARRIVED", DueDay: 80, ProofRequired: true, ProofHint: "Approved boundary-case results", AskedBy: "CTL"},
    {Owner: "FIN", Title: "Reconcile the closed loop", Notes: "Check issued invoices, accrual matches and exceptions after both sprints.", Milestone: "ARRIVED", DueDay: 90, ProofRequired: true, ProofHint: "Aggregate reconciliation and correction owners", AskedBy: "CTL"},
    {Owner: "FIN", Title: "Accept billing for the next wave", Notes: "Confirm controls, observed lag and match rate, and open financial risks.", Milestone: "DELIVERED", DueDay: 120, ProofRequired: true, ProofHint: "Finance acceptance or documented hold", AskedBy: "CTL"},
    {Owner: "OPS", Title: "Customers · Confirm the order route", Notes: "Agree the current intake lane and required information with the Kinward Freight contact.", Milestone: "BOOKED", DueDay: 10, ProofRequired: true, ProofHint: "Internal coverage summary", AskedBy: "BM"},
    {Owner: "OPS", Title: "Customers · Try a sample order", Notes: "Provide an authorized sample through the agreed lane for a controlled test.", Milestone: "PICKEDUP", DueDay: 20, ProofRequired: false, ProofHint: "Test outcome without customer data", AskedBy: "IT"},
    {Owner: "OPS", Title: "Customers · Fill the missing fields", Notes: "Confirm what information is needed before an order can move.", Milestone: "INTRANSIT", DueDay: 40, ProofRequired: false, ProofHint: "Accepted field checklist", AskedBy: "BM"},
    {Owner: "OPS", Title: "Customers · Check the chosen lane", Notes: "Where agreed, test EDI, API or portal intake; otherwise validate the email lane.", Milestone: "INTRANSIT", DueDay: 60, ProofRequired: true, ProofHint: "Customer acceptance, held in the source system", AskedBy: "IT"},
    {Owner: "OPS", Title: "Customers · Check the response", Notes: "Confirm that acknowledgments and requests for missing information are useful.", Milestone: "ARRIVED", DueDay: 90, ProofRequired: false, ProofHint: "Feedback without customer data, with a correction owner", AskedBy: "BM"},
    {Owner: "OPS", Title: "Customers · Confirm the ongoing route", Notes: "Agree the operating contact and the fallback for the next stage.", Milestone: "DELIVERED", DueDay: 120, ProofRequired: true, ProofHint: "Readiness summary and source reference", AskedBy: "BM"},
    {Owner: "IT", Title: "Carriers · Name the available lanes", Notes: "Confirm available rate, booking and status interfaces and an operational fallback.", Milestone: "BOOKED", DueDay: 10, ProofRequired: true, ProofHint: "Capability summary and dependency owner", AskedBy: "CTL"},
    {Owner: "IT", Title: "Carriers · Supply a test rate", Notes: "Make an approved sample feed or sheet available for controlled validation.", Milestone: "PICKEDUP", DueDay: 20, ProofRequired: false, ProofHint: "Receipt and test outcome; rates stay in CargoWise", AskedBy: "RATES"},
    {Owner: "IT", Title: "Carriers · Check amendments and dates", Notes: "Validate effective dates, surcharges and change handling with the rate owner.", Milestone: "INTRANSIT", DueDay: 45, ProofRequired: false, ProofHint: "Rate-owner acceptance summary", AskedBy: "RATES"},
    {Owner: "IT", Title: "Carriers · Prove the return message", Notes: "Test booking acknowledgment and status mapping on the selected lane.", Milestone: "INTRANSIT", DueDay: 60, ProofRequired: false, ProofHint: "Message tests or a documented capability gap", AskedBy: "CTL"},
    {Owner: "IT", Title: "Carriers · Test a broken connection", Notes: "Agree how delayed messages, duplicates and outages are recovered.", Milestone: "ARRIVED", DueDay: 90, ProofRequired: true, ProofHint: "Jointly accepted recovery outcome", AskedBy: "CTL"},
    {Owner: "IT", Title: "Carriers · Confirm service readiness", Notes: "Confirm supported scope, monitoring contacts and open gaps for the rollout.", Milestone: "DELIVERED", DueDay: 120, ProofRequired: true, ProofHint: "Lane-readiness record", AskedBy: "CTL"}
);

seedFaq = Table(
    {Question: "What is the Control Tower for?", Answer: "It runs the change: your program tasks, questions, blockers and weekly progress. CargoWise runs the freight.", Role: "CTL"},
    {Question: "Where do I start?", Answer: "Open the Control Tower in Teams. My Desk shows your role's work first.", Role: "CHAMP"},
    {Question: "What do Booked, In Transit and Delivered mean?", Answer: "A program task is Booked when it lands on your desk, In Transit once work has started, and Delivered when it is finished. The six gates measure the whole program, not one task.", Role: "CTL"},
    {Question: "What does Delivered record?", Answer: "Your name, the time and any evidence you added. If it was a mistake, tap Undo within five seconds, or Reopen under Delivered today.", Role: "CTL"},
    {Question: "Do I need evidence for every program task?", Answer: "No. Add evidence only where the task asks for it.", Role: "CTL"},
    {Question: "Where do shipment documents and rates go?", Answer: "In CargoWise and the approved operational systems. Never in the Control Tower.", Role: "CW"},
    {Question: "Who answers my question?", Answer: "Choose a role. Its holder or deputy answers; you do not need to find the right person.", Role: "CTL"},
    {Question: "Does every answer become an FAQ?", Answer: "Yes, unless the person answering switches Add to FAQ off. Never put customer, shipment or rate details in a question or an answer.", Role: "CTL"},
    {Question: "What if I cannot open my program task?", Answer: "Ask IT & Integration. Give the task title and the error, without customer information.", Role: "IT"},
    {Question: "What happens when a question passes 48 hours?", Answer: "It is marked Escalated and the Control Tower follows up. The role it was sent to still replies.", Role: "CTL"},
    {Question: "What is the touchless rate?", Answer: "The share of process steps completed without manual work, measured by branch, product and week.", Role: "CTL"},
    {Question: "Which steps count?", Answer: "Order intake, rate, carrier booking, documents, status, customs data, invoice and cost match.", Role: "CW"},
    {Question: "Is a touchless step a touchless shipment?", Answer: "No. A shipment can have automated steps and manual ones. The rate counts steps.", Role: "CTL"},
    {Question: "What are we aiming for?", Answer: "Day 120: 68% total and 84% in general cargo. Day 365: 95% in standard products. Project logistics is measured on its own.", Role: "CEO"},
    {Question: "What happens when evidence is missing?", Answer: "A step the data cannot prove counts as manual, and the gap gets an owner.", Role: "CW"},
    {Question: "When do I log a touch?", Answer: "Whenever you step in by hand. Pick the main cause and keep the freight details in CargoWise.", Role: "BM"},
    {Question: "Does a required check count as a manual touch?", Answer: "Yes. Log the real cause, such as Customs review required. A necessary check is still a manual step.", Role: "OPS"},
    {Question: "What if no code fits?", Answer: "Choose Other reason and add a short note without shipment, customer or rate data.", Role: "CTL"},
    {Question: "Can I quote from a carrier sheet that is not in CargoWise?", Answer: "No. A rate that is not in CargoWise is not sold. Ask Rates & Master Data to load it first.", Role: "RATES"},
    {Question: "Can the AI change rates or master data?", Answer: "No. It prepares and flags. People approve.", Role: "RATES"},
    {Question: "What happens when the AI is unsure?", Answer: "The field goes to a person for review. The AI does not guess.", Role: "OPS"},
    {Question: "Do customers have to use a new portal?", Answer: "No. EDI or API, portal, or email with PDF or Excel all work. Each route needs a tested handoff.", Role: "IT"},
    {Question: "What if a direct lane is down?", Answer: "Use its recovery procedure, log the manual touch, and let IT restore and reconcile the lane.", Role: "IT"},
    {Question: "Which code for a PDF we cannot read?", Answer: "IN02 · Document unreadable. Ask for a legible copy and keep the document in CargoWise.", Role: "OPS"},
    {Question: "Who checks an invoice difference?", Answer: "Finance & Billing, for differences outside the tolerance.", Role: "FIN"},
    {Question: "Who hears about a blocker?", Answer: "The owning role first. An unresolved blocker goes up the same day; the CEO decides within 48 hours.", Role: "BM"},
    {Question: "What happens after Day 120?", Answer: "The CEO makes the Go or No-Go call. Then the next branches join in waves, trained by champions.", Role: "CEO"}
);
```

## 4. The six buttons

**btnBranches** · Text `"1 · Branches"` · OnSelect:

```powerfx
// One row at a time: a read or a write that fails is counted, never skipped (CT11 K3).
// Then a check: every seed key is in the list exactly once (CT12 K3). Only that earns the success line.
If(
    !varBusy,
    Set(varBusy, true);
    Clear(colLoadErr);
    ForAll(
        seedBranches As s,
        IfError(
            With(
                {have: LookUp(Branches, BranchCode = s.BranchCode)},
                If(
                    IsBlank(have.ID),
                    With(
                        Patch(Branches, Defaults(Branches), {
                            Title: s.Title, BranchCode: s.BranchCode, City: s.City, Country: s.Country,
                            Wave: {Value: s.Wave}, CurrentGate: {Value: s.Gate}, Active: s.Active
                        }),
                        true
                    ),
                    true
                )
            ),
            Collect(colLoadErr, {Row: s.BranchCode, Why: FirstError.Message}); false
        )
    );
    ForAll(
        seedBranches As s,
        IfError(
            With(
                {n: CountRows(Filter(Branches, BranchCode = s.BranchCode))},
                If(
                    n = 1, true,
                    Collect(colLoadErr, {Row: s.BranchCode, Why: If(n = 0, "not in the list", "in the list " & n & " times")}); false
                )
            ),
            Collect(colLoadErr, {Row: s.BranchCode, Why: FirstError.Message}); false
        )
    );
    Set(varBusy, false);
    If(
        IsEmpty(colLoadErr),
        Notify("Branches: every row is there, once.", NotificationType.Success),
        Notify(CountRows(colLoadErr) & " branch rows are not right, first: " & First(colLoadErr).Row & " (" & First(colLoadErr).Why & "). Tap again: it adds only missing rows. A row that is there twice: delete one copy in the list first.", NotificationType.Error)
    )
)
```

**btnRoles** · Text `"2 · Roles"` · OnSelect:

```powerfx
// One row at a time: a read or a write that fails is counted, never skipped (CT11 K3).
// Then a check: every seed key is in the list exactly once (CT12 K3). Only that earns the success line.
If(
    !varBusy,
    Set(varBusy, true);
    Clear(colLoadErr);
    ForAll(
        seedRoles As s,
        IfError(
            With(
                {have: LookUp(Roles, RoleCode = s.Code)},
                If(
                    IsBlank(have.ID),
                    With(
                        Patch(Roles, Defaults(Roles), {
                            Title: s.Title, RoleCode: s.Code, ShortName: s.Short, HolderTitle: s.Holder,
                            Mission: s.Mission, CustodianRoleCode: s.Custodian, Layer: {Value: s.Layer},
                            IsDigital: s.Digital, IsExternal: s.External, SortRank: s.Rank
                        }),
                        true
                    ),
                    true
                )
            ),
            Collect(colLoadErr, {Row: s.Code, Why: FirstError.Message}); false
        )
    );
    ForAll(
        seedRoles As s,
        IfError(
            With(
                {n: CountRows(Filter(Roles, RoleCode = s.Code))},
                If(
                    n = 1, true,
                    Collect(colLoadErr, {Row: s.Code, Why: If(n = 0, "not in the list", "in the list " & n & " times")}); false
                )
            ),
            Collect(colLoadErr, {Row: s.Code, Why: FirstError.Message}); false
        )
    );
    Set(varBusy, false);
    If(
        IsEmpty(colLoadErr),
        Notify("Roles: every row is there, once.", NotificationType.Success),
        Notify(CountRows(colLoadErr) & " role rows are not right, first: " & First(colLoadErr).Row & " (" & First(colLoadErr).Why & "). Tap again: it adds only missing rows. A row that is there twice: delete one copy in the list first.", NotificationType.Error)
    )
)
```

**btnReasons** · Text `"3 · Reason codes"` · OnSelect:

```powerfx
// One row at a time: a read or a write that fails is counted, never skipped (CT11 K3).
// Then a check: every seed key is in the list exactly once (CT12 K3). Only that earns the success line.
If(
    !varBusy,
    Set(varBusy, true);
    Clear(colLoadErr);
    ForAll(
        seedReasons As s,
        IfError(
            With(
                {have: LookUp(ReasonCodes, Code = s.Code)},
                If(
                    IsBlank(have.ID),
                    With(
                        Patch(ReasonCodes, Defaults(ReasonCodes), {
                            Title: s.Title, Code: s.Code, Step: {Value: s.Step},
                            OwnerRoleCode: s.Owner, Active: true, SortRank: s.Rank
                        }),
                        true
                    ),
                    true
                )
            ),
            Collect(colLoadErr, {Row: s.Code, Why: FirstError.Message}); false
        )
    );
    ForAll(
        seedReasons As s,
        IfError(
            With(
                {n: CountRows(Filter(ReasonCodes, Code = s.Code))},
                If(
                    n = 1, true,
                    Collect(colLoadErr, {Row: s.Code, Why: If(n = 0, "not in the list", "in the list " & n & " times")}); false
                )
            ),
            Collect(colLoadErr, {Row: s.Code, Why: FirstError.Message}); false
        )
    );
    Set(varBusy, false);
    If(
        IsEmpty(colLoadErr),
        Notify("Reason codes: every row is there, once.", NotificationType.Success),
        Notify(CountRows(colLoadErr) & " reason codes are not right, first: " & First(colLoadErr).Row & " (" & First(colLoadErr).Why & "). Tap again: it adds only missing rows. A row that is there twice: delete one copy in the list first.", NotificationType.Error)
    )
)
```

**btnMilestones** · Text `"4 · Milestones"` · OnSelect:

```powerfx
// One row at a time: a read or a write that fails is counted, never skipped (CT11 K3).
// Then a check: every seed key is in the list exactly once (CT12 K3). Only that earns the success line.
If(
    !varBusy,
    Set(varBusy, true);
    Clear(colLoadErr);
    ForAll(
        seedMilestones As s,
        IfError(
            With(
                {have: LookUp(Milestones, Code = s.Code)},
                If(
                    IsBlank(have.ID),
                    With(
                        Patch(Milestones, Defaults(Milestones), {
                            Title: s.Title, Code: s.Code, GateDay: s.GateDay,
                            TargetTotal: s.Total, TargetGC: s.GC, TargetNote: s.Note, IsGate: true
                        }),
                        true
                    ),
                    true
                )
            ),
            Collect(colLoadErr, {Row: s.Code, Why: FirstError.Message}); false
        )
    );
    ForAll(
        seedMilestones As s,
        IfError(
            With(
                {n: CountRows(Filter(Milestones, Code = s.Code))},
                If(
                    n = 1, true,
                    Collect(colLoadErr, {Row: s.Code, Why: If(n = 0, "not in the list", "in the list " & n & " times")}); false
                )
            ),
            Collect(colLoadErr, {Row: s.Code, Why: FirstError.Message}); false
        )
    );
    Set(varBusy, false);
    If(
        IsEmpty(colLoadErr),
        Notify("Milestones: every row is there, once.", NotificationType.Success),
        Notify(CountRows(colLoadErr) & " milestones are not right, first: " & First(colLoadErr).Row & " (" & First(colLoadErr).Why & "). Tap again: it adds only missing rows. A row that is there twice: delete one copy in the list first.", NotificationType.Error)
    )
)
```

**btnTasks** · Text `"5 · Tasks"` · OnSelect:

```powerfx
// The missing starter tasks, each with its TaskCode, and any TaskCode a stopped tap left empty (CT11 K3).
// First the branch and the roles. If either cannot be read, or a role is missing, nothing is written (CT12 K3).
// Both writes of a task sit in one handler. Then a check: every starter task is there once, with CT- and its ID.
If(
    !varBusy,
    Set(varBusy, true);
    Clear(colLoadErr);
    IfError(
        With(
            {g: LookUp(Branches, BranchCode = "HOU-01")},
            If(
                IsBlank(g.GoLive),
                Error({Kind: ErrorKind.Validation, Message: "Set GoLive on HOU-01 first. That date is Day 0."}),
                Set(varLoadBranch, g)
            )
        ),
            Set(varBusy, false); Notify(FirstError.Message, NotificationType.Error),
        ClearCollect(colRolesLoad, Roles),
            Set(varBusy, false); Notify("Roles: " & FirstError.Message, NotificationType.Error),
        If(
            !IsEmpty(Filter(seedTasks As s, IsBlank(LookUp(colRolesLoad, RoleCode = s.Owner)))),
            Error({Kind: ErrorKind.Validation, Message: "A role of the starter tasks is missing. Load the roles first: button 2."})
        ),
            Set(varBusy, false); Notify(FirstError.Message, NotificationType.Error),
        // Day 0 as a calendar date at local midnight. Due then lands at 12:00 UTC (section 5)
        With(
            {day0: Date(Year(varLoadBranch.GoLive), Month(varLoadBranch.GoLive), Day(varLoadBranch.GoLive))},
            ForAll(
                seedTasks As s,
                IfError(
                    With(
                        {d: DateAdd(day0, s.DueDay, TimeUnit.Days), o: LookUp(colRolesLoad, RoleCode = s.Owner),
                         have: LookUp(Tasks, BranchCode = "HOU-01" And Title = s.Title)},
                        If(
                            IsBlank(have.ID),
                            With(
                                Patch(Tasks, Defaults(Tasks), {
                                    Title: s.Title,
                                    Branch: {Id: varLoadBranch.ID, Value: varLoadBranch.Title},
                                    BranchCode: "HOU-01",
                                    OwnerRole: {Id: o.ID, Value: o.Title},
                                    OwnerRoleCode: s.Owner,
                                    RequestedBy: LoaderPerson,
                                    RequestedByEmail: LoaderEmail,
                                    RequestedByRoleCode: s.AskedBy,
                                    Status: {Value: "Booked"},
                                    Due: DateAdd(DateAdd(d, 12, TimeUnit.Hours), -TimeZoneOffset(d), TimeUnit.Minutes),
                                    MilestoneCode: s.Milestone,
                                    ProofRequired: s.ProofRequired,
                                    ProofHint: s.ProofHint,
                                    Notes: s.Notes,
                                    Hot: false,
                                    ProofOnFile: false,
                                    NotifySent: false
                                }),
                                With(Patch(Tasks, ThisRecord, {TaskCode: "CT-" & Text(ThisRecord.ID, "0000")}), true)
                            ),
                            IsBlank(have.TaskCode),
                            With(Patch(Tasks, have, {TaskCode: "CT-" & Text(have.ID, "0000")}), true),
                            true
                        )
                    ),
                    Collect(colLoadErr, {Row: s.Title, Why: FirstError.Message}); false
                )
            )
        );
        ForAll(
            seedTasks As s,
            IfError(
                With(
                    {n: CountRows(Filter(Tasks, BranchCode = "HOU-01" And Title = s.Title)),
                     t: LookUp(Tasks, BranchCode = "HOU-01" And Title = s.Title)},
                    If(
                        n <> 1,
                        Collect(colLoadErr, {Row: s.Title, Why: If(n = 0, "not in the list", "in the list " & n & " times")}); false,
                        t.TaskCode <> ("CT-" & Text(t.ID, "0000")),
                        Collect(colLoadErr, {Row: s.Title, Why: "without its TaskCode"}); false,
                        true
                    )
                ),
                Collect(colLoadErr, {Row: s.Title, Why: FirstError.Message}); false
            )
        );
        Set(varBusy, false);
        If(
            IsEmpty(colLoadErr),
            Notify("Tasks: every row is there, once.", NotificationType.Success),
            Notify(CountRows(colLoadErr) & " tasks are not right, first: " & First(colLoadErr).Row & " (" & First(colLoadErr).Why & "). Tap again: it adds only missing rows. A row that is there twice: delete one copy in the list first.", NotificationType.Error)
        )
    )
)
```

**btnFaq** · Text `"6 · FAQ"` · OnSelect:

```powerfx
// Missing FAQ questions and the answers they lack; both writes of an entry sit in one handler (CT11 K3).
// Then a check: every question is there once, with exactly one answer that points back to it (CT12 K3).
If(
    !varBusy,
    Set(varBusy, true);
    Clear(colLoadErr);
    ForAll(
        seedFaq As s,
        IfError(
            With(
                {have: LookUp(Questions, BranchCode = "ALL" And Title = s.Question)},
                If(
                    IsBlank(have.ID),
                    With(
                        Patch(Questions, Defaults(Questions), {
                            Title: s.Question, BranchCode: "ALL", ToRoleCode: s.Role,
                            AskedBy: LoaderPerson, AskedByEmail: LoaderEmail, AskedByRoleCode: "CTL",
                            Status: {Value: "Answered"}, Due: Now(), Escalated: false
                        }),
                        With(
                            Patch(Answers, Defaults(Answers), {
                                Title: s.Answer, Body: s.Answer,
                                QuestionLink: {Id: ThisRecord.ID, Value: ThisRecord.Title}, QuestionId: ThisRecord.ID,
                                QuestionTitle: ThisRecord.Title, RoleCode: s.Role, AnsweredBy: LoaderPerson, InFAQ: true
                            }),
                            true
                        )
                    ),
                    IsBlank(LookUp(Answers, QuestionId = have.ID, ID)),
                    With(
                        Patch(Answers, Defaults(Answers), {
                            Title: s.Answer, Body: s.Answer,
                            QuestionLink: {Id: have.ID, Value: have.Title}, QuestionId: have.ID,
                            QuestionTitle: have.Title, RoleCode: s.Role, AnsweredBy: LoaderPerson, InFAQ: true
                        }),
                        true
                    ),
                    true
                )
            ),
            Collect(colLoadErr, {Row: s.Question, Why: FirstError.Message}); false
        )
    );
    ForAll(
        seedFaq As s,
        IfError(
            With(
                {nq: CountRows(Filter(Questions, BranchCode = "ALL" And Title = s.Question)),
                 q: LookUp(Questions, BranchCode = "ALL" And Title = s.Question)},
                With(
                    {na: CountRows(Filter(Answers, QuestionId = q.ID)), a: LookUp(Answers, QuestionId = q.ID)},
                    If(
                        nq <> 1,
                        Collect(colLoadErr, {Row: s.Question, Why: If(nq = 0, "question not in the list", "question in the list " & nq & " times")}); false,
                        na <> 1,
                        Collect(colLoadErr, {Row: s.Question, Why: If(na = 0, "answer missing", "answer in the list " & na & " times")}); false,
                        a.QuestionLink.Id <> q.ID Or a.QuestionTitle <> q.Title Or !a.InFAQ,
                        Collect(colLoadErr, {Row: s.Question, Why: "the answer does not point back to its question"}); false,
                        true
                    )
                )
            ),
            Collect(colLoadErr, {Row: s.Question, Why: FirstError.Message}); false
        )
    );
    Set(varBusy, false);
    If(
        IsEmpty(colLoadErr),
        Notify("FAQ: every row is there, once.", NotificationType.Success),
        Notify(CountRows(colLoadErr) & " FAQ entries are not right, first: " & First(colLoadErr).Row & " (" & First(colLoadErr).Why & "). Tap again: it adds only missing rows. A row that is there twice: delete one copy in the list first.", NotificationType.Error)
    )
)
```

**lblCounts** · Text:

```powerfx
"Branches " & CountRows(Branches) & " · Roles " & CountRows(Roles) &
" · Codes " & CountRows(ReasonCodes) & " · Gates " & CountRows(Milestones) &
" · Tasks " & CountRows(Tasks) & " · Questions " & CountRows(Questions) &
" · Answers " & CountRows(Answers)
```

This throwaway app may show delegation warnings on the count label and in the checks after each load, which count the rows of one key with CountRows. That is fine here: the lists are small, each check counts a handful of rows, and the app is deleted after use. The production app in Part 3 must show none.

## 5. Pass when

- [ ] The label reads: Branches 2 · Roles 12 · Codes 20 · Gates 6 · Tasks 72 · Questions 27 · Answers 27.
- [ ] Every task has a TaskCode `CT-` plus four digits. Open one task's version history or the list with UTC times: Due shows 12:00 UTC. If it does not, stop and report it. Do not edit the rows by hand.
- [ ] "Book the pilot" is due on Day 0 and "Release or hold the next wave" on Day 120.
- [ ] No flow ran. Power Automate shows no runs for the six flows, because they do not exist yet.
