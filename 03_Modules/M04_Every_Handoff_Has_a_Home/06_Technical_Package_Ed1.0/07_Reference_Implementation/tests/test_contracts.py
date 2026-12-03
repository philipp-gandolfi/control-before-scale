"""Every message the store produces validates against its generated JSON Schema."""

from __future__ import annotations

import copy
import json
import unittest
from pathlib import Path

from handoff_home import Canon, HandoffHome
from handoff_home.contracts import SUPPORTED_KEYWORDS, SchemaError, export_messages, keywords_in, validate
from handoff_home.journey import ORDER, full_journey, ingest, submit

ROOT = Path(__file__).resolve().parents[1]


def load_schemas() -> dict[str, dict]:
    schemas = {}
    for path in sorted((ROOT / "schemas").glob("*.schema.json")):
        schema = json.loads(path.read_text(encoding="utf-8"))
        schemas[schema["title"]] = schema
    return schemas


def journey_with_exceptions() -> HandoffHome:
    home = full_journey(HandoffHome())
    submit(home, "fixtures/orders/portal_rhein_PORTAL-MODEL-12_amendment.json")
    submit(home, "fixtures/orders/email_rhein_MAIL-MODEL-88.json", verified_org="ORG-MODEL-OTHER")
    ingest(home, "fixtures/evidence/pickup_wrong_facility_PU-PORTAL-7.json")
    for hour in range(1, 4):
        home.note_feed("FEED-MODEL-BARGE", "fail", at=f"2027-01-14T0{hour}:00:00Z", affected=(ORDER,))
    return home


class ContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.canon = Canon()
        cls.schemas = load_schemas()
        home = journey_with_exceptions()
        cls.messages = export_messages(home)
        home.close()

    def test_every_message_has_a_generated_schema(self) -> None:
        names = [m["name"] for m in self.canon["messages"]["messages"]]
        self.assertEqual(sorted(self.schemas), sorted(names))
        for name, schema in self.schemas.items():
            self.assertEqual(schema["properties"]["message"], {"const": name})
            self.assertEqual(schema["$schema"], "https://json-schema.org/draft/2020-12/schema")

    def test_schemas_use_supported_keywords_only(self) -> None:
        for name, schema in self.schemas.items():
            self.assertEqual(keywords_in(schema) - SUPPORTED_KEYWORDS, set(), name)
        with self.assertRaises(SchemaError):
            validate({}, {"oneOf": [{"type": "object"}]})

    def test_validator_edge_cases(self) -> None:
        self.assertEqual(keywords_in(True), set())
        self.assertNotEqual(validate([], {"type": "array", "minItems": 1}), [])
        self.assertEqual(validate([1, "two"], {"type": "array"}), [])
        self.assertNotEqual(validate(True, {"type": "integer"}), [], "a boolean is not an integer")
        spec = copy.deepcopy(self.canon["messages"])
        spec["messages"][0]["body"]["properties"]["channel"] = "no_such_definition"
        from handoff_home.contracts import build_schemas

        with self.assertRaises(SchemaError):
            build_schemas(spec)
        held = [m for m in self.messages if m["message"] == "order.technical_receipt.v1"
                and m["body"]["disposition"] == "held"]
        self.assertEqual([m["body"]["reason"] for m in held], ["CHANNEL_NOT_SUPPORTED"])
        self.assertNotIn("order", held[0])

    def test_full_journey_messages_validate(self) -> None:
        produced = {m["message"] for m in self.messages}
        self.assertEqual(produced, set(self.schemas), "the journey exercises every contract")
        for message in self.messages:
            self.assertEqual(validate(message, self.schemas[message["message"]]), [], message["message"])

    def _evidence(self) -> dict:
        return copy.deepcopy(next(m for m in self.messages if m["message"] == "handoff.evidence.v1"))

    def bad_variants(self) -> list[tuple[str, dict]]:
        variants = []
        local = self._evidence()
        local["body"]["occurred_at"] = "2027-01-13T07:10:00+01:00"
        variants.append(("local time", local))
        missing = self._evidence()
        del missing["body"]["evidence_id"]
        variants.append(("missing field", missing))
        extra = self._evidence()
        extra["body"]["invoice_ref"] = "INV-MODEL-300"
        variants.append(("extra field", extra))
        classifier = self._evidence()
        classifier["body"]["classifier"] = "MAYBE"
        variants.append(("unknown classifier", classifier))
        org = self._evidence()
        org["order"]["org_id"] = "org-model-rhein"
        variants.append(("bad order key", org))
        wrong_type = self._evidence()
        wrong_type["body"]["status"] = 1
        variants.append(("wrong type", wrong_type))
        incident = copy.deepcopy(next(m for m in self.messages if m["message"] == "feed.incident.v1"))
        incident["body"]["failures"] = 0
        variants.append(("below minimum", incident))
        incident = copy.deepcopy(incident)
        incident["body"]["failures"] = 3
        incident["body"]["affected_orders"] = ["PO-MODEL-8801"]
        variants.append(("array item type", incident))
        name = self._evidence()
        name["message"] = "handoff.evidence.v2"
        variants.append(("wrong message name", name))
        return variants

    def test_bad_messages_are_refused(self) -> None:
        schema = self.schemas
        for label, message in self.bad_variants():
            target = schema["feed.incident.v1"] if "failures" in message["body"] else schema["handoff.evidence.v1"]
            self.assertNotEqual(validate(message, target), [], label)

    def test_validator_agrees_with_jsonschema_when_installed(self) -> None:
        try:
            import jsonschema
        except ImportError:
            self.skipTest("jsonschema is not installed; the offline validator stands alone")
        samples = [(m, self.schemas[m["message"]]) for m in self.messages]
        for _, message in self.bad_variants():
            name = "feed.incident.v1" if "failures" in message["body"] else "handoff.evidence.v1"
            samples.append((message, self.schemas[name]))
        for message, schema in samples:
            ours = validate(message, schema) == []
            theirs = jsonschema.Draft202012Validator(schema).is_valid(message)
            self.assertEqual(ours, theirs, message["message"])


if __name__ == "__main__":
    unittest.main()
