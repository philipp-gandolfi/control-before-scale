"""Three paths, one business evidence. MODEL data only."""

from __future__ import annotations

import dataclasses
import unittest
from datetime import datetime, timezone

from handoff_home import Canon, evidence_id, normalize_observation, parity_fields, parity_hash
from handoff_home.journey import ORDER, PICKUP_FIXTURES, fixture
from handoff_home.normalize import EXCLUDED_FROM_PARITY, PARITY_FIELDS, PARITY_RATIONALE
from handoff_home.timefmt import TimeError, iso_z, parse_compact, parse_iso, readable_utc


class ParityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.canon = Canon()
        cls.pickup = cls.canon.timeline_event("T09")
        cls.observed = {}
        for path, relative in PICKUP_FIXTURES.items():
            data = fixture(relative)
            cls.observed[path] = normalize_observation(data["envelope"], data["payload"], cls.canon)

    def test_three_paths_share_one_parity_hash(self) -> None:
        hashes = {path: parity_hash(ORDER, obs) for path, obs in self.observed.items()}
        self.assertEqual(len(set(hashes.values())), 1, hashes)
        fields = parity_fields(ORDER, self.observed["native"])
        expected = {
            "org_id": "ORG-MODEL-RHEIN", "namespace": "PO", "customer_order_id": "PO-MODEL-8801",
            "booking_ref": self.pickup["booking_ref"], "leg_id": self.pickup["leg_id"], "equipment_id": "MODU4400018",
            "kind": self.pickup["kind"], "place": self.pickup["place"], "classifier": self.pickup["classifier"],
            "occurred_at": self.pickup["at"], "source": self.pickup["source"],
        }
        self.assertEqual(fields, expected)

    def test_parity_excludes_transport_identity(self) -> None:
        self.assertEqual(tuple(PARITY_RATIONALE), PARITY_FIELDS)
        self.assertFalse(set(EXCLUDED_FROM_PARITY) & set(PARITY_FIELDS))
        self.assertEqual(len({obs.transport_message_id for obs in self.observed.values()}), 3)
        base = self.observed["api_edi"]
        renamed = dataclasses.replace(base, transport_message_id="ANOTHER-ID", path="portal", path_ref="X")
        self.assertEqual(parity_hash(ORDER, renamed), parity_hash(ORDER, base))
        moved = dataclasses.replace(base, place="MODEL-OTHER-YARD")
        self.assertNotEqual(parity_hash(ORDER, moved), parity_hash(ORDER, base))

    def test_offset_and_compact_times_normalize_to_utc_minute(self) -> None:
        expected = parse_iso(self.pickup["at"])
        for obs in self.observed.values():
            self.assertEqual(obs.occurred_at, expected)
        self.assertEqual(parse_compact("202701130710", "+01:00"), expected)
        self.assertEqual(parse_compact("202701130610", "Z"), expected)
        self.assertEqual(iso_z(parse_iso("2027-01-13T07:10:00+01:00")), "2027-01-13T06:10:00Z")
        for bad, reason in (("2027-01-13T06:10", "TIME_WITHOUT_ZONE"), ("", "TIME_MISSING"), (None, "TIME_MISSING"),
                            ("soon", "TIME_UNREADABLE")):
            with self.assertRaises(TimeError) as caught:
                parse_iso(bad)
            self.assertEqual(caught.exception.reason, reason)
        for value, zone, reason in (("202701130610", None, "TIME_WITHOUT_ZONE"), ("2027011306", "UTC", "TIME_UNREADABLE"),
                                    ("202701130610", "CET", "TIME_WITHOUT_ZONE")):
            with self.assertRaises(TimeError) as caught:
                parse_compact(value, zone)
            self.assertEqual(caught.exception.reason, reason)

    def test_readable_utc_follows_ap_style(self) -> None:
        cases = {
            "2027-01-12T07:15:04Z": "Jan. 12, 2027, 7:15 a.m. UTC",
            "2027-01-13T07:00:00Z": "Jan. 13, 2027, 7 a.m. UTC",
            "2027-02-04T18:40:00Z": "Feb. 4, 2027, 6:40 p.m. UTC",
            "2027-03-01T12:00:00Z": "March 1, 2027, noon UTC",
            "2027-09-30T00:00:00Z": "Sept. 30, 2027, midnight UTC",
        }
        for iso, text in cases.items():
            self.assertEqual(readable_utc(parse_iso(iso)), text)
        self.assertEqual(readable_utc(datetime(2027, 1, 13, 6, 10, tzinfo=timezone.utc)), "Jan. 13, 2027, 6:10 a.m. UTC")

    def test_pickup_evidence_id_matches_canon(self) -> None:
        derived = evidence_id(ORDER, self.pickup["leg_id"], "MODU4400018", self.pickup["kind"],
                              self.pickup["classifier"], self.pickup["place"], self.pickup["at"])
        self.assertEqual(derived, self.pickup["evidence_id"])
        self.assertEqual(self.canon.parameter("evidence_id_hex_length"), len(derived) - 3)


if __name__ == "__main__":
    unittest.main()
