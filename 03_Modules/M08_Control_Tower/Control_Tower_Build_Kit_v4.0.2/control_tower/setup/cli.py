"""Command line of the setup: check inputs, sign in, plan, ask YES, apply (BK09).

Exit codes: 0 done, 1 done with problems listed, 2 stopped before any change, 3 stopped during the run.
"""
from __future__ import annotations

import argparse
import datetime as dt
import os
import re
import sys
import traceback
import urllib.parse
from collections.abc import Container
from typing import Any

from control_tower import __version__
from control_tower.errors import InputProblem, Stop
from control_tower.setup import build
from control_tower.setup.auth import DeviceCodeSignIn, PkceSignIn, SignIn
from control_tower.setup.contract import faq_rows, holder_rows, load_contract, seed_rows, task_rows
from control_tower.setup.log import Out, new_path
from control_tower.setup.rest import SharePoint
from control_tower.textio import parse_day

SCRIPT = f"BK09 setup {__version__}"
CODE = re.compile(r"^[A-Z0-9][A-Z0-9-]{1,11}$")
KIT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    p = argparse.ArgumentParser(prog="python -m control_tower.setup", description=(
        "Builds the Control Tower's lists, libraries, views and permissions on the team site and loads the starter"
        " content (Build Kit v4, BK09). It first shows a plan of every change, then asks YES. Safe to run again."))
    p.add_argument("--site", required=True, help="The team's site, e.g. https://YOURTENANT.sharepoint.com/sites/ControlTower")
    p.add_argument("--client-id", required=True,
                   help="Application (client) ID of the app registration, BK09 section 2, step 1")
    p.add_argument("--tenant", help="Tenant ID or domain. Default: <name>.onmicrosoft.com from the site address")
    p.add_argument("--golive", help="Day 0 of the branch, YYYY-MM-DD. The starter tasks are due from this day")
    p.add_argument("--branch", help="Branch code. Default: the pilot branch in the seed file")
    p.add_argument("--branch-name", help="Name of a branch that is not in Branches yet")
    p.add_argument("--wave", default="Wave 1", help="Wave of a new branch. Default: Wave 1")
    p.add_argument("--tasks", help="Task file for the branch. Default: the kit's seed file")
    p.add_argument("--holders", help="Filled-in copy of BK02_seed_RoleHolders_template.csv")
    p.add_argument("--kit", default=KIT, help="Folder of the kit. Default: the folder this package sits in")
    p.add_argument("--plan-only", action="store_true", help="Write the plan and stop. Changes nothing")
    p.add_argument("--yes", action="store_true", help="Apply the plan without the YES question")
    p.add_argument("--device-code", action="store_true",
                   help="Sign in with a code on another device. Only where IT allows it (BK09 section 3)")
    return p.parse_args(argv)


def check_site(site: str) -> tuple[str, str]:
    s = site.strip().rstrip("/")
    u = urllib.parse.urlparse(s)
    local = u.hostname in ("127.0.0.1", "localhost")
    if u.scheme != "https" and not (u.scheme == "http" and local):
        raise InputProblem("--site must be the https address of the team's site.")
    if not u.path or u.path == "/":
        raise InputProblem("--site must name the team's site, not the root of SharePoint.")
    return s, f"{u.scheme}://{u.netloc}"


class Inputs:
    """Everything read from files and the command line, checked before anyone signs in (rule S3)."""

    def __init__(self, args: argparse.Namespace) -> None:
        data = os.path.join(args.kit, "data")
        self.contract = load_contract(os.path.join(data, "BK09_contract.json"))
        self.lists: list[dict[str, Any]] = self.contract["lists"]
        by = {lst["title"]: lst for lst in self.lists}
        self.seeds = {lst["title"]: seed_rows(lst, data) for lst in self.lists if "seed" in lst}
        self.tasks_file = args.tasks or os.path.join(data, self.contract["files"]["tasks"])
        self.tasks = task_rows(self.tasks_file)
        self.faq = faq_rows(os.path.join(data, self.contract["files"]["faq"]))
        self.holders = holder_rows(args.holders) if args.holders else None
        self.site, self.resource = check_site(args.site)
        pilot = next((b["BranchCode"] for b in self.seeds["Branches"] if b.get("Active") and b.get("Wave") == "Pilot"), "")
        self.branch = (args.branch or pilot).strip().upper()
        if not CODE.match(self.branch) or self.branch == "ALL":
            raise InputProblem(f"--branch '{self.branch}' must be 2 to 12 capitals, digits or hyphens, and not ALL.")
        self.golive = parse_day(args.golive, "--golive") if args.golive else None
        waves = next(c for c in by["Branches"]["columns"] if c["name"] == "Wave")["choices"]
        if args.wave not in waves:
            raise InputProblem(f"--wave '{args.wave}' is not one of {', '.join(waves)}.")
        host = urllib.parse.urlparse(self.site).hostname or ""
        self.tenant = args.tenant or (host.split(".")[0] + ".onmicrosoft.com" if host.endswith(".sharepoint.com") else "")
        if not self.tenant:
            raise InputProblem("--tenant is needed for this site address.")

    def check_codes(self, roles: Container[Any], stones: Container[Any], branches: Container[Any]) -> None:
        for t in self.tasks:
            for code, label in ((t.owner, "OwnerRoleCode"), (t.asked_by, "RequestedByRoleCode")):
                if code not in roles:
                    raise InputProblem(f"{t.where}: {label} '{code}' is not a role code.")
            if t.milestone and t.milestone not in stones:
                raise InputProblem(f"{t.where}: MilestoneCode '{t.milestone}' is not a gate code.")
        for f in self.faq:
            if f.role not in roles:
                raise InputProblem(f"{f.where}: RoleCode '{f.role}' is not a role code.")
        for h in self.holders or []:
            if h.branch not in branches:
                raise InputProblem(f"{h.where}: BranchCode '{h.branch}' is not a branch.")
            if h.role not in roles:
                raise InputProblem(f"{h.where}: RoleCode '{h.role}' is not a role code.")


def one_pass(sp: SharePoint, inp: Inputs, args: argparse.Namespace, me: dict[str, Any], out: Out) -> build.Run:
    live = {lst["title"]: build.read_list(sp, lst["title"]) for lst in inp.lists}
    by = {lst["title"]: lst for lst in inp.lists}

    def rows_of(title: str) -> list[dict[str, Any]]:
        cur = live[title]
        return sp.get_all(build.path(cur, by[title]) + "/items?$top=5000") if cur else []

    rows = rows_of("Branches")
    live_branch = next((i for i in rows if i.get("BranchCode") == inp.branch), None)
    roles = {r["RoleCode"] for r in inp.seeds["Roles"]} | {i.get("RoleCode") for i in rows_of("Roles")}
    stones = {m["Code"] for m in inp.seeds["Milestones"]} | {i.get("Code") for i in rows_of("Milestones")}
    seed_branch = next((b for b in inp.seeds["Branches"] if b["BranchCode"] == inp.branch), None)
    if live_branch is None and seed_branch is None and not args.branch_name:
        raise InputProblem(f"{inp.branch} is not in Branches. Add --branch-name, for example --branch-name Chicago.")
    inp.check_codes(roles, stones, {b["BranchCode"] for b in inp.seeds["Branches"]} | {inp.branch}
                    | {i.get("BranchCode") for i in rows})
    day0 = inp.golive
    if live_branch and live_branch.get("GoLive"):
        day0 = build.local_day(sp, live_branch["GoLive"])
        if inp.golive and inp.golive != day0:
            raise InputProblem(f"Day 0 of {inp.branch} is already {day0.isoformat()} in Branches, not"
                               f" {inp.golive.isoformat()}. Correct GoLive in the list first, or leave out --golive.")
    run = build.Run(sp=sp, out=out, contract=inp.contract, lists=inp.lists, live=live, me=me, branch=inp.branch,
                    day0=day0, golive=inp.golive, branch_name=args.branch_name, wave=args.wave, seeds=inp.seeds,
                    tasks=inp.tasks, faq=inp.faq, holders=inp.holders,
                    now=dt.datetime.now(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ"))
    name = (live_branch or seed_branch or {}).get("Title") or args.branch_name
    out.line(f"  Branch   {inp.branch} {name}" + (f" · Day 0 {day0.isoformat()}" if day0
                                                     else " · no Day 0 yet: tasks wait for --golive"))
    for n, (label, step) in enumerate(build.STEPS, 1):
        out.step = f"{sp.mode} {n}/{len(build.STEPS)} {label}"
        out.line(f"[{n}/{len(build.STEPS)}] {label}")
        step(run)
    return run


def run(args: argparse.Namespace, out: Out) -> None:
    inp = Inputs(args)
    out.line(f"Control Tower setup · {inp.contract['kit']} · {SCRIPT}")
    out.line(f"Site {inp.site}")
    auth: SignIn = (DeviceCodeSignIn if args.device_code else PkceSignIn)(inp.tenant, args.client_id, inp.resource, out)
    auth.start()
    sp = SharePoint(inp.site, auth, out, "plan")
    web = sp.get("web?$select=Title,Url,Language") or {}
    who = sp.get("web/currentuser?$select=Id,Title,Email,LoginName") or {}
    login = who.get("LoginName") or ""
    upn = (login.split("|")[-1] if "|" in login else who.get("Email") or "").lower()
    me = {"Id": who.get("Id"), "upn": upn}
    out.line(f"Signed in as {who.get('Title')} <{upn}> on '{web.get('Title')}'.")
    tz = sp.get("web/RegionalSettings/TimeZone?$select=Id,Description", ok_404=True) or {}
    if tz and tz.get("Id") != inp.contract["time"]["site_time_zone_id"]:
        out.line(f"  note: the site's time zone is {tz.get('Description')}. BK01 section 2 sets"
                 f" {inp.contract['time']['site_time_zone']}.")

    out.line("")
    out.line("PLAN · reads the site, changes nothing")
    one_pass(sp, inp, args, me, out)
    plan = list(sp.actions)
    plan_file = new_path("BK09_plan")
    with open(plan_file, "w", encoding="utf-8") as f:
        f.write(f"{SCRIPT} · plan for {inp.site} · {len(plan)} changes\n\n")
        f.writelines(f"{n:4d}  {a.text}\n" for n, a in enumerate(plan, 1))
    out.line("")
    out.line(f"The plan holds {len(plan)} changes, listed in {os.path.abspath(plan_file)}. Nothing is deleted.")
    if not plan or args.plan_only:
        return
    if not args.yes and input("Type YES to make these changes: ").strip() != "YES":
        raise InputProblem("Not confirmed.")
    out.problems.clear()                    # the apply pass reports what is still wrong afterwards
    sp.mode = "apply"
    sp.approve(plan)
    out.line("")
    out.line("APPLY · makes the changes of the plan, and only those")
    one_pass(sp, inp, args, me, out)


def main(argv: list[str] | None = None) -> int:
    if sys.version_info < (3, 12):  # noqa: UP036 (rule E4: a clear message on an old Python)
        print("This setup needs Python 3.12 or newer (BK09 section 2, step 4).")
        return 2
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")    # type: ignore[union-attr]
    args = parse_args(argv)
    out = Out(new_path("BK09_log"))
    code = 0
    try:
        run(args, out)
        out.line("")
        if out.problems:
            out.line(f"Result: done, {len(out.problems)} problem(s) listed with !. Fix them, then run again.")
            code = 1
        else:
            out.line("Result: done, 0 problems." + (" Plan only." if args.plan_only else ""))
    except InputProblem as e:
        out.line("")
        out.line(f"Stopped before any change: {e}")
        code = 2
    except Stop as e:
        out.line("")
        out.line(f"Stopped: {e}")
        out.line("Fix the cause and run the script again. It continues where it stopped.")
        code = 3
    except KeyboardInterrupt:
        out.line("")
        out.line("Stopped by you. Run the script again: it continues where it stopped.")
        code = 3
    except Exception as e:  # noqa: BLE001 (rule S3: every stop names its cause and exits 3)
        out.line("")
        out.line(f"Stopped by an unexpected error in step '{out.step}': {type(e).__name__}: {e}")
        out.detail(traceback.format_exc())
        out.line("Send the log to the kit's owner. Run again once fixed: it continues where it stopped.")
        code = 3
    out.line(f"Log: {os.path.abspath(out.path or '')}")
    out.close()
    return code
