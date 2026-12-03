"""Generates BK01 (SharePoint), BK02 (starter content), the seed CSVs and the setup contract.

Run from the kit root: python -m control_tower.kit gen
"""
from __future__ import annotations

import csv
import json
import os

from control_tower.kit import model as D

HEAD = "Kinward Freight Control Tower · Build Kit v4 · Gandolfi Insight · Nov. 26, 2026"


def idx_label(v):
    return {"": "", "Yes": "Yes", "Unique": "Yes, unique", "Lookup": "Yes, by Restrict delete"}[v]


def req_label(typ, req):
    if typ == D.YN:
        return "–¹"
    return "Yes" if req == "Yes" else ""


def table(cols):
    rows = ["| Column | Type | Required | Index | Default | Rule |", "|---|---|---|---|---|---|"]
    for name, typ, req, idx, dflt, rule in cols:
        rows.append(f"| {name} | {typ} | {req_label(typ, req)} | {idx_label(idx)} | {dflt} | {rule} |")
    return "\n".join(rows)


def list_sections():
    parts = []
    for i, (name, url, note, cols) in enumerate(D.LISTS, 1):
        parts.append(f"### 5.{i} {name} · `{url}`\n\n{note}\n\n{table(cols)}")
    return "\n\n".join(parts)


def lib_sections():
    parts = []
    for i, (name, url, note, cols) in enumerate(D.LIBRARIES, 1):
        body = table(cols) if cols else "No extra columns."
        parts.append(f"### 6.{i} {name} · `{url}`\n\n{note}\n\n{body}")
    return "\n\n".join(parts)


def index_summary():
    lines = []
    for name, _, _, cols in D.LISTS + D.LIBRARIES:
        idx = [c[0] + (" (unique)" if c[3] == "Unique" else " (lookup)" if c[3] == "Lookup" else "")
               for c in cols if c[3]]
        if idx:
            lines.append(f"| {name} | {', '.join(idx)} |")
    return "| List | Indexed columns, the whole set |\n|---|---|\n" + "\n".join(lines)


BK01 = """# BK01 · SharePoint: team, site, lists and permissions

{head}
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

{lists}

### 5.12 The index set

{indexes}

## 6. The libraries

Both: major versions only, keep the last 100, no approval, no check-out, no folders, content type Document only.

{libs}

TouchlessDrops takes one new file per week, named `touchless-YYYY-WW.csv`. A correction is a new file with `_v2`, `_v3`. Never overwrite: the cockpit reads the folder and keeps the highest version of each week (BK05). The header is frozen:

```
Week,BranchCode,Product,TouchlessPct,SourceFile
```

## 7. Views

People and Power BI read these views. The app does not. No default view uses [Today] or [Me], so every view keeps working past 5,000 items. Views show Title plus text codes, Status, Due and Created. No lookup or person columns in a view, no grouping, no totals.

{views}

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
"""


def views_table():
    words = {"Eq": "is equal to", "Neq": "is not equal to"}
    rows = ["| List | View | Default | Filter | Sort | Columns |", "|---|---|---|---|---|---|"]
    for lst, title, dflt, flt, sort, cols in D.VIEWS:
        f = "none"
        if flt:
            val = {"1": "Yes", "0": "No"}.get(flt[2], flt[2]) if flt[3] == "Boolean" else flt[2]
            f = f"{flt[1]} {words[flt[0]]} {val}"
        if len(sort) > 1 and all(a for _, a in sort):
            srt = ", then ".join(c for c, _ in sort)
        else:
            srt = "; ".join(f"{c}, {'ascending' if a else 'descending'}" for c, a in sort)
        rows.append(f"| {lst} | {title} | {'Yes' if dflt else 'No'} | {f} | {srt} | {', '.join(cols)} |")
    return "\n".join(rows)


TYPE = {D.T: "Text", D.NOTE: "Note", D.NUM: "Number", D.YN: "Boolean", D.CH: "Choice",
        D.DO: "DateOnly", D.DT: "DateTime", D.PER: "User", D.LK: "Lookup", D.URL: "URL"}
LABEL = {"DeleteListItems": "Delete Items", "DeleteVersions": "Delete Versions", "EditListItems": "Edit Items"}
SEEDS = {"Branches": ("BK02_seed_Branches.csv", "BranchCode"), "Roles": ("BK02_seed_Roles.csv", "RoleCode"),
         "ReasonCodes": ("BK02_seed_ReasonCodes.csv", "Code"), "Milestones": ("BK02_seed_Milestones.csv", "Code")}


def contract():
    """BK01 in machine form, read by the setup script BK09_ct_setup.py."""
    D.checks()
    members = {name: level for level, names in D.PERMISSIONS for name in names}
    lists = []
    for kind, coll in (("list", D.LISTS), ("library", D.LIBRARIES)):
        for name, url, note, cols in coll:
            entry = {"title": name, "kind": kind, "url": url, "description": note,
                     "versions": D.VERSIONS[kind], "members": members[name], "columns": [], "views": []}
            for c in cols:
                col = {"name": c[0], "type": TYPE[c[1]], "required": c[2] == "Yes" and c[1] != D.YN,
                       "indexed": c[3] != "", "unique": c[3] == "Unique"}
                if c[1] == D.YN:
                    col["default"] = "1" if c[4] == "Yes" else "0"
                elif c[4] == "Today":
                    col["default"] = "[today]"
                elif c[4]:
                    col["default"] = c[4]
                if c[1] == D.CH:
                    col["choices"] = D.CHOICES[(name, c[0])]
                if (name, c[0]) in D.VALIDATION:
                    formula, message = D.VALIDATION[(name, c[0])]
                    col["validation"] = {"formula": formula, "message": message}
                if c[1] == D.LK:
                    target, restrict = D.LOOKUPS[(name, c[0])]
                    col["lookup"] = {"list": target, "show": "Title", "restrict": restrict}
                entry["columns"].append(col)
            for lst, title, dflt, flt, sort, vcols in D.VIEWS:
                if lst == name:
                    entry["views"].append({"title": title, "default": dflt,
                                           "filter": None if not flt else {"op": flt[0], "column": flt[1], "value": flt[2], "type": flt[3]},
                                           "sort": [{"column": c, "ascending": a} for c, a in sort], "columns": vcols})
            if name in SEEDS:
                entry["seed"] = {"file": SEEDS[name][0], "key": SEEDS[name][1]}
            lists.append(entry)
    return {
        "kit": "Kinward Freight Control Tower · Build Kit v4",
        "made": "2026-11-26",
        "note": "Generated from the kit's single source. Do not edit by hand: change BK01 and regenerate.",
        "lists": lists,
        "levels": {name: {"from": "Contribute", "remove": rights,
                          "description": "Contribute without " + ", ".join(LABEL[r] for r in rights[:-1]) + " and " + LABEL[rights[-1]] + ". Control Tower, BK01 section 4."}
                   for name, rights in D.LEVELS.items()},
        "files": {"tasks": "BK02_seed_Tasks.csv", "faq": "BK02_seed_FAQ.csv",
                  "holders_template": "BK02_seed_RoleHolders_template.csv"},
        "expected": {"Branches": len(D.BRANCHES), "Roles": len(D.ROLES), "ReasonCodes": len(D.REASONS),
                     "Milestones": len(D.MILESTONES), "Tasks": len(D.TASKS), "FAQ": len(D.FAQ)},
        "time": {"due_hour_utc": 12, "site_time_zone": "(UTC-06:00) Central Time (US and Canada)", "site_time_zone_id": 11},
    }


def ps(s):
    return '"' + str(s).replace('"', '""') + '"'


def pb(b):
    return "true" if b else "false"


def fx_table(name, records):
    lines = [f"{name} = Table("]
    for i, rec in enumerate(records):
        body = ", ".join(f"{k}: {v}" for k, v in rec)
        lines.append(f"    {{{body}}}" + ("," if i < len(records) - 1 else ""))
    lines.append(");")
    return "\n".join(lines)


def seeds_formulas():
    out = []
    out.append('LoaderEmail = Lower(User().Email);')
    out.append('LoaderPerson = {Claims: "i:0#.f|membership|" & LoaderEmail, DisplayName: User().FullName, '
               'Email: LoaderEmail, Department: "", JobTitle: "", Picture: ""};')
    out.append(fx_table("seedBranches", [
        [("BranchCode", ps(b[0])), ("Title", ps(b[1])), ("City", ps(b[2])), ("Country", ps(b[3])),
         ("Wave", ps(b[4])), ("Gate", ps(b[5])), ("Active", pb(b[6]))] for b in D.BRANCHES]))
    out.append(fx_table("seedRoles", [
        [("Code", ps(r[0])), ("Title", ps(r[1])), ("Short", ps(r[2])), ("Holder", ps(r[3])),
         ("Mission", ps(r[4])), ("Custodian", ps(r[5])), ("Layer", ps(r[6])),
         ("Digital", pb(r[7])), ("External", pb(r[8])), ("Rank", str(r[9]))] for r in D.ROLES]))
    out.append(fx_table("seedReasons", [
        [("Code", ps(r[0])), ("Title", ps(r[1])), ("Step", ps(r[2])), ("Owner", ps(r[3])),
         ("Rank", str((i + 1) * 10))] for i, r in enumerate(D.REASONS)]))
    out.append(fx_table("seedMilestones", [
        [("Title", ps(m[0])), ("Code", ps(m[1])), ("GateDay", str(m[2])), ("Total", ps(m[3])),
         ("GC", ps(m[4])), ("Note", ps(m[5]))] for m in D.MILESTONES]))
    out.append(fx_table("seedTasks", [
        [("Owner", ps(t[0])), ("Title", ps(t[1])), ("Notes", ps(t[2])), ("Milestone", ps(t[3])),
         ("DueDay", str(t[4])), ("ProofRequired", pb(t[5])), ("ProofHint", ps(t[6])),
         ("AskedBy", ps(t[7]))] for t in D.TASKS]))
    out.append(fx_table("seedFaq", [
        [("Question", ps(f[0])), ("Answer", ps(f[1])), ("Role", ps(f[2]))] for f in D.FAQ]))
    return "\n\n".join(out)


def _report(what: str, count_noun: str, pad: str = "    ") -> str:
    lines = ["Set(varBusy, false);",
             "If(",
             "    IsEmpty(colLoadErr),",
             f'    Notify("{what}: every row is there, once.", NotificationType.Success),',
             f'    Notify(CountRows(colLoadErr) & " {count_noun} not right, first: " & First(colLoadErr).Row'
             ' & " (" & First(colLoadErr).Why & "). Tap again: it adds only missing rows.'
             ' A row that is there twice: delete one copy in the list first.", NotificationType.Error)',
             ")"]
    return ("\n" + pad).join(lines)


def _simple(name, label, seed, lst, key_col, key_seed, body, what, noun):
    return (name, label, f"""// One row at a time: a read or a write that fails is counted, never skipped (CT11 K3).
// Then a check: every seed key is in the list exactly once (CT12 K3). Only that earns the success line.
If(
    !varBusy,
    Set(varBusy, true);
    Clear(colLoadErr);
    ForAll(
        {seed} As s,
        IfError(
            With(
                {{have: LookUp({lst}, {key_col} = s.{key_seed})}},
                If(
                    IsBlank(have.ID),
                    With(
                        Patch({lst}, Defaults({lst}), {{
{body}
                        }}),
                        true
                    ),
                    true
                )
            ),
            Collect(colLoadErr, {{Row: s.{key_seed}, Why: FirstError.Message}}); false
        )
    );
    ForAll(
        {seed} As s,
        IfError(
            With(
                {{n: CountRows(Filter({lst}, {key_col} = s.{key_seed}))}},
                If(
                    n = 1, true,
                    Collect(colLoadErr, {{Row: s.{key_seed}, Why: If(n = 0, "not in the list", "in the list " & n & " times")}}); false
                )
            ),
            Collect(colLoadErr, {{Row: s.{key_seed}, Why: FirstError.Message}}); false
        )
    );
    {_report(what, noun)}
)""")


BUTTONS = [
    _simple("btnBranches", "1 · Branches", "seedBranches", "Branches", "BranchCode", "BranchCode",
            """                            Title: s.Title, BranchCode: s.BranchCode, City: s.City, Country: s.Country,
                            Wave: {Value: s.Wave}, CurrentGate: {Value: s.Gate}, Active: s.Active""", "Branches",
            "branch rows are"),
    _simple("btnRoles", "2 · Roles", "seedRoles", "Roles", "RoleCode", "Code",
            """                            Title: s.Title, RoleCode: s.Code, ShortName: s.Short, HolderTitle: s.Holder,
                            Mission: s.Mission, CustodianRoleCode: s.Custodian, Layer: {Value: s.Layer},
                            IsDigital: s.Digital, IsExternal: s.External, SortRank: s.Rank""", "Roles",
            "role rows are"),
    _simple("btnReasons", "3 · Reason codes", "seedReasons", "ReasonCodes", "Code", "Code",
            """                            Title: s.Title, Code: s.Code, Step: {Value: s.Step},
                            OwnerRoleCode: s.Owner, Active: true, SortRank: s.Rank""", "Reason codes",
            "reason codes are"),
    _simple("btnMilestones", "4 · Milestones", "seedMilestones", "Milestones", "Code", "Code",
            """                            Title: s.Title, Code: s.Code, GateDay: s.GateDay,
                            TargetTotal: s.Total, TargetGC: s.GC, TargetNote: s.Note, IsGate: true""", "Milestones",
            "milestones are"),
    ("btnTasks", "5 · Tasks", """// The missing starter tasks, each with its TaskCode, and any TaskCode a stopped tap left empty (CT11 K3).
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
        """ + _report("Tasks", "tasks are", " " * 8) + """
    )
)"""),
    ("btnFaq", "6 · FAQ", """// Missing FAQ questions and the answers they lack; both writes of an entry sit in one handler (CT11 K3).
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
    """ + _report("FAQ", "FAQ entries are") + """
)"""),
]


def bk02():
    per_role = D.checks()
    role_counts = ", ".join(f"{k} {v}" for k, v in per_role.items())
    proof_yes = sum(1 for t in D.TASKS if t[5])
    buttons = "\n\n".join(f"**{n}** · Text `\"{label}\"` · OnSelect:\n\n```powerfx\n{f}\n```" for n, label, f in BUTTONS)
    return f"""# BK02 · Starter content

{HEAD}
Part 2 of 11. Load it after Part 1 and **before** any flow in Part 4 is switched on. A flow that is on would post once for every question in the starter FAQ.

## 1. What gets loaded

| List | Rows | Source |
|---|---:|---|
| Branches | {len(D.BRANCHES)} | HOU-01 Houston, and ALL for company roles. *Assumption: pilot branch HOU-01 (Tor A)* |
| Roles | {len(D.ROLES)} | The twelve roles of the Landscape Map, with the words of the approved prototype |
| ReasonCodes | {len(D.REASONS)} | Reason codes v1, Blueprint §4.3 |
| Milestones | {len(D.MILESTONES)} | The six gates and the program targets from the project basis. Day 60 and Day 90 are guides |
| Tasks | {len(D.TASKS)} | Six per role from CT03, with the Blueprint corrections. {proof_yes} need evidence. By responsible role: {role_counts} |
| Questions and Answers | {len(D.FAQ)} each | The starter FAQ: CT03's 25 in the approved wording, plus two from the prototype (BK-12) |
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
{seeds_formulas()}
```

## 4. The six buttons

{buttons}

**lblCounts** · Text:

```powerfx
"Branches " & CountRows(Branches) & " · Roles " & CountRows(Roles) &
" · Codes " & CountRows(ReasonCodes) & " · Gates " & CountRows(Milestones) &
" · Tasks " & CountRows(Tasks) & " · Questions " & CountRows(Questions) &
" · Answers " & CountRows(Answers)
```

This throwaway app may show delegation warnings on the count label and in the checks after each load, which count the rows of one key with CountRows. That is fine here: the lists are small, each check counts a handful of rows, and the app is deleted after use. The production app in Part 3 must show none.

## 5. Pass when

- [ ] The label reads: Branches {len(D.BRANCHES)} · Roles {len(D.ROLES)} · Codes {len(D.REASONS)} · Gates {len(D.MILESTONES)} · Tasks {len(D.TASKS)} · Questions {len(D.FAQ)} · Answers {len(D.FAQ)}.
- [ ] Every task has a TaskCode `CT-` plus four digits. Open one task's version history or the list with UTC times: Due shows 12:00 UTC. If it does not, stop and report it. Do not edit the rows by hand.
- [ ] "Book the pilot" is due on Day 0 and "Release or hold the next wave" on Day 120.
- [ ] No flow ran. Power Automate shows no runs for the six flows, because they do not exist yet.
"""


CSV_NAMES = ["BK02_seed_Branches.csv", "BK02_seed_Roles.csv", "BK02_seed_ReasonCodes.csv", "BK02_seed_Milestones.csv",
             "BK02_seed_Tasks.csv", "BK02_seed_FAQ.csv", "BK02_seed_RoleHolders_template.csv"]


def write_csvs(data_dir: str) -> None:
    def w(name, header, rows):
        with open(os.path.join(data_dir, name), "w", newline="", encoding="utf-8") as f:
            cw = csv.writer(f)
            cw.writerow(header)
            cw.writerows(rows)
    def yn(b: object) -> str:
        return "Yes" if b else "No"

    w("BK02_seed_Branches.csv", ["BranchCode", "Title", "City", "Country", "Wave", "CurrentGate", "Active", "GoLive"],
      [list(b[:6]) + [yn(b[6]), ""] for b in D.BRANCHES])
    w("BK02_seed_Roles.csv", ["RoleCode", "Title", "ShortName", "HolderTitle", "Mission", "CustodianRoleCode", "Layer", "IsDigital", "IsExternal", "SortRank"],
      [list(r[:7]) + [yn(r[7]), yn(r[8]), r[9]] for r in D.ROLES])
    w("BK02_seed_ReasonCodes.csv", ["Code", "Title", "Step", "OwnerRoleCode", "Active", "SortRank"],
      [[r[0], r[1], r[2], r[3], "Yes", (i + 1) * 10] for i, r in enumerate(D.REASONS)])
    w("BK02_seed_Milestones.csv", ["Title", "Code", "GateDay", "TargetTotal", "TargetGC", "TargetNote", "IsGate"],
      [list(m) + ["Yes"] for m in D.MILESTONES])
    w("BK02_seed_Tasks.csv", ["No", "Title", "OwnerRoleCode", "RequestedByRoleCode", "MilestoneCode", "DueDay", "ProofRequired", "ProofHint", "Notes"],
      [[i + 1, t[1], t[0], t[7], t[3], t[4], yn(t[5]), t[6], t[2]] for i, t in enumerate(D.TASKS)])
    w("BK02_seed_FAQ.csv", ["No", "Question", "Answer", "RoleCode"],
      [[i + 1, f[0], f[1], f[2]] for i, f in enumerate(D.FAQ)])
    w("BK02_seed_RoleHolders_template.csv", ["Title", "BranchCode", "RoleCode", "Person", "PersonEmail", "IsPrimary", "ActiveFrom", "Note"],
      [[f"{b} · {next(r[1] for r in D.ROLES if r[0] == c)}", b, c, "", "", "Yes", "", n] for b, c, n in D.ROLEHOLDER_TEMPLATE])


def generate(root: str) -> list[str]:
    """Write every generated file under root. Returns the relative paths written."""
    data = os.path.join(root, "data")
    os.makedirs(data, exist_ok=True)
    files = {
        "BK01_SharePoint.md": BK01.format(head=HEAD, lists=list_sections(), indexes=index_summary(),
                                          libs=lib_sections(), views=views_table()),
        "BK02_Starter_Content.md": bk02(),
    }
    for name, text in files.items():
        with open(os.path.join(root, name), "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
    with open(os.path.join(data, "BK09_contract.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(contract(), f, ensure_ascii=False, indent=1)
        f.write("\n")
    write_csvs(data)
    from control_tower.kit import samples
    samples.write(data)
    return list(files) + ["data/BK09_contract.json"] + [f"data/{n}" for n in CSV_NAMES] + samples.NAMES
