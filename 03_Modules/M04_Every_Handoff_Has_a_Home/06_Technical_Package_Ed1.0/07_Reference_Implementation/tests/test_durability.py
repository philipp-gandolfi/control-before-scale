"""Restarts, replays, failures before commit and resends. MODEL data only."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from handoff_home import HandoffHome
from handoff_home.identity import notice_token
from handoff_home.journey import (
    ORDER,
    ORDER_FIXTURE,
    PICKUP_FIXTURES,
    confirm_booking,
    first_proof,
    ingest,
    readback_record,
    submit,
)
from handoff_home.store import InjectedFailure

TABLES = ("orders", "transport_receipts", "readbacks", "customer_receipts", "bookings", "evidence", "observations",
          "milestones", "outbox", "work_items")


class SimulatedCrash(RuntimeError):
    pass


class DurabilityTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "model.sqlite"

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def _counts(self, home: HandoffHome) -> dict[str, int]:
        return {table: home.store.one(f"SELECT COUNT(*) AS n FROM {table}")["n"] for table in TABLES}

    def _ready_for_pickup(self) -> HandoffHome:
        home = HandoffHome(self.path)
        submit(home, ORDER_FIXTURE)
        home.record_readback(readback_record(home))
        confirm_booking(home, "T05")
        return home

    def test_restart_and_replay_add_nothing(self) -> None:
        home = first_proof(HandoffHome(self.path))
        before, view = self._counts(home), home.shipping_view("CON-MODEL-RHEIN-SHIP", ORDER)
        home.close()

        restarted = HandoffHome(self.path)
        self.assertEqual(submit(restarted, ORDER_FIXTURE).disposition, "duplicate")
        self.assertTrue(restarted.record_readback(readback_record(restarted)).authorized)
        for relative in PICKUP_FIXTURES.values():
            self.assertEqual(ingest(restarted, relative).disposition, "duplicate")
        self.assertEqual(self._counts(restarted), before)
        self.assertEqual(restarted.shipping_view("CON-MODEL-RHEIN-SHIP", ORDER), view)
        restarted.close()

    def test_failure_after_evidence_rolls_back_evidence_and_outbox(self) -> None:
        home = self._ready_for_pickup()
        home.store.fail_at.add("ingest.after_evidence")
        with self.assertRaises(InjectedFailure):
            ingest(home, PICKUP_FIXTURES["portal"])
        home.close()
        home = HandoffHome(self.path)
        self.assertEqual((home.evidence(), home.observations()), ([], []))
        self.assertEqual(len(home.outbox()), 1, "only the receipt notice")
        self.assertEqual(ingest(home, PICKUP_FIXTURES["portal"]).disposition, "verified")
        self.assertEqual(len(home.outbox()), 2)
        home.close()

    def test_failure_after_outbox_rolls_back_both(self) -> None:
        home = self._ready_for_pickup()
        home.store.fail_at.add("ingest.after_outbox")
        with self.assertRaises(InjectedFailure):
            ingest(home, PICKUP_FIXTURES["api_edi"])
        self.assertEqual(self._counts(home)["milestones"], 0)
        self.assertEqual(self._counts(home)["evidence"], 0)
        self.assertEqual(len(home.outbox()), 1)
        home.store.fail_at.clear()
        self.assertEqual(ingest(home, PICKUP_FIXTURES["api_edi"]).disposition, "verified")
        self.assertEqual(self._counts(home)["milestones"], 1)
        self.assertEqual(len(home.outbox()), 2)
        home.close()

    def test_failure_before_receipt_commit_publishes_nothing(self) -> None:
        home = HandoffHome(self.path)
        home.store.fail_at.add("intake.before_receipt")
        with self.assertRaises(InjectedFailure):
            submit(home, ORDER_FIXTURE)
        self.assertEqual((home.orders(), home.receipts()), ([], []))
        home.store.fail_at.clear()
        self.assertEqual(submit(home, ORDER_FIXTURE).disposition, "created")
        for point in ("readback.after_receipt", "readback.after_outbox"):
            home.store.fail_at = {point}
            with self.assertRaises(InjectedFailure):
                home.record_readback(readback_record(home))
            self.assertEqual(self._counts(home)["customer_receipts"], 0)
            self.assertEqual(self._counts(home)["readbacks"], 0)
            self.assertEqual(home.outbox(), [])
        home.store.fail_at = set()
        self.assertTrue(home.record_readback(readback_record(home)).authorized)
        self.assertEqual(len(home.outbox()), 1)
        home.close()

    def test_retry_token_is_stable_and_downstream_dedupes(self) -> None:
        home = first_proof(HandoffHome(self.path), ("portal",))
        pickup_token = notice_token(ORDER, "milestone", "truck:pickup_completed:MODU4400018")
        self.assertIn(pickup_token, [row["token"] for row in home.outbox()])
        deliveries: list[str] = []

        def crash_after_pickup(token: str, message: dict) -> None:
            deliveries.append(token)
            self.assertEqual(message["body"]["token"], token)
            if token == pickup_token:
                raise SimulatedCrash("process died after the channel accepted the notice")

        with self.assertRaises(SimulatedCrash):
            home.dispatch(crash_after_pickup, now="2027-01-13T06:30:00Z")
        home.close()

        home = HandoffHome(self.path)
        resent = home.dispatch(lambda token, message: deliveries.append(token), now="2027-01-13T06:31:00Z")
        self.assertEqual(resent, [pickup_token], "only the unconfirmed notice is sent again")
        self.assertEqual(deliveries.count(pickup_token), 2)
        self.assertEqual(len(set(deliveries)), 2, "a channel that deduplicates on the token shows two notices")
        row = [r for r in home.outbox() if r["token"] == pickup_token][0]
        self.assertEqual(row["attempts"], 2)
        self.assertIsNotNone(row["dispatched_at"])
        self.assertEqual(home.dispatch(lambda token, message: deliveries.append(token), now="2027-01-13T06:32:00Z"), [])
        home.close()

    def test_deferred_pickup_and_saved_publish_together_on_retry(self) -> None:
        home = HandoffHome(self.path)
        self.addCleanup(home.close)
        submit(home, ORDER_FIXTURE)
        confirm_booking(home, "T05")
        pickup = ingest(home, PICKUP_FIXTURES["api_edi"])
        self.assertEqual(home.outbox(), [])

        home.store.fail_at.add("readback.after_outbox")
        with self.assertRaises(InjectedFailure):
            home.record_readback(readback_record(home))
        self.assertEqual(home.outbox(), [])
        view = home.shipping_view("CON-MODEL-RHEIN-SHIP", ORDER)
        self.assertIsNone(view["saved"])
        self.assertEqual(view["milestones"], [])
        self.assertEqual(home.evidence(ORDER)[0]["evidence_id"], pickup.evidence_id)

        home.store.fail_at.clear()
        self.assertTrue(home.record_readback(readback_record(home)).authorized)
        self.assertEqual([row["publication_kind"] for row in home.outbox()], ["customer_receipt", "milestone"])


if __name__ == "__main__":
    unittest.main()
