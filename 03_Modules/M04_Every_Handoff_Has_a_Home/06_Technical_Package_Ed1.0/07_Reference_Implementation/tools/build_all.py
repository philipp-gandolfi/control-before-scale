"""Generate every derived file from the canon, or check that the files on disk are current.

    python -B tools/build_all.py            write the generated files
    python -B tools/build_all.py --check    exit 1 if any generated file differs
    python -B tools/build_all.py --release  exit 1 while a release input is missing

Generated: schemas/, exports/, run_sheet/, docs/PARITY_RECORD.md,
docs/FIX_TO_TEST.md, fixtures/MANIFEST.csv and the rendered copy in copy/.
Sources: canon/, fixtures/*/*.json, copy/templates/ and src/.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import re
import sys
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from handoff_home import Canon, HandoffHome, normalize_observation, parity_fields, parity_hash  # noqa: E402
from handoff_home.contracts import build_schemas, export_messages, schema_text  # noqa: E402
from handoff_home.identity import customer_receipt_id, notice_token, transport_receipt_id  # noqa: E402
from handoff_home.journey import ORDER, PICKUP_FIXTURES, fixture, full_journey  # noqa: E402
from handoff_home.normalize import EXCLUDED_FROM_PARITY, PARITY_FIELDS, PARITY_RATIONALE  # noqa: E402
from handoff_home.timefmt import parse_iso, readable_utc  # noqa: E402

PLACEHOLDER = re.compile(r"\{\{\s*([a-z0-9_.]+)\s*\}\}")


def csv_text(header: list[str], rows: list[list[Any]]) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(header)
    for row in rows:
        writer.writerow(["" if value is None else value for value in row])
    return buffer.getvalue()


def readable(canon: Canon, event_id: str) -> str:
    return readable_utc(parse_iso(canon.timeline_event(event_id)["at"]))


def label(canon: Canon, slot: str) -> str:
    entry = canon["labels"]["slots"][slot]
    return entry["label"] or entry["placeholder"]


def place_label(canon: Canon, code: str) -> str:
    return canon["case"]["places"][code]["label"]


# schemas and working files ------------------------------------------------------

def gen_schemas(canon: Canon) -> dict[str, str]:
    return {f"schemas/{name}.schema.json": schema_text(schema) for name, schema in build_schemas(canon["messages"]).items()}


def gen_exports(canon: Canon) -> dict[str, str]:
    route = [[leg["leg_id"], leg["from"], leg["to"], leg["assigned_partner"], leg["desk"],
              "; ".join(f"{e['kind']}@{e['place']}" for e in leg["events"]),
              "; ".join(f"{k}: {', '.join(v)}" for k, v in leg.get("releases_before", {}).items())]
             for leg in canon["route"]["legs"]]
    register = [["customer intake", org, channel, status]
                for org, channels in canon["channels"]["customer_intake"].items() for channel, status in channels.items()]
    register += [["partner path", leg, path, status]
                 for leg, paths in canon["channels"]["partner_paths"].items() for path, status in paths.items()]
    routing = [[kind, spec["class"], spec["owner"], spec["deputy"], spec["recovery"], spec["auto_close"]]
               for kind, spec in canon["work_items"]["kinds"].items()]
    decisions = [[action, "; ".join(roles)] for action, roles in canon["access"]["decision_rights"].items()]
    points = [[p["id"], p["topic"], p["question"], p["owner"], p["evidence"], p["gate"], p["blocking"],
               "; ".join(p["changes"])] for p in canon["open_points"]["points"]]
    cases = [[c["id"], c["type"], c["title"], "; ".join(c["paths"]), " ".join(c["expected"]), "; ".join(c["tests"]),
              "; ".join(c["gaps"]), "; ".join(c["review_rows"]), c["owner"]] for c in canon["cases"]["cases"]]
    messages = [[m["name"], m["visibility"], m["producer"], m["consumer"], m["description"]]
                for m in canon["messages"]["messages"]]
    return {
        "exports/route.csv": csv_text(["leg", "from", "to", "assigned_partner", "desk", "events", "releases_before"], route),
        "exports/channel_register.csv": csv_text(["side", "organization_or_leg", "channel_or_path", "status"], register),
        "exports/work_item_routing.csv": csv_text(["kind", "class", "owner", "deputy", "recovery", "auto_close"], routing),
        "exports/decision_register.csv": csv_text(["decision", "roles"], decisions),
        "exports/open_points.csv": csv_text(["id", "topic", "question", "owner", "evidence", "gate", "blocking",
                                             "changes"], points),
        "exports/h0_cases.csv": csv_text(["id", "type", "title", "paths", "expected", "offline_tests", "gaps",
                                          "review_rows", "owner"], cases),
        "exports/messages.csv": csv_text(["message", "visibility", "producer", "consumer", "description"], messages),
    }


def expected_ids(canon: Canon) -> dict[str, str]:
    order = canon.timeline_event("T01")
    return {
        "technical_receipt": transport_receipt_id(order["org_id"], order["channel"], order["transport_message_id"]),
        "customer_receipt": customer_receipt_id(ORDER),
        "receipt_token": notice_token(ORDER, "customer_receipt", "receipt"),
        "pickup_evidence": canon.timeline_event("T09")["evidence_id"],
        "pickup_token": notice_token(ORDER, "milestone", f"truck:pickup_completed:{canon['case']['order']['equipment_id']}"),
    }


def gen_run_sheet(canon: Canon) -> dict[str, str]:
    ids = expected_ids(canon)
    id_text = {
        "H0-S1": f"{ids['technical_receipt']} (technical), {ids['customer_receipt']} (Saved), notice {ids['receipt_token']}",
        "H0-S2": f"{ids['pickup_evidence']} (evidence), notice {ids['pickup_token']}",
        "H0-G07": f"{ids['pickup_evidence']}, one notice {ids['pickup_token']}",
        "H0-G14": f"{ids['pickup_evidence']}, {ids['customer_receipt']}",
        "H0-G15": f"retry token {ids['pickup_token']}",
    }
    rows = []
    for case in canon["cases"]["cases"]:
        for path in case["paths"]:
            rows.append([case["id"], case["type"], case["title"], path, " ".join(case["expected"]),
                         id_text.get(case["id"], ""), "", "OPEN", "", "", "", ""])
    header = ["case", "type", "title", "path", "expected_offline_model", "expected_ids", "observed", "result",
              "date", "operator", "evidence_ids_observed", "notes"]
    setup = canon["cases"]["setup"]
    booking = canon.timeline_event("T05")
    lines = [
        "# H0 run sheet: first Kinward Freight test of Every Handoff Has a Home",
        "",
        "Generated from canon/cases.json by tools/build_all.py. Do not edit by hand.",
        "",
        "| Field | Value |",
        "|---|---|",
        f"| Authorized test company | {setup['test_company']} |",
        f"| Model organizations | {', '.join(setup['organizations'])} |",
        f"| Model order | {setup['order']} |",
        f"| Readers | {', '.join(setup['readers'])} |",
        f"| Paths to record separately | {', '.join(setup['paths'])} |",
        "| Date | ________ |",
        "| Operator | ________ |",
        "| Deputy present | ________ |",
        "",
        "## Before H0",
        "",
        "1. G0 record: the sponsor named the Lead and the deputy and authorized this scope.",
        "2. The CargoWise administrator named the test company and created both model organizations.",
        "3. IT granted the shipping-view entitlement for each model organization and the billing view for one billing contact.",
        "4. The Lead registered each customer channel and partner path to test (exports/channel_register.csv).",
        f"5. For H0-S2, test booking {booking['booking_ref']} assigns {booking['partner_id']} to the truck leg.",
        "   Capture H0-S1 first. A modeled booking in the test company creates no carrier instruction.",
        "6. Nothing writes to production. Any write in test uses only an operation IT named (OP-07).",
        "",
        "## How to record",
        "",
        "- Compare normalized evidence, not screenshots. Record the parity hash for each path that ran.",
        "- PASS: the observed fields match the expected column. FAIL: they do not. OPEN: the path or case could not run.",
        "- An offline pass is never an H0 pass. A case Kinward Freight cannot execute stays OPEN.",
        "- Every exception names its work item, owner and deputy.",
        "",
        "## Decision rule",
        "",
        "- H0-S1 fails on every customer view Kinward Freight can use: stop. There is no receipt to sell.",
        "- H0-S1 passes and H0-S2 passes on a path the pickup partner can use: plan G1 for one customer trial on that path.",
        "- A path that fails gets a thin adapter only after IT documents the gap and confirms the alternative meets the same evidence test.",
        "- Any guardrail FAIL blocks G1 until it is fixed and run again.",
        "",
        "## Cases",
        "",
        "| Case | Path | Expected (offline model) | Expected IDs | Observed | Result | Date | Operator | Evidence IDs |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for row in rows:
        lines.append(f"| {row[0]} {row[2]} | {row[3]} | {row[4]} | {row[5]} |  | OPEN |  |  |  |")
    return {
        "run_sheet/H0_Run_Sheet.md": "\n".join(lines) + "\n",
        "run_sheet/h0_run_sheet.csv": csv_text(header, rows),
    }


def gen_parity(canon: Canon) -> dict[str, str]:
    lines = [
        "# Parity record: one pickup, three paths",
        "",
        "Generated by tools/build_all.py from the three pickup fixtures. MODEL inputs, offline run.",
        "",
        "## Model inputs",
        "",
        "| Path | Fixture | Transport message ID | Path reference | Raw time | Parity hash (first 16) | Offline result |",
        "|---|---|---|---|---|---|---|",
    ]
    hashes = []
    for path, relative in PICKUP_FIXTURES.items():
        data = fixture(relative)
        obs = normalize_observation(data["envelope"], data["payload"], canon)
        digest = parity_hash(ORDER, obs)
        hashes.append(digest)
        lines.append(f"| {path} | {relative} | {obs.transport_message_id} | {obs.path_ref} | {obs.occurred_at_raw} |"
                     f" {digest[:16]} | MODEL PASS |")
    fields = parity_fields(ORDER, normalize_observation(**{"envelope": fixture(PICKUP_FIXTURES["native"])["envelope"],
                                                          "payload": fixture(PICKUP_FIXTURES["native"])["payload"],
                                                          "canon": canon}))
    lines += [
        "",
        f"All three hashes equal: {'yes' if len(set(hashes)) == 1 else 'NO'}. Full hash: `{hashes[0]}`",
        "",
        "## Compared fields and why",
        "",
        "| Field | Normalized value | Why it is compared |",
        "|---|---|---|",
    ]
    lines += [f"| {name} | {fields[name]} | {PARITY_RATIONALE[name]} |" for name in PARITY_FIELDS]
    lines += ["", "## Kept for audit, not compared", "", "| Field | Why it is excluded |", "|---|---|"]
    lines += [f"| {name} | {why} |" for name, why in EXCLUDED_FROM_PARITY.items()]
    lines += [
        "",
        "## Kinward Freight paths (record after H0)",
        "",
        "| Path | Status | Tested on | Operator | Test company | Observed parity hash | Evidence IDs | Notes |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for path in PICKUP_FIXTURES:
        lines.append(f"| {path} | {canon['channels']['partner_paths']['truck'][path]} |  |  |  |  |  |  |")
    return {"docs/PARITY_RECORD.md": "\n".join(lines) + "\n"}


def gen_fix_to_test(canon: Canon) -> dict[str, str]:
    lines = [
        "# Fix to test: every gap reproduced first, then fixed",
        "",
        "Generated from canon/gaps.json. The gap test runs against the unchanged review sketch in baseline/ and",
        "passes while the gap exists there. The fix tests run against src/ and prove the corrected behavior.",
        "",
        "| Gap | Observed in the sketch | Acceptance condition | Fix | Gap test | Fix tests | H0 cases |",
        "|---|---|---|---|---|---|---|",
    ]
    for gap in canon["gaps"]["gaps"]:
        short = lambda name: name.split(".", 2)[-1]  # noqa: E731
        lines.append(f"| {gap['id']} | {gap['observed']} | {gap['acceptance']} | {gap['fix']} | {short(gap['gap_test'])} |"
                     f" {'<br>'.join(short(t) for t in gap['fix_tests'])} | {', '.join(gap['cases'])} |")
    lines += ["", "## Review limits closed", "", "| Limit | Change | Tests |", "|---|---|---|"]
    for item in canon["gaps"]["limits_closed"]:
        lines.append(f"| {item['id']}: {item['limit']} | {item['change']} |"
                     f" {'<br>'.join(t.split('.', 2)[-1] for t in item['tests'])} |")
    return {"docs/FIX_TO_TEST.md": "\n".join(lines) + "\n"}


def gen_manifest(canon: Canon) -> dict[str, str]:
    rows = []
    for item in canon["fixtures"]["fixtures"]:
        digest = hashlib.sha256((ROOT / item["file"]).read_bytes()).hexdigest()
        rows.append([item["file"], item["kind"], item.get("channel") or item.get("path"), item["timeline_ref"],
                     item["expect"], "; ".join(item["cases"]), item["purpose"], digest])
    return {"fixtures/MANIFEST.csv": csv_text(["file", "kind", "channel_or_path", "timeline_ref", "expect", "cases",
                                               "purpose", "sha256"], rows)}


# copy ------------------------------------------------------------------------------

def card_text(canon: Canon, home: HandoffHome) -> str:
    card = canon["promises"]["card"]
    view = home.shipping_view(card["reader"], ORDER, as_of=card["frozen_at"])
    order = canon["case"]["order"]
    saved = readable_utc(parse_iso(view["saved"]["saved_at"]))
    lines = [
        "```",
        "MODEL EXAMPLE",
        canon["labels"]["disclaimer"],
        "",
        f"{label(canon, 'shipper')} · Shipping contact",
        f"Your purchase order {view['purchase_order_reference']}",
        "",
        "SAVED",
        saved,
        "Kinward Freight saved your order and read it back for your organization.",
        "No carrier booking was needed for this step.",
    ]
    for milestone in view["milestones"]:
        lines += [
            "",
            milestone["label"].upper(),
            readable_utc(parse_iso(milestone["occurred_at"])),
            f"{place_label(canon, milestone['place'])} · {order['equipment_label']}, {order['equipment_id']}",
            f"Verified by {label(canon, 'pickup_partner')}, the assigned pickup partner.",
            f"Evidence ID {milestone['evidence_id']}",
        ]
    lines += [
        "",
        f"As of {readable_utc(parse_iso(card['frozen_at']))}.",
        "Later stations are route context. Each appears in a later module, with its own proof.",
        "Billing does not use this card.",
        "```",
    ]
    return "\n".join(lines)


def stations_table(canon: Canon) -> str:
    pickup = canon.timeline_event("T09")
    rows = ["| Station | Place | Role | Stamp | Time | Evidence line |", "|---|---|---|---|---|---|"]
    rows.append(f"| Before 1 | Your purchase order | Kinward Freight | Saved | {readable(canon, 'T02')} |"
                " Read back for your organization |")
    for station in canon["route"]["stations"]:
        name = place_label(canon, station["place"])
        if station["in_first_proof"]:
            rows.append(f"| {station['n']} | {name} | {station['role']} | Picked up | {readable(canon, 'T09')} |"
                        f" Evidence ID {pickup['evidence_id']} from the assigned pickup partner |")
        else:
            rows.append(f"| {station['n']} | {name} | {station['role']} | none (light ink) | no time |"
                        " Route context. A later module, with its own proof |")
    return "\n".join(rows)


def later_modules_table(canon: Canon) -> str:
    rows = ["| What the customer would see | In this offer | Where it belongs |", "|---|---|---|",
            "| Saved order under your purchase order | Yes | This offer |",
            "| Pickup at the Kaiseraugst yard | Yes | This offer |"]
    for module in canon["promises"]["later_modules"]:
        rows.append(f"| {module['module']} | No | Later module |")
    return "\n".join(rows)


def contracts_table(canon: Canon) -> str:
    rows = ["| Message | Who sees it | Purpose |", "|---|---|---|"]
    rows += [f"| `{m['name']}` | {m['visibility']} | {m['description']} |" for m in canon["messages"]["messages"]]
    return "\n".join(rows)


def cases_list(canon: Canon, kind: str) -> str:
    return "\n".join(f"- **{c['id']} {c['title']}.** {' '.join(c['expected'][:2])}"
                     for c in canon["cases"]["cases"] if c["type"] == kind)


def raw_samples() -> str:
    blocks = []
    for path, relative in PICKUP_FIXTURES.items():
        payload = fixture(relative)["payload"]
        blocks.append(f"{path}:\n```json\n{json.dumps(payload, indent=2)}\n```")
    return "\n\n".join(blocks)


def sample_messages(home: HandoffHome) -> tuple[str, str]:
    messages = export_messages(home)
    pickup_id = home.canon.timeline_event("T09")["evidence_id"]
    evidence = next(m for m in messages if m["message"] == "handoff.evidence.v1" and m["body"]["evidence_id"] == pickup_id)
    notice = next(m for m in messages if m["message"] == "handoff.milestone_published.v1")
    return json.dumps(evidence, indent=2), json.dumps(notice, indent=2)


def parity_table() -> str:
    rows = ["| Field | Why it is compared |", "|---|---|"]
    rows += [f"| {name} | {PARITY_RATIONALE[name]} |" for name in PARITY_FIELDS]
    return "\n".join(rows)


def decision_table(canon: Canon) -> str:
    roles = canon["access"]["kinward_roles"]
    rows = ["| Decision | Who decides |", "|---|---|"]
    for action, holders in canon["access"]["decision_rights"].items():
        rows.append(f"| {action.replace('_', ' ')} | {', '.join(roles[r] for r in holders)} |")
    return "\n".join(rows)


def recorded_metrics() -> dict[str, str]:
    recorded = (ROOT / "TESTS_RUN.md").read_text(encoding="utf-8")
    suite = recorded.split("## 2.", 1)[0]
    tests = re.search(r"Ran (\d+) tests? in", suite)
    coverage = re.search(r"TOTAL\s+\d+\s+\d+\s+\d+\s+\d+\s+(\d+%)", recorded)
    mutants = re.search(r"(\d+) of (\d+) mutants killed", recorded)
    if not (tests and coverage and mutants and mutants[1] == mutants[2]):
        raise ValueError("TESTS_RUN.md needs a complete, passing record")
    return {"test_count": tests[1], "branch_coverage": coverage[1], "mutant_count": mutants[2]}


def public_sources(canon: Canon) -> str:
    sheet = canon["package"]
    return "\n\n".join(
        f"**{fact['id']} · {fact['claim']}** Checked {sheet['as_of']}."
        f" [{fact['source']}]({fact['url']})"
        for fact in sheet["public_facts"]
    )


def parity_samples(canon: Canon) -> str:
    labels = {"native": "Native CargoWise", "api_edi": "API or EDI", "portal": "Portal capture"}
    time_fields = {"native": "EventTimeUTC", "api_edi": "event_datetime + event_tz", "portal": "local_time + utc_offset"}
    rows = ["| Path | MODEL time field | Raw occurrence time |", "|---|---|---|"]
    for path, label in labels.items():
        sample = fixture(PICKUP_FIXTURES[path])
        observation = normalize_observation(sample["envelope"], sample["payload"], canon)
        rows.append(f"| {label} | {time_fields[path]} | {observation.occurred_at_raw} |")
    return "\n".join(rows)


def copy_context(canon: Canon) -> dict[str, str]:
    home = full_journey(HandoffHome())
    evidence_json, notice_json = sample_messages(home)
    offer = canon["promises"]["offer"]
    order = canon["case"]["order"]
    pickup = canon.timeline_event("T09")
    package = canon["package"]
    context = {
        **recorded_metrics(),
        "edition": package["edition"],
        "as_of": package["as_of"],
        "month": package["month"],
        "part_b_usd": package["part_b_usd"],
        "pro_forma": package["pro_forma"],
        "finance_source": package["finance_source"],
        "fact_count": str(len(package["public_facts"])),
        "brief_public_sources": public_sources(canon),
        "basel.place": place_label(canon, "DEDUI"),
        "parity_count": str(len(PARITY_FIELDS)),
        "parity_samples": parity_samples(canon),
        "open_count": str(len(canon["open_points"]["points"])),
        "success_count": str(sum(c["type"] == "success" for c in canon["cases"]["cases"])),
        "offer.series": offer["series"],
        "offer.title": offer["title"],
        "offer.subtitle": offer["subtitle"],
        "offer.headline": offer["headline"],
        "offer.one_sentence": offer["one_sentence"],
        "po": order["customer_order_id"],
        "org": order["org_id"],
        "equipment.label": order["equipment_label"],
        "equipment.id": order["equipment_id"],
        "pickup.place": place_label(canon, pickup["place"]),
        "pickup.place_code": pickup["place"],
        "pickup.evidence_id": pickup["evidence_id"],
        "pickup.booking_ref": pickup["booking_ref"],
        "time.technical_receipt": readable(canon, "T01"),
        "time.saved": readable(canon, "T02"),
        "time.booking": readable(canon, "T05"),
        "time.pickup": readable(canon, "T09"),
        "time.card": readable_utc(parse_iso(canon["promises"]["card"]["frozen_at"])),
        "iso.saved": canon.timeline_event("T02")["at"],
        "iso.pickup": pickup["at"],
        "labels.disclaimer": canon["labels"]["disclaimer"],
        "label.shipper": label(canon, "shipper"),
        "label.consignee": label(canon, "consignee"),
        **{f"label.{slot}": label(canon, slot) for slot in canon["labels"]["slots"]},
        "card": card_text(canon, home),
        "stations_table": stations_table(canon),
        "later_modules_table": later_modules_table(canon),
        "will_not_claim": "\n".join(f"- {line}" for line in canon["promises"]["will_not_claim"]),
        "pause_rule": canon["promises"]["pause_rule"],
        "pause_rule_customer": canon["promises"]["pause_rule_customer"],
        "expansion_rule": canon["promises"]["expansion_rule"],
        "contracts_table": contracts_table(canon),
        "raw_samples": raw_samples(),
        "evidence_json": evidence_json,
        "notice_json": notice_json,
        "parity_table": parity_table(),
        "success_cases": cases_list(canon, "success"),
        "guardrail_cases": cases_list(canon, "guardrail"),
        "guardrail_count": str(sum(1 for c in canon["cases"]["cases"] if c["type"] == "guardrail")),
        "decision_table": decision_table(canon),
        "threshold": str(canon.parameter("feed_failure_threshold")),
    }
    home.close()
    return context


def render(template: str, context: dict[str, str], name: str) -> str:
    def lookup(match: re.Match[str]) -> str:
        key = match.group(1)
        if key not in context:
            raise KeyError(f"{name}: unknown placeholder {key}")
        return context[key]

    text = PLACEHOLDER.sub(lookup, template)
    if "{{" in text or "}}" in text:
        raise ValueError(f"{name}: unrendered braces")
    return text


def gen_copy(canon: Canon) -> dict[str, str]:
    context = copy_context(canon)
    out = {}
    for template in sorted((ROOT / "copy" / "templates").glob("*.md")):
        out[f"copy/{template.name}"] = render(template.read_text(encoding="utf-8"), context, template.name)
    return out


GENERATORS: tuple[Callable[[Canon], dict[str, str]], ...] = (
    gen_schemas, gen_exports, gen_run_sheet, gen_parity, gen_fix_to_test, gen_manifest, gen_copy,
)


def generate(canon: Canon | None = None) -> dict[str, str]:
    canon = canon or Canon()
    files: dict[str, str] = {}
    for generator in GENERATORS:
        files.update(generator(canon))
    return files


def stale(files: dict[str, str]) -> list[str]:
    problems = []
    for relative, text in files.items():
        path = ROOT / relative
        if not path.exists() or path.read_text(encoding="utf-8") != text:
            problems.append(relative)
    for folder in ("schemas", "exports", "run_sheet"):
        for path in (ROOT / folder).glob("*"):
            if path.is_file() and f"{folder}/{path.name}" not in files:
                problems.append(f"{folder}/{path.name} (not generated)")
    return problems


def release_problems(canon: Canon, files: dict[str, str] | None = None) -> list[str]:
    """What still blocks the companion release. The prework is expected to fail here."""
    problems = [f"label missing: {slot}" for slot, entry in canon["labels"]["slots"].items() if not entry["label"]]
    for relative, text in (files or {}).items():
        if relative.startswith("copy/") and re.search(r"\[[A-Za-z ]+ label\]", text):
            problems.append(f"placeholder left in {relative}")
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="compare instead of writing")
    parser.add_argument("--release", action="store_true", help="list what still blocks the companion release")
    args = parser.parse_args(argv)
    canon = Canon()
    files = generate(canon)
    if args.release:
        problems = release_problems(canon, files)
        print("\n".join(problems) if problems else "release inputs complete")
        return 1 if problems else 0
    if args.check:
        problems = stale(files)
        print("\n".join(problems) if problems else f"{len(files)} generated files are current")
        return 1 if problems else 0
    for relative, text in files.items():
        path = ROOT / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")
    print(f"wrote {len(files)} generated files")
    return 0


if __name__ == "__main__":
    sys.exit(main())
