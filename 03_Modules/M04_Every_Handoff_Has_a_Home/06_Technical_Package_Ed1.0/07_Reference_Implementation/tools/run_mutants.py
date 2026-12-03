"""Rule mutants: break one rule at a time and prove the suite notices.

    python -B tools/run_mutants.py              run all mutants with this interpreter
    python -B tools/run_mutants.py --only M05   run selected mutants

Each mutant replaces one exact snippet in a fresh copy of the project and runs
the whole suite there. A kill requires a named test failure beyond generated-file drift. Writes
RULE_MUTANTS.md.
"""

from __future__ import annotations

import argparse
import platform
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HOME = "src/handoff_home/home.py"

MUTANTS = [
    ("M01", "src/handoff_home/identity.py", 'return derived_id("TR", org_id, intake_context, transport_message_id)',
     'return derived_id("TR", intake_context, transport_message_id)', "Transport identity includes the verified organization (GAP-01)"),
    ("M02", HOME, 'if prior["payload_hash"] == phash:\n                    return IntakeResult("duplicate"',
     'if True:\n                    return IntakeResult("duplicate"', "Same-scope reuse with new content is held (GAP-01)"),
    ("M03", HOME, "eid = evidence_id(key, obs.leg_id, obs.equipment_id, obs.kind, obs.classifier, obs.place, occurred)",
     "eid = evidence_id(key, obs.leg_id, obs.equipment_id, obs.kind, obs.classifier, obs.place + obs.path, occurred)",
     "Evidence identity excludes the path, so channels coalesce (GAP-02)"),
    ("M04", HOME, 'if obs.authenticated_source != booking["partner_id"]:', "if False:",
     "Only the assigned partner may report (GAP-03)"),
    ("M05", HOME, "if obs.place != expected:", "if False:", "The event must be at the agreed facility (GAP-03)"),
    ("M06", HOME, 'if obs.equipment_id != facts["equipment_id"]:', "if False:", "The event must name the ordered container (GAP-03)"),
    ("M07", HOME, "if obs.leg_id != leg:", "if False:", "The event must be on the assigned leg (GAP-03, GAP-08)"),
    ("M08", HOME, "if obs.claimed_source and obs.claimed_source != obs.authenticated_source:", "if False:",
     "A payload cannot claim another sender (GAP-03)"),
    ("M09", HOME, 'if readback["view_org"] != key.org_id:', "if False:", "Readback runs in the order's own organization (GAP-09)"),
    ("M10", HOME, 'if readback["facts_hash"] != order["facts_hash"]:', "if False:", "Readback matches the stored facts (GAP-09)"),
    ("M11", HOME, 'if not self.canon.shipping_entitlement(key.org_id, readback["entitlement"]):', "if False:",
     "Readback uses a shipping-view entitlement (GAP-09)"),
    ("M12", HOME, '"change_in_review": in_review is not None,',
     '"change_in_review": in_review is not None,\n            "invoice_ref": None,',
     "The shipping projection has no invoice field (GAP-04)"),
    ("M13", HOME, 'if not self.canon.published(scope) or (cutoff and row["verified_at"] > cutoff):',
     'if cutoff and row["verified_at"] > cutoff:', "The shipping view shows only the pilot scope"),
    ("M14", HOME, "        if absent:", "        if False:", "Out-of-order events are held (H0-G16)"),
    ("M15", HOME, "        if missing:", "        if False:", "Collection waits for the releases (H0-G18)"),
    ("M16", HOME, 'if requires and (authorizer != requires["authorizer"] or (requires.get("pod_id") and not pod_id)):',
     'if requires and authorizer != requires["authorizer"]:', "Delivery needs a proof-of-delivery ID (H0-G18)"),
    ("M17", HOME, 'if slot is not None and slot["evidence_id"] != eid:', "if False:",
     "A second different actual is held as a conflict (GAP-02)"),
    ("M18", HOME, 'if obs.classifier != "ACT":', "if False:", "Planned and estimated reports never publish (H0-G11)"),
    ("M19", HOME, 'if result == "fail":', 'if result in ("fail", "empty"):', "A valid empty reply is not a failure (H0-G17)"),
    ("M20", HOME, "if streak >= self.feed_failure_threshold and incident is None:",
     "if streak > self.feed_failure_threshold and incident is None:", "The incident opens at the threshold (H0-G17)"),
    ("M21", HOME, " AND o.org_id NOT IN (SELECT org_id FROM publication_pauses)",
     " AND NOT EXISTS (SELECT 1 FROM publication_pauses)",
     "An organization pause leaves other organizations eligible for dispatch (H0-G20)"),
    ("M22", "canon/access.json", '"release_invoice": ["finance"]', '"release_invoice": ["finance", "integration_lead"]',
     "Only Finance releases an invoice (H0-G13)"),
    ("M23", HOME, "if needed and occurred < max(verified[name] for name in needed):", "if False:",
     "An event earlier than its predecessor is held (H0-G16)"),
    ("M24", "src/handoff_home/normalize.py", '        "source": obs.authenticated_source,\n    }\n\n\ndef parity_hash',
     '        "source": obs.authenticated_source,\n        "transport_message_id": obs.transport_message_id,\n    }\n\n\ndef parity_hash',
     "Parity excludes transport identity (GAP-06)"),
    ("M25", "src/handoff_home/normalize.py", "time = parse_iso(local + offset.strip())", 'time = parse_iso(local + "+00:00")',
     "A local offset is converted to UTC (GAP-07)"),
    ("M26", HOME, 'promoted = self._promote(cur, key, received_at)\n            return IngestResult("verified", oid, eid,',
     'promoted = ()\n            return IngestResult("verified", oid, eid,', "Held events recover by rule (LIM-01)"),
    ("M27", HOME, "if first is None or iso_z(at) < first:", "if first is None:",
     "A readback cannot predate the receipt (GAP-09)"),
    ("M28", HOME, 'contact = self.canon.may_view(contact_id, "shipping_view")\n        if contact is None or contact["org_id"] != key.org_id:',
     'contact = self.canon.may_view(contact_id, "shipping_view")\n        if contact is None:',
     "No read across organizations (GAP-01)"),
    ("M29", HOME, 'if channel == "email" and not (extraction.get("authorized") is True',
     'if False and not (extraction.get("authorized") is True', "Email needs an authorized extraction (H0-G03)"),
    ("M30", HOME, 'if obs.kind not in self.canon.kinds_for_leg(leg):', "if False:",
     "The event must belong to the leg (GAP-08)"),
    ('M31',
     'src/handoff_home/home.py',
     'if readback.get("read_order") != key.as_dict():',
     'if False:',
     'Saved requires the observed purchase order and organization (H0-G06)'),
    ('M32',
     'src/handoff_home/home.py',
     'if stored != attempted:',
     'if False:',
     'A readback reference cannot authorize a different check (H0-G06)'),
    ('M33',
     'src/handoff_home/home.py',
     'if prior["authorized"] and readback.get("read_order") != key.as_dict():',
     'if False:',
     'Even a replay must carry the observed order key (H0-G06)'),
    ('M34',
     'src/handoff_home/home.py',
     'if not self.canon.readback_reader_listed(readback["reader"]):',
     'if False:',
     'Readback requires a listed reader (H0-G06)'),
    ('M35',
     'src/handoff_home/home.py',
     'if sub.claimed_org and sub.claimed_org != org:',
     'if False:',
     'A claimed organization must agree with the verified intake (H0-G04)'),
    ('M36',
     'src/handoff_home/home.py',
     'if not self.canon.customer_channel_allowed(org, channel):',
     'if False:',
     'Customer messages require a registered channel (H0-S1)'),
    ('M37',
     'src/handoff_home/home.py',
     'if not self.canon.partner_path_allowed(leg, obs.path):',
     'if False:',
     'Pickup evidence requires a registered partner path (H0-S2)'),
    ('M38',
     'src/handoff_home/home.py',
     'if order["facts_hash"] == sub.facts_hash:',
     'if False:',
     'The same normalized facts are a copy, including email intake (H0-G03)'),
    ('M39',
     'src/handoff_home/home.py',
     'if not same:\n                raise ValueError(f"booking {booking_ref} belongs to another assignment")',
     'if False:\n                raise ValueError(f"booking {booking_ref} belongs to another assignment")',
     'One booking reference cannot move to a different assignment (H0-S2)'),
    ('M40',
     'src/handoff_home/home.py',
     'contact = self.canon.may_view(contact_id, "billing_view")\n        if contact is None or contact["org_id"] != key.org_id:',
     'contact = self.canon.may_view(contact_id, "billing_view")\n        if contact is None:',
     'Billing also checks the organization of the contact (H0-G13)'),
    ('M41',
     'src/handoff_home/home.py',
     'if not self.canon.can(by_role, "pause_publication"):',
     'if False:',
     'Only an authorized role can pause publication (H0-G20)'),
    ('M42',
     'src/handoff_home/home.py',
     'if not self.canon.can(by_role, "accept_order"):',
     'if False:',
     'Only the desk can accept the order (H0-G19)'),
    ('M43',
     'src/handoff_home/home.py',
     'reference = parse_iso(planned or booking["confirmed_at"])',
     'reference = parse_iso(booking["confirmed_at"])',
     'A known plan starts the overdue window (H0-G21)'),
    ('M44',
     'src/handoff_home/home.py',
     'self._close_work(cur, failed_key, at, "authorized readback")',
     'pass  # leave the failed readback open',
     'An authorized retry closes the failed-readback item (H0-G06)'),
    ('M45',
     'src/handoff_home/home.py',
     '"change_in_review": in_review is not None,',
     '"change_in_review": False,',
     'An amendment remains in review on the original order (H0-G19)'),
    ('M46',
     'src/handoff_home/home.py',
     'self.store.checkpoint("ingest.after_evidence")',
     'pass  # skip the rollback checkpoint',
     'Interruption between evidence and outbox is exercised (H0-G15)'),
    ('M47',
     'src/handoff_home/home.py',
     'UPDATE outbox SET dispatched_at = ? WHERE token = ? AND dispatched_at IS NULL',
     'UPDATE outbox SET dispatched_at = ? WHERE token = ? AND 0',
     'A successfully dispatched row is skipped on a later run (H0-G15)'),
    ('M48',
     'src/handoff_home/home.py',
     'if not self.canon.published(scope):\n            return None',
     'if False:\n            return None',
     'The outbox excludes everything outside the pilot scope (H0-G18)'),
    ('M49',
     'src/handoff_home/home.py',
     'if (quote_id, quote_edition) != (facts["quote_id"], facts["quote_edition"]):',
     'if False:',
     'An acceptance names the stored quote and edition (H0-G19)'),
    ('M50',
     'src/handoff_home/home.py',
     'if not self.canon.can(by_role, "resume_publication"):',
     'if False:',
     'Only an authorized role can resume publication (H0-G20)'),
    ("M51", HOME, 'if prior is not None and prior["disposition"] != "rejected":',
     "if prior is not None:", "A rejected observation can be corrected and evaluated again (H0-S2)"),
    ("M52", HOME, "if receipt is None:\n            return\n",
     "if receipt is None:\n            receipt = {'saved_at': ''}\n",
     "A verified pickup waits for Saved before its customer notice (H0-S2)"),
    ("M53", HOME, "if self._booking_at_or_before(cur, key, iso_z(at)):",
     "if False:", "A readback must be strictly before the earliest booking (H0-G06)"),
    ("M54", HOME, '" AND o.org_id NOT IN (SELECT org_id FROM publication_pauses)"',
     '""', "Pause is checked before each notice attempt (H0-G20)"),
    ("M55", HOME, "if key.parts() in affected:",
     "if False:", "An open feed incident suppresses overdue pickup alerts for affected orders"),
    ("M56", HOME, "AND ? IS NOT NULL ORDER BY e.occurred_at",
     "AND COALESCE(?, '') IS NOT NULL ORDER BY e.occurred_at",
     "The shipping view withholds Picked up until Saved is visible (H0-S2)"),
]

FAILED = re.compile(r"^(?:FAIL|ERROR): (\S+) \((\S+)\)", re.M)


def run_mutant(mutant: tuple[str, str, str, str, str], python: str) -> dict[str, object]:
    ident, relative, find, replace, rule = mutant
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp) / "work"
        shutil.copytree(ROOT, work, ignore=shutil.ignore_patterns(Path(tmp).name, "__pycache__", "*.pyc", ".coverage", "*.sqlite*",
                                                                  "dist", ".pytest_cache"))
        target = work / relative
        text = target.read_text(encoding="utf-8")
        count = text.count(find)
        if count != 1:
            raise SystemExit(f"{ident}: the snippet occurs {count} times in {relative}")
        target.write_text(text.replace(find, replace), encoding="utf-8")
        proc = subprocess.run([python, "-B", "-m", "unittest", "discover", "-s", "tests", "-t", "."], cwd=work,
                              capture_output=True, text=True, timeout=600)
    failing = sorted({f"{cls.rsplit('.', 1)[-1]}.{name}" for name, cls in FAILED.findall(proc.stderr)})
    behavioral = [name for name in failing
                  if name != "CanonTests.test_generated_files_are_current"]
    return {"id": ident, "file": relative, "rule": rule,
            "killed": proc.returncode != 0 and bool(behavioral), "failing": behavioral}


def write_report(results: list[dict[str, object]], python: str) -> Path:
    killed = sum(1 for r in results if r["killed"])
    version = subprocess.run([python, "-V"], capture_output=True, text=True).stdout.strip()
    lines = [
        "# Rule mutants",
        "",
        f"Recorded by tools/run_mutants.py on {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')} with {version}"
        f" on {platform.system()} {platform.machine()}.",
        "",
        f"Result: {killed} of {len(results)} mutants killed. Each kill has a named test failure beyond generated-file drift.",
        "",
        "| Mutant | File | Rule it breaks | Killed | Failing tests (first three) |",
        "|---|---|---|---|---|",
    ]
    for r in results:
        shown = ", ".join(r["failing"][:3]) + (" ..." if len(r["failing"]) > 3 else "")
        lines.append(f"| {r['id']} | {r['file']} | {r['rule']} | {'yes' if r['killed'] else 'NO'} | {shown} |")
    path = ROOT / "RULE_MUTANTS.md"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the rule mutants.")
    parser.add_argument("--only", nargs="*", default=None)
    parser.add_argument("--python", default=sys.executable)
    args = parser.parse_args(argv)
    selected = [m for m in MUTANTS if not args.only or m[0] in args.only]
    results = []
    for mutant in selected:
        result = run_mutant(mutant, args.python)
        results.append(result)
        print(f"{result['id']} {'killed' if result['killed'] else 'SURVIVED'} {result['rule']}", flush=True)
    if not args.only:
        print(f"report: {write_report(results, args.python).relative_to(ROOT)}")
    return 0 if all(r["killed"] for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())
