"""The pre-period baseline from Message Trace (Design 6.2; C6 v2): aggregates only, recipient legs apart from
messages, group expansion apart from deliveries, missing coverage never zero, and no address, subject, IP or message
ID in the output. John Doe (MODEL) and RFC 2606 domains only."""

import datetime as dt
import io
import json
import shutil
from pathlib import Path
from typing import Any

import pytest

from emh.app import cli
from emh.measure import baseline

ROOT = Path(__file__).resolve().parents[2]
BOX = "john.doe@kinward-model.example.org"
OTHER = "jane.roe@kinward-model.example.org"
HEADER = "Received,SenderAddress,RecipientAddress,Subject,Status,ToIP,FromIP,Size,MessageId,MessageTraceId"


def _csv(*rows: str) -> str:
    return "﻿" + "\n".join([HEADER, *rows]) + "\n"


def _row(at: str, sender: str, recipient: str, subject: str, *status_and_message: str, ips: str = ",") -> str:
    status, message = status_and_message
    return f"{at},{sender},{recipient},{subject},{status},{ips},512,<{message}@kelmora.example.net>,t-{message}"


IVO = "ivo@kelmora.example.net"
TRACE = _csv(
    _row("2026-11-02T14:05:00Z", IVO, BOX, "Where is S900000010 (MODEL)", "Delivered", "a1", ips="192.0.2.10,198.51.100.7"),
    _row("2026-11-02T14:05:00Z", IVO, OTHER, "Where is S900000010 (MODEL)", "Delivered", "a1", ips="192.0.2.10,198.51.100.7"),
    _row("2026-11-02T15:00:00Z", "ops@kinward-model.example.org", BOX, "Internal note (MODEL)", "Delivered", "a2"),
    _row("2026-11-02T16:00:00Z", BOX, IVO, "RE: Where is S900000010", "Failed", "a3"),
    _row(
        "2026-11-02T17:00:00Z",
        "news@tidemallow.example.org",
        "hou-team@kinward-model.example.org",
        "News (MODEL)",
        "Expanded",
        "a4",
    ),
    _row("2026-11-02T17:00:00Z", "news@tidemallow.example.org", BOX, "News (MODEL)", "Expanded", "a4"),
    _row("2026-11-03T05:30:00Z", IVO, BOX, "Late evening (MODEL)", "GettingStatus", "a5"),
    _row("2026-11-03T06:30:00Z", IVO, BOX, "Next morning (MODEL)", "Quarantined", "a6"),
    _row("2026-11-03T07:30:00Z", IVO, BOX, "Odd (MODEL)", "Resolved", "a7"),
    _row("not a time", IVO, BOX, "x", "Delivered", "a8"),
    _row("2026-10-30T12:00:00Z", IVO, BOX, "Before the range", "Delivered", "a9"),
    _row("2026-11-02T18:00:00", "a@x.example.com", "b@y.example.com", "Unrelated", "Delivered", "a10"),
)


def _run(text: str = TRACE, **kw: Any) -> dict[str, Any]:
    args = {"mailboxes": {BOX.upper(): "OCEAN-IMPORT-HOU01"}, "teams": {"OCEAN-IMPORT-HOU01": "OCEAN-IMPORT"},
            "internal": frozenset({"kinward-model.example.org"}), "zone_name": "America/Chicago",
            "first": dt.date(2026, 11, 2), "last": dt.date(2026, 11, 4),
            "queried_at": dt.datetime(2026, 11, 5, 12, 0, tzinfo=dt.UTC)} | kw  # fmt: skip
    return baseline.aggregate(baseline.read(text), **args)


def _cell(doc: dict[str, Any], day: str, category: str) -> dict[str, Any]:
    return next(c for c in doc["cells"] if c["day"] == day and c["category"] == category)


def test_messages_legs_and_expansion_are_counted_apart() -> None:
    """November 2 in Houston: a1 (also to Jane Roe, so mixed) and a5 (23:30 CST, status not yet known) from outside, a
    note from a colleague, a failed reply, and a newsletter whose group expansion row is no delivery."""
    doc = _run()
    ext = _cell(doc, "2026-11-02", "inbound_external")
    assert (ext["messages"], ext["legs"], ext["mixed"], ext["expanded"], ext["unknown"]) == (2, 2, 1, 1, 1)
    assert ext["outcomes"] == {"delivered": 1}
    internal = _cell(doc, "2026-11-02", "inbound_internal")
    assert (internal["messages"], internal["outcomes"]) == (1, {"delivered": 1})
    out = _cell(doc, "2026-11-02", "outbound")
    assert (out["messages"], out["mixed"], out["outcomes"]) == (1, 0, {"failed": 1})


def test_the_branch_day_and_statuses_outside_the_known_ones() -> None:
    day3 = _cell(_run(), "2026-11-03", "inbound_external")  # 00:30 and 01:30 CST on November 3
    assert (day3["messages"], day3["legs"], day3["unknown"]) == (2, 2, 0)
    assert day3["outcomes"] == {"other": 1, "quarantined": 1}


def test_coverage_is_listed_and_missing_days_are_not_zero() -> None:
    doc = _run()
    assert doc["coverage"] == {"first": "2026-11-02", "last": "2026-11-04", "days": 3}
    assert sorted({c["day"] for c in doc["cells"]}) == ["2026-11-02", "2026-11-03", "2026-11-04"]  # Oct 30 is missing
    assert _cell(doc, "2026-11-04", "inbound_external")["legs"] == 0  # queried and empty: a real zero
    assert doc["rows"] == {"unreadable_time": 1, "outside_coverage": 1, "not_a_pilot_mailbox": 3}
    assert [c["provisional"] for c in doc["cells"] if c["category"] == "outbound"] == [False, False, True]
    assert doc["additive"] is False and "status_inquiries" in doc["unknown_measures"]


def test_nothing_personal_leaves_the_baseline() -> None:
    text = json.dumps(_run())
    for secret in ("@", "kelmora", "S900000010", "192.0.2.10", "a1", "MODEL", "t-a"):
        assert secret not in text, secret


def test_a_trace_without_its_columns_is_refused() -> None:
    with pytest.raises(baseline.TraceError, match="lacks messageid, status"):
        baseline.read("Received,SenderAddress,RecipientAddress\n2026-11-02T14:05:00Z,a@x.example.com,b@y.example.com\n")
    assert baseline.read(HEADER + "\n") == []


def test_emh_baseline_writes_aggregates_only(tmp_path: Path) -> None:
    copies = (("config.yaml", "config/examples/pilot-hou01.yaml"), ("receiving.yaml", "config/examples/receiving-hou01.yaml"))
    for name, source in copies:
        shutil.copyfile(ROOT / source, tmp_path / name)
    trace = tmp_path / "trace.csv"
    trace.write_text(TRACE, encoding="utf-8")
    argv = ["baseline", "--from-trace", str(trace), "--config", str(tmp_path), "--mailbox", f"OCEAN-IMPORT-HOU01={BOX}",
            "--from", "2026-11-02", "--to", "2026-11-04", "--queried-at", "2026-11-05T06:00:00-06:00"]  # fmt: skip
    buf = io.StringIO()
    assert cli.main(argv, out=buf) == 0
    lines = [json.loads(line) for line in buf.getvalue().splitlines()]
    assert lines[0]["ok"] and lines[0]["format"] == "emh-baseline/1" and len(lines) == 1 + 3 * 3
    assert "trace_sha256" not in lines[0]  # no digest of a file that holds addresses (EM23 G-F105)
    assert all(c["team_code"] == "OCEAN-IMPORT" for c in lines[1:]) and "@" not in buf.getvalue()
    trace.write_text("Received\n2026-11-02T14:05:00Z\n", encoding="utf-8")
    buf = io.StringIO()
    assert cli.main(argv, out=buf) == 1 and "lacks" in json.loads(buf.getvalue())["error"]


def test_g_f102_a_group_expansion_does_not_make_a_message_mixed() -> None:
    trace = _csv(
        _row("2026-11-02T17:00:00Z", IVO, "hou-team@kinward-model.example.org", "Team note (MODEL)", "Expanded", "g1"),
        _row("2026-11-02T17:00:00Z", IVO, BOX, "Team note (MODEL)", "Delivered", "g1"),
    )
    cell = _cell(_run(trace), "2026-11-02", "inbound_external")
    assert (cell["mixed"], cell["legs"]) == (0, 1)  # the group is no pilot mailbox and no outside recipient
