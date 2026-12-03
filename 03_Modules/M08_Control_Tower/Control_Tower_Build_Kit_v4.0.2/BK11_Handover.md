# BK11 · Handover: the binding sheet, export, restore and the daily look

Gandolfi Insight · Build Kit v4, part 11 · Nov. 26, 2026

The pilot must survive the people who built it. This part does that with one sheet, one routine and one rehearsal. The sheet records every ID and binding, so nothing lives only in someone's head. The routine catches a failed run or a half-done write within a day. The rehearsal restores the app, the helper, the flows and the report into a test team, and measures how long that takes (BK10 rule S13, decision E7).

Microsoft 365 standard only: a canvas app saved as one `.msapp` file, each flow exported as a package, the report as a `.pbix` file. No solution, no Dataverse, no extra licence.

## 1. The binding sheet

Fill it in once the build is done (BK07 passed). Keep it in the Control Tower team: Documents, folder `Handover`, file `Binding_Sheet_v1.md`. A new fact makes a new file `_v2`, never an edit over the old one.

| # | Binding | Where it is used | Value | Filled by |
|---|---|---|---|---|
| B1 | Tenant ID and domain | BK09 `--tenant`, the app registration | | IT |
| B2 | Site address and site ID of the Control Tower team; the same for the test team | BK09 `--site`, BK05 SiteUrl, BK04 H1 link (`YOURTENANT`) | | IT |
| B3 | List ID of each list the app and the flows use: Branches, Roles, ReasonCodes, Milestones, RoleHolders, Tasks, Questions, Answers, TouchLog; library IDs and paths of Evidence and TouchlessDrops | BK03 §1, BK04, BK05. List ID: List settings, the `List=` part of the address | | IT |
| B4 | Site time zone and language | BK01 §2. Expect Central Time and English (United States) | | IT |
| B5 | App registration: name, application (client) ID, who deletes it, and when it was deleted | BK09 step 1, decision E2 | | IT |
| B6 | Environment name and ID of the app and the flows | BK03, BK04 | | IT |
| B7 | Canvas app: name, app ID, published version, owner, co-owner | BK03 §12. App ID: Apps, the app, Details | | IT |
| B8 | Seven flows: name, flow ID, owner, co-owner. For each connection: its name, its connection ID, the account it signs in with, its environment, the flows and the app that use it, and whether it points at the test or the live team. The IT owner of the daily look and a deputy | BK04 §2, section 4 below. Flow ID: the part after `/flows/` in the flow's address. Connection ID: from the connection's page in Power Automate, Data, Connections (CT12 K11) | | IT |
| B9 | SaveEvidence as the app sees it: the four inputs (TaskCode, BranchCode, Kind, File) and the three outputs (ok, message, link), and that the app runs it with the owner's connections | BK04 §9, BK03 §8 | | IT |
| B10 | Team ID, the General and Stewards channel IDs, the app's tab and the Cockpit tab with their links; the same for the test team | BK03 §12, BK05 §7. From the channel's menu, Get link to channel | | IT |
| B11 | Power BI: workspace, report and semantic model IDs; SiteUrl as set; credentials owner; refresh time zone and the eight times; CockpitUrl in the app; Power BI Desktop version used | BK05 §7. The IDs are in the report's address | | Report author |
| B12 | Primary holder of each role on Day 0 | RoleHolders. The list is the record; this row names the date checked | | Control Tower Lead |
| B13 | The engine PC: name, Python version, folder of the exports, folder synced to TouchlessDrops, both on the same drive | BK06 | | CargoWise Specialist |
| B14 | CW1 automation users and product groups in the engine config, and Kinward Freight's job number pattern | BK06 config, BK09 log filter. The measurement contract decides them | | CargoWise Specialist |
| B15 | Build Kit version used and the ZIP file name on Drive | This kit: 4.0.2. `python -m control_tower.kit verify` proves the files | | IT |
| B16 | Last restore rehearsal: date, who, which account, the export files and their SHA-256, the versions restored, result, measured duration, links to the test runs | Section 3 | | IT |
| B17 | BK09 plan and log files of every real run | Folder `Handover/Setup` | | IT |

No value in this sheet is a password, a secret or a token. A binding that needs one names where IT keeps it, never the thing itself.

## 2. Export, every month and after every change

| What | How | File |
|---|---|---|
| The app | Power Apps Studio, the app open: **Save**, the arrow beside it, **Download a copy**. This is the one `.msapp` file. The app list's Export package makes a `.zip` instead; the kit does not use it, and a `.zip` must never be renamed to `.msapp` | `ControlTower_App_YYYY-MM-DD.msapp` |
| Each flow, H1 included | make.powerautomate.com, My flows, the flow, ⋯, Export, **Package (.zip)** | `CT_Flow_n_YYYY-MM-DD.zip`, `CT_H1_SaveEvidence_YYYY-MM-DD.zip` |
| The report | Power BI Desktop, File, Save as | `CT_Cockpit_YYYY-MM-DD.pbix` |
| The theme and the kit | Already on Drive | BK05 theme, the Build Kit ZIP |

Store the files in `Handover/Exports`, one folder per month, and write each file's SHA-256 next to it (on Windows: `certutil -hashfile FILE SHA256`). Never overwrite an export; the date in the name keeps them apart. The lists themselves need no export for the pilot: SharePoint keeps versions (BK01 §3) and the recycle bin for 93 days. That restores rows and files of an existing site, not a lost site; a full backup of the site would be a decision of its own.

## 3. The restore rehearsal, once before Day 20 and once a quarter

On a test team built with BK09 (the same command, the test site's address). One person does it, signed in with the deputy's account, so the rehearsal also proves that the deputy can.

1. **H1 first.** Import `CT_H1_SaveEvidence_…zip`: Import, Create as new, choose the SharePoint connection, then point the Get items, Create file and Update file properties steps at the test site, the Tasks list and the Evidence library. Leave it off.
2. **The app.** Apps, **Import app**, **From file (.msapp)**. In Studio, Data: remove each list and add it again from the test site; the app uses nine lists and the Evidence library (BK03 §1). In the Power Automate pane, remove SaveEvidence and add the imported H1. Set `CockpitUrl` to the test team's Cockpit tab. Save, do not publish yet.
3. **The six flows.** Import each package as new, choose the connections, point every SharePoint step at the test site and every Teams step at the test team. Leave them off.
4. **The report.** Open the `.pbix`, set SiteUrl to the test site, refresh, publish to a test workspace, pin it as the Cockpit tab in the test team's Stewards channel.
5. **Check every binding** against B2, B3, B10 and B11 of the test team. Only then switch the flows on and publish the app.
6. **Run the tests** on the test team: BK07 T5, T6, T8 to T11, T13 to T16.
7. Write the date, the account, the export files and their hashes, the result and the measured time into B16.

The rehearsal passes when every component runs against the test team's IDs, with the deputy's account, from the exports alone. The time it took is a measurement, not a promise; it tells Kinward Freight what a real restore would cost.

## 4. The daily and the weekly look

The flows repair most things by themselves (BK04 §10). This routine finds the rest. Owner: the IT owner named in B8, with the deputy.

| When | Look at | Expect | If not |
|---|---|---|---|
| Daily | Run history of the seven flows | No red run | BK04 §10 names the repair for each step |
| Weekly | Tasks, filtered Status Delivered and NotifySent No, delivered more than an hour ago | None | Flow 4 is off or failing: check its run history and its connections |
| Weekly | Questions with an answer whose Status is not Answered | None | Flow 6 sets Answered within minutes, and Flow 3 any that are past due. If one stays, check the runs of Flows 6 and 3 |
| Weekly | Evidence files without TaskCode | None | H1 stored a file but not its columns. TaskCode: the start of the file name. BranchCode: from the task with that TaskCode. Kind: from the inputs of the H1 run at the file's Created time, in its run history (CT12 K4). Fill the three columns |
| Before each Monday read | The cockpit's "Refreshed" time and the refresh history | A refresh after the last drop | Refresh by hand. If Power BI switched the schedule off after repeated failures, fix the cause and switch it on again |

## 5. The approved words

The strings in BK03 §13, the post lines in BK04 and the cockpit texts in BK05 §6 are approved wording. A change to a string is a change to the kit: it gets a new kit version and a line in BK00, not a quiet edit in Studio. Two cockpit lines are new in 4.0.1 and were approved by Gandolfi Insight on Nov. 26, 2026: "{n} weekly file(s) refused. The tiles show the last valid file." and "All gates reached." The second sentence of the first line shows only when it is true (BK-37).

## 6. Check before Day 20

- [ ] B1 to B17 are filled. B16 holds a passed rehearsal with its measured time.
- [ ] `Handover/Exports` holds this month's app, seven flow packages and the report, each with its SHA-256.
- [ ] The daily and weekly look has an owner and a deputy, and both have done it once.
- [ ] Two people can open the binding sheet: the Control Tower Lead and the IT owner.
