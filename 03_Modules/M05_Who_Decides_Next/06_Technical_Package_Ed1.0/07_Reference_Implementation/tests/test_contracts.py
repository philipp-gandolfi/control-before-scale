"""Contracts: generated schemas match the files; MODEL examples validate; bad data fails."""

import copy
import json
import unittest

from tests.helpers import ROOT, expand

from who_decides import contracts
from who_decides.scenario import replay

EXAMPLES = contracts.examples(replay())


class TestSchemaFiles(unittest.TestCase):

    def test_schema_files_match_generation(self):
        folder = ROOT / "schemas"
        names = sorted(p.name for p in folder.glob("*.schema.json"))
        self.assertEqual(names, sorted(f"{n}.v1.schema.json" for n in contracts.CONTRACTS))
        for name in contracts.CONTRACTS:
            self.assertEqual((folder / f"{name}.v1.schema.json").read_text(encoding="utf-8"),
                             contracts.schema_text(name), name)

    def test_schemas_are_valid_json_with_draft(self):
        for name in contracts.CONTRACTS:
            doc = json.loads(contracts.schema_text(name))
            self.assertEqual(doc["$schema"], "https://json-schema.org/draft/2020-12/schema")


class TestExamples(unittest.TestCase):

    def test_contract_examples_validate(self):
        for name, items in EXAMPLES.items():
            self.assertTrue(items, name)
            for item in items:
                self.assertEqual(contracts.validate(item, contracts.CONTRACTS[name]), [], name)

    def test_jsonschema_cross_check(self):
        try:
            import jsonschema
        except ImportError:  # pragma: no cover - optional package
            self.skipTest("jsonschema not installed")
        for name, items in EXAMPLES.items():
            for item in items:
                jsonschema.validate(item, contracts.schema_document(name))

    def test_example_counts(self):
        self.assertEqual({k: len(v) for k, v in EXAMPLES.items()},
                         {"quote_version": 3, "order_receipt": 3, "order_acceptance": 1, "shipment": 1,
                          "leg_evidence": 7, "task": 4, "handover": 2, "customer_notice": 5,
                          "invoice_event_release": 2, "roster_row": 23, "desk_calendar": 2, "channel": 9})


def _bad(name, path, value):
    item = copy.deepcopy(EXAMPLES[name][0])
    target = item
    for key in path[:-1]:
        target = target[key]
    if value is DELETE:
        del target[path[-1]]
    else:
        target[path[-1]] = value
    return name, item


DELETE = object()


@expand
class TestInvalidData(unittest.TestCase):
    """Each broken instance fails with the expected message fragment."""

    CASES = [
        ("missing_required", *_bad("shipment", ["owner"], DELETE), "missing owner"),
        ("unexpected_property", *_bad("task", ["priority"], "high"), "unexpected priority"),
        ("wrong_type", *_bad("quote_version", ["version"], "3"), "expected integer"),
        ("boolean_is_not_integer", *_bad("invoice_event_release", ["amount_usd"], True), "expected integer"),
        ("below_minimum", *_bad("quote_version", ["version"], 0), "below 1"),
        ("enum_violation", *_bad("customer_notice", ["kind"], "MARKETING"), "not in"),
        ("pattern_violation", *_bad("handover", ["sent_at"], "2027-02-01 14:10"), "does not match"),
        ("empty_id", *_bad("order_receipt", ["receipt_id"], ""), "shorter than 1"),
        ("nested_item_error", *_bad("shipment", ["legs", 0, "mode"], "rail"), "$.legs[0].mode"),
        ("nested_object_missing", *_bad("handover", ["checklist", "deputy"], DELETE), "missing deputy"),
        ("null_not_allowed", *_bad("task", ["due"], None), "expected string"),
        ("date_pattern", *_bad("quote_version", ["valid_through"], "21.01.2027"), "does not match"),
    ]

    def check(self, name, item, fragment):
        errors = contracts.validate(item, contracts.CONTRACTS[name])
        self.assertTrue(errors, name)
        self.assertTrue(any(fragment in e for e in errors), errors)

    def test_number_type(self):
        self.assertEqual(contracts.validate(1.5, {"type": "number"}), [])
        self.assertTrue(contracts.validate("x", {"type": "number"}))

    def test_schema_without_type(self):
        self.assertEqual(contracts.validate({"a": 1}, {"properties": {"a": {"type": "integer"}}}), [])


if __name__ == "__main__":
    unittest.main()
