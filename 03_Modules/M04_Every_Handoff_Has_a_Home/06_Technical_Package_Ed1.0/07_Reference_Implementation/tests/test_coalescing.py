"""One physical event, one evidence ID, one customer notice. MODEL data only."""

from __future__ import annotations

import unittest

from handoff_home import HandoffHome
from handoff_home.journey import ORDER, ORDER_FIXTURE, PICKUP_FIXTURES, confirm_booking, ingest, readback_record, submit

CONFLICT = "fixtures/evidence/pickup_conflicting_actual_PU-EDI-2.json"


class FakeChannel:
    """A downstream channel that deduplicates on the retry token."""

    def __init__(self) -> None:
        self.deliveries: list[str] = []

    def send(self, token: str, message: dict) -> None:
        self.deliveries.append(token)

    @property
    def visible(self) -> list[str]:
        return sorted(set(self.deliveries))


class CoalescingTests(unittest.TestCase):
    def setUp(self) -> None:
        self.home = HandoffHome()
        submit(self.home, ORDER_FIXTURE)
        self.home.record_readback(readback_record(self.home))
        confirm_booking(self.home, "T05")
        self.pickup = self.home.canon.timeline_event("T09")

    def tearDown(self) -> None:
        self.home.close()

    def test_same_pickup_on_three_paths_publishes_once(self) -> None:
        results = [ingest(self.home, PICKUP_FIXTURES[path]) for path in ("portal", "api_edi", "native")]
        self.assertEqual([r.disposition for r in results], ["verified", "coalesced", "coalesced"])
        self.assertEqual({r.evidence_id for r in results}, {self.pickup["evidence_id"]})
        self.assertEqual(len(self.home.evidence()), 1)
        milestones = [row for row in self.home.outbox() if row["publication_kind"] == "milestone"]
        self.assertEqual(len(milestones), 1)
        channel = FakeChannel()
        self.home.dispatch(channel.send, now="2027-01-13T06:30:00Z")
        self.assertEqual(len(channel.visible), 2, "Saved and Picked up, nothing more")
        self.assertEqual(self.home.dispatch(channel.send, now="2027-01-13T06:31:00Z"), [])

    def test_each_observation_is_kept_for_audit(self) -> None:
        for path in ("portal", "api_edi", "native"):
            ingest(self.home, PICKUP_FIXTURES[path])
        rows = {row["path"]: row for row in self.home.observations()}
        self.assertEqual(set(rows), {"portal", "api_edi", "native"})
        self.assertEqual({row["transport_message_id"] for row in rows.values()},
                         {"PU-PORTAL-1", "PU-EDI-1", "PU-NATIVE-1"})
        self.assertEqual({row["path_ref"] for row in rows.values()},
                         {"PRT-MODEL-5521", "IFT-MODEL-000452", "NTV-MODEL-77101"})
        self.assertEqual({row["evidence_id"] for row in rows.values()}, {self.pickup["evidence_id"]})
        self.assertEqual([rows[p]["disposition"] for p in ("portal", "api_edi", "native")],
                         ["accepted", "coalesced", "coalesced"])
        self.assertIn("07:10", rows["portal"]["occurred_at_raw"])
        self.assertIn("06:10:27", rows["native"]["occurred_at_raw"])

    def test_conflicting_actual_is_held_for_operations(self) -> None:
        ingest(self.home, PICKUP_FIXTURES["portal"])
        result = ingest(self.home, CONFLICT)
        self.assertEqual((result.disposition, result.reason), ("held", "CONFLICTING_ACTUAL"))
        item = self.home.work_items(kind="CONFLICTING_ACTUAL")[0]
        self.assertEqual(item["owner_role"], "basel_export_desk")
        view = self.home.shipping_view("CON-MODEL-RHEIN-SHIP", ORDER)
        self.assertEqual([m["occurred_at"] for m in view["milestones"]], [self.pickup["at"]])
        self.assertEqual(len([r for r in self.home.outbox() if r["publication_kind"] == "milestone"]), 1)
        echo = ingest(self.home, CONFLICT, transport_message_id="PU-EDI-2-RESENT")
        self.assertEqual((echo.disposition, echo.reason), ("coalesced", "CONFLICTING_ACTUAL"))
        self.assertEqual(len(self.home.work_items(kind="CONFLICTING_ACTUAL")), 1)

    def test_exact_replay_is_a_duplicate(self) -> None:
        first = ingest(self.home, PICKUP_FIXTURES["api_edi"])
        replay = ingest(self.home, PICKUP_FIXTURES["api_edi"], received_at="2027-01-13T06:40:00Z")
        self.assertEqual(replay.disposition, "duplicate")
        self.assertEqual(replay.evidence_id, first.evidence_id)
        self.assertEqual(len(self.home.observations()), 1)

    def test_reused_partner_message_id_with_new_content_is_held(self) -> None:
        ingest(self.home, PICKUP_FIXTURES["api_edi"])
        from handoff_home.journey import fixture

        data = fixture(PICKUP_FIXTURES["api_edi"])
        result = self.home.ingest(data["envelope"], {**data["payload"], "event_datetime": "202701130655"})
        self.assertEqual((result.disposition, result.reason), ("held", "TRANSPORT_ID_REUSED"))
        self.assertEqual(len(self.home.evidence()), 1)
        self.assertEqual(self.home.work_items(kind="TRANSPORT_ID_REUSED")[0]["customer_order_id"], "PO-MODEL-8801")


if __name__ == "__main__":
    unittest.main()
