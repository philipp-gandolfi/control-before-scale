"""Binding a partner event to the authenticated source, assigned leg, container and agreed facility."""

from __future__ import annotations

import unittest

from handoff_home import HandoffHome
from handoff_home.journey import (
    ORDER,
    ORDER_FIXTURE,
    PICKUP_FIXTURES,
    confirm_booking,
    event_payload,
    fixture,
    ingest,
    ingest_event,
    readback_record,
    submit,
)

SPARE = "fixtures/evidence/pickup_unassigned_source_PU-SPARE-1.json"
SPOOF = "fixtures/evidence/pickup_spoofed_sender_PU-SPOOF-1.json"
WRONG_FACILITY = "fixtures/evidence/pickup_wrong_facility_PU-PORTAL-7.json"
OTHER_CONTAINER = "fixtures/evidence/pickup_other_container_PU-EDI-9.json"
PLANNED = "fixtures/evidence/pickup_planned_PU-PORTAL-PLN.json"


class BindingTests(unittest.TestCase):
    def setUp(self) -> None:
        self.home = HandoffHome()
        submit(self.home, ORDER_FIXTURE)
        self.home.record_readback(readback_record(self.home))
        confirm_booking(self.home, "T05")

    def tearDown(self) -> None:
        self.home.close()

    def _rejected(self, result, reason: str, owner: str) -> dict:
        self.assertEqual((result.disposition, result.reason), ("rejected", reason))
        self.assertIsNone(result.evidence_id)
        self.assertEqual([row["publication_kind"] for row in self.home.outbox()], ["customer_receipt"])
        item = [row for row in self.home.work_items() if row["work_id"] == result.work_id][0]
        self.assertEqual(item["owner_role"], owner)
        return item

    def test_assigned_partner_pickup_at_agreed_facility_verifies(self) -> None:
        result = ingest(self.home, PICKUP_FIXTURES["portal"])
        pickup = self.home.canon.timeline_event("T09")
        self.assertEqual((result.disposition, result.evidence_id), ("verified", pickup["evidence_id"]))
        view = self.home.shipping_view("CON-MODEL-RHEIN-SHIP", ORDER)
        self.assertEqual(view["milestones"], [{
            "label": "Picked up", "leg_id": "truck", "kind": "pickup_completed", "place": "KAISERAUGST-YARD",
            "occurred_at": pickup["at"], "evidence_id": pickup["evidence_id"],
        }])
        self.assertIsNotNone(view["saved"])
        self.assertEqual(len(self.home.outbox()), 2)

    def test_pickup_from_unassigned_trucker_is_rejected(self) -> None:
        item = self._rejected(ingest(self.home, SPARE), "UNAUTHORIZED_SOURCE", "basel_export_desk")
        self.assertEqual(item["deputy_role"], "integration_lead")
        self.assertEqual(self.home.evidence(), [])

    def test_recovery_after_unassigned_source(self) -> None:
        ingest(self.home, SPARE)
        result = ingest(self.home, PICKUP_FIXTURES["api_edi"])
        self.assertEqual(result.disposition, "verified")
        self.assertEqual(len(self.home.shipping_view("CON-MODEL-RHEIN-SHIP", ORDER)["milestones"]), 1)

    def test_payload_source_must_match_authenticated_source(self) -> None:
        self._rejected(ingest(self.home, SPOOF), "SOURCE_MISMATCH", "it")

    def test_pickup_at_another_facility_is_rejected_for_basel_desk(self) -> None:
        item = self._rejected(ingest(self.home, WRONG_FACILITY), "WRONG_PLACE", "basel_export_desk")
        self.assertIn("KAISERAUGST-YARD", item["detail"])
        self.assertIn("MODEL-OTHER-YARD", item["detail"])

    def test_pickup_for_another_container_is_rejected(self) -> None:
        self._rejected(ingest(self.home, OTHER_CONTAINER), "EQUIPMENT_MISMATCH", "basel_export_desk")

    def test_event_on_another_legs_booking_is_rejected(self) -> None:
        barge = ingest_event(self.home, "T09", "api_edi", leg="barge", transport_message_id="MSG-MODEL-LEG-1")
        self._rejected(barge, "LEG_MISMATCH", "integration_lead")
        rail = ingest_event(self.home, "T09", "api_edi", leg="rail", transport_message_id="MSG-MODEL-LEG-2")
        self._rejected(rail, "LEG_MISMATCH", "integration_lead")

    def test_kind_not_in_leg_is_rejected(self) -> None:
        gate_out = ingest_event(self.home, "T09", "api_edi", kind="gated_out", place="USHOU",
                                transport_message_id="MSG-MODEL-KIND-1")
        self._rejected(gate_out, "KIND_NOT_IN_LEG", "integration_lead")
        unknown = ingest_event(self.home, "T09", "api_edi", kind="teleported", transport_message_id="MSG-MODEL-KIND-2")
        self._rejected(unknown, "UNKNOWN_KIND", "integration_lead")

    def test_unknown_classifier_is_rejected(self) -> None:
        result = ingest_event(self.home, "T09", "portal", classifier="Maybe", transport_message_id="MSG-MODEL-CLS-1")
        self._rejected(result, "UNKNOWN_CLASSIFIER", "integration_lead")
        self.assertEqual(self.home.work_items()[0]["kind"], "UNKNOWN_CLASSIFIER")

    def test_unknown_booking_reference_is_unbound(self) -> None:
        result = ingest_event(self.home, "T09", "native", booking_ref="BK-MODEL-NOPE")
        self._rejected(result, "UNBOUND", "integration_lead")
        self.assertIsNone(self.home.observations()[0]["org_id"])

    def test_rejected_pickup_can_be_resent_after_booking(self) -> None:
        home = HandoffHome()
        self.addCleanup(home.close)
        submit(home, ORDER_FIXTURE)
        home.record_readback(readback_record(home))
        rejected = ingest(home, PICKUP_FIXTURES["api_edi"])
        self.assertEqual((rejected.disposition, rejected.reason), ("rejected", "UNBOUND"))
        confirm_booking(home, "T05")

        result = ingest(home, PICKUP_FIXTURES["api_edi"])
        pickup_id = home.canon.timeline_event("T09")["evidence_id"]
        self.assertEqual((result.disposition, result.evidence_id), ("verified", pickup_id))
        self.assertEqual(result.observation_id, rejected.observation_id)
        self.assertEqual(home.work_items(kind="UNBOUND")[0]["status"], "closed")
        view = home.shipping_view("CON-MODEL-RHEIN-SHIP", ORDER)
        self.assertEqual([row["evidence_id"] for row in view["milestones"]], [pickup_id])
        self.assertEqual(len(home.outbox()), 2)

    def test_rejected_wrong_container_can_be_corrected_on_same_message(self) -> None:
        rejected = ingest(self.home, OTHER_CONTAINER)
        self._rejected(rejected, "EQUIPMENT_MISMATCH", "basel_export_desk")
        message = fixture(OTHER_CONTAINER)["envelope"]
        corrected = fixture(PICKUP_FIXTURES["api_edi"])["payload"]

        result = self.home.ingest(message, corrected)
        pickup_id = self.home.canon.timeline_event("T09")["evidence_id"]
        self.assertEqual((result.disposition, result.evidence_id), ("verified", pickup_id))
        self.assertEqual(self.home.ingest(message, corrected).disposition, "duplicate")
        self.assertEqual(self.home.work_items(status="open"), [])
        self.assertEqual(self.home.work_items(kind="EQUIPMENT_MISMATCH")[0]["status"], "closed")
        self.assertEqual(len(self.home.observations()), 1)
        self.assertEqual(len(self.home.outbox()), 2)

    def test_unknown_path_is_rejected(self) -> None:
        envelope, payload = event_payload(self.home.canon, "T09", "api_edi", transport_message_id="MSG-MODEL-FAX-1")
        result = self.home.ingest({**envelope, "path": "fax"}, payload)
        self._rejected(result, "UNKNOWN_PATH", "integration_lead")

    def test_unregistered_path_is_rejected(self) -> None:
        confirm_booking(self.home, "T06")
        result = ingest_event(self.home, "T11", "native")
        self._rejected(result, "PATH_NOT_ALLOWED", "integration_lead")

    def test_planned_pickup_is_stored_without_a_milestone(self) -> None:
        planned = ingest(self.home, PLANNED)
        self.assertEqual(planned.disposition, "planned")
        self.assertEqual(self.home.work_items(), [])
        self.assertEqual(len(self.home.outbox()), 1)
        self.assertEqual(self.home.evidence()[0]["status"], "planned")
        self.assertEqual(self.home.shipping_view("CON-MODEL-RHEIN-SHIP", ORDER)["milestones"], [])
        actual = ingest(self.home, PICKUP_FIXTURES["portal"])
        self.assertEqual(actual.disposition, "verified")
        self.assertNotEqual(actual.evidence_id, planned.evidence_id)
        self.assertEqual(len(self.home.outbox()), 2)

    def test_time_without_zone_is_rejected_with_one_item(self) -> None:
        envelope, payload = event_payload(self.home.canon, "T09", "portal", transport_message_id="MSG-MODEL-TZ-1")
        payload.pop("utc_offset")
        portal = self.home.ingest(envelope, payload)
        self._rejected(portal, "TIME_WITHOUT_ZONE", "integration_lead")
        envelope, payload = event_payload(self.home.canon, "T09", "api_edi", transport_message_id="MSG-MODEL-TZ-2")
        payload["event_tz"] = "local"
        self._rejected(self.home.ingest(envelope, payload), "TIME_WITHOUT_ZONE", "integration_lead")
        envelope, payload = event_payload(self.home.canon, "T09", "api_edi", transport_message_id="MSG-MODEL-TZ-3")
        payload["event_datetime"] = "13.01.2027 06:10"
        self._rejected(self.home.ingest(envelope, payload), "TIME_UNREADABLE", "integration_lead")
        envelope, payload = event_payload(self.home.canon, "T09", "native", transport_message_id="MSG-MODEL-TZ-4")
        payload["EventTimeUTC"] = "yesterday"
        self._rejected(self.home.ingest(envelope, payload), "TIME_UNREADABLE", "integration_lead")
        self.assertEqual(len(self.home.work_items(kind="NORMALIZATION_FAILED")), 4)

    def test_replayed_rejection_opens_no_second_item(self) -> None:
        first = ingest(self.home, WRONG_FACILITY)
        second = ingest(self.home, WRONG_FACILITY)
        self.assertEqual((second.disposition, second.reason), ("rejected", "WRONG_PLACE"))
        self.assertEqual(second.observation_id, first.observation_id)
        self.assertEqual(second.work_id, first.work_id)
        self.assertEqual(len(self.home.work_items()), 1)


if __name__ == "__main__":
    unittest.main()
