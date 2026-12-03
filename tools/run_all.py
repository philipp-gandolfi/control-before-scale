"""Run every automated test of the kit and compare the result with 04_Verification.

    python tools/run_all.py --setup          once: builds the test environments from tools/env
                                             (needs internet; for the browser suite also Node.js 20 or later)
    python tools/run_all.py                  all suites
    python tools/run_all.py --python-only    without the browser suite
    python tools/run_all.py --report FILE    also writes the result as JSON

Run it from any folder with Python 3.13. The environments go to .venvs next to 03_Modules
(change with --venvs). Tests run on a temporary copy of 03_Modules, so the kit itself stays unchanged.

Exit 0: every suite collected exactly the test ids in 04_Verification/test_ids and none failed.
        A test may be skipped only if expected_counts.json lists it under may_skip, with its reason.
Exit 1: a suite collected other ids or a test failed.
Exit 2: not Python 3.13; nothing was run.
Exit 3: an environment is missing or could not be built, or a suite could not start.
Standard library only."""
import json, os, pathlib, shutil, subprocess, sys, tempfile, textwrap, unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
VER, ENVDIR = ROOT / "04_Verification", ROOT / "tools" / "env"
WEB = "M02_Every_Quote_Has_a_Home/06_IT_Kit/source/web"
# suite, module folder, working folder inside the module, environment, kind, discovery start, top level
SUITES = [
    ("M01", "M01_Every_Message_Has_a_Home", "CargoWise-M365-V2", "py-m01", "pytest", None, None),
    ("M02_pkg", "M02_Every_Quote_Has_a_Home", ".", "py-m02", "unittest", "06_IT_Kit/tests", "06_IT_Kit/tests"),
    ("M02_model", "M02_Every_Quote_Has_a_Home", "06_IT_Kit/source", "py-m02", "unittest", "model/tests", "model/tests"),
    ("M02_c2", "M02_Every_Quote_Has_a_Home", "06_IT_Kit/source", "py-m02", "unittest", "c2/tests", "c2/tests"),
    ("M02_c3", "M02_Every_Quote_Has_a_Home", "06_IT_Kit/source", "py-m02", "unittest", "c3/tests", "c3/tests"),
    ("M02_portal", "M02_Every_Quote_Has_a_Home", "06_IT_Kit/source", "py-m02", "unittest", "portal/tests", "portal/tests"),
    ("M02_web", "M02_Every_Quote_Has_a_Home", "06_IT_Kit/source/web", "py-m02", "playwright", None, None),
    ("M02_typecheck", "M02_Every_Quote_Has_a_Home", "06_IT_Kit/source/web", None, "npm", None, None),
    ("M03", "M03_Every_Order_Has_a_Home", "06_Technical_Package_Ed1.2/07_Reference_Implementation", "py-core", "pytest", None, None),
    ("M04", "M04_Every_Handoff_Has_a_Home", "06_Technical_Package_Ed1.0/07_Reference_Implementation", "py-core", "unittest", "tests", "."),
    ("M05", "M05_Who_Decides_Next", "06_Technical_Package_Ed1.0/07_Reference_Implementation", "py-core", "unittest", "tests", "."),
    ("M06", "M06_Proof_of_Delivery", ".", None, "manual", None, None),
    ("M07", "M07_Every_Number_Has_a_Home", "09_Sample_Data", "py-m07", "check", None, None),
    ("M08", "M08_Control_Tower", "Control_Tower_Build_Kit_v4.0.2", "py-core", "unittest", "tests", "tests"),
    ("M09", "M09_Conformance_Kit", "CW1_Engineering_Pack", "py-m09", "pytest", None, None),
]
PLUGIN = textwrap.dedent('''
    import json, os
    R = {}
    def pytest_runtest_logreport(report):
        o = report.outcome
        if report.when == "call" or (report.when == "setup" and o != "passed"):
            if report.when == "setup" and o == "failed": o = "error"
            why = str(report.longrepr[-1]) if o == "skipped" and isinstance(report.longrepr, tuple) else ""
            R[report.nodeid] = [o, why]
        elif report.when == "teardown" and o == "failed":
            R[report.nodeid] = ["error", "teardown"]
    def pytest_sessionfinish(session, exitstatus):
        json.dump({"results": R}, open(os.environ["RUNALL_OUT"], "w"), indent=1, sort_keys=True)
''')


def env_python(venvs, name):
    d = venvs / name
    return d / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def setup(venvs, python_only):
    """Build one virtual environment per file in tools/env with exactly those versions."""
    uv = shutil.which("uv")
    for req in sorted(ENVDIR.glob("py-*.txt")):
        name, d = req.stem, venvs / req.stem
        py = env_python(venvs, name)
        print(f"{name}: building in {d}", flush=True)
        if uv:
            steps = [[uv, "venv", "--quiet", "--python", sys.executable, str(d)],
                     [uv, "pip", "install", "--quiet", "--python", str(py), "-r", str(req)]]
        else:
            steps = [[sys.executable, "-m", "venv", str(d)],
                     [str(py), "-m", "pip", "install", "--quiet", "--disable-pip-version-check", "-r", str(req)]]
        if d.exists(): shutil.rmtree(d)
        for cmd in steps:
            r = subprocess.run(cmd, capture_output=True, text=True)
            if r.returncode:
                print(f"{name}: failed: {(r.stderr or r.stdout).strip()[-400:]}")
                return 3
    if python_only:
        return 0
    web = ROOT / "03_Modules" / WEB
    npm, npx = shutil.which("npm"), shutil.which("npx")
    if not npm or not npx:
        print("web: Node.js with npm is not installed; the browser suite will be reported as cannot_run.")
        return 3
    for cmd in ([npm, "ci", "--no-audit", "--no-fund"], [npx, "playwright", "install", "chromium"]):
        print("web: " + " ".join(pathlib.Path(cmd[0]).name if i == 0 else c for i, c in enumerate(cmd)), flush=True)
        r = subprocess.run(cmd, cwd=web, capture_output=True, text=True)
        if r.returncode:
            print(f"web: failed: {(r.stderr or r.stdout).strip()[-400:]}")
            return 3
    return 0


def ut_child(start, top, out):
    sys.path.insert(0, os.getcwd())
    res = {}

    class Rec(unittest.TextTestResult):
        def addSuccess(self, t): super().addSuccess(t); res.setdefault(t.id(), ["passed", ""])
        def addFailure(self, t, e): super().addFailure(t, e); res[t.id()] = ["failed", ""]
        def addError(self, t, e): super().addError(t, e); res[t.id()] = ["error", str(e[1])[:200]]
        def addSkip(self, t, r): super().addSkip(t, r); res[t.id()] = ["skipped", str(r)]
        def addSubTest(self, t, s, e):
            super().addSubTest(t, s, e)
            if e is not None: res[t.id()] = ["failed", "subtest"]

    suite = unittest.TestLoader().discover(start, top_level_dir=top)
    with open(os.devnull, "w") as null:
        unittest.TextTestRunner(resultclass=Rec, verbosity=0, stream=null).run(suite)
    json.dump({"results": res}, open(out, "w"), indent=1, sort_keys=True)


def last_lines(r, n=1):
    return ((r.stderr or "") + (r.stdout or "")).strip().splitlines()[-n:]


def run_suite(s, work, tmp, venvs, python_only):
    name, mod, wd, envname, kind = s[:5]
    if kind == "manual":
        return {"status": "not_automated"}
    if kind in ("playwright", "npm") and python_only:
        return {"status": "skipped_by_option"}
    if kind == "npm":
        npm = shutil.which("npm")
        cwd = work / mod / wd
        if not npm or not (cwd / "node_modules").exists():
            return {"status": "cannot_run", "detail": ["Node.js packages are missing: run tools/run_all.py --setup"]}
        r = subprocess.run([npm, "run", "typecheck"], cwd=cwd, capture_output=True, text=True)
        return {"status": "ran", "results": {"M02::typecheck": ["passed" if r.returncode == 0 else "failed", "" if r.returncode == 0 else last_lines(r)[0]]}}
    py = env_python(venvs, envname)
    if not py.exists():
        return {"status": "cannot_run", "detail": [f"environment {envname} is missing: run tools/run_all.py --setup"]}
    cwd, out = work / mod / wd, tmp / f"{name}.json"
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    env.pop("PYTHONPATH", None)
    if kind == "pytest":
        (tmp / "runall_rec.py").write_text(PLUGIN, encoding="utf-8")
        paths = ([str(cwd / "src")] if name == "M01" else []) + [str(tmp)]
        env.update(PYTHONPATH=os.pathsep.join(paths), RUNALL_OUT=str(out))
        r = subprocess.run([str(py), "-m", "pytest", "-p", "runall_rec", "-q", "-p", "no:cacheprovider"],
                           cwd=cwd, env=env, capture_output=True, text=True)
    elif kind == "unittest":
        r = subprocess.run([str(py), str(pathlib.Path(__file__).resolve()), "--_ut", s[5], s[6], str(out)],
                           cwd=cwd, env=env, capture_output=True, text=True)
    elif kind == "playwright":
        npx = shutil.which("npx")
        if not npx or not (cwd / "node_modules").exists():
            return {"status": "cannot_run", "detail": ["Node.js packages are missing: run tools/run_all.py --setup"]}
        env.update(PYTHON=str(py), CI="1")
        r = subprocess.run([npx, "playwright", "test", "--reporter=json"], cwd=cwd, env=env, capture_output=True, text=True)
        res = {}

        def walk(x, f=None):
            f = x.get("file", f)
            for sp in x.get("specs", []):
                st = [z["status"] for t in sp["tests"] for z in t["results"]]
                res[f"{sp.get('file', f)} > {sp['title']}"] = ["passed" if st and all(v == "passed" for v in st) else "failed", ""]
            for c in x.get("suites", []):
                walk(c, f)
        try:
            for x in json.loads(r.stdout)["suites"]:
                walk(x)
        except (ValueError, KeyError):
            return {"status": "cannot_run", "detail": last_lines(r)}
        json.dump({"results": res}, open(out, "w"))
    elif kind == "check":
        a = cwd / "all" / "inbox_sequence"
        a.mkdir(parents=True, exist_ok=True)
        for f in cwd.glob("inbox_sequence/*/*.csv"):
            shutil.copy2(f, a / f.name)
        shutil.copy2(cwd / "TradeLaneMap_MODEL.csv", cwd / "all" / "TradeLaneMap_MODEL.csv")
        r = subprocess.run([str(py), "generator/reference_kpis.py", "--data", "all", "--out", "reference_results"],
                           cwd=cwd, env=env, capture_output=True, text=True)
        if r.returncode:
            return {"status": "cannot_run", "detail": last_lines(r)}
        r = subprocess.run([str(py), "generator/reference_sqlite.py", "--data", "all", "--compare", "reference_results/reference_pandas.json"],
                           cwd=cwd, env=env, capture_output=True, text=True)
        last = r.stdout.strip().splitlines()[-1] if r.stdout.strip() else "no output"
        json.dump({"results": {"M07::pandas_vs_sqlite_all_12_kpis_3_months": ["passed" if last == "ALL MATCH" else "failed", last]}}, open(out, "w"))
    if not out.exists():
        return {"status": "cannot_run", "detail": last_lines(r, 2)}
    return {"status": "ran", "results": json.load(open(out))["results"]}


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "--_ut":
        return ut_child(*sys.argv[2:5])
    args = sys.argv[1:]
    python_only = "--python-only" in args
    venvs = pathlib.Path(args[args.index("--venvs") + 1]).resolve() if "--venvs" in args else ROOT / ".venvs"
    report = pathlib.Path(args[args.index("--report") + 1]).resolve() if "--report" in args else None
    if sys.version_info[:2] != (3, 13):
        for s in SUITES:
            print(f"{s[0]:13s} {'not_automated' if s[4] == 'manual' else 'needs Python 3.13'}")
        print(f"This is Python {sys.version.split()[0]}. The kit is verified on Python 3.13. Nothing was run.")
        return 2
    if "--setup" in args:
        code = setup(venvs, python_only)
        print("Setup complete." if code == 0 else "Setup incomplete.")
        return code
    expected = json.load(open(VER / "expected_counts.json", encoding="utf-8"))
    worst, rows = 0, {}
    with tempfile.TemporaryDirectory() as t:
        tmp = pathlib.Path(t)
        work = tmp / "work"
        shutil.copytree(ROOT / "03_Modules", work, ignore=shutil.ignore_patterns("node_modules"))
        nm = ROOT / "03_Modules" / WEB / "node_modules"
        if nm.exists():
            os.symlink(nm, work / WEB / "node_modules", target_is_directory=True)
        print(f"{'suite':13s} {'expected':>8s} {'found':>6s} {'passed':>6s} {'skipped':>7s} {'failed':>6s}  result", flush=True)
        for s in SUITES:
            name = s[0]
            e = expected[name]
            r = run_suite(s, work, tmp, venvs, python_only)
            if r["status"] != "ran":
                code = 0 if r["status"] in ("not_automated", "skipped_by_option") else 3
                worst = max(worst, code)
                rows[name] = {"result": r["status"], "detail": r.get("detail", [])}
                print(f"{name:13s} {e['count']:8d} {'':>6s} {'':>6s} {'':>7s} {'':>6s}  {r['status']} {' '.join(r.get('detail', []))[:100]}", flush=True)
                continue
            res = r["results"]
            ids = sorted(res)
            want = (VER / "test_ids" / f"{name}.txt").read_text(encoding="utf-8").splitlines()
            c = {k: sum(1 for v in res.values() if v[0] == k) for k in ("passed", "skipped", "failed", "error")}
            skipped = {k for k, v in res.items() if v[0] == "skipped"}
            ok = ids == want and c["failed"] == 0 and c["error"] == 0 and skipped <= set(e.get("may_skip", []))
            worst = max(worst, 0 if ok else 1)
            rows[name] = {"result": "OK" if ok else "DIFFERS", "found": len(ids), **c,
                          "missing": sorted(set(want) - set(ids))[:20], "unexpected": sorted(set(ids) - set(want))[:20],
                          "not_passed": sorted(k for k, v in res.items() if v[0] in ("failed", "error"))[:20]}
            print(f"{name:13s} {e['count']:8d} {len(ids):6d} {c['passed']:6d} {c['skipped']:7d} {c['failed'] + c['error']:6d}  {'OK' if ok else 'DIFFERS'}", flush=True)
    verdict = {0: "ALL SUITES MATCH 04_Verification.", 1: "A suite differs or a test failed.", 3: "Incomplete: see cannot_run."}[worst]
    print(verdict)
    if report:
        json.dump({"python": sys.version.split()[0], "verdict": verdict, "exit": worst, "suites": rows},
                  open(report, "w", encoding="utf-8"), indent=1)
    return worst


if __name__ == "__main__":
    sys.exit(main())
