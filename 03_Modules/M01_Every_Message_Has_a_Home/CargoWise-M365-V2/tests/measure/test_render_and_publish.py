"""C6 v1: the scorecard's page and its outbox rows: once per week and audience, a forward-only "latest" pointer."""

import copy
import datetime as dt
import hashlib
import re
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from measure_support import CATALOG, DUE49, W49, ZONE, charter, in_review, new, readmodel, shipments, teams

from emh.adapters.fakes.targets import FakeWorld, ScorecardFileTarget
from emh.adapters.sql.sqlite import SqliteStore
from emh.domain.enums import Effect, Mode
from emh.effects.outbox import Admission
from emh.measure import publish, render, scorecard
from emh.measure.scorecard import Quality

DAY = dt.timedelta(days=1)


def doc(audience: str = "operations", *, stale: bool = False, week: str = "2026-W49", at: dt.datetime = DUE49) -> dict[str, Any]:
    items = [new(f"q{i}", received=W49 + DAY, job="S900000001") for i in range(9)]
    items += [in_review(f"v{i}", received=W49 + DAY, due=DUE49 - DAY) for i in range(5)]
    return scorecard.build(week=week, audience=audience, zone_name=ZONE, items=items, team_of=teams,
                           readmodel=readmodel(shipments(ocean=30)), catalog=CATALOG, charter=charter(),
                           q=Quality(0.5, 400, 90, True) if stale else Quality(1.0, 20, 3, False), at=at)  # fmt: skip


@pytest.fixture
def store(tmp_path: Path) -> Iterator[SqliteStore]:
    s = SqliteStore(tmp_path / "emh.sqlite")
    yield s
    s.close()


def test_the_page_stands_alone_and_shows_only_what_the_document_holds() -> None:
    page = render.page(doc(), branch="HOU-01", catalog=CATALOG, signed=False)
    assert page.startswith("<!DOCTYPE html>") and page.count("<table>") == 6
    assert not re.search(r"<script|<link|<img|https?://|src=", page)  # no script, font, image or link outside it
    assert "Week 49, 2026" in page and "Monday, November 30 to Sunday, December 6, 2026" in page
    assert "made Monday, December 7, 2026, 08:00 (America/Chicago)" in page
    assert "MODEL charter: not signed by Kinward Freight yet" in page and "Descriptive only" in page
    assert ">9</td>" in page and ">30</td>" in page and "0.30" in page  # numerator, denominator and the rate
    assert "100.0%" in page  # five of five review items overdue, a share
    assert "Stale data" not in page and "staff:" not in page  # no person reference reaches the page


def test_the_page_withholds_every_count_of_stale_data_and_escapes_every_text() -> None:
    stale = render.page(doc(stale=True), branch="HOU-01", catalog=CATALOG, signed=True)
    assert "Stale data: every rate is withheld" in stale and "not shown: the group or the cell" in stale
    assert "MODEL charter" not in stale and ">9</td>" not in stale
    odd = copy.deepcopy(doc())
    odd["not_measured"] = ['<b onmouseover="x">MODEL</b>']
    odd["rows"], odd["claims"]["causal_claim_allowed"] = [], True
    page = render.page(odd, branch="HOU-01", catalog=CATALOG, signed=True)
    assert "&lt;b onmouseover=&quot;x&quot;&gt;MODEL&lt;/b&gt;" in page and "<b onmouseover" not in page
    assert "No team of the pilot had mail in this week." in page and "A causal claim is allowed" in page


def test_a_week_and_audience_make_one_page_row_and_one_draft_row() -> None:
    d, c = doc(), charter()
    page = render.page(d, branch="HOU-01", catalog=CATALOG, signed=False)
    plan = publish.plan(d, page, c, at=DUE49)
    (page_row, page_payload), (draft_row, draft_payload) = plan.rows
    assert page_row["key"] == {"effect": "scorecard.publish", "business_id": "scorecard:operations",
                               "target_instance": c.site, "window_id": "2026-W49@America/Chicago"}  # fmt: skip
    assert page_payload["path"] == "/sites/HOU01-Operations/Scorecards/2026-W49/operations.html"
    assert page_payload["digest"] == hashlib.sha256(page.encode()).hexdigest() and page_payload["document"] == d
    assert page_payload["latest"] == "/sites/HOU01-Operations/Scorecards/latest/operations.html"
    assert draft_row["key"]["effect"] == "scorecard.mail.draft" and draft_row["key"]["target_instance"] == c.service_mailbox
    assert draft_payload == {"path": page_payload["path"], "week": "2026-W49", "audience": "operations"}
    with pytest.raises(ValueError, match="stale scorecard is never published"):
        publish.plan(doc(stale=True), page, c, at=DUE49)


def test_a_second_run_of_the_same_week_records_nothing_new(store: SqliteStore) -> None:
    d, c = doc(), charter()
    page = render.page(d, branch="HOU-01", catalog=CATALOG, signed=False)
    shadow = Admission(Mode.SHADOW, frozenset(), frozenset())
    assert publish.published(store, c, "2026-W49", "operations", ZONE) is None
    first = publish.record(publish.plan(d, page, c, at=DUE49), store, shadow, at=DUE49)
    assert first == {"scorecard.publish": "shadow", "scorecard.mail.draft": "shadow"}  # no SharePoint writer yet (O18)
    again = doc(at=DUE49 + dt.timedelta(hours=2))
    publish.record(publish.plan(again, render.page(again, branch="HOU-01", catalog=CATALOG, signed=False), c,
                                at=DUE49 + dt.timedelta(hours=2)), store, shadow, at=DUE49 + dt.timedelta(hours=2))  # fmt: skip
    assert publish.published(store, c, "2026-W49", "operations", ZONE) == d  # the first one stands
    assert store._db.execute("SELECT status, count(*) FROM action GROUP BY status").fetchall() == [("shadow", 2)]


def test_with_a_writer_the_page_is_intended_even_in_shadow_and_a_person_still_sends_the_mail(store: SqliteStore) -> None:
    """Design 5.10: scorecard effects are the one exception to `report` and `shadow`, once their target is accepted."""
    d, c = doc(), charter()
    page = render.page(d, branch="HOU-01", catalog=CATALOG, signed=False)
    written = Admission(Mode.SHADOW, frozenset(), frozenset({Effect.SCORECARD_PUBLISH}))
    assert publish.record(publish.plan(d, page, c, at=DUE49), store, written, at=DUE49) == {
        "scorecard.publish": "intended",
        "scorecard.mail.draft": "shadow",  # no draft writer here; and V2 never proposes the send
    }


def test_the_latest_pointer_never_moves_back_to_a_week_caught_up_late(tmp_path: Path) -> None:
    world = FakeWorld(tmp_path / "world.sqlite")
    target = ScorecardFileTarget(world)
    c = charter()
    rows = {}
    for week, at in (("2026-W50", DUE49 + 7 * DAY), ("2026-W49", DUE49 + 8 * DAY)):  # W49 caught up after W50
        d = doc(week=week, at=at)
        rows[week] = publish.plan(d, render.page(d, branch="HOU-01", catalog=CATALOG, signed=False), c, at=at).rows[0]
        row, payload = rows[week]
        target.call(row, payload)
    pointer = world.file_digest(publish.latest(c.site, "operations"))
    assert pointer is not None and pointer.startswith("2026-W50#")
    assert world.file_digest(rows["2026-W49"][1]["path"]) == rows["2026-W49"][1]["digest"]  # the late week has its file
    plain = {k: v for k, v in rows["2026-W49"][1].items() if k != "latest"}
    assert target.call(rows["2026-W49"][0], plain).endswith(plain["digest"])  # a payload without a pointer writes the file
    world.db.close()
