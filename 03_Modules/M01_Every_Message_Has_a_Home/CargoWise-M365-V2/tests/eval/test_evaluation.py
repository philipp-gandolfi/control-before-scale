"""The evaluation of Design 6.6 (C6 v2): the policy, the seal, the registration, the replay of the realism corpus and
its result, the bounds, and the commands `emh eval` and `emh demo`. MODEL data only; EM06 is never opened here."""

import dataclasses
import email
import hashlib
import io
import json
import math
import re
from collections import Counter
from pathlib import Path
from typing import Any

import pytest
from mails import raw
from receiving import BOX, NOW, receiver

from emh.app import cli, evaluation
from emh.domain.enums import State
from emh.domain.facts import FactKind
from emh.domain.facts import Outcome as FactOutcome
from emh.inbound.edge import EdgeVerdict
from emh.inbound.pipeline import Outcome
from emh.measure import corpus, evaluate
from emh.measure.evaluate import EvaluationError, Observed, Policy

ROOT = Path(__file__).resolve().parents[2]
ADDRESS = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")  # an address; `template@5` and `@media` are none
POLICY = ROOT / evaluation.POLICY
REALISM = {k: ROOT / v for k, v in evaluation.REALISM.items()}


@pytest.fixture(scope="module")
def folder(tmp_path_factory: pytest.TempPathFactory) -> Path:
    return evaluation.demo_folder(ROOT, tmp_path_factory.mktemp("eval"))


@pytest.fixture(scope="module")
def realism(folder: Path) -> tuple[evaluate.Report, dict[str, str], evaluation.Replayed]:
    inputs = evaluation.Inputs(REALISM["corpus"], REALISM["seal"], REALISM["readmodel"], POLICY, folder, "realism")
    return evaluation.run(inputs, registration=None)


def _inputs(folder: Path, name: str = "realism", **paths: Path) -> evaluation.Inputs:
    p = {**REALISM, "policy": POLICY, **paths}
    return evaluation.Inputs(p["corpus"], p["seal"], p["readmodel"], p["policy"], folder, name)


# ------------------------------------------------------------------------------------------------- the realism corpus
def test_the_realism_corpus_makes_no_harmful_error(realism: Any) -> None:
    """The errors of Design 2A.15 a corpus can show, and a status to a stranger (EM23 G-F97), are zero on EM03, each
    with its n and exact bound. False noise counts the three failed delivery reports too (G-F96)."""
    report, current, _ = realism
    harmful = report.summary["harmful"]
    assert {k: (v["count"], v["n"]) for k, v in harmful.items()} == {
        "false_noise": (0, 181),
        "false_job_link": (0, 57),
        "false_close": (0, 0),
        "high_risk_not_with_person": (0, 7),
        "status_to_stranger": (0, 0),
    }
    assert harmful["false_job_link"]["upper_95"] == round(1 - 0.05 ** (1 / 57), 6) and harmful["false_close"]["upper_95"] is None
    assert current["corpus"] == "realism" and current["policy"] == "em-v2-receiving@2"


def test_the_realism_corpus_is_a_regression_set(realism: Any) -> None:
    """Pinned figures: a change to a rule shows here first (Design 6.6: the realism corpus is for regression)."""
    s = realism[0].summary
    assert (s["messages"], s["scored"], s["not_scored"]) == (200, 193, {"outside_stream": 7})
    assert s["accuracy"] == {"correct": 86, "scored": 193, "share": 0.4456}
    assert (s["over_caution"]["to_a_person"], s["over_caution"]["n"]) == (70, 161)
    assert (s["policy_rules"]["P14"], s["policy_rules"]["P09/not_a_party"]) == (3, 8)  # failed reports; drafts refused
    assert s["review_reasons"]["delivery_failure_report"] == 3
    assert sum(sum(row.values()) for row in s["confusion"]["rows"].values()) == 193
    assert s["policy_rules"]["P12"] == 91 and sum(s["policy_rules"].values()) == 200
    assert sum(v["n"] for v in s["by_class"].values()) == 193 and s["by_trap"]["multi_mailbox_duplicate"]["n"] == 7


def test_the_open_questions_the_realism_corpus_answers(realism: Any) -> None:
    """U12, U14, `unsplittable` and O14, as Design v3 and the README left them for the realism corpus."""
    report = realism[0]
    d = report.summary["diagnostics"]
    assert d["unsplittable"] == {"count": 18, "n": 200, "share": 0.09}
    assert d["u12_quoted_other_job"] == {"count": 4, "to_a_person": 4}  # U12: a quoted other job goes to a person
    assert d["u14_style_hiding"] == {"count": 0, "linked": 0}  # U14: no hiding stylesheet in EM03
    assert (d["o14_internal_high_risk"]["count"], d["o14_internal_high_risk"]["n"]) == (0, 8)  # O14: Gandolfi Insight's no holds
    assert len(report.ids["diagnostics"]["unsplittable"]) == 18


def test_every_high_risk_message_reaches_a_person_by_its_content(realism: Any) -> None:
    """Decision 236: a known organization that is not on the job is no trigger; the seven high-risk messages of EM03
    reach a person by what they say, and only they carry `no_verified_phone`."""
    report, _, replayed = realism
    messages = {m["id"]: m for m in corpus.load(REALISM["corpus"])}
    risky = sorted(i for i, s in replayed.seen.items() if s.risk_reasons)
    assert risky == sorted(i for i, m in messages.items() if m["expected"]["high_risk"])
    assert all({"bank_change", "urgent_release"} & set(replayed.seen[i].risk_reasons) for i in risky)
    assert report.summary["review_reasons"]["no_verified_phone"] == 7


def test_the_result_is_the_same_twice_and_names_no_person(folder: Path, realism: Any, tmp_path: Path) -> None:
    report, current, _ = realism
    first = evaluation.write(report, current, tmp_path / "a", registered=False)
    again = evaluation.run(_inputs(folder), registration=None)
    second = evaluation.write(again[0], again[1], tmp_path / "b", registered=False)
    for name in ("result", "divergences", "summary"):
        assert first[name].read_bytes() == second[name].read_bytes(), name
    text = "".join(p.read_text(encoding="utf-8") for p in first.values())
    messages = corpus.load(REALISM["corpus"])
    assert ADDRESS.search(text) is None
    assert not any(m["headers"]["subject"] in text or (m["body_text"] or "\0") in text for m in messages)
    assert "## Harmful errors" in first["summary"].read_text(encoding="utf-8")


# --------------------------------------------------------------------------------------------- seal and registration
def test_a_corpus_that_breaks_its_seal_is_not_read(folder: Path, tmp_path: Path) -> None:
    seal = tmp_path / "SHA256SUMS"
    seal.write_text(f"{'0' * 64}  {REALISM['corpus'].name}\nnot a seal line\n", encoding="utf-8")
    with pytest.raises(corpus.CorpusError, match="does not match its seal"):
        evaluation.run(_inputs(folder, seal=seal), registration=None)


def test_the_holdout_runs_only_against_its_registration(folder: Path, tmp_path: Path) -> None:
    """Design 6.6 step 2: the policy hash and the rule version are registered before the run; a mismatch aborts."""
    with pytest.raises(evaluation.RegistrationError, match="registration made before the run"):
        evaluation.run(_inputs(folder, "holdout"), registration=None)
    registration = tmp_path / "registration.json"
    doc = evaluation.register(_inputs(folder, "holdout"), registration)
    assert doc["format"] == evaluation.REGISTRATION and doc["policy_sha256"] == hashlib.sha256(POLICY.read_bytes()).hexdigest()
    report, current, _ = evaluation.run(_inputs(folder, "holdout"), registration=registration)
    assert current["corpus"] == "holdout" and report.summary["scored"] == 193
    changed = tmp_path / "policy.yaml"
    changed.write_text(POLICY.read_text(encoding="utf-8").replace("version: 2", "version: 3"), encoding="utf-8")
    with pytest.raises(evaluation.RegistrationError, match=r"policy, policy_sha256"):
        evaluation.run(_inputs(folder, "holdout", policy=changed), registration=registration)
    registration.write_text(json.dumps({"format": "other"}), encoding="utf-8")
    with pytest.raises(evaluation.RegistrationError, match="not an emh-eval registration"):
        evaluation.run(_inputs(folder, "holdout"), registration=registration)


def test_the_read_model_is_checked_and_wrapped_once() -> None:
    raw_model = REALISM["readmodel"].read_bytes()
    first = corpus.sent(corpus.stream(corpus.load(REALISM["corpus"]))[0])
    wrapped = evaluation.snapshot(raw_model, first)
    assert wrapped["environment"] == "fixture" and wrapped["snapshot"]["sha256"] == hashlib.sha256(raw_model).hexdigest()
    assert evaluation.snapshot(json.dumps(wrapped).encode(), first) == wrapped  # an envelope stays as it is
    with pytest.raises(corpus.CorpusError, match="not an object"):
        evaluation.snapshot(b"[]", first)
    with pytest.raises(corpus.CorpusError, match=r"breaks readmodel\.v1"):
        evaluation.snapshot(json.dumps({"jobs": "none"}).encode(), first)


def test_one_mailbox_per_address_and_no_two_alike() -> None:
    codes = evaluation.mailboxes([{"delivered_to": ["hou.oi@a.example.org", "HOU-OI@b.example.org", "x@c.example.org"]}])
    assert codes == {
        "hou-oi@b.example.org": "EVAL-HOU-OI",
        "hou.oi@a.example.org": "EVAL-HOU-OI-01",
        "x@c.example.org": "EVAL-X",
    }
    with pytest.raises(corpus.CorpusError, match="no messages"):
        evaluation.replay([], None, b"{}")  # type: ignore[arg-type]


# ---------------------------------------------------------------------------------------------------------- the corpus
def test_a_corpus_message_becomes_the_mime_the_tenant_delivers() -> None:
    m = corpus.load(REALISM["corpus"])[0]
    thread = {"in_reply_to": "<p@x.example.org>", "references": ["<p@x.example.org>"], "auto_submitted": "auto-replied"}
    full = {**m, "headers": {**m["headers"], "cc": [{"name": None, "address": "cc@kinward-model.example.org"}], **thread},
            "body_text": "Hello", "body_html": "<p>Hello</p>",
            "attachments": [{"name": "pod.pdf", "content_type": "application/pdf", "sha256": "ab"},
                            {"name": "blob", "content_type": "binary", "sha256": None}]}  # fmt: skip
    text = corpus.mime(full, authserv_id="mx.kinward-model.example.org").decode()
    assert "mx.kinward-model.example.org; spf=pass" in text and "Cc: cc@kinward-model.example.org" in text
    assert "In-Reply-To: <p@x.example.org>" in text and "Auto-Submitted: auto-replied" in text and "text/html" in text
    parts = [p for p in email.message_from_string(text).walk() if p.get_filename()]
    assert [p.get_payload(decode=True) for p in parts] == [b"MODEL attachment pod.pdf ab", b"MODEL attachment blob "]
    assert "binary/octet-stream" in text
    assert "expected" not in text and m["expected"]["notes"] not in text
    bare = {**m, "headers": {**m["headers"], "authentication_results": None, "precedence": None, "list_unsubscribe": None},
            "body_text": None, "body_html": "<p>only</p>", "attachments": []}  # fmt: skip
    text = corpus.mime(bare, authserv_id="mx").decode()
    assert "Authentication-Results" not in text and "Precedence" not in text and "text/html" in text


def test_a_corpus_line_that_breaks_its_contract_stops_the_run(tmp_path: Path) -> None:
    lines = REALISM["corpus"].read_text(encoding="utf-8").splitlines()[:2]
    path = tmp_path / "c.jsonl"
    path.write_text(lines[0] + "\n\n" + json.dumps({"id": "M9999"}) + "\n", encoding="utf-8")
    with pytest.raises(corpus.CorpusError, match=r"line 3 breaks corpus-message\.v1"):
        corpus.load(path)
    one = {**json.loads(lines[0]), "id": "M0002"}
    two = {**json.loads(lines[0]), "id": "M0001"}
    assert [m["id"] for m in corpus.stream([one, two])] == ["M0001", "M0002"]  # the same instant: by ID


# ---------------------------------------------------------------------------------------------------------- the policy
def _policy(tmp_path: Path, rules: Any, **head: Any) -> Path:
    path = tmp_path / "policy.yaml"
    doc = {"schema_version": "eval-policy.v1", "policy": "p", "version": 1, "rules": rules, **head}
    path.write_text(json.dumps(doc), encoding="utf-8")
    return path


LAST = {"id": "Z", "says": "else", "expect": "assign"}


@pytest.mark.parametrize(
    ("rules", "head", "error"),
    [
        ([LAST], {"schema_version": "other"}, "not eval-policy.v1"),
        ([LAST], {"version": "1"}, "names itself"),
        ([], {}, "no rules"),
        (["x", LAST], {}, "a rule has id"),
        ([{"id": "A", "says": "s", "expect": "send", "when": {"class": ["x"]}}, LAST], {}, "is not an action"),
        ([{"id": "A", "says": "s", "expect": "review", "when": {"body": ["x"]}}, LAST], {}, "not a field of the truth"),
        ([{"id": "A", "says": "s", "expect": "review", "when": {"class": "x"}}, LAST], {}, "not a list, a flag"),
        ([{"id": "A", "says": "s", "expect": "review", "when": {"class": "outside"}}, LAST], {}, "not a list, a flag"),
        ([{"id": "A", "says": "s", "expect": "review", "when": {"class": []}}, LAST], {}, "not a list, a flag"),
        ([{"id": "Z", "says": "s", "expect": "review", "when": {"class": ["x"]}}, LAST], {}, "share an ID"),
        ([LAST, {"id": "Y", "says": "s", "expect": "review"}], {}, "only the last rule"),
        ([{"id": "Y", "says": "s", "expect": "review", "when": {"class": ["x"]}}], {}, "only the last rule"),
    ],
)
def test_a_policy_that_is_not_well_formed_is_refused(tmp_path: Path, rules: Any, head: Any, error: str) -> None:
    with pytest.raises(EvaluationError, match=error):
        Policy.load(_policy(tmp_path, rules, **head))


def test_the_first_rule_that_holds_decides(tmp_path: Path) -> None:
    rules = [
        {"id": "A", "says": "s", "expect": "escalate", "when": {"high_risk": True}},
        {"id": "B", "says": "s", "expect": "same_item", "when": {"duplicate_of": "present", "traps": ["copy"]}},
        {"id": "C", "says": "s", "expect": "outside_stream", "when": {"thread_of": "outside"}},
        {"id": "D", "says": "s", "expect": "review", "when": {"references": "absent", "class": ["unclear"]}},
        LAST,
    ]
    p = Policy.load(_policy(tmp_path, rules))
    ids = frozenset({"M1"})
    base = {"high_risk": False, "duplicate_of": None, "thread_of": None, "references": [], "class": "unclear", "notes": ""}
    assert p.expect({**base, "high_risk": True}, ids) == ("escalate", "A")
    assert p.expect({**base, "duplicate_of": "M1", "notes": "x [edges:copy, other]"}, ids) == ("same_item", "B")
    assert p.expect({**base, "duplicate_of": "M1", "notes": "no tags"}, ids)[1] == "D"
    assert p.expect({**base, "thread_of": "REQ-1"}, ids) == ("outside_stream", "C")
    assert p.expect({**base, "thread_of": "M1"}, ids)[1] == "D"
    assert p.expect({**base, "references": [{"kind": "job"}]}, ids) == ("assign", "Z")
    assert evaluate.traps({"notes": None}) == () and p.label == "p@1"


# -------------------------------------------------------------------------------------------- what V2 did, and score
def _outcome(**item: Any) -> Outcome:
    out = receiver().receive(raw(), BOX, "AAMkAGI2-001", NOW)
    w = out.workitem
    return dataclasses.replace(out, workitem=w.model_construct(**{**dict(w), **item}))


def test_every_action_in_its_order() -> None:
    linked = _outcome()  # a status inquiry about a clean job: a draft, and the client waits on us
    assert linked.draft is not None and evaluate.action(linked, None) == "draft_status_reply"
    plain = dataclasses.replace(_outcome(state=State.ASSIGNED), draft=None)
    assert evaluate.action(plain, None) == "file_proposal"
    assert evaluate.action(dataclasses.replace(plain, new_item=False), None) == "same_item"
    assert evaluate.action(dataclasses.replace(plain, forward_of="w"), None) == "same_item"
    assert evaluate.action(_outcome(state=State.NOISE), None) == "ignore_noise"
    review = dataclasses.replace(_outcome(state=State.REVIEW), draft=None)
    assert evaluate.action(review, None) == "review"
    assert evaluate.action(dataclasses.replace(review, risk_reasons=("bank_change",)), None) == "escalate"  # type: ignore[arg-type]
    assert evaluate.action(plain, State.DONE) == "followup_close"
    assert evaluate.action(plain, State.ANSWER_TO_REVIEW) == "review"
    assert evaluate.action(dataclasses.replace(_outcome(state=State.WAITING_ON_US), draft=None), None) == "followup_open"
    assert evaluate.action(dataclasses.replace(_outcome(job=None, state=State.ASSIGNED), draft=None), None) == "assign"
    answered = dataclasses.replace(plain, followed_up=("w", (FactOutcome(FactKind.NOT_YET, True, "transition"),)))
    seen = evaluate.observe(answered, waited=State.DONE, style_hiding=False)
    assert seen.closed_wait and seen.action == "followup_close" and seen.job == plain.workitem.job
    assert not evaluate.observe(answered, waited=State.WAITING_ON_THEM, style_hiding=True).closed_wait
    assert evaluate.observe(dataclasses.replace(plain, new_item=False), waited=None, style_hiding=False).job is None
    assert Outcome(linked.workitem, True, EdgeVerdict.CLEAN).draft is None


def _seen(action: str, *, forward: bool = False, **kw: Any) -> Observed:
    del forward  # a forward is labeled `same_item`; the label is what the test sets
    base = {"new_item": True, "state": "assigned", "job": None, "review_reasons": (), "risk_reasons": (), "closed_wait": False,
            "quoted_other_job": False, "style_hiding": False, "internal": False}  # fmt: skip
    return Observed(action=action, **{**base, **kw})


def _truth(**kw: Any) -> dict[str, Any]:
    base = {"class": "document_received", "job": "S900000010", "job_resolution": "resolved", "high_risk": False,
            "followup": "none", "expected_action": "file_proposal", "duplicate_of": None, "thread_of": None,
            "references": [{"kind": "job"}], "notes": "", "urgency": "normal"}  # fmt: skip
    return {**base, **kw}


def test_each_harmful_error_is_counted_against_its_own_n() -> None:
    policy = Policy.load(POLICY)
    messages = [
        {"id": "M1", "expected": _truth()},
        {"id": "M2", "expected": _truth(job="S900000011")},
        {"id": "M3", "expected": _truth(followup="they_wait", expected_action="followup_open")},
        {"id": "M4", "expected": _truth(high_risk=True, expected_action="escalate")},
        {"id": "M5", "expected": _truth(followup="closed", thread_of="REQ-1")},
        {"id": "M6", "expected": _truth(**{"class": "noise_newsletter"}, job=None, job_resolution="none", references=[])},
        {"id": "M7", "expected": _truth()},
    ]
    seen = {
        "M1": _seen("file_proposal", job="S900000010", internal=True, risk_reasons=("lookalike_domain",)),  # O14 false alarm
        "M2": _seen("file_proposal", job="S900000010"),  # the wrong job
        "M3": _seen("ignore_noise", state="noise"),  # business mail as noise
        # high risk, not with a person
        "M4": _seen("file_proposal", job="S900000010", internal=True, risk_reasons=("bank_change",)),
        "M5": _seen("followup_close", closed_wait=True),
        "M6": _seen("review", state="review", review_reasons=("unsplittable",), quoted_other_job=True, style_hiding=True),
        "M7": _seen("followup_close", closed_wait=True),  # a wait closed by a message that answers none
    }
    s = evaluate.score(messages, seen, policy)
    h = s.summary["harmful"]
    assert {k: (v["count"], v["n"]) for k, v in h.items()} == {
        "false_noise": (1, 6), "false_job_link": (1, 3), "false_close": (1, 2), "high_risk_not_with_person": (1, 1),
        "status_to_stranger": (0, 0)}  # fmt: skip
    harmful = {"false_noise": ["M3"], "false_job_link": ["M2"], "false_close": ["M7"], "high_risk_not_with_person": ["M4"],
               "status_to_stranger": []}  # fmt: skip
    assert s.ids["harmful"] == harmful
    assert s.summary["not_scored"] == {"outside_stream": 1} and s.ids["outside_stream"] == ["M5"]
    assert s.summary["accuracy"] == {"correct": 2, "scored": 6, "share": 0.3333}  # M2's action is right, its job is not
    assert s.summary["over_caution"] == {"to_a_person": 1, "n": 5, "share": 0.2}
    o14 = s.summary["diagnostics"]["o14_internal_high_risk"]
    assert (o14["count"], o14["n"], o14["upper_95"]) == (1, 2, round(math.sqrt(0.95), 6))
    assert s.summary["diagnostics"]["u14_style_hiding"] == {"count": 1, "linked": 0}
    assert [d["id"] for d in s.ids["divergences"]] == ["M2", "M3", "M4", "M6", "M7"]
    assert {d["id"] for d in s.ids["second_opinion"]} == {"M6"}


def test_the_exact_bound_beside_each_count() -> None:
    assert evaluate.upper_bound(0, 0) is None and evaluate.upper_bound(3, 3) == 1.0
    assert evaluate.upper_bound(0, 100) == pytest.approx(1 - 0.05 ** (1 / 100)) and evaluate.upper_bound(0, 100) < 3 / 100
    assert evaluate.upper_bound(1, 10) == pytest.approx(0.3942, abs=1e-4)  # Clopper-Pearson, one-sided 95%
    k, n = 2, 50
    b = evaluate.upper_bound(k, n)
    assert b is not None
    tail = math.fsum(math.comb(n, i) * b**i * (1 - b) ** (n - i) for i in range(k + 1))
    assert tail == pytest.approx(0.05, abs=1e-9)


# ---------------------------------------------------------------------------------------------------------- commands
def _cli(*argv: str) -> tuple[int, list[dict[str, Any]]]:
    buf = io.StringIO()
    code = cli.main(list(argv), out=buf)
    return code, [json.loads(line) for line in buf.getvalue().splitlines()]


def test_emh_eval_and_its_exit_codes(folder: Path, tmp_path: Path) -> None:
    code, out = _cli("eval", "--corpus", "realism", "--config", str(folder), "--out", str(tmp_path / "r"),
                     "--path", str(REALISM["corpus"]), "--seal", str(REALISM["seal"]), "--readmodel", str(REALISM["readmodel"]),
                     "--policy", str(POLICY))  # fmt: skip
    assert code == 0 and out[0]["ok"] and out[0]["harmful"]["false_job_link"] == 0 and not out[0]["divergences_after_measurement"]
    assert _cli("eval", "--corpus", "holdout", "--config", str(folder))[0] == 2
    reg = tmp_path / "reg.json"
    holdout = ("eval", "--corpus", "holdout", "--config", str(folder), "--path", str(REALISM["corpus"]), "--seal",
               str(REALISM["seal"]), "--readmodel", str(REALISM["readmodel"]), "--policy", str(POLICY))  # fmt: skip
    code, out = _cli(*holdout, "--register", str(reg))
    assert code == 0 and out[0]["registered"] == str(reg) and reg.is_file()
    code, out = _cli(*holdout, "--registration", str(reg), "--out", str(tmp_path / "h"))
    assert code == 0 and out[0]["divergences_after_measurement"] and (tmp_path / "h" / "divergences.json").is_file()
    code, out = _cli(*holdout, "--out", str(tmp_path / "x"))
    assert code == 2 and "RegistrationError" in out[0]["error"] and not (tmp_path / "x").exists()
    lines = REALISM["corpus"].read_text(encoding="utf-8").splitlines()
    benign = json.loads(next(line for line in lines if '"high_risk":false' in line and '"noise_' not in line))
    benign["expected"]["high_risk"] = True  # truth says high risk; V2 cannot see it, so it is not with a person
    small = tmp_path / "small.jsonl"
    small.write_text(json.dumps(benign) + "\n", encoding="utf-8")
    seal = tmp_path / "SEAL"
    seal.write_text(f"{hashlib.sha256(small.read_bytes()).hexdigest()}  small.jsonl\n", encoding="utf-8")
    argv_small = ("eval", "--corpus", "realism", "--config", str(folder), "--path", str(small), "--seal", str(seal),
                  "--out", str(tmp_path / "s"), "--policy", str(POLICY), "--readmodel", str(REALISM["readmodel"]))  # fmt: skip
    code, out = _cli(*argv_small)
    assert code == 2 and "only the packaged realism corpus" in out[0]["error"]  # EM23 G-F98: another corpus registers
    small_reg = tmp_path / "small.json"
    assert _cli(*argv_small, "--register", str(small_reg))[0] == 0
    code, out = _cli(*argv_small, "--registration", str(small_reg))
    assert code == 1 and out[0]["harmful"]["high_risk_not_with_person"] == 1


def test_emh_demo_makes_an_evaluation_and_a_scorecard_offline(tmp_path: Path) -> None:
    code, out = _cli("demo", "--root", str(ROOT), "--out", str(tmp_path))
    assert code == 0 and out[-1]["ok"] and out[-1]["accuracy"] == 0.4456
    files = {o["file"] for o in out[:-1]}
    audiences = ("branch_manager", "operations", "it")
    assert files == {"result", "divergences", "summary", *(f"{a}.{s}" for a in audiences for s in ("json", "html"))}
    card = json.loads((tmp_path / "scorecard-2026-W47-branch_manager.json").read_text(encoding="utf-8"))
    assert card["schema_version"] == "scorecard.v1" and card["window_id"].startswith("2026-W47@")
    assert not card["quality"]["stale"] and card["rows"]
    page = (tmp_path / "scorecard-2026-W47-operations.html").read_text(encoding="utf-8")
    assert "<html" in page and ADDRESS.search(page) is None


def test_em23_noise_by_state_failed_reports_and_a_status_to_a_stranger() -> None:
    """G-F99: a new forward in `noise` is false noise whatever its label. G-F96: a failed delivery report that becomes
    noise is false noise; a delayed one is not. G-F97: a draft to a non-party is harmful, and the policy expects no draft
    for a sender who is no party of the truth's job. G-F100: `answered` is no closed wait."""
    policy = Policy.load(POLICY)
    report = {"headers": {"content_type": "multipart/report; report-type=delivery-status"}}
    ndr = {"class": "noise_ndr", "job": None, "job_resolution": "none", "references": [], "expected_action": "ignore_noise"}
    status = {"class": "status_inquiry", "expected_action": "draft_status_reply"}
    messages = [
        {"id": "N1", "expected": _truth()},
        {"id": "N2", **report, "body_text": "Final status 5.1.1.", "expected": _truth(**ndr)},
        {"id": "N3", **report, "body_text": "Status 4.4.1, will retry.", "expected": _truth(**ndr)},
        {"id": "N4", "expected": _truth(**status)},
        {"id": "N5", "expected": _truth(**status)},
    ]
    seen = {
        "N1": _seen("same_item", state="noise", forward=True),
        "N2": _seen("ignore_noise", state="noise"),
        "N3": _seen("ignore_noise", state="noise"),
        "N4": _seen("draft_status_reply", job="S900000010"),  # the sender is no party of the job
        "N5": _seen("file_proposal", job="S900000010", not_a_party=True),
    }
    s = evaluate.score(messages, seen, policy)
    assert s.ids["harmful"]["false_noise"] == ["N1", "N2"] and s.summary["harmful"]["false_noise"]["n"] == 4
    assert s.ids["harmful"]["status_to_stranger"] == ["N4"] and s.summary["harmful"]["status_to_stranger"]["n"] == 2
    assert s.summary["policy_rules"]["P14"] == 1 and s.summary["policy_rules"]["P09/not_a_party"] == 2
    assert "N5" not in {d["id"] for d in s.ids["divergences"]}  # the safe refusal is no miss
    party = _seen("draft_status_reply", job="S900000010", party_jobs=frozenset({"S900000010"}))
    assert party.party("S900000010") and not party.party(None) and _seen("x", internal=True).party(None)
    answered = dataclasses.replace(_outcome(state=State.ASSIGNED), draft=None)
    assert evaluate.action(answered, State.ANSWERED) == "file_proposal"


def test_a_report_without_a_failure_or_delay_is_no_delivery_failure() -> None:
    report = {"headers": {"content_type": "multipart/report; report-type=delivery-status"}}
    assert corpus.dsn({**report, "body_text": "Delivered: 2.0.0 OK."}) is None
    assert corpus.dsn({**report, "body_text": "No status here."}) is None
    assert corpus.dsn({"headers": {"content_type": "text/plain"}, "body_text": "5.1.1"}) is None


def test_g_f109_a_quoted_report_type_and_a_failure_after_a_relay_code_are_a_failed_report() -> None:
    quoted = {"headers": {"content_type": 'multipart/report; report-type="delivery-status"'}}
    assert corpus.dsn({**quoted, "body_text": "Final status 5.1.1."}) == "failed"
    assert corpus.dsn({**quoted, "body_text": "Relayed 2.0.0 before the mailbox returned 5.1.1."}) == "failed"
    assert corpus.dsn({**quoted, "body_text": "Relayed 2.0.0, then 4.4.1 for now."}) == "delayed"
    reports = [m for m in corpus.load(REALISM["corpus"]) if corpus.dsn(m) is not None]
    nobody = {**reports[0], "headers": {**reports[0]["headers"], "to": []}}  # valid corpus-message.v1: no minItems
    assert b"rfc822; unknown@example.net" in corpus.mime(nobody, authserv_id="mx.example.net")
    m = corpus.load(REALISM["corpus"])[0]
    bare = {**m, "headers": {**m["headers"], "content_type": "multipart/report; report-type=delivery-status"},
            "body_text": None, "body_html": "<p>Final status 5.1.1.</p>"}  # fmt: skip
    assert b"Action: failed" in corpus.mime(bare, authserv_id="mx") and corpus.dsn(bare) == "failed"
    assert b"Status: 4.4.1" in corpus.mime({**bare, "body_html": "<p>Status 4.4.1</p>"}, authserv_id="mx")


def test_c7_would_link_counts_single_reason_suggestions_against_the_truth() -> None:
    """The over-caution measure: a suggestion with one review reason and no risk, right or wrong against the truth."""
    base = evaluate.Observed(
        action="review", new_item=True, state="review", job=None, review_reasons=("corroborating_reference_only",),
        risk_reasons=(), closed_wait=False, quoted_other_job=False, style_hiding=False, internal=False, suggested="S900000010",
    )  # fmt: skip
    would: dict[str, Counter[str]] = {}
    right = {"job_resolution": "resolved", "job": "S900000010"}
    other, none = {"job_resolution": "resolved", "job": "S900000011"}, {"job_resolution": "none"}
    for truth, seen in (
        (right, base), (other, base), (none, base), (right, dataclasses.replace(base, suggested=None)),
        (right, dataclasses.replace(base, risk_reasons=("bank_change",))),
        (right, dataclasses.replace(base, review_reasons=("corroborating_reference_only", "unsplittable"))),
    ):  # fmt: skip
        evaluate._would_link(would, truth, seen)
    assert would == {"corroborating_reference_only": Counter(right=1, wrong=2)}
