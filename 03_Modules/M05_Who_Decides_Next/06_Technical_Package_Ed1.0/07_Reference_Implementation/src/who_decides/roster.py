"""People, mandates and the roster check.

A mandate is a written assignment: scope, powers, deputy, review date. A deputy
acts under the deputy's own mandate and limit, never under the primary's.
``check_rows`` is the roster check that the Office Script repeats in Excel.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime

from . import canon

# Mandate kinds that must carry a numeric limit in the local annex.
LIMIT_KINDS = frozenset({
    "ACCOUNT_OWNER", "COMMERCIAL_DUTY_OWNER", "PRICING_APPROVER", "SHIPMENT_OWNER",
    "DUTY_LEAD", "DESK_LEAD", "FINANCE_RELEASE", "BRANCH_OPERATIONS",
})


@dataclass(frozen=True)
class Person:
    id: str
    name: str
    desk: str
    profile: str
    level: str


@dataclass(frozen=True)
class Mandate:
    id: str
    kind: str
    scope: str
    holder: str
    deputy: str | None
    limit_usd: int | None
    review: date
    window: str
    critical: bool


class Roster:
    """Who holds which mandate, who deputizes, and who is available now."""

    def __init__(self, people, mandates, incompatible, lane):
        self.people = {p.id: p for p in people}
        self.mandates = list(mandates)
        self.incompatible = list(incompatible)
        self.lane = dict(lane)
        self._away: dict[str, datetime] = {}

    @classmethod
    def from_canon(cls) -> "Roster":
        """Build the MODEL roster from canon/people.json and canon/roster.json."""
        people = [Person(**p) for p in canon.load("people")["people"]]
        data = canon.load("roster")
        mandates = [
            Mandate(
                id=m["id"], kind=m["kind"], scope=m["scope"], holder=m["holder"],
                deputy=m["deputy"], limit_usd=m["limit_usd"],
                review=date.fromisoformat(m["review"]), window=m["window"],
                critical=m["critical"],
            )
            for m in data["mandates"]
        ]
        return cls(people, mandates, data["incompatible"], data["lane"])

    def person(self, person_id: str) -> Person:
        """Return a known person; unknown ids raise KeyError."""
        return self.people[person_id]

    def is_available(self, person_id: str) -> bool:
        return person_id in self.people and person_id not in self._away

    def mark_unavailable(self, person_id: str, since: datetime) -> None:
        self.person(person_id)
        self._away[person_id] = since

    def mark_available(self, person_id: str) -> None:
        self._away.pop(person_id, None)

    def mandates_of(self, person_id: str, kind: str | None = None,
                    scope: str | None = None) -> list[Mandate]:
        """Mandates the person holds as primary, optionally filtered."""
        return [
            m for m in self.mandates
            if m.holder == person_id
            and (kind is None or m.kind == kind)
            and (scope is None or m.scope == scope)
        ]

    def holds(self, person_id: str, kind: str, scope: str | None = None) -> bool:
        return bool(self.mandates_of(person_id, kind, scope))

    def limit(self, person_id: str, kinds, scope: str | None = None) -> int | None:
        """The person's own highest limit across the given mandate kinds."""
        limits = [
            m.limit_usd for kind in kinds for m in self.mandates_of(person_id, kind, scope)
            if m.limit_usd is not None
        ]
        return max(limits) if limits else None

    def mandate_deputy(self, person_id: str, kind: str, scope: str) -> str | None:
        """The named deputy on the person's own mandate of a kind and scope."""
        found = self.mandates_of(person_id, kind, scope)
        return found[0].deputy if found else None

    def holder_or_deputy(self, kind: str, scope: str) -> str | None:
        """The available primary for a mandate, else its available deputy."""
        for mandate in self.mandates:
            if mandate.kind == kind and mandate.scope == scope:
                if self.is_available(mandate.holder):
                    return mandate.holder
                if mandate.deputy and self.is_available(mandate.deputy):
                    return mandate.deputy
        return None

    def duty_lead(self, desk: str) -> str | None:
        """The rostered Duty Lead of a desk, or the deputy while the lead is away."""
        return self.holder_or_deputy("DUTY_LEAD", f"desk:{desk}")

    def interim_custodian(self, desk: str) -> str | None:
        """Who holds a desk's work when its owner cannot: never nobody while anyone is there.

        The chain is the Duty Lead, the Desk Lead, Branch Operations and the
        lane's named fallback, each with its deputy. None only when every one of
        them is away; the caller then leaves custody where it is and escalates.
        """
        for kind, scope in (("DUTY_LEAD", f"desk:{desk}"), ("DESK_LEAD", f"desk:{desk}"),
                            ("BRANCH_OPERATIONS", f"branch:{branch_of(desk)}")):
            person = self.holder_or_deputy(kind, scope)
            if person:
                return person
        fallback = self.lane.get("fallback") if self.lane.get("receiving_desk") == desk else None
        return fallback if fallback and self.is_available(fallback) else None

    def qualified_owner(self, person_id: str, desk: str) -> bool:
        """May this person hold the Shipment Owner mandate on the desk?"""
        return self.holds(person_id, "SHIPMENT_OWNER", f"desk:{desk}")

    def operating_kinds(self, person_id: str) -> set[str]:
        """Every kind the person holds as primary or deputy, for the roster check."""
        kinds = {m.kind for m in self.mandates if m.holder == person_id}
        kinds.update(m.kind for m in self.mandates if m.deputy == person_id)
        return kinds


def branch_of(desk: str) -> str:
    """HOU-01 belongs to branch HOU."""
    return desk.split("-")[0]


def lane_can_open(roster: Roster) -> tuple[bool, str]:
    """A lane opens only with receiving Duty Lead cover or a named fallback."""
    lane = roster.lane
    mandate_id = lane.get("receiving_duty_lead_mandate")
    mandate = next((m for m in roster.mandates if m.id == mandate_id), None)
    if mandate and mandate.kind == "DUTY_LEAD" and mandate.holder and mandate.deputy:
        return True, f"receiving Duty Lead {mandate.holder}, deputy {mandate.deputy}"
    if lane.get("fallback"):
        return True, f"named fallback {lane['fallback']}"
    return False, "no receiving Duty Lead cover and no named fallback"


def _iso_day(text: str) -> date | None:
    """A calendar date written exactly as YYYY-MM-DD, or None."""
    if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", text):
        return None
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


def check_rows(rows: list[dict], today: date, incompatible: list[dict]) -> list[dict]:
    """Check roster rows as a branch would type them into the blank roster.

    Each row has: mandate, scope, primary, deputy, limit, review, critical.
    Returns findings with the row number (1-based), a code and a message.
    The Office Script office_scripts/check_roster.ts applies the same rules.
    """
    findings: list[dict] = []

    def add(row_no: int, code: str, message: str) -> None:
        findings.append({"row": row_no, "code": code, "message": message})

    held: dict[str, set[str]] = {}
    desks_with_owner: set[str] = set()
    desks_with_duty: set[str] = set()
    for number, row in enumerate(rows, start=1):
        kind = row.get("mandate", "").strip()
        scope = row.get("scope", "").strip()
        primary = row.get("primary", "").strip()
        deputy = row.get("deputy", "").strip()
        limit = row.get("limit", "").strip()
        review = row.get("review", "").strip()
        critical = row.get("critical", "").strip().lower() in ("yes", "true")
        if not primary:
            add(number, "PRIMARY_MISSING", f"{kind} {scope}: name the primary")
        if critical and not deputy:
            add(number, "DEPUTY_MISSING", f"{kind} {scope}: a critical mandate needs a deputy")
        if primary and primary == deputy:
            add(number, "SAME_PERSON", f"{kind} {scope}: primary and deputy must differ")
        if kind in LIMIT_KINDS and not limit:
            add(number, "LIMIT_MISSING", f"{kind} {scope}: enter the numeric limit")
        if limit and not re.fullmatch(r"[0-9]+", limit.replace(",", "")):
            add(number, "LIMIT_INVALID", f"{kind} {scope}: limit must be a whole number of dollars")
        if not review:
            add(number, "REVIEW_MISSING", f"{kind} {scope}: enter a review date")
        else:
            review_day = _iso_day(review)
            if review_day is None:
                add(number, "REVIEW_INVALID", f"{kind} {scope}: review date must be YYYY-MM-DD")
            elif review_day < today:
                add(number, "REVIEW_PAST", f"{kind} {scope}: review date has passed")
        for person in (primary, deputy):
            if person:
                held.setdefault(person, set()).add(kind)
        if kind == "SHIPMENT_OWNER":
            desks_with_owner.add(scope)
        if kind == "DUTY_LEAD" and primary and deputy:
            desks_with_duty.add(scope)
    for person in sorted(held):
        for pair in incompatible:
            if pair["a"] in held[person] and pair["b"] in held[person]:
                add(0, "INCOMPATIBLE",
                    f"{person} holds {pair['a']} and {pair['b']}: {pair['why']}")
    for desk in sorted(desks_with_owner - desks_with_duty):
        add(0, "NO_DUTY_COVER", f"{desk}: no Duty Lead with a deputy")
    return findings
