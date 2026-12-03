"""C5: the `emh` command, read-only, JSON lines (Design 5.3)."""

import hashlib
import io
import json
from pathlib import Path

import pytest
from receiving import readmodel

from emh.app import cli
from emh.filing.ews_inventory import EXCHANGE_ONLINE
from emh.obs import catalog

ROOT = Path(__file__).resolve().parents[2]


def _run(*argv: str) -> tuple[int, list[dict[str, object]]]:
    out = io.StringIO()
    code = cli.main(list(argv), out)
    return code, [json.loads(line) for line in out.getvalue().splitlines()]


def test_config_validate_checks_each_file_against_its_contract(tmp_path: Path) -> None:
    bad = tmp_path / "bad.yaml"
    bad.write_text("schema_version: config.v1\nmode: write\n", encoding="utf-8")
    unknown = tmp_path / "unknown.yaml"
    unknown.write_text("- just a list\n", encoding="utf-8")
    code, lines = _run(
        "config",
        "validate",
        str(ROOT / "config/examples/pilot-hou01.yaml"),
        str(ROOT / "config/examples/templates/ocean-import-clerk.v5.yaml"),
        str(bad),
        str(unknown),
    )
    assert code == 1
    assert [(line["contract"], line["ok"]) for line in lines] == [
        ("config.v1", True),
        ("template.v1", True),
        ("config.v1", False),
        (None, False),
    ]
    assert lines[2]["errors"] and lines[3]["errors"] == ["schema_version is one of ['config.v1', 'template.v1']"]
    assert _run("config", "validate", str(ROOT / "config/examples/pilot-hou01.yaml"))[0] == 0


def test_contracts_check_loads_every_schema_and_pattern() -> None:
    code, lines = _run("contracts", "check")
    assert code == 0
    assert len(lines) == 10 and lines[-1]["ok"] is True and int(str(lines[-1]["patterns"])) > 10


def test_alarms_lists_the_catalog() -> None:
    code, lines = _run("alarms")
    assert code == 0
    assert len(lines) == len(catalog.load().alarms)
    assert {"alarm": "review.fail_open", "severity": 1, "runbook": "alarm-review-fail-open", "source": "package"} in lines


def test_ews_inventory_lists_apps_and_scripts_without_their_lines(tmp_path: Path) -> None:
    apps = tmp_path / "apps.json"
    apps.write_text(
        json.dumps(
            [
                {
                    "app_id": "b1",
                    "name": "MODEL sync",
                    "owner": None,
                    "permissions": [{"resource": EXCHANGE_ONLINE, "value": "full_access_as_app"}],
                }
            ]
        ),
        encoding="utf-8",
    )
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    (scripts / "sync.ps1").write_text(
        "$s = New-Object Microsoft.Exchange.WebServices.Data.ExchangeService\n# MODEL secret\n", encoding="utf-8"
    )
    code, lines = _run("ews", "inventory", "--apps", str(apps), "--root", f"OPS={scripts}")
    assert code == 0
    assert [(line["kind"], line["ref"]) for line in lines] == [("app", "b1"), ("script", "OPS:sync.ps1")]
    assert "MODEL secret" not in json.dumps(lines)
    assert _run("ews", "inventory", "--root", f"OPS={scripts}")[1][0]["kind"] == "script"


def test_pst_inventory_lists_volumes(tmp_path: Path) -> None:
    (tmp_path / "2019-desk.pst").write_bytes(b"!BDN MODEL")
    code, lines = _run("pst", "inventory", "--root", f"HOU01={tmp_path}")
    assert code == 0
    assert [(line["root"], line["path"], line["size"], line["identity"]) for line in lines] == [
        ("HOU01", "2019-desk.pst", 10, "path")
    ]


def test_a_root_without_its_code_is_refused() -> None:
    with pytest.raises(SystemExit):
        cli.main(["pst", "inventory", "--root", "no-equals-sign"], io.StringIO())


def test_the_default_output_is_stdout(capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["alarms"]) == 0
    assert '"alarm": "outage"' in capsys.readouterr().out


RECEIVING = {
    "receiving.yaml": "config/examples/receiving-hou01.yaml",
    "config.yaml": "config/examples/pilot-hou01.yaml",
    "template.yaml": "config/examples/templates/ocean-import-clerk.v3.yaml",
    "intent-rules.yaml": "config/rules/intent-model.v1.yaml",
    "quote-markers.yaml": "config/examples/quote-markers.yaml",
    "confusables.txt": "data/unicode/18.0.0/confusables.txt",
    "filing-matrix.yaml": "config/examples/filing-matrix.yaml",
}


def test_receiving_check_prints_each_file_and_the_digest_the_owner_signs(tmp_path: Path) -> None:
    """EM20-09: the folder as the worker loads it, and one digest for the change record."""
    for name, source in RECEIVING.items():
        (tmp_path / name).write_bytes((ROOT / source).read_bytes())
    code, lines = _run("receiving", "check", str(tmp_path))
    assert code == 0 and [line.get("file") for line in lines[:-1]] == list(RECEIVING)
    assert lines[-1]["ok"] is True and len(str(lines[-1]["digest"])) == 64
    (tmp_path / "template.yaml").write_text("schema_version: template.v1\n", encoding="utf-8")
    code, lines = _run("receiving", "check", str(tmp_path))
    assert code == 1 and lines == [{"folder": str(tmp_path), "ok": False, "error": lines[0]["error"]}]
    assert "template.yaml breaks template.v1" in str(lines[0]["error"])


def _export(exported_at: str) -> tuple[bytes, dict[str, object]]:
    doc = readmodel()
    body = {k: doc[k] for k in ("branch", "organizations", "jobs")}
    data = json.dumps(body, sort_keys=True).encode()
    control = {
        "exported_at": exported_at,
        "row_counts": {"jobs": len(body["jobs"]), "organizations": len(body["organizations"])},
        "sha256": hashlib.sha256(data).hexdigest(),
    }
    return data, control


def test_readmodel_load_checks_every_export_and_writes_only_one_that_passes(tmp_path: Path) -> None:
    """EM20-10: the first load, a check that writes nothing, a refusal that keeps the export in force, a read back."""
    db = str(tmp_path / "emh.sqlite")
    data, control = _export("2026-11-30T08:00:00-06:00")
    (tmp_path / "export.json").write_bytes(data)
    (tmp_path / "control.json").write_text(json.dumps(control), encoding="utf-8")
    paths = ("--export", str(tmp_path / "export.json"), "--control", str(tmp_path / "control.json"))
    code, lines = _run("readmodel", "show", "--sqlite", db)
    assert code == 1 and lines == [{"step": "show", "ok": False, "in_force": False}]
    code, lines = _run("readmodel", "load", "--sqlite", db, *paths, "--check")
    assert code == 0 and lines[0]["reason"] == "readmodel.absent" and lines[1]["check_only"] is True
    assert lines[1]["in_force_now"] is False and _run("readmodel", "show", "--sqlite", db)[0] == 1  # nothing written
    code, lines = _run("readmodel", "load", "--sqlite", db, *paths)
    assert code == 0 and lines[1] == {
        "step": "load", "ok": True, "reason": None, "check_only": False, "in_force_now": True, "in_force": True,
        "exported_at": "2026-11-30T08:00:00-06:00", "sha256": control["sha256"], "row_counts": control["row_counts"],
    }  # fmt: skip
    code, lines = _run("readmodel", "show", "--sqlite", db, "--verify")
    assert code == 0 and lines[0]["ok"] is True and lines[0]["reason"] is None
    (tmp_path / "control.json").write_text(json.dumps({**control, "sha256": "0" * 64}), encoding="utf-8")
    code, lines = _run("readmodel", "load", "--sqlite", db, *paths)
    assert code == 1 and lines[1]["reason"] == "readmodel.hash" and lines[1]["sha256"] == control["sha256"]
    older, older_control = _export("2026-11-29T08:00:00-06:00")  # earlier than the one in force (C-06)
    (tmp_path / "export.json").write_bytes(older + b" ")
    older_control["sha256"] = hashlib.sha256(older + b" ").hexdigest()
    (tmp_path / "control.json").write_text(json.dumps(older_control), encoding="utf-8")
    code, lines = _run("readmodel", "load", "--sqlite", db, *paths)
    assert code == 1 and lines[1]["reason"] == "readmodel.order" and lines[1]["sha256"] == control["sha256"]


def test_readmodel_needs_a_database_and_says_when_it_cannot_reach_one(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(SystemExit):
        cli.main(["readmodel", "show"], io.StringIO())  # neither --sqlite nor --server
    with pytest.raises(SystemExit, match="--server and --database"):
        cli.main(["readmodel", "show", "--server", "emh-pilot-sql.database.windows.net"], io.StringIO())

    def down(*_args: object, **_kwargs: object) -> object:
        raise cli.StoreUnavailableError("connect: OperationalError: Client unable to establish connection")

    monkeypatch.setattr(cli.AzureSqlStore, "connect", down)
    where = ("--server", "emh-pilot-sql.database.windows.net", "--database", "emh")
    refused = "connect: OperationalError: Client unable to establish connection"
    assert _run("readmodel", "show", *where) == (1, [{"step": "connect", "ok": False, "error": refused}])
    (tmp_path / "e.json").write_bytes(b"{}")
    (tmp_path / "c.json").write_text("{}", encoding="utf-8")
    code, lines = _run("readmodel", "load", *where, "--export", str(tmp_path / "e.json"), "--control", str(tmp_path / "c.json"))
    assert code == 1 and lines[0]["step"] == "connect"


def test_mime_digest_prints_hashes_only(tmp_path: Path) -> None:
    """EM19, uncertain point 1: two reads of one unchanged message must give the same text hash and fingerprint."""
    from mails import raw

    one, two = tmp_path / "one.eml", tmp_path / "two.eml"
    one.write_bytes(raw(text="Where is S900000010? Thanks"))
    two.write_bytes(raw(text="Where is S900000010? Thanks", received="from mx2.kinward-model.example.org"))
    code, lines = _run("mime", "digest", str(one), str(two))
    assert code == 0 and lines[0]["text_sha256"] == lines[1]["text_sha256"] and len(str(lines[0]["fingerprint"])) == 64
    assert lines[0]["fingerprint"] == lines[1]["fingerprint"] and "S900000010" not in json.dumps(lines)


# ---------------------------------------------------------------- C6 v1: the Monday Scorecard


def _measure(folder: Path) -> Path:
    for name, source in {**RECEIVING, "scorecard.yaml": "config/examples/scorecard-hou01.yaml",
                         "metrics.yaml": "config/examples/metrics.yaml"}.items():  # fmt: skip
        (folder / name).write_bytes((ROOT / source).read_bytes())
    return folder


def test_scorecard_check_prints_the_charter_s_files_and_its_own_digest(tmp_path: Path) -> None:
    folder = _measure(tmp_path)
    code, lines = _run("scorecard", "check", str(folder))
    assert code == 0 and [line.get("file") for line in lines[:-1]] == ["scorecard.yaml", "metrics.yaml"]
    assert lines[-1]["ok"] is True and lines[-1]["charter"] == "model-1" and lines[-1]["signed"] is False
    (folder / "metrics.yaml").unlink()
    code, lines = _run("scorecard", "check", str(folder))
    assert code == 1 and "lacks metrics.yaml" in str(lines[0]["error"])


def test_scorecard_weeks_shows_monday_eight_in_the_branch_and_in_utc(tmp_path: Path) -> None:
    code, lines = _run("scorecard", "weeks", str(_measure(tmp_path)), "--at", "2026-12-14T09:00:00-06:00")
    assert code == 0 and [line["week"] for line in lines] == ["2026-W49", "2026-W50"]
    assert lines[0]["due_utc"] == "2026-12-07T14:00:00+00:00" and lines[0]["due_local"] == "2026-12-07T08:00:00-06:00"


def test_scorecard_show_reads_a_recorded_week_back_and_writes_its_page(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from measure_support import CATALOG, DUE49, ZONE, charter, teams

    from emh.adapters.sql.sqlite import SqliteStore
    from emh.domain.enums import Mode
    from emh.effects.outbox import Admission
    from emh.measure import publish, render, scorecard

    folder, db = _measure(tmp_path), tmp_path / "emh.sqlite"
    args = ("scorecard", "show", "--sqlite", str(db), str(folder), "--week", "2026-W49", "--audience", "operations")
    code, lines = _run(*args)
    assert code == 1 and lines == [{"week": "2026-W49", "audience": "operations", "ok": False, "recorded": False}]
    doc = scorecard.build(week="2026-W49", audience="operations", zone_name=ZONE, items=[], team_of=teams,
                          readmodel={"branch": {"code": "HOU-01"}, "jobs": []}, catalog=CATALOG, charter=charter(),
                          q=scorecard.Quality(1.0, 1, 1, False), at=DUE49)  # fmt: skip
    page = render.page(doc, branch="HOU-01", catalog=CATALOG, signed=False)
    store = SqliteStore(db)
    publish.record(
        publish.plan(doc, page, charter(), at=DUE49), store, Admission(Mode.SHADOW, frozenset(), frozenset()), at=DUE49
    )
    store.close()
    code, lines = _run(*args, "--html", str(tmp_path / "card.html"))
    assert code == 0 and lines[0]["status"] == "shadow" and lines[0]["rows"] == 0 and lines[0]["stale"] is False
    assert (tmp_path / "card.html").read_text(encoding="utf-8") == page
    code, lines = _run(*args)
    assert code == 0 and lines[0]["html"] is None

    def down(*_: object, **__: object) -> None:
        raise cli.StoreUnavailableError("connect: OperationalError: Client unable to establish connection")

    monkeypatch.setattr(cli.AzureSqlStore, "connect", down)
    code, lines = _run("scorecard", "show", "--server", "emh.database.windows.net", "--database", "emh", str(folder),
                       "--week", "2026-W49", "--audience", "it")  # fmt: skip
    assert code == 1 and lines[0]["step"] == "connect"
