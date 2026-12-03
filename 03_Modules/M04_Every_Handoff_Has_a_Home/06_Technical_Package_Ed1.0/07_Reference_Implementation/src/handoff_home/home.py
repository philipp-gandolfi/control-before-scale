"""Shared ingestion boundary and rules for Every Handoff Has a Home (MODEL reference).

PROPOSAL, not a CargoWise mapping. CargoWise remains the proposed system of
record. This module calls no network, writes nothing to CargoWise and sends
no message. Every operation runs in one SQLite transaction: a fact and the
outbox row that announces it are committed together or not at all.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from sqlite3 import Connection
from typing import Any, Callable

from .canon import Canon
from .identity import (
    OrderKey,
    amendment_id,
    canonical_json,
    customer_receipt_id,
    evidence_id,
    notice_token,
    observation_id,
    payload_hash,
    transport_receipt_id,
    work_id,
)
from .normalize import NormalizationError, Observation, normalize_observation, normalize_order, parity_hash
from .store import Store
from .timefmt import iso_z, parse_iso

_KEY_WHERE = "org_id = ? AND namespace = ? AND customer_order_id = ?"
_PREBOOKING_RECEIPT = (
    "NOT EXISTS (SELECT 1 FROM bookings b WHERE b.org_id = r.org_id AND b.namespace = r.namespace"
    " AND b.customer_order_id = r.customer_order_id AND b.confirmed_at <= r.saved_at)"
)
_ELIGIBLE_RECEIPT = f"SELECT r.* FROM customer_receipts r WHERE {_KEY_WHERE} AND {_PREBOOKING_RECEIPT}"


@dataclass(frozen=True)
class IntakeResult:
    disposition: str
    receipt_id: str
    order: OrderKey | None
    reason: str | None = None
    work_id: str | None = None


@dataclass(frozen=True)
class ReadbackResult:
    authorized: bool
    receipt_id: str | None
    reason: str | None = None
    work_id: str | None = None


@dataclass(frozen=True)
class IngestResult:
    disposition: str
    observation_id: str
    evidence_id: str | None
    reason: str | None = None
    work_id: str | None = None
    promoted: tuple[str, ...] = ()


class HandoffHome:
    """One home per handoff, keyed apart: transport, order, readback, evidence, outbox."""

    def __init__(
        self,
        path: str | Path = ":memory:",
        canon: Canon | None = None,
        feed_failure_threshold: int | None = None,
    ) -> None:
        self.canon = canon or Canon()
        self.store = Store(path)
        configured = feed_failure_threshold or self.canon.parameter("feed_failure_threshold")
        self.feed_failure_threshold = int(configured)

    def close(self) -> None:
        self.store.close()

    # work items -----------------------------------------------------------
    def _role(self, role: str, leg_id: str | None) -> str:
        if role != "leg_desk":
            return role
        return self.canon.desk_for_leg(leg_id) if leg_id in self.canon.legs else "integration_lead_deputy"

    def _open_work(self, cur: Connection, kind: str, dedupe_key: str, key: OrderKey | None,
                   detail: str, at: datetime, leg_id: str | None = None) -> str:
        found = cur.execute("SELECT work_id FROM work_items WHERE dedupe_key = ?", (dedupe_key,)).fetchone()
        if found:
            return found["work_id"]
        spec = self.canon.work_kind(kind)
        wid = work_id(dedupe_key)
        parts = key.parts() if key else (None, None, None)
        cur.execute(
            "INSERT INTO work_items (work_id, dedupe_key, kind, owner_role, deputy_role, org_id, namespace,"
            " customer_order_id, detail, opened_at, status) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'open')",
            (wid, dedupe_key, kind, self._role(spec["owner"], leg_id), self._role(spec["deputy"], leg_id),
             *parts, detail, iso_z(at)),
        )
        return wid

    @staticmethod
    def _close_work(cur: Connection, dedupe_key: str, at: datetime, resolution: str) -> None:
        cur.execute(
            "UPDATE work_items SET status = 'closed', closed_at = ?, resolution = ?"
            " WHERE dedupe_key = ? AND status = 'open'",
            (iso_z(at), resolution, dedupe_key),
        )

    # customer intake --------------------------------------------------------
    def submit_order(self, envelope: dict[str, Any], payload: dict[str, Any]) -> IntakeResult:
        """Record one customer message. Transport identity is (verified org, channel, message ID)."""
        org = envelope["verified_org"]
        channel = envelope["channel"]
        tmid = envelope["transport_message_id"]
        received_at = parse_iso(envelope["received_at"])
        rid = transport_receipt_id(org, channel, tmid)
        phash = payload_hash(payload)
        with self.store.tx() as cur:
            prior = cur.execute("SELECT * FROM transport_receipts WHERE receipt_id = ?", (rid,)).fetchone()
            if prior is not None and prior["disposition"] != "held":
                prior_key = OrderKey(prior["order_org_id"], prior["order_namespace"], prior["order_customer_id"])
                if prior["payload_hash"] == phash:
                    return IntakeResult("duplicate", rid, prior_key)
                wid = self._open_work(cur, "TRANSPORT_ID_REUSED", f"TRANSPORT_ID_REUSED:{rid}:{phash}", prior_key,
                                      f"{channel} message {tmid} reused with different content", received_at)
                return IntakeResult("held", rid, prior_key, "TRANSPORT_ID_REUSED", wid)

            disposition, reason, key, submission, wid = self._evaluate_order(cur, envelope, payload, rid, received_at)
            self.store.checkpoint("intake.before_receipt")
            order_parts = key.parts() if key else (None, None, None)
            values = (phash, iso_z(received_at), disposition, reason, *order_parts, submission)
            if prior is None:
                cur.execute(
                    "INSERT INTO transport_receipts (payload_hash, received_at, disposition, reason, order_org_id,"
                    " order_namespace, order_customer_id, submission_json, receipt_id, org_id, intake_context,"
                    " transport_message_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (*values, rid, org, channel, tmid),
                )
            else:
                cur.execute(
                    "UPDATE transport_receipts SET payload_hash = ?, received_at = ?, disposition = ?, reason = ?,"
                    " order_org_id = ?, order_namespace = ?, order_customer_id = ?, submission_json = ?"
                    " WHERE receipt_id = ?",
                    (*values, rid),
                )
                if disposition != "held":
                    self._close_work(cur, f"{prior['reason']}:{rid}", received_at, "resubmitted and accepted")
        return IntakeResult(disposition, rid, key, reason, wid)

    def _hold(self, cur: Connection, reason: str, rid: str, detail: str, at: datetime):
        return "held", reason, None, None, self._open_work(cur, reason, f"{reason}:{rid}", None, detail, at)

    def _evaluate_order(self, cur: Connection, envelope: dict[str, Any], payload: dict[str, Any], rid: str,
                        received_at: datetime):
        org, channel = envelope["verified_org"], envelope["channel"]
        if not self.canon.customer_channel_allowed(org, channel):
            return self._hold(cur, "CHANNEL_NOT_SUPPORTED", rid, f"{org} has no registered {channel} intake", received_at)
        try:
            sub = normalize_order(envelope, payload, self.canon)
        except NormalizationError as exc:
            return self._hold(cur, "NORMALIZATION_FAILED", rid, str(exc), received_at)
        if sub.claimed_org and sub.claimed_org != org:
            return self._hold(cur, "ORG_MISMATCH", rid, f"payload names {sub.claimed_org}, channel verified {org}",
                              received_at)
        extraction = sub.extraction or {}
        if channel == "email" and not (extraction.get("authorized") is True
                                       and self.canon.extractor_authorized(str(extraction.get("extractor")))):
            return self._hold(cur, "EXTRACTION_NOT_AUTHORIZED", rid, "email intake needs an authorized extraction",
                              received_at)

        key = sub.key()
        record = canonical_json({
            "channel": sub.channel,
            "verified_org": sub.verified_org,
            "transport_message_id": sub.transport_message_id,
            "received_at": iso_z(sub.received_at),
            "payload_hash": sub.payload_hash,
            "facts": sub.facts,
            **({"extraction": sub.extraction} if sub.extraction else {}),
        })
        order = cur.execute(f"SELECT * FROM orders WHERE {_KEY_WHERE}", key.parts()).fetchone()
        if order is None:
            cur.execute(
                "INSERT INTO orders (org_id, namespace, customer_order_id, facts_json, facts_hash, created_at)"
                " VALUES (?, ?, ?, ?, ?, ?)",
                (*key.parts(), canonical_json(sub.facts), sub.facts_hash, iso_z(received_at)),
            )
            return "created", None, key, record, None
        if order["facts_hash"] == sub.facts_hash:
            return "copy", None, key, record, None
        aid = amendment_id(key, sub.facts_hash)
        cur.execute(
            "INSERT OR IGNORE INTO amendments (amendment_id, org_id, namespace, customer_order_id, proposed_facts,"
            " proposed_hash, proposed_at, status) VALUES (?, ?, ?, ?, ?, ?, ?, 'proposed')",
            (aid, *key.parts(), canonical_json(sub.facts), sub.facts_hash, iso_z(received_at)),
        )
        wid = self._open_work(cur, "AMENDMENT", f"AMENDMENT:{aid}", key, "different facts under the same order key",
                              received_at)
        return "amendment", None, key, record, wid

    # readback ----------------------------------------------------------------
    def record_readback(self, readback: dict[str, Any]) -> ReadbackResult:
        """A receipt is shown only after an authorized readback matched org, PO and facts."""
        key = OrderKey.from_dict(readback["order"])
        at = parse_iso(readback["at"])
        ref = readback["readback_ref"]
        with self.store.tx() as cur:
            prior = cur.execute("SELECT * FROM readbacks WHERE readback_ref = ?", (ref,)).fetchone()
            if prior is not None:
                stored = tuple(prior[name] for name in
                               ("org_id", "namespace", "customer_order_id", "reader", "view_org",
                                "entitlement", "facts_hash", "at"))
                attempted = (*key.parts(), readback["reader"], readback["view_org"],
                             readback["entitlement"], readback["facts_hash"], iso_z(at))
                if stored != attempted:
                    return ReadbackResult(False, None, "READBACK_REF_REUSED")
                if prior["authorized"] and readback.get("read_order") != key.as_dict():
                    return ReadbackResult(False, None, "ORDER_KEY_MISMATCH")
                if prior["authorized"] and self._booking_at_or_before(cur, key, iso_z(at)):
                    return ReadbackResult(False, None, "READBACK_NOT_BEFORE_BOOKING")
                receipt = cur.execute(_ELIGIBLE_RECEIPT, key.parts()).fetchone()
                granted = bool(prior["authorized"])
                return ReadbackResult(granted, receipt["receipt_id"] if granted and receipt else None, prior["reason"])

            reason = self._readback_refusal(cur, key, readback, at)
            cur.execute(
                "INSERT INTO readbacks (readback_ref, org_id, namespace, customer_order_id, reader, view_org,"
                " entitlement, facts_hash, at, authorized, reason) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (ref, *key.parts(), readback["reader"], readback["view_org"], readback["entitlement"],
                 readback["facts_hash"], iso_z(at), 0 if reason else 1, reason),
            )
            failed_key = "READBACK_FAILED:" + "/".join(key.parts())
            if reason:
                wid = self._open_work(cur, "READBACK_FAILED", failed_key, key, reason, at)
                return ReadbackResult(False, None, reason, wid)

            receipt = cur.execute(_ELIGIBLE_RECEIPT, key.parts()).fetchone()
            if receipt is not None:
                return ReadbackResult(True, receipt["receipt_id"])
            rid = customer_receipt_id(key)
            cur.execute(
                "INSERT INTO customer_receipts (org_id, namespace, customer_order_id, receipt_id, saved_at,"
                " readback_ref) VALUES (?, ?, ?, ?, ?, ?)"
                " ON CONFLICT(org_id, namespace, customer_order_id) DO UPDATE"
                " SET saved_at = excluded.saved_at, readback_ref = excluded.readback_ref",
                (*key.parts(), rid, iso_z(at), ref),
            )
            self.store.checkpoint("readback.after_receipt")
            body = {
                "receipt_id": rid,
                "purchase_order_reference": key.customer_order_id,
                "saved_at": iso_z(at),
                "readback_ref": ref,
            }
            self._publish(cur, key, "customer_receipt", "customer_receipt", "receipt", rid, at, body)
            self._publish_ready_milestones(cur, key)
            self.store.checkpoint("readback.after_outbox")
            self._close_work(cur, failed_key, at, "authorized readback")
            return ReadbackResult(True, rid)

    def _readback_refusal(self, cur: Connection, key: OrderKey, readback: dict[str, Any], at: datetime) -> str | None:
        order = cur.execute(f"SELECT * FROM orders WHERE {_KEY_WHERE}", key.parts()).fetchone()
        if order is None:
            return "ORDER_NOT_FOUND"
        if not self.canon.readback_reader_listed(readback["reader"]):
            return "READER_NOT_LISTED"
        if readback["view_org"] != key.org_id:
            return "WRONG_ORG_SCOPE"
        if not self.canon.shipping_entitlement(key.org_id, readback["entitlement"]):
            return "NOT_ENTITLED"
        if readback.get("read_order") != key.as_dict():
            return "ORDER_KEY_MISMATCH"
        if readback["facts_hash"] != order["facts_hash"]:
            return "FACTS_MISMATCH"
        first = cur.execute(
            "SELECT MIN(received_at) AS first FROM transport_receipts WHERE order_org_id = ? AND order_namespace = ?"
            " AND order_customer_id = ? AND disposition != 'held'",
            key.parts(),
        ).fetchone()["first"]
        if first is None or iso_z(at) < first:
            return "BEFORE_RECEIPT"
        if self._booking_at_or_before(cur, key, iso_z(at)):
            return "READBACK_NOT_BEFORE_BOOKING"
        return None

    @staticmethod
    def _booking_at_or_before(cur: Connection, key: OrderKey, stamp: str) -> bool:
        return cur.execute(
            f"SELECT 1 FROM bookings WHERE {_KEY_WHERE} AND confirmed_at <= ? LIMIT 1", (*key.parts(), stamp),
        ).fetchone() is not None

    # desk decisions ------------------------------------------------------------
    def accept_order(self, key: OrderKey, *, by_role: str, quote_id: str, quote_edition: int, at: str) -> dict[str, Any]:
        if not self.canon.can(by_role, "accept_order"):
            raise PermissionError(f"{by_role} may not accept orders")
        when = parse_iso(at)
        with self.store.tx() as cur:
            order = cur.execute(f"SELECT * FROM orders WHERE {_KEY_WHERE}", key.parts()).fetchone()
            if order is None:
                raise KeyError("unknown order")
            facts = json.loads(order["facts_json"])
            if (quote_id, quote_edition) != (facts["quote_id"], facts["quote_edition"]):
                raise ValueError("acceptance must name the quote edition on the order")
            cur.execute(
                "INSERT OR IGNORE INTO acceptances (org_id, namespace, customer_order_id, accepted_at, accepted_by,"
                " quote_id, quote_edition) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (*key.parts(), iso_z(when), by_role, quote_id, quote_edition),
            )
            row = cur.execute(f"SELECT * FROM acceptances WHERE {_KEY_WHERE}", key.parts()).fetchone()
            return dict(row)

    def confirm_booking(self, key: OrderKey, *, leg_id: str, partner_id: str, booking_ref: str, at: str,
                        by_role: str) -> dict[str, Any]:
        if not self.canon.can(by_role, "confirm_booking"):
            raise PermissionError(f"{by_role} may not confirm bookings")
        if leg_id not in self.canon.legs or self.canon.partner_leg(partner_id) != leg_id:
            raise ValueError(f"{partner_id} is not a {leg_id} partner")
        when = parse_iso(at)
        with self.store.tx() as cur:
            if cur.execute(f"SELECT 1 FROM orders WHERE {_KEY_WHERE}", key.parts()).fetchone() is None:
                raise KeyError("unknown order")
            existing = cur.execute("SELECT * FROM bookings WHERE booking_ref = ?", (booking_ref,)).fetchone()
            if existing is None:
                cur.execute(
                    "INSERT INTO bookings (booking_ref, org_id, namespace, customer_order_id, leg_id, partner_id,"
                    " confirmed_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (booking_ref, *key.parts(), leg_id, partner_id, iso_z(when)),
                )
                existing = cur.execute("SELECT * FROM bookings WHERE booking_ref = ?", (booking_ref,)).fetchone()
            same = (existing["org_id"], existing["namespace"], existing["customer_order_id"], existing["leg_id"],
                    existing["partner_id"]) == (*key.parts(), leg_id, partner_id)
            if not same:
                raise ValueError(f"booking {booking_ref} belongs to another assignment")
            return dict(existing)

    # partner evidence ------------------------------------------------------------
    def ingest(self, envelope: dict[str, Any], payload: dict[str, Any]) -> IngestResult:
        """Normalize, bind, validate and record one partner message. Partner input never raises."""
        source = str(envelope.get("authenticated_source"))
        path = str(envelope.get("path"))
        tmid = str(envelope.get("transport_message_id"))
        received_at = parse_iso(envelope["received_at"])
        oid = observation_id(source, path, tmid)
        phash = payload_hash(payload)
        with self.store.tx() as cur:
            prior = cur.execute("SELECT * FROM observations WHERE observation_id = ?", (oid,)).fetchone()
            if prior is not None and prior["disposition"] != "rejected":
                if prior["payload_hash"] == phash:
                    return IngestResult("duplicate", oid, prior["evidence_id"], prior["reason"])
                prior_key = OrderKey(prior["org_id"], prior["namespace"], prior["customer_order_id"]) \
                    if prior["org_id"] else None
                wid = self._open_work(cur, "TRANSPORT_ID_REUSED", f"TRANSPORT_ID_REUSED:{oid}:{phash}", prior_key,
                                      f"{path} message {tmid} from {source} reused with different content", received_at)
                return IngestResult("held", oid, prior["evidence_id"], "TRANSPORT_ID_REUSED", wid)

            record = {"oid": oid, "envelope": envelope, "payload": payload, "phash": phash, "received_at": received_at}
            try:
                obs = normalize_observation(envelope, payload, self.canon)
            except NormalizationError as exc:
                kind = "UNKNOWN_CLASSIFIER" if exc.reason == "UNKNOWN_CLASSIFIER" else "NORMALIZATION_FAILED"
                return self._reject(cur, record, None, kind, exc.reason, str(exc), None)

            booking = cur.execute("SELECT * FROM bookings WHERE booking_ref = ?", (obs.booking_ref,)).fetchone()
            if booking is None:
                return self._reject(cur, record, obs, "UNBOUND", "UNBOUND",
                                    f"no confirmed booking {obs.booking_ref}", None)
            key = OrderKey(booking["org_id"], booking["namespace"], booking["customer_order_id"])
            facts = json.loads(cur.execute(f"SELECT facts_json FROM orders WHERE {_KEY_WHERE}",
                                           key.parts()).fetchone()["facts_json"])
            refusal = self._binding_refusal(obs, booking, facts)
            if refusal:
                return self._reject(cur, record, obs, refusal[0], refusal[0], refusal[1], key, booking["leg_id"])

            occurred = iso_z(obs.occurred_at)
            eid = evidence_id(key, obs.leg_id, obs.equipment_id, obs.kind, obs.classifier, obs.place, occurred)
            existing = cur.execute("SELECT * FROM evidence WHERE evidence_id = ?", (eid,)).fetchone()
            if existing is not None:
                if existing["reason"] == "DELIVERY_UNVERIFIED" and obs.authorizer and obs.pod_id:
                    return self._upgrade_delivery(cur, record, obs, key, eid)
                self._insert_observation(cur, record, obs, "coalesced", existing["reason"], eid, key)
                return IngestResult("coalesced", oid, eid, existing["reason"])

            if obs.classifier != "ACT":
                self._insert_evidence(cur, eid, key, obs, "planned", None)
                self._insert_observation(cur, record, obs, "planned", None, eid, key)
                return IngestResult("planned", oid, eid)

            hold, detail = self._hold_reason(cur, key, obs.leg_id, obs.equipment_id, obs.kind, occurred,
                                             obs.authorizer, obs.pod_id, eid)
            self._insert_evidence(cur, eid, key, obs, "held" if hold else "verified", hold)
            self.store.checkpoint("ingest.after_evidence")
            self._insert_observation(cur, record, obs, "held" if hold else "accepted", hold, eid, key)
            if hold:
                wid = self._open_work(cur, hold, f"{hold}:{eid}", key, detail, received_at, obs.leg_id)
                return IngestResult("held", oid, eid, hold, wid)
            self._verify(cur, key, eid, received_at)
            self.store.checkpoint("ingest.after_outbox")
            promoted = self._promote(cur, key, received_at)
            return IngestResult("verified", oid, eid, promoted=promoted)

    def _upgrade_delivery(self, cur: Connection, record: dict[str, Any], obs: Observation, key: OrderKey,
                          eid: str) -> IngestResult:
        """The same delivery arrives again with the last-mile proof it lacked. Re-check it with that proof."""
        at = record["received_at"]
        cur.execute("UPDATE evidence SET authorizer = ?, pod_id = ? WHERE evidence_id = ?", (obs.authorizer, obs.pod_id, eid))
        hold, detail = self._hold_reason(cur, key, obs.leg_id, obs.equipment_id, obs.kind, iso_z(obs.occurred_at),
                                         obs.authorizer, obs.pod_id, eid)
        self._insert_observation(cur, record, obs, "held" if hold else "accepted", hold, eid, key)
        if hold:
            wid = self._reclassify(cur, key, eid, "DELIVERY_UNVERIFIED", hold, detail, at, obs.leg_id)
            return IngestResult("held", record["oid"], eid, hold, wid)
        self._verify(cur, key, eid, at)
        self._close_work(cur, f"DELIVERY_UNVERIFIED:{eid}", at, "authorized proof received")
        return IngestResult("verified", record["oid"], eid, promoted=self._promote(cur, key, at))

    def _reclassify(self, cur: Connection, key: OrderKey, eid: str, old: str, new: str, detail: str, at: datetime,
                    leg_id: str) -> str:
        if old == new:
            return work_id(f"{old}:{eid}")
        cur.execute("UPDATE evidence SET reason = ? WHERE evidence_id = ?", (new, eid))
        self._close_work(cur, f"{old}:{eid}", at, f"reclassified as {new}")
        return self._open_work(cur, new, f"{new}:{eid}", key, detail, at, leg_id)

    def _binding_refusal(self, obs: Observation, booking: Any, facts: dict[str, Any]) -> tuple[str, str] | None:
        leg = booking["leg_id"]
        if obs.claimed_source and obs.claimed_source != obs.authenticated_source:
            return "SOURCE_MISMATCH", f"payload names {obs.claimed_source}, channel authenticated {obs.authenticated_source}"
        if obs.leg_id != leg:
            return "LEG_MISMATCH", f"event says {obs.leg_id}, booking {booking['booking_ref']} assigns {leg}"
        if not self.canon.partner_path_allowed(leg, obs.path):
            return "PATH_NOT_ALLOWED", f"{obs.path} is not registered for the {leg} leg"
        if obs.authenticated_source != booking["partner_id"]:
            return "UNAUTHORIZED_SOURCE", f"{obs.authenticated_source} is not the assigned {leg} partner"
        if obs.kind not in self.canon.kinds_for_leg(leg):
            return "KIND_NOT_IN_LEG", f"{obs.kind} is not a {leg} event"
        if obs.equipment_id != facts["equipment_id"]:
            return "EQUIPMENT_MISMATCH", f"{obs.equipment_id} is not the container on the order"
        expected = self.canon.expected_place(leg, obs.kind, facts)
        if obs.place != expected:
            return "WRONG_PLACE", f"{obs.kind} reported at {obs.place}, agreed place is {expected}"
        return None

    def _reject(self, cur: Connection, record: dict[str, Any], obs: Observation | None, work_kind: str, reason: str,
                detail: str, key: OrderKey | None, leg_id: str | None = None) -> IngestResult:
        self._insert_observation(cur, record, obs, "rejected", reason, None, key)
        leg = leg_id or (obs.leg_id if obs else None)
        wid = self._open_work(cur, work_kind, f"{work_kind}:{record['oid']}", key, detail, record["received_at"], leg)
        return IngestResult("rejected", record["oid"], None, reason, wid)

    @staticmethod
    def _insert_observation(cur: Connection, record: dict[str, Any], obs: Observation | None, disposition: str,
                            reason: str | None, eid: str | None, key: OrderKey | None) -> None:
        envelope = record["envelope"]
        parts = key.parts() if key else (None, None, None)
        cur.execute(
            "INSERT INTO observations (observation_id, source, path, transport_message_id, path_ref, received_at,"
            " payload_hash, payload_json, occurred_at_raw, disposition, reason, evidence_id, org_id, namespace,"
            " customer_order_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"
            " ON CONFLICT(observation_id) DO UPDATE SET path_ref = excluded.path_ref,"
            " received_at = excluded.received_at, payload_hash = excluded.payload_hash,"
            " payload_json = excluded.payload_json, occurred_at_raw = excluded.occurred_at_raw,"
            " disposition = excluded.disposition, reason = excluded.reason, evidence_id = excluded.evidence_id,"
            " org_id = excluded.org_id, namespace = excluded.namespace, customer_order_id = excluded.customer_order_id"
            " WHERE observations.disposition = 'rejected'",
            (record["oid"], str(envelope.get("authenticated_source")), str(envelope.get("path")),
             str(envelope.get("transport_message_id")), obs.path_ref if obs else None,
             iso_z(record["received_at"]), record["phash"], canonical_json(record["payload"]),
             obs.occurred_at_raw if obs else None, disposition, reason, eid, *parts),
        )
        if obs is not None and obs.classifier == "ACT" and disposition in ("accepted", "coalesced") and reason is None:
            cur.execute(
                "UPDATE work_items SET status = 'closed', closed_at = ?, resolution = 'resubmitted and verified'"
                " WHERE status = 'open' AND dedupe_key LIKE ?",
                (iso_z(record["received_at"]), f"%:{record['oid']}"),
            )

    @staticmethod
    def _insert_evidence(cur: Connection, eid: str, key: OrderKey, obs: Observation, status: str,
                         reason: str | None) -> None:
        cur.execute(
            "INSERT INTO evidence (evidence_id, org_id, namespace, customer_order_id, booking_ref, leg_id,"
            " equipment_id, kind, place, classifier, occurred_at, source, authorizer, pod_id, status, reason,"
            " parity_hash, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (eid, *key.parts(), obs.booking_ref, obs.leg_id, obs.equipment_id, obs.kind, obs.place, obs.classifier,
             iso_z(obs.occurred_at), obs.authenticated_source, obs.authorizer, obs.pod_id, status, reason,
             parity_hash(key, obs), iso_z(obs.received_at)),
        )

    def _hold_reason(self, cur: Connection, key: OrderKey, leg: str, equipment: str, kind: str, occurred: str,
                     authorizer: str, pod_id: str, eid: str) -> tuple[str | None, str]:
        slot = cur.execute(
            f"SELECT evidence_id FROM milestones WHERE {_KEY_WHERE} AND leg_id = ? AND equipment_id = ? AND kind = ?",
            (*key.parts(), leg, equipment, kind),
        ).fetchone()
        if slot is not None and slot["evidence_id"] != eid:
            return "CONFLICTING_ACTUAL", f"{leg} {kind} already verified as {slot['evidence_id']}"
        requires = self.canon.leg_event(leg, kind).get("requires")
        if requires and (authorizer != requires["authorizer"] or (requires.get("pod_id") and not pod_id)):
            return "DELIVERY_UNVERIFIED", "delivery needs a last-mile authorizer and a proof-of-delivery ID"
        recorded = {row["kind"] for row in cur.execute(f"SELECT kind FROM releases WHERE {_KEY_WHERE}", key.parts())}
        missing = [name for name in self.canon.releases_before(leg, kind) if name not in recorded]
        if missing:
            return "RELEASE_MISSING", "missing releases: " + ", ".join(missing)
        sequence = self.canon.kinds_for_leg(leg)
        needed = sequence[: sequence.index(kind)]
        verified = {
            row["kind"]: row["occurred_at"]
            for row in cur.execute(
                f"SELECT e.kind, e.occurred_at FROM milestones m JOIN evidence e ON e.evidence_id = m.evidence_id"
                f" WHERE m.{_KEY_WHERE.replace(' AND ', ' AND m.')} AND m.leg_id = ? AND m.equipment_id = ?",
                (*key.parts(), leg, equipment),
            )
        }
        absent = [name for name in needed if name not in verified]
        if absent:
            return "OUT_OF_ORDER", "waiting for " + ", ".join(absent)
        if needed and occurred < max(verified[name] for name in needed):
            return "TIME_ORDER", f"{kind} is earlier than a verified predecessor"
        return None, ""

    def _verify(self, cur: Connection, key: OrderKey, eid: str, at: datetime) -> None:
        row = cur.execute("SELECT * FROM evidence WHERE evidence_id = ?", (eid,)).fetchone()
        cur.execute("UPDATE evidence SET status = 'verified', reason = NULL WHERE evidence_id = ?", (eid,))
        cur.execute(
            "INSERT INTO milestones (org_id, namespace, customer_order_id, leg_id, equipment_id, kind, evidence_id,"
            " verified_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (*key.parts(), row["leg_id"], row["equipment_id"], row["kind"], eid, iso_z(at)),
        )
        self._publish_ready_milestones(cur, key)
        if (row["leg_id"], row["kind"]) == ("truck", "pickup_completed"):
            self._close_work(cur, "PICKUP_OVERDUE:" + "/".join(key.parts()), at, "pickup verified")

    def _publish_ready_milestones(self, cur: Connection, key: OrderKey) -> None:
        """Keep operational evidence available while its customer notice waits for Saved."""
        receipt = cur.execute(_ELIGIBLE_RECEIPT, key.parts()).fetchone()
        if receipt is None:
            return
        rows = cur.execute(
            "SELECT e.*, m.verified_at FROM milestones m JOIN evidence e ON e.evidence_id = m.evidence_id"
            " WHERE m.org_id = ? AND m.namespace = ? AND m.customer_order_id = ?"
            " AND NOT EXISTS (SELECT 1 FROM outbox o WHERE o.publication_kind = 'milestone'"
            " AND o.evidence_ref = m.evidence_id) ORDER BY m.verified_at, m.evidence_id",
            key.parts(),
        ).fetchall()
        for row in rows:
            scope = f"milestone:{row['leg_id']}:{row['kind']}"
            subject = f"{row['leg_id']}:{row['kind']}:{row['equipment_id']}"
            body = {
                "label": self.canon.customer_label(scope),
                "leg_id": row["leg_id"],
                "kind": row["kind"],
                "place": row["place"],
                "occurred_at": row["occurred_at"],
                "evidence_id": row["evidence_id"],
            }
            ready_at = parse_iso(max(row["verified_at"], receipt["saved_at"]))
            self._publish(cur, key, scope, "milestone", subject, row["evidence_id"], ready_at, body)

    def _promote(self, cur: Connection, key: OrderKey, at: datetime) -> tuple[str, ...]:
        """Recovery by rule: a held event verifies once its predecessors or releases are on file."""
        promoted: list[str] = []
        progressed = True
        while progressed:
            progressed = False
            held = cur.execute(
                f"SELECT * FROM evidence WHERE {_KEY_WHERE} AND status = 'held'"
                " AND reason IN ('OUT_OF_ORDER', 'RELEASE_MISSING') ORDER BY occurred_at, evidence_id",
                key.parts(),
            ).fetchall()
            for row in held:
                reason, detail = self._hold_reason(cur, key, row["leg_id"], row["equipment_id"], row["kind"],
                                                   row["occurred_at"], row["authorizer"], row["pod_id"],
                                                   row["evidence_id"])
                if reason is None:
                    self._verify(cur, key, row["evidence_id"], at)
                    self._close_work(cur, f"{row['reason']}:{row['evidence_id']}", at, "promoted by rule")
                    promoted.append(row["evidence_id"])
                    progressed = True
                    break
                self._reclassify(cur, key, row["evidence_id"], row["reason"], reason, detail, at, row["leg_id"])
        return tuple(promoted)

    def record_release(self, key: OrderKey, *, kind: str, at: str, reference: str, source: str) -> tuple[str, ...]:
        if kind not in self.canon["route"]["release_kinds"]:
            raise ValueError(f"unknown release {kind}")
        when = parse_iso(at)
        with self.store.tx() as cur:
            cur.execute(
                "INSERT OR IGNORE INTO releases (org_id, namespace, customer_order_id, kind, released_at, reference,"
                " source) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (*key.parts(), kind, iso_z(when), reference, source),
            )
            return self._promote(cur, key, when)

    # feeds and windows -------------------------------------------------------------
    def note_feed(self, feed_id: str, result: str, *, at: str, affected: tuple[OrderKey, ...] = ()) -> str | None:
        """A valid empty reply keeps the last verified record. Failures open one incident per outage."""
        if result not in ("ok", "empty", "fail"):
            raise ValueError(result)
        when = parse_iso(at)
        with self.store.tx() as cur:
            state = cur.execute("SELECT * FROM feeds WHERE feed_id = ?", (feed_id,)).fetchone()
            streak = state["streak"] if state else 0
            incidents = state["incidents"] if state else 0
            incident = state["open_incident"] if state else None
            seen = json.loads(state["affected_json"]) if state else []
            if result == "fail":
                streak += 1
                seen = sorted({*map(tuple, seen), *(k.parts() for k in affected)})
                if streak >= self.feed_failure_threshold and incident is None:
                    incidents += 1
                    names = ", ".join("/".join(parts) for parts in seen) or "none listed"
                    incident = self._open_work(cur, "FEED_INCIDENT", f"FEED_INCIDENT:{feed_id}:{incidents}", None,
                                               f"{feed_id} failed {streak} times in a row; affected: {names}", when)
                    cur.execute(
                        "INSERT INTO feed_incidents (incident_id, feed_id, number, opened_at, failures, affected_json,"
                        " status) VALUES (?, ?, ?, ?, ?, ?, 'open')",
                        (incident, feed_id, incidents, iso_z(when), streak, json.dumps([list(p) for p in seen])),
                    )
            else:
                streak, seen = 0, []
                if incident is not None:
                    self._close_work(cur, f"FEED_INCIDENT:{feed_id}:{incidents}", when, "feed answers again")
                    cur.execute("UPDATE feed_incidents SET status = 'closed', closed_at = ? WHERE incident_id = ?",
                                (iso_z(when), incident))
                    incident = None
            cur.execute(
                "INSERT OR REPLACE INTO feeds (feed_id, streak, incidents, open_incident, last_result, last_at,"
                " affected_json) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (feed_id, streak, incidents, incident, result, iso_z(when), json.dumps([list(p) for p in seen])),
            )
            return incident

    def flag_overdue_pickups(self, *, now: str, window_minutes: int | None = None) -> list[str]:
        """While the feed answers, an overdue pickup is one Operations item. Kinward Freight sets the window."""
        window = window_minutes if window_minutes is not None else self.canon.parameter("pickup_overdue_window_minutes")
        if window is None:
            raise ValueError("the pickup overdue window is OPEN; pass a MODEL value")
        when = parse_iso(now)
        opened: list[str] = []
        with self.store.tx() as cur:
            affected = {
                tuple(order_parts)
                for feed in cur.execute("SELECT affected_json FROM feeds WHERE open_incident IS NOT NULL")
                for order_parts in json.loads(feed["affected_json"])
            }
            for booking in cur.execute("SELECT * FROM bookings WHERE leg_id = 'truck'").fetchall():
                key = OrderKey(booking["org_id"], booking["namespace"], booking["customer_order_id"])
                if key.parts() in affected:
                    continue
                done = cur.execute(
                    f"SELECT 1 FROM milestones WHERE {_KEY_WHERE} AND leg_id = 'truck' AND kind = 'pickup_completed'",
                    key.parts(),
                ).fetchone()
                if done:
                    continue
                planned = cur.execute(
                    f"SELECT MAX(occurred_at) AS t FROM evidence WHERE {_KEY_WHERE} AND leg_id = 'truck'"
                    " AND kind = 'pickup_completed' AND status = 'planned'",
                    key.parts(),
                ).fetchone()["t"]
                reference = parse_iso(planned or booking["confirmed_at"])
                if when > reference + timedelta(minutes=int(window)):
                    opened.append(self._open_work(cur, "PICKUP_OVERDUE", "PICKUP_OVERDUE:" + "/".join(key.parts()),
                                                  key, f"no verified pickup {window} minutes after {iso_z(reference)}",
                                                  when, "truck"))
        return opened

    # finance and publication control -------------------------------------------------
    def release_invoice(self, key: OrderKey, *, invoice_ref: str, by_role: str, at: str) -> None:
        if not self.canon.can(by_role, "release_invoice"):
            raise PermissionError(f"{by_role} may not release invoices")
        with self.store.tx() as cur:
            cur.execute(
                "INSERT OR IGNORE INTO invoices (org_id, namespace, customer_order_id, invoice_ref, released_at,"
                " released_by) VALUES (?, ?, ?, ?, ?, ?)",
                (*key.parts(), invoice_ref, iso_z(parse_iso(at)), by_role),
            )

    def pause_publication(self, org_id: str, *, by_role: str, at: str, reason: str) -> None:
        if not self.canon.can(by_role, "pause_publication"):
            raise PermissionError(f"{by_role} may not pause publication")
        with self.store.tx() as cur:
            cur.execute(
                "INSERT OR REPLACE INTO publication_pauses (org_id, paused_at, paused_by, reason) VALUES (?, ?, ?, ?)",
                (org_id, iso_z(parse_iso(at)), by_role, reason),
            )

    def resume_publication(self, org_id: str, *, by_role: str) -> None:
        if not self.canon.can(by_role, "resume_publication"):
            raise PermissionError(f"{by_role} may not resume publication")
        with self.store.tx() as cur:
            cur.execute("DELETE FROM publication_pauses WHERE org_id = ?", (org_id,))

    def _publish(self, cur: Connection, key: OrderKey, scope: str, publication_kind: str, subject: str,
                 evidence_ref: str, at: datetime, body: dict[str, Any]) -> str | None:
        """Write the outbox row in the caller's transaction. Out-of-scope facts stay evidence only."""
        if not self.canon.published(scope):
            return None
        token = notice_token(key, publication_kind, subject)
        is_receipt = publication_kind == "customer_receipt"
        name = "order.customer_receipt.v1" if is_receipt else "handoff.milestone_published.v1"
        from .contracts import envelope  # local import keeps the module graph simple

        message = envelope(name, token, iso_z(at), {**body, "token": token}, key)
        # A valid readback can correct a stale, unsent receipt under the original token.
        refresh = (
            " ON CONFLICT(token) DO UPDATE SET created_at = excluded.created_at, payload_json = excluded.payload_json"
            " WHERE outbox.dispatched_at IS NULL"
            if is_receipt else ""
        )
        cur.execute(
            "INSERT INTO outbox (token, org_id, namespace, customer_order_id, publication_kind, subject, evidence_ref,"
            " created_at, payload_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)" + refresh,
            (token, *key.parts(), publication_kind, subject, evidence_ref, iso_z(at), canonical_json(message)),
        )
        return token

    def dispatch(self, send: Callable[[str, dict[str, Any]], None], *, now: str) -> list[str]:
        """At-least-once delivery with a stable retry token. Paused organizations wait."""
        stamp = iso_z(parse_iso(now))
        sent: list[str] = []
        rows = self.store.all(
            "SELECT token FROM outbox WHERE dispatched_at IS NULL ORDER BY created_at, publication_kind, token"
        )
        for pending in rows:
            with self.store.tx() as cur:
                row = cur.execute(
                    "SELECT o.* FROM outbox o JOIN customer_receipts r USING (org_id, namespace, customer_order_id)"
                    " WHERE o.token = ? AND o.dispatched_at IS NULL"
                    " AND o.org_id NOT IN (SELECT org_id FROM publication_pauses)"
                    f" AND {_PREBOOKING_RECEIPT}",
                    (pending["token"],),
                ).fetchone()
                if row is None:
                    continue
                cur.execute("UPDATE outbox SET attempts = attempts + 1 WHERE token = ?", (row["token"],))
            send(row["token"], json.loads(row["payload_json"]))
            with self.store.tx() as cur:
                cur.execute("UPDATE outbox SET dispatched_at = ? WHERE token = ? AND dispatched_at IS NULL",
                            (stamp, row["token"]))
            sent.append(row["token"])
        return sent

    # projections ----------------------------------------------------------------------
    def shipping_view(self, contact_id: str, key: OrderKey, as_of: str | None = None) -> dict[str, Any] | None:
        """The shipping projection. It has no invoice field at all and shows only the pilot scope."""
        contact = self.canon.may_view(contact_id, "shipping_view")
        if contact is None or contact["org_id"] != key.org_id:
            return None
        if self.store.one(f"SELECT 1 FROM orders WHERE {_KEY_WHERE}", key.parts()) is None:
            return None
        cutoff = iso_z(parse_iso(as_of)) if as_of else None
        receipt = self.store.one(_ELIGIBLE_RECEIPT, key.parts())
        saved = None
        if receipt is not None and (cutoff is None or receipt["saved_at"] <= cutoff):
            saved = {"receipt_id": receipt["receipt_id"], "saved_at": receipt["saved_at"]}
        milestones = []
        for row in self.store.all(
            "SELECT m.leg_id, m.kind, m.verified_at, e.place, e.occurred_at, e.evidence_id FROM milestones m"
            " JOIN evidence e ON e.evidence_id = m.evidence_id WHERE m.org_id = ? AND m.namespace = ?"
            " AND m.customer_order_id = ? AND ? IS NOT NULL ORDER BY e.occurred_at, e.evidence_id",
            (*key.parts(), receipt["receipt_id"] if saved is not None else None),
        ):
            scope = f"milestone:{row['leg_id']}:{row['kind']}"
            if not self.canon.published(scope) or (cutoff and row["verified_at"] > cutoff):
                continue
            milestones.append({
                "label": self.canon.customer_label(scope),
                "leg_id": row["leg_id"],
                "kind": row["kind"],
                "place": row["place"],
                "occurred_at": row["occurred_at"],
                "evidence_id": row["evidence_id"],
            })
        in_review = self.store.one(f"SELECT 1 FROM amendments WHERE {_KEY_WHERE} AND status = 'proposed'", key.parts())
        return {
            "purchase_order_reference": key.customer_order_id,
            "organization": key.org_id,
            "saved": saved,
            "milestones": milestones,
            "change_in_review": in_review is not None,
        }

    def billing_view(self, contact_id: str, key: OrderKey) -> dict[str, Any] | None:
        contact = self.canon.may_view(contact_id, "billing_view")
        if contact is None or contact["org_id"] != key.org_id:
            return None
        rows = self.store.all(f"SELECT invoice_ref, released_at FROM invoices WHERE {_KEY_WHERE} ORDER BY released_at",
                              key.parts())
        return {
            "purchase_order_reference": key.customer_order_id,
            "organization": key.org_id,
            "invoices": [dict(row) for row in rows],
        }

    # internal views for desks, tests and the run sheet ----------------------------------
    def evidence(self, key: OrderKey | None = None) -> list[dict[str, Any]]:
        if key is None:
            return [dict(r) for r in self.store.all("SELECT * FROM evidence ORDER BY occurred_at, evidence_id")]
        return [dict(r) for r in self.store.all(f"SELECT * FROM evidence WHERE {_KEY_WHERE} ORDER BY occurred_at,"
                                                " evidence_id", key.parts())]

    def observations(self) -> list[dict[str, Any]]:
        return [dict(r) for r in self.store.all("SELECT * FROM observations ORDER BY received_at, observation_id")]

    def outbox(self) -> list[dict[str, Any]]:
        return [dict(r) for r in self.store.all("SELECT * FROM outbox ORDER BY created_at, token")]

    def work_items(self, *, status: str | None = None, kind: str | None = None) -> list[dict[str, Any]]:
        rows = [dict(r) for r in self.store.all("SELECT * FROM work_items ORDER BY opened_at, work_id")]
        return [r for r in rows if (status is None or r["status"] == status) and (kind is None or r["kind"] == kind)]

    def orders(self) -> list[dict[str, Any]]:
        return [dict(r) for r in self.store.all("SELECT * FROM orders ORDER BY org_id, namespace, customer_order_id")]

    def receipts(self) -> list[dict[str, Any]]:
        return [dict(r) for r in self.store.all("SELECT * FROM transport_receipts ORDER BY received_at, receipt_id")]
