"""Break each business rule on purpose and check that the test suite notices.

    python tools/rule_mutants.py            run all rule mutants, write RULE_MUTANTS.md

Each mutant changes one line of the rules in a temporary copy of the package. A mutant is
killed when the tests fail. A surviving mutant means a rule could break unnoticed.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

MUTANTS: list[tuple[str, str, str, str, str]] = [
    # ---- estimates, feed health and missing milestones
    ("M01", "src/eoh/model.py", "newest = max(e.created_time for e in pool)\n        return [e for e in pool if e.created_time == newest]",
     "newest = max(e.received_at for e in pool)\n        return [e for e in pool if e.received_at == newest]", "estimates ordered by arrival instead of creation time"),
    ("M02", "src/eoh/service.py", "if feed.last_success_at is None or feed.last_success_at < due:",
     "if False:", "missing milestone raised while the feed has not answered"),
    ("M03", "src/eoh/service.py", "elif max(failing) - feed.first_failure_at >= feed.failure_window:",
     "elif True:", "IT incident on the first failure, without a failure window"),
    ("M04", "src/eoh/service.py", "if feed.incident_id is not None:",
     "if False:", "a further failure is not recorded on the open incident"),
    # ---- amendments and bookings
    ("M05", "src/eoh/service.py", "if ev.created_time >= shipment.change_accepted_at:",
     "if True:", "a confirmation older than the accepted change restores booked"),
    ("M06", "src/eoh/service.py", "shipment.booking = BookingStatus.CHANGE_PENDING",
     "shipment.booking = shipment.booking", "an accepted change leaves the old booking shown as binding"),
    ("M07", "src/eoh/service.py", "if source not in self.config.delivery_sources:",
     "if False:", "any source may confirm delivery"),
    # ---- access
    ("M08", "src/eoh/view.py", "    if principal.org_id != snap.org_id:\n        return None",
     "    if False:\n        return None", "the view layer stops checking the organization"),
    ("M09", "src/eoh/view.py", "        return Role.BILLING in principal.roles\n    return bool(principal.roles & {Role.SHIPPING, Role.BILLING})\n\n\ndef customer_view",
     "        return True\n    return bool(principal.roles & {Role.SHIPPING, Role.BILLING})\n\n\ndef customer_view", "a shipping contact sees invoices"),
    ("M10", "src/eoh/view.py", 'if ship.stage == "booked" and (before is None or rank_before < STAGE_RANK["booked"]):',
     'if ship.stage == "booked":', "a booking notice on every publication"),
    # ---- intake
    ("M11", "src/eoh/service.py", "        if facts == order.effective:\n            order.receipts.append(ReceiptRecord(receipt, \"duplicate\"))",
     "        if False:\n            order.receipts.append(ReceiptRecord(receipt, \"duplicate\"))", "an identical copy becomes a change"),
    ("M12", "src/eoh/service.py", "if existing is not None and self._transport.get(transport) == (existing.order_ref, facts):",
     "if False:", "a resend of the same message is not recognized"),
    ("M13", "src/eoh/service.py", "        if ev.created_time is None:\n            self._open(",
     "        if False:\n            self._open(", "an estimate without creation time is applied"),
    ("M14", "src/eoh/service.py", "if shipment.equipment_count(milestone) < shipment.containers:",
     "if False:", "one container loaded shows the shipment as loaded"),
    ("M15", "src/eoh/view.py", "if total and delivered == total:",
     "if delivered:", "one of two delivered reads Delivered"),
    ("M16", "src/eoh/service.py", "if s.active and s.carrier == feed.carrier and s.booking is not BookingStatus.NONE and not s.delivered:",
     "if s.active and s.carrier == feed.carrier and s.booking is not BookingStatus.NONE:", "a delivered shipment is listed in an IT incident"),
    ("M17", "src/eoh/acceptance.py", 'if "MODEL" in row["Test environment"].upper():',
     "if False:", "a MODEL environment can pass a gate"),
    ("M18", "src/eoh/adapters/dcsa_tnt_220.py", 'laden = event.get("emptyIndicatorCode") == "LADEN"',
     "laden = True", "empty container moves count as cargo milestones"),
    ("M19", "src/eoh/adapters/push.py", "return hmac.compare_digest(signature, sign(body, secret))",
     "return True", "an unsigned push notification is accepted"),
    ("M20", "src/eoh/service.py", "        feed.first_failure_at = None\n        feed.consecutive_failures = 0\n        restored = feed.incident_id",
     "        feed.consecutive_failures = 0\n        restored = feed.incident_id", "a restored feed keeps its old failure start"),
    ("M21", "src/eoh/quotes.py", 'if found.state != "accepted":',
     "if False:", "an order binds to a superseded quote edition"),
    ("M22", "src/eoh/service.py", "if by not in (finance.owner, finance.backup):",
     "if False:", "anyone may release an invoice"),
    # ---- second review: one message key, many orders
    ("M23", "src/eoh/service.py", "if existing is not None and self._transport.get(transport) == (existing.order_ref, facts):",
     "if existing is not None and transport in self._transport:", "a message key alone marks a resend, whatever it carries"),
    ("M24", "src/eoh/service.py", '            self._close_key(dedup, receipt.received_at, f"input replayed: {outcome.disposition} on {outcome.order_ref}")',
     "            pass", "a replayed input leaves its intake and master-data items open"),
    # ---- second review: the legs follow the accepted lines
    ("M25", "src/eoh/service.py", "problem = self._change_problem(order, proposed)",
     "problem = None", "a change may rewrite what the carrier already reported"),
    ("M26", "src/eoh/service.py", "if shipment is None or not shipment.active:",
     "if False:", "an added line gets no leg"),
    ("M27", "src/eoh/service.py", "                shipment.cancelled_at = at",
     "                shipment.cancelled_at = None", "a removed line keeps its leg"),
    ("M28", "src/eoh/service.py", "                if shipment.booking is not BookingStatus.NONE:\n                    self._open(",
     "                if False:\n                    self._open(", "the booking of a removed line is never cancelled"),
    ("M29", "src/eoh/service.py", "        if shipment.active:\n            outcome = self._apply(order, shipment, evidence)",
     "        if True:\n            outcome = self._apply(order, shipment, evidence)", "carrier evidence still applies to a removed leg"),
    ("M30", "src/eoh/service.py", "if s.active and s.carrier == feed.carrier",
     "if s.carrier == feed.carrier", "a removed leg is listed in an IT incident"),
    ("M31", "src/eoh/service.py", "if shipment.carrier != feed.carrier or not shipment.active:",
     "if shipment.carrier != feed.carrier:", "a removed leg is checked for missing milestones"),
    ("M32", "src/eoh/view.py", "        if not shipment.active:\n            continue",
     "        if False:\n            continue", "a removed leg stays in the customer view"),
    ("M33", "src/eoh/service.py", "shipment.load_port, shipment.discharge_port = facts.origin, facts.destination",
     "pass", "an accepted route change keeps the old ports"),
    ("M34", "src/eoh/model.py", "pool = [e for e in self.estimates if e.location == self.discharge_port]",
     "pool = list(self.estimates)", "an estimate for the old port survives a destination change"),
    ("M35", "src/eoh/service.py", "                shipment.milestones.pop(milestone, None)",
     "                pass", "more containers leave the old container milestone standing"),
    # ---- second review: a pending change and an undated confirmation
    ("M36", "src/eoh/view.py", 'if ship.change_pending and ship.stage != "change_pending":',
     "if False:", "a pending change disappears once the leg moves"),
    ("M37", "src/eoh/view.py", "        elif before is not None and before.change_pending and not ship.change_pending:",
     "        elif False:", "no notice when the carrier confirms a change on a moving leg"),
    ("M38", "src/eoh/service.py", "                if ev.created_time is None:\n                    self._open(",
     "                if False:\n                    self._open(", "an undated confirmation ends a pending change"),
    # ---- second review: vessel events and containers
    ("M39", "src/eoh/model.py", "        if milestone in VESSEL_MILESTONES:\n            return self._sailing_covers_all()",
     "        if False:\n            return self._sailing_covers_all()", "a departure counts for a partly loaded leg"),
    ("M40", "src/eoh/model.py", "        return max(loads) <= first_call",
     "        return True", "a container loaded after its vessel left counts as departed"),
    # ---- second review: feed results recorded out of order
    ("M41", "src/eoh/service.py", "            if feed.last_success_at is not None and at <= feed.last_success_at:\n                return PollOutcome(False, 0, feed.incident_id)",
     "            if False:\n                return PollOutcome(False, 0, feed.incident_id)", "a failure older than the last success backdates the outage"),
    ("M42", "src/eoh/service.py", "        if feed.last_success_at is not None and at <= feed.last_success_at:\n            return None",
     "        if False:\n            return None", "an older success moves the last success back"),
    ("M43", "src/eoh/service.py", "        if feed.first_failure_at is not None and at < feed.first_failure_at:\n            return None",
     "        if False:\n            return None", "a success from before the outage ends it"),
    # ---- second review: equally new estimates and the event location
    ("M44", "src/eoh/model.py", "return current[0] if len({e.eta for e in current}) == 1 else None",
     "return current[0] if current else None", "of two equally new estimates, the first one is shown"),
    ("M45", "src/eoh/view.py", "    elif ship.eta_review:",
     "    elif False:", "a withdrawn estimate leaves no word on the leg"),
    ("M46", "src/eoh/adapters/dcsa_tnt_220.py", 'from_event = (event.get("eventLocation") or {}).get("UNLocationCode")',
     "from_event = None", "a UN/LOCODE given only in the event location is lost"),
    ("M47", "src/eoh/adapters/dcsa_tnt_220.py", "    if len(codes) > 1:",
     "    if False:", "two different places on one event are guessed"),
]


def run_tests(where: Path) -> bool:
    result = subprocess.run(
        [sys.executable, "-I", "-m", "pytest", "-x", "-q", "-p", "no:randomly"],
        cwd=where, capture_output=True, text=True, timeout=600,
    )
    return result.returncode == 0


def main() -> int:
    rows = []
    survived = 0
    for mutant_id, rel, old, new, meaning in MUTANTS:
        with tempfile.TemporaryDirectory() as tmp:
            copy = Path(tmp) / "pkg"
            shutil.copytree(ROOT, copy, ignore=shutil.ignore_patterns(".coverage", "__pycache__", "*.pyc"))
            target = copy / rel
            text = target.read_text(encoding="utf-8")
            if text.count(old) != 1:
                rows.append((mutant_id, rel, meaning, "NOT APPLIED"))
                survived += 1
                continue
            target.write_text(text.replace(old, new), encoding="utf-8")
            killed = not run_tests(copy)
            rows.append((mutant_id, rel, meaning, "killed" if killed else "SURVIVED"))
            survived += 0 if killed else 1
    lines = [
        "# Rule mutants",
        "",
        "Each mutant breaks one business rule in a temporary copy of the package. A mutant is killed when the test suite fails.",
        "Run with `python tools/rule_mutants.py`.",
        "",
        "| Mutant | File | Rule broken on purpose | Result |",
        "|---|---|---|---|",
    ]
    lines += [f"| {m} | `{f}` | {meaning} | {r} |" for m, f, meaning, r in rows]
    lines += ["", f"{len(rows) - survived} of {len(rows)} killed."]
    (ROOT / "RULE_MUTANTS.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return 1 if survived else 0


if __name__ == "__main__":
    sys.exit(main())
