# BK07 · Test plan: what must pass before Day 20

Kinward Freight Control Tower · Build Kit v4 · Gandolfi Insight · Nov. 26, 2026
Part 7 of 11. Run it in week 3, with test accounts, starter content and synthetic data only. Nothing here touches CargoWise.

---

## 1. How to test

- **Accounts.** One test account per role: Operator, Champion, Branch Manager, Rates & Master Data, IT & Integration, Control Tower Lead, CEO. Each has a RoleHolders row. One extra account has none.
- **Devices.** A desktop with Teams, one iPhone and one Android phone with Teams.
- **Counting taps.** Count from the visible screen. Opening Teams and typing do not count.
- **Data.** The starter content from Part 2, plus the test rows each test names. Never a shipment, a customer or a rate.
- **Record.** Fill the table in section 4. A test passes only when every line of its criteria holds.

The go-live gate on Day 20 needs every **must** test passed. A **should** test may fail with a named owner and a date.

## 2. The tests

| # | Test | Weight | Steps | Pass when |
|---|---|---|---|---|
| T1 | Clean build | must | Open the app in Studio. Run the App checker | No formula errors. No delegation warnings. Five screens |
| T2 | Lists and rights | must | With the Operator account, open the Tasks list URL in a browser. Edit a task title. Try to delete it. Open TouchLog and try to edit a row. Open ReasonCodes and change a title | Edit works on Tasks, delete is refused, TouchLog cannot be edited, the ReasonCodes change is refused. The list forms open. No customer, shipment or rate data exists in any list (Blueprint test 6) |
| T3 | Past 2,000 rows | must | In a test copy of the site, or before go-live, add 2,501 extra tasks for another role code (a Starter Load button copy will do), then one open task for the Operator, so that its ID comes after all of them. Open My Desk as the Operator. Then, in a copy of the app, set the data row limit to 1 (Settings, General) and open My Desk again (CT12 K12) | The desk shows exactly the Operator's tasks, the one added last included; none of the extra rows appear; no delegation banner. With the row limit at 1, every stack and the questions still list all their rows, because SharePoint answers their queries; labels that read a collection may be wrong in that copy, which is expected. Delete the extra rows and the copy afterwards |
| T4 | Who is at the desk | must | Sign in with each test account | Each lands on its own desk and branch. The account without a row sees "No role on this desk yet." and no tasks. Only the CEO and the Control Tower Lead see "Open the cockpit" and the branch switcher, together with IT if IT is held at ALL |
| T5 | Delivered in one tap | must | Phone, Operator: tap Mark delivered on a task without evidence. Tap Undo within five seconds. Then deliver it again and wait ten minutes | One tap delivers. The button locks during the write. Undo brings the row back with its old status. Flow 4 posts nothing for the undone delivery and, in normal operation, posts once, two to seven minutes after the tap, for the second |
| T6 | Evidence | must | Desktop: add a small PDF with File. iPhone and Android: add a photo with Photo. Any device: add a link. Then try a file over 25 MB on the desktop. Then switch the network off after the flow has stored a file and before the app writes ProofOnFile (or clear ProofOnFile by hand), and open the task again | Each stores once and opens: files in Evidence with TaskCode, BranchCode and Kind, and the PDF and the photo open from the library; the link in ProofLink. Mark delivered unlocks after the first. On the phones the File button is hidden. The big file is refused with the 25 MB line and a link still works. On reopening, the task finds its stored file and unlocks Mark delivered. This test decides the File button (BK-36): if File adds no file on the desktop, build the form of BK03 §8 and run T6 again |
| T7 | A touch in two taps | must | Phone, Operator: Log a touch, then RT01 | Two taps. One TouchLog row with the reason, step, branch and this week's Monday. Toast "Logged." Other reason without a note asks for one and logs only after it |
| T8 | A question in three taps | must | Phone, Branch Manager: Ask a role, Rates, type a question, Send | Three taps plus typing. One question row with BranchCode, ToRoleCode RATES, AskedByRoleCode BM, due 48 hours later. Flow 2 posts "Branch Manager asks Rates: …" once and mentions the Rates holder |
| T9 | The FAQ finds it | must | Ask mode: type "carrier sheet". Then "pdf". Then a question with no match. In a test copy, repeat with 451 and with 501 FAQ answers | The first shows "Can I quote from a carrier sheet that is not in CargoWise?" with "Rates · No. A rate…". The second shows the PDF answer. The third shows "Nothing on file yet." With 451 and 501 answers the box falls back to the start of the question and still finds the first one; no delegation warning |
| T10 | Answer and close the loop | must | Rates: open the question from T8, use "Use this answer" on a hit, change the line, Send | Add to FAQ switches off with "Already in the FAQ. No new entry needed." One Answers row, InFAQ No. The question is Answered. Flow 6 posts the answer line and mentions the Branch Manager |
| T11 | Escalation | must | Create a question with Due one hour in the past (list form). Wait for Flow 3 | Within the hour: Status Escalated, one post mentioning the Control Tower Lead. The question stays on the Rates desk with "Escalated · still yours to answer" |
| T12 | Reopen | should | Deliver a task, wait for the post, then Reopen it under Delivered today, then deliver it again | Reopen sets In Transit and clears NotifySent and ClosedOn. The second delivery posts again |
| T13 | Due tomorrow | should | Set a test task due tomorrow. Run Flow 1 manually | One post "Due tomorrow · …" mentioning the role's holder. A task for a role without a holder posts "No holder for … in HOU-01." |
| T14 | Monday yard check | should | Run Flow 5 manually | One post with the three counts and "The rate is in the cockpit." No percentage |
| T15 | Cockpit without a file | must | Empty TouchlessDrops. Refresh the report | Tiles 1 to 3 say "No file this week". Tiles 4 and 5 show the gate, the day and the lists |
| T16 | Cockpit with a file and a correction | must | Take the drop file of the BK06 sample run and set the Week cell of all three rows to the last full week's label; save it as `touchless-YYYY-WW.csv` for that week (BK05 §8). Drop it, refresh. Then drop a `_v2` copy with another All value, refresh | The tiles show 80.6%, 83.3% and 31.3% with the week label; then the `_v2` number. The first file stays. Renaming a file without changing its Week cells moves nothing, because the cockpit reads the week inside the file |
| T17 | Engine | must | On the engine PC: run the engine tests (`python -m unittest discover -s tests -p "test_engine.py"`); run the sample week; run one real baseline week | Tests pass. Sample gives 80.6, 83.3 and 31.3. The real week runs or stops with a clear reason, and nothing is written on a stop |
| T18 | Sign-in names | must | For every RoleHolders row, compare PersonEmail with the sign-in name shown in the account | All equal, in lower case |
| T19 | Phone layout | should | Open every screen on both phones | One column, targets at least 48 px, the primary button pinned at the bottom, no clipped text, status words on every chip |
| T20 | Cockpit door | should | CEO on desktop and phone: Open the cockpit | Lands on the Cockpit tab in Stewards; on a phone, possibly in a browser. The tab itself is pinned in Stewards |
| T21 | Setup run | must | If the setup script built SharePoint (BK09): first on a test team, then on the Control Tower team. Run the command with `--plan-only`, read the plan file, then run it without | Each real run ends with "Result: done, 0 problems." Step 6 shows Branches 2, Roles 12, Codes 20, Gates 6, Questions 27, Answers 27 and the branch's 72 tasks. The plan file and the log file are filed in Handover/Setup (BK11) |
| T22 | Setup again | should | Run the same BK09 command a second time | The plan holds 0 changes, the run stops before APPLY, and no row in any list changed. The second log is filed too |
| T23 | Desk counts | must | Operator with no open task: open the desk. Then book one overdue test task for that role and switch branch away and back. Then, in a test copy, give one role 83 tasks: 30 overdue, 50 In Transit and due later, and 3 that the Operator delivers today. Read the lines on the first screen without scrolling, then scroll every stack to its end, then open and close Delivered today. Then switch the network off and return to the desk (CT12 N2) | Empty desk: "Clear desk." alone, no stack labels. With the task: the stacks show, "Nothing here." under the empty ones, the task under Overdue, the line "0 in transit · 1 overdue". With 83 tasks: "50 in transit · 30 overdue" and "Delivered today · 3" before any scrolling, unchanged after scrolling and with the list closed. With the network off: the count line is empty and Delivered today is hidden, never a wrong number. The App checker still shows no delegation warning |
| T24 | Cockpit clock | must | In Power Query, invoke fnCentralTime with 2027-01-15 18:00, 2027-07-15 18:00, 2027-03-14 07:59 and 08:00, 2027-11-07 06:59 and 07:00, 2027-12-31 23:30, 2026-11-23 05:30 and 2027-01-01 00:30 | 12:00, 13:00, 01:59, 03:00, 01:59, 01:00, 17:30 on Dec. 31, 23:30 on Sunday Nov. 22, 18:30 on Dec. 31, 2026 |
| T25 | Flow faults | must | Deliver 15 test tasks within one minute. Break the Teams connection of Flow 4 and deliver one more, then repair the connection. Then inject faults in copies of the flows, with the real flow switched off while its copy runs and on again after (CT12 K12): **a)** Flow 4 copy, a Compose `div(1, 0)` as the last step inside Deliver, after the post; run it on a delivered task. **b)** Flow 3 copy, the same Compose right after Claim inside Escalate; run it on a late test question. **c)** Flow 4 copy, a Delay of one minute as the first step of the loop; deliver a task, wait three minutes, start the copy, and within that minute reopen the task and deliver it again. **d)** H1 copy, the Compose right after Create_file; add a file from the app. Then answer a late test question in the app and set its Status to Escalated and Escalated to Yes by hand; set another late test question with an answer back to Open by hand. Send a 1-byte file, a file of exactly 25,000,000 bytes and one of 25,000,001 bytes to a test task | Fifteen posts, none lost, none twice. With the connection broken: the run is Failed and the task is back on NotifySent No; after the repair the next sweep posts once. **a)** The post is in the channel, Release sets NotifySent back to No, and the next sweep posts it a second time: the known duplicate of BK04 §10. **b)** Release sets the question back to Open, nothing is posted, and the next hour escalates it once. **c)** The copy posts nothing for the task delivered again; the real flow posts it once, at least two minutes after the second delivery. **d)** The app shows the yard line, the file is in Evidence without columns, and the weekly repair of BK11 §4 fills TaskCode, BranchCode and Kind. Both hand-set questions are Answered within the hour, and neither is escalated again. H1 stores the first two files and refuses the third with the 25 MB line; every call gets exactly one answer |
| T26 | Restore rehearsal | must | BK11 §3 on a test team, by one person, with the deputy's account | H1, the app, the six flows and the report all run against the test team's IDs: T5, T6, T8 to T11 and T13 to T16 pass there. The duration is measured and written into B16 |
| T27 | Partial starter load | must, if the Starter Load app is used | Switch off the network, tap button 5, switch it on again. Then switch it off during button 5 and tap it again | With the network off from the start: button 5 says that HOU-01 or the roles could not be read and writes nothing (CT12 K3). Off during the tap: the first tap reports tasks not right; the second adds only the missing tasks; every task has its TaskCode; the check after the load finds every seed row exactly once |
| T28 | Refused writes | must | With an Operator test account that can read Tasks but not edit them (in a test copy, or for this test only): open a task that has no TaskCode yet; add a link; mark a task delivered; reopen one under Delivered today. With a normal account: deliver a task, switch the network off and tap Undo, then switch it on (CT12 K12, N1) | Each refused write shows "It did not leave the yard. Check the signal and try once more." and changes nothing; no button stays locked; the task screen stays locked when its TaskCode could not be written; the link box stays open; the desk lines show no wrong number. Undo without network shows the same line; the task stays Delivered, and Flow 4 posts it once |

## 3. Persona walk-throughs

After the tests, one walk each, without help from the builder. These are the user tests from CT03, adapted by the Blueprint.

| Persona | Goal | Pass when |
|---|---|---|
| Operator on a phone | Log a manual touch quickly, then ask Rates a question | Done in two and three taps; no shipment, customer or rate data asked for |
| Champion | Deliver a task, undo it, deliver it again | One tap each way; one post in the end |
| Branch Manager | Ask a role instead of hunting for a person | The Rates holder gets it; the answer comes back in the channel |
| CEO | Read Monday's cockpit, including a week without a file | Can say in a sentence where the pilot stands; never reads last week's number as this week's |
| IT tester | Check rights and recovery | T2 holds; a flow switched off and on again posts nothing twice |

## 4. Test record

| # | Date | Tester role | Device | Result | Note | Owner if failed | Fix by |
|---|---|---|---|---|---|---|---|
| T1 | | | | | | | |
| T2 | | | | | | | |
| … | | | | | | | |
| T22 | | | | | | | |
| T23 | | | | | | | |
| T24 | | | | | | | |
| T25 | | | | | | | |
| T26 | | | | | | | |
| T27 | | | | | | | |
| T28 | | | | | | | |

Keep the filled record as the evidence for the IT task "Put the cockpit on duty" (Day 20).
