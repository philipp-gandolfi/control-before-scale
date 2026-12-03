"""Working files: generated from one source, byte-identical wherever they are copied."""

import csv
import io
import tempfile
import unittest
from pathlib import Path

from tests.helpers import ROOT

from who_decides.export import build_files, write_files

FILES = build_files()
KIT_COPY = ROOT.parent / "05_Working_Files"


def rows(name):
    text = FILES[name].decode("utf-8-sig")
    return list(csv.reader(io.StringIO(text)))


class TestWorkingFiles(unittest.TestCase):

    def test_working_files_match_generation(self):
        """D-03: the kit's copies equal a fresh generation, byte for byte."""
        if not KIT_COPY.exists():  # pragma: no cover - only outside the packaged kit
            self.skipTest("05_Working_Files is not next to the reference implementation")
        on_disk = {p.name: p.read_bytes() for p in KIT_COPY.glob("*.csv")}
        self.assertEqual(sorted(on_disk), sorted(FILES))
        for name, data in FILES.items():
            self.assertEqual(on_disk[name], data, name)

    def test_seventeen_files(self):
        self.assertEqual(len(FILES), 17)

    def test_excel_friendly_encoding(self):
        for name, data in FILES.items():
            self.assertTrue(data.startswith("﻿".encode("utf-8")), name)
            self.assertIn(b"\r\n", data, name)

    def test_matrix_has_fifteen_rows(self):
        table = rows("Decision_Rights_Matrix.csv")
        self.assertEqual(len(table) - 1, 15)
        self.assertEqual(table[0][6], "Your limit")

    def test_blank_roster_is_blank(self):
        for line in rows("Roster_Blank.csv")[1:]:
            self.assertEqual(line[2:6], ["", "", "", ""])

    def test_trace_has_every_step(self):
        self.assertEqual(len(rows("MODEL_Shipment_Trace.csv")) - 1, 42)

    def test_acceptance_cases_are_open(self):
        self.assertEqual({line[-1] for line in rows("Acceptance_Cases.csv")[1:]}, {"OPEN"})

    def test_profiles_and_worksheet_cover_25(self):
        self.assertEqual(len(rows("Job_Profile_Mapping.csv")) - 1, 25)
        self.assertEqual(len(rows("Job_Evaluation_Worksheet.csv")) - 1, 25)

    def test_value_arithmetic_wording(self):
        table = {line[0]: line[3] for line in rows("Value_Model_Arithmetic.csv")[1:]}
        self.assertEqual(table, {"A1": "$1,500 a month", "A2": "200 minutes a week", "A3": "about $13,000 once"})

    def test_write_files(self):
        with tempfile.TemporaryDirectory() as folder:
            written = write_files(Path(folder) / "out")
            self.assertEqual(len(written), 17)
            self.assertEqual(written[0].read_bytes(), FILES[written[0].name])


if __name__ == "__main__":
    unittest.main()
