"""Domain validators: what a JSON Schema cannot check (Appendix D, the second layer).

Each function takes a contract object as parsed JSON and returns a list of problems; empty means valid.
The pydantic models call them, and so does the schema checker in `emh.contracts`.
"""

import datetime as dt
import re
from collections.abc import Mapping, Sequence
from itertools import pairwise
from typing import Any

from emh.domain import keys, window
from emh.domain.enums import ClientTier, Effect, State
from emh.domain.errors import DomainError
from emh.domain.states import RESTRICTED, TRANSITIONS

_SPEED = {"same_business_day": 0, "next_business_day": 1, "two_business_days": 2}


def need_match(pattern: str, value: str, message: str) -> None:
    if re.fullmatch(pattern.removeprefix("^").removesuffix("$"), value) is None:
        raise ValueError(message)


def action_domain(key: Mapping[str, Any], key_hash: str, tuple_b64: str, label: str) -> list[str]:
    try:
        ak = keys.ActionKey(Effect(key["effect"]), key["business_id"], key["target_instance"], key["window_id"])
    except (DomainError, ValueError) as exc:
        return [f"key invalid: {exc}"]
    errors = keys.check_stored(ak, key_hash, tuple_b64, label)
    errors += window.check(key["window_id"])
    if ak.effect is Effect.QUOTE_REMIND and "|reminder:end:" in ak.business_id:  # ENT28
        try:
            dt.date.fromisoformat(ak.business_id.rsplit(":", 1)[1])
        except ValueError:
            errors.append("the reminder before the end names no real date (ENT28)")
    return errors


def workitem_domain(item: Mapping[str, Any]) -> list[str]:
    errors: list[str] = []
    seen: set[tuple[str, str]] = set()
    for d in item.get("deliveries", []):
        pair = (d["mailbox_code"], d["immutable_id_hash"])
        if pair in seen:
            errors.append("duplicate delivery")
        seen.add(pair)
    if item.get("job_resolution") == "resolved":
        named = {r["resolved_job"] for r in item.get("references") or [] if r.get("resolved_job")}
        if named != {item.get("job")}:
            errors.append("resolved tokens name more than one job")
        parent = (item.get("thread") or {}).get("parent_job")
        if parent and parent != item.get("job"):
            errors.append("thread names another job")
        errors += _linked_tokens(item.get("references") or [], item.get("job"))
    history: Sequence[Mapping[str, Any]] = item.get("history") or []
    for h in history:
        pair = (State(h["from"]), State(h["to"]))
        if pair not in TRANSITIONS:
            errors.append(f"transition {h['from']}->{h['to']} not allowed")
        elif pair in RESTRICTED and h["fact"] not in RESTRICTED[pair]:
            errors.append(f"{h['from']}->{h['to']} only by {', '.join(sorted(RESTRICTED[pair]))}")
    last = history[-1] if history else {}
    phone_edge = (last.get("from"), last.get("to"), last.get("fact")) == ("waiting_on_us", "done", "answered_by_phone")
    method = (item.get("closure") or {}).get("method")
    if method == "person_answered_by_phone" and not phone_edge:
        errors.append("a phone closure without its transition")
    if phone_edge and method != "person_answered_by_phone":  # ENT25 in both directions (EM11 G-E05)
        errors.append("a phone transition without the phone closure")
    if history and history[-1]["to"] != item.get("state"):
        errors.append("history does not end in the current state")
    for a, b in pairwise(history):
        if a["to"] != b["from"]:
            errors.append("history is not a chain")
            break
    return errors


def _linked_tokens(refs: Sequence[Mapping[str, Any]], job: Any) -> list[str]:
    """On a linked item every token agrees (EM09 G-C01, EM11 G-E01 and G-E02): the stored item carries the
    evidence, not a flag that claims it."""
    errors: list[str] = []
    for r in refs:
        if r.get("folded"):
            errors.append("a linked item carries a folded reference")
        if r.get("kind") == "cw_job" and r.get("evidence") == "E2" and r.get("readmodel_matches") != 1:
            errors.append("an E2 job number does not name exactly one job")
        if r.get("kind") == "cw_job" and r.get("readmodel_matches") == 1 and r.get("value_norm") != r.get("resolved_job"):
            errors.append("a job number resolved to a different job than its text")
        if r.get("readmodel_matches", 0) > 1:
            matched = r.get("matched_jobs")
            if (
                not isinstance(matched, list)
                or len(matched) != r["readmodel_matches"]
                or len(set(matched)) != len(matched)
                or job not in matched
            ):
                errors.append("a token with several matches does not list the linked job among them")
    return errors


def template_upgrade_errors(old: Mapping[str, Any], new: Mapping[str, Any]) -> list[str]:
    """A new version of the same template may rename folders, never a master category (Graph cannot rename one,
    F38). A new meaning needs a new code or a new purpose (EM11 G-E03)."""
    if old["template"] != new["template"]:
        return ["an upgrade keeps the template name"]
    errors: list[str] = []
    if new["version"] <= old["version"]:
        errors.append("an upgrade raises the version")
    before = {c["code"]: c["name"] for c in old["categories"]}
    for c in new["categories"]:
        if c["code"] in before and before[c["code"]] != c["name"]:
            errors.append(f"category {c['code']} changes its name; a master category cannot be renamed")
    return errors


def event_domain(event: Mapping[str, Any]) -> list[str]:
    if event.get("corrects_event_id") is not None and event.get("corrects_event_id") == event.get("event_id"):
        return ["an event cannot correct itself"]
    return []


def template_domain(t: Mapping[str, Any]) -> list[str]:
    errors: list[str] = []
    cal = t["calendar"]
    try:
        window.zone(cal["time_zone"])
    except DomainError:
        errors.append("unknown zone")
    if cal["opens"] >= cal["closes"]:
        errors.append("opens is not before closes")
    codes = [a["code"] for a in t["areas"]]
    if len(codes) != len(set(codes)):
        errors.append("area codes not unique")
    errors += [
        f"area {a['code']} name does not start with its code" for a in t["areas"] if not a["name"].startswith(a["code"] + " ")
    ]
    cats = [c["code"] for c in t["categories"]]
    if len(cats) != len(set(cats)):
        errors.append("category codes not unique")
    q = t["quotes"]
    if q["reminders_days"] != sorted(q["reminders_days"]):
        errors.append("reminder days are not in order")
    thresholds = t["client_tier"]["thresholds"]
    if any(b <= a for a, b in pairwise(thresholds)):
        errors.append("client tier thresholds do not rise")
    tiers = [x.value for x in ClientTier]
    speeds = [_SPEED[t["waiting"]["they_wait"][k]] for k in tiers]
    if speeds != sorted(speeds):
        errors.append("a larger client waits longer than a smaller one")
    shifts = [t["waiting"]["tier_shift"].get(k, 0) for k in tiers]
    if shifts != sorted(shifts):
        errors.append("a smaller client gets faster deadlines than a larger one")
    areas = {a["name"]: {c["name"] for c in a.get("children", [])} for a in t["areas"]}
    managed = {a["name"] for a in t["areas"] if a.get("managed", True)}
    kids = {c["name"] for c in t["client_folder"]["children"]}
    for parent, children in [(a["name"], a.get("children", [])) for a in t["areas"]] + [
        ("client folder", t["client_folder"]["children"])
    ]:
        purposes = [c["purpose"] for c in children]
        if len(purposes) != len(set(purposes)) or len(children) != len({c["name"] for c in children}):
            errors.append(f"{parent}: child names and purposes must be unique")
    unmanaged = [a for a in t["areas"] if not a.get("managed", True)]
    errors += [f"area {a['code']} is unmanaged and has children" for a in unmanaged if a.get("children")]

    def ok(target: str) -> bool:
        if target == "inbox_and_review":
            return True
        if target.startswith("client/"):
            return target.removeprefix("client/") in kids
        head, _, child = target.partition("/")
        return head in areas and head in managed and (not child or child in areas[head])

    for cls, value in t["routing"].items():
        targets = value.values() if isinstance(value, Mapping) else [value]
        errors += [f"route {cls} -> {x} names no managed folder of the template" for x in targets if not ok(x)]
    move_to = q["on_expiry"]["move_to"]
    if not ok(move_to) and not any(move_to in children for children in areas.values()):
        errors.append("quote expiry target is not in the template")
    days = t["archive"]["move_to_archive_after_days"]
    if days["after_edocs"] > days["until_edocs"]:
        errors.append("archive after eDocs is longer than before")
    return errors


def scorecard_domain(s: Mapping[str, Any], catalog: Mapping[str, Any]) -> list[str]:
    """The rows against the catalog. A numerator is bounded by its denominator unless the metric is declared a ratio
    (unit `ratio`): status inquiries per shipment may exceed one in a week of disruption, and every other unit, a
    misspelt one included, stays bounded (C6 v1, decision 210)."""
    errors: list[str] = []
    metrics = {m["name"]: m for m in catalog["metrics"]}
    for r in s["rows"]:
        m = metrics.get(r["metric"])
        if m is None:
            errors.append(f"metric {r['metric']} is not in the catalog")
            continue
        if r["suppressed"]:
            continue
        if r["denominator"] < m["min_group"]:
            errors.append(f"metric {r['metric']} below its minimum group and not suppressed")
        if m["unit"] != "ratio" and r["numerator"] > r["denominator"]:
            errors.append("numerator above denominator")
    if s["window_id"].split("@")[0] != s["week"]:
        errors.append("week and window disagree")
    errors += window.check(s["window_id"])
    return errors


def config_domain(c: Mapping[str, Any]) -> list[str]:
    errors: list[str] = []
    try:
        window.zone(c["calendar"]["time_zone"])
    except DomainError:
        errors.append("unknown zone")
    if c["calendar"]["opens"] >= c["calendar"]["closes"]:
        errors.append("opens is not before closes")
    codes = [m["code"] for m in c["mailboxes"]]
    if len(codes) != len(set(codes)):
        errors.append("mailbox codes not unique")
    return errors
