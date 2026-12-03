"""Tests of the Touchless Engine (BK06). Run: python -m unittest discover -s tests. All data here is synthetic."""
import csv
import io
import json
import os
import shutil
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

from control_tower.touchless import engine

HERE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")

STEPS = engine.STEPS
CONFIG = {
    "automation_users": ["EADAPTOR", "WORKFLOW"],
    "product_map": {"GC": "GeneralCargo", "PRJ": "Project", "OTH": "Other"},
    "date_format": "%m/%d/%Y",
    "unknown_warn_pct": 5,
}


class Case(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.export = os.path.join(self.tmp, "export")
        self.drops = os.path.join(self.tmp, "drops")
        os.makedirs(self.export)
        os.makedirs(self.drops)
        self.cfg = os.path.join(self.tmp, "config.json")
        with open(self.cfg, "w", encoding="utf-8") as f:
            json.dump(CONFIG, f)

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def write(self, name, header, rows, delimiter=",", bom=False):
        path = os.path.join(self.export, name)
        buf = io.StringIO()
        w = csv.writer(buf, delimiter=delimiter)
        w.writerow(header)
        w.writerows(rows)
        with open(path, "w", newline="", encoding="utf-8-sig" if bom else "utf-8") as f:
            f.write(buf.getvalue())
        return path

    def jobs(self, rows, **kw):
        return self.write("jobs.csv", ["JobRef", "BranchCode", "ProductGroup", "CohortDate", "SkipSteps"], rows, **kw)

    def events(self, rows, **kw):
        return self.write("events.csv", ["JobRef", "Step", "UserCode"], rows, **kw)

    def run_engine(self, jobs, events, week="2026-W49", config=None):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = engine.main(["--jobs", jobs, "--events", events, "--config", config or self.cfg,
                                "--week", week, "--out", self.drops])
        return code, out.getvalue(), err.getvalue()

    def drop_rows(self, name="touchless-2026-49.csv"):
        with open(os.path.join(self.drops, name), newline="", encoding="utf-8") as f:
            return list(csv.reader(f))

    def rate(self, rows, product):
        return next(r[3] for r in rows[1:] if r[2] == product)


def all_steps(ref, user):
    return [[ref, s, user] for s in STEPS]


class TestSample(unittest.TestCase):
    """The synthetic sample week shipped with the kit gives the numbers BK06 prints."""

    def test_sample_week(self):
        tmp = tempfile.mkdtemp()
        try:
            drops = os.path.join(tmp, "drops")
            os.makedirs(drops)
            out = io.StringIO()
            with redirect_stdout(out):
                code = engine.main([
                    "--jobs", os.path.join(HERE, "BK06_SAMPLE_cw1_jobs_2026-W49.csv"),
                    "--events", os.path.join(HERE, "BK06_SAMPLE_cw1_events_2026-W49.csv"),
                    "--config", os.path.join(HERE, "BK06_touchless_config.json"),
                    "--week", "2026-W49", "--out", drops, "--audit", tmp])
            self.assertEqual(code, 0)
            with open(os.path.join(drops, "touchless-2026-49.csv"), newline="", encoding="utf-8") as f:
                rows = list(csv.reader(f))
            got = {r[2]: r[3] for r in rows[1:]}
            self.assertEqual(got, {"All": "80.6", "GeneralCargo": "83.3", "Project": "31.3"})
            self.assertIn("Project: 6.3% of the steps have no evidence", out.getvalue())
        finally:
            shutil.rmtree(tmp)


class TestRules(Case):
    def test_header_is_frozen(self):
        code, _, _ = self.run_engine(self.jobs([["J1", "HOU-01", "GC", "12/01/2026", ""]]),
                                     self.events(all_steps("J1", "EADAPTOR")))
        self.assertEqual(code, 0)
        self.assertEqual(self.drop_rows()[0], ["Week", "BranchCode", "Product", "TouchlessPct", "SourceFile"])

    def test_all_automated_is_100(self):
        self.run_engine(self.jobs([["J1", "HOU-01", "GC", "12/01/2026", ""]]),
                        self.events(all_steps("J1", "eadaptor")))
        rows = self.drop_rows()
        self.assertEqual(self.rate(rows, "All"), "100.0")
        self.assertEqual(self.rate(rows, "GeneralCargo"), "100.0")

    def test_a_person_makes_the_step_manual(self):
        ev = all_steps("J1", "EADAPTOR") + [["J1", "Rate", "USER07"]]
        self.run_engine(self.jobs([["J1", "HOU-01", "GC", "12/01/2026", ""]]), self.events(ev))
        self.assertEqual(self.rate(self.drop_rows(), "All"), "87.5")

    def test_missing_evidence_never_counts_as_touchless(self):
        ev = [r for r in all_steps("J1", "EADAPTOR") if r[1] != "Invoice"]
        ev.append(["J1", "Status", ""])
        self.run_engine(self.jobs([["J1", "HOU-01", "GC", "12/01/2026", ""]]), self.events(ev))
        self.assertEqual(self.rate(self.drop_rows(), "All"), "75.0")

    def test_skip_steps_leave_the_denominator(self):
        ev = [r for r in all_steps("J1", "EADAPTOR") if r[1] != "Customs data"]
        self.run_engine(self.jobs([["J1", "HOU-01", "GC", "12/01/2026", "Customs data"]]), self.events(ev))
        self.assertEqual(self.rate(self.drop_rows(), "All"), "100.0")

    def test_project_is_never_folded_into_all(self):
        jobs = [["J1", "HOU-01", "GC", "12/01/2026", ""], ["J2", "HOU-01", "PRJ", "12/01/2026", ""]]
        ev = all_steps("J1", "EADAPTOR") + all_steps("J2", "USER03")
        self.run_engine(self.jobs(jobs), self.events(ev))
        rows = self.drop_rows()
        self.assertEqual(self.rate(rows, "All"), "100.0")
        self.assertEqual(self.rate(rows, "Project"), "0.0")

    def test_other_counts_in_all_but_not_in_general_cargo(self):
        jobs = [["J1", "HOU-01", "GC", "12/01/2026", ""], ["J2", "HOU-01", "OTH", "12/01/2026", ""]]
        ev = all_steps("J1", "EADAPTOR") + all_steps("J2", "USER03")
        self.run_engine(self.jobs(jobs), self.events(ev))
        rows = self.drop_rows()
        self.assertEqual(self.rate(rows, "All"), "50.0")
        self.assertEqual(self.rate(rows, "GeneralCargo"), "100.0")

    def test_no_project_jobs_leaves_the_cell_blank(self):
        self.run_engine(self.jobs([["J1", "HOU-01", "GC", "12/01/2026", ""]]), self.events(all_steps("J1", "WORKFLOW")))
        self.assertEqual(self.rate(self.drop_rows(), "Project"), "")

    def test_only_the_requested_week_counts(self):
        jobs = [["J1", "HOU-01", "GC", "12/01/2026", ""], ["J2", "HOU-01", "GC", "12/08/2026", ""]]
        ev = all_steps("J1", "EADAPTOR") + all_steps("J2", "USER03")
        self.run_engine(self.jobs(jobs), self.events(ev))
        self.assertEqual(self.rate(self.drop_rows(), "All"), "100.0")

    def test_empty_week_still_writes_the_branch(self):
        code, out, _ = self.run_engine(self.jobs([["J1", "HOU-01", "GC", "12/08/2026", ""]]),
                                       self.events(all_steps("J1", "EADAPTOR")))
        self.assertEqual(code, 0)
        rows = self.drop_rows()
        self.assertEqual([r[2] for r in rows[1:]], ["All", "GeneralCargo", "Project"])
        self.assertTrue(all(r[3] == "" for r in rows[1:]))
        self.assertIn("No job has a CohortDate", out)

    def test_never_overwrite(self):
        j = self.jobs([["J1", "HOU-01", "GC", "12/01/2026", ""]])
        e = self.events(all_steps("J1", "EADAPTOR"))
        self.run_engine(j, e)
        self.run_engine(j, e)
        self.assertTrue(os.path.exists(os.path.join(self.drops, "touchless-2026-49.csv")))
        self.assertTrue(os.path.exists(os.path.join(self.drops, "touchless-2026-49_v2.csv")))
        self.assertTrue(os.path.exists(os.path.join(self.export, "touchless-2026-49_v2-audit.csv")))

    def test_outputs_hold_no_job_reference(self):
        self.run_engine(self.jobs([["SECRET-REF-1", "HOU-01", "GC", "12/01/2026", ""]]),
                        self.events(all_steps("SECRET-REF-1", "EADAPTOR")))
        for folder in (self.drops, self.export):
            for name in os.listdir(folder):
                if name.startswith("touchless-"):
                    with open(os.path.join(folder, name), encoding="utf-8") as f:
                        self.assertNotIn("SECRET-REF-1", f.read())

    def test_semicolon_and_bom(self):
        code, _, _ = self.run_engine(
            self.jobs([["J1", "HOU-01", "GC", "2026-12-01", ""]], delimiter=";", bom=True),
            self.events(all_steps("J1", "EADAPTOR"), delimiter=";", bom=True))
        self.assertEqual(code, 0)
        self.assertEqual(self.rate(self.drop_rows(), "All"), "100.0")


class TestStops(Case):
    def test_unmapped_product_stops_and_writes_nothing(self):
        code, _, err = self.run_engine(self.jobs([["J1", "HOU-01", "NEW", "12/01/2026", ""]]),
                                       self.events(all_steps("J1", "EADAPTOR")))
        self.assertEqual(code, 2)
        self.assertIn("NEW", err)
        self.assertEqual(os.listdir(self.drops), [])

    def test_unknown_step_stops(self):
        code, _, err = self.run_engine(self.jobs([["J1", "HOU-01", "GC", "12/01/2026", ""]]),
                                       self.events([["J1", "Booking", "EADAPTOR"]]))
        self.assertEqual(code, 2)
        self.assertIn("Booking", err)

    def test_duplicate_job_stops(self):
        jobs = [["J1", "HOU-01", "GC", "12/01/2026", ""], ["J1", "HOU-01", "GC", "12/01/2026", ""]]
        code, _, _ = self.run_engine(self.jobs(jobs), self.events(all_steps("J1", "EADAPTOR")))
        self.assertEqual(code, 2)

    def test_audit_must_not_go_to_the_drop_folder(self):
        j = self.jobs([["J1", "HOU-01", "GC", "12/01/2026", ""]])
        e = self.events(all_steps("J1", "EADAPTOR"))
        err = io.StringIO()
        with redirect_stdout(io.StringIO()), redirect_stderr(err):
            code = engine.main(["--jobs", j, "--events", e, "--config", self.cfg, "--week", "2026-W49",
                                "--out", self.drops, "--audit", self.drops])
        self.assertEqual(code, 2)
        self.assertEqual(os.listdir(self.drops), [])


class TestWeeksAndRounding(unittest.TestCase):
    def test_week_53_exists_in_2026_only(self):
        self.assertEqual(engine.parse_week("2026-W53"), (2026, 53))
        with self.assertRaises(engine.InputError):
            engine.parse_week("2025-W53")

    def test_week_format(self):
        with self.assertRaises(engine.InputError):
            engine.parse_week("2026-49")

    def test_last_full_week(self):
        from datetime import date
        self.assertEqual(engine.last_full_week(date(2026, 12, 7)), (2026, 49))
        self.assertEqual(engine.last_full_week(date(2027, 1, 6)), (2026, 53))

    def test_half_up(self):
        self.assertEqual(engine.pct(5, 16), "31.3")
        self.assertEqual(engine.pct(1, 8), "12.5")
        self.assertEqual(engine.pct(1, 3), "33.3")
        self.assertEqual(engine.pct(2, 3), "66.7")
        self.assertEqual(engine.pct(0, 0), "")


class V4(Case):
    def sample(self, *extra):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = engine.main(["--jobs", os.path.join(HERE, "BK06_SAMPLE_cw1_jobs_2026-W49.csv"),
                                "--events", os.path.join(HERE, "BK06_SAMPLE_cw1_events_2026-W49.csv"),
                                "--config", os.path.join(HERE, "BK06_touchless_config.json"),
                                "--week", "2026-W49", "--out", self.drops, "--audit", self.export, *extra])
        return code, out.getvalue() + err.getvalue()

    def test_manifest_records_inputs_and_outputs(self):
        code, text = self.sample()
        self.assertEqual(code, 0, text)
        with open(os.path.join(self.export, "touchless-2026-49-manifest.json"), encoding="utf-8") as f:
            m = json.load(f)
        self.assertEqual(m["week"], "2026-W49")
        self.assertEqual(len(m["inputs"]["jobs"]["sha256"]), 64)
        with open(os.path.join(self.drops, "touchless-2026-49.csv"), "rb") as f:
            import hashlib
            self.assertEqual(hashlib.sha256(f.read()).hexdigest(), m["outputs"]["drop"]["sha256"])
        self.assertEqual([x for x in os.listdir(self.drops) if x.endswith(".part")], [])

    def test_second_run_gets_v2_for_all_three(self):
        self.assertEqual(self.sample()[0], 0)
        self.assertEqual(self.sample()[0], 0)
        self.assertTrue(os.path.exists(os.path.join(self.drops, "touchless-2026-49_v2.csv")))
        self.assertTrue(os.path.exists(os.path.join(self.export, "touchless-2026-49_v2-manifest.json")))

    def test_unknown_config_key_is_refused(self):
        with open(self.cfg, "w", encoding="utf-8") as f:
            json.dump(dict(CONFIG, automation_user=["X"]), f)
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = engine.main(["--jobs", os.path.join(HERE, "BK06_SAMPLE_cw1_jobs_2026-W49.csv"),
                                "--events", os.path.join(HERE, "BK06_SAMPLE_cw1_events_2026-W49.csv"),
                                "--config", self.cfg, "--week", "2026-W49", "--out", self.drops])
        self.assertEqual(code, 2)
        self.assertIn("unknown keys ['automation_user']", err.getvalue())
        self.assertEqual(os.listdir(self.drops), [])

    def _broken_write(self, failing_suffix):
        real = engine.write_new

        def broken(path, data, staging):
            if path.endswith(failing_suffix):
                raise OSError(28, "No space left on device")
            real(path, data, staging)
        return real, broken

    def test_a_failed_audit_write_leaves_nothing(self):
        real, engine.write_new = self._broken_write("-audit.csv")
        try:
            code, text = self.sample()
        finally:
            engine.write_new = real
        self.assertEqual(code, 3, text)
        self.assertIn("No space left on device. Nothing was written.", text)
        self.assertEqual(os.listdir(self.drops), [])
        self.assertEqual(os.listdir(self.export), [])

    def test_a_failed_drop_write_removes_audit_and_manifest(self):
        # CT10 finding 3: no manifest may vouch for a drop file that does not exist
        real, engine.write_new = self._broken_write("touchless-2026-49.csv")
        try:
            code, text = self.sample()
        finally:
            engine.write_new = real
        self.assertEqual(code, 3, text)
        self.assertEqual(os.listdir(self.drops), [])
        self.assertEqual(os.listdir(self.export), [])

    def test_manifest_holds_every_warning_and_the_rates(self):
        code, text = self.sample()
        self.assertEqual(code, 0, text)
        with open(os.path.join(self.export, "touchless-2026-49-manifest.json"), encoding="utf-8") as f:
            m = json.load(f)
        joined = " ".join(m["warnings"])
        self.assertIn("6.3% of the steps have no evidence", joined)     # the threshold warning, CT10 finding 3
        self.assertIn("outside 2026-W49", joined)
        self.assertEqual({(r["product"], r["touchless_pct"]) for r in m["rates"]},
                         {("All", "80.6"), ("GeneralCargo", "83.3"), ("Project", "31.3")})
        printed = [line[len("Warning: "):] for line in text.splitlines() if line.startswith("Warning: ")]
        self.assertEqual(printed, m["warnings"])

    def test_no_temporary_file_is_left_anywhere(self):
        self.assertEqual(self.sample()[0], 0)
        for folder in (self.drops, self.export):
            self.assertEqual([x for x in os.listdir(folder) if x.endswith(".part")], [], folder)

    def test_placing_never_replaces_an_existing_file(self):
        target = os.path.join(self.drops, "taken.csv")
        with open(target, "w", encoding="utf-8") as f:
            f.write("first")
        with self.assertRaises(FileExistsError) as refused:
            engine.write_new(target, b"second", self.export)
        self.assertEqual(refused.exception.filename, target)     # the file that was there, not the .part (CT13 N1)
        with open(target, encoding="utf-8") as f:
            self.assertEqual(f.read(), "first")
        self.assertEqual([x for x in os.listdir(self.export) if x.endswith(".part")], [])

    def test_row_ceiling(self):
        old = engine.MAX_ROWS
        engine.MAX_ROWS = 3
        try:
            code, text = self.sample()
        finally:
            engine.MAX_ROWS = old
        self.assertEqual(code, 2)
        self.assertIn("more than 3 rows", text)


if __name__ == "__main__":
    unittest.main()
