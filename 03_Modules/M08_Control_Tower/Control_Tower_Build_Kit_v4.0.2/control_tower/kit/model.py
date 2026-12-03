"""Single source for the Build Kit: list contract and starter content.

Everything in BK01 (column tables), BK02 (load formulas) and the seed CSVs is
generated from this file, so the three cannot drift apart.
"""

STEPS = ["Order intake", "Rate", "Carrier booking", "Documents", "Status",
         "Customs data", "Invoice", "Cost match", "Any step"]
GATES = ["Booked", "Picked up", "In Transit", "Arrived", "Delivered", "Proof of Delivery"]

# Column: (name, type, required, index, default, rule)
# index: "" | "Yes" | "Unique" | "Lookup"  (Lookup = SharePoint adds it for Restrict delete)
T, NOTE, NUM, YN, CH, DO, DT, PER, LK, URL = (
    "Single line of text", "Multiple lines of text, plain", "Number, 0 decimals", "Yes/No",
    "Choice", "Date only", "Date and time", "Person", "Lookup", "Hyperlink")

CODE_RULE = ('=AND(EXACT([{c}],UPPER([{c}])),LEN([{c}])>={a},LEN([{c}])<={b},'
             'ISERROR(FIND(" ",[{c}])))')
BLANK_OK = ('=OR([BranchCode]="",AND(EXACT([BranchCode],UPPER([BranchCode])),'
            'LEN([BranchCode])<=12,ISERROR(FIND(" ",[BranchCode]))))')

LISTS = [
 ("Branches", "/Lists/Branches", "One row per branch, plus ALL for company roles.", [
   ("Title", T, "Yes", "", "", "The name people read: Houston"),
   ("BranchCode", T, "Yes", "Unique", "", "Validation: " + CODE_RULE.format(c="BranchCode", a=2, b=12) + ' Message: "Use 2 to 12 capitals, no spaces." ALL is reserved for company roles'),
   ("City", T, "", "", "", ""),
   ("Country", T, "", "", "", "Text, not a choice"),
   ("Wave", CH, "Yes", "", "Pilot", "Pilot, Wave 1, Wave 2, Wave 3, Wave 4"),
   ("CurrentGate", CH, "Yes", "", "Booked", ", ".join(GATES) + ". The Control Tower Lead moves it after each gate decision"),
   ("Active", YN, "", "", "Yes", "ALL is No, so it never shows in the branch switcher"),
   ("GoLive", DT, "", "", "", "Day 0. Enter the date with the time 6:00 AM, as for Due (BK-5). Set by the Control Tower Lead"),
 ]),
 ("Roles", "/Lists/Roles", "The twelve roles of the Landscape Map.", [
   ("Title", T, "Yes", "", "", "Full name: Rates & Master Data"),
   ("RoleCode", T, "Yes", "Unique", "", "Validation: " + CODE_RULE.format(c="RoleCode", a=2, b=12) + ' Message: "Use 2 to 12 capitals, no spaces."'),
   ("ShortName", T, "Yes", "", "", "The chip: Rates"),
   ("HolderTitle", T, "Yes", "", "", "One holder: Operator. Used in \"Operator asks Rates\". Added in the kit (BK-4)"),
   ("Mission", T, "", "", "", "One line on the Map. Added in the kit (BK-4)"),
   ("CustodianRoleCode", T, "", "", "", "For digital and outside roles: the role that holds their tasks. Added in the kit (BK-4)"),
   ("Layer", CH, "Yes", "", "", "Steering, Branch, Build, Operations, Outside"),
   ("IsDigital", YN, "", "", "No", "Yes only for the AI Intake Agent"),
   ("IsExternal", YN, "", "", "No", "Yes for Customers and Carriers"),
   ("SortRank", NUM, "Yes", "", "", "Order on the Map and the chips (BK-2)"),
 ]),
 ("ReasonCodes", "/Lists/ReasonCodes", "The twenty reasons for a manual touch. Codes are never renamed.", [
   ("Title", T, "Yes", "", "", "The words on the chip"),
   ("Code", T, "Yes", "Unique", "", "Validation: " + CODE_RULE.format(c="Code", a=3, b=24) + ' Message: "Use 3 to 24 capitals, no spaces."'),
   ("Step", CH, "Yes", "Yes", "", ", ".join(STEPS)),
   ("OwnerRoleCode", T, "Yes", "", "", "The role that removes the cause"),
   ("Active", YN, "", "", "Yes", "Retire a code with No. Never delete it"),
   ("SortRank", NUM, "Yes", "", "", "Step order, then code order (BK-2)"),
 ]),
 ("Milestones", "/Lists/Milestones", "Six rows, the six gates. No more.", [
   ("Title", T, "Yes", "", "", ", ".join(GATES)),
   ("Code", T, "Yes", "Unique", "", "BOOKED, PICKEDUP, INTRANSIT, ARRIVED, DELIVERED, POD"),
   ("GateDay", NUM, "Yes", "", "", "0, 20, 60, 90, 120, 365 (BK-2)"),
   ("TargetTotal", T, "", "", "", "Text, so a blank stays honest: 68%"),
   ("TargetGC", T, "", "", "", "General cargo: 84%"),
   ("TargetNote", T, "", "", "", "Guide, Baseline, Standard products, or blank"),
   ("IsGate", YN, "", "", "Yes", ""),
 ]),
 ("RoleHolders", "/Lists/RoleHolders", "Who holds which role in which branch. The Control Tower Lead keeps it.", [
   ("Title", T, "Yes", "", "", "Typed by the steward: HOU-01 · Branch Manager"),
   ("Branch", LK, "Yes", "Lookup", "", "Branches, show Title. Restrict delete"),
   ("BranchCode", T, "Yes", "Yes", "", "Copied from the branch. ALL for company roles"),
   ("Role", LK, "Yes", "Lookup", "", "Roles, show Title. Restrict delete"),
   ("RoleCode", T, "Yes", "Yes", "", "Copied from the role"),
   ("Person", PER, "", "", "", "People only, one person"),
   ("PersonEmail", T, "", "Yes", "", "The sign-in name, lower case. It must equal what User().Email returns"),
   ("IsPrimary", YN, "", "", "Yes", "The one who receives questions for the role"),
   ("ActiveFrom", DO, "Yes", "", "Today", ""),
   ("ActiveTo", DO, "", "", "", "Blank means current"),
 ]),
 ("Tasks", "/Lists/Tasks", "The program tasks. Never a shipment.", [
   ("Title", T, "Yes", "", "", "The line on the desk"),
   ("TaskCode", T, "", "Yes", "", "CT- plus the item ID on four digits. The app writes it. Not unique (BK-3)"),
   ("Branch", LK, "Yes", "Lookup", "", "Branches, show Title. Restrict delete"),
   ("BranchCode", T, "Yes", "Yes", "", ""),
   ("OwnerRole", LK, "", "", "", "Roles, show Title. No relationship rule"),
   ("OwnerRoleCode", T, "Yes", "Yes", "", "The responsible role. The desk filters on it"),
   ("Assignee", PER, "", "", "", "Held by. Blank means the role"),
   ("AssigneeEmail", T, "", "Yes", "", ""),
   ("RequestedBy", PER, "Yes", "", "", "The person who booked the task"),
   ("RequestedByEmail", T, "Yes", "", "", "Lower case"),
   ("RequestedByRoleCode", T, "Yes", "", "", "The asking role. The desk says \"Asked by Control Tower\""),
   ("Status", CH, "Yes", "Yes", "Booked", "Booked, In Transit, Delivered. Overdue is never stored"),
   ("Due", DT, "Yes", "Yes", "", "Written at 12:00 UTC on the due day (BK-5)"),
   ("MilestoneCode", T, "", "", "", "The gate the task serves"),
   ("Hot", YN, "", "", "No", "The lead's flag. The cockpit marks hot tasks"),
   ("ProofRequired", YN, "", "", "No", "Evidence before Delivered"),
   ("ProofHint", T, "", "", "", "What delivered means, one line"),
   ("ProofOnFile", YN, "", "", "No", "Set when a link or a file is stored"),
   ("ProofLink", URL, "", "", "", "A link only. Files go to Evidence"),
   ("ClosedOn", DT, "", "", "", "Flow 4 writes it"),
   ("NotifySent", YN, "", "", "No", "Flow 4 stops when Yes"),
   ("Notes", NOTE, "", "", "", "The one-line description"),
 ]),
 ("Questions", "/Lists/Questions", "Questions to a role, never to a person.", [
   ("Title", T, "Yes", "", "", "The question, one line"),
   ("Body", NOTE, "", "", "", ""),
   ("BranchCode", T, "Yes", "Yes", "", "ALL for the starter FAQ"),
   ("ToRoleCode", T, "Yes", "Yes", "", "A role code"),
   ("AskedBy", PER, "Yes", "", "", ""),
   ("AskedByEmail", T, "Yes", "", "", "Lower case"),
   ("AskedByRoleCode", T, "Yes", "", "", "The post says \"Operator asks Rates\""),
   ("Assignee", PER, "", "", "", "Flow 2 writes it"),
   ("AssigneeEmail", T, "", "", "", "Flow 2 writes it"),
   ("Status", CH, "Yes", "Yes", "Open", "Open, Answered, Escalated"),
   ("Due", DT, "Yes", "Yes", "", "Asked plus 48 hours, exact time (BK-5)"),
   ("Escalated", YN, "", "", "No", "Flow 3's stop flag"),
 ]),
 ("Answers", "/Lists/Answers", "This list is the FAQ. There is no second FAQ list.", [
   ("Title", T, "Yes", "", "", "The answer, one line"),
   ("Body", NOTE, "Yes", "", "", "The detail. The app writes the one line when there is no detail"),
   ("QuestionLink", LK, "Yes", "Lookup", "", "Questions, show Title. Restrict delete. Not named Question: SharePoint's REST interface calls a lookup's ID QuestionId, the name of the number column below (BK-20)"),
   ("QuestionId", NUM, "Yes", "Yes", "", "The question's ID, copied"),
   ("QuestionTitle", T, "Yes", "", "", "Copied in the same Patch. The FAQ search reads it"),
   ("RoleCode", T, "Yes", "Yes", "", "The answering role"),
   ("AnsweredBy", PER, "Yes", "", "", ""),
   ("InFAQ", YN, "", "", "Yes", "No keeps a reply out of the FAQ"),
 ]),
 ("TouchLog", "/Lists/TouchLog", "One row per manual touch. Created by the app, never edited.", [
   ("Title", T, "Yes", "", "", "The reason's words"),
   ("BranchCode", T, "Yes", "Yes", "", ""),
   ("Reason", LK, "", "Lookup", "", "ReasonCodes, show Title. Restrict delete"),
   ("ReasonCode", T, "Yes", "Yes", "", ""),
   ("Step", CH, "Yes", "Yes", "", ", ".join(STEPS) + ". The same nine values as ReasonCodes"),
   ("Note", T, "", "", "", "One line, optional"),
   ("WeekStart", DT, "Yes", "Yes", "", "Monday of the week, 12:00 UTC"),
 ]),
 ("Decisions", "/Lists/Decisions", "Decisions the stewards keep. No app screen in the pilot.", [
   ("Title", T, "Yes", "", "", ""),
   ("BranchCode", T, "", "Yes", "", "Blank means the whole pilot. Validation: " + BLANK_OK),
   ("DecidedBy", PER, "", "", "", ""),
   ("Status", CH, "Yes", "Yes", "Proposed", "Proposed, Made, Superseded"),
   ("Due", DO, "", "Yes", "", "The CEO clears a blocker inside 48 hours"),
   ("Body", NOTE, "Yes", "", "", "The decision"),
   ("DecidedOn", DO, "", "", "", ""),
 ]),
 ("Risks", "/Lists/Risks", "Risks the stewards keep. No app screen in the pilot.", [
   ("Title", T, "Yes", "", "", ""),
   ("BranchCode", T, "", "Yes", "", "Same blank rule as Decisions"),
   ("OwnerRoleCode", T, "Yes", "Yes", "", ""),
   ("Status", CH, "Yes", "Yes", "Open", "Open, Watching, Closed"),
   ("Impact", CH, "Yes", "", "", "Low, Medium, High"),
   ("Due", DO, "", "", "", ""),
   ("Body", NOTE, "", "", "", ""),
 ]),
]

LIBRARIES = [
 ("Evidence", "/Evidence", "Program evidence only: a test result, a signed decision. Never a shipment document.", [
   ("TaskCode", T, "Yes", "Yes", "", "The helper flow sets it with the file"),
   ("BranchCode", T, "Yes", "Yes", "", ""),
   ("Kind", CH, "Yes", "", "", "File, Photo"),
 ]),
 ("TouchlessDrops", "/TouchlessDrops", "One file a week from the Touchless Engine. Owners add, members read.", []),
]

# ----------------------------------------------------------------- seeds
BRANCHES = [
  # BranchCode, Title, City, Country, Wave, CurrentGate, Active
  ("ALL", "Kinward Freight", "", "United States", "Pilot", "Booked", False),
  ("HOU-01", "Houston", "Houston", "United States", "Pilot", "Booked", True),
]

ROLES = [
  # RoleCode, Title, ShortName, HolderTitle, Mission, Custodian, Layer, IsDigital, IsExternal, SortRank
  ("CEO", "CEO", "CEO", "CEO", "Owns the number. Clears the road.", "", "Steering", False, False, 10),
  ("CTL", "Control Tower Lead", "Control Tower", "Control Tower Lead", "Runs the change like a shipment.", "", "Steering", False, False, 20),
  ("BM", "Branch Manager", "Branch Manager", "Branch Manager", "Owns the branch's touchless rate.", "", "Branch", False, False, 30),
  ("RATES", "Rates & Master Data", "Rates", "Rates & Master Data", "The only one who creates a rate or a customer record.", "", "Branch", False, False, 40),
  ("CHAMP", "Champions", "Champions", "Champion", "First to try, first to teach.", "", "Branch", False, False, 50),
  ("CW", "CargoWise Specialist", "CargoWise", "CargoWise Specialist", "Turns the biggest reasons for manual work into rules.", "", "Build", False, False, 60),
  ("IT", "IT & Integration", "IT", "IT & Integration", "Keeps every lane to customers and carriers open and secure.", "", "Build", False, False, 70),
  ("AI", "AI Intake Agent", "AI Intake", "AI Intake Agent", "Reads what comes in. Hands a human only what needs one.", "IT", "Operations", True, False, 80),
  ("OPS", "Operators", "Operators", "Operator", "Work only what is stuck. Type nothing twice.", "", "Operations", False, False, 90),
  ("FIN", "Finance & Billing", "Finance", "Finance & Billing", "Invoices when the status says so. Matches costs automatically.", "", "Operations", False, False, 100),
  ("CUST", "Customers", "Customers", "Customers", "They keep ordering the way they like. Kinward Freight stops retyping.", "OPS", "Outside", False, True, 110),
  ("CARR", "Carriers", "Carriers", "Carriers", "Rates, schedules and status arrive by wire wherever they can.", "IT", "Outside", False, True, 120),
]

REASONS = [
  # Code, Title, Step, Owner
  ("IN01", "Required order data missing", "Order intake", "OPS"),
  ("IN02", "Document unreadable", "Order intake", "OPS"),
  ("IN03", "Extraction uncertain", "Order intake", "IT"),
  ("IN04", "Intake mapping missing", "Order intake", "IT"),
  ("IN05", "Possible duplicate order", "Order intake", "IT"),
  ("MD01", "Master record missing", "Order intake", "RATES"),
  ("MD02", "Master record conflict", "Order intake", "RATES"),
  ("RT01", "Rate missing or expired", "Rate", "RATES"),
  ("RT02", "Rate terms incomplete", "Rate", "RATES"),
  ("RT03", "Rate amendment conflict", "Rate", "RATES"),
  ("BK01", "Booking needs a person", "Carrier booking", "OPS"),
  ("DC01", "Document data conflict", "Documents", "OPS"),
  ("ST01", "Status missing or late", "Status", "IT"),
  ("CU01", "Customs review required", "Customs data", "OPS"),
  ("BL01", "Invoice validation failed", "Invoice", "FIN"),
  ("BL02", "Cost outside tolerance", "Cost match", "FIN"),
  ("SY01", "Connection unavailable", "Any step", "IT"),
  ("WF01", "Workflow rule gap", "Any step", "CW"),
  ("EX01", "Approved special handling", "Any step", "BM"),
  ("OT01", "Other reason", "Any step", "CTL"),
]

MILESTONES = [
  # Title, Code, GateDay, TargetTotal, TargetGC, TargetNote
  ("Booked", "BOOKED", 0, "", "", ""),
  ("Picked up", "PICKEDUP", 20, "", "", "Baseline"),
  ("In Transit", "INTRANSIT", 60, "40%", "55%", "Guide"),
  ("Arrived", "ARRIVED", 90, "55%", "72%", "Guide"),
  ("Delivered", "DELIVERED", 120, "68%", "84%", ""),
  ("Proof of Delivery", "POD", 365, "95%", "", "Standard products"),
]

Y, N = True, False
# Owner, Title, Notes (one line), Milestone code, Due day, ProofRequired, ProofHint, Asked-by role
TASKS = [
 ("CEO", "Book the pilot", "Name the pilot branch and give the Control Tower Lead a full-time mandate.", "BOOKED", 0, Y, "Signed mandate and role assignment", "CTL"),
 ("CEO", "State the promise", "Explain the targets and how people move from routine work to exceptions.", "BOOKED", 0, Y, "Approved staff message", "CTL"),
 ("CEO", "Accept the starting number", "Review the baseline, scope and measurement rules before judging progress.", "PICKEDUP", 20, Y, "Recorded acceptance or correction request", "CTL"),
 ("CEO", "Clear the next roadblock", "Review the Day 60 gate and decide escalated issues within 48 hours.", "INTRANSIT", 60, N, "Decision log with owner and deadline", "CTL"),
 ("CEO", "Check the arrival evidence", "Review the two sprint results and the remaining gap to the targets.", "ARRIVED", 90, Y, "Gate decision and any recovery instruction", "CTL"),
 ("CEO", "Release or hold the next wave", "Decide Go or No-Go against the 68% total and 84% general cargo targets and the quality checks.", "DELIVERED", 120, Y, "Signed decision, scope and conditions", "CTL"),

 ("CTL", "File the route", "Publish gate dates, named role holders and the escalation route.", "BOOKED", 0, Y, "Approved pilot plan", "CEO"),
 ("CTL", "Agree what counts", "Fix the eight-step definition, cutoff, exclusions and weekly reporting rules.", "PICKEDUP", 10, Y, "Measurement contract approved by the CEO and the branch", "CEO"),
 ("CTL", "Publish the baseline", "Issue the first reconciled weekly view and start the Friday backlog review.", "PICKEDUP", 20, Y, "Baseline pack and review record", "CEO"),
 ("CTL", "Rank the reasons", "Use coded touches to propose the next sprint and prepare the AI intake buy-or-build decision.", "INTRANSIT", 60, N, "Ranked backlog and decision brief", "CEO"),
 ("CTL", "Prove two sprints", "Bring tested releases, adoption evidence and open risks to the Day 90 gate.", "ARRIVED", 90, Y, "Sprint evidence and gate pack", "CEO"),
 ("CTL", "Pack the next wave", "Submit the Day 120 result, the exceptions and a proposed route in three or four waves.", "DELIVERED", 120, Y, "Rollout recommendation and gate pack", "CEO"),

 ("BM", "Name the branch crew", "Confirm role holders, deputies and one or two champions per team.", "BOOKED", 0, Y, "Role roster", "CTL"),
 ("BM", "Start the morning check", "Hold the 10-minute stand-up and route today's blockers to an owner.", "PICKEDUP", 5, N, "", "CTL"),
 ("BM", "Check every touch has a reason", "Compare sampled manual work with the coded log and repair the gaps.", "PICKEDUP", 20, N, "Reconciliation of sampled manual work against the log", "CTL"),
 ("BM", "Put the intake route to work", "Confirm each pilot customer has an approved intake lane in CargoWise.", "INTRANSIT", 60, N, "Coverage summary; the customer mapping stays in CargoWise", "CTL"),
 ("BM", "Test the flow on a busy day", "Check staffing, exception queues and the two sprint releases with the champions.", "ARRIVED", 90, Y, "Signed readiness findings", "CTL"),
 ("BM", "Hand over a working branch", "Confirm sustained use, cover and unresolved service risks.", "DELIVERED", 120, Y, "Branch acceptance or documented hold", "CTL"),

 ("RATES", "Set the rate desk rules", "Confirm the authorized rate and master-data owner and deputy.", "BOOKED", 0, Y, "Approved responsibility and access record", "BM"),
 ("RATES", "Find the data gaps", "Identify expired rates, missing charges and duplicate records in the pilot scope.", "PICKEDUP", 20, Y, "Issue counts and cleanup plan, no rate or customer data", "BM"),
 ("RATES", "Put pilot rates in CargoWise", "Load approved rates with validity, scope and surcharge rules before use.", "INTRANSIT", 45, Y, "Acceptance summary; the rates themselves stay in CargoWise", "BM"),
 ("RATES", "Check the rate lanes", "Validate a feed, an API or an AI-read sheet against the approved source terms.", "INTRANSIT", 60, N, "Comparison of a feed or sheet against the source terms", "BM"),
 ("RATES", "Close repeat data faults", "Fix the recurring rate and master-data causes found in both sprints.", "ARRIVED", 90, N, "Change references and retest summary", "BM"),
 ("RATES", "Prove the rate rule holds", "Verify that quoted pilot rates are valid and held in CargoWise.", "DELIVERED", 120, Y, "Coverage and exceptions report, no copied rates", "CTL"),

 ("CHAMP", "Walk your desk", "Open Teams on desktop and phone and check that the right program tasks appear.", "BOOKED", 3, N, "", "BM"),
 ("CHAMP", "Teach the first four actions", "Show a colleague My Desk, Mark delivered, Ask a role and Log a touch.", "PICKEDUP", 15, Y, "Training checklist", "BM"),
 ("CHAMP", "Test the first release", "Run the agreed normal path and the exception cases before release.", "INTRANSIT", 50, Y, "Test results and open defects", "CW"),
 ("CHAMP", "Report the daily friction", "Bring repeated taps, unclear labels and workarounds to the weekly champions' call.", "INTRANSIT", 60, N, "Friction records and suggested fixes", "BM"),
 ("CHAMP", "Check the second sprint at the desk", "Ask colleagues to show the changed flow without coaching.", "ARRIVED", 90, N, "Observed results", "BM"),
 ("CHAMP", "Prepare the next crew", "Build the short teach-back pack for branches that may join after Day 120.", "DELIVERED", 115, Y, "Approved guide and rehearsal record", "CTL"),

 ("CW", "Map the eight steps", "Map order intake through cost match to the CargoWise records and events that show them.", "BOOKED", 5, Y, "Field and event mapping, with known gaps", "CTL"),
 ("CW", "Make touches visible", "Test how manual work and automated outcomes can be told apart in the exports.", "PICKEDUP", 20, Y, "Measurement test, including the cases it cannot tell", "CTL"),
 ("CW", "Build the first fixes", "Turn the highest-value approved reasons into workflows and validations.", "INTRANSIT", 60, N, "Tested change records and rollback steps", "CTL"),
 ("CW", "Deliver the second sprint", "Release the next approved fixes after champion and owner acceptance.", "ARRIVED", 90, Y, "Release log and acceptance results", "CTL"),
 ("CW", "Check for side effects", "Review incidents and rework after each release and resolve regressions.", "DELIVERED", 105, Y, "Incident review and retest results", "CTL"),
 ("CW", "Hand over the rulebook", "Document production rules, monitoring and recovery for the next wave.", "DELIVERED", 120, Y, "Maintained rulebook and handover acceptance", "CTL"),

 ("IT", "Open the Teams door", "Confirm existing licenses, access groups and the standard-connector design.", "BOOKED", 5, Y, "Tenant check and approved access plan", "CTL"),
 ("IT", "Put the cockpit on duty", "Test the lists, the app, the reminders and phone use with the build kit test plan.", "PICKEDUP", 20, Y, "Test record from the build kit", "CTL"),
 ("IT", "Monitor the first direct lanes", "Prove acknowledgments, duplicate protection, alerts and recovery on selected connections.", "INTRANSIT", 55, Y, "Connection tests and recovery drill, no customer data", "CTL"),
 ("IT", "Bring the AI intake choice", "Present buy-or-build options, total cost and the eAdaptor acceptance requirements.", "INTRANSIT", 60, Y, "Decision paper; no purchase is implied", "CTL"),
 ("IT", "Prove the fallback", "Run an outage and a recovery without losing or duplicating work.", "ARRIVED", 90, Y, "Drill record and closed corrective actions", "CTL"),
 ("IT", "Accept the support handover", "Confirm Kinward Freight ownership, deputies, monitoring and a route for incidents.", "DELIVERED", 120, Y, "Operational handover and open-risk list", "CTL"),

 ("IT", "AI Intake · Declare the intake boundary", "List supported documents, required fields and the actions reserved for people.", "BOOKED", 10, Y, "Service specification approved by a person", "CTL"),
 ("IT", "AI Intake · Read the trial pack", "Extract an approved test set and show errors and uncertain fields.", "PICKEDUP", 20, Y, "Field-level test results, anonymized", "CTL"),
 ("IT", "AI Intake · Stop guessing", "Route missing or conflicting values to a person without changing master data.", "INTRANSIT", 50, Y, "Exception-path test accepted by Operators", "CTL"),
 ("IT", "AI Intake · Prove the CargoWise handoff", "Show an authorized eAdaptor handoff and duplicate protection in a safe test environment.", "INTRANSIT", 60, Y, "Test acceptance; depends on the selected tool", "CTL"),
 ("IT", "AI Intake · Leave a trace", "Show source reference, proposed values, human review and resulting action in the approved system.", "ARRIVED", 90, Y, "Audit-trail acceptance; the records stay outside the Control Tower", "CTL"),
 ("IT", "AI Intake · Report what still needs people", "Compare extraction accuracy and review share with the accepted baseline.", "DELIVERED", 120, Y, "Measured service report, or a documented hold", "CTL"),

 ("OPS", "Check your working queue", "Confirm that shipment exceptions stay in CargoWise and program tasks appear in Teams.", "BOOKED", 5, N, "", "BM"),
 ("OPS", "Give each touch a reason", "Use the agreed code whenever work needs a person.", "PICKEDUP", 20, Y, "Sampled logging reconciliation", "BM"),
 ("OPS", "Review the flagged fields", "Correct uncertain intake fields in the approved work queue without retyping the whole order.", "INTRANSIT", 60, N, "Observed test accepted by the branch", "BM"),
 ("OPS", "Try the new rules", "Test normal work, missing information and conflicting values with the champions.", "ARRIVED", 85, N, "Pass/fail results", "CW"),
 ("OPS", "Route repeat trouble", "Report recurring exceptions to the owning role and keep the customer conversation in the approved system.", "ARRIVED", 90, N, "Issue references and owner acknowledgment", "BM"),
 ("OPS", "Prove the desk can run", "Show the released flow and the recovery path without a trainer beside you.", "DELIVERED", 120, Y, "Champion-observed teach-back", "BM"),

 ("FIN", "Set the billing checks", "Define invoice triggers, cost tolerances and human approval limits.", "BOOKED", 10, Y, "Authorized rules; financial details stay in CargoWise", "CTL"),
 ("FIN", "Measure the starting lag", "Establish invoice lag, automatic cost match rate and open evidence gaps.", "PICKEDUP", 20, Y, "Reconciled aggregate baseline", "CTL"),
 ("FIN", "Test the invoice trigger", "Check that an eligible status produces the right invoice action in CargoWise.", "INTRANSIT", 60, N, "End-to-end test without financial details", "CTL"),
 ("FIN", "Test both sides of tolerance", "Confirm matching inside tolerance and a human queue outside it.", "ARRIVED", 80, Y, "Approved boundary-case results", "CTL"),
 ("FIN", "Reconcile the closed loop", "Check issued invoices, accrual matches and exceptions after both sprints.", "ARRIVED", 90, Y, "Aggregate reconciliation and correction owners", "CTL"),
 ("FIN", "Accept billing for the next wave", "Confirm controls, observed lag and match rate, and open financial risks.", "DELIVERED", 120, Y, "Finance acceptance or documented hold", "CTL"),

 ("OPS", "Customers · Confirm the order route", "Agree the current intake lane and required information with the Kinward Freight contact.", "BOOKED", 10, Y, "Internal coverage summary", "BM"),
 ("OPS", "Customers · Try a sample order", "Provide an authorized sample through the agreed lane for a controlled test.", "PICKEDUP", 20, N, "Test outcome without customer data", "IT"),
 ("OPS", "Customers · Fill the missing fields", "Confirm what information is needed before an order can move.", "INTRANSIT", 40, N, "Accepted field checklist", "BM"),
 ("OPS", "Customers · Check the chosen lane", "Where agreed, test EDI, API or portal intake; otherwise validate the email lane.", "INTRANSIT", 60, Y, "Customer acceptance, held in the source system", "IT"),
 ("OPS", "Customers · Check the response", "Confirm that acknowledgments and requests for missing information are useful.", "ARRIVED", 90, N, "Feedback without customer data, with a correction owner", "BM"),
 ("OPS", "Customers · Confirm the ongoing route", "Agree the operating contact and the fallback for the next stage.", "DELIVERED", 120, Y, "Readiness summary and source reference", "BM"),

 ("IT", "Carriers · Name the available lanes", "Confirm available rate, booking and status interfaces and an operational fallback.", "BOOKED", 10, Y, "Capability summary and dependency owner", "CTL"),
 ("IT", "Carriers · Supply a test rate", "Make an approved sample feed or sheet available for controlled validation.", "PICKEDUP", 20, N, "Receipt and test outcome; rates stay in CargoWise", "RATES"),
 ("IT", "Carriers · Check amendments and dates", "Validate effective dates, surcharges and change handling with the rate owner.", "INTRANSIT", 45, N, "Rate-owner acceptance summary", "RATES"),
 ("IT", "Carriers · Prove the return message", "Test booking acknowledgment and status mapping on the selected lane.", "INTRANSIT", 60, N, "Message tests or a documented capability gap", "CTL"),
 ("IT", "Carriers · Test a broken connection", "Agree how delayed messages, duplicates and outages are recovered.", "ARRIVED", 90, Y, "Jointly accepted recovery outcome", "CTL"),
 ("IT", "Carriers · Confirm service readiness", "Confirm supported scope, monitoring contacts and open gaps for the rollout.", "DELIVERED", 120, Y, "Lane-readiness record", "CTL"),
]

# Question, Answer, owning role
FAQ = [
 ("What is the Control Tower for?", "It runs the change: your program tasks, questions, blockers and weekly progress. CargoWise runs the freight.", "CTL"),
 ("Where do I start?", "Open the Control Tower in Teams. My Desk shows your role's work first.", "CHAMP"),
 ("What do Booked, In Transit and Delivered mean?", "A program task is Booked when it lands on your desk, In Transit once work has started, and Delivered when it is finished. The six gates measure the whole program, not one task.", "CTL"),
 ("What does Delivered record?", "Your name, the time and any evidence you added. If it was a mistake, tap Undo within five seconds, or Reopen under Delivered today.", "CTL"),
 ("Do I need evidence for every program task?", "No. Add evidence only where the task asks for it.", "CTL"),
 ("Where do shipment documents and rates go?", "In CargoWise and the approved operational systems. Never in the Control Tower.", "CW"),
 ("Who answers my question?", "Choose a role. Its holder or deputy answers; you do not need to find the right person.", "CTL"),
 ("Does every answer become an FAQ?", "Yes, unless the person answering switches Add to FAQ off. Never put customer, shipment or rate details in a question or an answer.", "CTL"),
 ("What if I cannot open my program task?", "Ask IT & Integration. Give the task title and the error, without customer information.", "IT"),
 ("What happens when a question passes 48 hours?", "It is marked Escalated and the Control Tower follows up. The role it was sent to still replies.", "CTL"),
 ("What is the touchless rate?", "The share of process steps completed without manual work, measured by branch, product and week.", "CTL"),
 ("Which steps count?", "Order intake, rate, carrier booking, documents, status, customs data, invoice and cost match.", "CW"),
 ("Is a touchless step a touchless shipment?", "No. A shipment can have automated steps and manual ones. The rate counts steps.", "CTL"),
 ("What are we aiming for?", "Day 120: 68% total and 84% in general cargo. Day 365: 95% in standard products. Project logistics is measured on its own.", "CEO"),
 ("What happens when evidence is missing?", "A step the data cannot prove counts as manual, and the gap gets an owner.", "CW"),
 ("When do I log a touch?", "Whenever you step in by hand. Pick the main cause and keep the freight details in CargoWise.", "BM"),
 ("Does a required check count as a manual touch?", "Yes. Log the real cause, such as Customs review required. A necessary check is still a manual step.", "OPS"),
 ("What if no code fits?", "Choose Other reason and add a short note without shipment, customer or rate data.", "CTL"),
 ("Can I quote from a carrier sheet that is not in CargoWise?", "No. A rate that is not in CargoWise is not sold. Ask Rates & Master Data to load it first.", "RATES"),
 ("Can the AI change rates or master data?", "No. It prepares and flags. People approve.", "RATES"),
 ("What happens when the AI is unsure?", "The field goes to a person for review. The AI does not guess.", "OPS"),
 ("Do customers have to use a new portal?", "No. EDI or API, portal, or email with PDF or Excel all work. Each route needs a tested handoff.", "IT"),
 ("What if a direct lane is down?", "Use its recovery procedure, log the manual touch, and let IT restore and reconcile the lane.", "IT"),
 ("Which code for a PDF we cannot read?", "IN02 · Document unreadable. Ask for a legible copy and keep the document in CargoWise.", "OPS"),
 ("Who checks an invoice difference?", "Finance & Billing, for differences outside the tolerance.", "FIN"),
 ("Who hears about a blocker?", "The owning role first. An unresolved blocker goes up the same day; the CEO decides within 48 hours.", "BM"),
 ("What happens after Day 120?", "The CEO makes the Go or No-Go call. Then the next branches join in waves, trained by champions.", "CEO"),
]

ROLEHOLDER_TEMPLATE = [
  # BranchCode, RoleCode, note
  ("ALL", "CEO", "Company role"),
  ("ALL", "CTL", "Company role. The flow owner"),
  ("HOU-01", "BM", ""),
  ("HOU-01", "RATES", "Name a deputy too, with Primary = No"),
  ("HOU-01", "CHAMP", "One or two per team; one is Primary"),
  ("ALL", "CW", "Assumption: company role. Use HOU-01 if the specialist sits in the branch"),
  ("ALL", "IT", "Assumption: company role"),
  ("HOU-01", "OPS", "Every operator gets a row; one is Primary"),
  ("HOU-01", "FIN", ""),
]


# ----------------------------------------------------------------- structure for the setup script (BK09)
CHOICES = {
    ("Branches", "Wave"): ["Pilot", "Wave 1", "Wave 2", "Wave 3", "Wave 4"],
    ("Branches", "CurrentGate"): GATES,
    ("Roles", "Layer"): ["Steering", "Branch", "Build", "Operations", "Outside"],
    ("ReasonCodes", "Step"): STEPS,
    ("TouchLog", "Step"): STEPS,
    ("Tasks", "Status"): ["Booked", "In Transit", "Delivered"],
    ("Questions", "Status"): ["Open", "Answered", "Escalated"],
    ("Decisions", "Status"): ["Proposed", "Made", "Superseded"],
    ("Risks", "Status"): ["Open", "Watching", "Closed"],
    ("Risks", "Impact"): ["Low", "Medium", "High"],
    ("Evidence", "Kind"): ["File", "Photo"],
}
VALIDATION = {
    ("Branches", "BranchCode"): (CODE_RULE.format(c="BranchCode", a=2, b=12), "Use 2 to 12 capitals, no spaces."),
    ("Roles", "RoleCode"): (CODE_RULE.format(c="RoleCode", a=2, b=12), "Use 2 to 12 capitals, no spaces."),
    ("ReasonCodes", "Code"): (CODE_RULE.format(c="Code", a=3, b=24), "Use 3 to 24 capitals, no spaces."),
    ("Decisions", "BranchCode"): (BLANK_OK, "Blank, or up to 12 capitals without spaces."),
    ("Risks", "BranchCode"): (BLANK_OK, "Blank, or up to 12 capitals without spaces."),
}
LOOKUPS = {  # (list, column): (target list, restrict delete)
    ("RoleHolders", "Branch"): ("Branches", True),
    ("RoleHolders", "Role"): ("Roles", True),
    ("Tasks", "Branch"): ("Branches", True),
    ("Tasks", "OwnerRole"): ("Roles", False),
    ("Answers", "QuestionLink"): ("Questions", True),
    ("TouchLog", "Reason"): ("ReasonCodes", True),
}
# list, view, default, filter (operator, column, value, value type) or None, sort [(column, ascending)], columns
VIEWS = [
    ("Branches", "All Items", True, None, [("Title", True)], ["Title", "BranchCode", "Wave", "CurrentGate", "Active", "GoLive"]),
    ("Roles", "All Items", True, None, [("SortRank", True)], ["Title", "RoleCode", "ShortName", "Layer", "SortRank"]),
    ("ReasonCodes", "All Items", True, None, [("SortRank", True)], ["Title", "Code", "Step", "OwnerRoleCode", "Active"]),
    ("Milestones", "All Items", True, None, [("GateDay", True)], ["Title", "Code", "GateDay", "TargetTotal", "TargetGC", "TargetNote"]),
    ("RoleHolders", "Holders", True, None, [("BranchCode", True), ("RoleCode", True)], ["Title", "BranchCode", "RoleCode", "PersonEmail", "IsPrimary", "ActiveFrom", "ActiveTo"]),
    ("Tasks", "Open", True, ("Neq", "Status", "Delivered", "Choice"), [("Due", True)], ["Title", "TaskCode", "BranchCode", "OwnerRoleCode", "Status", "Due", "Created"]),
    ("Tasks", "Delivered", False, ("Eq", "Status", "Delivered", "Choice"), [("Created", False)], ["Title", "TaskCode", "BranchCode", "OwnerRoleCode", "Status", "Due", "Created"]),
    ("Questions", "Waiting", True, ("Neq", "Status", "Answered", "Choice"), [("Due", True)], ["Title", "BranchCode", "ToRoleCode", "Status", "Due", "Created"]),
    ("Questions", "Answered", False, ("Eq", "Status", "Answered", "Choice"), [("Created", False)], ["Title", "BranchCode", "ToRoleCode", "Status", "Due", "Created"]),
    ("Answers", "FAQ", True, ("Eq", "InFAQ", "1", "Boolean"), [("Created", False)], ["Title", "QuestionTitle", "RoleCode", "InFAQ", "Created"]),
    ("TouchLog", "Recent", True, None, [("Created", False)], ["Title", "BranchCode", "ReasonCode", "Step", "WeekStart", "Created"]),
    ("Decisions", "All Items", True, None, [("Title", True)], ["Title", "BranchCode", "Status", "Due", "Created"]),
    ("Risks", "All Items", True, None, [("Title", True)], ["Title", "BranchCode", "OwnerRoleCode", "Status", "Impact", "Due"]),
]
PERMISSIONS = [  # members' level per list; owners keep Full Control
    ("Read", ["Branches", "Roles", "ReasonCodes", "Milestones", "RoleHolders", "Decisions", "Risks", "TouchlessDrops"]),
    ("Work", ["Tasks", "Questions", "Answers"]),
    ("Log", ["TouchLog", "Evidence"]),
]
LEVELS = {  # copy Contribute, remove only these rights
    "Work": ["DeleteListItems", "DeleteVersions"],
    "Log": ["EditListItems", "DeleteListItems", "DeleteVersions"],
}
VERSIONS = {"list": 50, "library": 100}


def checks():
    codes = {r[0] for r in ROLES}
    assert len(ROLES) == 12 and len(REASONS) == 20 and len(MILESTONES) == 6
    assert len(TASKS) == 72, len(TASKS)
    assert len(FAQ) == 27, len(FAQ)
    for t in TASKS:
        assert t[0] in codes and t[7] in codes, t
        assert t[3] in {m[1] for m in MILESTONES}, t
        assert 0 <= t[4] <= 120, t
        for s in t[1:3] + (t[6],):
            assert '"' not in s, t
        assert len(t[1]) <= 255
    for f in FAQ:
        assert f[2] in codes and '"' not in f[0] + f[1], f
    for r in REASONS:
        assert r[2] in STEPS and r[3] in codes
    for name, _, _, cs in LISTS + LIBRARIES:
        names = {c[0] for c in cs}
        for c in cs:
            if c[1] in (LK, PER):
                assert c[0] + "Id" not in names, f"{name}: {c[0]} would collide with {c[0]}Id"
    allcols = {name: {c[0] for c in cs} | {"Title", "Created", "Name"} for name, _, _, cs in LISTS + LIBRARIES}
    for v in VIEWS:
        for col in v[5] + [o[0] for o in v[4]] + ([v[3][1]] if v[3] else []):
            assert col in allcols[v[0]], (v[0], v[1], col)
    for (lst, col), _ in list(CHOICES.items()) + list(VALIDATION.items()) + list(LOOKUPS.items()):
        assert col in allcols[lst], (lst, col)
    for name, _, _, cs in LISTS + LIBRARIES:
        for c in cs:
            if c[1] == CH:
                ch = CHOICES[(name, c[0])]
                assert c[5].startswith(", ".join(ch)), (name, c[0])
                assert c[4] == "" or c[4] in ch, (name, c[0])
            if c[1] == LK:
                assert (name, c[0]) in LOOKUPS, (name, c[0])
                assert (c[3] == "Lookup") == LOOKUPS[(name, c[0])][1], (name, c[0])
            if (name, c[0]) in VALIDATION and "Validation:" in c[5]:
                assert VALIDATION[(name, c[0])][0] in c[5], (name, c[0])
    for name, _, _, _ in LISTS:
        assert sum(1 for v in VIEWS if v[0] == name and v[2]) == 1, name
    assert len({t[1] for t in TASKS}) == len(TASKS), "task titles must be unique"
    for f in FAQ:
        assert len(f[0]) <= 255 and len(f[1]) <= 255, f
    per_role = {}
    for t in TASKS:
        per_role[t[0]] = per_role.get(t[0], 0) + 1
    return per_role


if __name__ == "__main__":
    print(checks())
