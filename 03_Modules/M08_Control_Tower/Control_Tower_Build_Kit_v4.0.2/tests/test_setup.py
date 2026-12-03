"""Tests of the setup (BK09) against the stand-in in fake_sharepoint.py. Run: python -m unittest discover -s tests"""
import csv
import datetime as dt
import http.server
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
import uuid
import xml.etree.ElementTree as ET

from fake_sharepoint import (  # noqa: F401
    BY,
    CONTRACT,
    DATA,
    EVERYONE,
    ISO,
    MEMBERS,
    OWNERS,
    ROOT,
    VISITORS,
    Tenant,
    make_handler,
)

from control_tower import textio
from control_tower.setup import build
from control_tower.setup import contract as setup_contract


class Base(unittest.TestCase):
    def setUp(self):
        self.tenant = Tenant()
        port_box = [0]
        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), make_handler(self.tenant, port_box))
        port_box[0] = self.server.server_address[1]
        self.port = port_box[0]
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.tmp = tempfile.mkdtemp()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()

    def run_setup(self, *extra, stdin=None):
        env = {k: v for k, v in os.environ.items() if k.lower() not in ("http_proxy", "https_proxy", "all_proxy")}
        env.update(CT_SETUP_AUTHORITY=f"http://127.0.0.1:{self.port}", CT_SETUP_BACKOFF="0",
                   PYTHONIOENCODING="utf-8", NO_PROXY="127.0.0.1,localhost", no_proxy="127.0.0.1,localhost")
        self.tenant.pending = 1
        env.update(CT_SETUP_BROWSER="fetch", PYTHONPATH=ROOT)
        cmd = [sys.executable, "-m", "control_tower.setup", "--site", f"http://127.0.0.1:{self.port}/sites/CT", "--client-id",
               "00000000-1111-2222-3333-444444444444", "--tenant", "kinward.test"] + list(extra)
        if stdin is None and "--plan-only" not in extra:
            cmd.append("--yes")
        p = subprocess.run(cmd, cwd=self.tmp, input=stdin or "", capture_output=True, text=True, encoding="utf-8",
                           timeout=300, env=env)
        self.last = p.stdout + p.stderr
        return p.returncode

    def holders_file(self, rows, name="crew.csv", encoding="utf-8", delimiter=","):
        path = os.path.join(self.tmp, name)
        with open(path, "w", newline="", encoding=encoding) as f:
            w = csv.writer(f, delimiter=delimiter)
            w.writerow(["Title", "BranchCode", "RoleCode", "Person", "PersonEmail", "IsPrimary", "ActiveFrom", "Note"])
            w.writerows(rows)
        return path

    def items(self, title):
        return list(self.tenant.lists[title]["items"].values())

    def crew(self):
        return self.holders_file([
            ["ALL · CEO", "ALL", "CEO", "Jordan CEO", "ceo@kinward.test", "Yes", "", ""],
            ["ALL · Control Tower Lead", "ALL", "CTL", "Casey Lead", "CTL@kinward.test", "Yes", "", ""],
            ["HOU-01 · Branch Manager", "HOU-01", "BM", "Morgan", "bm@kinward.test", "Yes", "2027-01-04", ""],
            ["", "HOU-01", "OPS", "Riley", "ops1@kinward.test", "Yes", "1/4/2027", ""],
            ["HOU-01 · Finance & Billing", "HOU-01", "FIN", "", "", "Yes", "", "nobody yet"],
        ])


class Pure(unittest.TestCase):
    """The building blocks, without a server."""

    def test_every_column_makes_valid_field_xml(self):
        ids = {lst["title"]: str(uuid.uuid4()) for lst in CONTRACT["lists"]}
        for lst in CONTRACT["lists"]:
            for c in lst["columns"]:
                root = ET.fromstring(build.field_xml(c, ids))
                self.assertEqual(root.get("Name"), c["name"])
                if c.get("validation"):
                    self.assertTrue(root.find("Validation").text.startswith("=AND(") or root.find("Validation").text.startswith("=OR("))

    def test_levels_are_contribute_minus_the_named_rights(self):
        low, high = build.without(1011030767, 432, ["DeleteListItems", "DeleteVersions"])
        self.assertEqual((low, high), (1011030767 - 8 - 128, 432))
        low, high = build.without(1011030767, 432, ["EditListItems", "DeleteListItems", "DeleteVersions"])
        self.assertEqual(low, 1011030767 - 4 - 8 - 128)
        self.assertTrue(low & (1 << 12))           # View Application Pages stays

    def test_view_queries_compare_by_meaning(self):
        a = "<Where><Neq><FieldRef Name='Status' /><Value Type='Choice'>Delivered</Value></Neq></Where><OrderBy><FieldRef Name='Due' Ascending='TRUE' /></OrderBy>"
        b = '<OrderBy><FieldRef Name="Due" Ascending="True"/></OrderBy><Where><Neq><FieldRef Name="Status"/><Value Type="Choice">Delivered</Value></Neq></Where>'
        self.assertEqual(build.canon(a), build.canon(b))
        self.assertNotEqual(build.canon(a), build.canon(a.replace("Delivered", "Booked")))

    def test_rules_and_dates(self):
        col = next(c for c in BY["Branches"]["columns"] if c["name"] == "BranchCode")
        self.assertTrue(setup_contract.rule_ok(col, "HOU-01"))
        self.assertFalse(setup_contract.rule_ok(col, "Hou-01"))
        self.assertFalse(setup_contract.rule_ok(col, "H"))
        blank = next(c for c in BY["Decisions"]["columns"] if c["name"] == "BranchCode")
        self.assertTrue(setup_contract.rule_ok(blank, ""))
        self.assertEqual(textio.noon_utc(dt.date(2027, 1, 4)), "2027-01-04T12:00:00Z")
        self.assertEqual(textio.parse_day("1/4/2027", "x"), dt.date(2027, 1, 4))

    def test_no_rest_name_clash_in_the_contract(self):
        for lst in CONTRACT["lists"]:
            names = [c["name"] + ("Id" if c["type"] in ("Lookup", "User") else "") for c in lst["columns"]]
            self.assertEqual(len(names), len(set(names)), lst["title"])
            self.assertNotIn("Question", [c["name"] for c in lst["columns"]])

    def test_seed_files_load(self):
        seeds = {lst["title"]: setup_contract.seed_rows(lst, DATA) for lst in CONTRACT["lists"] if "seed" in lst}
        self.assertEqual({k: len(v) for k, v in seeds.items()}, {"Branches": 2, "Roles": 12, "ReasonCodes": 20, "Milestones": 6})
        self.assertEqual(len(setup_contract.task_rows(os.path.join(DATA, "BK02_seed_Tasks.csv"))), CONTRACT["expected"]["Tasks"])
        self.assertEqual(len(setup_contract.faq_rows(os.path.join(DATA, "BK02_seed_FAQ.csv"))), CONTRACT["expected"]["FAQ"])


class FullRun(Base):
    def test_full_run_builds_the_contract(self):
        code = self.run_setup("--golive", "2027-01-04", "--holders", self.crew())
        self.assertEqual(code, 0, self.last)
        self.assertIn("Result: done, 0 problems.", self.last)
        t = self.tenant
        self.assertEqual(sorted(t.lists), sorted(BY))
        ids = {k: v["Id"] for k, v in t.lists.items()}
        for title, lst in BY.items():
            sp = t.lists[title]
            self.assertEqual(sp["BaseTemplate"], 100 if lst["kind"] == "list" else 101)
            self.assertEqual(sp["props"]["MajorVersionLimit"], lst["versions"])
            self.assertFalse(sp["props"]["EnableFolderCreation"])
            self.assertFalse(sp["props"]["OnQuickLaunch"])
            self.assertEqual(sp["props"]["ListExperienceOptions"], 1)
            if lst["kind"] == "list":
                self.assertFalse(sp["props"]["EnableAttachments"])
                self.assertTrue(sp["props"]["DisableCommenting"])
            for c in lst["columns"]:
                f = sp["fields"][c["name"]]
                self.assertEqual(f["TypeAsString"], build.SP_TYPE[c["type"]], (title, c["name"]))
                if c["name"] != "Title":
                    self.assertEqual(f["Required"], c["required"], (title, c["name"]))
                self.assertEqual(f["Indexed"], c["indexed"], (title, c["name"]))
                self.assertEqual(f["EnforceUniqueValues"], c["unique"], (title, c["name"]))
                if c["type"] == "Choice":
                    self.assertEqual(f["Choices"], c["choices"])
                if c["type"] == "Lookup":
                    self.assertEqual(f["LookupList"], "{" + ids[c["lookup"]["list"]] + "}")
                    self.assertEqual(f["RelationshipDeleteBehavior"] == 2, c["lookup"]["restrict"])
                if c["type"] in ("DateOnly", "DateTime"):
                    self.assertEqual(f["DisplayFormat"], 0 if c["type"] == "DateOnly" else 1)
            extra = set(sp["fields"]) - {c["name"] for c in lst["columns"]} - {"Title"}
            self.assertEqual(extra, set(), title)
            if lst["views"]:
                self.assertEqual(sorted(v["Title"] for v in sp["views"]), sorted(v["title"] for v in lst["views"]))
                for v in lst["views"]:
                    have = next(x for x in sp["views"] if x["Title"] == v["title"])
                    self.assertEqual(have["DefaultView"], v["default"])
                    self.assertEqual(build.canon(have["ViewQuery"]), build.canon(build.caml(v)))
                    self.assertEqual(have["fields"], ["LinkTitle" if c == "Title" else c for c in v["columns"]])
            # permissions: owners Full Control, members exactly the level of BK01 section 4
            self.assertTrue(sp["unique"])
            level = {"Read": 1073741826}.get(lst["members"]) or next(d["Id"] for d in t.defs if d["Name"] == lst["members"])
            self.assertEqual(sp["assign"][MEMBERS], {level}, title)
            self.assertEqual(sp["assign"][OWNERS], {1073741829})
            self.assertEqual(sp["assign"][VISITORS], {1073741826})
        work = next(d for d in t.defs if d["Name"] == "Work")["BasePermissions"]
        log = next(d for d in t.defs if d["Name"] == "Log")["BasePermissions"]
        self.assertEqual(work, {"Low": 1011030767 - 8 - 128, "High": 432})
        self.assertEqual(log, {"Low": 1011030767 - 4 - 8 - 128, "High": 432})

        # starter content
        self.assertEqual(len(self.items("Branches")), 2)
        self.assertEqual(len(self.items("Roles")), 12)
        self.assertEqual(len(self.items("ReasonCodes")), 20)
        self.assertEqual(len(self.items("Milestones")), 6)
        hou = next(i for i in self.items("Branches") if i["BranchCode"] == "HOU-01")
        self.assertEqual(hou["GoLive"], "2027-01-04T12:00:00Z")
        self.assertFalse(next(i for i in self.items("Branches") if i["BranchCode"] == "ALL")["Active"])
        qs, ans = self.items("Questions"), self.items("Answers")
        self.assertEqual((len(qs), len(ans)), (27, 27))
        for a in ans:
            q = t.lists["Questions"]["items"][a["QuestionLinkId"]]
            self.assertEqual(a["QuestionId"], q["Id"])
            self.assertEqual(a["QuestionTitle"], q["Title"])
            self.assertTrue(a["InFAQ"])
            self.assertEqual(a["AnsweredById"], 10)
        self.assertTrue(all(q["Status"] == "Answered" and q["BranchCode"] == "ALL" for q in qs))
        tasks = self.items("Tasks")
        self.assertEqual(len(tasks), 72)
        seed = {r.title: r for r in setup_contract.task_rows(os.path.join(DATA, "BK02_seed_Tasks.csv"))}
        for i in tasks:
            self.assertEqual(i["TaskCode"], f"CT-{i['Id']:04d}")
            due = dt.date(2027, 1, 4) + dt.timedelta(days=seed[i["Title"]].due_day)
            self.assertEqual(i["Due"], f"{due.isoformat()}T12:00:00Z")
            self.assertEqual(i["BranchId"], hou["Id"])
            self.assertEqual(i["RequestedById"], 10)
            self.assertEqual(i["RequestedByEmail"], "ctl@kinward.test")
            role = t.lists["Roles"]["items"][i["OwnerRoleId"]]
            self.assertEqual(role["RoleCode"], i["OwnerRoleCode"])
            self.assertEqual(i["Status"], "Booked")
        book = next(i for i in tasks if i["Title"] == "Book the pilot")
        last = next(i for i in tasks if i["Title"] == "Release or hold the next wave")
        self.assertEqual((book["Due"], last["Due"]), ("2027-01-04T12:00:00Z", "2027-05-04T12:00:00Z"))
        holders = self.items("RoleHolders")
        self.assertEqual(len(holders), 4)          # the fifth row has no email yet
        bm = next(h for h in holders if h["RoleCode"] == "BM")
        self.assertEqual((bm["ActiveFrom"], bm["Title"]), ("2027-01-04T12:00:00Z", "HOU-01 · Branch Manager"))
        ops = next(h for h in holders if h["RoleCode"] == "OPS")
        self.assertEqual((ops["Title"], ops["ActiveFrom"]), ("HOU-01 · Operators", "2027-01-04T12:00:00Z"))
        ctl = next(h for h in holders if h["RoleCode"] == "CTL")
        self.assertEqual((ctl["PersonEmail"], ctl["PersonId"]), ("ctl@kinward.test", 10))
        self.assertIn("1 rows without PersonEmail skipped", self.last)

        # a second run finds everything in place and changes nothing
        before = t.changes
        code = self.run_setup("--golive", "2027-01-04", "--holders", self.crew())
        self.assertEqual(code, 0, self.last)
        self.assertEqual(t.changes, before, self.last)
        self.assertIn("The plan holds 0 changes", self.last)
        self.assertNotIn("APPLY", self.last)
        self.assertIn("Tasks: 0 to add for HOU-01, 72 already there.", self.last)

        # a later branch, in summer time: one command, same app, Due still at 12:00 UTC
        code = self.run_setup("--branch", "CHI-01", "--branch-name", "Chicago", "--golive", "2027-06-07",
                              "--holders", self.holders_file([["", "CHI-01", "BM", "", "bm.chi@kinward.test", "Yes", "", ""]],
                                                             "chi.csv"))
        self.assertEqual(code, 0, self.last)
        chi = next(i for i in self.items("Branches") if i["BranchCode"] == "CHI-01")
        self.assertEqual((chi["Title"], chi["Wave"], chi["Active"], chi["GoLive"]),
                         ("Chicago", "Wave 1", True, "2027-06-07T12:00:00Z"))
        chi_tasks = [i for i in self.items("Tasks") if i["BranchCode"] == "CHI-01"]
        self.assertEqual(len(chi_tasks), 72)
        self.assertEqual(next(i for i in chi_tasks if i["Title"] == "Book the pilot")["Due"], "2027-06-07T12:00:00Z")
        self.assertEqual(len(self.items("Answers")), 27)                    # the FAQ is not loaded twice
        self.assertEqual(len([i for i in self.items("Tasks") if i["BranchCode"] == "HOU-01"]), 72)

        # Day 0 cannot be changed by the script once it is set
        before = t.changes
        self.assertEqual(self.run_setup("--golive", "2027-02-01"), 2, self.last)
        self.assertIn("already 2027-01-04", self.last)
        self.assertEqual(t.changes, before)


class Edges(Base):
    def test_dry_run_changes_nothing(self):
        self.assertEqual(self.run_setup("--golive", "2027-01-04", "--plan-only"), 0, self.last)
        self.assertEqual(self.tenant.lists, {})
        self.assertIn("Plan only", self.last)

    def test_without_golive_the_tasks_wait(self):
        self.assertEqual(self.run_setup(), 0, self.last)
        self.assertEqual(self.items("Tasks"), [])
        self.assertIn("has no Day 0 yet", self.last)
        self.assertEqual(self.run_setup("--golive", "2027-01-04"), 0, self.last)
        self.assertEqual(len(self.items("Tasks")), 72)
        hou = next(i for i in self.items("Branches") if i["BranchCode"] == "HOU-01")
        self.assertEqual(hou["GoLive"], "2027-01-04T12:00:00Z")

    def test_day0_entered_by_hand_at_midnight_in_summer(self):
        self.assertEqual(self.run_setup(), 0, self.last)
        hou = next(i for i in self.items("Branches") if i["BranchCode"] == "HOU-01")
        hou["GoLive"] = "2027-06-07T05:00:00Z"        # June 7, 12:00 AM in Houston
        self.assertEqual(self.run_setup(), 0, self.last)
        book = next(i for i in self.items("Tasks") if i["Title"] == "Book the pilot")
        self.assertEqual(book["Due"], "2027-06-07T12:00:00Z")

    def test_interrupted_run_resumes_without_duplicates(self):
        self.tenant.fail_after_task_posts = 30
        self.assertEqual(self.run_setup("--golive", "2027-01-04"), 3, self.last)
        self.assertIn("continues where it stopped", self.last)
        self.assertEqual(len(self.items("Tasks")), 30)
        self.tenant.fail_after_task_posts = None
        self.assertEqual(self.run_setup("--golive", "2027-01-04"), 0, self.last)
        tasks = self.items("Tasks")
        self.assertEqual(len(tasks), 72)
        self.assertEqual(len({i["Title"] for i in tasks}), 72)
        self.assertTrue(all(i.get("TaskCode") == f"CT-{i['Id']:04d}" for i in tasks))
        self.assertIn("this completes it", self.last)

    def test_throttling_and_an_expired_token_are_handled(self):
        self.tenant.throttle_posts = 5
        self.tenant.expire_tok1_after = 150
        self.assertEqual(self.run_setup("--golive", "2027-01-04"), 0, self.last)
        self.assertEqual(len(self.items("Tasks")), 72)
        self.assertEqual(len(self.items("Roles")), 12)

    def test_tasks_in_use_are_left_alone(self):
        self.assertEqual(self.run_setup("--golive", "2027-01-04"), 0, self.last)
        t = self.tenant.lists["Tasks"]["items"]
        first = min(t)
        t[first]["Title"] = "Book the pilot, renamed by the lead"
        before = self.tenant.changes
        self.assertEqual(self.run_setup(), 0, self.last)
        self.assertEqual(len(t), 72)
        self.assertEqual(self.tenant.changes, before)
        self.assertIn("already works with its own tasks", self.last)

    def test_extra_writers_are_reported(self):
        self.tenant.web_assign[EVERYONE] = {1073741827}
        self.assertEqual(self.run_setup("--golive", "2027-01-04"), 1, self.last)
        self.assertIn("Everyone except external users holds Contribute", self.last)

    def test_members_on_contribute_are_moved_too(self):
        self.tenant.web_assign[MEMBERS] = {1073741827}     # an older site
        self.assertEqual(self.run_setup(), 0, self.last)
        self.assertEqual(self.tenant.lists["Branches"]["assign"][MEMBERS], {1073741826})

    def test_a_v2_answers_list_is_named(self):
        q = self.tenant.new_list("Questions", 100, "")
        a = self.tenant.new_list("Answers", 100, "")
        a["fields"]["Question"] = {"InternalName": "Question", "Title": "Question", "TypeAsString": "Lookup",
                                   "LookupList": "{" + q["Id"] + "}", "Required": True, "Indexed": True,
                                   "EnforceUniqueValues": False, "RelationshipDeleteBehavior": 2, "Hidden": False}
        self.assertIn(self.run_setup(), (1, 3), self.last)
        self.assertIn("Answers has a column named Question, from a v2 build", self.last)

    def test_inputs_are_checked_before_any_change(self):
        bad = os.path.join(self.tmp, "tasks.csv")
        with open(os.path.join(DATA, "BK02_seed_Tasks.csv"), encoding="utf-8") as f:
            text = f.read().replace(",CEO,CTL,BOOKED,0,", ",BOSS,CTL,BOOKED,0,", 1)
        with open(bad, "w", encoding="utf-8") as f:
            f.write(text)
        self.assertEqual(self.run_setup("--golive", "2027-01-04", "--tasks", bad), 2, self.last)
        self.assertIn("'BOSS' is not a role code", self.last)
        self.assertEqual(self.tenant.lists, {})
        self.assertEqual(self.run_setup("--branch", "CHI-01"), 2, self.last)
        self.assertIn("Add --branch-name", self.last)
        self.assertEqual(self.run_setup("--golive", "2027-13-01"), 2, self.last)
        self.assertEqual(self.tenant.lists, {})

    def test_confirmation_is_required(self):
        self.assertEqual(self.run_setup(stdin="no\n"), 2, self.last)
        self.assertEqual(self.tenant.lists, {})

    def test_excel_csv_with_semicolons_and_unknown_people(self):
        path = self.holders_file([["HOU-01 · Branch Manager", "HOU-01", "BM", "", "bm@kinward.test", "Yes", "", ""],
                                  ["HOU-01 · Operators", "HOU-01", "OPS", "", "nobody@kinward.test", "Yes", "", ""],
                                  ["HOU-01 · Operators", "HOU-01", "OPS", "", "ops1@kinward.test", "Yes", "", ""],
                                  ["HOU-01 · Operators", "HOU-01", "OPS", "", "champ@kinward.test", "Yes", "", ""]],
                                 encoding="cp1252", delimiter=";")
        self.assertEqual(self.run_setup("--holders", path), 1, self.last)
        self.assertIn("nobody@kinward.test was not found", self.last)
        self.assertIn("HOU-01 OPS has 2 primary holders", self.last)
        self.assertEqual(sorted(h["PersonEmail"] for h in self.items("RoleHolders")),
                         ["bm@kinward.test", "champ@kinward.test", "ops1@kinward.test"])
        self.assertEqual(next(h for h in self.items("RoleHolders") if h["RoleCode"] == "BM")["Title"], "HOU-01 · Branch Manager")

    def test_sign_in_problems_name_the_fix(self):
        self.tenant.bad_client = True
        self.assertEqual(self.run_setup(), 3, self.last)
        self.assertIn("Allow public client flows", self.last)

    def test_comments_switch_missing_is_a_note(self):
        self.tenant.comments_supported = False
        self.assertEqual(self.run_setup(), 0, self.last)
        self.assertEqual(self.last.count("switch comments off by hand"), 1)

    def test_older_sharepoint_answers_are_handled(self):
        self.tenant.refuse_list_select = True
        self.assertEqual(self.run_setup(), 0, self.last)

    def test_day0_is_never_guessed(self):
        self.assertEqual(self.run_setup(), 0, self.last)
        next(i for i in self.items("Branches") if i["BranchCode"] == "HOU-01")["GoLive"] = "2027-01-04T12:00:00Z"
        self.tenant.no_utc_to_local = True
        self.assertEqual(self.run_setup(), 3, self.last)
        self.assertIn("could not convert Day 0", self.last)
        self.assertEqual(self.items("Tasks"), [])

    def test_time_zone_note(self):
        self.tenant.tz_id = 13
        self.assertEqual(self.run_setup(), 0, self.last)
        self.assertIn("note: the site's time zone is (UTC-08:00) Pacific Time", self.last)


class PlanApply(Base):
    def test_plan_file_lists_every_change_and_apply_matches(self):
        self.assertEqual(self.run_setup("--golive", "2027-01-04", "--plan-only"), 0, self.last)
        plan = next(f for f in os.listdir(self.tmp) if f.startswith("BK09_plan_"))
        with open(os.path.join(self.tmp, plan), encoding="utf-8") as f:
            text = f.read()
        self.assertIn("create list Tasks", text)
        self.assertIn("add task HOU-01: Book the pilot", text)
        self.assertEqual(self.tenant.lists, {})

    def test_log_holds_no_sign_in_secrets(self):
        self.assertEqual(self.run_setup(), 0, self.last)
        log = next(f for f in os.listdir(self.tmp) if f.startswith("BK09_log_"))
        with open(os.path.join(self.tmp, log), encoding="utf-8") as f:
            text = f.read()
        for secret in ("code_challenge", "ac-1", "tok-1", "rt-1", "state="):
            self.assertNotIn(secret, text)

    def test_device_code_only_behind_the_flag(self):
        self.assertEqual(self.run_setup("--device-code"), 0, self.last)
        self.assertIn("ABCD-EFGH", self.last)
        log = next(f for f in os.listdir(self.tmp) if f.startswith("BK09_log_"))
        with open(os.path.join(self.tmp, log), encoding="utf-8") as f:
            self.assertNotIn("ABCD-EFGH", f.read())

    def test_a_view_column_change_keeps_columns_and_order(self):
        self.assertEqual(self.run_setup(), 0, self.last)
        v = next(x for x in self.tenant.lists["Tasks"]["views"] if x["DefaultView"])
        want = list(v["fields"])
        v["fields"] = list(reversed(want))[:2]
        self.assertEqual(self.run_setup(), 0, self.last)
        self.assertEqual(v["fields"], want)

    def test_a_change_outside_the_plan_stops_before_it_is_made(self):
        from control_tower.errors import Stop
        from control_tower.setup.log import Out
        from control_tower.setup.rest import Action, SharePoint
        sp = SharePoint("http://127.0.0.1:1/sites/CT", None, Out(None), "apply")  # type: ignore[arg-type]
        sp.approve([Action(("list", "Tasks"), "create list Tasks")])
        with self.assertRaises(Stop) as e:
            sp.write(("list", "Questions"), "web/lists", {}, what="create list Questions")
        self.assertIn("not in the plan", str(e.exception))


class Round2(Base):
    """Findings of the review CT10 (Reviewer B)."""

    def kit_copy(self, change):
        kit = os.path.join(self.tmp, "kit")
        shutil.copytree(os.path.join(ROOT, "data"), os.path.join(kit, "data"))
        path = os.path.join(kit, "data", "BK09_contract.json")
        with open(path, encoding="utf-8") as f:
            contract = json.load(f)
        change(contract)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(contract, f, indent=1)
        return kit

    def test_new_list_with_a_plain_default_view_is_planned(self):
        # CT10 finding 1: a default view without sort and with only Title matched the plan's guess of a new
        # list's view, but not the real one, so apply stopped. The plan now takes that edit as needed.
        def plain(contract):
            branches = next(lst for lst in contract["lists"] if lst["title"] == "Branches")
            branches["views"] = [{"title": "All Items", "default": True, "filter": None, "sort": [],
                                  "columns": ["Title"]}]
        kit = self.kit_copy(plain)
        self.assertEqual(self.run_setup("--kit", kit), 0, self.last)
        view = next(v for v in self.tenant.lists["Branches"]["views"] if v["DefaultView"])
        self.assertEqual(view["Title"], "All Items")
        self.assertEqual(build.canon(view["ViewQuery"]), build.canon(""))
        self.assertEqual(view["fields"], ["LinkTitle"])

    def test_a_second_run_after_the_plain_view_plans_nothing(self):
        def plain(contract):
            branches = next(lst for lst in contract["lists"] if lst["title"] == "Branches")
            branches["views"] = [{"title": "All Items", "default": True, "filter": None, "sort": [],
                                  "columns": ["Title"]}]
        kit = self.kit_copy(plain)
        self.assertEqual(self.run_setup("--kit", kit), 0, self.last)
        self.assertEqual(self.run_setup("--kit", kit), 0, self.last)
        self.assertIn("The plan holds 0 changes", self.last)

    def test_job_numbers_never_reach_the_log(self):
        # CT10 finding 6 and rule S5: a job-shaped string inside an error text is redacted
        from control_tower.setup.log import Out, redact
        self.assertEqual(redact("SharePoint said: S00012345 is locked"), "SharePoint said: [job redacted] is locked")
        self.assertEqual(redact("AADSTS7000218 · CT-0042 · HOU-01"), "AADSTS7000218 · CT-0042 · HOU-01")
        path = os.path.join(self.tmp, "log.txt")
        out = Out(path)
        out.problem("Tasks: C000123456 could not be read")
        out.close()
        with open(path, encoding="utf-8") as f:
            text = f.read()
        self.assertNotIn("C000123456", text)
        self.assertIn("[job redacted]", text)

    def test_loopback_listens_on_both_addresses_when_the_pc_has_ipv6(self):
        # CT10 finding 5: the redirect says localhost, which a browser may resolve to ::1 first
        from control_tower.setup import auth
        servers = auth._loopback_servers()
        try:
            ports = {s.server_address[1] for s in servers}
            self.assertEqual(len(ports), 1)
            self.assertEqual(servers[0].server_address[0], "127.0.0.1")
            if len(servers) == 1:
                self.skipTest("no IPv6 loopback on this machine: the IPv4 listener alone is used")
            self.assertEqual(servers[1].server_address[0], "::1")
        finally:
            for s in servers:
                s.server_close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
