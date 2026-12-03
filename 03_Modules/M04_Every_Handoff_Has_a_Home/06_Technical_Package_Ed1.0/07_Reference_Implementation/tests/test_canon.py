"""The canon is the single source. These tests fail when anything drifts from it."""

from __future__ import annotations

import copy
import importlib
import re
import unittest
from pathlib import Path

import build_all
from handoff_home import Canon, HandoffHome, normalize_observation
from handoff_home.journey import ORDER, ORDER_FIXTURE, confirm_booking, fixture, readback_record, submit
from handoff_home.timefmt import parse_iso, readable_utc

ROOT = Path(__file__).resolve().parents[1]
UTC_ISO = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z$")
AP_TIME = re.compile(r"(?:Jan\.|Feb\.|March|April|May|June|July|Aug\.|Sept\.|Oct\.|Nov\.|Dec\.) [0-9]{1,2}, [0-9]{4}, "
                     r"(?:[0-9]{1,2}(?::[0-9]{2})? [ap]\.m\.|noon|midnight) UTC")
ISO_IN_TEXT = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z")


def copy_files() -> list[Path]:
    return sorted((ROOT / "copy").glob("*.md")) + sorted((ROOT / "copy" / "templates").glob("*.md"))


def outside_code(text: str) -> str:
    return re.sub(r"```.*?```", "", text, flags=re.S)


class CanonTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.canon = Canon()

    def test_route_is_contiguous_and_places_exist(self) -> None:
        legs = self.canon["route"]["legs"]
        order = self.canon["case"]["order"]
        places = self.canon["case"]["places"]
        self.assertEqual(legs[0]["from"], order["pickup_place"])
        self.assertEqual(legs[-1]["to"], order["delivery_place"])
        for before, after in zip(legs, legs[1:]):
            self.assertEqual(before["to"], after["from"])
        for leg in legs:
            self.assertEqual(self.canon.partner_leg(leg["assigned_partner"]), leg["leg_id"])
            for event in leg["events"]:
                self.assertIn(self.canon.expected_place(leg["leg_id"], event["kind"], order), places)
        stations = [s["place"] for s in self.canon["route"]["stations"]]
        self.assertEqual(stations, [legs[0]["from"]] + [leg["to"] for leg in legs])
        self.assertEqual([s["n"] for s in self.canon["route"]["stations"] if s["in_first_proof"]], [1])

    def test_partners_desks_and_roles_exist(self) -> None:
        roles = set(self.canon["access"]["kinward_roles"])
        self.assertEqual({leg["desk"] for leg in self.canon["route"]["legs"]} - roles, set())
        for spec in self.canon["work_items"]["kinds"].values():
            self.assertIn(spec["owner"], roles | {"leg_desk"})
            self.assertIn(spec["deputy"], roles | {"leg_desk"})
        for holders in self.canon["access"]["decision_rights"].values():
            self.assertEqual(set(holders) - roles, set())
        self.assertEqual(self.canon["messages"]["defs"]["role"]["enum"], list(self.canon["access"]["kinward_roles"]))
        organizations = set(self.canon["case"]["organizations"])
        for contact in self.canon["access"]["contacts"].values():
            self.assertIn(contact["org_id"], organizations)
        self.assertEqual(set(self.canon["channels"]["customer_intake"]) - organizations, set())
        self.assertEqual(set(self.canon["channels"]["partner_paths"]), set(self.canon.legs))
        for partner in self.canon["case"]["partners"].values():
            self.assertIn(partner["leg"], self.canon.legs)
        for slot in self.canon["labels"]["slots"].values():
            self.assertIn(slot["technical_id"], organizations | set(self.canon["case"]["partners"]))
        for case in self.canon["cases"]["cases"]:
            self.assertIn(case["owner"], roles)

    def test_timeline_is_utc_and_fits_the_route(self) -> None:
        events = self.canon["timeline"]["events"]
        self.assertEqual([e["at"] for e in events], sorted(e["at"] for e in events))
        bookings = {e["booking_ref"]: e for e in events if e["what"] == "booking_confirmed"}
        order = self.canon["case"]["order"]
        for event in events:
            self.assertRegex(event["at"], UTC_ISO)
            if event["what"] == "booking_confirmed":
                self.assertEqual(self.canon.partner_leg(event["partner_id"]), event["leg_id"])
            if event["what"] == "event":
                booking = bookings[event["booking_ref"]]
                self.assertEqual(booking["leg_id"], event["leg_id"])
                self.assertEqual(booking["partner_id"], event["source"])
                self.assertIn(event["kind"], self.canon.kinds_for_leg(event["leg_id"]))
                self.assertEqual(event["place"], self.canon.expected_place(event["leg_id"], event["kind"], order))
        self.assertEqual(self.canon.timeline_event("T02")["at"] > self.canon.timeline_event("T01")["at"], True)
        self.assertLess(self.canon.timeline_event("T02")["at"], self.canon.timeline_event("T05")["at"])

    def test_first_proof_points_to_the_timeline(self) -> None:
        promises = self.canon["promises"]
        saved, picked = promises["first_proof"]
        self.assertEqual(self.canon.timeline_event(saved["timeline_ref"])["what"], "readback_matched")
        pickup = self.canon.timeline_event(picked["timeline_ref"])
        self.assertEqual((pickup["leg_id"], pickup["kind"], pickup["place"]), ("truck", "pickup_completed",
                                                                               "KAISERAUGST-YARD"))
        self.assertEqual(promises["pilot_published"], [saved["publication"], picked["publication"]])
        self.assertTrue(pickup["at"] < promises["card"]["frozen_at"] < self.canon.timeline_event("T10")["at"])
        self.assertEqual(self.canon.customer_label(picked["publication"]), picked["label"])

    def test_fixtures_agree_with_canon(self) -> None:
        listed = [item["file"] for item in self.canon["fixtures"]["fixtures"]]
        on_disk = sorted(str(p.relative_to(ROOT)) for p in (ROOT / "fixtures").glob("*/*.json"))
        self.assertEqual(sorted(listed), on_disk)
        for item in self.canon["fixtures"]["fixtures"]:
            data = fixture(item["file"])
            self.assertEqual(data["mark"], "MODEL")
            if not item["timeline_ref"]:
                continue
            event = self.canon.timeline_event(item["timeline_ref"])
            if item["kind"] == "order":
                envelope = data["envelope"]
                self.assertEqual((envelope["channel"], envelope["verified_org"], envelope["transport_message_id"],
                                  envelope["received_at"]),
                                 (event["channel"], event["org_id"], event["transport_message_id"], event["at"]))
                continue
            obs = normalize_observation(data["envelope"], data["payload"], self.canon)
            self.assertEqual((obs.leg_id, obs.kind, obs.place, obs.classifier, obs.authenticated_source,
                              obs.booking_ref, obs.occurred_at),
                             (event["leg_id"], event["kind"], event["place"], event["classifier"], event["source"],
                              event["booking_ref"], parse_iso(event["at"])))
        home = HandoffHome()
        outcomes = []
        for item in self.canon["fixtures"]["fixtures"]:
            if item["kind"] == "order":
                result = submit(home, item["file"])
            else:
                result = home.ingest(fixture(item["file"])["envelope"], fixture(item["file"])["payload"])
            outcome = result.disposition if result.disposition in ("created", "copy", "amendment", "verified",
                                                                  "coalesced", "planned") else \
                f"{result.disposition}:{result.reason}"
            outcomes.append((item["file"], outcome))
            if item["file"] == ORDER_FIXTURE:
                home.record_readback(readback_record(home))
                confirm_booking(home, "T05")
        self.assertEqual(outcomes, [(item["file"], item["expect"]) for item in self.canon["fixtures"]["fixtures"]])
        home.close()

    def test_generated_files_are_current(self) -> None:
        files = build_all.generate(self.canon)
        self.assertEqual(build_all.stale(files), [])

    def test_every_case_and_gap_names_existing_tests(self) -> None:
        names = []
        for case in self.canon["cases"]["cases"]:
            self.assertTrue(case["tests"], case["id"])
            names += case["tests"]
        for gap in self.canon["gaps"]["gaps"]:
            names += [gap["gap_test"], *gap["fix_tests"]]
        for item in self.canon["gaps"]["limits_closed"]:
            names += item["tests"]
        for name in names:
            module, cls, method = name.rsplit(".", 2)
            self.assertTrue(callable(getattr(getattr(importlib.import_module(module), cls), method)), name)
        case_ids = {case["id"] for case in self.canon["cases"]["cases"]}
        gap_ids = {gap["id"] for gap in self.canon["gaps"]["gaps"]}
        for gap in self.canon["gaps"]["gaps"]:
            self.assertEqual(set(gap["cases"]) - case_ids, set(), gap["id"])
        for case in self.canon["cases"]["cases"]:
            self.assertEqual(set(case["gaps"]) - gap_ids, set(), case["id"])

    def test_copy_follows_the_style_rules(self) -> None:
        for path in copy_files():
            text = path.read_text(encoding="utf-8")
            self.assertNotRegex(text, "[\u2013\u2014]", f"{path.name} uses a dash character")
            prose = outside_code(text)
            self.assertNotRegex(prose, r"\S - \S", f"{path.name} uses a hyphen as a dash")

    def test_copy_times_and_ids_come_from_canon(self) -> None:
        moments = [e["at"] for e in self.canon["timeline"]["events"]] + [self.canon["promises"]["card"]["frozen_at"]]
        allowed_readable = {readable_utc(parse_iso(at)) for at in moments}
        allowed_iso = set(moments)
        for item in self.canon["fixtures"]["fixtures"]:
            allowed_iso |= set(ISO_IN_TEXT.findall((ROOT / item["file"]).read_text(encoding="utf-8")))
        pickup = self.canon.timeline_event("T09")
        rendered = sorted((ROOT / "copy").glob("*.md"))
        self.assertEqual(len(rendered), len(list((ROOT / "copy" / "templates").glob("*.md"))))
        for path in rendered:
            text = path.read_text(encoding="utf-8")
            self.assertEqual(set(AP_TIME.findall(text)) - allowed_readable, set(), path.name)
            self.assertEqual(set(ISO_IN_TEXT.findall(text)) - allowed_iso, set(), path.name)
            self.assertEqual(set(re.findall(r"EV-[0-9A-F]{12}", text)) - {pickup["evidence_id"]}, set(), path.name)
            self.assertEqual(set(re.findall(r"PO-MODEL-[0-9]+", text)) - {ORDER.customer_order_id}, set(), path.name)
        part_a = (ROOT / "copy" / "part_a_customer_prospectus.md").read_text(encoding="utf-8")
        for event_id in ("T02", "T09"):
            self.assertIn(readable_utc(parse_iso(self.canon.timeline_event(event_id)["at"])), part_a)
        self.assertIn(pickup["evidence_id"], part_a)

    def test_customer_pages_mark_all_company_labels_and_card(self) -> None:
        labels = self.canon["labels"]
        text = (ROOT / "copy" / "part_a_customer_prospectus.md").read_text(encoding="utf-8")
        pages = text.split("<!-- page -->")
        self.assertEqual(len(pages), self.canon["package"]["prospectus_pages"] // 2)
        for entry in labels["slots"].values():
            self.assertIn(entry["label"], text)
            for page in (page for page in pages if entry["label"] in page):
                self.assertIn(labels["mark"], page)
                self.assertIn(labels["disclaimer"], page)
        card = next(section for section in text.split("```") if section.lstrip().startswith(labels["mark"]))
        self.assertIn(labels["disclaimer"], card)
        self.assertNotIn(self.canon["case"]["order"]["display_number"]["value"] or "EO-MODEL-", text)

    def test_lookups_refuse_unknown_values(self) -> None:
        with self.assertRaises(KeyError):
            self.canon.leg_event("truck", "gated_out")
        with self.assertRaises(KeyError):
            self.canon.timeline_event("T99")
        self.assertEqual(self.canon.leg_alias(" Rail "), "rail")
        self.assertEqual(self.canon.partner_alias("trk-model-unknown"), "TRK-MODEL-UNKNOWN")
        self.assertEqual(self.canon.place_alias("Somewhere yard"), "SOMEWHERE YARD")
        self.assertIsNone(self.canon.partner_leg("TRK-MODEL-UNKNOWN"))
        self.assertFalse(self.canon.customer_channel_allowed("ORG-MODEL-UNKNOWN", "edi"))
        self.assertIsNone(self.canon.may_view("CON-MODEL-RHEIN-IT", "shipping_view"))

    def test_release_check_fails_while_labels_are_missing(self) -> None:
        missing = Canon()
        missing.data = copy.deepcopy(self.canon.data)
        for slot in missing.data["labels"]["slots"].values():
            slot["label"] = None
        files = build_all.generate(missing)
        problems = build_all.release_problems(missing, files)
        self.assertIn("label missing: shipper", problems)
        self.assertIn("placeholder left in copy/part_a_customer_prospectus.md", problems)
        filled = Canon()
        filled.data = copy.deepcopy(self.canon.data)
        for slot in filled.data["labels"]["slots"].values():
            slot["label"] = "Model Label Inc."
        self.assertEqual(build_all.release_problems(filled), [])


if __name__ == "__main__":
    unittest.main()
