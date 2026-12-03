"""A stand-in for SharePoint Online and the sign-in service, for the setup tests.

Where it can, it is stricter than SharePoint, so mistakes show up here. It cannot prove that
SharePoint Online answers the same way; the first run on a test site does that (BK09, section 6).
"""
import base64
import copy
import datetime as dt
import hashlib
import http.server
import json
import os
import re
import urllib.parse
import uuid
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")

with open(os.path.join(DATA, "BK09_contract.json"), encoding="utf-8") as _f:
    CONTRACT = json.load(_f)
BY = {lst["title"]: lst for lst in CONTRACT["lists"]}

FULL = {"Low": 4294967295, "High": 2147483647}
DEFS = [
    {"Id": 1073741829, "Name": "Full Control", "RoleTypeKind": 5, "BasePermissions": FULL},
    {"Id": 1073741828, "Name": "Design", "RoleTypeKind": 4, "BasePermissions": {"Low": 1012866047, "High": 432}},
    {"Id": 1073741830, "Name": "Edit", "RoleTypeKind": 6, "BasePermissions": {"Low": 1011036143, "High": 432}},
    {"Id": 1073741827, "Name": "Contribute", "RoleTypeKind": 3, "BasePermissions": {"Low": 1011030767, "High": 432}},
    {"Id": 1073741826, "Name": "Read", "RoleTypeKind": 2, "BasePermissions": {"Low": 138612833, "High": 176}},
    {"Id": 1073741825, "Name": "Limited Access", "RoleTypeKind": 1, "BasePermissions": {"Low": 134353505, "High": 0}},
]
OWNERS, VISITORS, MEMBERS, EVERYONE = 3, 4, 5, 12
DIRECTORY = ["ctl@kinward.test", "ceo@kinward.test", "it@kinward.test", "cw@kinward.test", "bm@kinward.test",
             "rates@kinward.test", "champ@kinward.test", "ops1@kinward.test", "fin@kinward.test",
             "bm.chi@kinward.test", "ops.chi@kinward.test"]
ISO = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
VIEW_BUILTINS = {"list": {"LinkTitle", "Title", "Created", "Modified", "ID", "Author", "Editor"},
                 "library": {"LinkFilename", "DocIcon", "Title", "Created", "Modified", "Editor", "FileLeafRef"}}


class Refuse(Exception):
    def __init__(self, code, message, headers=None):
        super().__init__(message)
        self.code, self.message, self.headers = code, message, headers or {}


def central(utc):
    """US Central time with daylight saving time (second Sunday of March to first Sunday of November)."""
    y = utc.year

    def sunday(month, nth):
        d = dt.datetime(y, month, 1)
        d += dt.timedelta(days=(6 - d.weekday()) % 7)
        return d + dt.timedelta(weeks=nth - 1)
    start = sunday(3, 2) + dt.timedelta(hours=8)
    end = sunday(11, 1) + dt.timedelta(hours=7)
    return utc - dt.timedelta(hours=5 if start <= utc < end else 6)


class Tenant:
    """The state of one fake site, its users and the sign-in service."""

    def __init__(self):
        self.lists = {}
        self.defs = copy.deepcopy(DEFS)
        self.web_assign = {OWNERS: {1073741829}, VISITORS: {1073741826}, MEMBERS: {1073741830}}
        self.users = {10: {"Id": 10, "Title": "Casey Lead", "Email": "Casey.Lead@Kinward Freight.test",
                           "LoginName": "i:0#.f|membership|ctl@kinward.test"}}
        self.principals = {OWNERS: "Control Tower Owners", VISITORS: "Control Tower Visitors",
                           MEMBERS: "Control Tower Members", EVERYONE: "Everyone except external users"}
        self.tz_id = 11
        self.changes = 0
        self.requests = 0
        self.page = 50
        self.tokens = {"tok-1"}
        self.pending = 1
        self.expire_tok1_after = None
        self.throttle_posts = 0
        self.fail_after_task_posts = None
        self.task_posts = 0
        self.comments_supported = True
        self.bad_client = False
        self.refuse_list_select = False
        self.no_utc_to_local = False

    # ----------------------------------------------------------------- lists
    def new_list(self, title, template, description):
        if title in self.lists:
            raise Refuse(500, "A list, survey, discussion board, or document library with the specified title already exists.")
        kind = "list" if template == 100 else "library"
        lid = str(uuid.uuid4())
        fields = {"Title": {"InternalName": "Title", "Title": "Title", "TypeAsString": "Text", "Required": kind == "list",
                            "Indexed": False, "EnforceUniqueValues": False, "Hidden": False, "FromBaseType": True}}
        first = "LinkTitle" if kind == "list" else "LinkFilename"
        self.lists[title] = {
            "Id": lid, "Title": title, "BaseTemplate": template, "kind": kind,
            "ListItemEntityTypeFullName": f"SP.Data.{title}ListItem" if kind == "list" else f"SP.Data.{title}Item",
            "RootFolder": {"ServerRelativeUrl": f"/sites/CT/Lists/{title}" if kind == "list" else f"/sites/CT/{title}"},
            "props": {"EnableVersioning": True, "MajorVersionLimit": 50 if kind == "list" else 500,
                      "EnableAttachments": kind == "list", "EnableFolderCreation": kind == "library",
                      "EnableMinorVersions": False, "EnableModeration": False, "ForceCheckout": False,
                      "OnQuickLaunch": True, "ListExperienceOptions": 0, "ReadSecurity": 1, "WriteSecurity": 1,
                      "DisableCommenting": False, "Description": description},
            "fields": fields, "items": {}, "next": 1, "unique": False, "assign": None,
            "views": [{"Id": str(uuid.uuid4()), "Title": "All Items" if kind == "list" else "All Documents",
                       "DefaultView": True, "ViewQuery": '<OrderBy><FieldRef Name="ID" /></OrderBy>',
                       "Hidden": False, "PersonalView": False, "fields": [first]}],
        }
        self.changes += 1
        return self.lists[title]

    def find(self, ref):
        m = re.fullmatch(r"GetByTitle\('(.+)'\)", ref)
        if m:
            return self.lists.get(m.group(1).replace("''", "'"))
        m = re.fullmatch(r"\(guid'([0-9a-fA-F-]+)'\)", ref)
        if m:
            return next((lst for lst in self.lists.values() if lst["Id"] == m.group(1).lower()), None)
        return None

    def list_json(self, lst):
        return dict({k: lst[k] for k in ("Id", "Title", "BaseTemplate", "ListItemEntityTypeFullName", "RootFolder")},
                    HasUniqueRoleAssignments=lst["unique"], **lst["props"])

    def rest_props(self, lst):
        names = []
        for f in lst["fields"].values():
            names.append(f["InternalName"] + "Id" if f["TypeAsString"] in ("Lookup", "User") else f["InternalName"])
        if len(names) != len(set(names)):
            raise Refuse(500, "An item with the same key has already been added.")
        return {(f["InternalName"] + "Id" if f["TypeAsString"] in ("Lookup", "User") else f["InternalName"]): f
                for f in lst["fields"].values()}

    # ----------------------------------------------------------------- fields
    def create_field(self, lst, body):
        p = body.get("parameters") or {}
        if (p.get("__metadata") or {}).get("type") != "SP.XmlSchemaFieldCreationInformation":
            raise Refuse(400, "parameters must be SP.XmlSchemaFieldCreationInformation")
        if not int(p.get("Options", 0)) & 8:
            raise Refuse(400, "Options must include AddFieldInternalNameHint, or SharePoint picks the internal name")
        try:
            root = ET.fromstring(p["SchemaXml"])
        except ET.ParseError as e:
            raise Refuse(400, f"SchemaXml is not XML: {e}")
        a = root.attrib
        name, typ = a.get("Name"), a.get("Type")
        if not name or a.get("DisplayName") != name:
            raise Refuse(400, "Name and DisplayName must be set")
        if name in lst["fields"]:
            raise Refuse(400, f'A duplicate field name "{name}" was found.')
        if typ not in ("Text", "Note", "Number", "Boolean", "Choice", "DateTime", "User", "Lookup", "URL"):
            raise Refuse(400, f"Unknown field type {typ}")
        f = {"InternalName": name, "Title": name, "TypeAsString": typ, "Required": a.get("Required") == "TRUE",
             "Indexed": a.get("Indexed") == "TRUE", "EnforceUniqueValues": a.get("EnforceUniqueValues") == "TRUE",
             "Hidden": False, "FromBaseType": False}
        if f["EnforceUniqueValues"] and not f["Indexed"]:
            raise Refuse(400, "This field must be indexed to enforce unique values.")
        if typ == "Choice":
            f["Choices"] = [c.text for c in root.iter("CHOICE")]
            if not f["Choices"] or a.get("FillInChoice") != "FALSE" or a.get("Format") != "Dropdown":
                raise Refuse(400, "choice column without choices, or fill-in not off, or not a drop-down")
        if typ == "Lookup":
            target = a.get("List", "").strip("{}").lower()
            if not any(x["Id"] == target for x in self.lists.values()):
                raise Refuse(400, "The lookup list does not exist")
            f["LookupList"] = "{" + target + "}"
            f["LookupField"] = a.get("ShowField")
            f["RelationshipDeleteBehavior"] = 2 if a.get("RelationshipDeleteBehavior") == "Restrict" else 0
            if f["RelationshipDeleteBehavior"] and not f["Indexed"]:
                raise Refuse(400, "The lookup column must be indexed to enforce a relationship")
        if typ == "User" and (a.get("UserSelectionMode") != "PeopleOnly" or a.get("Mult") != "FALSE"):
            raise Refuse(400, "person column must be people only, one person")
        if typ == "DateTime":
            f["DisplayFormat"] = 0 if a.get("Format") == "DateOnly" else 1
        if typ == "Note" and a.get("RichText") != "FALSE":
            raise Refuse(400, "note column must be plain text")
        d = root.find("Default")
        f["DefaultValue"] = d.text if d is not None else None
        if typ == "Choice" and f["DefaultValue"] is not None and f["DefaultValue"] not in f["Choices"]:
            raise Refuse(400, "default is not a choice")
        v = root.find("Validation")
        if v is not None:
            f["ValidationFormula"], f["ValidationMessage"] = v.text, v.get("Message")
            if not (v.text or "").startswith("=") or not v.get("Message"):
                raise Refuse(400, "validation needs a formula and a message")
        lst["fields"][name] = f
        self.changes += 1

    # ----------------------------------------------------------------- items
    def check_values(self, lst, body, creating):
        meta = body.pop("__metadata", {})
        if meta.get("type") != lst["ListItemEntityTypeFullName"]:
            raise Refuse(400, f"entity type {meta.get('type')} is not {lst['ListItemEntityTypeFullName']}")
        props = self.rest_props(lst)
        for k, v in body.items():
            if k not in props:
                raise Refuse(400, f"The property '{k}' does not exist on type '{lst['ListItemEntityTypeFullName']}'."
                                  " Make sure to only use property names that are defined by the type.")
            f = props[k]
            t = f["TypeAsString"]
            if v is None:
                continue
            ok = {"Text": lambda x: isinstance(x, str) and len(x) <= 255, "Note": lambda x: isinstance(x, str),
                  "Number": lambda x: isinstance(x, (int, float)) and not isinstance(x, bool),
                  "Boolean": lambda x: isinstance(x, bool),
                  "Choice": lambda x: x in f.get("Choices", []),
                  "DateTime": lambda x: isinstance(x, str) and bool(ISO.match(x)),
                  "URL": lambda x: isinstance(x, dict) and "Url" in x}.get(t)
            if t == "Lookup":
                target = next(x for x in self.lists.values() if "{" + x["Id"] + "}" == f["LookupList"])
                ok = lambda x: isinstance(x, int) and x in target["items"]  # noqa: E731
            if t == "User":
                ok = lambda x: isinstance(x, int) and x in self.users  # noqa: E731
            if not ok(v):
                raise Refuse(400, f"Bad value for {k} ({t}): {v!r}")
            if f.get("ValidationFormula") and not formula_ok(f["ValidationFormula"], v):
                raise Refuse(400, f"List data validation failed. {f['ValidationMessage']}")
            if f.get("EnforceUniqueValues") and any(i.get(k) == v for i in lst["items"].values()):
                raise Refuse(400, "This value must be unique.")
        if creating:
            for k, f in props.items():
                if f["Required"] and body.get(k) in (None, ""):
                    raise Refuse(400, f"{k} is required (the stand-in is stricter than SharePoint here)")

    def add_item(self, lst, body):
        self.check_values(lst, body, True)
        i = lst["next"]
        lst["next"] += 1
        now = dt.datetime.now(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
        lst["items"][i] = dict(body, Id=i, ID=i, Created=now, Modified=now)
        self.changes += 1
        if lst["Title"] == "Tasks":
            self.task_posts += 1
        return self.item_json(lst, i)

    def item_json(self, lst, i):
        props = self.rest_props(lst)
        row = {k: None for k in props}
        row.update(lst["items"][i])
        return row

    # ----------------------------------------------------------------- permissions
    def assignments(self, lst):
        return lst["assign"] if lst["unique"] else self.web_assign

    def ra_json(self, lst):
        defs = {d["Id"]: d for d in self.defs}
        out = []
        for pid, ids in self.assignments(lst).items():
            out.append({"PrincipalId": pid, "Member": {"Id": pid, "Title": self.principals.get(pid, f"user {pid}")},
                        "RoleDefinitionBindings": [dict(defs[i], BasePermissions={
                            "Low": str(defs[i]["BasePermissions"]["Low"]), "High": str(defs[i]["BasePermissions"]["High"])})
                            for i in sorted(ids)]})
        return out


def formula_ok(formula, value):
    lo = re.search(r"LEN\(\[\w+\]\)>=(\d+)", formula)
    hi = re.search(r"LEN\(\[\w+\]\)<=(\d+)", formula)
    if formula.startswith("=OR(") and value == "":
        return True
    return (value == value.upper() and " " not in value and (not lo or len(value) >= int(lo.group(1)))
            and (not hi or len(value) <= int(hi.group(1))))


def make_handler(tenant, port_box):
    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def send(self, code, body, headers=None):
            raw = json.dumps(body).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            for k, v in (headers or {}).items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(raw)

        def body(self):
            n = int(self.headers.get("Content-Length") or 0)
            return self.rfile.read(n) if n else b""

        def do_GET(self):
            self.route("GET")

        def do_POST(self):
            self.route("POST")

        def route(self, method):
            parts = urllib.parse.urlsplit(self.path)
            path = urllib.parse.unquote(parts.path)
            qs = urllib.parse.parse_qs(parts.query)
            raw = self.body()
            try:
                if "/oauth2/v2.0/" in path:
                    return self.auth(path, qs if method == "GET" else urllib.parse.parse_qs(raw.decode()))
                tenant.requests += 1
                if tenant.expire_tok1_after is not None and tenant.requests > tenant.expire_tok1_after:
                    tenant.tokens.discard("tok-1")
                token = (self.headers.get("Authorization") or "").replace("Bearer ", "")
                if token not in tenant.tokens:
                    raise Refuse(401, "Invalid token")
                if not path.startswith("/sites/CT/_api/"):
                    raise Refuse(404, "Not found")
                rest = path[len("/sites/CT/_api/"):]
                if method == "POST":
                    if not (self.headers.get("Content-Type") or "").startswith("application/json;odata=verbose"):
                        raise Refuse(400, "POST needs Content-Type application/json;odata=verbose")
                    merge = self.headers.get("X-HTTP-Method") == "MERGE"
                    if merge and self.headers.get("IF-MATCH") != "*":
                        raise Refuse(400, "MERGE needs IF-MATCH *")
                    body = json.loads(raw) if raw.strip() else None
                    if tenant.throttle_posts > 0:
                        tenant.throttle_posts -= 1
                        raise Refuse(429, "Throttled", {"Retry-After": "0"})
                    if tenant.fail_after_task_posts is not None and tenant.task_posts >= tenant.fail_after_task_posts:
                        raise Refuse(503, "Service unavailable", {"Retry-After": "0"})
                    return self.send(200, self.post(rest, body, merge) or {})
                return self.send(200, self.get(rest, qs))
            except Refuse as e:
                return self.send(e.code, {"odata.error": {"code": "-1, Stand-in", "message": {"lang": "en-US", "value": e.message}}},
                                 e.headers)

        # ------------------------------------------------------------- sign-in
        def auth(self, path, form):
            g = lambda k: (form.get(k) or [""])[0]  # noqa: E731
            if path.endswith("/authorize"):
                if g("code_challenge_method") != "S256" or len(g("code_challenge")) != 43:
                    return self.send(400, {"error": "invalid_request", "error_description": "PKCE S256 required"})
                if not g("redirect_uri").startswith("http://localhost:"):
                    return self.send(400, {"error": "invalid_request", "error_description": "AADSTS50011: redirect"})
                tenant.challenge = g("code_challenge")
                loc = g("redirect_uri") + "/?" + urllib.parse.urlencode({"code": "ac-1", "state": g("state")})
                self.send_response(302)
                self.send_header("Location", loc)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return None
            if g("grant_type") == "authorization_code":
                if tenant.bad_client:
                    return self.send(400, {"error": "invalid_client", "error_description":
                                           "AADSTS7000218: The request body must contain the following parameter: 'client_assertion' or 'client_secret'."})
                digest = base64.urlsafe_b64encode(hashlib.sha256(g("code_verifier").encode()).digest()).rstrip(b"=").decode()
                if g("code") != "ac-1" or digest != tenant.challenge:
                    return self.send(400, {"error": "invalid_grant", "error_description": "AADSTS70008: bad code or verifier"})
                return self.send(200, {"access_token": "tok-1", "refresh_token": "rt-1", "expires_in": 3600})
            if path.endswith("/devicecode"):
                if tenant.bad_client:
                    return self.send(400, {"error": "invalid_client", "error_description":
                                           "AADSTS7000218: The request body must contain the following parameter: 'client_assertion' or 'client_secret'."})
                if not g("scope").endswith("/.default offline_access") or not g("client_id"):
                    return self.send(400, {"error": "invalid_scope", "error_description": "AADSTS70011: bad scope"})
                return self.send(200, {"device_code": "dc-1", "user_code": "ABCD-EFGH", "interval": 0, "expires_in": 900,
                                       "verification_uri": "https://microsoft.com/devicelogin",
                                       "message": "To sign in, use a web browser to open the page https://microsoft.com/devicelogin and enter the code ABCD-EFGH to authenticate."})
            if g("grant_type") == "urn:ietf:params:oauth:grant-type:device_code":
                if tenant.pending > 0:
                    tenant.pending -= 1
                    return self.send(400, {"error": "authorization_pending"})
                return self.send(200, {"access_token": "tok-1", "refresh_token": "rt-1", "expires_in": 3600})
            if g("grant_type") == "refresh_token" and g("refresh_token") == "rt-1":
                tenant.tokens.add("tok-2")
                return self.send(200, {"access_token": "tok-2", "refresh_token": "rt-1", "expires_in": 3600})
            return self.send(400, {"error": "invalid_grant"})

        # ------------------------------------------------------------- GET
        def get(self, rest, qs):
            base = f"http://127.0.0.1:{port_box[0]}/sites/CT"
            if rest == "web":
                return {"Title": "Control Tower", "Url": base, "Language": 1033}
            if rest == "web/currentuser":
                return tenant.users[10]
            if rest == "web/RegionalSettings/TimeZone":
                return {"Id": tenant.tz_id, "Description": "(UTC-06:00) Central Time (US and Canada)" if tenant.tz_id == 11
                        else "(UTC-08:00) Pacific Time (US and Canada)"}
            if rest == "web/RegionalSettings/TimeZone/utcToLocalTime(@date)" and tenant.no_utc_to_local:
                raise Refuse(400, "Cannot find resource for the request utcToLocalTime.")
            if rest == "web/RegionalSettings/TimeZone/utcToLocalTime(@date)":
                v = (qs.get("@date") or [""])[0].strip("'")
                return {"value": central(dt.datetime.strptime(v, "%Y-%m-%dT%H:%M:%SZ")).strftime("%Y-%m-%dT%H:%M:%S")}
            m = re.fullmatch(r"web/Associated(Member|Owner|Visitor)Group", rest)
            if m:
                pid = {"Member": MEMBERS, "Owner": OWNERS, "Visitor": VISITORS}[m.group(1)]
                return {"Id": pid, "Title": tenant.principals[pid]}
            if rest == "web/roleassignments":
                return {"value": tenant.ra_json({"unique": False})}
            if rest == "web/roledefinitions":
                return {"value": [dict(d, BasePermissions={"Low": str(d["BasePermissions"]["Low"]),
                                                            "High": str(d["BasePermissions"]["High"])}) for d in tenant.defs]}
            m = re.fullmatch(r"web/lists(/GetByTitle\('.+?'\)|\(guid'[0-9a-fA-F-]+'\))(/.*)?", rest)
            if not m:
                raise Refuse(404, f"No route GET {rest}")
            lst = tenant.find(m.group(1).lstrip("/"))
            if lst is None:
                raise Refuse(404, "List does not exist at site with URL /sites/CT.")
            tail = m.group(2) or ""
            if tail == "" and tenant.refuse_list_select and "ListExperienceOptions" in (qs.get("$select") or [""])[0]:
                raise Refuse(400, "The property 'ListExperienceOptions' does not exist on type 'SP.List'.")
            if tail == "":
                return tenant.list_json(lst)
            if tail == "/fields":
                return {"value": list(lst["fields"].values())}
            if tail == "/views":
                return {"value": [{k: v for k, v in x.items() if k != "fields"} for x in lst["views"]]}
            mv = re.fullmatch(r"/views\(guid'([0-9a-f-]+)'\)/viewfields", tail)
            if mv:
                v = next(x for x in lst["views"] if x["Id"] == mv.group(1))
                return {"Items": v["fields"], "SchemaXml": "".join(f'<FieldRef Name="{f}" />' for f in v["fields"])}
            if tail == "/items":
                tenant.rest_props(lst)
                top = int((qs.get("$top") or ["100"])[0])
                after = 0
                tok = (qs.get("$skiptoken") or [""])[0]
                if tok:
                    after = int(re.search(r"p_ID=(\d+)", tok).group(1))
                ids = sorted(i for i in lst["items"] if i > after)
                page = ids[:min(top, tenant.page)]
                out = {"value": [tenant.item_json(lst, i) for i in page]}
                if len(ids) > len(page):
                    out["odata.nextLink"] = (f"{base}/_api/web/lists(guid'{lst['Id']}')/items?%24skiptoken="
                                             f"Paged%3DTRUE%26p_ID%3D{page[-1]}&%24top={top}")
                return out
            if tail == "/roleassignments":
                return {"value": tenant.ra_json(lst)}
            raise Refuse(404, f"No route GET {rest}")

        # ------------------------------------------------------------- POST
        def post(self, rest, body, merge):
            if rest == "web/lists" and not merge:
                if (body.get("__metadata") or {}).get("type") != "SP.List":
                    raise Refuse(400, "body must be SP.List")
                if body.get("BaseTemplate") not in (100, 101):
                    raise Refuse(400, "unexpected template")
                return tenant.list_json(tenant.new_list(body["Title"], body["BaseTemplate"], body.get("Description", "")))
            if rest == "web/ensureuser":
                login = body.get("logonName", "")
                email = login.split("|")[-1]
                if email not in DIRECTORY:
                    raise Refuse(400, f"The specified user {login} could not be found.")
                u = next((u for u in tenant.users.values() if u["LoginName"] == login), None)
                if u is None:
                    uid = max(tenant.users) + 1
                    u = tenant.users[uid] = {"Id": uid, "Title": email.split("@")[0], "Email": email, "LoginName": login}
                    tenant.changes += 1
                return u
            if rest == "web/roledefinitions" and not merge:
                if (body.get("__metadata") or {}).get("type") != "SP.RoleDefinition":
                    raise Refuse(400, "body must be SP.RoleDefinition")
                bp = body.get("BasePermissions") or {}
                if (bp.get("__metadata") or {}).get("type") != "SP.BasePermissions" or not isinstance(bp.get("Low"), str):
                    raise Refuse(400, "BasePermissions must be SP.BasePermissions with Int64 values as strings")
                if any(d["Name"] == body["Name"] for d in tenant.defs):
                    raise Refuse(400, "A role definition with that name exists")
                d = {"Id": max(x["Id"] for x in tenant.defs) + 100, "Name": body["Name"], "RoleTypeKind": 0,
                     "BasePermissions": {"Low": int(bp["Low"]), "High": int(bp["High"])}, "Description": body.get("Description")}
                tenant.defs.append(d)
                tenant.changes += 1
                return d
            m = re.fullmatch(r"web/roledefinitions\((\d+)\)", rest)
            if m and merge:
                d = next(x for x in tenant.defs if x["Id"] == int(m.group(1)))
                bp = body["BasePermissions"]
                new = {"Low": int(bp["Low"]), "High": int(bp["High"])}
                if new != d["BasePermissions"]:
                    d["BasePermissions"] = new
                    tenant.changes += 1
                return {}
            m = re.fullmatch(r"web/lists(/GetByTitle\('.+?'\)|\(guid'[0-9a-fA-F-]+'\))(/.*)?", rest)
            if not m:
                raise Refuse(404, f"No route POST {rest}")
            lst = tenant.find(m.group(1).lstrip("/"))
            if lst is None:
                raise Refuse(404, "List does not exist")
            tail = m.group(2) or ""
            if tail == "" and merge:
                if (body.pop("__metadata", {}) or {}).get("type") != "SP.List":
                    raise Refuse(400, "body must be SP.List")
                for k, v in body.items():
                    if k == "DisableCommenting" and not tenant.comments_supported:
                        raise Refuse(400, "The property 'DisableCommenting' does not exist on type 'SP.List'.")
                    if k not in lst["props"]:
                        raise Refuse(400, f"The property '{k}' does not exist on type 'SP.List'.")
                    if lst["kind"] == "library" and k in ("EnableAttachments", "ReadSecurity", "WriteSecurity"):
                        raise Refuse(400, f"{k} does not apply to a library")
                    if lst["kind"] == "list" and k in ("ForceCheckout", "EnableMinorVersions"):
                        raise Refuse(400, f"{k} does not apply to a list")
                    if lst["props"][k] != v:
                        lst["props"][k] = v
                        tenant.changes += 1
                return {}
            if tail == "/fields/CreateFieldAsXml":
                tenant.create_field(lst, body)
                return {}
            if tail == "/views/add":
                p = body.get("parameters") or {}
                if (p.get("__metadata") or {}).get("type") != "SP.ViewCreationInformation":
                    raise Refuse(400, "parameters must be SP.ViewCreationInformation")
                if any(v["Title"] == p["Title"] for v in lst["views"]):
                    raise Refuse(400, "A view with this name already exists")
                fields = (p.get("ViewFields") or {}).get("results", [])
                self.check_view(lst, p.get("Query", ""), fields)
                v = {"Id": str(uuid.uuid4()), "Title": p["Title"], "DefaultView": bool(p.get("SetAsDefaultView")),
                     "ViewQuery": p.get("Query", ""), "Hidden": False, "PersonalView": bool(p.get("PersonalView")),
                     "fields": list(fields)}
                if v["DefaultView"]:
                    for x in lst["views"]:
                        x["DefaultView"] = False
                lst["views"].append(v)
                tenant.changes += 1
                return {k: x for k, x in v.items() if k != "fields"}
            mv = re.fullmatch(r"/views\(guid'([0-9a-f-]+)'\)(/viewfields/removeallviewfields|/viewfields/addviewfield\('(.+)'\)|/viewfields/removeviewfield\('(.+)'\)|/viewfields/moveviewfieldto)?", tail)
            if mv:
                v = next(x for x in lst["views"] if x["Id"] == mv.group(1))
                if mv.group(2) is None:
                    if not merge or (body.pop("__metadata", {}) or {}).get("type") != "SP.View":
                        raise Refuse(400, "view update must be a MERGE of SP.View")
                    for k, val in body.items():
                        if k not in ("Title", "ViewQuery", "DefaultView", "RowLimit"):
                            raise Refuse(400, f"unexpected view property {k}")
                        if k == "ViewQuery":
                            self.check_view(lst, val, [])
                        if k == "DefaultView" and val:
                            for x in lst["views"]:
                                x["DefaultView"] = False
                        if v.get(k) != val:
                            v[k] = val
                            tenant.changes += 1
                    return {}
                if mv.group(2).endswith("removeallviewfields"):
                    if v["fields"]:
                        v["fields"] = []
                        tenant.changes += 1
                    return {}
                if mv.group(2).endswith("moveviewfieldto"):
                    f, i = body["field"], int(body["index"])
                    if f not in v["fields"]:
                        raise Refuse(400, f"{f} is not in the view")
                    if v["fields"].index(f) != i:
                        v["fields"].remove(f)
                        v["fields"].insert(i, f)
                        tenant.changes += 1
                    return {}
                if mv.group(4):
                    if mv.group(4) in v["fields"]:
                        if len(v["fields"]) == 1:
                            raise Refuse(400, "a view keeps at least one column")
                        v["fields"].remove(mv.group(4))
                        tenant.changes += 1
                    return {}
                f = mv.group(3)
                self.check_view(lst, "", [f])
                if f not in v["fields"]:
                    v["fields"].append(f)
                    tenant.changes += 1
                return {}
            if tail == "/items" and not merge:
                return tenant.add_item(lst, body)
            mi = re.fullmatch(r"/items\((\d+)\)", tail)
            if mi:
                if not merge:
                    raise Refuse(400, "an item update must be a MERGE")
                i = int(mi.group(1))
                if i not in lst["items"]:
                    raise Refuse(404, "Item does not exist")
                tenant.check_values(lst, body, False)
                for k, v in body.items():
                    if lst["items"][i].get(k) != v:
                        lst["items"][i][k] = v
                        tenant.changes += 1
                return {}
            if tail == "/breakroleinheritance(copyRoleAssignments=true,clearSubscopes=true)":
                if not lst["unique"]:
                    lst["unique"] = True
                    lst["assign"] = copy.deepcopy(tenant.web_assign)
                    tenant.changes += 1
                return {}
            mr = re.fullmatch(r"/roleassignments/(add|remove)roleassignment\(principalid=(\d+),roledefid=(\d+)\)", tail)
            if mr:
                if not lst["unique"]:
                    raise Refuse(400, "This operation is not allowed on an object that inherits permissions.")
                pid, rid = int(mr.group(2)), int(mr.group(3))
                if not any(d["Id"] == rid for d in tenant.defs) or pid not in tenant.principals:
                    raise Refuse(400, "unknown principal or role definition")
                cur = lst["assign"].setdefault(pid, set())
                if mr.group(1) == "add" and rid not in cur:
                    cur.add(rid)
                    tenant.changes += 1
                if mr.group(1) == "remove" and rid in cur:
                    cur.discard(rid)
                    tenant.changes += 1
                if not cur:
                    del lst["assign"][pid]
                return {}
            raise Refuse(404, f"No route POST {rest}")

        def check_view(self, lst, query, fields):
            allowed = set(lst["fields"]) | VIEW_BUILTINS[lst["kind"]]
            for f in fields:
                if f not in allowed:
                    raise Refuse(400, f"Column '{f}' does not exist. It may have been deleted by another user.")
            try:
                root = ET.fromstring("<Q>" + (query or "") + "</Q>")
            except ET.ParseError as e:
                raise Refuse(400, f"query is not XML: {e}")
            for ref in root.iter("FieldRef"):
                if ref.get("Name") not in allowed:
                    raise Refuse(400, f"query names a missing column {ref.get('Name')}")
    return Handler


