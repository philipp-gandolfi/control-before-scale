"""The six steps of the setup: lists, columns, views, permissions, starter content, check.

Each step reads the site and calls SharePoint.write for every change. In plan mode that only
records the change; in apply mode it makes it, if the plan holds it. The steps never delete.
"""
from __future__ import annotations

import datetime as dt
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from typing import Any
from xml.sax.saxutils import escape, quoteattr

from control_tower.errors import Stop
from control_tower.setup.contract import Holder, SeedAnswer, SeedTask
from control_tower.setup.log import Out
from control_tower.setup.rest import SharePoint, q
from control_tower.textio import noon_utc

RIGHTS = {"ViewListItems": 1, "AddListItems": 2, "EditListItems": 3, "DeleteListItems": 4, "ApproveItems": 5,
          "OpenItems": 6, "ViewVersions": 7, "DeleteVersions": 8, "ManageLists": 12, "ViewFormPages": 13}
READER, CONTRIBUTOR, ADMINISTRATOR, GUEST = 2, 3, 5, 1    # SP.RoleType
SP_TYPE = {"Text": "Text", "Note": "Note", "Number": "Number", "Boolean": "Boolean", "Choice": "Choice",
           "DateOnly": "DateTime", "DateTime": "DateTime", "User": "User", "Lookup": "Lookup", "URL": "URL"}
LIST_SELECT = ("Id,Title,BaseTemplate,ListItemEntityTypeFullName,EnableVersioning,MajorVersionLimit,"
               "EnableAttachments,EnableFolderCreation,EnableMinorVersions,EnableModeration,ForceCheckout,"
               "OnQuickLaunch,ListExperienceOptions,HasUniqueRoleAssignments,"
               "RootFolder/ServerRelativeUrl&$expand=RootFolder")
NEW_ID = "00000000-0000-0000-0000-000000000000"


@dataclass
class Run:
    """Everything one pass (plan or apply) needs."""
    sp: SharePoint
    out: Out
    contract: dict[str, Any]
    lists: list[dict[str, Any]]
    live: dict[str, dict[str, Any] | None]
    me: dict[str, Any]
    branch: str
    day0: dt.date | None
    golive: dt.date | None
    branch_name: str | None
    wave: str
    seeds: dict[str, list[dict[str, Any]]]
    tasks: list[SeedTask]
    faq: list[SeedAnswer]
    holders: list[Holder] | None
    now: str

    @property
    def by(self) -> dict[str, dict[str, Any]]:
        return {lst["title"]: lst for lst in self.lists}

    def cur(self, title: str) -> dict[str, Any]:
        cur = self.live.get(title)
        if cur is None:
            raise Stop(f"The list {title} is missing after step 1. Run again.")
        return cur


def read_list(sp: SharePoint, title: str) -> dict[str, Any] | None:
    try:
        return sp.get(f"web/lists/GetByTitle('{q(title)}')?$select={LIST_SELECT}", ok_404=True)
    except Stop as e:
        if e.status != 400:            # a property this SharePoint does not offer: read the default set
            raise
        return sp.get(f"web/lists/GetByTitle('{q(title)}')?$expand=RootFolder", ok_404=True)


def path(cur: dict[str, Any], lst: dict[str, Any]) -> str:
    if cur.get("Id") and cur["Id"] != NEW_ID:
        return f"web/lists(guid'{cur['Id']}')"
    return f"web/lists/GetByTitle('{q(lst['title'])}')"


def items(r: Run, title: str) -> list[dict[str, Any]]:
    cur = r.cur(title)
    if cur.get("_new"):
        return []
    return r.sp.get_all(path(cur, r.by[title]) + "/items?$top=5000")


# --------------------------------------------------------------------------- step 1: lists

def comments_state(sp: SharePoint, cur: dict[str, Any], lst: dict[str, Any]) -> bool | None:
    """True if comments are off, False if on, None if this SharePoint has no such switch."""
    if cur.get("_new"):
        return False
    try:
        js = sp.get(path(cur, lst) + "?$select=DisableCommenting") or {}
    except Stop as e:
        if e.status == 400:
            return None
        raise
    return bool(js.get("DisableCommenting")) if "DisableCommenting" in js else None


def step_lists(r: Run) -> None:
    sp, out = r.sp, r.out
    made = existing = 0
    no_switch = False
    for lst in r.lists:
        title, template = lst["title"], (100 if lst["kind"] == "list" else 101)
        cur = r.live.get(title)
        if cur is None:
            sp.write(("list", title), "web/lists", {
                "__metadata": {"type": "SP.List"}, "Title": title, "BaseTemplate": template,
                "Description": lst["description"], "AllowContentTypes": True, "ContentTypesEnabled": False},
                what=f"create {lst['kind']} {title}")
            made += 1
            cur = {"Id": NEW_ID, "_new": True} if sp.mode == "plan" else read_list(sp, title)
            if cur is None:
                raise Stop(f"SharePoint did not show the new list {title}. Run again.")
        else:
            existing += 1
            if cur.get("BaseTemplate") != template:
                out.problem(f"{title} exists but is not a {'custom list' if template == 100 else 'document library'}."
                            " Rename it and run again.")
            url = (cur.get("RootFolder") or {}).get("ServerRelativeUrl", "")
            if url and not url.endswith(lst["url"]):
                out.problem(f"{title} lives at {url}, not at {lst['url']}. The app and the flows expect {lst['url']}.")
        r.live[title] = cur
        want: dict[str, Any] = {"EnableVersioning": True, "MajorVersionLimit": lst["versions"],
                                "EnableFolderCreation": False, "EnableModeration": False, "OnQuickLaunch": False,
                                "ListExperienceOptions": 1}
        if lst["kind"] == "list":
            want["EnableAttachments"] = False
        else:
            want.update({"EnableMinorVersions": False, "ForceCheckout": False})
        diff = {k: v for k, v in want.items() if cur.get(k) != v}
        if diff:
            try:
                sp.write(("settings", title), path(cur, lst), dict({"__metadata": {"type": "SP.List"}}, **diff),
                         merge=True, what=f"settings {title}: {', '.join(sorted(diff))}")
            except Stop as e:
                out.problem(f"{title}: settings {', '.join(sorted(diff))} not set ({e}). Set them by hand, BK01 section 3.")
        if lst["kind"] == "list" and not no_switch:
            state = comments_state(sp, cur, lst)
            if state is None:
                no_switch = True
                out.line("  note: this SharePoint offers no comments switch to the script. Switch comments off by hand"
                         " on every list (BK01 section 3).")
            elif not state:
                try:
                    sp.write(("comments", title), path(cur, lst), {"__metadata": {"type": "SP.List"},
                             "DisableCommenting": True}, merge=True, what=f"comments off {title}")
                except Stop as e:
                    no_switch = True
                    out.line(f"  note: switch comments off by hand on every list (BK01 section 3). SharePoint said: {e}")
    out.line(f"  {made} to create, {existing} already there.")


# --------------------------------------------------------------------------- step 2: columns

def field_xml(col: dict[str, Any], ids: dict[str, str]) -> str:
    t, name = col["type"], col["name"]
    attrs = [("Name", name), ("StaticName", name), ("DisplayName", name), ("Type", SP_TYPE[t]),
             ("Required", "TRUE" if col["required"] else "FALSE")]
    if col["indexed"]:
        attrs.append(("Indexed", "TRUE"))
    if col["unique"]:
        attrs.append(("EnforceUniqueValues", "TRUE"))
    attrs += {"Text": [("MaxLength", "255")],
              "Note": [("NumLines", "6"), ("RichText", "FALSE"), ("AppendOnly", "FALSE")],
              "Number": [("Decimals", "0")],
              "Choice": [("Format", "Dropdown"), ("FillInChoice", "FALSE")],
              "DateOnly": [("Format", "DateOnly")],
              "DateTime": [("Format", "DateTime")],
              "User": [("List", "UserInfo"), ("ShowField", "ImnName"), ("UserSelectionMode", "PeopleOnly"),
                       ("UserSelectionScope", "0"), ("Mult", "FALSE")],
              "URL": [("Format", "Hyperlink")]}.get(t, [])
    if t == "Lookup":
        lookup = col["lookup"]
        attrs += [("List", "{" + ids[lookup["list"]] + "}"), ("ShowField", lookup["show"])]
        if lookup["restrict"]:
            attrs.append(("RelationshipDeleteBehavior", "Restrict"))
    inner = ""
    if t == "Choice":
        inner += "<CHOICES>" + "".join(f"<CHOICE>{escape(c)}</CHOICE>" for c in col["choices"]) + "</CHOICES>"
    if "default" in col:
        inner += f"<Default>{escape(col['default'])}</Default>"
    if "validation" in col:
        rule = col["validation"]
        inner += f"<Validation Message={quoteattr(rule['message'])}>{escape(rule['formula'])}</Validation>"
    text = " ".join(f"{k}={quoteattr(v)}" for k, v in attrs)
    return f"<Field {text}>{inner}</Field>" if inner else f"<Field {text} />"


def field_diffs(col: dict[str, Any], f: dict[str, Any], ids: dict[str, str]) -> list[str]:
    t = col["type"]
    if f.get("TypeAsString") != SP_TYPE[t]:
        return [f"is {f.get('TypeAsString')}, must be {SP_TYPE[t]}. Delete and recreate it while the list is empty"]
    diffs = []
    if t in ("DateOnly", "DateTime") and f.get("DisplayFormat") not in (None, 0 if t == "DateOnly" else 1):
        diffs.append("Include time must be " + ("No" if t == "DateOnly" else "Yes"))
    if col["name"] != "Title" and bool(f.get("Required")) != col["required"]:
        diffs.append("Required must be " + ("Yes" if col["required"] else "No"))
    if bool(f.get("Indexed")) != col["indexed"]:
        diffs.append("must " + ("" if col["indexed"] else "not ") + "be indexed")
    if bool(f.get("EnforceUniqueValues")) != col["unique"]:
        diffs.append("unique values must be " + ("on" if col["unique"] else "off"))
    if t == "Choice":
        choices = f.get("Choices")
        choices = choices.get("results", []) if isinstance(choices, dict) else (choices or [])
        if list(choices) != col["choices"]:
            diffs.append("choices must be exactly: " + ", ".join(col["choices"]))
    if t == "Lookup":
        lookup = col["lookup"]
        if (f.get("LookupList") or "").strip("{}").lower() != ids.get(lookup["list"], "").lower():
            diffs.append(f"must look up {lookup['list']}")
        if (f.get("RelationshipDeleteBehavior") == 2) != lookup["restrict"]:
            diffs.append("Restrict delete must be " + ("on" if lookup["restrict"] else "off"))
    return diffs


def step_columns(r: Run) -> None:
    ids = {lst["title"]: str(r.cur(lst["title"]).get("Id") or NEW_ID) for lst in r.lists}
    made = existing = 0
    for lst in r.lists:
        cur = r.cur(lst["title"])
        fields = {} if cur.get("_new") else {f["InternalName"]: f for f in r.sp.get_all(path(cur, lst) + "/fields")}
        if lst["title"] == "Answers" and "Question" in fields:
            r.out.problem("Answers has a column named Question, from a v2 build. v3 and v4 name the lookup"
                          " QuestionLink (BK-20). Delete Question while Answers is empty, then run again.")
        for col in lst["columns"]:
            f = fields.get(col["name"])
            if f is None and col["name"] == "Title":
                continue
            if f is None:
                r.sp.write(("column", lst["title"], col["name"]), path(cur, lst) + "/fields/CreateFieldAsXml",
                           {"parameters": {"__metadata": {"type": "SP.XmlSchemaFieldCreationInformation"},
                                           "SchemaXml": field_xml(col, ids), "Options": 12}},
                           what=f"create column {lst['title']}.{col['name']}")
                made += 1
                continue
            existing += 1
            for d in field_diffs(col, f, ids):
                r.out.problem(f"{lst['title']}.{col['name']}: {d}.")
    r.out.line(f"  {made} to create, {existing} already there.")


# --------------------------------------------------------------------------- step 3: views

def caml(view: dict[str, Any]) -> str:
    where = ""
    flt = view["filter"]
    if flt:
        where = (f"<Where><{flt['op']}><FieldRef Name='{flt['column']}' /><Value Type='{flt['type']}'>"
                 f"{escape(flt['value'])}</Value></{flt['op']}></Where>")
    order = "".join(f"<FieldRef Name='{s['column']}' Ascending='{'TRUE' if s['ascending'] else 'FALSE'}' />"
                    for s in view["sort"])
    return where + (f"<OrderBy>{order}</OrderBy>" if order else "")


def canon(query: str | None) -> tuple[Any, ...] | None:
    """A view query in a form that ignores quotes, spacing and the order of Where and OrderBy."""
    def walk(e: ET.Element) -> tuple[Any, ...]:
        kids = [walk(k) for k in e]
        if e.tag == "Q":
            kids.sort(key=lambda k: k[0])
        attrs = tuple(sorted((k, v.upper() if v.upper() in ("TRUE", "FALSE") else v) for k, v in e.attrib.items()))
        return (e.tag, attrs, (e.text or "").strip(), tuple(kids))
    try:
        return walk(ET.fromstring("<Q>" + (query or "") + "</Q>"))
    except ET.ParseError:
        return None


def step_views(r: Run) -> None:
    made = changed = right = 0
    for lst in r.lists:
        if not lst["views"]:
            continue
        cur = r.cur(lst["title"])
        base = path(cur, lst)
        if cur.get("_new"):
            # A list that does not exist yet has one default view whose title, query and columns the plan
            # cannot know (they differ between lists and libraries). The plan takes the edit of that view
            # as needed, so the planned changes are an upper bound of what apply makes (CT10 finding 1).
            views = [{"Id": "new", "Title": None, "DefaultView": True, "ViewQuery": None, "_unknown": True}]
        else:
            views = [v for v in r.sp.get_all(base + "/views?$select=Id,Title,DefaultView,ViewQuery,Hidden,PersonalView")
                     if not v.get("Hidden") and not v.get("PersonalView")]
        for v in lst["views"]:
            name = f"{lst['title']} · {v['title']}"
            query = caml(v)
            want = ["LinkTitle" if c == "Title" else c for c in v["columns"]]
            have = next((x for x in views if x["Title"] == v["title"]), None)
            if have is None and v["default"]:
                have = next((x for x in views if x.get("DefaultView")), None)   # edit the built-in All Items
            if have is None:
                r.sp.write(("view", lst["title"], v["title"]), base + "/views/add", {"parameters": {
                    "__metadata": {"type": "SP.ViewCreationInformation"}, "Title": v["title"], "ViewTypeKind": 1,
                    "Query": query, "RowLimit": 100, "Paged": True, "PersonalView": False,
                    "SetAsDefaultView": v["default"],
                    "ViewFields": {"__metadata": {"type": "Collection(Edm.String)"}, "results": want}}},
                    what=f"create view {name}")
                made += 1
                continue
            vpath = f"{base}/views(guid'{have['Id']}')"
            change: dict[str, Any] = {}
            if have["Title"] != v["title"]:
                change["Title"] = v["title"]
            if have.get("_unknown") or canon(have.get("ViewQuery")) != canon(query):
                change["ViewQuery"] = query
            if v["default"] and not have.get("DefaultView"):
                change["DefaultView"] = True
            if change:
                r.sp.write(("view-edit", lst["title"], v["title"]), vpath,
                           dict({"__metadata": {"type": "SP.View"}}, **change), merge=True,
                           what=f"edit view {name}: {', '.join(sorted(change))}")
            fields_now: list[str] | None = None if have.get("_unknown") else _view_fields(r.sp, vpath)
            if fields_now != want:
                set_view_fields(r.sp, (lst["title"], v["title"]), vpath, fields_now, want, name)
            if change or fields_now != want:
                changed += 1
            else:
                right += 1
    r.out.line(f"  {made} to create, {changed} to bring in line, {right} already right.")


def _view_fields(sp: SharePoint, vpath: str) -> list[str]:
    got = (sp.get(vpath + "/viewfields") or {}).get("Items", [])
    return list(got.get("results", []) if isinstance(got, dict) else got)


def set_view_fields(sp: SharePoint, key: tuple[str, str], vpath: str, now: list[str] | None, want: list[str],
                    name: str) -> None:
    """One action. It adds before it removes, so a stopped run never leaves a view without columns."""
    if not sp.begin(("view-columns",) + key, f"columns of view {name}: {', '.join(want)}"):
        return
    current = now if now is not None else _view_fields(sp, vpath)
    for f in want:
        if f not in current:
            sp.inner(vpath + f"/viewfields/addviewfield('{f}')")
    for f in current:
        if f not in want:
            sp.inner(vpath + f"/viewfields/removeviewfield('{f}')")
    if _view_fields(sp, vpath) != want:
        for i, f in enumerate(want):
            sp.inner(vpath + "/viewfields/moveviewfieldto", {"field": f, "index": i})


# --------------------------------------------------------------------------- step 4: permissions

def bits(perm: dict[str, Any] | None) -> tuple[int, int]:
    return int((perm or {}).get("Low", 0)), int((perm or {}).get("High", 0))


def without(low: int, high: int, rights: list[str]) -> tuple[int, int]:
    """Contribute minus the named rights (BK01 section 4)."""
    for right in rights:
        k = RIGHTS[right]
        if k <= 32:
            low &= ~(1 << (k - 1))
        else:
            high &= ~(1 << (k - 33))
    return low, high


def can_write(binding: dict[str, Any]) -> bool:
    if binding.get("BasePermissions") is None:
        return binding.get("RoleTypeKind") in (CONTRIBUTOR, 4, ADMINISTRATOR, 6)
    low, _ = bits(binding.get("BasePermissions"))
    return bool(low & ((1 << (RIGHTS["EditListItems"] - 1)) | (1 << (RIGHTS["DeleteListItems"] - 1))))


def step_permissions(r: Run) -> None:
    sp, out = r.sp, r.out
    defs = sp.get_all("web/roledefinitions")
    kind = {d.get("RoleTypeKind"): d for d in defs if d.get("RoleTypeKind")}
    for k, label in ((READER, "Read"), (CONTRIBUTOR, "Contribute"), (ADMINISTRATOR, "Full Control")):
        if k not in kind:
            raise Stop(f"The site has no built-in {label} level. Use the team's own site (BK01 section 2).")
    levels: dict[str, dict[str, Any]] = {"Read": kind[READER]}
    base_low, base_high = bits(kind[CONTRIBUTOR]["BasePermissions"])
    for name, spec in r.contract["levels"].items():
        low, high = without(base_low, base_high, spec["remove"])
        perm = {"__metadata": {"type": "SP.BasePermissions"}, "Low": str(low), "High": str(high)}
        cur = next((d for d in defs if d.get("Name") == name), None)
        if cur is None:
            made = sp.write(("level", name), "web/roledefinitions", {
                "__metadata": {"type": "SP.RoleDefinition"}, "Name": name, "Description": spec["description"],
                "BasePermissions": perm, "Order": 180}, what=f"create permission level {name}")
            cur = made if made.get("Id") else {"Id": f"new-{name}", "Name": name}
        elif bits(cur.get("BasePermissions")) != (low, high):
            sp.write(("level-rights", name), f"web/roledefinitions({cur['Id']})", {
                "__metadata": {"type": "SP.RoleDefinition"}, "BasePermissions": perm}, merge=True,
                what=f"correct permission level {name} to Contribute minus {', '.join(spec['remove'])}")
        levels[name] = cur
    members = sp.get("web/AssociatedMemberGroup?$select=Id,Title", ok_404=True) or {}
    owners = sp.get("web/AssociatedOwnerGroup?$select=Id,Title", ok_404=True) or {}
    if not members.get("Id") or not owners.get("Id"):
        raise Stop("The site has no members or owners group. Run the script on the team's own site (BK01 section 2).")
    inherited = sp.get_all("web/roleassignments?$expand=Member,RoleDefinitionBindings")
    full = kind[ADMINISTRATOR]
    for lst in r.lists:
        cur, title = r.cur(lst["title"]), lst["title"]
        base = path(cur, lst)
        target = levels[lst["members"]]
        unique = False if cur.get("_new") else bool((sp.get(base + "?$select=HasUniqueRoleAssignments") or {})
                                                     .get("HasUniqueRoleAssignments"))
        if not unique:
            sp.write(("inherit", title), base + "/breakroleinheritance(copyRoleAssignments=true,clearSubscopes=true)",
                     what=f"permissions {title}: stop inheriting from the site")
        # After the break the list holds a copy of the site's assignments; a plan reads them from the site.
        assignments = inherited if not unique and sp.mode == "plan" else \
            sp.get_all(base + "/roleassignments?$expand=Member,RoleDefinitionBindings")
        by = {ra["PrincipalId"]: ra.get("RoleDefinitionBindings") or [] for ra in assignments}
        mine = by.get(members["Id"], [])
        if target["Id"] not in [b["Id"] for b in mine]:
            sp.write(("grant", title, "members", lst["members"]),
                     base + f"/roleassignments/addroleassignment(principalid={members['Id']},roledefid={target['Id']})",
                     what=f"permissions {title}: members get {lst['members']}")
        for b in mine:
            if b["Id"] != target["Id"] and b.get("RoleTypeKind") != GUEST:
                sp.write(("revoke", title, "members", str(b.get("Name"))),
                         base + f"/roleassignments/removeroleassignment(principalid={members['Id']},roledefid={b['Id']})",
                         what=f"permissions {title}: members lose {b.get('Name')}")
        if full["Id"] not in [b["Id"] for b in by.get(owners["Id"], [])]:
            sp.write(("grant", title, "owners", "Full Control"),
                     base + f"/roleassignments/addroleassignment(principalid={owners['Id']},roledefid={full['Id']})",
                     what=f"permissions {title}: owners get Full Control")
        for ra in assignments:
            if ra["PrincipalId"] in (members["Id"], owners["Id"]):
                continue
            for b in ra.get("RoleDefinitionBindings") or []:
                if b.get("RoleTypeKind") != GUEST and can_write(b):
                    who = (ra.get("Member") or {}).get("Title", ra["PrincipalId"])
                    out.problem(f"{title}: {who} holds {b.get('Name')}. BK01 section 4 gives write rights"
                                " to members and owners only. Remove it by hand.")
    out.line(f"  {len(r.lists)} lists and libraries: members on Read, Work or Log, owners on Full Control.")


# --------------------------------------------------------------------------- step 5: starter content

def local_day(sp: SharePoint, iso: str) -> dt.date:
    """The calendar day of a stored date in the site's time zone, as the app reads it. Never guessed (rule S3)."""
    try:
        js = sp.get(f"web/RegionalSettings/TimeZone/utcToLocalTime(@date)?@date='{iso}'") or {}
        return dt.date.fromisoformat(str(js.get("value", ""))[:10])
    except (Stop, ValueError) as e:
        raise Stop(f"SharePoint could not convert Day 0 ({iso}) into the site's time zone ({e}). Check Site settings,"
                   " Regional settings, then run again.") from e


def add_item(r: Run, title: str, key: tuple[str, ...], fields: dict[str, Any], what: str) -> int | None:
    cur = r.cur(title)
    body = dict({"__metadata": {"type": cur.get("ListItemEntityTypeFullName") or "SP.ListItem"}}, **fields)
    made = r.sp.write(("item", title) + key, path(cur, r.by[title]) + "/items", body, what=what)
    return made.get("Id") or made.get("ID")


def step_content(r: Run) -> None:
    sp, out, branch = r.sp, r.out, r.branch
    for title in ("Branches", "Roles", "ReasonCodes", "Milestones"):
        key = r.by[title]["seed"]["key"]
        have = {i.get(key) for i in items(r, title)}
        added = 0
        for row in r.seeds[title]:
            if row[key] in have:
                continue
            fields = dict(row)
            if title == "Branches" and row[key] == branch and r.golive:
                fields["GoLive"] = noon_utc(r.golive)
            add_item(r, title, (str(row[key]),), fields, f"add {title}: {row[key]}")
            added += 1
        out.line(f"  {title}: {added} to add, {len(r.seeds[title]) - added} already there.")
    branch_rows = {i.get("BranchCode"): i for i in items(r, "Branches")}
    if branch not in branch_rows and branch not in {b["BranchCode"] for b in r.seeds["Branches"]}:
        add_item(r, "Branches", (branch,), {
            "Title": r.branch_name, "BranchCode": branch, "Country": "United States", "Wave": r.wave,
            "CurrentGate": "Booked", "Active": True, **({"GoLive": noon_utc(r.golive)} if r.golive else {})},
            f"add Branches: {branch} {r.branch_name}, {r.wave}")
    elif branch in branch_rows and r.golive and not branch_rows[branch].get("GoLive"):
        row, cur = branch_rows[branch], r.cur("Branches")
        sp.write(("golive", branch), path(cur, r.by["Branches"]) + f"/items({row['Id']})",
                 {"__metadata": {"type": cur["ListItemEntityTypeFullName"]}, "GoLive": noon_utc(r.golive)},
                 merge=True, what=f"set Day 0 of {branch} to {r.golive.isoformat()}")
    branch_rows = {i.get("BranchCode"): i for i in items(r, "Branches")}
    role_rows = {i.get("RoleCode"): i for i in items(r, "Roles")}
    _faq(r)
    _tasks(r, branch_rows, role_rows)
    _holders(r, branch_rows, role_rows)


def _faq(r: Run) -> None:
    questions = [i for i in items(r, "Questions") if i.get("BranchCode") == "ALL"]
    answered = {i.get("QuestionId") for i in items(r, "Answers")}
    added = 0
    for f in r.faq:
        hit = next((x for x in questions if x.get("Title") == f.question), None)
        qid = hit["Id"] if hit else add_item(r, "Questions", (f.question,), {
            "Title": f.question, "BranchCode": "ALL", "ToRoleCode": f.role, "AskedById": r.me["Id"],
            "AskedByEmail": r.me["upn"], "AskedByRoleCode": "CTL", "Status": "Answered", "Due": r.now,
            "Escalated": False}, f"add FAQ question: {f.question[:60]}")
        if qid is None or qid not in answered:
            add_item(r, "Answers", (f.question,), {
                "Title": f.answer, "Body": f.answer, "QuestionLinkId": qid, "QuestionId": qid,
                "QuestionTitle": f.question, "RoleCode": f.role, "AnsweredById": r.me["Id"], "InFAQ": True},
                f"add FAQ answer: {f.answer[:60]}")
            added += 1
    r.out.line(f"  FAQ: {added} answers to add, {len(r.faq) - added} already there.")


def _tasks(r: Run, branch_rows: dict[Any, dict[str, Any]], role_rows: dict[Any, dict[str, Any]]) -> None:
    sp, branch, day0 = r.sp, r.branch, r.day0
    if day0 is None:
        r.out.line(f"  Tasks: not loaded. {branch} has no Day 0 yet. Run again with --golive YYYY-MM-DD.")
        return
    mine = [i for i in items(r, "Tasks") if i.get("BranchCode") == branch]
    titles = {i.get("Title") for i in mine}
    seed_titles = {t.title for t in r.tasks}
    if mine and not titles <= seed_titles:
        r.out.line(f"  Tasks: {branch} already works with its own tasks ({len(mine)} rows). Nothing loaded.")
        return
    cur = r.cur("Tasks")
    base = path(cur, r.by["Tasks"])
    entity = cur.get("ListItemEntityTypeFullName") or "SP.ListItem"
    added = 0
    for t in r.tasks:
        if t.title in titles:
            continue
        added += 1
        if not sp.begin(("task", branch, t.title), f"add task {branch}: {t.title}"):
            continue
        made = sp.inner(base + "/items", {
            "__metadata": {"type": entity}, "Title": t.title, "BranchId": (branch_rows.get(branch) or {}).get("Id"),
            "BranchCode": branch, "OwnerRoleId": (role_rows.get(t.owner) or {}).get("Id"),
            "OwnerRoleCode": t.owner, "RequestedById": r.me["Id"], "RequestedByEmail": r.me["upn"],
            "RequestedByRoleCode": t.asked_by, "Status": "Booked",
            "Due": noon_utc(day0 + dt.timedelta(days=t.due_day)), "MilestoneCode": t.milestone,
            "ProofRequired": t.proof_required, "ProofHint": t.proof_hint, "Notes": t.notes,
            "Hot": False, "ProofOnFile": False, "NotifySent": False})
        tid = made.get("Id") or made.get("ID")
        sp.inner(base + f"/items({tid})", {"__metadata": {"type": entity}, "TaskCode": f"CT-{tid:04d}"}, merge=True)
    for i in mine:                     # a run that stopped between the two calls of a task
        if not i.get("TaskCode") and i.get("Title") in seed_titles:
            sp.write(("taskcode", branch, str(i.get("Title"))), base + f"/items({i['Id']})",
                     {"__metadata": {"type": entity}, "TaskCode": f"CT-{i['Id']:04d}"}, merge=True,
                     what=f"complete task {branch}: TaskCode CT-{i['Id']:04d}")
    note = " An earlier run had stopped; this completes it." if mine and added else ""
    r.out.line(f"  Tasks: {added} to add for {branch}, {len(r.tasks) - added} already there.{note}"
               f" Day 0 is {day0.isoformat()}.")


def _holders(r: Run, branch_rows: dict[Any, dict[str, Any]], role_rows: dict[Any, dict[str, Any]]) -> None:
    if r.holders is None:
        r.out.line("  RoleHolders: no file given. Add the crew later with --holders.")
        return
    rows = items(r, "RoleHolders")
    have = {(i.get("BranchCode"), i.get("RoleCode"), (i.get("PersonEmail") or "").lower()) for i in rows}
    primaries: dict[tuple[Any, Any], list[str]] = {}
    for i in rows:
        if i.get("IsPrimary") and i.get("PersonEmail"):
            primaries.setdefault((i.get("BranchCode"), i.get("RoleCode")), []).append(i["PersonEmail"].lower())
    cur = r.cur("RoleHolders")
    added = skipped = 0
    for h in r.holders:
        if not h.email:
            skipped += 1
            continue
        if (h.branch, h.role, h.email) in have:
            continue
        if not r.sp.begin(("holder", h.branch, h.role, h.email), f"add holder {h.branch} {h.role} {h.email}"):
            added += 1
            if h.primary:
                primaries.setdefault((h.branch, h.role), []).append(h.email)
            continue
        try:
            user = r.sp.inner("web/ensureuser", {"logonName": "i:0#.f|membership|" + h.email})
        except Stop as e:
            r.out.problem(f"{h.where}: {h.email} was not found in the tenant ({str(e)[:120]}). Row skipped.")
            continue
        b, role = branch_rows.get(h.branch) or {}, role_rows.get(h.role) or {}
        r.sp.inner(path(cur, r.by["RoleHolders"]) + "/items", {
            "__metadata": {"type": cur.get("ListItemEntityTypeFullName") or "SP.ListItem"},
            "Title": h.title or f"{h.branch} · {role.get('Title', h.role)}", "BranchId": b.get("Id"),
            "BranchCode": h.branch, "RoleId": role.get("Id"), "RoleCode": h.role, "PersonId": user.get("Id"),
            "PersonEmail": h.email, "IsPrimary": h.primary,
            "ActiveFrom": noon_utc(h.active_from or dt.date.today())})
        added += 1
        if h.primary:
            primaries.setdefault((h.branch, h.role), []).append(h.email)
    for (branch, role), who in primaries.items():
        if len(who) > 1:
            r.out.problem(f"RoleHolders: {branch} {role} has {len(who)} primary holders ({', '.join(who)})."
                          " Keep one on Yes.")
    extra = f", {skipped} rows without PersonEmail skipped" if skipped else ""
    r.out.line(f"  RoleHolders: {added} to add{extra}.")


# --------------------------------------------------------------------------- step 6: check

def step_check(r: Run) -> None:
    if r.sp.mode == "plan":
        return
    exp = r.contract["expected"]
    rows = {t: items(r, t) for t in ("Branches", "Roles", "ReasonCodes", "Milestones", "Questions", "Answers",
                                     "Tasks", "RoleHolders")}
    faq_q = [i for i in rows["Questions"] if i.get("BranchCode") == "ALL"]
    faq_a = [i for i in rows["Answers"] if i.get("InFAQ")]
    tasks = [i for i in rows["Tasks"] if i.get("BranchCode") == r.branch]
    holders = [i for i in rows["RoleHolders"] if i.get("BranchCode") in (r.branch, "ALL")]
    r.out.line(f"  Branches {len(rows['Branches'])} · Roles {len(rows['Roles'])} · Codes {len(rows['ReasonCodes'])}"
               f" · Gates {len(rows['Milestones'])} · Questions {len(faq_q)} · Answers {len(faq_a)}"
               f" · Tasks {r.branch} {len(tasks)} · Holders {r.branch} and ALL {len(holders)}")
    for title in ("Roles", "ReasonCodes", "Milestones"):
        if len(rows[title]) < exp[title]:
            r.out.problem(f"{title} holds {len(rows[title])} rows, the kit loads {exp[title]}.")
    if len(faq_a) < len(r.faq):
        r.out.problem(f"The FAQ holds {len(faq_a)} answers, the kit loads {len(r.faq)}.")
    if r.day0 is None:
        return
    seed = {t.title: t for t in r.tasks}
    starters = [i for i in tasks if i.get("Title") in seed]
    if len(starters) < len(seed) and len(tasks) == len(starters):
        r.out.problem(f"{r.branch} holds {len(starters)} of {len(seed)} starter tasks. Run again.")
    if any(not re.fullmatch(r"CT-\d{4,}", i.get("TaskCode") or "") for i in starters):
        r.out.problem("Some starter tasks have no TaskCode CT-0000. Run again.")
    late = [i for i in starters if not str(i.get("Due", "")).startswith(
        noon_utc(r.day0 + dt.timedelta(days=seed[i["Title"]].due_day))[:19])]
    if late:
        r.out.problem(f"{len(late)} starter tasks are not due at 12:00 UTC on Day 0 plus DueDay, for example"
                      f" '{late[0].get('Title')}' at {late[0].get('Due')}. Check Day 0 of {r.branch}.")


STEPS = (("Lists and libraries", step_lists), ("Columns and indexes", step_columns), ("Views", step_views),
         ("Permissions", step_permissions), ("Starter content", step_content), ("Check", step_check))
