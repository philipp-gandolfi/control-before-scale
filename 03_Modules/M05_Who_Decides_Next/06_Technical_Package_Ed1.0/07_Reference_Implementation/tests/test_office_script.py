"""D-06: the Office Script and the Python roster check give the same findings.

Runs the TypeScript file with Node (type stripping, Node 22.6 or later). The
test skips itself on a machine without Node, so the one command stays offline
and dependency-free.
"""

import json
import shutil
import subprocess
import tempfile
import unittest
from datetime import date
from pathlib import Path

from tests.helpers import ROOT
from tests import test_roster

from who_decides.roster import check_rows

SCRIPT = ROOT / "office_scripts" / "check_roster.ts"
DRIVER = """
const fs = require("node:fs");
const input = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
console.log(JSON.stringify(checkRows(input.rows, input.today, input.incompatible)));
"""


def node_findings(rows, today):
    node = shutil.which("node")
    if node is None:
        return None
    with tempfile.TemporaryDirectory() as folder:
        harness = Path(folder) / "harness.cts"
        harness.write_text(SCRIPT.read_text(encoding="utf-8") + "\n" + DRIVER, encoding="utf-8")
        data = Path(folder) / "input.json"
        data.write_text(json.dumps({"rows": rows, "today": today, "incompatible": test_roster.INCOMPATIBLE}),
                        encoding="utf-8")
        result = subprocess.run([node, "--experimental-strip-types", "--no-warnings", str(harness), str(data)],
                                capture_output=True, text=True, timeout=60)
    if result.returncode != 0:  # pragma: no cover - only with an old Node
        return "NODE_ERROR: " + result.stderr.strip()[:300]
    return json.loads(result.stdout)


class TestOfficeScript(unittest.TestCase):

    def test_office_script_parity(self):
        """Every roster-check case gives identical findings in Python and in the Office Script."""
        row, duty = test_roster.row, test_roster.DUTY
        cases = [c[1] for c in test_roster.TestRosterCheck.CASES]
        cases.append([row(), duty, row(mandate="FINANCE_RELEASE", scope="branch:HOU", primary="B", deputy="A",
                                       limit="500"), row(review="2026-12-31", deputy="")])
        for rows in cases:
            expected = check_rows(rows, date(2027, 1, 4), test_roster.INCOMPATIBLE)
            actual = node_findings(rows, "2027-01-04")
            if actual is None:  # pragma: no cover - machine without Node
                self.skipTest("Node is not installed; the parity check runs where Node is available")
            self.assertEqual(actual, expected)

    def test_script_has_the_excel_entry_point(self):
        text = SCRIPT.read_text(encoding="utf-8")
        self.assertIn("function main(workbook: ExcelScript.Workbook)", text)
        self.assertIn('getWorksheet("Roster")', text)

    def test_script_carries_the_same_incompatible_pairs(self):
        text = SCRIPT.read_text(encoding="utf-8")
        for pair in test_roster.INCOMPATIBLE:
            self.assertIn(pair["why"], text)


if __name__ == "__main__":
    unittest.main()
