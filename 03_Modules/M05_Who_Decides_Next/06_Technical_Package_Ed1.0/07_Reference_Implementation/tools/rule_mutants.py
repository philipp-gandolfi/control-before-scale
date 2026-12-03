"""Rule mutants: break one business rule at a time and prove a test notices.

Each mutant changes one line of the reference implementation in a scratch
copy, runs the whole suite and expects at least one failure. A mutant that
survives means a rule is not pinned down by a test.

    python tools/rule_mutants.py            run all mutants, print a summary
    python tools/rule_mutants.py --write    also rewrite RULE_MUTANTS.md
    python tools/rule_mutants.py --only M07 run selected mutants

Standard library only. Runs offline. Two parallel jobs by default.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import datetime as dt
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COPY = ("src", "tests", "canon", "schemas", "office_scripts")

# (id, rule, file, original text, mutated text, occurrence)
MUTANTS = [
    # Quotes and commercial commitments (E-05, R01)
    ("M01", "Only a Pricing Approver issues a firm quote", "authority.py",
     'if not roster.holds(actor, "PRICING_APPROVER"):', "if False:", 1),
    ("M02", "A budgetary estimate is never a firm quote", "authority.py",
     'if quote.kind != "firm":', "if False:", 1),
    ("M03", "Required charges must be on the quote", "authority.py",
     "if quote.missing_charges:", "if False:", 1),
    ("M04", "The author cannot approve the exception on the same quote", "authority.py",
     "if quote.price_exception and quote.author == actor:", "if False:", 1),
    ("M05", "Issued version and calculation are read back before release", "authority.py",
     "if not (quote.calculation_ref and quote.read_back):", "if not quote.calculation_ref:", 1),
    ("M06", "Commercial commitments stay inside the delegation", "authority.py",
     "if amount_usd > limit:", "if False:", 1),
    ("M07", "The commercial limit is inclusive", "authority.py",
     "if amount_usd > limit:", "if amount_usd >= limit:", 1),
    ("M08", "Required charges are derived from the quote book", "orders.py",
     "if code not in {c.code for c in charges})", "if False)", 1),
    # Receipt and acceptance (E-04, R01)
    ("M09", "Only the Order Acceptance Holder accepts", "authority.py",
     'if not roster.holds(actor, "ORDER_ACCEPTANCE", f"desk:{desk}"):', "if False:", 1),
    ("M10", "An open conflict blocks acceptance", "authority.py",
     "if order.open_conflicts:", "if False:", 1),
    ("M11", "Acceptance needs an issued quote version", "authority.py",
     'if quote is None or quote.status != "issued":', "if quote is None:", 1),
    ("M12", "The order must cite the accepted quote version", "authority.py",
     "!= (quote.quote_id, quote.version):", '!= (quote.quote_id, order.fields.get("quote_version")):', 1),
    ("M13", "An expired quote cannot be accepted", "authority.py",
     "if local_day > quote.valid_through:", "if False:", 1),
    ("M14", "The last valid day still counts", "authority.py",
     "if local_day > quote.valid_through:", "if local_day >= quote.valid_through:", 1),
    ("M15", "A scope difference goes back to Pricing", "authority.py",
     "    if differing:", "    if False:", 1),
    ("M16", "A different value on a second channel opens a conflict", "orders.py",
     "if ours != theirs and not any(", "if False and ours != theirs and not any(", 1),
    ("M17", "A receipt after acceptance does not reopen the order", "orders.py",
     "if candidate.acceptance is not None:", "if False:", 1),
    ("M18", "The same receipt is linked once", "orders.py",
     "if any(r.id == receipt.id for r in candidate.receipts):", "if False:", 1),
    ("M19", "The accepting desk opens the shipment", "authority.py",
     'if not roster.holds(actor, "ORDER_ACCEPTANCE", f"desk:{desk}"):', "if False:", 2),
    ("M20", "No shipment before acceptance", "authority.py",
     "if order.acceptance is None:", "if False:", 1),
    # Booking and recovery (E-06, E-08)
    ("M21", "Only the Shipment Owner confirms the booking", "authority.py",
     "if actor != shipment.owner:", "if False:", 1),
    ("M22", "Booking waits for the accepted order", "authority.py",
     "if not shipment.order_accepted:", "if False:", 1),
    ("M23", "Carrier confirmation must match job and leg", "authority.py",
     'if confirmation.get("shipment") != shipment.id or confirmation.get("leg") not in shipment.legs:',
     "if False:", 1),
    ("M24", "A charge to the customer is a commercial decision", "authority.py",
     "    if customer_pays:", "    if False:", 1),
    ("M25", "Recovery spend stays inside the holder's own limit", "authority.py",
     "if amount_usd > (limit or 0):", "if False:", 1),
    ("M26", "The recovery limit is inclusive", "authority.py",
     "if amount_usd > (limit or 0):", "if amount_usd >= (limit or 0):", 1),
    # Partner evidence (E-07, R02)
    ("M27", "Only an evidence checker verifies partner evidence", "authority.py",
     'if roster.holds(actor, "INLAND_EVIDENCE", scope) or roster.holds(actor, "SHIPMENT_OWNER", scope):',
     "if True:", 1),
    ("M28", "Evidence must name this shipment", "shipments.py",
     "elif named_shipment is not None and named_shipment != shipment.id:", "elif False:", 1),
    ("M29", "Evidence must name this booking", "shipments.py",
     "if named_booking is not None and named_booking != shipment.booking:", "if False:", 1),
    ("M30", "Evidence must name this container", "shipments.py",
     "if event.container != shipment.container:", "if False:", 1),
    ("M31", "Evidence must name this leg", "shipments.py",
     "if event.leg is not None and event.leg != leg.id:", "if False:", 1),
    ("M32", "Evidence must come from the assigned partner", "shipments.py",
     'if event.source != (leg.partner if expected_source == "leg_partner" else expected_source):',
     "if False:", 1),
    ("M33", "Evidence must happen at the leg's location", "shipments.py",
     'if event.location != (leg.origin if side == "from" else leg.destination):', "if False:", 1),
    ("M34", "An actual cannot be later than its receipt", "shipments.py",
     "if event.actual > event.received:", "if False:", 1),
    ("M35", "Milestones arrive in order", "shipments.py",
     "if before is None or event.actual < before.actual:", "if False:", 1),
    ("M36", "Only verified evidence changes the shipment", "shipments.py",
     'if verdict.status != "VERIFIED":', "if False:", 1),
    ("M37", "A feed in error is not healthy", "shipments.py",
     "return not self.in_error and now - self.last_heartbeat",
     "return now - self.last_heartbeat", 1),
    # One customer voice (E-11, R05)
    ("M38", "Only the current Shipment Owner speaks for the shipment", "authority.py",
     "if actor != shipment.owner:", "if False:", 2),
    ("M39", "Only intake sends a receipt notice", "notices.py",
     'if not self.roster.holds(sender, "ORDER_INTAKE"):', "if False:", 1),
    ("M40", "Commercial content goes through the Account Owner", "notices.py",
     'if commercial or MONEY.search(f"{last_verified} {underway}"):', "if False:", 1),
    ("M41", "The update states the last verified fact", "notices.py",
     "if last_verified != verified_fact:", "if False:", 2),
    ("M42", "The next update time lies in the future", "notices.py",
     "if next_update_at is None or next_update_at <= at:", "if next_update_at is None:", 1),
    ("M43", "A second draft on the same fact goes to review", "notices.py",
     "if earlier.sender == sender and earlier.content == notice.content:", "if True:", 1),
    ("M44", "The sender approves the draft", "notices.py",
     "if approver != notice.sender:", "if False:", 1),
    ("M45", "A notice goes out once", "notices.py",
     'if notice.state == "SENT":', "if False:", 1),
    # Handover and absence (E-02, E-03, R03)
    ("M46", "Only the owner sends a handover", "work.py",
     "if sender != shipment.owner:", "if False:", 1),
    ("M47", "The read-back must match the checklist", "work.py",
     "if read_back != handover.checklist:", "if False:", 1),
    ("M48", "An expired handover cannot be accepted", "work.py",
     'if handover.state != "SENT":', "if False:", 1),
    ("M49", "The window expires into interim custody", "work.py",
     'if handover.state == "SENT" and now > handover.window_end:', "if False:", 1),
    ("M50", "Acceptance at the window end still counts", "work.py",
     'if handover.state == "SENT" and now > handover.window_end:',
     'if handover.state == "SENT" and now >= handover.window_end:', 1),
    ("M51", "An unavailable receiver cannot accept", "authority.py",
     "if not roster.is_available(actor):", "if False:", 1),
    ("M52", "A handover is accepted by its addressee", "authority.py",
     "if handover.to_person and actor not in (handover.to_person, duty):", "if False:", 1),
    ("M53", "The receiver must be qualified on the receiving desk", "authority.py",
     "if actor != duty and not roster.qualified_owner(actor, handover.to_desk):", "if False:", 1),
    ("M54", "Only the Duty Lead or Desk Lead assigns", "authority.py",
     "if not _is_lead(roster, actor, desk):", "if False:", 1),
    ("M55", "Work goes to an available assignee", "authority.py",
     "if not roster.is_available(assignee):", "if False:", 1),
    ("M56", "Work goes to a qualified assignee", "authority.py",
     "if not roster.qualified_owner(assignee, desk):", "if False:", 1),
    ("M57", "Only a lead records an absence", "authority.py",
     "    if _is_lead(roster, actor, desk):\n        return _allow(\"the desk's lead records the absence\")",
     "    if True:\n        return _allow(\"the desk's lead records the absence\")", 1),
    # Tasks and queue (E-02, E-09)
    ("M58", "An absent assignee's task goes to the Duty Lead", "work.py",
     "if task.assignee in self.groups or not self.roster.is_available(task.assignee):",
     "if task.assignee in self.groups:", 1),
    ("M59", "A finished task does not swallow a new one", "work.py",
     'if task.dedupe_key == dedupe_key and task.state != "DONE":', "if task.dedupe_key == dedupe_key:", 1),
    ("M60", "Only the task owner closes the task", "work.py",
     "if actor != self.owner_of(task):", "if False:", 1),
    ("M61", "A task closes with evidence", "work.py",
     "if not evidence:", "if False:", 1),
    ("M62", "Overdue means past the due time", "work.py",
     'if t.state != "DONE" and now > t.due]', 'if t.state != "DONE"]', 1),
    ("M63", "A task due now is not yet overdue", "work.py",
     'if t.state != "DONE" and now > t.due]', 'if t.state != "DONE" and now >= t.due]', 1),
    # Regulated release and POD (E-10, E-12)
    ("M64", "Regulated release stays with the authorized customs route", "authority.py",
     'if not roster.holds(actor, "TRADE_RELEASE"):', "if False:", 1),
    ("M65", "The file operator cannot record its regulated release", "authority.py",
     "if actor in shipment.operators():", "if False:", 1),
    ("M66", "Only the Shipment Owner releases the POD", "authority.py",
     "if actor != shipment.owner:", "if False:", 3),
    ("M67", "The POD is verified before release", "authority.py",
     'if shipment.pod_state != "VERIFIED":', "if False:", 1),
    # Billing and Finance (E-12, E-13, R04)
    ("M68", "Only the billing preparer marks an event ready", "authority.py",
     'if roster.holds(actor, "BILLING_PREPARER"):', "if True:", 1),
    ("M69", "Only a Finance Approver releases", "authority.py",
     'if not roster.holds(actor, "FINANCE_RELEASE"):', "if False:", 1),
    ("M70", "The file operator cannot release its invoice", "authority.py",
     "if actor in shipment.operators():", "if False:", 2),
    ("M71", "Only a billing-ready event is released", "authority.py",
     'if event.state != "READY":', "if False:", 1),
    ("M72", "The invoice goes to the authorized billing contact", "authority.py",
     "if recipient not in billing_contacts:", "if False:", 1),
    ("M73", "A credit note stays inside the Finance limit", "authority.py",
     'if amount_usd > (roster.limit(actor, ("FINANCE_RELEASE",)) or 0):', "if False:", 1),
    ("M74", "The freight event needs the accepted order", "billing.py",
     "if shipment.order_accepted:", "if True:", 1),
    ("M75", "A released POD still counts as verified", "billing.py",
     'if shipment.pod_state in ("VERIFIED", "RELEASED"):', 'if shipment.pod_state == "VERIFIED":', 1),
    ("M76", "Accruals must match within tolerance", "billing.py",
     'abs(line["invoiced"] - line["accrued"]) > line["tolerance_usd"]',
     'abs(line["invoiced"] - line["accrued"]) > line["tolerance_usd"] * 10', 1),
    ("M77", "The accrual tolerance is inclusive", "billing.py",
     'abs(line["invoiced"] - line["accrued"]) > line["tolerance_usd"]',
     'abs(line["invoiced"] - line["accrued"]) >= line["tolerance_usd"]', 1),
    ("M78", "Readiness is recorded once; a released event stays released", "billing.py",
     'if event.state != "OPEN":', "if False:", 1),
    ("M79", "An invoice event is released once", "billing.py",
     'if event.state == "RELEASED":', "if False:", 1),
    # Desk clock (E-03)
    ("M80", "Holidays are not business days", "deskclock.py",
     "return day.weekday() in self.business_days and day not in self.holidays",
     "return day.weekday() in self.business_days", 1),
    ("M81", "The desk closes at closing time", "deskclock.py",
     "return self.opens <= local.time() < self.closes", "return self.opens <= local.time() <= self.closes", 1),
    ("M82", "A window that ends at closing time stays on the same day", "deskclock.py",
     "if remaining <= available:", "if remaining < available:", 1),
    ("M83", "Fixed offsets are valid only inside the MODEL window", "deskclock.py",
     "if not self.valid_from <= local.date() <= self.valid_through:", "if False:", 1),
    # Roster (E-14, D-05)
    ("M84", "An absent person is unavailable", "roster.py",
     "return person_id in self.people and person_id not in self._away", "return person_id in self.people", 1),
    ("M85", "An unavailable holder hands the mandate to the deputy", "roster.py",
     "if self.is_available(mandate.holder):", "if True:", 1),
    ("M86", "An unavailable deputy is not named", "roster.py",
     "if mandate.deputy and self.is_available(mandate.deputy):", "if mandate.deputy:", 1),
    ("M87", "A lane opens only with receiving Duty Lead cover", "roster.py",
     'if mandate and mandate.kind == "DUTY_LEAD" and mandate.holder and mandate.deputy:', "if mandate:", 1),
    ("M88", "Critical mandates need a deputy", "roster.py",
     "if critical and not deputy:", "if False:", 1),
    ("M89", "Holder and deputy are two people", "roster.py",
     "if primary and primary == deputy:", "if False:", 1),
    ("M90", "Limit mandates carry a limit", "roster.py",
     "if kind in LIMIT_KINDS and not limit:", "if False:", 1),
    ("M91", "A past review date is flagged", "roster.py",
     "elif review_day < today:", "elif False:", 1),
    ("M92", "Incompatible mandates never sit with one person", "roster.py",
     'if pair["a"] in held[person] and pair["b"] in held[person]:', "if False:", 1),
    # Review findings WD05 (GR-01 to GR-07), added for Ed1.0
    ("M93", "Interim custody passes to Branch Operations when both leads are away", "roster.py",
     ',\n                            ("BRANCH_OPERATIONS", f"branch:{branch_of(desk)}")', "", 1),
    ("M94", "Without receiving cover the sender keeps custody", "work.py",
     "                if custodian is None:", "                if False:", 1),
    ("M95", "Absence cover never assigns nobody", "work.py",
     "    if interim is None:", "    if False:", 1),
    ("M96", "An event must name this shipment or its booking", "shipments.py",
     "if named_shipment is None and named_booking is None:", "if False:", 1),
    ("M97", "Billing reads the event's own shipment", "billing.py",
     "if shipment is not self.shipments.get(event.shipment_id) or missing_prerequisites(event, shipment):",
     "if missing_prerequisites(event, shipment):", 1),
    ("M98", "Charges must sit inside the accepted quote", "billing.py",
     "if any((c.code, c.amount) not in self.scope[event.id] for c in event.charges):", "if False:", 1),
    ("M99", "A missing accrual is a mismatch", "billing.py",
     "if not line or abs(", "if line and abs(", 1),
    ("M100", "Release checks the event's own shipment", "billing.py",
     "        if shipment is not own:", "        if False:", 1),
    ("M101", "Release rechecks the event's evidence", "billing.py",
     "        if missing_prerequisites(event, own):", "        if False:", 1),
    ("M102", "The customer fact comes from the record, not the drafter", "notices.py",
     "verified_fact = record_fact(shipment)", "verified_fact = last_verified", 1),
    ("M103", "An amount of money makes a draft commercial", "notices.py",
     'if commercial or MONEY.search(f"{last_verified} {underway}"):', "if commercial:", 1),
    ("M104", "An escalation never names the refused actor", "authority.py",
     "    if lead and lead != actor:", "    if lead:", 1),
    ("M105", "A customs specialist who operated the file is referred to the broker", "authority.py",
     '            other = roster.mandate_deputy(actor, "TRADE_RELEASE", "entries:HOU")', "            pass", 1),
    ("M106", "A large credit note waits for the named controller", "authority.py",
     "return (controllers[0], False) if controllers else (None, False)", "return (None, False)", 1),
    ("M107", "A receipt notice states the order's own state", "notices.py",
     "if last_verified != verified_fact:", "if False:", 1),
    ("M108", "Yes or true marks a critical mandate", "roster.py",
     'in ("yes", "true")', '== "yes"', 1),
]


def apply(tree: Path, file: str, old: str, new: str, nth: int) -> None:
    path = tree / "src" / "who_decides" / file
    text = path.read_text(encoding="utf-8")
    start = -1
    for _ in range(nth):
        start = text.find(old, start + 1)
        if start < 0:
            raise SystemExit(f"{file}: occurrence {nth} of {old!r} not found")
    path.write_text(text[:start] + new + text[start + len(old):], encoding="utf-8")


def run_suite(tree: Path) -> tuple[bool, str]:
    result = subprocess.run([sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests", "-t", ".", "-f"],
                            cwd=tree, capture_output=True, text=True, timeout=600)
    first = next((line.split(":", 1)[1].strip().split(" (")[0] for line in result.stderr.splitlines()
                  if line.startswith(("FAIL:", "ERROR:"))), "")
    return result.returncode != 0, first


def scratch_copy(folder: Path) -> Path:
    tree = folder / "impl"
    for name in COPY:
        shutil.copytree(ROOT / name, tree / name, ignore=shutil.ignore_patterns("__pycache__"))
    return tree


def run_one(mutant: tuple) -> tuple:
    ident, rule, file, old, new, nth = mutant
    with tempfile.TemporaryDirectory() as folder:
        tree = scratch_copy(Path(folder))
        apply(tree, file, old, new, nth)
        killed, first = run_suite(tree)
    return ident, rule, file, killed, first


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--write", action="store_true", help="rewrite RULE_MUTANTS.md")
    parser.add_argument("--only", nargs="*", help="mutant ids to run")
    parser.add_argument("--jobs", type=int, default=2)
    args = parser.parse_args(argv)
    chosen = [m for m in MUTANTS if not args.only or m[0] in args.only]
    with tempfile.TemporaryDirectory() as folder:
        killed, _ = run_suite(scratch_copy(Path(folder)))
    if killed:
        print("the unmutated suite fails; fix it first")
        return 2
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as pool:
        results = list(pool.map(run_one, chosen))
    survivors = [r for r in results if not r[3]]
    for ident, rule, file, was_killed, first in results:
        print(f"{ident} {'killed  ' if was_killed else 'SURVIVED'} {file:13} {rule}  <- {first}")
    print(f"{len(results) - len(survivors)} of {len(results)} mutants killed")
    if args.write and not args.only:
        write_report(results)
    return 1 if survivors else 0


def write_report(results: list) -> None:
    by_id = {m[0]: m for m in MUTANTS}
    lines = [
        "# Rule mutants",
        "",
        f"Run on {dt.date.today().isoformat()} with Python {sys.version.split()[0]}. "
        f"Command: `python tools/rule_mutants.py --write`.",
        "",
        "Each mutant breaks one business rule in a scratch copy of `src/` and runs the whole suite. "
        "A mutant is killed when at least one test fails. A surviving mutant would mean a rule that no test "
        "pins down; the build treats it as a failure.",
        "",
        f"**Result: {sum(1 for r in results if r[3])} of {len(results)} mutants killed.**",
        "",
        "| ID | Rule the mutant breaks | File | Change | Result | First failing test |",
        "|---|---|---|---|---|---|",
    ]
    for ident, rule, file, was_killed, first in results:
        _, _, _, old, new, nth = by_id[ident]
        change = f"`{_cell(old)}` to `{_cell(new)}`" + (f" (occurrence {nth})" if nth > 1 else "")
        lines.append(f"| {ident} | {rule} | {file} | {change} | {'killed' if was_killed else 'SURVIVED'} | "
                     f"{_cell(first)} |")
    (ROOT / "RULE_MUTANTS.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def _cell(text: str) -> str:
    text = " ".join(text.split())
    return (text[:70] + "...") if len(text) > 73 else text.replace("|", "\\|")


if __name__ == "__main__":
    sys.exit(main())
