"""Build the package's working documents from the reference tree.

Run after tools/build_all.py. The destination must be the operational package
folder. The reference commands in the documents run at 07_Reference_Implementation.
"""

from __future__ import annotations

import argparse
import csv
import re
from pathlib import Path

from build_all import ROOT, Canon, recorded_metrics

KIT = "06_Technical_Package_Ed1.0"
REFERENCE = "07_Reference_Implementation"
SUITE = "python -B -m unittest discover -s tests -t ."


def write(path: Path, source: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(source.rstrip() + "\n", encoding="utf-8", newline="\n")


def md_table(headings: list[str], rows: list[list[str]]) -> str:
    return "\n".join(
        "| " + " | ".join(str(v).replace("|", r"\|").replace("\n", " ") for v in row) + " |"
        for row in (headings, ["---"] * len(headings), *rows)
    )


DECISION_TESTS = [
    "test_three_paths_share_one_parity_hash",
    "test_same_transport_id_in_second_org_keeps_both_orders",
    "test_payload_org_claim_must_match_verified_org; test_payload_source_must_match_authenticated_source",
    "test_readback_requires_the_observed_order_key; test_readback_reference_replays_only_the_same_check; test_readback_at_or_after_first_booking_is_refused",
    "test_assigned_partner_pickup_at_agreed_facility_verifies; test_pickup_at_another_facility_is_rejected_for_basel_desk",
    "test_same_pickup_on_three_paths_publishes_once; test_each_observation_is_kept_for_audit",
    "test_three_paths_share_one_parity_hash; test_parity_excludes_transport_identity",
    "test_offset_and_compact_times_normalize_to_utc_minute; test_time_without_zone_is_rejected_with_one_item",
    "test_failure_after_evidence_rolls_back_evidence_and_outbox; test_retry_token_is_stable_and_downstream_dedupes",
    "test_shipping_view_shows_only_the_pilot_facts; test_verified_pickup_waits_for_prebooking_receipt_before_publication",
    "test_held_event_is_promoted_when_predecessors_verify; test_conflicting_actual_is_held_for_operations",
    "test_replayed_rejection_opens_no_second_item; test_rejected_pickup_can_be_resent_after_booking; test_rejected_wrong_container_can_be_corrected_on_same_message",
    "test_planned_pickup_is_stored_without_a_milestone",
    "test_failures_open_one_incident_at_the_threshold; test_overdue_pickup_waits_for_affected_feed_to_recover",
    "test_shipping_projection_has_no_invoice_field_after_release; test_only_finance_can_release_an_invoice",
    "test_decision_rights_hold; test_lead_can_pause_and_resume_publication; test_pause_during_first_send_stops_remaining_notices",
    "test_every_message_has_a_generated_schema; test_full_journey_messages_validate",
    "test_generated_files_are_current; test_copy_times_and_ids_come_from_canon",
]


STATES = [
    ["Technical receipt", "Authorized channel submitted a message; durable transport record", "Internal; no Saved status"],
    ["Customer receipt", "Authorized readback with observed key, facts hash and time before the earliest booking", "Saved in the organization-scoped shipping view"],
    ["Accepted", "Desk approves the order and quote edition", "Internal desk decision; no milestone"],
    ["Booked", "Desk assigns a partner to an order leg and confirms a booking", "Binds later observations; no milestone"],
    ["Planned", "Bound planned or estimated report", "Internal planning evidence; no customer status"],
    ["Held or rejected", "Evidence or binding check fails", "Work item, owner and deputy; no new status"],
    ["Verified pickup", "Assigned and authenticated partner reports the actual truck pickup for the ordered container at the agreed yard", "Picked up after the prebooking Saved receipt is available"],
    ["Verified later handoff", "Actual event and required predecessors or releases are on file", "Evidence only. A terminal event and a release cannot prove delivery."],
    ["Verified delivery", "Last-mile event follows collection and carries the authorized proof of delivery", "Later module; kept off the pilot card"],
    ["Invoice released", "Finance releases the invoice", "Billing view only"],
]


def decisions(rationale: str, prefix: str) -> str:
    rows = []
    for row, test in zip(re.findall(r"(?m)^\| D-\d\d .*?$", rationale), DECISION_TESTS, strict=True):
        ident, decision, why, _ = [cell.strip() for cell in row.strip("|").split("|")]
        if ident == "D-04":
            decision = ("Saved requires a listed reader, the order's scope and shipping entitlement, the observed order "
                        "key, the stored facts hash and a time at or after receipt and strictly before the earliest booking. "
                        "A replay must match the original check.")
        if ident == "D-12":
            decision = ("Unusable partner payloads get a work item with an owner and deputy. A rejected message can be "
                        "retried under the same transport ID. Verification closes its rejection work.")
        rows.append([prefix + ident[1:], decision, why, test])
    return md_table(["Decision", "Rule", "Reason", "Offline test"], rows)


def design(canon: Canon, rationale: str) -> str:
    model = rationale.split("## Data model (schema.sql)", 1)[1].split("## Delivery guarantee", 1)[0].strip()
    paths = [
        ["Native CargoWise", "Mapped and entitled event from the assigned partner", "Test first. IT records the actual object and mapping."],
        ["Agreed API or EDI", "Authenticated sender, agreed profile and transaction reference", "Use a thin adapter for a documented native gap after the alternative passes."],
        ["Portal capture", "Authenticated partner sign-in, capture reference and explicit offset", "Compare the normalized event. Retain the source capture for audit."],
    ]
    return f"""# Technical design · Every Handoff Has a Home
{canon['package']['edition']} | PROPOSAL | MODEL reference

CargoWise is the system of record. The model holds the order key and a copy of the
facts needed to check identity, the evidence and publication state. There is
no production write. The order key is verified organization + namespace +
customer order ID. A transport receipt and an observation each keep their own
transport message ID for audit.

The ingest caller supplies a verified envelope. IT must establish authentication,
valid envelope fields and the entitled readback source for each live attachment.
The reference is a comparison engine with fixtures and an offline SQLite store.

## Decisions and verification

{decisions(rationale, "E")}

## State and authority

{md_table(["State", "Evidence or authority", "Effect"], STATES)}

## Native path and alternatives

{md_table(["Path", "What attaches", "When to use it"], paths)}

Each path must pass H0-S2 for the same eleven fields. Each result stays separate.
H0-S1 is a separate customer view check regardless of path. The native fields in
the fixtures are examples. Writes in test require the named operation in OP-07.

## Store

{model}

## Publication and scope control

Customer facts and their pending outbox rows commit together. A pickup can verify
internally before Saved is available. The authorized prebooking receipt then
releases the waiting pickup using the same retry token. Dispatch checks the
organization's pause before each attempt. A send already started can finish.
One customer notice depends on downstream deduplication (OP-06). IT and the Lead
must prove the live pause and resume procedure before G1 (OP-14).

The caller supplies the approved overdue window (OP-11). An open feed incident
suppresses overdue pickup alerts for its affected orders until the feed answers.
The desks own amendments and competing actuals. The Lead owns the pause and test
evidence. Finance alone controls invoice release.

## Edition decision record

E-04 requires an explicit observed order key, binds a reused readback
reference to its recorded check and refuses a readback at or after the earliest
booking. The regressions map to H0-G06. H0-S2 covers rejected-message recovery
and publication after Saved. H0-G20 covers a pause during a dispatch batch.
"""


def field_type(value: object) -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, dict) and "enum" in value:
        return ", ".join(map(str, value["enum"]))
    if isinstance(value, dict):
        return str(value.get("type", "schema definition"))
    return str(value)


def contracts(canon: Canon) -> str:
    messages = canon["messages"]["messages"]
    found = sorted(p.name.removesuffix(".schema.json") for p in (ROOT / "schemas").glob("*.schema.json"))
    if found != sorted(m["name"] for m in messages):
        raise ValueError("Message and schema names disagree")
    parts = [
        "# Data contracts",
        f"{len(messages)} versioned messages. The schemas are generated from `canon/messages.json`.",
        "Each contract names its reader and writer. Organization, namespace and customer order ID travel in "
        "the order envelope where required. The raw transport message ID stays in internal audit.",
        "The readback contract describes the recorded result. The readback adapter must supply the observed "
        "order key separately to the reference check. A readback reference is bound to its original check.",
    ]
    for message in messages:
        body = message["body"]
        required = set(body["required"])
        rows = [[name, field_type(spec), "Yes" if name in required else "No"]
                for name, spec in body["properties"].items()]
        parts += [
            f"## {message['name']}",
            message["description"],
            (f"**Visibility** {message['visibility']}  |  **Producer** {message['producer']}  |  "
             f"**Consumer** {message['consumer']}  |  **Order key** {message['order']}"),
            md_table(["Body field", "Type or value", "Required"], rows),
            f"Schema `{REFERENCE}/schemas/{message['name']}.schema.json`.",
        ]
    return "\n\n".join(parts)


def acceptance(canon: Canon) -> str:
    blocks = [
        "# Pilot and acceptance",
        "MODEL fixtures exercise the reference. Every live result stays OPEN until the Lead records H0 evidence.",
        "H0-S1 must pass before a customer can see the pilot record. At least one available path must pass "
        "H0-S2. A failed guardrail blocks G1 until corrected and rerun. Use the H0 run sheet for observed values.",
    ]
    for case in canon["cases"]["cases"]:
        owner = canon["access"]["kinward_roles"][case["owner"]]
        blocks += [
            f"## {case['id']} · {case['title']}",
            f"**Type** {case['type']}  |  **Owner** {owner}  |  **Paths** {', '.join(case['paths'])}",
            case["steps"],
            "\n".join(f"- {condition}" for condition in case["expected"]),
            "**Offline evidence**\n\n" + "\n".join(f"- `{test}`" for test in case["tests"]),
        ]
    return "\n\n".join(blocks)


def questions(canon: Canon) -> str:
    records = canon["open_points"]["points"]
    blocks = [
        "# Questions and H0 checklist",
        f"{len(records)} decisions for Kinward Freight. Each is OPEN. Date and keep the evidence before changing the register.",
        "## Before H0",
        "- Confirm the prebooking view, authorized test company, Lead and deputy at G0.\n"
        "- Provision shipping entitlements for both model organizations and a separate billing entitlement.\n"
        "- Register the intake and partner path. Ensure a confirmed test booking can bind the assigned source, leg, container and yard.\n"
        "- Capture the observed order key, matching facts hash and time. Record the earliest booking time separately.\n"
        "- Start with the authorized comparison. Use only a test write IT named.",
    ]
    for point in records:
        blocking = ("**BLOCKING**" if point["blocking"].startswith(("Blocks", "Required")) else "**Scope condition**")
        blocks += [
            f"## {point['id']} · {point['topic']}",
            f"{blocking} {point['blocking']}",
            point["question"],
            (f"**Owner** {point['owner']}  |  **Gate** {point['gate']}\n\n"
             f"**Evidence** {point['evidence']}\n\n"
             f"**Updates** {', '.join(point['changes'])}"),
        ]
    return "\n\n".join(blocks)


def fact_sheet(canon: Canon) -> str:
    edition = canon["package"]
    lines = ["# Fact sheet", f"SOURCED | Checked {edition['as_of']} | {edition['edition']}"]
    for fact in edition["public_facts"]:
        lines.extend([
            f"## {fact['id']} · {fact['claim']}",
            fact["boundary"],
            f"[{fact['source']}]({fact['url']})" +
            (f" · [Published code-list cross-check]({fact['crosscheck']})" if "crosscheck" in fact else ""),
        ])
    lines.extend([
        "## Where the model begins",
        "Kaiseraugst yard is an illustrative facility. OP-05 requires the actual location master code. The city "
        "and port codes above supply route context and cannot validate a facility. Every event, time and model "
        "identifier comes from the canon. The offline figures come from TESTS_RUN.md.",
        "Public facts checked: " + str(len(edition["public_facts"])) + ". Open public sources: 0.",
    ])
    return "\n\n".join(lines)


def developer_workflow(role: str, edition: str) -> str:
    return f"""# Developer workflow
{edition} | MODEL data only

1. Open the technical kit and go to `{REFERENCE}/`. Read `canon/README.md`.
   Run `{SUITE}` with Python 3.10 or later.
2. Open `docs/PARITY_RECORD.md`. Run
   `python -B -m unittest tests.test_parity tests.test_readback tests.test_coalescing -v`
   to see how readback, pickup and notice assertions correspond to H0.
3. For H0, use the approved test company. For H0-S1, capture the entitled
   readback, organization, observed order key, facts hash, purchase order,
   readback time and earliest confirmed booking time. Use a second model
   organization to verify that its shipping contact cannot view the first order.
4. For each pickup path, observe the authenticated source and confirmed booking.
   Normalize the eleven fields and compute the parity hash using the comparison
   in `src/handoff_home/normalize.py`. Compare the values and hash with the fixture.
   Preserve transport identity and raw values for audit. Use `schemas/` for contract
   validation. Never infer an occurrence time or facility from a screen label.
5. Enter PASS only when observed values meet the expected assertions for that path.
   Enter FAIL for a tested mismatch. Enter OPEN when a path or case could not run.
   Add company, date, operator, entitlement or mapping, evidence IDs, parity hash,
   work item and owner in the H0 record. An offline pass is MODEL evidence.
6. If H0-S1 fails for every usable view, stop. If it and H0-S2 pass on a usable path,
   close trial blockers and prepare G1. A guardrail failure blocks G1 until it is rerun
   successfully. If a path fails, IT must document the change and run the same test.

## Where a status comes from

| Value | Source |
|---|---|
| Saved | Matching authorized order readback with a time before the earliest booking |
| Picked up | Prebooking Saved receipt and verified actual from the assigned source for the booked leg, container and facility |
| Change in review | Desk work item for a proposed amendment; no overwrite of the original facts |
| Held or rejected | Work item with a designated owner and deputy |
| Finance invoice | Billing projection after Finance release |
| PASS, FAIL or OPEN | Dated H0 record per case and path |

## Operating handoff

{role.removeprefix("# Role card: Customer and Partner Integration Lead").lstrip()}
"""


def build(package_root: Path) -> None:
    canon = Canon()
    meta = canon["package"]
    metrics = recorded_metrics()
    kit = package_root / KIT
    rationale = (ROOT / "docs/TECHNICAL_RATIONALE.md").read_text(encoding="utf-8")
    role = (ROOT / "copy/role_card_integration_lead.md").read_text(encoding="utf-8")
    working_counts = len(canon["cases"]["cases"])
    run_count = len(list(csv.DictReader((ROOT / "run_sheet/h0_run_sheet.csv").open(encoding="utf-8"))))
    write(package_root / "00_Start_Here.txt", f"""EVERY HANDOFF HAS A HOME
{meta['edition']} | Gandolfi Insight | {meta['month']}

One proposed proof. Show a saved order to the authorized shipping contact
under the customer's purchase order before carrier booking. Show one
verified pickup on the same record. CargoWise remains the system of record.

Leadership: 01_Leadership_Brief.pdf, page 1 for the decision in 90 seconds,
page {meta['brief_pages'] - 1} for approval. The Markdown file carries the same text.
Test team: 03_H0_Run_Sheet.md and 04_Working_Files/h0_run_sheet.csv.
There are {working_counts} cases, across {run_count} case and path rows, with live results OPEN.
Developers: 02_Developer_Workflow.md, then {KIT}/00_Start_Here.txt.
Finance: 05_Pro-Forma-Invoice_Gandolfi-Insight_{meta['pro_forma']}.pdf.
Account manager: companion prospectus Part A is supplied separately.

Five-minute offline start: enter {KIT}/{REFERENCE}
and run {SUITE}

Recorded reference: {metrics['test_count']} tests, {metrics['branch_coverage']} branch coverage,
{metrics['mutant_count']} rule mutants caught. See TESTS_RUN.md in that folder.

MODEL only. H0 requires sponsor approval and an authorized test company.
""")
    write(kit / "00_Start_Here.txt", f"""TECHNICAL KIT | EVERY HANDOFF HAS A HOME
{meta['edition']} | {meta['month']}

Start in {REFERENCE}/. Read canon/README.md and README.md.
Run from the reference folder with Python 3.10 or later:

    {SUITE}

Expected recorded result: {metrics['test_count']} tests, {metrics['branch_coverage']} branch coverage,
{metrics['mutant_count']} rule mutants caught. Compare with TESTS_RUN.md there.
The suite needs no network. Optional jsonschema adds the schema cross-check.

Read in order:
02_Technical_Design.md         Rules, decisions and state boundaries
02D_Contracts.md               Contracts and their matching JSON Schemas
03_Pilot_and_Acceptance.md     Cases, owners and the tests that prove them
04_Scope_and_Stages.txt        Boundaries from offline to G2
05_Working_Files/              CSVs for the test and the desks
06_Questions_and_H0_Checklist.md  OPEN decisions and their evidence
07_Reference_Implementation/   Canon, Python, SQLite, contracts, fixtures and runs
08_Fact_Sheet.md               Dated public sources and model boundaries

Open ../03_H0_Run_Sheet.md for the live comparison. H0-S1 proves the
customer view before booking. H0-S2 uses one evidence test on each available
pickup path. A MODEL pass never closes an H0 result.
""")
    write(kit / "02_Technical_Design.md", design(canon, rationale))
    write(kit / "02D_Contracts.md", contracts(canon))
    write(kit / "03_Pilot_and_Acceptance.md", acceptance(canon))
    write(kit / "06_Questions_and_H0_Checklist.md", questions(canon))
    write(kit / "08_Fact_Sheet.md", fact_sheet(canon))
    write(kit / "04_Scope_and_Stages.txt", f"""SCOPE | {meta['edition']}

One model shipper organization, one order, {canon['case']['order']['equipment_label']}
and the truck leg from the {canon['case']['places']['KAISERAUGST-YARD']['label']}.
A second model organization tests isolation. Publish Saved after authorized
readback before booking. Publish Picked up once Saved is available and the
actual verifies. Keep both facts on one record.

Later modules: Duisburg terminal handoff, Rotterdam and the vessel, Houston
terminal and Houston consignee. Finance controls billing separately. No
production write, new carrier booking, product rollout or live customer
communication belongs to H0.

1. Offline: check the canon, run the model and record the result.
2. G0 and H0: agree test company, Lead and deputy, check the prebooking view,
   run the model data on each usable path, log results and evidence.
3. G1: obtain separate approval after H0 and resolve trial blockers.
4. One customer trial: agree order, contacts, window, measures and fallback.
5. G2: assess the evidence with the sponsor before adding another handoff.
""")
    write(package_root / "02_Developer_Workflow.md", developer_workflow(role, meta["edition"]))
    write(package_root / "03_H0_Run_Sheet.md", (ROOT / "run_sheet/H0_Run_Sheet.md").read_text(encoding="utf-8"))
    write(ROOT / "README.md", f"""# Every Handoff Has a Home · offline reference

{meta['edition']} | MODEL only | Python 3.10+

From this folder, run `{SUITE}`. Allow five minutes to read the model
and run the suite. No network or CargoWise connection is used. Optional
`jsonschema` enables the independent schema cross-check.

| Where | Use |
|---|---|
| `canon/` | Single source for scope, facts, identity, route, time, labels, access, cases and OPEN points |
| `src/handoff_home/` | Model rules, normalization, projections and the SQLite store |
| `schemas/`, `fixtures/` | Contracts and model input. See `fixtures/MANIFEST.csv`. |
| `tests/`, `baseline/` | Main suite and the unchanged review sketch with its provenance |
| `docs/`, `copy/` | Checked parity, fix-to-test map and copy generated from templates |
| `exports/`, `run_sheet/` | Working CSVs and the H0 result form |
| `tools/` | Generation, check, test recording, mutation and packaging |
| `TESTS_RUN.md`, `COVERAGE.txt`, `RULE_MUTANTS.md` | Dated recorded evidence |

## Replay the three pickup paths

```sh
python -B -m unittest tests.test_readback tests.test_parity tests.test_coalescing -v
python -B tools/build_all.py --check
python -B tools/build_all.py --release
```

Open `docs/PARITY_RECORD.md` for eleven normalized values and the expected
hash. The work items, exact rules and test references are in the kit's
`02_Technical_Design.md` and `03_Pilot_and_Acceptance.md`.

## Decisions

{decisions(rationale, "D")}

## Edit and record

Edit the canon or `copy/templates/`. Run `python -B tools/build_all.py`.
Run the suite. To record a verified edition, install the optional coverage,
jsonschema and pytest packages and run `python -B tools/record_run.py`
with `--python` for each supported interpreter installed. If the recorded
counts change, regenerate and rerun until `--check` and the record agree.

Build the working documents with `python -B tools/build_kit_docs.py PACKAGE_FOLDER`.
Use `python -B tools/make_zip.py --help` for package staging and checksums.
""")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package_root", type=Path)
    build(parser.parse_args().package_root)


if __name__ == "__main__":
    main()
