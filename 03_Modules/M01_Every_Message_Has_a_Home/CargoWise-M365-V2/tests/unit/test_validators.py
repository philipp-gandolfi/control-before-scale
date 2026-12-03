"""Domain validators beyond the 64 rejecting cases of Appendix D."""

import copy
from collections.abc import Callable
from typing import Any

import pytest
from pydantic import ValidationError

from emh.domain import validators
from emh.domain.model import WorkItem


def test_history_must_be_a_chain(make_item: Callable[..., WorkItem]) -> None:
    broken = [
        {"at": "2026-11-30T15:00:00+00:00", "from": "new", "to": "assigned", "fact": "owner_assigned"},
        {"at": "2026-11-30T15:01:00+00:00", "from": "waiting_on_them", "to": "waiting_on_them", "fact": "not_yet"},
    ]
    item = make_item(state="assigned", history=broken[:1]).to_obj()
    item["history"] = broken
    assert "history is not a chain" in validators.workitem_domain(item)
    with pytest.raises(ValidationError, match="chain"):
        WorkItem.from_obj(item)


def test_template_checks(template: dict[str, Any]) -> None:
    t = copy.deepcopy(template)
    t["calendar"].update(opens="17:00", closes="08:00")
    t["areas"].append(dict(t["areas"][0]))
    t["categories"].append(dict(t["categories"][0]))
    t["archive"]["move_to_archive_after_days"] = {"until_edocs": 730, "after_edocs": 800}
    t["quotes"]["on_expiry"]["move_to"] = "25 Lost"
    errors = validators.template_domain(t)
    assert {
        "opens is not before closes",
        "area codes not unique",
        "category codes not unique",
        "archive after eDocs is longer than before",
        "quote expiry target is not in the template",
    } <= set(errors)
    t = copy.deepcopy(template)
    t["calendar"]["time_zone"] = "Mars/Olympus"
    assert "unknown zone" in validators.template_domain(t)


def test_config_checks() -> None:
    cfg = {
        "calendar": {"time_zone": "America/Chicago", "opens": "09:00", "closes": "08:00"},
        "mailboxes": [{"code": "OCEAN-IMPORT-HOU01"}, {"code": "OCEAN-IMPORT-HOU01"}],
    }
    assert validators.config_domain(cfg) == ["opens is not before closes", "mailbox codes not unique"]
    cfg["calendar"]["time_zone"] = "Nowhere/Zone"
    assert "unknown zone" in validators.config_domain(cfg)


def test_scorecard_week_and_window(examples: dict[str, Any], catalog: dict[str, Any]) -> None:
    s = copy.deepcopy(examples["scorecard.v1"])
    s["week"] = "2026-W48"
    assert "week and window disagree" in validators.scorecard_domain(s, catalog)
    s = copy.deepcopy(examples["scorecard.v1"])
    s["rows"][0]["denominator"] = 4
    s["rows"][0]["numerator"] = 1
    catalog_strict = copy.deepcopy(catalog)
    catalog_strict["metrics"][0]["min_group"] = 10
    s["rows"][0]["denominator"] = 6
    assert any("below its minimum group" in e for e in validators.scorecard_domain(s, catalog_strict))


def test_need_match() -> None:
    validators.need_match(r"^a[0-9]$", "a1", "x")
    with pytest.raises(ValueError, match="nope"):
        validators.need_match(r"^a[0-9]$", "a12", "nope")
