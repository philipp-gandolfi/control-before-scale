"""Decision rights: who may decide next, and who gets the decision instead.

Each rule answers one action with a Ruling. A ruling that refuses names the
person the decision goes to, so a refusal is never a dead end. Rows of
canon/decision_rights.json carry the same rules in words for the matrix.
"""

from __future__ import annotations

from dataclasses import dataclass

from .roster import Roster, branch_of

LEAD_KINDS = ("DUTY_LEAD", "DESK_LEAD", "BRANCH_OPERATIONS")


@dataclass(frozen=True)
class Ruling:
    allowed: bool
    reason: str
    escalate_to: tuple = ()

    @property
    def outcome(self) -> str:
        if self.allowed:
            return "ALLOWED"
        return "ESCALATED" if self.escalate_to else "DENIED"


def _allow(reason: str) -> Ruling:
    return Ruling(True, reason)


def _deny(reason: str, *escalate: str | None) -> Ruling:
    return Ruling(False, reason, tuple(e for e in escalate if e))


def _desk_lead(roster: Roster, desk: str) -> str | None:
    return roster.holder_or_deputy("DESK_LEAD", f"desk:{desk}")


def _above(roster: Roster, actor: str, desk: str) -> str | None:
    """The next level up from the actor on a desk: the Desk Lead, else Branch Operations. Never the actor."""
    lead = _desk_lead(roster, desk)
    if lead and lead != actor:
        return lead
    branch = roster.holder_or_deputy("BRANCH_OPERATIONS", f"branch:{branch_of(desk)}")
    return branch if branch != actor else None


def _is_lead(roster: Roster, actor: str, desk: str) -> bool:
    return actor == roster.duty_lead(desk) or roster.holds(actor, "DESK_LEAD", f"desk:{desk}")


def _issue_firm_quote(roster, actor, quote, **_):
    if not roster.holds(actor, "PRICING_APPROVER"):
        return _deny("only a Pricing Approver issues a firm quote",
                     roster.holder_or_deputy("PRICING_APPROVER", "region:HOU"))
    if quote.kind != "firm":
        return _deny("a budgetary estimate cannot be issued as a firm quote")
    if quote.missing_charges:
        return _deny("required charges missing: " + ", ".join(quote.missing_charges))
    if quote.price_exception and quote.author == actor:
        return _deny("the author cannot approve the exception on the same quote",
                     roster.mandate_deputy(actor, "PRICING_APPROVER", "region:HOU"))
    if not (quote.calculation_ref and quote.read_back):
        return _deny("the issued version and calculation must be filed and read back")
    return _allow("independent approver issued the filed version")


def _commit_commercial_terms(roster, actor, customer, amount_usd, spot=False, **_):
    kind, scope = ("COMMERCIAL_DUTY_OWNER", "spot:HOU") if spot else ("ACCOUNT_OWNER", f"customer:{customer}")
    if not roster.holds(actor, kind, scope):
        return _deny("no commercial mandate for this customer", roster.holder_or_deputy(kind, scope))
    limit = roster.limit(actor, (kind,), scope)
    if amount_usd > limit:
        return _deny("above the commercial delegation",
                     roster.holder_or_deputy("PRICING_APPROVER", "region:HOU"))
    return _allow("inside the commercial delegation")


def _record_receipt(roster, actor, desk, **_):
    if roster.holds(actor, "ORDER_INTAKE", f"desk:{desk}") or actor == roster.duty_lead(desk):
        return _allow("intake on the desk")
    return _deny("not an intake assignee on this desk", roster.duty_lead(desk))


def _accept_order(roster, actor, order, quote, local_day, desk, **_):
    if not roster.holds(actor, "ORDER_ACCEPTANCE", f"desk:{desk}"):
        return _deny("only the Order Acceptance Holder accepts",
                     roster.holder_or_deputy("ORDER_ACCEPTANCE", f"desk:{desk}"))
    if order.open_conflicts:
        return _deny("open conflict on " + ", ".join(sorted(c.field for c in order.open_conflicts)))
    if quote is None or quote.status != "issued":
        return _deny("no issued quote version to accept against")
    if (order.fields.get("quote_id"), order.fields.get("quote_version")) != (quote.quote_id, quote.version):
        return _deny("the order cites another quote version")
    if local_day > quote.valid_through:
        return _deny("the quote expired before acceptance",
                     roster.holder_or_deputy("PRICING_APPROVER", "region:HOU"))
    differing = [f for f in ("incoterm", "named_place", "equipment") if order.fields.get(f) != getattr(quote, f)]
    if differing:
        return _deny("scope differs from the quote: " + ", ".join(differing),
                     roster.holder_or_deputy("PRICING_APPROVER", "region:HOU"))
    return _allow("accepted against the exact issued version")


def _open_shipment(roster, actor, order, desk, **_):
    if not roster.holds(actor, "ORDER_ACCEPTANCE", f"desk:{desk}"):
        return _deny("only the accepting desk opens the shipment")
    if order.acceptance is None:
        return _deny("the order is not accepted")
    return _allow("opened from the accepted order")


def _confirm_booking(roster, actor, shipment, confirmation, **_):
    if actor != shipment.owner:
        return _deny("only the Shipment Owner confirms the booking", shipment.owner)
    if not shipment.order_accepted:
        return _deny("the order is not accepted")
    if confirmation.get("shipment") != shipment.id or confirmation.get("leg") not in shipment.legs:
        return _deny("the confirmation is for another job or leg")
    return _allow("carrier confirmation on the right job and leg")


def _approve_recovery_spend(roster, actor, shipment, amount_usd, customer_pays, **_):
    desk = shipment.desk
    if actor == shipment.owner:
        limit = roster.limit(actor, ("SHIPMENT_OWNER",) + LEAD_KINDS)
    elif _is_lead(roster, actor, desk):
        limit = roster.limit(actor, LEAD_KINDS)
    else:
        return _deny("only the Shipment Owner or a desk lead approves recovery spend", shipment.owner)
    if customer_pays:
        account_owner = roster.holder_or_deputy("ACCOUNT_OWNER", f"customer:{shipment.customer}")
        lead = _above(roster, actor, desk) if amount_usd > (limit or 0) else None
        return _deny("a charge to the customer is a commercial decision", account_owner, lead)
    if amount_usd > (limit or 0):
        return _deny("above the holder's own limit", _above(roster, actor, desk))
    return _allow("inside the holder's own limit")


def _verify_partner_evidence(roster, actor, desk, **_):
    scope = f"desk:{desk}"
    if roster.holds(actor, "INLAND_EVIDENCE", scope) or roster.holds(actor, "SHIPMENT_OWNER", scope):
        return _allow("evidence checker on the desk")
    return _deny("not an evidence checker on this desk", roster.duty_lead(desk))


def _publish_operational_update(roster, actor, shipment, **_):
    if actor != shipment.owner:
        return _deny("only the current Shipment Owner speaks for the shipment", shipment.owner)
    return _allow("the shipment's one operational voice")


def _accept_handover(roster, actor, handover, **_):
    duty = roster.duty_lead(handover.to_desk)
    if not roster.is_available(actor):
        return _deny("the receiver is unavailable", duty)
    if handover.to_person and actor not in (handover.to_person, duty):
        return _deny("the handover is addressed to another person", duty)
    if actor != duty and not roster.qualified_owner(actor, handover.to_desk):
        return _deny("not qualified to own shipments on the receiving desk", duty)
    return _allow("qualified receiver inside the window")


def _assign_work(roster, actor, desk, assignee, **_):
    if not _is_lead(roster, actor, desk):
        return _deny("only the rostered Duty Lead or the Desk Lead assigns", roster.duty_lead(desk))
    if not roster.is_available(assignee):
        return _deny("the assignee is unavailable")
    if not roster.qualified_owner(assignee, desk):
        return _deny("the assignee is not qualified on the desk")
    return _allow("qualified and available assignee")


def _mark_unavailable(roster, actor, desk, **_):
    if _is_lead(roster, actor, desk):
        return _allow("the desk's lead records the absence")
    return _deny("only the Duty Lead or Desk Lead records an absence", roster.duty_lead(desk))


def _regulated_decision(roster, actor, shipment, **_):
    if not roster.holds(actor, "TRADE_RELEASE"):
        return _deny("a regulated release or hold stays with the authorized customs route",
                     roster.holder_or_deputy("TRADE_RELEASE", "entries:HOU"))
    if actor in shipment.operators():
        other = roster.holder_or_deputy("TRADE_RELEASE", "entries:HOU")
        if other == actor:
            other = roster.mandate_deputy(actor, "TRADE_RELEASE", "entries:HOU")
        return _deny("the operator of the file cannot record its regulated release", other)
    return _allow("authorized customs route")


def _release_pod(roster, actor, shipment, **_):
    if actor != shipment.owner:
        return _deny("only the Shipment Owner releases the POD", shipment.owner)
    if shipment.pod_state != "VERIFIED":
        return _deny("the POD is not verified")
    return _allow("verified POD")


def _mark_billing_ready(roster, actor, **_):
    if roster.holds(actor, "BILLING_PREPARER"):
        return _allow("billing preparer")
    return _deny("only the billing preparer marks an event ready",
                  roster.holder_or_deputy("BILLING_PREPARER", "branch:HOU"))


def _finance_gate(roster, actor, shipment):
    if not roster.holds(actor, "FINANCE_RELEASE"):
        return _deny("only a Finance Approver releases",
                     roster.holder_or_deputy("FINANCE_RELEASE", "branch:HOU"))
    if actor in shipment.operators():
        other = roster.holder_or_deputy("FINANCE_RELEASE", "branch:HOU")
        if other == actor:
            other = roster.mandate_deputy(actor, "FINANCE_RELEASE", "branch:HOU")
        return _deny("the operator of the file cannot release its invoice", other)
    return None


def _release_invoice(roster, actor, shipment, event, recipient, billing_contacts, **_):
    refused = _finance_gate(roster, actor, shipment)
    if refused:
        return refused
    if event.state != "READY":
        return _deny("the invoice event is not billing-ready")
    if recipient not in billing_contacts:
        return _deny("the recipient is not the authorized billing contact")
    return _allow("Finance release of a billing-ready event")


def _controller(roster) -> tuple:
    """The freight controller, by job profile, who takes decisions above Finance limits, and whether present."""
    controllers = [p.id for p in roster.people.values() if p.profile.startswith("Freight Controller")]
    present = [p for p in controllers if roster.is_available(p)]
    if present:
        return present[0], True
    return (controllers[0], False) if controllers else (None, False)


def _issue_credit_note(roster, actor, shipment, amount_usd, **_):
    refused = _finance_gate(roster, actor, shipment)
    if refused:
        return refused
    if amount_usd > (roster.limit(actor, ("FINANCE_RELEASE",)) or 0):
        controller, present = _controller(roster)
        if present:
            return _deny("above the credit note limit", controller)
        return _deny("above the credit note limit; the credit note waits for the Freight Controller", controller)
    return _allow("inside the credit note limit")


_RULES = {
    "ISSUE_FIRM_QUOTE": _issue_firm_quote,
    "COMMIT_COMMERCIAL_TERMS": _commit_commercial_terms,
    "RECORD_RECEIPT": _record_receipt,
    "ACCEPT_ORDER": _accept_order,
    "OPEN_SHIPMENT": _open_shipment,
    "CONFIRM_BOOKING": _confirm_booking,
    "APPROVE_RECOVERY_SPEND": _approve_recovery_spend,
    "VERIFY_PARTNER_EVIDENCE": _verify_partner_evidence,
    "PUBLISH_OPERATIONAL_UPDATE": _publish_operational_update,
    "ACCEPT_HANDOVER": _accept_handover,
    "ASSIGN_WORK": _assign_work,
    "MARK_UNAVAILABLE": _mark_unavailable,
    "RECORD_REGULATED_RELEASE": _regulated_decision,
    "RECORD_REGULATED_HOLD": _regulated_decision,
    "RELEASE_POD": _release_pod,
    "MARK_BILLING_READY": _mark_billing_ready,
    "RELEASE_INVOICE": _release_invoice,
    "ISSUE_CREDIT_NOTE": _issue_credit_note,
}

ACTIONS = tuple(sorted(_RULES))


def check(roster: Roster, actor: str, action: str, **context) -> Ruling:
    """Rule on one action by one person. Unknown actions raise ValueError."""
    try:
        rule = _RULES[action]
    except KeyError:
        raise ValueError(f"unknown action {action!r}") from None
    return rule(roster, actor, **context)
