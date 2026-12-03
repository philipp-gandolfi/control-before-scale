"""C6 v1: ISO weeks in the branch zone, Monday 08:00 computed from UTC across daylight saving, and the charter."""

import datetime as dt
import shutil
from pathlib import Path

import pytest
from measure_support import DUE49, ROOT, W49, ZONE, charter
from pydantic import ValidationError

from emh.measure import charter as charters
from emh.measure import weeks


def test_a_week_is_monday_to_monday_in_the_branch_and_its_report_is_due_the_next_monday_at_eight() -> None:
    assert weeks.monday("2026-W49") == dt.date(2026, 11, 30)
    assert weeks.bounds("2026-W49", ZONE) == (W49, W49 + dt.timedelta(days=7))
    assert weeks.due("2026-W49", ZONE) == DUE49
    assert weeks.week_of(W49, ZONE) == "2026-W49" and weeks.week_of(W49 - dt.timedelta(seconds=1), ZONE) == "2026-W48"


def test_daylight_saving_moves_the_utc_time_and_never_the_local_one() -> None:
    """F45, EM08-82: the timer runs in UTC; Houston changes its offset on Sunday, November 1, 2026 and March 14, 2027."""
    summer, winter = weeks.due("2026-W43", ZONE), weeks.due("2026-W44", ZONE)  # due October 26 and November 2
    assert (summer.hour, winter.hour) == (13, 14)  # 08:00 CDT is 13:00 UTC, 08:00 CST is 14:00 UTC
    assert weeks.bounds("2026-W44", ZONE)[1] - weeks.bounds("2026-W44", ZONE)[0] == dt.timedelta(days=7, hours=1)
    spring = weeks.due("2027-W10", ZONE)  # due Monday, March 15, 2027, the day after the change
    assert spring == dt.datetime(2027, 3, 15, 13, 0, tzinfo=dt.UTC)
    for week in ("2026-W43", "2026-W44", "2027-W10"):
        local = weeks.due(week, ZONE).astimezone(dt.timezone(dt.timedelta(hours=-5 if week != "2026-W44" else -6)))
        assert (local.weekday(), local.hour, local.minute) == (0, 8, 0)


def test_the_year_of_53_weeks_turns_into_week_one() -> None:
    assert weeks.shift("2026-W53", 1) == "2027-W01" and weeks.shift("2027-W01", -1) == "2026-W53"
    assert weeks.name(dt.date(2027, 1, 3)) == "2026-W53"


def test_a_late_run_catches_up_every_due_week_oldest_first_and_an_early_one_none() -> None:
    assert weeks.reportable(DUE49 - dt.timedelta(seconds=1), ZONE, "2026-W49") == []
    assert weeks.reportable(DUE49, ZONE, "2026-W49") == ["2026-W49"]
    three_weeks_on = DUE49 + dt.timedelta(days=14, hours=1)
    assert weeks.reportable(three_weeks_on, ZONE, "2026-W49") == ["2026-W49", "2026-W50", "2026-W51"]
    long_outage = weeks.reportable(DUE49 + dt.timedelta(weeks=12), ZONE, "2026-W40")  # EM22 G-F83: none falls away
    assert long_outage[0] == "2026-W40" and len(long_outage) == 22 and long_outage[-1] == "2027-W08"


def test_the_model_charter_loads_and_refuses_what_breaks_it() -> None:
    model = charter()
    assert model.signed is False and model.teams == {"OCEAN-IMPORT": 9} and model.comparison_mailbox is None
    with pytest.raises(ValidationError, match="audience is named twice"):
        charter(audiences=["it", "it"])
    with pytest.raises(ValidationError, match="outside the pilot's first weeks"):
        charter(baseline_weeks=["2026-W48"])
    with pytest.raises(ValidationError, match="outside the pilot's first weeks"):
        charter(baseline_weeks=["2026-W49", "2027-W20"])  # EM22 G-F91: a week long after the pilot's start
    assert charter(baseline_weeks=["2026-W49", "2026-W52"]).baseline_weeks[-1] == "2026-W52"  # three weeks on
    with pytest.raises(ValidationError, match="named twice"):
        charter(baseline_weeks=["2026-W49", "2026-W49"])
    with pytest.raises(ValidationError):
        charter(teams={"OCEAN-IMPORT": 0})  # a team of nobody
    with pytest.raises(ValidationError):
        charter(min_group=4)  # Design 6.4: never a group under five
    with pytest.raises(ValidationError):
        charter(site="https://contoso.example.com/sites/x")  # a path inside the tenant's site, never a URL


def _folder(tmp_path: Path) -> Path:
    shutil.copyfile(ROOT / "config/examples/scorecard-hou01.yaml", tmp_path / "scorecard.yaml")
    shutil.copyfile(ROOT / "config/examples/metrics.yaml", tmp_path / "metrics.yaml")
    return tmp_path


def test_the_measurement_has_a_digest_of_its_own_and_names_what_is_missing(tmp_path: Path) -> None:
    folder = _folder(tmp_path)
    found = charters.Measurement.load(folder)
    files = charters.manifest(folder)
    assert found.digest == files["*"] and set(files) == {*charters.FILES, "*"}
    assert [m["name"] for m in found.catalog["metrics"]][-1] == "review_items_overdue"
    (folder / "metrics.yaml").write_text("schema_version: metrics.v1\nmetrics: []\n", encoding="utf-8")
    with pytest.raises(charters.MeasurementError, match=r"metrics\.yaml breaks metrics\.v1"):
        charters.Measurement.load(folder)
    (folder / "scorecard.yaml").unlink()
    with pytest.raises(charters.MeasurementError, match=r"lacks scorecard\.yaml"):
        charters.manifest(folder)
