# BK04 · Flows: six that run the program, one helper

Kinward Freight Control Tower · Build Kit v4 · Gandolfi Insight · Nov. 26, 2026
Part 4 of 11. Build after Part 3. Switch a flow on only after Part 2 has loaded the starter content.

---

## 1. What runs

| # | Flow | Trigger | What it says |
|---|---|---|---|
| 1 | CT Flow 1 · Due tomorrow | Daily, 07:00 branch time | `Due tomorrow · {Title}. One tap when it is delivered.` |
| 2 | CT Flow 2 · Question to the role | Questions, item created, Status Open | `{Operator} asks {Rates}: {Title}` |
| 3 | CT Flow 3 · Escalation at 48 hours | Hourly | `Open 48 hours · {Rates} · {Title}` |
| 4 | CT Flow 4 · Delivered | Every 5 minutes: tasks delivered at least 2 minutes ago and not yet posted | `Delivered · {Title}.` |
| 5 | CT Flow 5 · Monday yard check | Monday, 07:00 branch time | `Monday yard check · {n} overdue · {q} questions open · {t} touches logged. The rate is in the cockpit.` |
| 6 | CT Flow 6 · Answer ready | Answers, item created | `{Rates} answered: {Question}` and the answer line |
| H1 | SaveEvidence | Called by the app | Nothing. It stores a file in Evidence and answers the app |

The six are the program's flows. H1 is a helper the app calls to store a file (BK-16). All seven use standard connectors only: SharePoint, Microsoft Teams, Power Apps, and the built-in Recurrence, Condition, Scope, variable, Terminate and Respond actions. No HTTP action, no premium connector, no gateway.

## 2. Rules for all seven

| Rule | Why |
|---|---|
| Owner: the Control Tower Lead. Co-owner: the IT builder, added on day 1 | A flow survives a vacation. The lead is a site owner, so the flow can set flags members cannot |
| Connections: SharePoint and Microsoft Teams, signed in as the owner | One identity for every write and post |
| Post with **Post message in a chat or channel**: Post as Flow bot, Post in Channel, Team Control Tower, Channel **General** | Teams flows cannot post to a private channel, so nothing goes to Stewards (BK-8) |
| Mention with **Get an @mention token for a user**, renamed `Get_mention`, using the email, and put the token at the start of the message | The person gets a notification. Without an email, the flow posts without a mention and names the gap |
| Every Get items has a Filter Query. Settings: Pagination on, Threshold 2000 | Get items without a filter reads 100 rows and stops silently |
| Choice columns compare to the label: `Status eq 'Open'`. Yes/No compares to 1 or 0 | That is how SharePoint's filter reads them |
| Time zone: (UTC-06:00) Central Time (US & Canada) in every Recurrence; `'Central Standard Time'` in expressions | The pilot branch's zone. *Assumption: HOU-01* |
| Update item asks for every required column and writes all of them. Fill each from a Get item that reads the row in the same run, just before the write. Change only the columns named in the step | Otherwise the update fails, or writes back an old value. A change someone makes in the second between that read and the write can still be overwritten. The kit accepts that window (simple model, decided at round 2); section 10 says where it matters and what repairs it |
| A flag that stops a second post is set before the post (the claim). The claim and the post sit in one Scope. A second Scope, Release, runs only when the first has failed or has timed out: it reads the row again, sets the flag back only if it is still set, and counts the failure. A run with failures ends Failed (CT12 K4, K5) | A failed post, and a claim whose answer was lost, are tried again by the next run and are never silent. Release writes from a fresh read, never from the read before the post. A duplicate post needs a post that went out but reported a failure: possible, and visible in the channel |
| The post in Flows 3 and 4: Settings, **Retry policy None** | The next run is the retry. An automatic retry of a post that went out could post it twice (CT12 K6). Reads and writes keep the default policy: repeating them changes nothing |
| Configure run after only where a step says so. Every other failure ends the run Failed | A red run is never normal. BK11 §4 has the daily look at the run history |
| Rename each action to the name in the steps below before you write expressions | The expressions refer to those names |

### The holder lookup, used in flows 1 to 5

Two Get items on RoleHolders, then a Compose. The branch first, then the company row.

| Action | Settings |
|---|---|
| Get_holder_branch | List RoleHolders · Filter Query `RoleCode eq '{role}' and BranchCode eq '{branch}' and IsPrimary eq 1 and PersonEmail ne null` · Top Count 1 |
| Get_holder_all | Same, with `BranchCode eq 'ALL'` |
| Holder_email | Compose: `coalesce(first(outputs('Get_holder_branch')?['body/value'])?['PersonEmail'], first(outputs('Get_holder_all')?['body/value'])?['PersonEmail'], '')` |

If your tenant rejects `PersonEmail ne null`, use `PersonEmail ne ''`. The holder rule stays the same: a primary row with an email is current (BK-15). The flows never test ActiveTo.

### Ending a line

Titles are written without a full stop. Where a message ends with the title, add one only if the title has no end mark:

```
if(or(endsWith(TITLE, '?'), endsWith(TITLE, '.'), endsWith(TITLE, '!')), TITLE, concat(TITLE, '.'))
```

## 3. CT Flow 1 · Due tomorrow

**Trigger:** Recurrence, every 1 day, at 07:00, time zone Central.

| # | Action | Settings |
|---|---|---|
| 1 | Tomorrow | Compose `formatDateTime(addDays(convertFromUtc(utcNow(), 'Central Standard Time'), 1), 'yyyy-MM-dd')` |
| 2 | Day_after | Compose `formatDateTime(addDays(convertFromUtc(utcNow(), 'Central Standard Time'), 2), 'yyyy-MM-dd')` |
| 3 | Get_due_tasks | Get items, Tasks · Filter Query `Status ne 'Delivered' and Due ge '@{outputs('Tomorrow')}T00:00:00Z' and Due lt '@{outputs('Day_after')}T00:00:00Z'` |
| 4 | For_each_task | Apply to each `body('Get_due_tasks')?['value']` |
| 4.1 | Holder lookup | role `@{items('For_each_task')?['OwnerRoleCode']}`, branch `@{items('For_each_task')?['BranchCode']}` |
| 4.2 | Task_email | Compose `if(empty(items('For_each_task')?['AssigneeEmail']), outputs('Holder_email'), items('For_each_task')?['AssigneeEmail'])` |
| 4.3 | Condition | `empty(outputs('Task_email'))` |
| 4.4 | If yes | Post: `Due tomorrow · @{items('For_each_task')?['Title']}. One tap when it is delivered. No holder for @{items('For_each_task')?['OwnerRoleCode']} in @{items('For_each_task')?['BranchCode']}.` |
| 4.5 | If no | Get an @mention token for `outputs('Task_email')`, then Post: `@{body('Get_mention')?['atMention']} Due tomorrow · @{items('For_each_task')?['Title']}. One tap when it is delivered.` |

Due is stored at 12:00 UTC on its day, so the UTC day window catches exactly tomorrow's tasks.

## 4. CT Flow 2 · Question to the role

**Trigger:** SharePoint, When an item is created, list Questions.
**Trigger condition:** `@equals(triggerOutputs()?['body/Status/Value'], 'Open')`. The starter FAQ's questions are Answered, so they never trigger it.

| # | Action | Settings |
|---|---|---|
| 1 | Holder lookup | role `@{triggerOutputs()?['body/ToRoleCode']}`, branch `@{triggerOutputs()?['body/BranchCode']}` |
| 2 | Get_role_to | Get items, Roles · `RoleCode eq '@{triggerOutputs()?['body/ToRoleCode']}'` · Top Count 1 |
| 3 | Get_role_from | Get items, Roles · `RoleCode eq '@{triggerOutputs()?['body/AskedByRoleCode']}'` · Top Count 1 |
| 4 | Line | Compose `concat(first(body('Get_role_from')?['value'])?['HolderTitle'], ' asks ', first(body('Get_role_to')?['value'])?['ShortName'], ': ', triggerOutputs()?['body/Title'])`, ended as in section 2 |
| 5 | Condition | `empty(outputs('Holder_email'))` |
| 5.1 | If yes | Post: `@{outputs('Line')} No holder for @{triggerOutputs()?['body/ToRoleCode']} in @{triggerOutputs()?['body/BranchCode']}.` |
| 5.2 | If no | Get_mention for the holder, then Post: `@{body('Get_mention')?['atMention']} @{outputs('Line')}` |
| 5.3 | Then, in the same branch | Get item, Questions, Id from the trigger, renamed `Get_current`. Then Update item, Questions, Id from the trigger: **Assignee Claims** = `concat('i:0#.f\|membership\|', outputs('Holder_email'))` (the pipes are part of the claim), **AssigneeEmail** = `outputs('Holder_email')`; every required column from **Get_current** (Title, BranchCode, ToRoleCode, AskedBy Claims, AskedByEmail, AskedByRoleCode, Status Value, Due) |

The post comes before the assignment. If the assignment fails, the role already has the question and the run ends Failed; IT sets Assignee by hand or leaves it, because the desk shows the question to the role either way.

The post names roles, never the person who asked: "Operator asks Rates: Can I quote from a carrier sheet that is not in CargoWise yet?"

## 5. CT Flow 3 · Escalation at 48 hours

**Trigger:** Recurrence, every 1 hour.

| # | Action | Settings |
|---|---|---|
| 1 | Init_failures | Initialize variable `PostFailures`, Integer, `0` |
| 2 | Get_late_questions | Get items, Questions · `Status ne 'Answered' and Due lt '@{utcNow()}'`. Open and Escalated: an escalated question that has an answer is repaired here too (CT12 K5) |
| 3 | Get_ctl | Get items, RoleHolders · `RoleCode eq 'CTL' and BranchCode eq 'ALL' and IsPrimary eq 1 and PersonEmail ne null` · Top Count 1 |
| 4 | For_each_question | Apply to each `body('Get_late_questions')?['value']`, concurrency off |
| 4.1 | Get_current | Get item, Questions, Id = the item's ID. The list may have changed since step 2 |
| 4.2 | Get_answers | Get items, Answers · `QuestionId eq @{items('For_each_question')?['ID']}` · Top Count 1 |
| 4.3 | Has_answer | Condition `not(empty(body('Get_answers')?['value']))` |
| 4.4 | If yes: Repair | Condition `not(equals(body('Get_current')?['Status']?['Value'], 'Answered'))`. If yes: Update item, Questions, **Status Value** Answered; required columns from Get_current. A question with an answer is never escalated; this sets the status that the app and Flow 6 did not |
| 4.5 | If no: Still_late | Condition `and(equals(body('Get_current')?['Status']?['Value'], 'Open'), equals(body('Get_current')?['Escalated'], false), lessOrEquals(ticks(body('Get_current')?['Due']), ticks(utcNow())))`. If no: nothing; an escalated question waits for its answer |
| 4.6 | If yes: Escalate | Scope. Inside, in this order. **Claim**: Update item, Questions, **Escalated** Yes, **Status Value** Escalated; required columns from Get_current. **Recheck**: Get items, Answers, the filter of 4.2, Top Count 1. **Answered_meanwhile**: Condition `not(empty(body('Recheck')?['value']))`. If yes: Get item, Questions, renamed `Get_after`, then Update item, Questions, **Status Value** Answered, required columns from Get_after; no post. If no: Get_role_to (Roles, `RoleCode eq '@{body('Get_current')?['ToRoleCode']}'`, Top Count 1), then Condition `empty(first(body('Get_ctl')?['value'])?['PersonEmail'])`. If yes: Post `Open 48 hours · @{first(body('Get_role_to')?['value'])?['ShortName']} · @{body('Get_current')?['Title']}`, ended as in section 2, without a mention. If no: Get_mention for that email, then Post the same line with `@{body('Get_mention')?['atMention']}` in front |
| 4.7 | Release | Scope. Configure run after: Escalate **has failed**, **has timed out**. Inside: Get item, Questions, renamed `Get_fresh`. Condition `equals(body('Get_fresh')?['Status']?['Value'], 'Escalated')`. If yes: Update item, Questions, **Escalated** No, **Status Value** Open; required columns from Get_fresh. Then, after the condition, Increment variable `PostFailures` by 1 |
| 5 | Failures | After the loop. Condition `greater(variables('PostFailures'), 0)`. If yes: Terminate, Failed, message `@{variables('PostFailures')} escalation posts failed. The next run tries again.` |

The question stays on the role's desk with "Escalated · still yours to answer". The flag Escalated stops a second post. A post that fails is released and tried again the next hour.

Steps 4.1 and 4.2 read the question and its answers just before the claim, and Recheck reads the answers again just after it. An answer saved in the second between the first read and the claim can still be overwritten with Escalated; Recheck finds that answer, sets the question back to Answered and posts nothing (CT12 K5). An answer saved after Recheck starts Flow 6, which sets Answered after the claim. Any late question that is Open or Escalated and has an answer is set to Answered by step 4.4 within the hour.

## 6. CT Flow 4 · Delivered

**Trigger:** Recurrence, every 5 minutes. **Settings:** Concurrency control on, degree of parallelism 1, so two sweeps never overlap.

| # | Action | Settings |
|---|---|---|
| 1 | Init_failures | Initialize variable `PostFailures`, Integer, `0` |
| 2 | Cutoff | Compose `formatDateTime(addMinutes(utcNow(), -2), 'yyyy-MM-ddTHH:mm:ssZ')` |
| 3 | Get_delivered | Get items, Tasks · `Status eq 'Delivered' and NotifySent eq 0 and Modified lt '@{outputs('Cutoff')}'` · Order By `Modified` · Top Count 50 |
| 4 | For_each_task | Apply to each `body('Get_delivered')?['value']`, concurrency off |
| 4.1 | Get_current | Get item, Tasks, Id = the item's ID |
| 4.2 | Still_due | Condition `and(equals(body('Get_current')?['Status']?['Value'], 'Delivered'), equals(body('Get_current')?['NotifySent'], false), less(ticks(body('Get_current')?['Modified']), ticks(outputs('Cutoff'))))`. If no: nothing; the task was reopened, delivered again less than two minutes ago, or posted meanwhile (CT12 N3) |
| 4.3 | If yes: Deliver | Scope. Inside, in this order. **Claim**: Update item, Tasks, **NotifySent** Yes, **ClosedOn** `utcNow()`; required columns from Get_current (Title, Branch Id, BranchCode, OwnerRoleCode, RequestedBy Claims, RequestedByEmail, RequestedByRoleCode, Status Value, Due). Then Holder lookup (role `@{body('Get_current')?['RequestedByRoleCode']}`, branch `@{body('Get_current')?['BranchCode']}`), then Asker_email, Compose `if(empty(outputs('Holder_email')), body('Get_current')?['RequestedByEmail'], outputs('Holder_email'))`, then Get_mention for `outputs('Asker_email')`, then Post `@{body('Get_mention')?['atMention']} Delivered · @{body('Get_current')?['Title']}`, ended as in section 2 |
| 4.4 | Release | Scope. Configure run after: Deliver **has failed**, **has timed out**. Inside: Get item, Tasks, renamed `Get_fresh`. Condition `equals(body('Get_fresh')?['NotifySent'], true)`. If yes: Update item, Tasks, **NotifySent** No, **ClosedOn** empty; required columns from Get_fresh. Then, after the condition, Increment variable `PostFailures` by 1 |
| 5 | Failures | After the loop. Condition `greater(variables('PostFailures'), 0)`. If yes: Terminate, Failed, message `@{variables('PostFailures')} deliveries were not posted. The next sweep tries again.` |

In normal operation a delivery is posted by the first sweep after it has stood for two minutes: two to seven minutes after the tap. The Undo window is five seconds, and a task reopened before the sweep is no longer Delivered, so neither is ever posted; a task delivered again is posted only once the new delivery has stood for two minutes. The claim comes first, so a second sweep cannot post the same task. If anything in Deliver fails, Release reads the task again and sets NotifySent back to No if the claim landed; the next sweep tries again, and the run ends Failed so IT sees it. A Reopen after the post sets NotifySent to No in the same Patch, so the next delivery posts again. The message goes to the holder of the asking role (BK-9); for a task the lead booked by hand without that role's holder, it goes to the person who booked it.

What the sweep does not promise: a deadline, or exactly one post (CT12 K6). A sweep posts at most 50 tasks, the oldest first; the rest wait for the next sweep. A sweep that is still running when the next one is due makes that one wait, because concurrency is 1. During a backlog, or while Teams or SharePoint is down, posts come later; nothing is lost, because every sweep reads the list again. A post that went out but reported a failure is posted again by the next sweep (section 10).

Why a sweep and not a trigger on each change: Power Automate keeps only a short queue of waiting runs for a flow with concurrency control, and a burst of deliveries could overflow it and lose posts. A sweep needs no queue of runs: each one reads the list again and tries what is still due (decision at round 2).

## 7. CT Flow 5 · Monday yard check

**Trigger:** Recurrence, every 1 week, on Monday, at 07:00, time zone Central.

| # | Action | Settings |
|---|---|---|
| 1 | Today_local | Compose `formatDateTime(convertFromUtc(utcNow(), 'Central Standard Time'), 'yyyy-MM-dd')` |
| 2 | Last_Monday | Compose `formatDateTime(addDays(convertFromUtc(utcNow(), 'Central Standard Time'), -7), 'yyyy-MM-dd')` |
| 3 | Page_limit | Compose `2000`: the Threshold of the three Get items in 7.1 to 7.3. Change both together (CT12 N4) |
| 4 | Init_cut | Initialize variable `CutBranches`, String, empty |
| 5 | Get_branches | Get items, Branches · `Active eq 1` |
| 6 | Get_ceo | Get items, RoleHolders · `RoleCode eq 'CEO' and BranchCode eq 'ALL' and IsPrimary eq 1 and PersonEmail ne null` · Top Count 1 |
| 7 | For_each_branch | Apply to each `body('Get_branches')?['value']` |
| 7.1 | Get_overdue | Tasks · `BranchCode eq '@{items('For_each_branch')?['BranchCode']}' and Status ne 'Delivered' and Due lt '@{outputs('Today_local')}T00:00:00Z'` |
| 7.2 | Get_open_questions | Questions · `BranchCode eq '@{items('For_each_branch')?['BranchCode']}' and Status ne 'Answered'` · counts Open and Escalated, like the Waiting view |
| 7.3 | Get_touches | TouchLog · `BranchCode eq '@{items('For_each_branch')?['BranchCode']}' and WeekStart ge '@{outputs('Last_Monday')}T00:00:00Z' and WeekStart lt '@{outputs('Today_local')}T00:00:00Z'`. Both bounds: last week only, never this Monday's early touches |
| 7.4 | Complete | Condition `and(less(length(body('Get_overdue')?['value']), int(outputs('Page_limit'))), less(length(body('Get_open_questions')?['value']), int(outputs('Page_limit'))), less(length(body('Get_touches')?['value']), int(outputs('Page_limit'))))`. A count that reaches the limit may be cut and is never posted. If no: Append to string variable `CutBranches` the value `@{items('For_each_branch')?['BranchCode']} ` and post nothing for this branch. Terminate cannot stand inside a loop (BK00 §10), so the run ends at step 8 |
| 7.5 | If yes: post | Condition `empty(first(body('Get_ceo')?['value'])?['PersonEmail'])`. If no: Get_mention for the CEO and put the token in front. Post: `Monday yard check · @{length(body('Get_overdue')?['value'])} overdue · @{length(body('Get_open_questions')?['value'])} questions open · @{length(body('Get_touches')?['value'])} touches logged. The rate is in the cockpit.` |
| 8 | Cut | After the loop. Condition `not(empty(variables('CutBranches')))`. If yes: Terminate, Failed, message `Counts reached the page limit for @{trim(variables('CutBranches'))}; nothing was posted for them. Raise Threshold in the three Get items and Page_limit to the same number, then resubmit.` |

The flow runs on Monday, so Today_local is this Monday and Last_Monday the Monday before. Counts only. The line never carries a touchless percentage: that number lives in the weekly file, and the chat must not guess when the file is late. From wave 1 on, add the branch name after "Monday yard check". A resubmit after raising the limit posts every branch again, so the branches posted the first time get a second Monday post.

## 8. CT Flow 6 · Answer ready

**Trigger:** SharePoint, When an item is created, list Answers.

| # | Action | Settings |
|---|---|---|
| 1 | Get_current | Get item, Questions, Id `triggerOutputs()?['body/QuestionId']` |
| 2 | Close | Condition `not(equals(body('Get_current')?['Status']?['Value'], 'Answered'))`. If yes: Update item, Questions, **Status Value** Answered, required columns from Get_current |
| 3 | Get_role | Get items, Roles · `RoleCode eq '@{triggerOutputs()?['body/RoleCode']}'` · Top Count 1 |
| 4 | Mention and post | Mention `body('Get_current')?['AskedByEmail']`. Post (HTML): `<p>@{body('Get_mention')?['atMention']} @{first(body('Get_role')?['value'])?['ShortName']} answered: @{triggerOutputs()?['body/QuestionTitle']}</p><blockquote>@{triggerOutputs()?['body/Title']}</blockquote>` |

The status first, then the post (CT12 K2). The question closes within minutes of the answer even if the post fails, which is what the app's warning promises (BK03 §9). The app sets Answered itself when it saves the answer; step 2 is the safety net. A red run is resubmitted: it writes at most once and posts once (section 10). The post carries the answer line, so the person who asked sees it even when the answer stays out of the FAQ.

## 9. H1 · SaveEvidence

**Trigger:** Power Apps, **When Power Apps calls a flow (V2)**. Add four inputs in this order, all required:

| Order | Type | Name | Expression key |
|---|---|---|---|
| 1 | Text | TaskCode | `triggerBody()?['text']` |
| 2 | Text | BranchCode | `triggerBody()?['text_1']` |
| 3 | Text | Kind | `triggerBody()?['text_2']` |
| 4 | File | File | `triggerBody()?['file']` |

If the trigger shows other keys, pick the inputs from the dynamic content instead. The app calls the inputs in this order (BK03 §8).

| # | Action | Settings |
|---|---|---|
| 1 | Init_ok | Initialize variable `Ok`, String, `no` |
| 2 | Init_message | Initialize variable `Message`, String, `It did not leave the yard. Check the signal and try once more.` |
| 3 | Init_link | Initialize variable `Link`, String, empty |
| 4 | Process | Scope. Steps 4.1 to 4.5 sit inside it |
| 4.1 | Size_bytes | Compose `sub(div(mul(length(triggerBody()?['file']?['contentBytes']), 3), 4), if(endsWith(triggerBody()?['file']?['contentBytes'], '=='), 2, if(endsWith(triggerBody()?['file']?['contentBytes'], '='), 1, 0)))`. The exact size: base64 padding is taken off |
| 4.2 | Get_task | Get items, Tasks · `TaskCode eq '@{triggerBody()?['text']}' and BranchCode eq '@{triggerBody()?['text_1']}'` · Top Count 1 |
| 4.3 | Valid | Condition `and(not(empty(body('Get_task')?['value'])), contains(createArray('File', 'Photo'), triggerBody()?['text_2']), lessOrEquals(outputs('Size_bytes'), 25000000))` |
| 4.4 | If no | Set variable `Message` to `if(greater(outputs('Size_bytes'), 25000000), 'That file is over 25 MB. Send a link instead.', 'It did not leave the yard. Check the signal and try once more.')` |
| 4.5 | If yes | In this order: Safe_name, Compose `concat(triggerBody()?['text'], '-', formatDateTime(utcNow(), 'yyyyMMdd-HHmmss'), '-', substring(guid(), 0, 8), '-', take(replace(replace(replace(triggerBody()?['file']?['name'], '#', '_'), '%', '_'), '/', '_'), 80))`. Create_file: SharePoint, Create file · Site: Control Tower · Folder Path `/Evidence` · File Name `outputs('Safe_name')` · File Content `base64ToBinary(triggerBody()?['file']?['contentBytes'])`. Set_columns: SharePoint, Update file properties · Library Evidence · Id `outputs('Create_file')?['body/ItemId']` · TaskCode, BranchCode, Kind Value from the inputs. Then Set variable `Link` to `concat('https://YOURTENANT.sharepoint.com', outputs('Create_file')?['body/Path'])`, Set variable `Message` to empty, Set variable `Ok` to `yes` |
| 5 | Respond | Respond to a PowerApp or flow: **ok** `@{variables('Ok')}`, **message** `@{variables('Message')}`, **link** `@{variables('Link')}`. Configure run after: Process **is successful**, **has failed**, **is skipped**, **has timed out** |

One Respond, after everything (CT11 K4). `Ok` turns `yes` only as the very last step, after the file and its columns are stored, so any failure answers `no` with the yard line. A TaskCode that does not exist in that branch, or a Kind other than File or Photo, is refused the same way; the app only ever sends its own task's values. The trigger hands over the file as base64 text; without `base64ToBinary` the stored file does not open.

If Create_file worked but Set_columns did not, the file stays in Evidence without its columns; BK11 §4 has the weekly look for such files. If the app stops waiting before the flow answers, the file may still arrive; the next time the task opens, the app finds it and sets ProofOnFile (BK03 §8).

The three outputs must be named `ok`, `message` and `link`; the app reads them as `r.ok`, `r.message` and `r.link`. In Power Apps Studio, add the flow to the app from the Power Automate pane. Its name in formulas is SaveEvidence.

The file name starts with the TaskCode, a time stamp and eight characters of a GUID, so two files for one task get different names even within the same second; a clash is not impossible, only very unlikely. A second file for the same task is allowed. Files arrive under the owner's account; the task row's Modified By shows who added the evidence.

## 10. When a step fails

Every step that can fail has a defined outcome and a repair (BK10 rule S11). S, F, T and K stand for is successful, has failed, has timed out and is skipped, the four choices of Configure run after. Where nothing is configured, a failure ends the run Failed.

| Flow | Step | On F or T | Left behind | Repair |
|---|---|---|---|---|
| 1 | Get_due_tasks | Run Failed | No reminders today | Resubmit the run; it posts each reminder once |
| 1 | One task's lookup, mention or post | That task fails; the loop goes on with the next; run Failed | One reminder missing | None needed: the task is on the desk. Resubmit only if many failed, as it posts all reminders again |
| 2 | Lookup, roles, line | Run Failed | Nothing posted | Resubmit the run; it posts once |
| 2 | Post | Run Failed | Not posted, no Assignee | Resubmit the run |
| 2 | Get_current or Update item (5.3) | Run Failed | Posted, no Assignee | Set Assignee by hand, or leave it |
| 3 | Get_late_questions, Get_ctl | Run Failed | Nothing escalated | None: the next hour tries again |
| 3 | Get_current, Get_answers, Repair | That question fails; the loop goes on; run Failed | Question not escalated, or an answered question not yet Answered | None: the next hour tries again |
| 3 | Anything in Escalate: claim, recheck, mention, post | Release runs (F, T): it reads the question again and sets it back to Open only if it reads Escalated; counted; run Failed at step 5 | Question Open, not escalated | None: the next hour tries again. A claim that landed but lost its answer is caught the same way (CT12 K4) |
| 3 | Release | Run Failed | Escalated Yes, maybe without a post | Look in the channel. No post: set Escalated to No and Status to Open by hand, and the next hour posts. A post there: leave it |
| 4 | Get_delivered | Run Failed | Nothing posted | None: the next sweep tries again |
| 4 | Get_current | That task fails; the loop goes on; run Failed | Task not posted | None: the next sweep tries again. If it fails every sweep, a required column of that row is wrong: fix the row |
| 4 | Anything in Deliver: claim, lookup, mention, post | Release runs (F, T): it reads the task again and sets NotifySent back to No if the claim landed; counted; run Failed at step 5 | NotifySent No | None: the next sweep posts. A claim that landed but lost its answer is caught the same way (CT12 K4) |
| 4 | Release | Run Failed | NotifySent Yes, maybe without a post | Look in the channel. No post: set NotifySent to No on that task, and the next sweep posts. A post there: leave it |
| 4 | A post that went out but reported F or T | Release runs | NotifySent No, the post is in the channel | None: the next sweep posts again, a visible duplicate |
| 5 | Any read | Run Failed | No Monday post | Resubmit on Monday |
| 5 | A count at the page limit | Step 7.4 posts nothing for that branch; step 8 ends the run Failed and names it | No Monday post for that branch | Raise Threshold in the three Get items and Page_limit to the same number, resubmit; every branch posts again |
| 5 | Post | Run Failed | No Monday post | Resubmit |
| 6 | Get_current, Close | Run Failed | Not posted; status maybe not Answered | Resubmit the run: it writes once and posts once. Until then Flow 3 sets Answered once the question is past due |
| 6 | Get_role, mention, post | Run Failed | Answered; the asker not told | Resubmit the run: it skips the write and posts once |
| H1 | Anything inside Process | Respond runs (S, F, K, T) with ok `no` and the yard line | Maybe a file without columns | BK11 §4, weekly: TaskCode from the file name, BranchCode from that task, Kind from the inputs of the H1 run (CT12 K4) |
| H1 | The app stops waiting | The app shows the yard line | The file may still arrive | None: the app sets ProofOnFile when the task opens again |

**The one-second window** (simple model, decided at round 2). Update item writes every required column from its read. A change made in the second between that read and the write is overwritten:

| Flow | What can be overwritten | What repairs it |
|---|---|---|
| 2 | A status set in the second after the question was created | Flow 6, when the answer arrives; otherwise step 4.4 of Flow 3 once the question is past due |
| 3 | An answer saved in the second before the claim: the question reads Escalated | Recheck, right after the claim, finds the answer, sets Answered and posts nothing (CT12 K5) |
| 3 | An answer saved in the second before the release: the question reads Open | Step 4.4 sets Answered the next hour |
| 4 | A Reopen in the second before the claim or the release: the task reads Delivered again | The person sees it and reopens again; the next delivery posts again |
| 6 | A change in the second before the safety-net write | Nothing to repair: it writes Answered, which is already true |

Rereading just before each write shrinks the window; it does not close it. Closing it would need a conditional write through SharePoint's REST interface, which the kit does not use.

## 11. Check before Part 5

- [ ] Seven flows exist, owned by the Control Tower Lead, with the IT builder as co-owner.
- [ ] Flow 4 runs every 5 minutes with concurrency 1, and its Release scope runs after Deliver has failed or has timed out; Flow 3 likewise with Escalate. The posts in Flows 3 and 4 have Retry policy None.
- [ ] Flow 5 has no Terminate inside its loop, and Page_limit equals the Threshold of its three Get items. Flow 6 sets Answered before it posts.
- [ ] A test question to Rates posts once, mentions the Rates holder, and writes Assignee.
- [ ] A test task marked delivered posts once, two to seven minutes later. Marked delivered and undone within five seconds, it posts nothing.
- [ ] Fifteen test tasks delivered within one minute post fifteen times, none lost, none twice (BK07 T25).
- [ ] With the Teams connection broken on purpose, Flow 4 ends Failed and the task is back on NotifySent No. With the connection repaired, the next sweep posts once.
- [ ] A test question past its due time escalates once within the hour and mentions the Control Tower Lead.
- [ ] A late question that has an answer but still reads Open or Escalated is set to Answered by Flow 3 and is not escalated again.
- [ ] A test answer posts once with the answer line and sets the question to Answered.
- [ ] H1 stores files of 1 byte and of exactly 25,000,000 bytes with TaskCode, BranchCode and Kind. It refuses 25,000,001 bytes with the 25 MB line, and a TaskCode from another branch with the yard line. Every call gets exactly one answer.
- [ ] Run history shows no failed runs.
