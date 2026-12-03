"""`emh eval` and `emh demo` (Design 5.3 and 6.6; C6 v2).

The evaluation of a corpus, in the order of Design 6.6:

1. the seal: the corpus's SHA-256 against its seal file; a mismatch stops before a message is read;
2. the registration: for the holdout, the policy hash, the configuration digest, the code digest, the corpus and the
   read model must match the registration made before the run (`--register`); a mismatch stops with no result;
3. the replay: every message in the order it was sent, through the receiving pipeline as the page worker wires it,
   with the state of the messages before it, against the read-model snapshot (taken a minute before each message, so
   the snapshot is never stale in a replay); one mailbox per address the corpus delivers to, on the pilot's template;
4. the expected action from the registered policy, the corpus's own as the second opinion;
5. the result: `result.json` with aggregates only, `divergences.json` with the rows that name a message. For the
   holdout the divergence file is read only after the first measurement is recorded.

`emh demo` runs the same on the realism corpus with the package's MODEL configuration and builds the Monday Scorecard
for the corpus's week from the replayed work items, offline: no tenant, no database, no clock (O13).
"""

import copy
import datetime as dt
import hashlib
import json
import re
import shutil
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import emh
from emh import contracts
from emh.app.worker import Configuration
from emh.domain.model import WorkItem
from emh.inbound import mime
from emh.inbound.pipeline import Receiver
from emh.measure import charter, corpus, evaluate, render, scorecard, weeks
from emh.measure.evaluate import Observed, Policy, Report

SNAPSHOT_AGE = dt.timedelta(minutes=1)
FORMAT = "emh-eval/1"
REGISTRATION = "emh-eval-registration/1"
REGISTERED = ("corpus", "corpus_sha256", "readmodel_sha256", "policy", "policy_sha256", "configuration_digest", "rule_version",
              "code_sha256", "package")  # fmt: skip
DEMO = {  # the offline demo's configuration: the package's MODEL files, copied as the worker and sweeper load them
    "receiving.yaml": "config/examples/receiving-hou01.yaml",
    "config.yaml": "config/examples/pilot-hou01.yaml",
    "template.yaml": "config/examples/templates/ocean-import-clerk.v5.yaml",
    "intent-rules.yaml": "config/rules/intent-model.v1.yaml",
    "quote-markers.yaml": "config/examples/quote-markers.yaml",
    "confusables.txt": "data/unicode/18.0.0/confusables.txt",
    "filing-matrix.yaml": "config/examples/filing-matrix.yaml",
    "scorecard.yaml": "config/examples/scorecard-hou01.yaml",
    "metrics.yaml": "config/examples/metrics.yaml",
}
REALISM = {
    "corpus": "corpus/realism/EM03_corpus_v1.jsonl",
    "seal": "corpus/realism/SHA256SUMS",
    "readmodel": "corpus/realism/EM03_readmodel_v1.json",
}
POLICY = "config/rules/eval-policy.v1.yaml"
REALISM_SHA256 = "47b33a8efd95a75062200aa9261df91f563ecdc89f5ac033ab4e1a509947be08"  # EM03; any other corpus registers


class RegistrationError(ValueError):
    """A holdout run whose policy, configuration, code or inputs are not the ones registered; no result is made."""


@dataclass(slots=True)
class _Clock:
    at: dt.datetime

    def __call__(self) -> dt.datetime:
        return self.at


@dataclass(frozen=True, slots=True)
class Inputs:
    corpus: Path
    seal: Path
    readmodel: Path
    policy: Path
    folder: Path  # the receiving configuration, as `emh receiving check` reads it
    name: str  # realism or holdout


def code_digest() -> str:
    """The SHA-256 of the lines `<sha256>  <path>` for every source, schema and data file of the package."""
    root = Path(emh.__file__).parent
    files = sorted(
        p for p in root.rglob("*") if p.is_file() and p.suffix in {".py", ".json", ".yaml"} and "__pycache__" not in p.parts
    )
    lines = "".join(f"{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(root).as_posix()}\n" for p in files)
    return hashlib.sha256(lines.encode("utf-8")).hexdigest()


def snapshot(raw: bytes, first: dt.datetime) -> dict[str, Any]:
    """The corpus's read model as `readmodel.v1`: as it is when it carries the contract's envelope, else wrapped in one,
    environment `fixture`, with the file's SHA-256. The export time is set before each message (`replay`)."""
    doc = json.loads(raw)
    if not isinstance(doc, dict):
        raise corpus.CorpusError("the read model is not an object")
    if doc.get("schema_version") != "readmodel.v1":
        jobs, orgs = doc.get("jobs") or [], doc.get("organizations") or {}
        doc = {
            "schema_version": "readmodel.v1",
            "environment": "fixture",
            "snapshot": {
                "exported_at": (first - SNAPSHOT_AGE).isoformat(),
                "row_counts": {"jobs": len(jobs), "organizations": len(orgs)},
                "sha256": hashlib.sha256(raw).hexdigest(),
            },
            **doc,
        }  # fmt: skip
    errors = contracts.check("readmodel.v1", doc)
    if errors:
        raise corpus.CorpusError(f"the read model breaks readmodel.v1: {errors[0]}")
    return doc


def mailboxes(messages: Sequence[Mapping[str, Any]]) -> dict[str, str]:
    """One mailbox code per address the corpus delivers to: `EVAL-` and the address's local part."""
    found = sorted({str(a).lower() for m in messages for a in m.get("delivered_to") or []})
    codes: dict[str, str] = {}
    for address in found:
        code = ("EVAL-" + re.sub(r"[^A-Z0-9]+", "-", address.split("@", 1)[0].upper()).strip("-"))[:32].rstrip("-")
        while code in codes.values():
            code = code[:29] + f"-{len(codes) % 100:02d}"
        codes[address] = code
    return codes


def _config(conf: Configuration, codes: Mapping[str, str]) -> dict[str, Any]:
    config = copy.deepcopy(dict(conf.config))
    pilot = config["mailboxes"][0]
    config["mailboxes"] = [*config["mailboxes"], *({**pilot, "code": code} for code in sorted(codes.values()))]
    return config


@dataclass(frozen=True, slots=True)
class Replayed:
    seen: dict[str, Observed]
    items: dict[str, WorkItem]
    config: dict[str, Any]  # the configuration the replay ran with: the pilot's and the corpus's mailboxes


def replay(messages: Sequence[Mapping[str, Any]], conf: Configuration, readmodel_raw: bytes) -> Replayed:
    stream = corpus.stream(messages)
    if not stream:
        raise corpus.CorpusError("the corpus has no messages")
    first = corpus.sent(stream[0])
    model = snapshot(readmodel_raw, first)
    codes = mailboxes(stream)
    config = _config(conf, codes)
    clock = _Clock(first)
    receiver = Receiver(
        settings=conf.settings, config=config, template=conf.template, ruleset=conf.ruleset, markers=conf.markers,
        readmodel=model, confusables=conf.confusables, clock=clock,
    )  # fmt: skip
    seen: dict[str, Observed] = {}
    for m in stream:
        clock.at = at = corpus.sent(m)
        model["snapshot"] = {**model["snapshot"], "exported_at": (at - SNAPSHOT_AGE).isoformat()}
        raw = corpus.mime(m, authserv_id=conf.settings.own_authserv_id)
        address = str((m.get("delivered_to") or [""])[0]).lower()
        outcome = receiver.receive(raw, codes[address], f"eval-{m['id']}", at)
        waited = receiver.items[outcome.followed_up[0]].state if outcome.followed_up else None
        parsed = mime.parse(raw, receiver.caps)
        org = receiver._org_of(parsed.sender)
        party_jobs = frozenset(n for n, f in receiver.index.jobs.items() if org is not None and org in f.parties)
        seen[str(m["id"])] = evaluate.observe(outcome, waited=waited, style_hiding=parsed.style_hiding, party_jobs=party_jobs)
    return Replayed(seen, dict(receiver.items), config)


def identity(inputs: Inputs, conf: Configuration, policy: Policy, corpus_sha256: str) -> dict[str, str]:
    return {
        "corpus": inputs.name,
        "corpus_sha256": corpus_sha256,
        "readmodel_sha256": hashlib.sha256(inputs.readmodel.read_bytes()).hexdigest(),
        "policy": policy.label,
        "policy_sha256": policy.sha256,
        "configuration_digest": conf.digest,
        "rule_version": conf.rule_version,
        "code_sha256": code_digest(),
        "package": emh.__version__,
    }


def register(inputs: Inputs, out: Path) -> dict[str, str]:
    """The registration before a run: the seal checked, then every input and the policy named by its SHA-256."""
    digest = corpus.verify_seal(inputs.corpus, inputs.seal)
    doc = {"format": REGISTRATION, **identity(inputs, Configuration.load(inputs.folder), Policy.load(inputs.policy), digest)}
    out.write_text(json.dumps(doc, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return doc


def check_registration(current: Mapping[str, str], registration: Path) -> None:
    doc = json.loads(registration.read_text(encoding="utf-8"))
    if not isinstance(doc, dict) or doc.get("format") != REGISTRATION:
        raise RegistrationError("the registration is not an emh-eval registration")
    differ = [name for name in REGISTERED if doc.get(name) != current[name]]
    if differ:
        raise RegistrationError(f"not as registered: {', '.join(differ)}")


def run(inputs: Inputs, *, registration: Path | None) -> tuple[Report, dict[str, str], Replayed]:
    """Seal, registration, replay and score. The holdout needs its registration; the realism corpus checks one when
    it is given."""
    digest = corpus.verify_seal(inputs.corpus, inputs.seal)
    conf, policy = Configuration.load(inputs.folder), Policy.load(inputs.policy)
    current = identity(inputs, conf, policy, digest)
    if registration is not None:
        check_registration(current, registration)
    elif inputs.name == "holdout":
        raise RegistrationError("the holdout runs only against a registration made before the run")
    elif digest != REALISM_SHA256:  # a corpus labeled realism that is not EM03 (EM23 G-F98)
        raise RegistrationError("only the packaged realism corpus runs without a registration")
    messages = corpus.load(inputs.corpus)
    replayed = replay(messages, conf, inputs.readmodel.read_bytes())
    report = evaluate.score(messages, replayed.seen, policy)
    return report, current, replayed


def write(report: Report, current: Mapping[str, str], out: Path, *, registered: bool) -> dict[str, Path]:
    out.mkdir(parents=True, exist_ok=True)
    head = {"format": FORMAT, "inputs": dict(current), "registered": registered}
    paths = {"result": out / "result.json", "divergences": out / "divergences.json", "summary": out / "summary.md"}
    paths["result"].write_text(json.dumps({**head, **report.summary}, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    paths["divergences"].write_text(json.dumps({**head, **report.ids}, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    paths["summary"].write_text(summary(report.summary, current), encoding="utf-8")
    return paths


def _bound(value: float | None) -> str:
    return "no case" if value is None else f"{value:.4f}"


def summary(doc: Mapping[str, Any], current: Mapping[str, str]) -> str:
    """The result in words, for a person: aggregates only, like `result.json`."""
    lines = [
        f"# Evaluation of the {current['corpus']} corpus",
        "",
        f"Policy {current['policy']} (SHA-256 `{current['policy_sha256'][:16]}…`), rules {current['rule_version']}, "
        f"package {current['package']}. {doc['messages']} messages, {doc['scored']} scored, "
        f"{doc['not_scored']['outside_stream']} outside the stream.",
        "",
        "## Harmful errors (Design 2A.15)",
        "",
        "| Error | Count | n | Upper bound, 95% | Target |",
        "|---|---|---|---|---|",
    ]
    for name, h in doc["harmful"].items():
        lines.append(f"| {name} | {h['count']} | {h['n']} | {_bound(h['upper_95'])} | {h['target']} |")
    a, o, s = doc["accuracy"], doc["over_caution"], doc["second_opinion"]
    lines += [
        "",
        f"Action accuracy {a['correct']} of {a['scored']} ({a['share']}). Over-caution: {o['to_a_person']} of {o['n']} cases "
        f"that expect no person went to the review list ({o['share']}). The corpus's own expected action agrees with "
        f"the policy in {s['policy_agrees']} of {s['n']} cases and with V2 in {s['v2_agrees']}.",
        "",
        "## Confusion matrix (rows: the policy, columns: V2)",
        "",
        "| expected | " + " | ".join(doc["confusion"]["labels"]) + " |",
        "|---|" + "---|" * len(doc["confusion"]["labels"]),
    ]
    for expected, row in doc["confusion"]["rows"].items():
        lines.append(f"| {expected} | " + " | ".join(str(row.get(a, 0)) for a in doc["confusion"]["labels"]) + " |")
    d = doc["diagnostics"]
    lines += [
        "",
        "## Open questions the corpus answers",
        "",
        f"- `unsplittable`: {d['unsplittable']['count']} of {d['unsplittable']['n']} messages ({d['unsplittable']['share']}).",
        f"- U12, a quoted token of another job: {d['u12_quoted_other_job']['count']} messages, "
        f"{d['u12_quoted_other_job']['to_a_person']} of them with a person.",
        f"- U14, a stylesheet that can hide content: {d['u14_style_hiding']['count']} messages, "
        f"{d['u14_style_hiding']['linked']} linked automatically.",
        f"- O14, Kinward Freight's own mail and the high-risk scan: {d['o14_internal_high_risk']['count']} of "
        f"{d['o14_internal_high_risk']['n']} internal messages tripped it without being high risk.",
        "",
    ]
    return "\n".join(lines)


# ---------------------------------------------------------------------------------------------------------------- demo
def demo_folder(root: Path, out: Path) -> Path:
    folder = out / "config"
    folder.mkdir(parents=True, exist_ok=True)
    for name, source in DEMO.items():
        shutil.copyfile(root / source, folder / name)
    return folder


def demo_scorecards(replayed: Replayed, folder: Path, readmodel_raw: bytes, out: Path, week: str) -> dict[str, Path]:
    """The Monday Scorecard of the corpus's week for each audience, built from the replayed work items as the sweeper
    builds it, at Monday 08:00 of the next week, with every corpus mailbox in the pilot's team and fresh rounds."""
    conf, found = Configuration.load(folder), charter.Measurement.load(folder)
    zone_name = str(conf.config["calendar"]["time_zone"])
    at = weeks.due(week, zone_name)
    model = snapshot(readmodel_raw, at)
    model["snapshot"] = {**model["snapshot"], "exported_at": (at - SNAPSHOT_AGE).isoformat()}
    team = str(conf.config["mailboxes"][0]["team_code"])
    boxes = [str(m["code"]) for m in replayed.config["mailboxes"]]
    q = scorecard.quality(
        at=at,
        last_rounds=dict.fromkeys(boxes, at - SNAPSHOT_AGE),
        exported_at=at - SNAPSHOT_AGE,
        max_readmodel_minutes=int(conf.config["readmodel"]["max_age_minutes"]),
        delta_window=dt.timedelta(minutes=15),
        charter=found.charter,
    )
    paths: dict[str, Path] = {}
    for audience in found.charter.audiences:
        doc = scorecard.build(
            week=week, audience=audience, zone_name=zone_name, items=replayed.items.values(),
            team_of=dict.fromkeys(boxes, team).get, readmodel=model, catalog=found.catalog, charter=found.charter, q=q, at=at,
        )  # fmt: skip
        page = render.page(doc, branch=str(model["branch"]["code"]), catalog=found.catalog, signed=found.charter.signed)
        for suffix, text in (("json", json.dumps(doc, indent=2, sort_keys=True) + "\n"), ("html", page)):
            path = out / f"scorecard-{week}-{audience}.{suffix}"
            path.write_text(text, encoding="utf-8")
            paths[f"{audience}.{suffix}"] = path
    return paths


def demo(root: Path, out: Path) -> dict[str, Path]:
    """The offline pilot week: the realism corpus through the pipeline, its evaluation and its scorecard."""
    folder = demo_folder(root, out)
    inputs = Inputs(
        root / REALISM["corpus"], root / REALISM["seal"], root / REALISM["readmodel"], root / POLICY, folder, "realism"
    )
    report, current, replayed = run(inputs, registration=None)
    paths = write(report, current, out, registered=False)
    first = corpus.sent(corpus.stream(corpus.load(inputs.corpus))[0])
    week = weeks.week_of(first, str(Configuration.load(folder).config["calendar"]["time_zone"]))
    paths |= demo_scorecards(replayed, folder, inputs.readmodel.read_bytes(), out, week)
    return paths
