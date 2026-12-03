# Kinward Freight Control Tower · Build Kit v4

Gandolfi Insight · Prepared for Kinward Freight's IT · Nov. 26, 2026

This kit lets Kinward Freight's IT build the Control Tower pilot without us. It holds every list, screen, formula, flow, report query and script, in the order they are built. The pilot runs on Microsoft 365 standard. The one purchase may be Power BI Pro for up to four people.

The paper "Run It Like a Shipment" says why. The prototype (exhibit B) shows what. This kit says how.

Version 4 keeps what the pilot does and rebuilds how the kit holds together. The setup shows a plan of every change before it makes one, and signs in through the browser. One model writes the list pages, the contract and the seed files, and a check proves they agree. The engine leaves a manifest that ties each rate to its exports. Flows claim a task before they post and release it when the post fails. The cockpit's clock follows daylight saving time, and a weekly file counts as a whole or not at all. A new part, BK10, is the code standard every file meets; BK11 is the handover. Release 4.0.1 carries the second review round, CT10 and CT11; release 4.0.2 the third, CT12 and CT13. Section 6 lists the changes; sections 7 and 8 keep the records of versions 3 and 2.

---

## 1. What is in the kit

| File | Part | For |
|---|---|---|
| BK00_README.md | This page: order, rules, decisions | Everyone |
| BK01_SharePoint.md | Team, site, eleven lists, two libraries, permissions, views | IT |
| BK02_Starter_Content.md and seven `data/BK02_seed_*.csv` | 72 starter tasks, 27 FAQ, 20 reason codes, roles, gates; the Starter Load app as the fallback | IT with the Control Tower Lead |
| BK03_App.md | The canvas app: five screens, every formula, every string | IT |
| BK04_Flows.md | Six program flows and the evidence helper, with what happens when a step fails | IT, owned by the Control Tower Lead |
| BK05_PowerBI_Cockpit.md and BK05_PowerBI_Theme.json | The CEO cockpit: queries, model, measures, page, refresh, Teams tab | Report author |
| BK06_Touchless_Engine.md, `control_tower/touchless`, `data/BK06_touchless_config.json`, two `data/BK06_SAMPLE_*.csv` | The weekly measurement from CW1 exports | CargoWise Specialist, IT |
| BK07_Test_Plan.md | Twenty-eight tests and five walk-throughs before go-live | IT, Champions |
| BK08_Rollout_to_Dataverse.md | The road after Day 120: the licence decision, the waves | Control Tower Lead, CEO, IT |
| BK09_Setup.md, `control_tower/setup`, `data/BK09_contract.json` | The setup: BK01 §3 to §7 and Part 2 in one run, plan first, and every later branch | IT, with the Control Tower Lead signed in |
| BK10_Code_Standard.md | The fourteen rules the kit meets, and the evidence for each | IT, reviewers |
| BK11_Handover.md | The binding sheet, monthly export, restore rehearsal | IT, Control Tower Lead |
| `control_tower/kit` | The one model behind BK01, BK02, the contract and the seed files; `python -m control_tower.kit check`. And `python -m control_tower.kit verify`, which checks every unpacked file against the release record | Whoever changes the kit; IT after unpacking |
| `tests/` | 69 tests: the setup against a stand-in for SharePoint, the engine against the sample week, the release check | IT |
| `pyproject.toml`, `CHANGELOG.md`, `RELEASE_4.0.2.md` | Version 4.0.2, the checker settings, the change record, and the size and SHA-256 of every file of this release | IT |

Keep the folder as it comes in the versioned ZIP (decision E5). Every command runs in this folder, the one that holds `control_tower` and `data`. Python 3.12 or newer, no package to install. The first command after unpacking is `python -m control_tower.kit verify`: it checks every file against `RELEASE_4.0.2.md`.

## 2. The build, in order

*Assumption — plan.* Day 0 is the CEO's mandate. The paper's motion asks for go-live by Day 20.

| Days | Part | What | Who |
|---|---|---|---|
| 0 to 5 | BK01 §1–2 | Tenant check, team, site | IT & Integration |
| 3 to 8 | BK09 | The setup on a test team, then on the Control Tower team: plan, YES, then lists, libraries, permissions, views and the starter content in one run. By hand instead: BK01, then BK02 | IT with the Control Tower Lead |
| 6 to 14 | BK03 | The app, then the Teams tab. Build the helper flow SaveEvidence (BK04 §9) before the evidence formulas | IT |
| 10 to 14 | BK04 | The flows, switched on after BK02 | IT; owner: Control Tower Lead |
| 10 to 16 | BK05 | The cockpit and its tab in Stewards | Report author |
| 5 to 20 | BK06 | Exports, config, baseline runs | CargoWise Specialist |
| 15 to 19 | BK07 | Tests and walk-throughs | IT, Champions, one tester per role |
| 17 to 19 | BK11 | Binding sheet, first export, restore rehearsal | IT |
| 20 | | Go-live: the gate Picked up | Control Tower Lead |

## 3. Eleven rules

1. **One door: Teams.** The app is a tab in General. The cockpit is a tab in the private channel Stewards.
2. **CargoWise holds the freight, Microsoft 365 holds the program.** No shipment, rate or customer data in any list, file or post.
3. **Microsoft 365 standard only.** A canvas app, SharePoint lists, Power Automate with standard connectors, Power BI. No premium connector, no Dataverse for Teams, no Access, no gateway.
4. **Text codes are the keys.** Names may change. Codes never do.
5. **A delegation warning is a failed build.**
6. **Delivered in one tap, a touch in two, a question in three.**
7. **Words carry status. Colour only helps.**
8. **Never overwrite.** A correction is a new file: `_v2`, `_v3`.
9. **The rate comes from the weekly file only.** The app never computes it. The Monday post never repeats it.
10. **One app for every branch.** Every pilot member can read every program row; nothing in them is confidential freight data. A new branch is data, not a copy. Row-level security comes only with Dataverse, if the Day 120 gate chooses it (BK08).
11. **Every rule has evidence.** BK10 lists what proves each rule, who checks it and when. Gandolfi Insight checks the files; Kinward Freight checks the running system.

## 4. What decides when two sources differ

This kit is the build. Between its own files, the model in `control_tower/kit` decides: it writes BK01, BK02, the contract and the seed files, and `python -m control_tower.kit check` fails if any of them was edited by hand. For code, BK10 decides. Where the kit is silent: CT01 v3, then Blueprint v1, then CT01 v2, then CT01 v1. For screens and words: the approved prototype v2 and CT02. For content: CT03 with the Blueprint's corrections.

Decided earlier and built in here: the Blueprint (Tor A), the prototype v2 with its words, EX-1 for the FAQ search and the library name Evidence (Tor B), every point CT05 and CT01 v3 asked the kit to carry, and the twelve findings of the review CT07 (section 7).

## 5. Decisions taken in this kit

| # | Decision | Changes | Why |
|---|---|---|---|
| BK-1 | Every column has one name: the display name equals the internal name | CT01 v2's display names such as "Branch code" | Power Apps formulas use display names, flows and Power BI internal names. One name removes a whole class of build errors |
| BK-2 | SortOrder becomes SortRank; Milestones' Day becomes GateDay | CT01 v2 names | SortOrder is a Power Fx keyword and Day a function. The names would clash in formulas |
| BK-3 | TaskCode is indexed, not unique, and always `CT-` plus the item ID. The app writes it when a task first opens | CT01 v2 (unique) | A unique column allows only one blank row, which blocks the steward's form. The ID is unique anyway |
| BK-4 | Roles gets HolderTitle, Mission and CustodianRoleCode | Adds three text columns | The approved prototype shows "Operator asks Rates", a mission line on the Map and "Run by IT & Integration". Flow 2 needs HolderTitle |
| BK-5 | Task Due, TouchLog WeekStart and Branches GoLive are date and time at 12:00 UTC; a question is due exactly 48 hours after it is asked | Clarifies CT01 v2; GoLive since v2 | The day does not slip between time zones; the 48 hours stay 48 hours |
| BK-6 | New program tasks are booked by the Control Tower Lead in the Tasks list. The app does not create tasks | Clarifies CT01 v2 §8 | The approved prototype has no booking screen. Five screens stay five |
| BK-7 | On a phone, evidence is Photo or Link. File works from the desktop | Narrows CT05 A2 | Microsoft does not support uploading attachments in canvas apps in Teams on iOS or Android |
| BK-8 | Every flow posts in General, including "No holder" notices | CT01 v1 (to Stewards) | Teams flows cannot post to a private channel |
| BK-9 | Flow 4 mentions the holder of the asking role; if there is none, the person who booked the task | CT01 v1 ("the requester") | The starter tasks are booked by the person who loads them. The role is the real requester |
| BK-10 | No refresh flow. The cockpit refreshes eight times a day | CT01 v3 §8, CT05 A7 | One moving part less. Eight is the Pro limit. A file becomes visible after the next successful refresh; the night window from 20:30 to 06:30 is ten hours |
| BK-11 | Starter content goes in through a throwaway Starter Load app, before the flows exist | New | Lookup and person columns do not paste reliably, and live flows would post once per starter question |
| BK-12 | The starter FAQ has 27 entries: CT03's 25 in the approved wording, plus two from the prototype | Clarifies | The prototype added the 48-hour answer and the PDF code |
| BK-13 | The cockpit uses Segoe UI with the Kinward Freight colours | Exception to the styleguide | Power BI's font list has no Open Sans |
| BK-14 | Title is not indexed | CT01 v2 | SharePoint does not index it by default, and nothing filters on it |
| BK-15 | Ending an assignment is one edit: clear PersonEmail, set ActiveTo, set IsPrimary to No | Extends CT01 v3 §2 | The app and the flows then find only current holders, without a blank test |
| BK-16 | Besides the six program flows, one helper flow (SaveEvidence) stores evidence files | Names CT01 v3 §6 | The app cannot write a file into a library itself |
| BK-17 | The weekly file's Week value is `2026-W49`; a correction is `_v2`; the cockpit keeps the highest version | Clarifies | The header stays frozen; corrections never overwrite |
| BK-18 | The question views are Waiting and Answered | CT01 v2 (Open, Closed) | An escalated question is still unanswered |
| BK-19 | Holders of company roles (ALL) who are not stewards, such as IT, land on the pilot branch and get the branch switcher | New | Their tasks sit in the branch |
| BK-20 | The lookup in Answers is QuestionLink, not Question | BK01 v2, BK02 §4, BK03 | SharePoint's REST interface calls a lookup's ID `QuestionId`, and Answers already has a number column of that name. The clash can stop flows and Power BI from reading the list |
| BK-21 | The setup script builds SharePoint and loads the starter content; the Starter Load app becomes the fallback | BK-11 | One command does what BK01 and BK02 list step by step: 13 lists and libraries, 96 columns, 13 views, two levels, the rights on 13 lists, 166 rows. The same result on every run, safe to repeat, and the same command adds a branch. It needs an app registration without a secret (BK09 §2) |
| BK-22 | One app for all branches, also without Dataverse. A new branch is a row in Branches, its holders and its tasks | BK08 v2 §2 (a site and an app copy per wave branch) | One app, six flows and one cockpit to keep. The lists hold no freight, rate or customer data; members cannot delete; versions show every change |
| BK-23 | Every list keeps exactly the views of BK01 §7, with named columns. Roles and ReasonCodes sort by SortRank, Milestones by GateDay | BK01 v2 §7 | A hand build and the script give the same lists, and people read roles and gates in their real order |
| BK-24 | The setup plans before it applies: a plan file, YES, then only the planned changes. A change outside the plan stops the run | BK09 v3 (dry run and run as two commands) | IT sees every change before it happens, and a site that changed in between cannot be written blind (BK10 S2) |
| BK-25 | Sign-in through the browser with PKCE on `http://localhost`. Device code only with `--device-code` | BK09 v3 (device code) | Microsoft recommends blocking device code flow where it is not needed; many tenants do (decision E1) |
| BK-26 | One Python package, `control_tower`, with three commands: `setup`, `touchless`, `kit`. Python 3.12 or newer, standard library only | BK06 and BK09 v3 (single scripts, Python 3.9) | One install for IT, typed and checked code, no package to approve (decisions E3, E4) |
| BK-27 | One model writes BK01, BK02, the contract, the seed files and the samples. `kit check` regenerates them and fails on any difference | Generators outside the kit in v3 | Text and code cannot drift apart (BK10 S1) |
| BK-28 | The engine writes the audit and a manifest before the drop file, each through a temporary file; unknown config keys and oversized exports stop the run | BK06 v3 | A rate can always be traced to its exports, and the cockpit never sees half a week (decision E6, BK10 S9) |
| BK-29 | A flag that stops a second post is set first (the claim) and set back when the post fails (the release); every write rereads its row just before; BK04 §10 names the outcome and the repair of every failing step | BK04 v3 Flow 4 and Flow 3 | A failed post is retried and never silent. Rereading shrinks the window in which a newer change can be overwritten; it does not close it (BK-34) |
| BK-30 | Derived values are named formulas. The desk tests existence with LookUp, never with First, which SharePoint does not delegate. Every fallible step is its own value inside IfError. The Starter Load app adds only missing rows, checks every seed row, and reports success only then | BK03 and BK02 v3 | Empty states are right even before a gallery loads; a partial load is finished by a second tap (BK10 S10) |
| BK-31 | The cockpit converts to Central time with daylight saving. A weekly file is valid as a whole or refused as a whole, and the newest valid file per week and branch wins, by version, upload time and path. Measures show a number only for one branch, week and product. Red appears only for overdue | BK05 v3 (fixed UTC−6, arbitrary ties, row-level checks) | The date is right all year, a correction always wins the same way, and two files are never mixed (BK10 S12) |
| BK-32 | Handover is a binding sheet with technical IDs, a monthly export of app, helper, flows and report, a daily and weekly look, and a restore rehearsal of every component before Day 20 | BK08 v3 §5 (export only) | A lost app is a measured job, not a rebuild (decision E7, BK10 S13) |
| BK-33 | Flow 4 sweeps every five minutes for tasks delivered at least two minutes ago and not yet posted | BK04 4.0.0 (a run per change, two-minute delay, concurrency 1) | Power Automate keeps only a short queue of waiting runs; a burst of deliveries could lose posts. A sweep needs no queue of runs and tries again by itself. In normal operation the post comes two to seven minutes after the tap; the sweep promises no deadline and not exactly one post (decided at round 2; wording CT12 K6) |
| BK-34 | The simple conflict model: flows write with Update item after rereading the row; a change made in the second between read and write can be overwritten, and BK04 §10 names what repairs it | A conditional write through SharePoint's REST interface | Designer steps only, which Kinward Freight's IT can build and keep; the window is about a second and every case has a repair (decided at round 2) |
| BK-35 | The approved words of prototype v2 stand, the desk counts included. Two cockpit lines are new: "{n} weekly file(s) refused. The tiles show the last valid file." and "All gates reached.", both approved by Gandolfi Insight on Nov. 26, 2026 | BK03 and BK05 4.0.0, which had changed approved words | Approved words change only with a decision |
| BK-36 | The File button keeps the Attachments control outside a form, as Microsoft Learn's exercise does. Microsoft's reference for the control says upload works only inside a form. T6 decides on Kinward Freight's tenant; BK03 §8 has the form to build if it fails | BK03 4.0.1 ("Microsoft's documented route") | The two Microsoft pages disagree. The approved screen keeps its three doors, and a test, not a claim, decides (decided by Gandolfi Insight on Nov. 26, 2026; CT12 N5) |
| BK-37 | The refused-file line drops its second sentence, "The tiles show the last valid file.", when a refused file's week has no valid file | BK05 4.0.1 (both sentences always) | Then that week's tiles show "No file this week", and the second sentence would be false (decided by Gandolfi Insight on Nov. 26, 2026; CT12 K8) |

## 6. What changed in version 4

Version 4 follows the code standard BK10, agreed with the reviews CT08 and CT09 and approved at Tor E. The eleven defects BK10 §4 found in version 3 are fixed in the files; their runtime proof is open in BK10 §5.

| # | Defect in v3 | Where | Change |
|---|---|---|---|
| D1 | The log kept the device message with the live sign-in code | BK09 | Browser sign-in by default; any code on screen only; the log is filtered for tokens, codes and job numbers (BK-25) |
| D2 | When SharePoint could not convert Day 0, the script assumed UTC−6 | BK09 | It stops and names the setting (BK10 S3) |
| D3 | An unexpected error ended with code 1, like a run with problems | BK09 | Code 3, with the step named |
| D4 | A stopped run could leave a view without columns | BK09 | Columns are added before old ones go, then put in order, as one planned change |
| D5 | The generators lived outside the kit, with fixed paths, and nothing compared their output | `control_tower/kit` | BK-27 |
| D6 | Flow 4 set NotifySent before the post, so a failed post left the task silent | BK04 §6 | Claim and release: a failed post sets NotifySent back and the next sweep retries (BK-29, BK-33) |
| D7 | Flow 3 wrote the snapshot from its first read and could overwrite a newer answer | BK04 §5, also Flows 2 and 6 | Reread just before each write, a check for an existing answer, and Flow 6 as the repair; the remaining one-second window is named (BK-29, BK-34) |
| D8 | The cockpit's clock used a fixed UTC−6, wrong for about eight months a year | BK05 §3 | BK-31 |
| D9 | Two drop files of the same version tied arbitrarily; malformed rows reached the tiles | BK05 §4 | BK-31 |
| D10 | Empty states and gallery heights on the desk read AllItems, which holds only loaded rows | BK03 §7 | BK-30 |
| D11 | Each Starter Load button reported success even after a partial write | BK02 §4 | BK-30 |

New in version 4: the plan file (BK-24), the engine manifest (BK-28), the failure table in BK04 §10, BK10 and BK11, tests T23 to T27 (BK07). Unchanged: what the pilot does, every approved word (BK-35), the sample rates 80.6, 83.3 and 31.3, the frozen drop header, the exit codes.

### 4.0.1 · the second review round

Reviewer B reviewed the Python part (CT10, release yes with findings), Reviewer A the Power Platform part and the readability (CT11, release no, twelve findings). Every finding was checked against the files. Eighteen are fixed; one optional one stays as it is, with its reason.

| Finding | What it said | Decision |
|---|---|---|
| CT10 1 | A new list's default view was guessed; a view without sort would stop apply midway | Fixed: the plan takes the edit of that view as needed, and a test reproduces the old stop |
| CT10 2 | The plan does not know the IDs of rows it plans to add | Kept: the plan never shows those IDs, and apply reads them before it writes |
| CT10 3 | The manifest missed the threshold warning and the rates, and could vouch for a drop that was never written | Fixed: every warning and the rates; a failed write removes the run's own files |
| CT10 4 | The temporary file sat in the synced folder, and the rename could replace a file | Fixed: staged in the audit folder, placed in one step that never replaces |
| CT10 5 | The sign-in listened on 127.0.0.1 only, but `localhost` may mean ::1 | Fixed: one port on both addresses |
| CT10 6 | Nothing kept a job number out of the log | Fixed: a job-number pattern, marked as an assumption, and a test |
| CT10 7 | Three pieces of dead code | Fixed: removed |
| CT11 1 | First is not delegated by SharePoint | Fixed: existence by LookUp everywhere; First only on collections |
| CT11 2 | Some writes had no lock or no handler; OnError released locks; derived values sat in Set | Fixed: one IfError value per fallible step, OnError reports only, derived values as named formulas |
| CT11 3 | Loader return types mixed; reads outside the handler; success not checked against the seed | Fixed: a Boolean per row, reads inside the handler, a check of every seed row; scope written down |
| CT11 4 | No complete failure table; H1 could leave the app without an answer | Fixed: BK04 §10 for all seven flows; H1 has one Respond after one scope |
| CT11 5 | Rereading does not close the race | Fixed by naming it: the one-second window and its repair (BK-34), decided by Gandolfi Insight |
| CT11 6 | Duplicates and queue limits of Flow 4 | Fixed: the sweep (BK-33), decided by Gandolfi Insight; T25 with 15 deliveries |
| CT11 7 | Drop files checked row by row; files could be mixed | Fixed: a file is valid or refused as a whole; the newest valid file wins whole |
| CT11 8 | RejectedDrops could not be built as written | Fixed: one staging query, two references, and a counted footer line |
| CT11 9 | Measures could mix branches; the last gate had no end state | Fixed: guarded measures and "All gates reached.", the latter pending Tor F |
| CT11 10 | "At most two hours" was false | Fixed: the next successful refresh, with the night window named |
| CT11 11 | Two export paths mixed; the rehearsal left out H1 and the report | Fixed: one .msapp path, every component rehearsed, IDs in the binding sheet, time measured |
| CT11 12 | The evidence matrix claimed too much | Fixed: Passed only where a tool ran; Reviewed for Power Platform text; runtime Open |

On top of the findings, 4.0.1 restores approved words that 4.0.0 had changed: "{n} in transit · {m} overdue", "Delivered today · {n}", two error lines, the label "Refreshed" and the 25 MB line of H1 (BK-35). H1 no longer refuses an empty file, as in version 3, because a refusal would have needed a new line.

### 4.0.2 · the third review round

Reviewer A checked the Power Platform part again (CT12, release no): four CT11 findings closed, eight partly closed, five new. Reviewer B checked the Python part again and ran the kit cold from the ZIP (CT13, release yes with findings): CT10 findings 1 to 7 closed, three new. Every finding was checked against the files and against Microsoft's pages. All are fixed; CT12 N5 was right in part, and Gandolfi Insight decided how to handle it (BK-36).

| Finding | What it said | Decision |
|---|---|---|
| CT12 K2 | Some writes still hid errors; the answer warning promised more than the flows kept | Fixed with N1. Flow 6 now closes the question before it posts, so the warning holds |
| CT12 K3 | The task button read the branch and the roles outside its handler; the checks did not test for exactly one row | Fixed: both reads come first, and nothing is written if either fails or a role is missing; every check counts one row per key, and each answer must point back to its question |
| CT12 K4 | A claim that landed but lost its answer stayed set; H1's repair needed BranchCode and Kind from a file name that holds neither | Fixed: claim and post sit in one scope, Release after it; H1 files are repaired from the run's inputs |
| CT12 K5 | Release wrote from the read before the post; Flow 3 never saw an answered question that a claim had turned into Escalated | Fixed: Release reads again; Flow 3 rechecks the answers right after the claim and repairs Open and Escalated questions |
| CT12 K6 | "Two to seven minutes", "no queue" and one post were stated too widely; the retry was not set | Fixed: the normal case is named, no deadline and no exactly-once promised, Retry policy None on the posts of Flows 3 and 4 |
| CT12 K8 | The footer compared refusals with the newest valid file of any week | Fixed: a refusal is open until a valid file for its own week arrives; the second sentence shows only when it is true (BK-37) |
| CT12 K11 | B8 named the connections, not their IDs | Fixed: connection ID, environment, flow or app, test or live |
| CT12 K12 | Delegation edge cases and fault paths were not test steps | Fixed: T3 with a row past 2,000 and a row limit of 1, T25 with four injected faults, T27 with a failed read, and the new T28 for refused writes |
| CT12 N1 | Set stores an error without reporting it, so IfError around Set saw nothing | Fixed: `With(Patch(…) As saved, Set(…))` in every such write; a task that is no longer in the list keeps its screen locked |
| CT12 N2 | The restored count lines counted the rows a gallery had loaded | Fixed: two small collections loaded in full; the line stays empty, never wrong, while they load |
| CT12 N3 | The sweep did not recheck the age of a task delivered again | Fixed: Still_due checks Modified against the cutoff |
| CT12 N4 | Terminate is not allowed inside a loop; the 2,000 check could never pass after a higher threshold | Fixed: a cut branch is skipped and named, the run fails after the loop; one Page_limit serves check and threshold |
| CT12 N5 | The File button was called Microsoft's documented route | Right in part: Microsoft Learn's exercise takes this route, the control's reference contradicts it. Both are named, and T6 decides (BK-36) |
| CT13 N1 | Refusing to place a file named the temporary file | Fixed: the message names the file that was there, and the test checks the name. Engine 2.0.2 |
| CT13 N2 | Two messages of the setup pointed at the wrong steps of BK09 | Fixed |
| CT13 N3 | The test files said pytest and, started directly, stopped before three test classes | Fixed |
| CT13 cold start | No single command for the hashes; no ready command for the sample week | Added: `python -m control_tower.kit verify`, and the sample-week commands in BK06 §8 |

## 7. What changed in version 3

| # | Finding | Where | Change |
|---|---|---|---|
| G1 | The Answers lookup Question could clash with the number column QuestionId | BK01 §5.8, BK02 §4, BK03 §9 | Renamed QuestionLink (BK-20). The flows read the number column and stay as they were |
| G2 | BK01 §4 said the members inherit Contribute. On a team site they inherit Edit, which includes Manage Lists | BK01 §4 | Remove whichever level they inherited; the script does it on every list |
| G3 | Building SharePoint by hand takes many steps, and one missed index or right goes unseen | BK09 (new), BK01, BK02 | The setup script, tested against a stand-in for SharePoint (BK-21) |
| G4 | Plan B in BK08 copied the app for every wave branch | BK08 §1, §2, §4 | One app for all branches on every road (BK-22); wave rules for people, tasks and posts |
| G5 | The views sorted by Title and named no columns | BK01 §7 | BK-23 |
| G6 | TouchLog's Step column listed no values | BK01 §5.9 | The nine values written out |
| G7 | The test plan had no test for the setup | BK07 | T21 Setup run, T22 Setup again |
| G8 | No copy of the app and the flows existed outside the live tenant | BK08 §5 (new) | Export after go-live and after every change |

## 8. What changed in version 2

The review CT07 agreed with all nineteen decisions above and found twelve points. All twelve are fixed.

| # | Finding | Where | Change |
|---|---|---|---|
| F1 | The cockpit card rounded the rate to a whole number, so 67.6% would read as the 68% gate | BK05 §5 | One decimal, as in the weekly file |
| F2 | The cockpit test renamed a file, but the week lives inside the file | BK05 §8, BK07 T16 | The test sets the Week cells |
| F3 | The task loader could stamp Due at 06:00 UTC instead of 12:00 UTC, depending on how SharePoint hands over a date-only GoLive | BK01, BK02 §4, BK03 | GoLive is stored like Due, at 12:00 UTC. The loader and the app read Day 0 as a calendar date (`varDay0`), so the result no longer depends on the hand-over |
| F4 | Flow 2 wrote a bare address into Assignee Claims | BK04 §4 | The full claim |
| F5 | The helper stored the file as base64 text, so it did not open | BK04 §9 | `base64ToBinary` |
| F6 | A toast set on another screen never hid | BK03 §7.4 | Each toast has an end time; a half-second timer on the desk hides it |
| F7 | The App checker could not be clean before the helper flow existed | BK03 §1, §8, §14; §2 above | Build SaveEvidence first |
| F8 | The permission levels could drop rights the list forms need | BK01 §4 | Copy Contribute and remove only the named rights |
| F9 | Test T2 never tried a master list | BK07 T2 | Adds a ReasonCodes edit that must be refused |
| F10 | On Dataverse the six flows need a licence of their own | BK08 §2 | Power Automate Premium for the flow owner, to confirm with the licensing partner |
| F11 | Flows 3 and 5 failed when the CEO or the lead had no holder row | BK04 §5, §7 | The same condition as Flow 1 |
| F12 | The Monday count left out escalated questions | BK04 §7 | `Status ne 'Answered'` |

For F3 the review proposed dropping the time-zone step; that is right only if the date arrives as UTC midnight. Version 2 removes the question instead. For F6 it proposed restarting the timer when the desk opens; an end time does the same and also survives a quick return to the desk.

## 9. Licenses, in one place

| What | Who | Note |
|---|---|---|
| Microsoft 365 plan with Power Apps and Power Automate for Microsoft 365 | Every pilot member | Covers a canvas app with standard connectors and the flows. IT confirms Kinward Freight's plan by Day 10 |
| Power BI Pro | Up to four: CEO, Control Tower Lead, Branch Manager, report author | $14 per user a month, billed yearly, unless Kinward Freight's plan includes it; Microsoft 365 E5 does |
| Power Apps Premium or per app | Nobody in the pilot | Needed from the Dataverse move on; the decision belongs to the Day 120 gate (BK08) |
| Power Automate Premium | Nobody in the pilot; the flow owner from the Dataverse move on | Unless the licensing partner confirms that the flows can run in the app's context (BK08) |
| The setup and the engine | Nobody | Python and an Entra app registration, neither licensed. The registration has delegated rights only and is deleted after the last branch |

## 10. Sources

- Microsoft Learn, "Understand delegation in a canvas app." https://learn.microsoft.com/power-apps/maker/canvas-apps/delegation-overview
- Microsoft Learn, "Attachments control in Power Apps" (no upload in Teams on iOS and Android; upload and delete only inside a form). https://learn.microsoft.com/power-apps/maker/canvas-apps/controls/control-attachments
- Microsoft Learn, "Limitations of controls in canvas apps." https://learn.microsoft.com/power-apps/maker/canvas-apps/control-limitations
- Microsoft Learn, "Exercise: Upload file to SharePoint document library" (the Attachments control copied out of an Edit form, the form deleted; updated Dec. 5, 2024). https://learn.microsoft.com/training/modules/controls-canvas-apps/upload-file
- Microsoft Learn, "Microsoft Teams connector" (no posts to private channels; the Workflows app). https://learn.microsoft.com/connectors/teams/
- Microsoft Learn, "Host object in Power Apps." https://learn.microsoft.com/power-platform/power-fx/reference/object-host
- Microsoft Support, "List View Threshold for large lists and libraries." https://support.microsoft.com/office/b8588dae-9387-48c2-9248-c24122f07c59
- Microsoft Learn, "Data refresh in Power BI" (eight scheduled refreshes a day on shared capacity). https://learn.microsoft.com/power-bi/connect-data/refresh-data
- Microsoft, "Power BI pricing." https://www.microsoft.com/en-us/power-platform/products/power-bi/pricing
- Microsoft Learn, "Default SharePoint groups" (Members hold Edit or Contribute, depending on the site template). https://learn.microsoft.com/sharepoint/default-sharepoint-groups
- Microsoft Learn, "Formulas property in App object" (named formulas). https://learn.microsoft.com/power-platform/power-fx/reference/object-app
- Microsoft Learn, "Error handling" in Power Fx (Set does not report an error placed in a variable). https://learn.microsoft.com/power-platform/power-fx/error-handling
- Microsoft Learn, "With function" (an error in the record argument is returned, and the formula is not evaluated; the As operator). https://learn.microsoft.com/power-platform/power-fx/reference/function-with
- Microsoft Learn, "Gallery control in Power Apps" (AllItemsCount counts the loaded items; more load as the gallery scrolls). https://learn.microsoft.com/power-apps/maker/canvas-apps/controls/control-gallery
- Microsoft Learn, "Schema reference for trigger and action types" (Terminate cannot appear inside Foreach or Until loops). https://learn.microsoft.com/azure/logic-apps/logic-apps-workflow-actions-triggers
- The sources of the setup are in BK09 §9, those of the code standard in BK10 §7.

Checked Nov. 26, 2026. Microsoft changes limits and prices; IT confirms them at the tenant check.
