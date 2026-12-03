"""Finding C-04 (Logbuch v20): the reference followed Python's own rules for patterns and dates where the contract
means the portable ones (JSON Schema: ECMA-262 patterns, RFC 3339 dates). Each facet failed on C2 v1.

1. key builders accepted a final line break (`re.match` with `$`)
2. window IDs accepted a final line break and digits outside ASCII (`\\d`)
3. the schema layer let a final line break pass every pattern that ends in `$` (`re.search`), where pydantic refused
4. `date` and `date-time` accepted forms RFC 3339 does not allow (`fromisoformat`), and the two layers disagreed
"""

import copy
import datetime as dt
import re
import typing
from typing import Any

import pytest
from pydantic import BaseModel, ValidationError

from emh import contracts
from emh.domain import keys, model, timestamps, window
from emh.domain.enums import CategoryCode, QuoteStage
from emh.domain.errors import DomainError

WI = "7f87e27e-a2f5-4bc9-a4b2-bf6d7fa50201"
BAD_DIGITS = "\u0662\u0660\u0662\u0666"  # Arabic-Indic 2026


@pytest.mark.parametrize(
    ("build", "code"),
    [
        (lambda: keys.category_id(WI + "\n", 0, CategoryCode.W1), "bid.workitem"),
        (lambda: keys.list_create_id(WI + "\n"), "bid.workitem"),
        (lambda: keys.quote_reminder_id("Q-1\n", 7), "bid.quote"),
        (lambda: keys.quote_reminder_end_id("Q-1\n", dt.date(2026, 12, 18)), "bid.quote"),
        (lambda: keys.template_folder_id("ocean-import-clerk\n", area="10"), "bid.template"),
        (lambda: keys.template_folder_id("ocean-import-clerk", client="CUS-KEL\n"), "bid.client"),
        (lambda: keys.template_folder_id("ocean-import-clerk", client="CUS-KEL", purpose="po\n"), "bid.purpose"),
        (lambda: keys.template_category_id("ocean-import-clerk\n", CategoryCode.W1), "bid.template"),
        (lambda: keys.edocs_attach_id("S900000010\n", "0" * 64), "bid.edocs"),
        (lambda: keys.edocs_attach_id("S900000010", "0" * 64 + "\n"), "bid.edocs"),
    ],
)
def test_c04_key_builders_refuse_a_final_line_break(build: Any, code: str) -> None:
    with pytest.raises(DomainError) as err:
        build()
    assert err.value.code == code


def test_c04_key_builders_still_take_the_clean_values() -> None:
    assert keys.quote_reminder_id("Q-1", 7) == "quote:Q-1|reminder:7"
    assert keys.edocs_attach_id("S900000010", "0" * 64) == f"job:S900000010|doc:{'0' * 64}"


@pytest.mark.parametrize(
    "value",
    [
        "2026-W49@America/Chicago\n",
        "2026-11-30@America/Chicago\n",
        f"{BAD_DIGITS}-W49@America/Chicago",
        f"{BAD_DIGITS}-11-30@America/Chicago",
        "\uff12\uff10\uff12\uff16-W49@America/Chicago",  # full-width digits
    ],
)
def test_c04_window_ids_refuse_line_breaks_and_digits_outside_ascii(value: str) -> None:
    with pytest.raises(DomainError) as err:
        window.parse(value)
    assert err.value.code == "window.format"


def test_c04_window_ids_still_parse() -> None:
    w = window.parse("2026-W49@America/Chicago")
    assert w is not None and w.first_day == dt.date(2026, 11, 30)


# ------------------------------------------------------------------ facet 3: patterns as ECMA-262 reads them


def test_c04_a_final_line_break_fails_a_schema_pattern(examples: dict[str, Any]) -> None:
    for name in ("action.v1", "action.v1#scorecard"):
        good = examples[name]
        assert contracts.schema_errors("action.v1", good) == []
        for field in ("business_id", "window_id"):
            bad = copy.deepcopy(good)
            bad["key"][field] += "\n"
            assert f"/key/{field} pattern" in contracts.schema_errors("action.v1", bad), (name, field)


@pytest.mark.parametrize(
    ("pattern", "text", "matches"),
    [
        ("^a$", "a", True),
        ("^a$", "a\n", False),  # ECMA-262 `$` without the m flag is the end of input (EM13 G-F14, checked in Node)
        ("^a$", "a\r", False),
        ("^a$", "a\u2028", False),
        ("^.$", "x", True),
        ("^.$", "\r", False),
        ("^.$", "\u2028", False),
        ("^a|b$", "b\n", False),
        ("^[$]$", "$", True),
        (r"^\$$", "$", True),
        (r"^a\|b$", "a|b", True),
        ("^(?!99)[0-9]{2}$", "98", True),
        ("^(?!99)[0-9]{2}$", "99", False),
        ("^[^a$]$", "b", True),
        ("^[^a$]$", "$", False),
    ],
)
def test_c04_ecma_pattern_semantics(pattern: str, text: str, matches: bool) -> None:
    assert (re.search(contracts.python_pattern(pattern), text) is not None) is matches


@pytest.mark.parametrize(
    "pattern", [r"^\d$", r"^\w$", r"^\bx$", r"^[\s]$", r"^\S$", "^(?<n>a)$", r"^\p{L}$", "^a\\", "^[]a]$", "^[^]a]$"]
)
def test_c04_engine_dependent_constructs_are_refused(pattern: str) -> None:
    with pytest.raises(ValueError, match="C-04"):
        contracts.python_pattern(pattern)


def _model_patterns() -> list[str]:
    found: list[str] = []
    for obj in vars(model).values():
        if isinstance(obj, type) and issubclass(obj, BaseModel):
            for f in obj.model_fields.values():
                found.extend(str(m.pattern) for m in f.metadata if getattr(m, "pattern", None))
                for arg in typing.get_args(f.annotation):
                    for m in getattr(arg, "__metadata__", ()):
                        if getattr(m, "pattern", None):
                            found.append(str(m.pattern))
    found.extend(model.BID_PATTERNS.values())
    return found


def test_c04_every_pattern_of_both_layers_means_the_same_in_every_engine() -> None:
    schema_patterns = contracts.all_patterns()
    assert len(schema_patterns) >= 50
    for p in [*schema_patterns, *_model_patterns()]:
        contracts.python_pattern(p)  # raises on \s, \d, \w, \b, `.` outside a class, named groups (C-04)


def test_c04_business_ids_are_printable_ascii_in_both_layers(examples: dict[str, Any]) -> None:
    for business_id in (f"workitem:{WI}\ufeff|wait:0|cat:W1", "quote:Q-1\u00e9|reminder:7", "quote:Q-1 |reminder:7"):
        bad = copy.deepcopy(examples["action.v1"])
        bad["key"]["business_id"] = business_id
        assert "/key/business_id pattern" in contracts.schema_errors("action.v1", bad), business_id
        with pytest.raises(ValidationError) as err:
            model.parse("action.v1", bad)
        assert any(e["loc"][-1] == "business_id" for e in err.value.errors()), business_id


# ------------------------------------------------------------------ facet 4: RFC 3339, the same in both layers

GOOD_TIMES = (
    "2026-11-30T09:00:00-06:00",
    "2026-11-30T15:00:00Z",
    "2026-11-30t15:00:00z",
    "2026-11-30T09:00:00.5-06:00",
    "2026-11-30T09:00:00.123456+00:00",
    "2026-11-30T09:00:00+05:45",
    "2026-11-30T09:00:00+05:59",
    "2026-11-30T09:00:00-09:30",
)
BAD_TIMES = (
    "20261130T090000+0000",
    "2026-11-30T09:00:00+0000",
    "2026-11-30 09:00:00+00:00",
    "2026-11-30T09:00+00:00",
    "2026-11-30T09:00:00",
    "2026-11-30T09:00:00+00",
    "2026-11-30T09:00:00.1234567+00:00",
    "2026-11-30T23:59:60Z",
    "2026-11-31T09:00:00Z",
    "2026-11-30T09:00:00Z\n",
    f"{BAD_DIGITS}-11-30T09:00:00Z",
    "2026-11-30T24:00:00Z",
    "2026-11-30T09:00:00+24:00",
    "2026-11-30T09:00:00+05:60",
)


@pytest.mark.parametrize("value", GOOD_TIMES)
def test_c04_rfc3339_date_times_pass_both_layers(value: str, examples: dict[str, Any]) -> None:
    ev = dict(examples["event.v1"], occurred_at=value)
    assert contracts.check("event.v1", ev) == []
    expected = dt.datetime.fromisoformat(value.upper().replace("Z", "+00:00"))  # an oracle outside the profile
    parsed = timestamps.parse_date_time(value)
    assert parsed == expected and parsed.utcoffset() == expected.utcoffset()
    assert model.parse("event.v1", ev).occurred_at == expected  # type: ignore[attr-defined]


@pytest.mark.parametrize("value", BAD_TIMES)
def test_c04_other_date_times_fail_both_layers(value: str, examples: dict[str, Any]) -> None:
    ev = dict(examples["event.v1"], occurred_at=value)
    assert "/occurred_at format" in contracts.schema_errors("event.v1", ev)
    with pytest.raises(ValidationError):
        model.parse("event.v1", ev)
    with pytest.raises(DomainError) as err:
        timestamps.parse_date_time(value)
    assert err.value.code == "time.format"


@pytest.mark.parametrize("value", ["20261130", "2026-W49-1", "2026-334", "2026-11-30\n", "2026-02-30", f"{BAD_DIGITS}-11-30"])
def test_c04_dates_are_rfc3339_full_dates(value: str) -> None:
    with pytest.raises(DomainError) as err:
        timestamps.parse_date(value)
    assert err.value.code == "time.format"
    assert not contracts.format_ok("date", value)
    assert timestamps.parse_date("2026-11-30") == dt.date(2026, 11, 30) and contracts.format_ok("date", "2026-11-30")


def test_c04_timestamps_refuse_what_is_not_text() -> None:
    for value in (20261130, None, 1.5):
        with pytest.raises(DomainError) as err:
            timestamps.parse_date_time(value)
        assert err.value.code == "time.type"
        with pytest.raises(DomainError):
            timestamps.parse_date(value)
    assert contracts.format_ok("date-time", 5) and contracts.format_ok("date", 5)  # a format applies to strings only


def test_c04_the_mirror_writes_times_as_before(examples: dict[str, Any]) -> None:
    for name in ("event.v1", "workitem.v1", "action.v1", "workitem.v1#phone"):
        inst = examples[name]
        assert model.parse(name.split("#")[0], inst).to_obj() == inst, name  # the same text, field for field


def test_c04_python_values_pass_through_the_mirror_unchanged() -> None:
    """Only text goes through the RFC 3339 profile; a date or an aware time built in Python stays as it is, and pydantic's
    strict check decides (mutation run 1 of C2 v2)."""
    at = dt.datetime(2026, 11, 30, 9, 0, tzinfo=dt.timezone(dt.timedelta(hours=-6)))
    d = model.Delivery(mailbox_code="OCEAN-IMPORT-HOU01", immutable_id_hash="0" * 64, received_at=at)
    assert d.received_at == at and d.received_at.utcoffset() == dt.timedelta(hours=-6)
    q = model.Quote(stage=QuoteStage.OPEN, valid_until=dt.date(2026, 12, 18), reason=None, decided_by=None)
    assert q.valid_until == dt.date(2026, 12, 18)
    with pytest.raises(ValidationError):
        model.Delivery(mailbox_code="OCEAN-IMPORT-HOU01", immutable_id_hash="0" * 64, received_at=dt.datetime(2026, 11, 30, 9))  # noqa: DTZ001 - a naive time is refused


@pytest.mark.parametrize("value", ["\u0663", "\uff13", "a\x00b", "a b", "", "A" * 257, "A" * 242])
def test_em13_g_f15_job_fact_values_are_visible_ascii_and_fit_the_business_id(value: str) -> None:
    with pytest.raises(DomainError):
        keys.job_fact_id("S900000010", "eta", value)


def test_em13_g_f15_job_fact_ids_still_take_the_clean_values() -> None:
    assert keys.job_fact_id("S900000010", "eta", "2026-11-20T14:00") == "job:S900000010|eta:2026-11-20T14:00"
    longest = "A" * (256 - len("S900000010|eta:"))
    assert keys.job_fact_id("S900000010", "eta", longest).endswith(longest)
