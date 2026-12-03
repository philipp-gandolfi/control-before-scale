# BK09 · The setup: SharePoint in one run, with a plan first

Kinward Freight Control Tower · Build Kit v4 · Gandolfi Insight · Nov. 26, 2026
Part 9 of 11. The fast road through Parts 1 and 2. Read it before the first run.

---

## 1. What it does, and what it does not

The setup (`python -m control_tower.setup`) builds the SharePoint part of the Control Tower on the team's site and loads the starter content. It reads `data/BK09_contract.json`, which is BK01 in machine form, and the CSV files of Part 2. One model in `control_tower/kit` writes BK01, BK02, the contract and the CSV files, and `python -m control_tower.kit check` proves they still agree (BK10 rule S1). So the setup builds exactly what those pages say.

| One run builds | As in |
|---|---|
| Eleven lists and two libraries, with versions, attachments, folders, comments and navigation set | BK01 §3, §5, §6 |
| 96 columns: names, types, required, indexes, unique values, choices, defaults, validation, lookups with Restrict delete | BK01 §5, §6 |
| The 13 views | BK01 §7 |
| The levels Work and Log, and the members' and owners' rights on all 13 lists and libraries | BK01 §4 |
| 2 branches, 12 roles, 20 reason codes, 6 gates, 27 FAQ questions with their answers | BK02 |
| The pilot branch's 72 tasks, due at 12:00 UTC from Day 0, each with its TaskCode | BK02, BK-5 |
| The role holders, if their file is filled in | BK01 §9 |

It does **not** create the team, build the app, the flows or the cockpit, or delete a list, a column, a row or a file. Parts 3 to 5 stay a build in the browser, done once, because one app serves every branch (BK-22). The setup talks only to Microsoft's sign-in and to Kinward Freight's own site, and it writes a plan file and a log file on the PC that runs it.

**Plan first (rule S2).** Every run reads the site and writes `BK09_plan_<time>.txt` with each change it would make, one per line. Nothing is changed until you type YES. Then it makes those changes and only those. If the site changed between the plan and the YES, so that a change is needed that is not in the plan, the run stops before that change and asks for a new plan.

## 2. Before the first run

| # | Step | Who |
|---|---|---|
| 1 | **App registration, once.** Microsoft Entra admin center: App registrations, New registration. Name `Control Tower Setup`, accounts in this organizational directory only. Under Authentication, **Add a platform**, **Mobile and desktop applications**, custom redirect URI `http://localhost`. Copy the Application (client) ID. Under API permissions, add **SharePoint, Delegated, AllSites.FullControl**, then **Grant admin consent** for Kinward Freight. No secret, no certificate. Delete the registration after the last branch is built (decision E2) | An Entra admin |
| 2 | **The team exists** as BK01 §1 and §2 describe: tenant check, team Control Tower, private channel Stewards, site language English (United States), time zone Central | IT |
| 3 | **Who signs in:** the Control Tower Lead, an owner of the team. That person becomes RequestedBy, AskedBy and AnsweredBy on the starter rows, as in BK02. IT can drive the keyboard | Control Tower Lead |
| 4 | **Python 3.12 or newer, installed by IT** (decision E4). `python --version`. No package to install: the setup uses the standard library only (decision E3) | IT |
| 5 | **The kit in one folder,** unpacked from the versioned ZIP (decision E5), unchanged. Run the commands in the folder that holds `control_tower` and `data`. First `python -m control_tower.kit verify`: it checks every file against the release record and ends with "all … files match" | IT |
| 6 | **Day 0,** the date of the CEO's mandate, as YYYY-MM-DD | Control Tower Lead |
| 7 | **Optional: the crew.** Copy `data/BK02_seed_RoleHolders_template.csv`, fill in PersonEmail with each sign-in name in lower case, one row per person, one Primary per role. Rows without an email are skipped. The crew can also come in a later run | Branch Manager |

Delegated rights mean the setup can do only what the signed-in person can do, and it touches only the site you name. Microsoft documents the narrower right Sites.Selected for SharePoint REST only for applications acting on their own, not for a person signed in, so the kit uses AllSites.FullControl for a few days and then deletes the registration. Without step 1 the sign-in stops and names the missing setting. If Kinward Freight's rules forbid such a registration, build by hand from BK01 and load with the Starter Load app in BK02.

## 3. The run

Open a terminal in the kit folder. First the plan only, then the real run:

```
python -m control_tower.setup --site https://TENANT.sharepoint.com/sites/TEAM --client-id APP-ID --golive YYYY-MM-DD --plan-only
python -m control_tower.setup --site https://TENANT.sharepoint.com/sites/TEAM --client-id APP-ID --golive YYYY-MM-DD --holders crew.csv
```

What happens:

1. It checks every input file and option. A wrong file or date stops here, before any sign-in, with exit code 2.
2. A browser window opens on Microsoft's sign-in page. Sign in as the Control Tower Lead. The page returns to the setup on this PC by itself (`http://localhost`). The setup listens on both loopback addresses, 127.0.0.1 and ::1, because a browser may resolve `localhost` to either (CT10 finding 5). If no window opens, the address is printed: copy it into a browser.
3. **PLAN.** It reads the site and works through six steps without changing anything: lists and libraries, columns, views, permissions, starter content, check. It writes the plan file and prints how many changes it holds.
4. Type `YES`. **APPLY.** It goes through the six steps again and makes the changes of the plan.
5. The last lines read `Result: done, 0 problems.` and name the log file. File the plan and the log in Handover/Setup (BK11, BK07 T21).

A run takes a few minutes. Switch no flow on before it is done (BK02).

**If the browser sign-in is blocked on this PC.** Some tenants allow sign-in only in certain ways. As a fallback, and only where IT allows it, add `--device-code`: the setup shows a code on screen, you open the address it names on any device and enter the code. Microsoft recommends blocking this kind of sign-in where it is not needed, which is why it is off by default. The code is shown on screen only; it never goes into the log.

## 4. The options

| Option | What it does |
|---|---|
| `--site` | The team's site. Required |
| `--client-id` | The Application (client) ID from step 1. Required |
| `--tenant` | Default: `NAME.onmicrosoft.com` from the site address. Give the tenant ID if the sign-in cannot find the tenant |
| `--golive` | Day 0 of the branch. Without it the setup builds everything except the tasks; run it again with the date later |
| `--holders` | The filled-in copy of the holders template |
| `--plan-only` | Writes the plan and stops. Changes nothing |
| `--yes` | Applies the plan without the YES question |
| `--device-code` | Sign-in with a code on another device (section 3). Only where IT allows it |
| `--branch`, `--branch-name`, `--wave` | A later branch (section 7). Default branch: HOU-01 |
| `--tasks` | Another task file in the columns of `BK02_seed_Tasks.csv` |
| `--kit` | The kit folder, if you run the command from somewhere else |

## 5. Running it again

Running it again is safe, and it is the answer to most stops. The setup creates what is missing, never changes or deletes a row, and brings settings, views, the two levels and the list rights back to BK01. It never changes a column it finds; it reports a column that differs from BK01, with the fix. A second run of the same command plans 0 changes and stops there.

| Situation | What the setup does |
|---|---|
| A run stopped: network, throttling, a closed window | The next plan holds only what is still missing. A task whose TaskCode was not yet written gets it. A view keeps its columns: new ones are added before old ones go |
| SharePoint asks it to slow down | Waits as long as SharePoint says, then goes on |
| The lists were built by hand from BK01 | Checks every column and reports each difference with `!` |
| The branch's tasks are in use: a title changed, a task added | Loads no tasks for that branch |
| Day 0 in Branches differs from `--golive` | Stops before any change. If Day 0 really moved, correct GoLive in the list first; the tasks already loaded keep their dates |
| SharePoint cannot convert Day 0 into the site's time zone | Stops (exit 3). It never guesses the day (rule S3). Check the site's regional settings and run again |
| A person is not found in the tenant | Skips that row and reports it |
| Two Primary holders for one role | Reports it |
| SharePoint offers no switch for comments | One note: switch them off by hand |
| Time zone differs from BK01 §2 | One note |
| Answers has a column Question from a v2 build | Reports it: delete it while Answers is empty (BK-20) |
| The site changed after the plan | Stops before the first change that is not in the plan. Run again for a new plan |
| The first apply stops in step 4 with a right that is not in the plan | When a list stops inheriting, SharePoint copies the site's rights to it. If the tenant adds a right the plan could not see, run again: the lists now carry their own rights, and the new plan reads them |

Exit codes: **0** done, no problems · **1** done, problems listed with `!` · **2** an input problem, nothing written · **3** stopped by SharePoint, the sign-in or an unexpected error, with the step named; fix the cause and run again.

**The log (rule S5)** holds the account, the site, every change made and every problem. It never holds a token, a sign-in code or the sign-in address; those appear on screen only. Anything shaped like a CargoWise job number, such as S00012345, is blanked out of the log as well, should one ever arrive inside an error text. *Assumption:* a CW1 job number is one to three capitals and six to ten digits; the CargoWise Specialist confirms Kinward Freight's pattern (BK11 B14).

## 6. How it was tested, and what is left to test

`tests/test_setup.py` runs the setup against a stand-in for SharePoint and the sign-in service (`tests/fake_sharepoint.py`), including the browser sign-in with PKCE: 33 tests, all passing on Nov. 26, 2026 (one checks the IPv6 listener and is skipped on a machine without IPv6), together with the 31 engine tests. They cover a full build checked line by line against the contract, a second run that plans nothing, a plan-only run, the plan file, a change outside the plan, a run without Day 0, Day 0 entered by hand at midnight in summer, a Day 0 the site cannot convert, a run that breaks off in the middle of the tasks, throttling, an expired sign-in, the device-code fallback, a log without secrets, a view whose columns are wrong and out of order, a new list whose default view has no sort (the case of CT10 finding 1), a job number inside an error text, tasks in use, a v2 Answers list, wrong input files, Excel files with semicolons, unknown people, an extra writer on the site, and a site whose members hold Contribute instead of Edit. The code passes ruff and pyright without a finding.

Run the tests on the PC with `python -m unittest discover -s tests`, no package needed.

The stand-in is stricter than SharePoint in many points, but it is not SharePoint. So the first real run goes to a **test team**: create one, run the setup there, run BK07 T2 with a member test account, then run it on the Control Tower team.

## 7. A later branch

One app serves every branch (BK-22). A new branch is a row in Branches, its role holders and its tasks, and one command adds all three:

```
python -m control_tower.setup --site ... --client-id ... --branch CODE --branch-name NAME --golive YYYY-MM-DD --holders crew.csv --tasks wave_tasks.csv
```

| Rule | |
|---|---|
| Code | 2 to 12 capitals, digits or hyphens, never ALL. The setup creates the row: name, United States, `--wave` (default Wave 1), gate Booked, active |
| Tasks | The wave's list from the Day 120 gate pack, in the columns of `BK02_seed_Tasks.csv`. Without `--tasks` the branch gets the pilot's 72 |
| People | Add them to the Control Tower team as members. Their RoleHolders rows give them their desk |
| Nothing else | The app, the flows and the cockpit already read every branch. BK08 §4 lists the wave rules: posts, time zones, champions |

## 8. Pass when

- [ ] The real run ends with `Result: done, 0 problems.`
- [ ] Step 6 reads: Branches 2 · Roles 12 · Codes 20 · Gates 6 · Questions 27 · Answers 27 · Tasks HOU-01 72.
- [ ] A second run of the same command plans 0 changes (BK07 T22).
- [ ] BK01 §10 and BK02 §5 pass.
- [ ] Plan and log files are filed in Handover/Setup.
- [ ] The app registration is deleted after the last branch, and B4 in the binding sheet says when (BK11).

## 9. Sources

- Microsoft Learn, "Microsoft identity platform and OAuth 2.0 authorization code flow" (PKCE for public clients). https://learn.microsoft.com/entra/identity-platform/v2-oauth2-auth-code-flow
- Microsoft Learn, "Redirect URI (reply URL) outline and restrictions" (`http://localhost` with any port for desktop apps). https://learn.microsoft.com/entra/identity-platform/reply-url
- Microsoft Learn, "Block authentication flows with Conditional Access policy" (Microsoft recommends blocking or restricting device code flow). https://learn.microsoft.com/entra/identity/conditional-access/policy-block-authentication-flows
- Microsoft Learn, "Understanding Resource Specific Consent for Microsoft Graph and SharePoint Online" (Sites.Selected for SharePoint REST as an application permission). https://learn.microsoft.com/sharepoint/dev/sp-add-ins-modernize/understanding-rsc-for-msgraph-and-sharepoint-online
- Microsoft Learn, "SharePoint admin APIs authentication and authorization" (the delegated SharePoint permission AllSites.FullControl). https://learn.microsoft.com/sharepoint/dev/sp-add-ins/sharepoint-admin-apis-authentication-and-authorization
- Microsoft Learn, "Avoid getting throttled or blocked in SharePoint Online" (429 and 503, Retry-After, traffic decoration). https://learn.microsoft.com/sharepoint/dev/general-development/how-to-avoid-getting-throttled-or-blocked-in-sharepoint-online
- Microsoft Learn, "Default SharePoint groups" (Members hold Edit or Contribute, depending on the site template). https://learn.microsoft.com/sharepoint/default-sharepoint-groups
- Python documentation, "Status of Python versions" (3.12 and newer supported). https://devguide.python.org/versions/

Checked Nov. 26, 2026.
