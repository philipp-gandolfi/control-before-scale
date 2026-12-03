# BK08 · After Day 120: the road to the rollout

Kinward Freight Control Tower · Build Kit v4 · Gandolfi Insight · Nov. 26, 2026
Part 8 of 11. Read it before the Day 120 gate. Nothing here is built during the pilot, except the copies in section 5.

---

## 1. What changes, and what does not

The plan in the paper: from Day 121 the Control Tower moves from SharePoint lists to Dataverse, for row-level security and change history. The codes and the roles stay the same.

One thing stays on every road: **one app for all branches** (BK-22). Every row carries its BranchCode, so a new branch is data, not a new app: a row in Branches, its role holders and its tasks, loaded with one command (BK09 §7). The app shows each person the branch of their RoleHolders row; company roles switch between branches. The six flows and the cockpit serve every branch.

| Stays | Changes |
|---|---|
| The five screens, their words and their formulas, re-pointed to new tables | The data source: SharePoint lists become Dataverse tables |
| Text codes on every row: BranchCode, RoleCode, OwnerRoleCode, ReasonCode, TaskCode | Lookups become real relationships; the codes become alternate keys |
| The three task statuses, the six gates, the twenty reason codes, the choice strings | Choice columns become Dataverse choices with the same labels |
| The six flows' steps and messages | The triggers move from SharePoint to Dataverse |
| The weekly file, its frozen header and the Touchless Engine | Nothing. The engine and TouchlessDrops stay as they are |
| The Evidence library | Nothing. Files stay in SharePoint; the task keeps the link |
| The cockpit's five tiles | Power BI re-points the list queries to the Dataverse connector |

Everything the pilot does today was chosen so that this is a move, not a rewrite: one name per column, no calculated columns, no item permissions, no folders, no managed metadata, no person's name in a screen.

## 2. The licence decision for the Day 120 gate

Dataverse is a premium data source. Every person who uses the app on Dataverse needs a premium Power Apps licence: Power Apps Premium per user, or a per-app licence. Microsoft lists Power Apps Premium at **$20 per user a month, billed yearly, rising to $22 from Jan. 1, 2027**, and the per-app plan at **$5 per user, per app, a month**.¹ ² *Checked Nov. 26, 2026. Kinward Freight's own agreement may differ; confirm with its Microsoft licensing partner.*

The six program flows run on their own triggers. On Dataverse they use a premium connector, and the users' Power Apps licences do not cover them. Budget a Power Automate Premium licence for the flow owner as well as the Power Apps licences, unless Kinward Freight's licensing partner confirms that the flows can run in the app's context. The helper SaveEvidence, called from the app, stays in the app's context. Confirm both with the partner before the gate.

So the Day 120 Go decision carries a cost question the pilot does not: how many people use the app in waves 1 to 4, and on which licence. The Control Tower Lead brings that count in the gate pack (task "Pack the next wave").

**If the licences are not approved,** the Control Tower stays on SharePoint, with the same one app for every branch. It costs no licence and adds no copy to maintain. In the app each person still sees only their own branch. What Dataverse would add is a lock on the lists themselves: on SharePoint, a member who opens a list directly can read the other branches' tasks and edit them. Nothing in the lists is freight, rate or customer data, members cannot delete a row, and the version history shows every change (BK01 §3 and §4). *Changed in v3:* v2 gave each wave branch its own team, site and copy of the app here.

Only if Kinward Freight wants the branches walled off from each other without Dataverse does a site per branch come back: a team, a site and a list set for each branch, built by the setup script, one copy of the app per site, and a cockpit that unions the lists. That is more administration for every later change, so it is the last road, not the next one.

## 3. The move, step by step

| Step | What | Who |
|---|---|---|
| 1 | Create a production environment with Dataverse for the Control Tower. Not Dataverse for Teams | IT & Integration |
| 2 | Create the tables from BK01, one per list, with the same column names. TaskCode, BranchCode, RoleCode and Code as alternate keys | IT |
| 3 | Security: one business unit or owner team per branch; security roles Member (read and write own branch), Steward (all branches), Owner (all, plus delete) | IT, with the Control Tower Lead |
| 4 | Move the data: export each list, import into its table in the order of BK01, resolving relationships through the codes | IT |
| 5 | Re-point the app: add the Dataverse tables, remove the lists, fix the few formulas that differ (person columns become lookups to Users; `Status.Value` becomes the choice value) | IT |
| 6 | Re-point the six flows to the Dataverse triggers and the helper H1 to the new table for TaskCode | IT |
| 7 | Re-point Power BI to the Dataverse connector | IT |
| 8 | Run the test plan BK07 again, with an account per branch, plus one new test: a member of one branch cannot see another branch's tasks, in the app or through any other door | IT, Champions |
| 9 | Cut over at a weekend: lists to read-only, final import, switch the Teams tab to the new app | IT, Control Tower Lead |
| 10 | Keep the SharePoint lists read-only for 90 days, then archive them | IT |

## 4. Waves

| Topic | Rule |
|---|---|
| Branch codes | One per branch in Branches, added with the setup script: `--branch`, `--branch-name`, `--golive` (BK09 §7). ALL stays for company roles |
| People | Add the branch's people to the Control Tower team as members, and their rows to RoleHolders (the script's `--holders`). The app finds each desk through RoleHolders |
| Wave tasks | The Control Tower Lead brings the wave's task list to the Day 120 gate (task "Pack the next wave") in the columns of `BK02_seed_Tasks.csv`; the script loads it with `--tasks`. Without it, a branch gets the pilot's 72 tasks |
| Posts | The flows keep posting in General. From the second active branch on, every post names its branch |
| Time zones | The pilot's flows run in Central time. A branch in another zone gets its own Recurrence times, or the flows loop over branches with each branch's zone stored in a column added at the move |
| The 5,000-item line | Disappears with Dataverse. On SharePoint, BK01 §8 applies, for every branch together |
| Champions | Each wave branch names one or two champions per team before its Day 0; the pilot's champions train them (task "Prepare the next crew") |

## 5. Keep a copy of the app and the flows

The app, the six flows and the helper are built once, by hand, and serve every branch. Keep exported copies with the build records, so a deletion or a bad edit is not the end of them:

| When | What | Who |
|---|---|---|
| After go-live, then after every change | make.powerapps.com: the app, Export package. Each flow, Export, Package (.zip). The cockpit: the .pbix file from Power BI Desktop | IT |
| With each copy | The date, the change and who made it, in the build records | IT |

A copy restores the app or a flow on this site. It is not a way to copy the Control Tower per branch: one app serves them all. From version 4 on, BK11 holds the full routine: the binding sheet, the monthly export and the restore rehearsal.

## 6. Sources

1. Microsoft, "New pricing for Power Apps Premium," Sept. 9, 2026. https://www.microsoft.com/en-us/licensing/news/power-apps-premium-price-update
2. Microsoft Learn, "Power Platform licensing FAQs." https://learn.microsoft.com/en-us/power-platform/admin/powerapps-flow-licensing-faq
