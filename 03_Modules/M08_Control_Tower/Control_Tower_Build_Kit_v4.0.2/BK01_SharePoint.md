# BK01 · SharePoint: team, site, lists and permissions

Kinward Freight Control Tower · Build Kit v4 · Gandolfi Insight · Nov. 26, 2026
Part 1 of 11. Build it first. Everything else reads these lists.

**Precedence.** This part replaces the list contract in CT01 v2, Blueprint v1 §4 and CT01 v3 §3. Where it says *Changed*, the reason is in BK00, decisions BK-1 to BK-35. Do not add a column, an index, a list or a permission that is not on this page.

**The fast road.** After the team exists (sections 1 and 2), the setup script in Part 9 builds sections 3 to 7 and loads Part 2 in one run. It reads this page in machine form, `BK09_contract.json`, made from the same source, so the two cannot differ. Build by hand only if the script cannot run, and then follow this page line by line.

---

## 1. Before you start: the tenant check

Do these five checks before the first list. Each one has stopped a pilot somewhere.

| # | Check | Pass when |
|---|---|---|
| 1 | Licenses | Every pilot member has a Microsoft 365 plan that includes Power Apps and Power Automate for Microsoft 365 (standard connectors). Up to four Power BI Pro licenses are assigned (CEO, Control Tower Lead, Branch Manager, report author), unless Kinward Freight's plan already includes Power BI Pro, as Microsoft 365 E5 does. |
| 2 | Data policy | Your Power Platform data policy keeps SharePoint and Microsoft Teams in the same data group in the environment you build in. |
| 3 | Teams apps | The Workflows app (formerly Power Automate) and the Power Apps and Power BI tab apps are allowed in the Teams admin center. Flow posts need the Workflows app. |
| 4 | Environment | You build in a standard environment, for example the default one. Not in Power Apps inside Teams: that creates Dataverse for Teams, which the pilot does not use. |
| 5 | People | Pilot members are member accounts in the tenant, not guests. |

## 2. The team and the site

| Setting | Value |
|---|---|
| Team | Control Tower. One team, created from scratch, private |
| Team owners | The Control Tower Lead and the IT person who builds. Two owners, so a flow survives a vacation |
| Team members | Everyone else in the pilot, including the CEO, the branch and the CargoWise Specialist |
| Private channel | Stewards. Members: CEO and Control Tower Lead. The cockpit tab goes here and nowhere else |
| Guests | Off for this team |
| Site | The team's own SharePoint site. Lists and libraries live here, never in the private channel's site |
| Site language and region | English (United States). The formulas on this page use commas |
| Site time zone | (UTC-06:00) Central Time (US & Canada), the pilot branch's zone. *Assumption: pilot branch HOU-01, as decided at Tor A* |
| Sharing | Only owners share. "Anyone" links off. Default link: specific people |
| Navigation | No lists in the site navigation. One line on the home page: Open the Control Tower in Teams |

The app decides what each person sees on their desk from RoleHolders, not from SharePoint groups. Permissions stop a member from editing the master lists. The desk filter is what makes My Desk mine.

## 3. Settings on every list

Set these before the first column other than Title.

| Setting | Value |
|---|---|
| Column names | **One name per column (BK-1).** Type the name exactly as in the tables below, with no spaces. SharePoint fixes the internal name at creation. Do not rename a column later, and leave Title as Title |
| Attachments | Off |
| New folder | Off |
| Item-level permissions | Read all items. Create and edit all items |
| Versioning | Major versions only. Keep the last 50. No content approval. No required check-out |
| Comments | Off, so the talk stays in Questions and Answers |
| Choice columns | Drop-down, single select, fill-in off. The label is the stored value: copy the strings exactly |
| Note columns | Plain text. Choose it when you create the column |
| Person columns | People only, one person |
| Lookup columns | Show Title. No additional columns. Where the table says Restrict delete, choose Enforce relationship behavior, Restrict delete. SharePoint then indexes that column, which is expected |
| Date and time columns | Include time: Yes. The app writes the time |
| Date only columns | Include time: No |
| Calculated columns | None. They do not delegate, and flows do not see them change |
| Indexes | List settings, Indexed columns, while the list is empty. Only the set in section 5 |
| Experience | Modern. Never switch a list to classic |

## 4. Permissions

Break inheritance only on the lists and libraries in this table. Then remove the level the members inherited, keep the owners on Full Control, and grant the members the level named here. On a team site the members inherit Edit, which includes Manage Lists; on an older site it can be Contribute. Remove whichever it is. *Changed in v3:* v2 said Contribute.

| List or library | Members | Owners |
|---|---|---|
| Branches, Roles, ReasonCodes, Milestones, RoleHolders, Decisions, Risks | Read | Full Control |
| Tasks, Questions, Answers | Work | Full Control |
| TouchLog, Evidence | Log | Full Control |
| TouchlessDrops | Read | Full Control |

Create the two levels by copying Contribute and taking rights away. Remove only what the table names; everything else in Contribute stays, including View Application Pages, which the list forms need.

| Level | Start from | Remove only |
|---|---|---|
| Work | Contribute | Delete Items, Delete Versions |
| Log | Contribute | Edit Items, Delete Items, Delete Versions |

Flows run with the Control Tower Lead's connections. The lead is an owner, so a flow can set flags on rows a member cannot edit. Members cannot delete a row. An owner can.

Every pilot member can read every program row. Nothing in these lists is freight, rate or customer data. Row-level security arrives with Dataverse at the rollout (BK08).

## 5. The lists

Create them in this order. A lookup cannot exist before its parent list. Required Yes means "Require that this column contains information".

¹ SharePoint has no required setting for Yes/No columns. The default keeps them filled.

### 5.1 Branches · `/Lists/Branches`

One row per branch, plus ALL for company roles.

| Column | Type | Required | Index | Default | Rule |
|---|---|---|---|---|---|
| Title | Single line of text | Yes |  |  | The name people read: Houston |
| BranchCode | Single line of text | Yes | Yes, unique |  | Validation: =AND(EXACT([BranchCode],UPPER([BranchCode])),LEN([BranchCode])>=2,LEN([BranchCode])<=12,ISERROR(FIND(" ",[BranchCode]))) Message: "Use 2 to 12 capitals, no spaces." ALL is reserved for company roles |
| City | Single line of text |  |  |  |  |
| Country | Single line of text |  |  |  | Text, not a choice |
| Wave | Choice | Yes |  | Pilot | Pilot, Wave 1, Wave 2, Wave 3, Wave 4 |
| CurrentGate | Choice | Yes |  | Booked | Booked, Picked up, In Transit, Arrived, Delivered, Proof of Delivery. The Control Tower Lead moves it after each gate decision |
| Active | Yes/No | –¹ |  | Yes | ALL is No, so it never shows in the branch switcher |
| GoLive | Date and time |  |  |  | Day 0. Enter the date with the time 6:00 AM, as for Due (BK-5). Set by the Control Tower Lead |

### 5.2 Roles · `/Lists/Roles`

The twelve roles of the Landscape Map.

| Column | Type | Required | Index | Default | Rule |
|---|---|---|---|---|---|
| Title | Single line of text | Yes |  |  | Full name: Rates & Master Data |
| RoleCode | Single line of text | Yes | Yes, unique |  | Validation: =AND(EXACT([RoleCode],UPPER([RoleCode])),LEN([RoleCode])>=2,LEN([RoleCode])<=12,ISERROR(FIND(" ",[RoleCode]))) Message: "Use 2 to 12 capitals, no spaces." |
| ShortName | Single line of text | Yes |  |  | The chip: Rates |
| HolderTitle | Single line of text | Yes |  |  | One holder: Operator. Used in "Operator asks Rates". Added in the kit (BK-4) |
| Mission | Single line of text |  |  |  | One line on the Map. Added in the kit (BK-4) |
| CustodianRoleCode | Single line of text |  |  |  | For digital and outside roles: the role that holds their tasks. Added in the kit (BK-4) |
| Layer | Choice | Yes |  |  | Steering, Branch, Build, Operations, Outside |
| IsDigital | Yes/No | –¹ |  | No | Yes only for the AI Intake Agent |
| IsExternal | Yes/No | –¹ |  | No | Yes for Customers and Carriers |
| SortRank | Number, 0 decimals | Yes |  |  | Order on the Map and the chips (BK-2) |

### 5.3 ReasonCodes · `/Lists/ReasonCodes`

The twenty reasons for a manual touch. Codes are never renamed.

| Column | Type | Required | Index | Default | Rule |
|---|---|---|---|---|---|
| Title | Single line of text | Yes |  |  | The words on the chip |
| Code | Single line of text | Yes | Yes, unique |  | Validation: =AND(EXACT([Code],UPPER([Code])),LEN([Code])>=3,LEN([Code])<=24,ISERROR(FIND(" ",[Code]))) Message: "Use 3 to 24 capitals, no spaces." |
| Step | Choice | Yes | Yes |  | Order intake, Rate, Carrier booking, Documents, Status, Customs data, Invoice, Cost match, Any step |
| OwnerRoleCode | Single line of text | Yes |  |  | The role that removes the cause |
| Active | Yes/No | –¹ |  | Yes | Retire a code with No. Never delete it |
| SortRank | Number, 0 decimals | Yes |  |  | Step order, then code order (BK-2) |

### 5.4 Milestones · `/Lists/Milestones`

Six rows, the six gates. No more.

| Column | Type | Required | Index | Default | Rule |
|---|---|---|---|---|---|
| Title | Single line of text | Yes |  |  | Booked, Picked up, In Transit, Arrived, Delivered, Proof of Delivery |
| Code | Single line of text | Yes | Yes, unique |  | BOOKED, PICKEDUP, INTRANSIT, ARRIVED, DELIVERED, POD |
| GateDay | Number, 0 decimals | Yes |  |  | 0, 20, 60, 90, 120, 365 (BK-2) |
| TargetTotal | Single line of text |  |  |  | Text, so a blank stays honest: 68% |
| TargetGC | Single line of text |  |  |  | General cargo: 84% |
| TargetNote | Single line of text |  |  |  | Guide, Baseline, Standard products, or blank |
| IsGate | Yes/No | –¹ |  | Yes |  |

### 5.5 RoleHolders · `/Lists/RoleHolders`

Who holds which role in which branch. The Control Tower Lead keeps it.

| Column | Type | Required | Index | Default | Rule |
|---|---|---|---|---|---|
| Title | Single line of text | Yes |  |  | Typed by the steward: HOU-01 · Branch Manager |
| Branch | Lookup | Yes | Yes, by Restrict delete |  | Branches, show Title. Restrict delete |
| BranchCode | Single line of text | Yes | Yes |  | Copied from the branch. ALL for company roles |
| Role | Lookup | Yes | Yes, by Restrict delete |  | Roles, show Title. Restrict delete |
| RoleCode | Single line of text | Yes | Yes |  | Copied from the role |
| Person | Person |  |  |  | People only, one person |
| PersonEmail | Single line of text |  | Yes |  | The sign-in name, lower case. It must equal what User().Email returns |
| IsPrimary | Yes/No | –¹ |  | Yes | The one who receives questions for the role |
| ActiveFrom | Date only | Yes |  | Today |  |
| ActiveTo | Date only |  |  |  | Blank means current |

### 5.6 Tasks · `/Lists/Tasks`

The program tasks. Never a shipment.

| Column | Type | Required | Index | Default | Rule |
|---|---|---|---|---|---|
| Title | Single line of text | Yes |  |  | The line on the desk |
| TaskCode | Single line of text |  | Yes |  | CT- plus the item ID on four digits. The app writes it. Not unique (BK-3) |
| Branch | Lookup | Yes | Yes, by Restrict delete |  | Branches, show Title. Restrict delete |
| BranchCode | Single line of text | Yes | Yes |  |  |
| OwnerRole | Lookup |  |  |  | Roles, show Title. No relationship rule |
| OwnerRoleCode | Single line of text | Yes | Yes |  | The responsible role. The desk filters on it |
| Assignee | Person |  |  |  | Held by. Blank means the role |
| AssigneeEmail | Single line of text |  | Yes |  |  |
| RequestedBy | Person | Yes |  |  | The person who booked the task |
| RequestedByEmail | Single line of text | Yes |  |  | Lower case |
| RequestedByRoleCode | Single line of text | Yes |  |  | The asking role. The desk says "Asked by Control Tower" |
| Status | Choice | Yes | Yes | Booked | Booked, In Transit, Delivered. Overdue is never stored |
| Due | Date and time | Yes | Yes |  | Written at 12:00 UTC on the due day (BK-5) |
| MilestoneCode | Single line of text |  |  |  | The gate the task serves |
| Hot | Yes/No | –¹ |  | No | The lead's flag. The cockpit marks hot tasks |
| ProofRequired | Yes/No | –¹ |  | No | Evidence before Delivered |
| ProofHint | Single line of text |  |  |  | What delivered means, one line |
| ProofOnFile | Yes/No | –¹ |  | No | Set when a link or a file is stored |
| ProofLink | Hyperlink |  |  |  | A link only. Files go to Evidence |
| ClosedOn | Date and time |  |  |  | Flow 4 writes it |
| NotifySent | Yes/No | –¹ |  | No | Flow 4 stops when Yes |
| Notes | Multiple lines of text, plain |  |  |  | The one-line description |

### 5.7 Questions · `/Lists/Questions`

Questions to a role, never to a person.

| Column | Type | Required | Index | Default | Rule |
|---|---|---|---|---|---|
| Title | Single line of text | Yes |  |  | The question, one line |
| Body | Multiple lines of text, plain |  |  |  |  |
| BranchCode | Single line of text | Yes | Yes |  | ALL for the starter FAQ |
| ToRoleCode | Single line of text | Yes | Yes |  | A role code |
| AskedBy | Person | Yes |  |  |  |
| AskedByEmail | Single line of text | Yes |  |  | Lower case |
| AskedByRoleCode | Single line of text | Yes |  |  | The post says "Operator asks Rates" |
| Assignee | Person |  |  |  | Flow 2 writes it |
| AssigneeEmail | Single line of text |  |  |  | Flow 2 writes it |
| Status | Choice | Yes | Yes | Open | Open, Answered, Escalated |
| Due | Date and time | Yes | Yes |  | Asked plus 48 hours, exact time (BK-5) |
| Escalated | Yes/No | –¹ |  | No | Flow 3's stop flag |

### 5.8 Answers · `/Lists/Answers`

This list is the FAQ. There is no second FAQ list.

| Column | Type | Required | Index | Default | Rule |
|---|---|---|---|---|---|
| Title | Single line of text | Yes |  |  | The answer, one line |
| Body | Multiple lines of text, plain | Yes |  |  | The detail. The app writes the one line when there is no detail |
| QuestionLink | Lookup | Yes | Yes, by Restrict delete |  | Questions, show Title. Restrict delete. Not named Question: SharePoint's REST interface calls a lookup's ID QuestionId, the name of the number column below (BK-20) |
| QuestionId | Number, 0 decimals | Yes | Yes |  | The question's ID, copied |
| QuestionTitle | Single line of text | Yes |  |  | Copied in the same Patch. The FAQ search reads it |
| RoleCode | Single line of text | Yes | Yes |  | The answering role |
| AnsweredBy | Person | Yes |  |  |  |
| InFAQ | Yes/No | –¹ |  | Yes | No keeps a reply out of the FAQ |

### 5.9 TouchLog · `/Lists/TouchLog`

One row per manual touch. Created by the app, never edited.

| Column | Type | Required | Index | Default | Rule |
|---|---|---|---|---|---|
| Title | Single line of text | Yes |  |  | The reason's words |
| BranchCode | Single line of text | Yes | Yes |  |  |
| Reason | Lookup |  | Yes, by Restrict delete |  | ReasonCodes, show Title. Restrict delete |
| ReasonCode | Single line of text | Yes | Yes |  |  |
| Step | Choice | Yes | Yes |  | Order intake, Rate, Carrier booking, Documents, Status, Customs data, Invoice, Cost match, Any step. The same nine values as ReasonCodes |
| Note | Single line of text |  |  |  | One line, optional |
| WeekStart | Date and time | Yes | Yes |  | Monday of the week, 12:00 UTC |

### 5.10 Decisions · `/Lists/Decisions`

Decisions the stewards keep. No app screen in the pilot.

| Column | Type | Required | Index | Default | Rule |
|---|---|---|---|---|---|
| Title | Single line of text | Yes |  |  |  |
| BranchCode | Single line of text |  | Yes |  | Blank means the whole pilot. Validation: =OR([BranchCode]="",AND(EXACT([BranchCode],UPPER([BranchCode])),LEN([BranchCode])<=12,ISERROR(FIND(" ",[BranchCode])))) |
| DecidedBy | Person |  |  |  |  |
| Status | Choice | Yes | Yes | Proposed | Proposed, Made, Superseded |
| Due | Date only |  | Yes |  | The CEO clears a blocker inside 48 hours |
| Body | Multiple lines of text, plain | Yes |  |  | The decision |
| DecidedOn | Date only |  |  |  |  |

### 5.11 Risks · `/Lists/Risks`

Risks the stewards keep. No app screen in the pilot.

| Column | Type | Required | Index | Default | Rule |
|---|---|---|---|---|---|
| Title | Single line of text | Yes |  |  |  |
| BranchCode | Single line of text |  | Yes |  | Same blank rule as Decisions |
| OwnerRoleCode | Single line of text | Yes | Yes |  |  |
| Status | Choice | Yes | Yes | Open | Open, Watching, Closed |
| Impact | Choice | Yes |  |  | Low, Medium, High |
| Due | Date only |  |  |  |  |
| Body | Multiple lines of text, plain |  |  |  |  |

### 5.12 The index set

| List | Indexed columns, the whole set |
|---|---|
| Branches | BranchCode (unique) |
| Roles | RoleCode (unique) |
| ReasonCodes | Code (unique), Step |
| Milestones | Code (unique) |
| RoleHolders | Branch (lookup), BranchCode, Role (lookup), RoleCode, PersonEmail |
| Tasks | TaskCode, Branch (lookup), BranchCode, OwnerRoleCode, AssigneeEmail, Status, Due |
| Questions | BranchCode, ToRoleCode, Status, Due |
| Answers | QuestionLink (lookup), QuestionId, RoleCode |
| TouchLog | BranchCode, Reason (lookup), ReasonCode, Step, WeekStart |
| Decisions | BranchCode, Status, Due |
| Risks | BranchCode, OwnerRoleCode, Status |
| Evidence | TaskCode, BranchCode |

## 6. The libraries

Both: major versions only, keep the last 100, no approval, no check-out, no folders, content type Document only.

### 6.1 Evidence · `/Evidence`

Program evidence only: a test result, a signed decision. Never a shipment document.

| Column | Type | Required | Index | Default | Rule |
|---|---|---|---|---|---|
| TaskCode | Single line of text | Yes | Yes |  | The helper flow sets it with the file |
| BranchCode | Single line of text | Yes | Yes |  |  |
| Kind | Choice | Yes |  |  | File, Photo |

### 6.2 TouchlessDrops · `/TouchlessDrops`

One file a week from the Touchless Engine. Owners add, members read.

No extra columns.

TouchlessDrops takes one new file per week, named `touchless-YYYY-WW.csv`. A correction is a new file with `_v2`, `_v3`. Never overwrite: the cockpit reads the folder and keeps the highest version of each week (BK05). The header is frozen:

```
Week,BranchCode,Product,TouchlessPct,SourceFile
```

## 7. Views

People and Power BI read these views. The app does not. No default view uses [Today] or [Me], so every view keeps working past 5,000 items. Views show Title plus text codes, Status, Due and Created. No lookup or person columns in a view, no grouping, no totals.

| List | View | Default | Filter | Sort | Columns |
|---|---|---|---|---|---|
| Branches | All Items | Yes | none | Title, ascending | Title, BranchCode, Wave, CurrentGate, Active, GoLive |
| Roles | All Items | Yes | none | SortRank, ascending | Title, RoleCode, ShortName, Layer, SortRank |
| ReasonCodes | All Items | Yes | none | SortRank, ascending | Title, Code, Step, OwnerRoleCode, Active |
| Milestones | All Items | Yes | none | GateDay, ascending | Title, Code, GateDay, TargetTotal, TargetGC, TargetNote |
| RoleHolders | Holders | Yes | none | BranchCode, then RoleCode | Title, BranchCode, RoleCode, PersonEmail, IsPrimary, ActiveFrom, ActiveTo |
| Tasks | Open | Yes | Status is not equal to Delivered | Due, ascending | Title, TaskCode, BranchCode, OwnerRoleCode, Status, Due, Created |
| Tasks | Delivered | No | Status is equal to Delivered | Created, descending | Title, TaskCode, BranchCode, OwnerRoleCode, Status, Due, Created |
| Questions | Waiting | Yes | Status is not equal to Answered | Due, ascending | Title, BranchCode, ToRoleCode, Status, Due, Created |
| Questions | Answered | No | Status is equal to Answered | Created, descending | Title, BranchCode, ToRoleCode, Status, Due, Created |
| Answers | FAQ | Yes | InFAQ is equal to Yes | Created, descending | Title, QuestionTitle, RoleCode, InFAQ, Created |
| TouchLog | Recent | Yes | none | Created, descending | Title, BranchCode, ReasonCode, Step, WeekStart, Created |
| Decisions | All Items | Yes | none | Title, ascending | Title, BranchCode, Status, Due, Created |
| Risks | All Items | Yes | none | Title, ascending | Title, BranchCode, OwnerRoleCode, Status, Impact, Due |

Every list keeps exactly the views in this table. Edit the built-in All Items view into the list's default view (title, filter, sort and columns), then add the second view where there is one. The libraries keep their built-in All Documents view. *Changed:* CT01 v2 named the question views Open and Closed. Escalated questions are still unanswered, so they belong in Waiting. *Changed in v3:* Roles and ReasonCodes sort by SortRank, Milestones by GateDay, and every view names its columns, so a hand build and the script give the same lists.

## 8. The 5,000-item line

*Assumption:* one branch over 120 days stays under 5,000 rows in every list. Build as if wave 2 is coming anyway. Before any list reaches 4,000 rows:

1. Create `Tasks_Archive` by the same contract as Tasks. Not on day 1: two live schemas drift.
2. Copy Delivered rows whose ClosedOn is older than 90 days, then an owner deletes the originals.
3. Do the same for TouchLog into `TouchLog_Archive`, cut off on WeekStart.
4. Point Power BI at the live list plus the archive.

Never use item-level permissions to work around the threshold.

## 9. How the stewards keep the lists

The Control Tower Lead and the IT owner use the list forms. This is the repair door. Everyone else uses the app.

| Job | How |
|---|---|
| Set Day 0 | Branches, HOU-01: GoLive = the pilot start date, with the time 6:00 AM |
| Move a gate | Branches, HOU-01: CurrentGate, after the gate decision. The cockpit and the Map read it |
| Name a role holder | RoleHolders, New: Title `HOU-01 · Branch Manager`, Branch, BranchCode, Role, RoleCode, Person, PersonEmail in lower case, IsPrimary, ActiveFrom. Company roles use the ALL branch |
| End an assignment | One edit: clear PersonEmail, set ActiveTo, set IsPrimary to No. Then name the successor (BK-15) |
| Book a new program task | Tasks, New: Title, Branch, BranchCode, OwnerRoleCode, RequestedBy (you), RequestedByEmail (your sign-in, lower case), RequestedByRoleCode, Status Booked, Due with the time 6:00 AM, ProofRequired and ProofHint if needed. Leave TaskCode blank: the app writes it when the task first opens (BK-6) |
| Repair a wrong Delivered | Status back to Booked or In Transit **and** NotifySent to No, in the same edit. Otherwise the next delivery stays silent |
| Retire a reason code | Active = No. Never rename a code, never delete it |
| Keep a reply out of the FAQ | Answers: InFAQ = No |

The email in RoleHolders must equal the account's sign-in name, because that is what the app reads (User().Email). Where sign-in names differ from mail addresses, use the sign-in name.

## 10. Check before Part 2

- [ ] Eleven lists and two libraries exist, with the URLs above.
- [ ] Every column has the exact name, type and choice strings above. Nothing extra.
- [ ] The indexes match 5.12, created while the lists were empty.
- [ ] Attachments, folders and comments are off everywhere.
- [ ] Permissions match section 4. A member test account can add and edit a task but cannot delete it.
- [ ] HOU-01 and ALL exist in Branches after Part 2 runs, and GoLive is set on HOU-01.
