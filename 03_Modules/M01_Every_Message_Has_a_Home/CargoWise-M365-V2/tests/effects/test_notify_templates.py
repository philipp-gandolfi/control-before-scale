"""Notice counting (Design 1.3, 1.4) and the default inbox: plan, apply and drift (Design 2B.1, 2B.2, O15)."""

import ast
import copy
import re
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
import yaml
from effects_support import T0, AlarmLog, Clock, admitting
from hypothesis import given
from hypothesis import strategies as st

from emh.adapters.fakes.targets import FakeLayout, FakeWorld, targets
from emh.adapters.sql.sqlite import SqliteStore
from emh.domain.enums import Effect, Mode, Stage
from emh.domain.errors import DomainError
from emh.effects.dispatch import Dispatcher
from emh.effects.fence import LeasePolicy
from emh.effects.outbox import Admission
from emh.notify.count import check_matrix, count, fact_identity
from emh.templates.apply import apply, dry_run
from emh.templates.drift import DriftLine, drift
from emh.templates.plan import plan, sanitize

ROOT = Path(__file__).resolve().parents[2]
TEMPLATE = yaml.safe_load((ROOT / "config" / "examples" / "templates" / "ocean-import-clerk.v3.yaml").read_text())
BOX = "OCEAN-IMPORT-HOU01"
CLIENTS = {"CUS-KEL": "Kelmora Vessels (MODEL)", "CUS-ALD": "Aldervane Displays (MODEL)"}
PREFIXES = {"CUS-KEL": "A1", "CUS-ALD": "B1"}
L3 = Admission(Mode.LIMITED, frozenset(Stage), frozenset(Effect))


# --- notices -------------------------------------------------------------------------------------------------------


def _notice(**kw: Any) -> dict[str, Any]:
    base = {"notification_id": "NOTICE-1", "job": "S900000005", "sent_at": "2026-11-16T08:47:00-06:00",
            "channel": "email", "trigger_milestone": "eta_updated", "topic": "estimated_arrival",
            "dispatch_result": "sent", "reported_eta": "2026-11-23T15:40:00-06:00"}  # fmt: skip
    return base | kw


def test_one_fact_counts_once_and_a_new_eta_is_a_new_fact() -> None:
    rows = [
        _notice(),
        _notice(notification_id="NOTICE-2", channel="portal"),  # the same fact again
        _notice(notification_id="NOTICE-3", reported_eta="2026-11-23T21:40:00Z"),  # the same instant, other zone
        _notice(notification_id="NOTICE-4", reported_eta="2026-11-24T09:00:00-06:00"),  # a new ETA
        _notice(notification_id="NOTICE-5", dispatch_result="failed"),
        _notice(notification_id="NOTICE-6", job=None),
        _notice(notification_id="NOTICE-7", reported_eta=None, trigger_milestone="out_for_delivery", topic=None),
        _notice(notification_id="NOTICE-8", reported_eta="soon"),
    ]
    result = count({"jobs": [{"recent_proactive_notifications": rows}, {"recent_proactive_notifications": None}]})
    assert (result.sent, result.repeats, result.failed, result.unknown) == (4, 2, 1, 1)
    assert result.by_topic == {"estimated_arrival": 3, "unknown": 1} and result.by_channel == {"email": 4}
    assert fact_identity(_notice()) == "job:S900000005|eta_updated:2026-11-23T21:40:00+00:00"
    assert fact_identity(_notice(reported_eta="soon")) == "job:S900000005|eta_updated:soon"


def test_the_em03_notices_count_once_each(em03_readmodel: dict[str, Any]) -> None:
    result = count(em03_readmodel)
    assert (result.sent, result.repeats, result.unknown) == (4, 0, 0)


def test_the_matrix_has_one_emitter_cargowise_and_no_digest_for_critical_events() -> None:
    good = [{"event": "eta_changed", "emitter": "cargowise", "timing": "digest"},
            {"event": "customs_hold", "emitter": "cargowise", "timing": "immediate"}]  # fmt: skip
    assert check_matrix(good) == []
    bad = [*good, {"event": "eta_changed", "emitter": "v2", "timing": "digest"},
           {"event": "demurrage_risk", "emitter": "cargowise", "timing": "digest"}]  # fmt: skip
    assert check_matrix(bad) == [
        "eta_changed: the emitter in the pilot is CargoWise, not v2",
        "demurrage_risk: a critical event is sent at once; no digest may swallow it",
        "eta_changed: two emitters",
    ]


# --- templates -----------------------------------------------------------------------------------------------------


@pytest.fixture
def env(tmp_path: Path) -> Iterator[tuple[SqliteStore, FakeWorld, FakeLayout]]:
    store, world = SqliteStore(tmp_path / "emh.sqlite"), FakeWorld(tmp_path / "world.sqlite")
    yield store, world, FakeLayout(world)
    store.close()
    world.db.close()


def test_the_plan_keys_names_and_parents() -> None:
    p = plan(TEMPLATE, CLIENTS, PREFIXES)
    names = [x.name for x in p]
    assert "99 Personal" not in names and "A1 CUS-KEL Kelmora Vessels (MODEL)" in names
    assert sum(x.effect is Effect.CATEGORY_ENSURE for x in p) == 6
    po = next(x for x in p if x.business_id == "template:ocean-import-clerk|client:CUS-KEL|purpose:po")
    assert (po.name, po.parent) == ("1 PO", "template:ocean-import-clerk|client:CUS-KEL")
    assert all("version" not in x.business_id and "|v" not in x.business_id for x in p)  # C-01
    keys = [x.business_id for x in p]
    assert len(keys) == len(set(keys))


def test_names_are_sanitized_capped_and_never_an_area_name() -> None:
    assert sanitize("Kelmora\u200b  Vessels <MODEL>\u00a0Inc.", 64) == "Kelmora Vessels MODEL Inc."
    assert len(sanitize("A" * 80, 64)) == 64
    spec = copy.deepcopy(TEMPLATE)
    spec["client_folder"]["name"] = "{org_name}"
    with pytest.raises(DomainError, match="collides"):
        plan(spec, {"CUS-KEL": "21 Open"}, {"CUS-KEL": "A1"})
    with pytest.raises(DomainError, match="tier prefix"):
        plan(TEMPLATE, CLIENTS, {"CUS-KEL": "A1"})


def test_a_latin_letter_keeps_its_base_letter() -> None:
    """C-05: an accent falls away, never its letter; a letter of another script falls away, and the code stays."""
    assert (
        sanitize("A1 CUS-LOG MODEL Log\u00edstica M\u00e9ndez S.A. de C.V.", 64)
        == "A1 CUS-LOG MODEL Logistica Mendez S.A. de C.V."
    )
    assert sanitize("B2 CUS-SOC Soci\u00e9t\u00e9 G\u00e9n\u00e9rale MODEL", 64) == "B2 CUS-SOC Societe Generale MODEL"
    assert sanitize("C3 CUS-ORE \u00d8resund \u0141\u00f3d\u017a MODEL", 64) == "C3 CUS-ORE Oresund Lodz MODEL"
    assert sanitize("D1 CUS-GRO Gro\u00dfhandel \u00c6ro \u0131zmir MODEL", 64) == "D1 CUS-GRO Grosshandel AEro izmir MODEL"
    assert sanitize("E1 CUS-JPN \u682a\u5f0f\u4f1a\u793e MODEL", 64) == "E1 CUS-JPN MODEL"


@given(st.text(max_size=120), st.integers(min_value=1, max_value=80))
def test_a_sanitized_name_is_allowed_capped_and_stable(name: str, limit: int) -> None:
    out = sanitize(name, limit)
    assert re.fullmatch(r"[A-Za-z0-9 .,&()'+-]*", out) is not None and len(out) <= limit
    assert out == out.strip() and "  " not in out
    assert sanitize(out, limit) == out


def _dispatch(store: SqliteStore, world: FakeWorld) -> list[str]:
    wired = targets(world)
    d = Dispatcher(
        store, wired, AlarmLog(), admission=admitting(wired), lease=LeasePolicy(30.0), clock=Clock(T0), wait=lambda _s: None
    )
    return [o.status for o in d.sweep(limit=500)]


def test_a_dry_run_then_apply_provisions_the_inbox_once(env: tuple[SqliteStore, FakeWorld, FakeLayout]) -> None:
    store, world, layout = env
    p = plan(TEMPLATE, CLIENTS, PREFIXES)
    changes = dry_run(p, BOX, layout)
    assert {c.kind for c in changes} == {"create"} and len(changes) == len(p)
    assert set(apply(changes, BOX, store, L3, template_version="3", at=T0)) == {"intended"}
    assert set(_dispatch(store, world)) == {"published"}
    assert dry_run(p, BOX, layout) == [] and drift(p, BOX, layout) == []
    # applying the same plan again creates nothing twice
    assert set(apply(changes, BOX, store, L3, template_version="4", at=T0)) == {"published"}
    assert len(world.folders(BOX)) == sum(x.effect is Effect.FOLDER_ENSURE for x in p)
    kel = next(f for f in world.folders(BOX) if f[2].startswith("A1 CUS-KEL"))
    po = next(f for f in world.folders(BOX) if f[2] == "1 PO" and f[1] == kel[3])
    assert po[1] == kel[3]  # the child sits under its parent's property


def test_a_tier_change_renames_once_and_a_second_rename_stays_drift(env: tuple[SqliteStore, FakeWorld, FakeLayout]) -> None:
    store, world, layout = env
    p = plan(TEMPLATE, CLIENTS, PREFIXES)
    apply(dry_run(p, BOX, layout), BOX, store, L3, template_version="3", at=T0)
    _dispatch(store, world)
    q2 = plan(TEMPLATE, CLIENTS, {"CUS-KEL": "B1", "CUS-ALD": "A1"})  # the next quarter swaps the tiers
    renames = dry_run(q2, BOX, layout)
    assert {c.kind for c in renames} == {"rename"} and {c.current for c in renames} == {
        "A1 CUS-KEL Kelmora Vessels (MODEL)", "B1 CUS-ALD Aldervane Displays (MODEL)"}  # fmt: skip
    apply(renames, BOX, store, L3, template_version="3", at=T0)
    assert set(_dispatch(store, world)) == {"published"} and drift(q2, BOX, layout) == []
    q3 = plan(TEMPLATE, CLIENTS, PREFIXES)  # back again: the one rename key is spent (O15)
    assert set(apply(dry_run(q3, BOX, layout), BOX, store, L3, template_version="3", at=T0)) == {"published"}
    assert _dispatch(store, world) == []
    assert [line.kind for line in drift(q3, BOX, layout)] == ["renamed", "renamed"]


def test_drift_reports_and_never_repairs(env: tuple[SqliteStore, FakeWorld, FakeLayout]) -> None:
    store, world, layout = env
    p = plan(TEMPLATE, CLIENTS, PREFIXES)
    apply(dry_run(p, BOX, layout), BOX, store, L3, template_version="3", at=T0)
    _dispatch(store, world)
    kel = next(f for f in world.folders(BOX) if f[2].startswith("A1 CUS-KEL"))
    world.rename_folder(kel[0], "Kelmora (mine)")
    layout.add_folder(BOX, kel[3], "Old stuff")
    layout.add_folder(BOX, "inbox", "My own folder")  # a personal folder at the top is not drift
    world.db.execute("UPDATE master SET color = 'preset9' WHERE name = 'W1 Waiting 1 day'")
    lines = drift(p, BOX, layout)
    assert [line.kind for line in lines] == ["color", "renamed", "unmanaged"]
    assert lines[2] == DriftLine("unmanaged", "Old stuff", "a folder without a key inside a managed folder")
    world.db.execute("UPDATE master SET name = 'W1 renamed' WHERE name = 'W1 Waiting 1 day'")
    assert "missing" in [line.kind for line in drift(p, BOX, layout)]


def test_shadow_records_the_plan_and_calls_nothing(env: tuple[SqliteStore, FakeWorld, FakeLayout]) -> None:
    store, world, layout = env
    p = plan(TEMPLATE, CLIENTS, PREFIXES)
    shadow = Admission(Mode.SHADOW, frozenset(), frozenset(Effect))
    assert set(apply(dry_run(p, BOX, layout), BOX, store, shadow, template_version="3", at=T0)) == {"shadow"}
    assert _dispatch(store, world) == [] and world.calls() == 0


def test_the_drift_path_imports_nothing_that_writes() -> None:
    tree = ast.parse((ROOT / "src" / "emh" / "templates" / "drift.py").read_text())
    imported = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
    assert not {m for m in imported if m and (m.startswith("emh.effects") or m.startswith("emh.adapters"))}
    assert "record" not in {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
