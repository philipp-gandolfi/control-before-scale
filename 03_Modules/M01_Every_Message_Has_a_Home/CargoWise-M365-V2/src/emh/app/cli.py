"""The `emh` command (Design 5.3), with the commands whose work exists in this increment (C5).

- `emh config validate FILE...`: each file against its contract (config.v1 or template.v1) and its domain checks.
- `emh contracts check`: every packaged schema loads and compiles, and every pattern translates.
- `emh alarms`: the alarm catalog, with severity and runbook section.
- `emh ews inventory --apps FILE --root CODE=PATH`: apps with EWS permissions and scripts that use EWS (Design 4.4).
- `emh pst inventory --root CODE=PATH [--persistent CODE]`: the metadata step of the PST inventory (Design 4.3).
- `emh receiving check FOLDER`: the receiving configuration as the page worker loads it, with the SHA-256 of each file
  and the digest of all seven, which the configuration owner signs and the change record names (C5 v4, EM20-09).
- `emh mime digest FILE...`: for a message saved as .eml, the SHA-256 of the text V2 reads from it and its fingerprint,
  so a tenant test can show that Graph gives an unchanged message the same text twice (C5 v4, EM19, uncertain point 1).
- `emh readmodel show|load` (C5 v4, EM20-10): the snapshot in force, and bringing a CargoWise export into force after
  every check the loader makes. The export operator signs in as themselves (role emh_loader on Azure SQL, in the
  browser or with an Azure CLI sign-in); `--check` runs the checks and writes nothing. It is the one command that writes:
  one row, the snapshot, and only when the export passes.
- `emh scorecard check FOLDER` (C6 v1): the charter and the metric catalog as the scorecard sweeper loads them, with
  the SHA-256 of each and their digest, which the charter's signatories sign.
- `emh scorecard weeks FOLDER --at TIME`: the weeks from the charter's first week whose report is due at TIME, each
  with Monday 08:00 in the branch and the same instant in UTC, so a daylight-saving change can be checked by eye. The
  package reads no clock (O13): the time is the operator's.
- `emh scorecard show --week W --audience A FOLDER` with a database: the scorecard recorded for that week and audience,
  read back from its outbox row; `--html FILE` writes its page. It writes nothing to the database.
- `emh eval --corpus realism|holdout --config FOLDER` (C6 v2): the evaluation of Design 6.6 (`emh.app.evaluation`):
  the seal, for the holdout the registration (`--register FILE` writes one before the run, `--registration FILE`
  checks it), the replay and the result in `--out`: `result.json` and `summary.md` with aggregates, `divergences.json`
  with the rows that name a message, which for the holdout is read only after the measurement is recorded. Exit 0
  when every harmful error is zero, 1 when one is not, 2 when no result could be made.
- `emh demo [--root .] [--out demo/out]`: the offline pilot week: the realism corpus through the pipeline, its
  evaluation and the Monday Scorecard of its week, with the package's MODEL configuration.
- `emh baseline --from-trace FILE --config FOLDER --mailbox CODE=ADDRESS --from DATE --to DATE --queried-at TIME`:
  transport volume per day, mailbox, team and category from a Message Trace export, as aggregates only (Design 6.2).
Output is JSON, one object per line. The commands of Design 5.3 that need a tenant (`run`, `freeze`, `replay`,
`reconcile`) are not here yet.
"""

import argparse
import datetime as dt
import json
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, TextIO

import yaml

from emh import __version__, contracts
from emh.adapters.cargowise.export_reader import ReadModelLoader
from emh.adapters.files.local import LocalFiles
from emh.adapters.sql.azure import OPERATOR, AzureSqlStore
from emh.adapters.sql.sqlite import SqliteStore
from emh.adapters.sql.store import SqlStore
from emh.app import evaluation, worker
from emh.domain import window
from emh.filing import ews_inventory
from emh.filing.pst import inventory
from emh.inbound import mime
from emh.inbound.identity import fingerprint, sha256
from emh.measure import baseline, charter, corpus, evaluate, publish, weeks
from emh.obs import catalog
from emh.ports.store import StoreUnavailableError

CONTRACTS = {"config.v1", "template.v1"}


def _emit(out: TextIO, obj: dict[str, Any]) -> None:
    out.write(json.dumps(obj, sort_keys=True, default=str) + "\n")


def _roots(values: Sequence[str]) -> dict[str, str]:
    roots: dict[str, str] = {}
    for value in values:
        code, sep, path = value.partition("=")
        if not sep or not code or not path:
            raise SystemExit(f"--root takes CODE=PATH, not {value!r}")
        roots[code] = path
    return roots


def config_validate(args: argparse.Namespace, out: TextIO) -> int:
    failed = 0
    for name in args.files:
        doc = yaml.safe_load(Path(name).read_text(encoding="utf-8"))
        kind = doc.get("schema_version") if isinstance(doc, dict) else None
        errors = contracts.check(kind, doc) if kind in CONTRACTS else [f"schema_version is one of {sorted(CONTRACTS)}"]
        failed += bool(errors)
        _emit(out, {"file": name, "contract": kind, "ok": not errors, "errors": errors})
    return 1 if failed else 0


def contracts_check(args: argparse.Namespace, out: TextIO) -> int:
    """Every packaged schema loads and compiles, and every pattern translates to Python as ECMA-262 reads it (C-04)."""
    del args
    for name in sorted(contracts.NAMES):
        contracts.schema_errors(name, {})  # builds the validator; an empty object is checked and its errors dropped
        _emit(out, {"schema": name, "ok": True})
    patterns = contracts.all_patterns()
    for pattern in patterns:
        contracts.python_pattern(pattern)
    _emit(out, {"patterns": len(patterns), "ok": True})
    return 0


def alarms(args: argparse.Namespace, out: TextIO) -> int:
    del args
    for code, alarm in sorted(catalog.load().alarms.items()):
        _emit(out, {"alarm": code, "severity": alarm.severity, "runbook": alarm.runbook, "source": alarm.source})
    return 0


def ews(args: argparse.Namespace, out: TextIO) -> int:
    found = ews_inventory.apps(json.loads(Path(args.apps).read_text(encoding="utf-8"))) if args.apps else []
    found += ews_inventory.scripts(LocalFiles(), _roots(args.root))
    for f in found:
        _emit(out, {"kind": f.kind, "ref": f.ref, "status": f.status, "evidence": list(f.evidence), "lines": list(f.lines)})
    return 0


def pst(args: argparse.Namespace, out: TextIO) -> int:
    for v in inventory.metadata(LocalFiles(), _roots(args.root), persistent=set(args.persistent)):
        _emit(out, {"volume": v.volume_id, "identity": v.identity, "root": v.root_id, "path": v.relative, "size": v.size})
    return 0


def mime_digest(args: argparse.Namespace, out: TextIO) -> int:
    """Hashes only: the text and the fingerprint never leave as text."""
    caps = mime.Caps(157_286_400, 100)  # the pilot's caps (config/examples/pilot-hou01.yaml)
    for name in args.files:
        parsed = mime.parse(Path(name).read_bytes(), caps, hash_attachments=True)
        _emit(out, {"file": name, "text_sha256": sha256(parsed.text), "fingerprint": fingerprint(parsed),
                    "cap_exceeded": parsed.cap_exceeded})  # fmt: skip
    return 0


def receiving_check(args: argparse.Namespace, out: TextIO) -> int:
    """The folder as the worker loads it (`worker.Configuration.load`): every file there and within its contract."""
    folder = Path(args.folder)
    try:
        files = worker.manifest(folder)
        worker.Configuration.load(folder)
    except (worker.ConfigurationError, ValueError, yaml.YAMLError, OSError) as exc:
        _emit(out, {"folder": str(folder), "ok": False, "error": f"{type(exc).__name__}: {exc}"[:300]})
        return 1
    for name in worker.FILES:
        _emit(out, {"file": name, "sha256": files[name]})
    _emit(out, {"folder": str(folder), "ok": True, "digest": files["*"]})
    return 0


@dataclass(slots=True)
class _Heard:
    """The `Alarms` port for a command: the loader's codes, reported in the command's own output."""

    codes: list[str] = field(default_factory=list)

    def alarm(self, code: str, key_hash: str) -> None:
        del key_hash
        self.codes.append(code)


def _store(args: argparse.Namespace) -> SqlStore:
    if args.sqlite:
        return SqliteStore(args.sqlite)
    if not (args.server and args.database):
        raise SystemExit("name --sqlite FILE, or --server and --database")
    return AzureSqlStore.connect(args.server, args.database, None, authentication=args.authentication)


def _in_force(store: SqlStore, environment: str) -> dict[str, Any]:
    control = store.snapshot_control(environment)
    if control is None:
        return {"in_force": False}
    return {"in_force": True, "exported_at": control.get("exported_at"), "sha256": control.get("sha256"),
            "row_counts": control.get("row_counts")}  # fmt: skip


def readmodel_show(args: argparse.Namespace, out: TextIO) -> int:
    """The snapshot in force, read back from the database; `--verify` checks the stored export as a restart does."""
    try:
        store = _store(args)
    except StoreUnavailableError as exc:
        _emit(out, {"step": "connect", "ok": False, "error": str(exc)})
        return 1
    try:
        shown = _in_force(store, args.environment)
        if args.verify and shown["in_force"]:
            heard = _Heard()
            shown["reason"] = ReadModelLoader(heard, environment=args.environment, snapshots=store).restore()
        _emit(out, {"step": "show", "ok": shown["in_force"] and shown.get("reason") is None, **shown})
        return 0 if shown["in_force"] and shown.get("reason") is None else 1
    finally:
        store.close()


def readmodel_load(args: argparse.Namespace, out: TextIO) -> int:
    """One export and its control file, with every check of the loader. On a pass the snapshot is replaced in one
    statement and read back; on a refusal nothing changes and the one in force stays (Design 3.2)."""
    export = Path(args.export).read_bytes()
    control = json.loads(Path(args.control).read_text(encoding="utf-8"))
    try:
        store = _store(args)
    except StoreUnavailableError as exc:
        _emit(out, {"step": "connect", "ok": False, "error": str(exc)})
        return 1
    try:
        heard = _Heard()
        loader = ReadModelLoader(heard, environment=args.environment, snapshots=store)
        held = loader.restore()  # the snapshot in force, checked again: a new export must be later (C-06)
        _emit(out, {"step": "before", "ok": held is None, "reason": held, **_in_force(store, args.environment)})
        if args.check:
            loader.snapshots = None
        reason = loader.load(export, control if isinstance(control, dict) else {})
        after = _in_force(store, args.environment)
        written = not args.check and reason is None and after.get("sha256") == control.get("sha256")
        _emit(out, {"step": "load", "ok": reason is None, "reason": reason, "check_only": bool(args.check),
                    "in_force_now": written, **after})  # fmt: skip
        return 0 if reason is None and (args.check or written) else 1
    finally:
        store.close()


def scorecard_check(args: argparse.Namespace, out: TextIO) -> int:
    folder = Path(args.folder)
    try:
        files = charter.manifest(folder)
        found = charter.Measurement.load(folder)
    except (charter.MeasurementError, ValueError, yaml.YAMLError, OSError) as exc:
        _emit(out, {"folder": str(folder), "ok": False, "error": f"{type(exc).__name__}: {exc}"[:300]})
        return 1
    for name in charter.FILES:
        _emit(out, {"file": name, "sha256": files[name]})
    _emit(out, {"folder": str(folder), "ok": True, "digest": files["*"], "charter": found.charter.charter_version,
                "signed": found.charter.signed})  # fmt: skip
    return 0


def _zone(folder: Path) -> str:
    config = yaml.safe_load((folder / "config.yaml").read_text(encoding="utf-8"))
    return str(config["calendar"]["time_zone"])


def scorecard_weeks(args: argparse.Namespace, out: TextIO) -> int:
    folder = Path(args.folder)
    found, zone_name = charter.Measurement.load(folder), _zone(folder)
    at = dt.datetime.fromisoformat(args.at).astimezone(dt.UTC)
    for week in weeks.reportable(at, zone_name, found.charter.first_week):
        due = weeks.due(week, zone_name)
        _emit(out, {"week": week, "due_utc": due.isoformat(), "due_local": due.astimezone(window.zone(zone_name)).isoformat()})
    return 0


def scorecard_show(args: argparse.Namespace, out: TextIO) -> int:
    folder = Path(args.folder)
    found, zone_name = charter.Measurement.load(folder), _zone(folder)
    try:
        store = _store(args)
    except StoreUnavailableError as exc:
        _emit(out, {"step": "connect", "ok": False, "error": str(exc)})
        return 1
    try:
        stored = store.get(publish.publish_key(found.charter, args.week, args.audience, zone_name).key_hash())
        if stored is None:
            _emit(out, {"week": args.week, "audience": args.audience, "ok": False, "recorded": False})
            return 1
        doc = stored.payload["document"]
        if args.html:
            Path(args.html).write_text(str(stored.payload["html"]), encoding="utf-8")
        _emit(out, {"week": args.week, "audience": args.audience, "ok": True, "recorded": True,
                    "status": stored.row["status"], "path": stored.payload["path"], "digest": stored.payload["digest"],
                    "rows": len(doc["rows"]), "stale": doc["quality"]["stale"], "html": args.html})  # fmt: skip
        return 0
    finally:
        store.close()


def eval_corpus(args: argparse.Namespace, out: TextIO) -> int:
    defaults = evaluation.REALISM if args.corpus == "realism" else {}
    files = {
        key: given or defaults.get(key)
        for key, given in (("corpus", args.path), ("seal", args.seal), ("readmodel", args.readmodel))
    }
    if not all(files.values()):
        _emit(out, {"corpus": args.corpus, "ok": False, "error": "the holdout names its file, its seal and its read model"})
        return 2
    inputs = evaluation.Inputs(Path(str(files["corpus"])), Path(str(files["seal"])), Path(str(files["readmodel"])),
                               Path(args.policy), Path(args.config), args.corpus)  # fmt: skip
    try:
        if args.register:
            doc = evaluation.register(inputs, Path(args.register))
            _emit(out, {"corpus": args.corpus, "ok": True, "registered": args.register, **doc})
            return 0
        report, current, _ = evaluation.run(inputs, registration=Path(args.registration) if args.registration else None)
    except (
        evaluation.RegistrationError,
        corpus.CorpusError,
        evaluate.EvaluationError,
        worker.ConfigurationError,
        OSError,
    ) as exc:
        _emit(out, {"corpus": args.corpus, "ok": False, "error": f"{type(exc).__name__}: {exc}"[:300]})
        return 2
    paths = evaluation.write(report, current, Path(args.out), registered=args.registration is not None)
    harmful = {name: h["count"] for name, h in report.summary["harmful"].items()}
    _emit(out, {"corpus": args.corpus, "ok": not any(harmful.values()), "harmful": harmful,
                "accuracy": report.summary["accuracy"]["share"], "over_caution": report.summary["over_caution"]["share"],
                "files": {k: str(v) for k, v in paths.items()},
                "divergences_after_measurement": args.corpus == "holdout"})  # fmt: skip
    return 1 if any(harmful.values()) else 0


def demo(args: argparse.Namespace, out: TextIO) -> int:
    paths = evaluation.demo(Path(args.root), Path(args.out))
    for name, path in sorted(paths.items()):
        _emit(out, {"file": name, "path": str(path), "sha256": sha256(path.read_text(encoding="utf-8"))})
    result = json.loads(paths["result"].read_text(encoding="utf-8"))
    harmful = {name: h["count"] for name, h in result["harmful"].items()}
    _emit(out, {"demo": "realism", "ok": not any(harmful.values()), "harmful": harmful, "accuracy": result["accuracy"]["share"]})
    return 1 if any(harmful.values()) else 0


def baseline_trace(args: argparse.Namespace, out: TextIO) -> int:
    folder = Path(args.config)
    config = yaml.safe_load((folder / "config.yaml").read_text(encoding="utf-8"))
    receiving = yaml.safe_load((folder / "receiving.yaml").read_text(encoding="utf-8"))
    text = Path(args.from_trace).read_text(encoding="utf-8")
    boxes = {address: code for code, address in _roots(args.mailbox).items()}
    try:
        rows = baseline.read(text)
    except baseline.TraceError as exc:
        _emit(out, {"ok": False, "error": str(exc)})
        return 1
    doc = baseline.aggregate(
        rows,
        mailboxes=boxes,
        teams={str(m["code"]): str(m["team_code"]) for m in config["mailboxes"]},
        internal=frozenset(str(d).casefold() for d in receiving["internal_domains"]),
        zone_name=str(config["calendar"]["time_zone"]),
        first=dt.date.fromisoformat(args.first),
        last=dt.date.fromisoformat(args.last),
        queried_at=dt.datetime.fromisoformat(args.queried_at),
    )
    head = {"format": "emh-baseline/1", "package": __version__, "zone": doc["zone"],
            "coverage": doc["coverage"], "rows": doc["rows"], "additive": doc["additive"],
            "unknown_measures": doc["unknown_measures"]}  # fmt: skip
    _emit(out, {"ok": True, **head})
    for cell in doc["cells"]:
        _emit(out, cell)
    return 0


def _database(cmd: argparse.ArgumentParser) -> None:
    where = cmd.add_mutually_exclusive_group(required=True)
    where.add_argument("--sqlite", help="a SQLite file (tests and the offline demo)")
    where.add_argument("--server", help="the Azure SQL server, <name>.database.windows.net")
    cmd.add_argument("--database")
    cmd.add_argument("--authentication", choices=sorted(OPERATOR), default="ActiveDirectoryInteractive")
    cmd.add_argument("--environment", choices=["production", "fixture"], default="production")


def parser() -> argparse.ArgumentParser:
    top = argparse.ArgumentParser(prog="emh", description="Every Message Has a Home, V2 (C6 v2)")
    sub = top.add_subparsers(dest="command", required=True)
    config = sub.add_parser("config").add_subparsers(dest="action", required=True).add_parser("validate")
    config.add_argument("files", nargs="+")
    config.set_defaults(run=config_validate)
    sub.add_parser("contracts").add_subparsers(dest="action", required=True).add_parser("check").set_defaults(run=contracts_check)
    sub.add_parser("alarms").set_defaults(run=alarms)
    ews_parser = sub.add_parser("ews").add_subparsers(dest="action", required=True).add_parser("inventory")
    ews_parser.add_argument("--apps")
    ews_parser.add_argument("--root", action="append", default=[])
    ews_parser.set_defaults(run=ews)
    pst_parser = sub.add_parser("pst").add_subparsers(dest="action", required=True).add_parser("inventory")
    pst_parser.add_argument("--root", action="append", default=[], required=True)
    pst_parser.add_argument("--persistent", action="append", default=[])
    pst_parser.set_defaults(run=pst)
    digest = sub.add_parser("mime").add_subparsers(dest="action", required=True).add_parser("digest")
    digest.add_argument("files", nargs="+")
    digest.set_defaults(run=mime_digest)
    receiving = sub.add_parser("receiving").add_subparsers(dest="action", required=True).add_parser("check")
    receiving.add_argument("folder")
    receiving.set_defaults(run=receiving_check)
    readmodel = sub.add_parser("readmodel").add_subparsers(dest="action", required=True)
    show = readmodel.add_parser("show")
    _database(show)
    show.add_argument("--verify", action="store_true", help="check the stored export again, as a restart does")
    show.set_defaults(run=readmodel_show)
    load = readmodel.add_parser("load")
    _database(load)
    load.add_argument("--export", required=True)
    load.add_argument("--control", required=True)
    load.add_argument("--check", action="store_true", help="run every check and write nothing")
    load.set_defaults(run=readmodel_load)
    scorecard = sub.add_parser("scorecard").add_subparsers(dest="action", required=True)
    card_check = scorecard.add_parser("check")
    card_check.add_argument("folder")
    card_check.set_defaults(run=scorecard_check)
    card_weeks = scorecard.add_parser("weeks")
    card_weeks.add_argument("folder")
    card_weeks.add_argument("--at", required=True, help="an ISO 8601 time with its offset")
    card_weeks.set_defaults(run=scorecard_weeks)
    card_show = scorecard.add_parser("show")
    _database(card_show)
    card_show.add_argument("folder")
    card_show.add_argument("--week", required=True)
    card_show.add_argument("--audience", required=True, choices=["branch_manager", "operations", "it"])
    card_show.add_argument("--html", help="write the recorded page to this file")
    card_show.set_defaults(run=scorecard_show)
    ev = sub.add_parser("eval")
    ev.add_argument("--corpus", required=True, choices=["realism", "holdout"])
    ev.add_argument("--config", required=True, help="the receiving configuration folder")
    ev.add_argument("--path", help="the corpus file; the realism corpus has a default, the holdout none")
    ev.add_argument("--seal", help="the seal file: lines `<sha256>  <file name>`")
    ev.add_argument("--readmodel", help="the corpus's read model")
    ev.add_argument("--policy", default=evaluation.POLICY)
    ev.add_argument("--register", metavar="FILE", help="write the registration and run nothing")
    ev.add_argument("--registration", metavar="FILE", help="the registration made before the run")
    ev.add_argument("--out", default="eval/out")
    ev.set_defaults(run=eval_corpus)
    dm = sub.add_parser("demo")
    dm.add_argument("--root", default=".", help="the package's source tree, which holds config/, data/ and corpus/")
    dm.add_argument("--out", default="demo/out")
    dm.set_defaults(run=demo)
    bl = sub.add_parser("baseline")
    bl.add_argument("--from-trace", required=True, dest="from_trace", help="a Message Trace export, CSV")
    bl.add_argument("--config", required=True, help="the receiving configuration folder (config.yaml, receiving.yaml)")
    bl.add_argument("--mailbox", action="append", default=[], required=True, help="CODE=ADDRESS of a pilot mailbox")
    bl.add_argument("--from", required=True, dest="first", help="the first queried day, in the branch zone")
    bl.add_argument("--to", required=True, dest="last", help="the last queried day, in the branch zone")
    bl.add_argument("--queried-at", required=True, dest="queried_at", help="when the trace was queried, ISO 8601 with offset")
    bl.set_defaults(run=baseline_trace)
    return top


def main(argv: Sequence[str] | None = None, out: TextIO | None = None) -> int:
    args = parser().parse_args(argv)
    run: Callable[[argparse.Namespace, TextIO], int] = args.run
    return run(args, out or sys.stdout)
