"""Build and validate the V2 contracts (JSON Schema 2020-12), revision 6, for Technical Design v3.

Reviewer C, 28.11.2026 (revision 6: C-04; revision 5: ENT28, O10 and C-03; revision 4: EM11 and C-02; revision 3: EM09
and ENT25 to ENT27).
Self-contained; needs Python 3.13, jsonschema and PyYAML.

Usage:
  python3 -I build_contracts_v6.py <outdir> <em03_corpus.jsonl> <em03_readmodel.json> <template.yaml> <appendix_out.md>
                                   [<build_contracts_v5_validation_report.json>]

What it does:
  1. builds the nine contracts as JSON Schema 2020-12 and checks them against the metaschema
  2. validates the MODEL example instances with the schema and with reference domain validators
  3. runs rejecting examples: each must be rejected by the schema or by a domain validator
  4. validates the EM03 read model and the EM03 realism corpus against the contracts
  5. with the revision-5 report: checks that every revision-5 rejecting case is still rejected, by the same layer
     and for the same reason (every revision-5 detail line is among the revision-6 details)
  6. writes schemas, examples, validation_report.json and Appendix D

Holdout discipline: revision 6 does not open the EM06 holdout at all; the evaluation against the corpora is increment C6.
The template example is the package's template file (template version 3, with ENT28's field), not a Blueprint excerpt,
because Blueprint v5 follows with Design v3.
The contract names stay *.v1: nothing has been released, so this is revision 6 of the first contract set.

C-04 (revision 6): JSON Schema means ECMA-262 patterns and RFC 3339 dates. Python's `re.search` and `fromisoformat`
mean something wider, so this script translates every pattern before Python runs it (`$` is the very end, `.` stops
at every ECMA-262 line terminator; `\\d`, `\\s`, `\\w`, `\\b` and named groups are refused) and checks `date` and
`date-time` against one RFC 3339 profile, the same as the package (`emh.contracts`, `emh.domain.timestamps`).
"""
import base64
import copy
import datetime as dt
import hashlib
import importlib.metadata
import json
import os
import platform
import re
import sys
import uuid
from zoneinfo import available_timezones

import yaml
from jsonschema import Draft202012Validator, FormatChecker, validators
from jsonschema.exceptions import ValidationError

REVISION = 6  # C-04; C-03: revision 4 still stamped its schemas with x-revision 3
# Revision 7 begins with one contract (C6 v2, EM22 G-F92): `scorecard.v1`, whose domain rule lets a declared ratio
# exceed its denominator. Its schema text is unchanged; the stamp tells a revision-6 checker that it reads a newer rule.
REVISIONS = {"scorecard.v1": 7, "workitem.v1": 7}
BASE = "https://kinward-model.example.org/schemas/"
KEY_NAMESPACE = uuid.UUID("7f87e27e-a2f5-4bc9-a4b2-bf6d7fa50201")  # MODEL namespace for key labels

CLASSES = ["status_inquiry", "document_received", "document_requested", "change_request", "approval_or_release",
           "exception_delay", "exception_damage", "exception_customs_hold", "exception_demurrage_detention",
           "supplier_invoice", "payment_or_remittance", "bank_detail_change", "quote_or_rate_request",
           "booking_or_order", "carrier_notice", "noise_auto_reply", "noise_ndr", "noise_newsletter",
           "noise_spam_phish", "unclear"]
NOISE_CLASSES = [c for c in CLASSES if c.startswith("noise_") and c != "noise_spam_phish"]
EFFECTS = ["category.set", "category.remove", "category.ensure", "folder.ensure", "folder.rename", "folder.move",
           "folder.move.reverse", "draft.create", "list.create", "list.revise", "quote.remind", "scorecard.publish",
           "scorecard.mail.draft", "scorecard.mail.send", "escalate", "edocs.attach", "teams.post"]
SCORECARD_EFFECTS = ["scorecard.publish", "scorecard.mail.draft", "scorecard.mail.send"]  # the scorecard runs in every mode
STAGE_EFFECTS = {"L1": ["category.set", "category.remove"], "L2": ["draft.create"],
                 "L3": ["folder.ensure", "folder.rename", "folder.move", "folder.move.reverse"]}
HIGH_RISK_REASONS = ["bank_change", "payment_route_change", "urgent_release", "lookalike_domain",
                     "delivery_address_change", "consignee_change", "reply_to_mismatch", "sender_domain_mismatch"]
HIGH_RISK_REVIEW = ["high_risk_bank_change", "high_risk_payment_route", "high_risk_urgent_release", "lookalike_domain",
                    "high_risk_address_change", "high_risk_consignee_change", "reply_to_mismatch",
                    "sender_domain_mismatch", "no_verified_phone"]
REVIEW_REASONS = HIGH_RISK_REVIEW + ["folded_reference", "unassigned_code_point", "quote_only_reference",
                                     "attachment_only_reference", "corroborating_reference_only",
                                     "party_profile_suggestion", "archived_thread_reference", "trust_failed",
                                     "hard_format", "cap_exceeded", "parser_defect", "identity_collision",
                                     "thread_job_conflict", "no_match", "several_matches", "unsplittable",
                                     "delivery_failure_report", "stale_readmodel", "quote_validity_missing",
                                     "security_verdict"]  # O10: spam or phishing by the security verdict at the door
STATES = ["new", "assigned", "waiting_on_us", "answered", "waiting_on_them", "answer_to_review", "escalated",
          "review", "noise", "done"]
TRANSITIONS = {("new", "assigned"), ("assigned", "waiting_on_us"), ("assigned", "waiting_on_them"),
               ("assigned", "review"), ("assigned", "noise"), ("waiting_on_us", "answered"), ("answered", "done"),
               ("waiting_on_them", "waiting_on_them"), ("waiting_on_them", "answer_to_review"),
               ("waiting_on_them", "done"), ("waiting_on_them", "escalated"), ("answer_to_review", "done"),
               ("answer_to_review", "waiting_on_them"), ("escalated", "answer_to_review"), ("escalated", "done"),
               ("review", "assigned"), ("review", "done"), ("waiting_on_us", "done")}
# A transition that only one fact may take (ENT25): a client wait closes without a sent reply only by phone.
RESTRICTED = {("waiting_on_us", "done"): {"answered_by_phone"}}
CLOSURES = ["readmodel_cleared", "person_confirmed", "person_marked_answered", "callback_verified_number",
            "desk_lead_alternative_verification", "person_answered_by_phone"]
CLIENT_TIERS = ["A", "B", "C", "D", "E"]  # ENT26: Pareto ranks
CATEGORY_CODES = ["W1", "W2", "W4", "TW", "OD", "HR"]
GRAPH_COLORS = ["none"] + [f"preset{i}" for i in range(25)]
AUDIENCES = ["branch_manager", "operations", "it"]

ZONE = "[A-Za-z_]+(?:/[A-Za-z_+-]+){1,2}"
ISO_WEEK = "[0-9]{4}-W(?:0[1-9]|[1-4][0-9]|5[0-3])"
DATE = "[0-9]{4}-(?:0[1-9]|1[0-2])-(?:0[1-9]|[12][0-9]|3[01])"
UUID_ANY = "[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}"

DT = {"type": "string", "format": "date-time"}
HEX64 = {"type": "string", "pattern": "^[0-9a-f]{64}$"}
NULL = {"type": "null"}
MAILBOX_CODE = {"type": "string", "pattern": "^[A-Z0-9][A-Z0-9-]{1,31}$"}
TEAM_CODE = {"type": "string", "pattern": "^[A-Z0-9][A-Z0-9-]{1,31}$"}
CODE_STR = {"type": "string", "pattern": "^[A-Za-z0-9][A-Za-z0-9:._/@-]{0,63}$"}
HHMM = {"type": "string", "pattern": "^(?:[01][0-9]|2[0-3]):[0-5][0-9]$"}
CALENDAR = {"type": "object", "additionalProperties": False, "required": ["time_zone", "business_days", "opens", "closes"],
            "properties": {"time_zone": {"type": "string", "pattern": f"^{ZONE}$"},
                           "business_days": {"type": "array", "minItems": 1, "uniqueItems": True,
                                             "items": {"enum": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]}},
                           "opens": HHMM, "closes": HHMM}}


def schema(name, body, description):
    s = {"$schema": "https://json-schema.org/draft/2020-12/schema", "$id": BASE + name + ".json", "title": name,
         "description": description, "x-revision": REVISIONS.get(name, REVISION)}
    s.update(body)
    return s


def when(cond, then):
    return {"if": cond, "then": then}


def key_effect(*effects):
    return {"properties": {"key": {"properties": {"effect": {"enum": list(effects)}}}}}


SCHEMAS = {}

# ---------------------------------------------------------------- action.v1
SCHEMAS["action.v1"] = schema("action.v1", {
    "type": "object", "additionalProperties": False,
    "required": ["schema_version", "key", "key_hash", "canonical_tuple_b64", "key_label", "status", "fence", "calls",
                 "rule", "mode", "created_at"],
    "properties": {
        "schema_version": {"const": "action.v1"},
        "key": {"type": "object", "additionalProperties": False,
                "required": ["effect", "business_id", "target_instance", "window_id"],
                "properties": {
                    "effect": {"enum": EFFECTS},
                    "business_id": {"type": "string", "maxLength": 300,
                                    "pattern": "^(?:workitem|job|message|template|scorecard|quote):[!-~]{1,256}$"},
                    "target_instance": {"type": "string", "minLength": 1, "maxLength": 256},
                    "window_id": {"type": "string", "pattern": f"^(?:none|{ISO_WEEK}@{ZONE}|{DATE}@{ZONE})$"}}},
        "key_hash": dict(HEX64, description="SQL primary key: SHA-256 of the canonical tuple (Azure SQL keys are capped at 900 bytes)"),
        "canonical_tuple_b64": {"type": "string", "maxLength": 8192,
                                "pattern": "^(?:[A-Za-z0-9+/]{4})*(?:[A-Za-z0-9+/]{2}==|[A-Za-z0-9+/]{3}=)?$",
                                "description": "UTF-8 fields, each with a 4-byte big-endian length prefix; stored and compared on insert"},
        "key_label": {"type": "string", "pattern": "^[0-9a-f]{8}-[0-9a-f]{4}-5[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$",
                      "description": "UUIDv5 in the fixed MODEL namespace over the lowercase hex of the tuple; a label, not the key"},
        "status": {"enum": ["shadow", "intended", "calling", "published", "outcome_unknown", "reversed"]},
        "fence": {"type": "integer", "minimum": 0, "description": "lease generation of the writer; never part of the key"},
        "calls": {"type": "integer", "minimum": 0, "maximum": 2,
                  "description": "mutating calls made for this row: one, plus at most one after a decisive absent read"},
        "rule": {"type": "object", "additionalProperties": False, "required": ["rule_id", "rule_version"],
                 "properties": {"rule_id": CODE_STR, "rule_version": CODE_STR}},
        "mode": {"enum": ["report", "shadow", "limited", "write"]},
        "stage": {"enum": ["L1", "L2", "L3"]},
        "target_native_id_hash": {"oneOf": [HEX64, NULL]},
        "reconcile": {"type": "object", "additionalProperties": False,
                      "properties": {"attempts": {"type": "integer", "minimum": 0},
                                     "last_result": {"enum": ["present", "absent", "unreadable", "several"]}}},
        "created_at": DT, "updated_at": DT},
    "allOf": [
        when({"allOf": [{"properties": {"mode": {"enum": ["report", "shadow"]}}, "required": ["mode"]},
                        {"properties": {"key": {"properties": {"effect": {"not": {"enum": SCORECARD_EFFECTS}}}}}}]},
             {"properties": {"status": {"const": "shadow"}, "calls": {"const": 0}}}),
        when(key_effect("teams.post"), {"properties": {"status": {"const": "shadow"}, "calls": {"const": 0}}}),
        when({"allOf": [key_effect("edocs.attach"), {"properties": {"mode": {"not": {"const": "write"}}}}]},
             {"properties": {"status": {"const": "shadow"}}}),
        when({"properties": {"status": {"const": "published"}}, "required": ["status"]},
             {"properties": {"target_native_id_hash": HEX64}, "required": ["target_native_id_hash"]}),
        when({"properties": {"status": {"const": "shadow"}}, "required": ["status"]},
             {"properties": {"calls": {"const": 0}}}),
        when(key_effect("category.set", "category.remove"),
             {"properties": {"key": {"properties": {"business_id": {"pattern": f"^workitem:{UUID_ANY}\\|wait:[0-9]{{1,3}}\\|cat:(?:W1|W2|W4|TW|OD|HR)$"}}}}}),
        when(key_effect("list.create"),
             {"properties": {"key": {"properties": {"business_id": {"pattern": f"^workitem:{UUID_ANY}$"}}}}}),
        when(key_effect("list.revise"),
             {"properties": {"key": {"properties": {"business_id": {"pattern": f"^workitem:{UUID_ANY}\\|rev:[1-9][0-9]{{0,5}}$"}}}}}),
        when(key_effect("quote.remind"),
             {"properties": {"key": {"properties": {"business_id": {"pattern": "^quote:[A-Z0-9-]{1,32}\\|reminder:(?:[1-9]|[1-9][0-9]|[12][0-9]{2}|3[0-5][0-9]|36[0-4]|end:" + DATE + ")$"}}}}}),
        when(key_effect("folder.ensure", "folder.rename"),
             {"properties": {"key": {"properties": {"business_id": {"pattern": "^template:[a-z0-9][a-z0-9-]{2,63}\\|(?:area:(?!99)[1-9][0-9]|client:[A-Z0-9-]{2,32})(?:\\|purpose:[a-z][a-z0-9-]{1,32})?$"}}}}}),
        when(key_effect("category.ensure"),
             {"properties": {"key": {"properties": {"business_id": {"pattern": "^template:[a-z0-9][a-z0-9-]{2,63}\\|category:(?:W1|W2|W4|TW|OD|HR)$"}}}}}),
        when(key_effect("folder.move"),
             {"properties": {"key": {"properties": {"business_id": {"pattern": f"^workitem:{UUID_ANY}\\|filing:[1-9][0-9]{{0,2}}$"}}}}}),
        when(key_effect("folder.move.reverse"),
             {"properties": {"key": {"properties": {"business_id": {"pattern": f"^workitem:{UUID_ANY}\\|filing:[1-9][0-9]{{0,2}}\\|reverse$"}}}}}),
        when(key_effect("draft.create"),
             {"properties": {"key": {"properties": {"business_id": {"pattern": f"^workitem:{UUID_ANY}\\|draft:[1-9][0-9]{{0,2}}$"}}}}}),
        when(key_effect("escalate"),
             {"properties": {"key": {"properties": {"business_id": {"pattern": f"^workitem:{UUID_ANY}\\|escalation:[1-9]$"}}}}}),
        when(key_effect("edocs.attach"),
             {"properties": {"key": {"properties": {"business_id": {"pattern": "^job:[A-Z0-9]{3,32}\\|doc:[0-9a-f]{64}$"}}}}}),
        when(key_effect("teams.post"),
             {"properties": {"key": {"properties": {"business_id": {"pattern": f"^workitem:{UUID_ANY}\\|post:[1-9][0-9]{{0,2}}$"}}}}}),
        when({"properties": {"key": {"properties": {"effect": {"not": {"enum": SCORECARD_EFFECTS}}}}}},
             {"properties": {"key": {"properties": {"window_id": {"const": "none"}}}}}),
        when(key_effect("scorecard.publish", "scorecard.mail.draft", "scorecard.mail.send"),
             {"properties": {"key": {"properties": {"business_id": {"pattern": "^scorecard:(?:branch_manager|operations|it)$"},
                                                    "window_id": {"pattern": f"^{ISO_WEEK}@{ZONE}$"}}}}}),
    ] + [when({"allOf": [{"properties": {"mode": {"const": "limited"}}, "required": ["mode"]}, key_effect(*effs)]},
              {"properties": {"stage": {"const": stage}}, "required": ["stage"]})
         for stage, effs in STAGE_EFFECTS.items()]},
    "One external effect. The SQL primary key is key_hash; the canonical tuple is stored beside it and compared on insert.")

# ---------------------------------------------------------------- workitem.v1
REFERENCE = {
    "type": "object", "additionalProperties": False,
    "required": ["kind", "value_norm", "location", "evidence", "folded", "check_digit", "readmodel_matches", "resolved_job"],
    "properties": {"kind": {"enum": ["cw_job", "hbl", "mbl", "container", "awb", "po", "invoice"]},
                   "value_norm": {"type": "string", "pattern": "^[A-Z0-9-]{1,64}$"},
                   "location": {"enum": ["new", "subject", "quoted", "signature", "disclaimer", "attachment_name", "attachment_text"]},
                   "evidence": {"enum": ["E2", "E3", "none"], "description": "E1 is the thread and lives in thread.parent_job"},
                   "folded": {"type": "boolean", "description": "true if NFKC, invisible-character removal or a confusable changed it"},
                   "check_digit": {"enum": ["passed", "failed", "not_applicable"]},
                   "readmodel_matches": {"type": "integer", "minimum": 0},
                   "resolved_job": {"type": ["string", "null"], "pattern": "^[A-Z0-9]{3,32}$"},
                   "matched_jobs": {"type": "array", "minItems": 2, "maxItems": 500, "uniqueItems": True,
                                    "items": {"type": "string", "pattern": "^[A-Z0-9]{3,32}$"},
                                    "description": "every job a token with several read-model matches matched; the domain checks the count and the linked job (EM11 G-E01)"}},
    "allOf": [
        when({"properties": {"location": {"enum": ["quoted", "signature", "disclaimer", "attachment_name", "attachment_text"]}}},
             {"properties": {"evidence": {"const": "none"}}}),
        when({"properties": {"location": {"const": "new"}}}, {"properties": {"evidence": {"enum": ["E2", "none"]}}}),
        when({"properties": {"location": {"const": "subject"}}}, {"properties": {"evidence": {"enum": ["E2", "E3", "none"]}}}),
        when({"properties": {"folded": {"const": True}}}, {"properties": {"evidence": {"const": "none"}}}),
        when({"properties": {"check_digit": {"const": "failed"}}}, {"properties": {"evidence": {"const": "none"}}}),
        when({"properties": {"readmodel_matches": {"not": {"const": 1}}}}, {"properties": {"resolved_job": NULL}}),
        when({"properties": {"readmodel_matches": {"minimum": 2}}}, {"required": ["matched_jobs"]}),
        when({"properties": {"readmodel_matches": {"maximum": 1}}}, {"not": {"required": ["matched_jobs"]}})]}
# A child folder carries a stable purpose: its key uses the purpose, never the position (EM11 G-E03).
PURPOSE = {"type": "string", "pattern": "^[a-z][a-z0-9-]{1,32}$",
           "description": "the child's identity in its folder key; a new meaning needs a new purpose"}
STRICT_LINK_TOKEN = {"properties": {"kind": {"const": "cw_job"}, "location": {"enum": ["new", "subject"]}, "evidence": {"const": "E2"},
                                    "folded": {"const": False}, "check_digit": {"not": {"const": "failed"}},
                                    "readmodel_matches": {"const": 1}, "resolved_job": {"type": "string"}},
                     "required": ["kind", "location", "evidence", "folded", "readmodel_matches", "resolved_job"]}
# On a linked item every token agrees (EM09 G-C01): nothing is folded, every E2 job number names exactly one job,
# and a token with several matches lists its jobs, the linked job among them (domain; an LCL container, EM11 G-E01).
RESOLVED_ITEM_TOKEN = {"properties": {"folded": {"const": False}},
                       "allOf": [when({"properties": {"kind": {"const": "cw_job"}, "evidence": {"const": "E2"}}},
                                      {"properties": {"readmodel_matches": {"const": 1}}})]}
SCHEMAS["workitem.v1"] = schema("workitem.v1", {
    "type": "object", "additionalProperties": False,
    "required": ["schema_version", "workitem_id", "identity", "deliveries", "class", "risk", "state", "tier",
                 "not_yet_resets", "job", "job_resolution", "review", "closure", "readmodel_snapshot", "created_at"],
    "properties": {
        "schema_version": {"const": "workitem.v1"},
        "workitem_id": {"type": "string", "pattern": f"^{UUID_ANY}$"},
        "identity": {"type": "object", "additionalProperties": False, "required": ["kind", "value_hash", "collision_id"],
                     "properties": {"kind": {"enum": ["internet_message_id", "fingerprint"]}, "value_hash": HEX64,
                                    "collision_id": {"oneOf": [{"type": "string", "pattern": f"^{UUID_ANY}$"}, NULL],
                                                     "description": "shared by two rows whose Message-ID matches and whose fingerprint differs"}}},
        "deliveries": {"type": "array", "minItems": 1, "items": {
            "type": "object", "additionalProperties": False, "required": ["mailbox_code", "immutable_id_hash", "received_at"],
            "properties": {"mailbox_code": MAILBOX_CODE, "immutable_id_hash": HEX64, "received_at": DT,
                           "folder_code": {"type": ["string", "null"], "pattern": "^[0-9]{2}(?:/[A-Z0-9-]{2,32})?(?:/[1-9])?$"}}}},
        "thread": {"type": "object", "additionalProperties": False,
                   "properties": {"parent_workitem_id": {"oneOf": [{"type": "string", "pattern": f"^{UUID_ANY}$"}, NULL]},
                                  "parent_job": {"type": ["string", "null"], "pattern": "^[A-Z0-9]{3,32}$"}}},
        "references": {"type": "array", "items": REFERENCE},
        "job": {"type": ["string", "null"], "pattern": "^[A-Z0-9]{3,32}$"},
        "job_suggested": {"type": ["string", "null"], "pattern": "^[A-Z0-9]{3,32}$",
                          "description": "a candidate for the person on the review list; never a link"},
        "job_resolution": {"enum": ["resolved", "none", "ambiguous"]},
        "class": {"enum": CLASSES},
        "risk": {"type": "object", "additionalProperties": False, "required": ["high_risk", "reasons", "trust"],
                 "properties": {"high_risk": {"type": "boolean"},
                                "reasons": {"type": "array", "uniqueItems": True, "items": {"enum": HIGH_RISK_REASONS}},
                                "trust": {"enum": ["passed", "failed", "none", "not_evaluated"]}},
                 "allOf": [when({"properties": {"high_risk": {"const": True}}}, {"properties": {"reasons": {"minItems": 1}}}),
                           when({"properties": {"high_risk": {"const": False}}}, {"properties": {"reasons": {"maxItems": 0}}})]},
        "owner": {"type": "object", "additionalProperties": False,
                  "properties": {"team_code": TEAM_CODE,
                                 "owner_ref": {"type": ["string", "null"], "pattern": "^staff:[0-9a-f]{16}$",
                                               "description": "pseudonymous staff reference, never a name"}}},
        "state": {"enum": STATES},
        "tier": {"enum": ["W1", "W2", "W4", "TW", None]},
        "not_yet_resets": {"type": "integer", "minimum": 0, "maximum": 3},
        "due_at": {"oneOf": [DT, NULL]},
        "review": {"oneOf": [NULL, {"type": "object", "additionalProperties": False, "required": ["reason", "due_at"],
                                    "properties": {"reason": {"enum": REVIEW_REASONS}, "due_at": DT}}]},
        "closure": {"oneOf": [NULL, {"type": "object", "additionalProperties": False, "required": ["method", "at"],
                                     "properties": {"method": {"enum": CLOSURES}, "at": DT}}]},
        "quote": {"oneOf": [NULL, {
            "type": "object", "additionalProperties": False, "required": ["stage", "valid_until", "reason", "decided_by"],
            "properties": {"stage": {"enum": ["open", "accepted", "rejected", "expired"]},
                           "valid_until": {"type": "string", "format": "date"},
                           "reason": {"enum": ["PRICE", "TRANSIT", "SERVICE", "COMPETITOR", "CANCELLED", "OTHER", None]},
                           "decided_by": {"enum": ["person", "cargowise_quote_status", "expiry", None]}},
            "allOf": [when({"properties": {"stage": {"const": "open"}}}, {"properties": {"reason": NULL, "decided_by": NULL}}),
                      when({"properties": {"stage": {"const": "accepted"}}},
                           {"properties": {"reason": NULL, "decided_by": {"enum": ["person", "cargowise_quote_status"]}}}),
                      when({"properties": {"stage": {"const": "rejected"}}},
                           {"properties": {"reason": {"type": "string"}, "decided_by": {"enum": ["person", "cargowise_quote_status"]}}}),
                      when({"properties": {"stage": {"const": "expired"}}},
                           {"properties": {"reason": NULL, "decided_by": {"const": "expiry"}}})]}]},
        "readmodel_snapshot": HEX64,
        "history": {"type": "array", "items": {"type": "object", "additionalProperties": False,
                                               "required": ["at", "from", "to", "fact"],
                                               "properties": {"at": DT, "from": {"enum": STATES}, "to": {"enum": STATES},
                                                              "fact": {"type": "string", "pattern": "^[a-z_]{3,48}$"}}}},
        "created_at": DT},
    "allOf": [
        when({"properties": {"job_resolution": {"const": "resolved"}}},
             {"properties": {"job": {"type": "string"},
                             "risk": {"properties": {"high_risk": {"const": False}, "trust": {"const": "passed"}}},
                             "references": {"contains": STRICT_LINK_TOKEN, "items": RESOLVED_ITEM_TOKEN}},
              "required": ["references"]}),
        when({"properties": {"job_resolution": {"enum": ["none", "ambiguous"]}}}, {"properties": {"job": NULL}}),
        # A job number in the subject is E2 only in a message that starts a thread (revision 7, C6 v2 decision 238).
        when({"properties": {"references": {"contains": {"properties": {"location": {"const": "subject"}, "evidence": {"const": "E2"}},
                                                          "required": ["location", "evidence"]}}},
              "required": ["references"]},
             {"properties": {"thread": {"properties": {"parent_workitem_id": NULL, "parent_job": NULL}}}}),
        when({"properties": {"state": {"enum": ["waiting_on_us", "waiting_on_them", "escalated"]}}},
             {"properties": {"due_at": DT}, "required": ["due_at"]}),
        when({"properties": {"closure": {"type": "object", "properties": {"method": {"const": "person_answered_by_phone"}},
                                         "required": ["method"]}},
              "required": ["closure"]},
             {"properties": {"state": {"const": "done"}, "risk": {"properties": {"high_risk": {"const": False}}}}}),
        when({"properties": {"risk": {"properties": {"high_risk": {"const": True}}}}},
             {"properties": {"state": {"enum": ["review", "done"]}, "job_resolution": {"not": {"const": "resolved"}}}}),
        when({"properties": {"risk": {"properties": {"high_risk": {"const": True}}}, "state": {"const": "review"}}},
             {"properties": {"review": {"type": "object", "properties": {"reason": {"enum": HIGH_RISK_REVIEW}}}}}),
        when({"properties": {"risk": {"properties": {"high_risk": {"const": True}}}, "state": {"const": "done"}}},
             {"properties": {"closure": {"type": "object", "properties": {"method": {"enum": ["callback_verified_number", "desk_lead_alternative_verification"]}}}}}),
        when({"properties": {"state": {"const": "review"}}}, {"properties": {"review": {"type": "object"}}}),
        when({"properties": {"state": {"const": "done"}}}, {"properties": {"closure": {"type": "object"}}}),
        when({"properties": {"state": {"not": {"const": "done"}}}}, {"properties": {"closure": NULL}}),
        when({"properties": {"state": {"const": "noise"}}},
             {"properties": {"class": {"enum": NOISE_CLASSES}, "tier": NULL,
                             "risk": {"properties": {"high_risk": {"const": False}}}}}),
        # O10 with EM09 G-C03: only the security verdict sets spam and phishing; they stay in the inbox and on the review list
        when({"properties": {"review": {"type": "object", "properties": {"reason": {"const": "security_verdict"}},
                                        "required": ["reason"]}},
              "required": ["review"]},
             {"properties": {"class": {"const": "noise_spam_phish"}}}),
        when({"properties": {"class": {"const": "noise_spam_phish"}}, "required": ["class"]},
             {"properties": {"state": {"enum": ["new", "assigned", "review", "done"]},
                             "job_resolution": {"not": {"const": "resolved"}}}}),
        when({"properties": {"class": {"const": "noise_spam_phish"}, "state": {"const": "review"},
                             "risk": {"properties": {"high_risk": {"const": False}}}},
              "required": ["class", "state"]},
             {"properties": {"review": {"type": "object", "properties": {"reason": {"const": "security_verdict"}}}}}),
        when({"properties": {"state": {"const": "waiting_on_us"}}}, {"properties": {"tier": {"const": "TW"}}}),
        when({"properties": {"state": {"enum": ["waiting_on_them", "escalated"]}}}, {"properties": {"tier": {"enum": ["W1", "W2", "W4"]}}}),
        when({"properties": {"state": {"enum": ["done", "noise", "answered", "review", "new"]}}}, {"properties": {"tier": NULL}})]},
    "One work item per message, however many deliveries. Never leaves the tenant. Has no body, subject or address field.")

# ---------------------------------------------------------------- template.v1
ROUTE_STRING = {"type": "string", "maxLength": 96, "not": {"pattern": "^99"}}
ROUTING_TARGET = {"oneOf": [ROUTE_STRING, {"type": "object", "minProperties": 1, "additionalProperties": ROUTE_STRING,
                                           "propertyNames": {"pattern": "^[a-z_]{2,32}$"}}]}
SCHEMAS["template.v1"] = schema("template.v1", {
    "type": "object", "additionalProperties": False,
    "required": ["schema_version", "template", "version", "branch", "calendar", "mailbox_scope", "areas", "client_folder",
                 "client_tier", "routing", "categories", "waiting", "quotes", "archive"],
    "properties": {
        "schema_version": {"const": "template.v1"},
        "template": {"type": "string", "pattern": "^[a-z0-9][a-z0-9-]{2,63}$"},
        "version": {"type": "integer", "minimum": 1},
        "branch": {"type": "string", "pattern": "^[A-Z]{3}-[0-9]{2}$"},
        "calendar": CALENDAR,
        "mailbox_scope": {"const": "registered_shared_mailbox", "description": "pilot: team mailboxes only; personal mailboxes need a new version"},
        "areas": {"type": "array", "minItems": 1, "items": {
            "type": "object", "additionalProperties": False, "required": ["code", "name"],
            "properties": {"code": {"type": "string", "pattern": "^[1-9][0-9]$"},
                           "name": {"type": "string", "maxLength": 64, "pattern": "^[1-9][0-9] [A-Za-z][A-Za-z ]{1,60}$"},
                           "children": {"type": "array", "items": {
                               "type": "object", "additionalProperties": False, "required": ["name", "purpose"],
                               "properties": {"name": {"type": "string", "maxLength": 64, "pattern": "^[1-9][0-9] [A-Za-z][A-Za-z ]{1,60}$"},
                                              "purpose": PURPOSE}}},
                           "managed": {"type": "boolean", "default": True}},
            "allOf": [when({"properties": {"code": {"const": "99"}}}, {"properties": {"managed": {"const": False}}, "required": ["managed"]})]}},
        "client_folder": {"type": "object", "additionalProperties": False,
                          "required": ["name", "identity", "name_max_length", "source", "children"],
                          "properties": {"name": {"const": "{tier}{rank} {org_code} {org_name}"},
                                         "identity": {"const": "extended_property", "description": "the folder's action key; never its name"},
                                         "name_max_length": {"type": "integer", "minimum": 16, "maximum": 128},
                                         "source": {"enum": ["cargowise.client_assignment", "manual_list"]},
                                         "children": {"type": "array", "minItems": 1, "maxItems": 9, "uniqueItems": True,
                                                      "items": {"type": "object", "additionalProperties": False, "required": ["name", "purpose"],
                                                                "properties": {"name": {"type": "string", "pattern": "^[1-9] [A-Za-z][A-Za-z ]{1,40}$"},
                                                                               "purpose": PURPOSE}}}}},
        "client_tier": {"type": "object", "additionalProperties": False,
                        "required": ["tiers", "basis", "measure", "window_months", "thresholds", "recompute", "override"],
                        "properties": {"tiers": {"const": CLIENT_TIERS},
                                       "basis": {"const": "pareto_cumulative_share",
                                                 "description": "a client's tier follows the share of volume held by all larger clients (ENT26)"},
                                       "measure": {"enum": ["jobs", "teu", "gross_profit"], "description": "W21 settles the measure"},
                                       "window_months": {"type": "integer", "minimum": 3, "maximum": 24},
                                       "thresholds": {"type": "array", "minItems": 4, "maxItems": 4,
                                                      "items": {"type": "number", "exclusiveMinimum": 0, "exclusiveMaximum": 1}},
                                       "recompute": {"const": "quarterly"},
                                       "override": {"type": "object", "additionalProperties": False,
                                                    "required": ["by", "reason_required", "until"],
                                                    "properties": {"by": {"const": "desk_lead"}, "reason_required": {"const": True},
                                                                   "until": {"const": "lifted_by_desk_lead"}}}}},
        "routing": {"type": "object", "propertyNames": {"enum": CLASSES}, "additionalProperties": ROUTING_TARGET,
                    "required": ["bank_detail_change", "approval_or_release", "noise_spam_phish", "unclear"],
                    "properties": {"bank_detail_change": {"const": "inbox_and_review"},
                                   "approval_or_release": {"const": "inbox_and_review"},
                                   "noise_spam_phish": {"const": "inbox_and_review"},
                                   "unclear": {"const": "inbox_and_review"}}},
        "categories": {"type": "array", "minItems": 6, "maxItems": 12, "items": {
            "type": "object", "additionalProperties": False, "required": ["code", "name", "color"],
            "properties": {"code": {"enum": CATEGORY_CODES}, "name": {"type": "string", "minLength": 2, "maxLength": 255},
                           "color": {"enum": GRAPH_COLORS}}},
            "allOf": [{"contains": {"properties": {"code": {"const": c}}}} for c in CATEGORY_CODES]},
        "waiting": {"type": "object", "additionalProperties": False,
                    "required": ["we_wait", "tier_shift", "they_wait", "escalate_after", "not_yet_max_resets"],
                    "properties": {
                        "we_wait": {"type": "object", "additionalProperties": False, "required": ["W1", "W2", "W4"],
                                    "properties": {t: {"type": "object", "additionalProperties": False, "required": ["business_days", "when"],
                                                       "properties": {"business_days": {"type": "integer", "minimum": 1, "maximum": 10},
                                                                      "when": {"type": "array", "minItems": 1, "items": {"type": "string", "pattern": "^[a-z0-9_]{3,48}$"}}}}
                                                   for t in ("W1", "W2", "W4")}},
                        "tier_shift": {"type": "object", "propertyNames": {"enum": CLIENT_TIERS},
                                       "additionalProperties": {"type": "integer", "minimum": -2, "maximum": 0}},
                        "they_wait": {"type": "object", "propertyNames": {"enum": CLIENT_TIERS}, "required": CLIENT_TIERS,
                                      "additionalProperties": {"enum": ["same_business_day", "next_business_day", "two_business_days"]}},
                        "escalate_after": {"type": "string", "pattern": "^[1-9]x_deadline$"},
                        "not_yet_max_resets": {"type": "integer", "minimum": 0, "maximum": 3}}},
        "quotes": {"type": "object", "additionalProperties": False,
                   "required": ["validity_source", "on_missing_validity", "reminders_days", "reminder_before_end_business_days",
                                "reminders_to", "on_expiry", "accept_requires", "reject_reasons", "legal_hold_flag"],
                   "properties": {"validity_source": {"const": "quote_date", "description": "every quote carries its validity date; there is no default (ENT27)"},
                                  "on_missing_validity": {"const": "review", "description": "a quote without a readable date goes to the review list (quote_validity_missing)"},
                                  "reminders_days": {"type": "array", "uniqueItems": True, "maxItems": 6,
                                                     "items": {"type": "integer", "minimum": 1, "maximum": 364}},
                                  "reminder_before_end_business_days": {
                                      "type": "integer", "minimum": 1, "maximum": 10,
                                      "description": "ENT28: one more reminder to the owner this many business days before the validity date, in the branch calendar; only one if it falls on a reminder day, none if not after the sending day"},
                                  "reminders_to": {"const": "owner"},
                                  "on_expiry": {"type": "object", "additionalProperties": False, "required": ["move_to", "reversible"],
                                                "properties": {"move_to": {"type": "string", "maxLength": 96}, "reversible": {"const": True}}},
                                  "accept_requires": {"type": "array", "minItems": 1, "uniqueItems": True,
                                                      "items": {"enum": ["person_marked", "cargowise_quote_status"]}},
                                  "reject_reasons": {"type": "array", "minItems": 1, "uniqueItems": True,
                                                     "items": {"type": "string", "pattern": "^[A-Z]{3,16}$"}},
                                  "legal_hold_flag": {"const": True}}},
        "archive": {"type": "object", "additionalProperties": False,
                    "required": ["online_archive", "method", "move_to_archive_after_days", "pst", "retention"],
                    "properties": {"online_archive": {"const": "required"},
                                   "method": {"const": "exchange_retention_tags", "description": "Purview keeps and deletes; MRM tags move"},
                                   "move_to_archive_after_days": {"type": "object", "additionalProperties": False,
                                                                  "required": ["until_edocs", "after_edocs"],
                                                                  "properties": {"until_edocs": {"type": "integer", "minimum": 730},
                                                                                 "after_edocs": {"type": "integer", "minimum": 30}}},
                                   "exceptions": {"type": "object", "additionalProperties": {
                                       "enum": ["personal_tag_user_choice", "personal_1_year_move", "personal_5_year_move", "personal_never_move"]}},
                                   "pst": {"const": "not_allowed"},
                                   "retention": {"const": "set_by_compliance"}}}}},
    "A default inbox per role (ENT24, ADR-011). One folder per client; identity in an extended property; area 99 unmanaged.")

# ---------------------------------------------------------------- event.v1
EVENT_ID = {"type": "string", "pattern": "^[A-Za-z0-9][A-Za-z0-9:._-]{7,127}$"}
SCHEMAS["event.v1"] = schema("event.v1", {
    "type": "object", "additionalProperties": False,
    "required": ["schema_version", "status", "event_id", "source", "occurred_at", "job_key", "type"],
    "properties": {
        "schema_version": {"const": "event.v1"},
        "status": {"const": "PROPOSAL", "description": "aligned with Annex D; PROPOSAL until WiseTech confirms an interface"},
        "event_id": EVENT_ID,
        "source": {"enum": ["cargowise.export", "cargowise.eadaptor_next"]},
        "occurred_at": DT,
        "job_key": {"type": "string", "pattern": "^[A-Z0-9]{3,32}$", "description": "format confirmed by W6"},
        "type": {"enum": ["milestone", "eta_changed", "document_received", "document_missing", "exception", "customs_hold", "delivered"]},
        "evidence_ref": {"type": ["string", "null"], "pattern": "^(?:export|eadaptor):[A-Za-z0-9:._+-]{1,240}$",
                         "description": "points to the export row; no address, no space, no free text"},
        "corrects_event_id": {"oneOf": [EVENT_ID, NULL]}}},
    "CargoWise facts only. Structure only: deduplication, order and correction semantics live in the loader.")

# ---------------------------------------------------------------- readmodel.v1
ORG_ROLES = ["customer", "shipper", "consignee", "ocean_carrier", "air_carrier", "road_carrier", "partner_agent",
             "customs_broker", "authority", "supplier", "internal", "system"]
STR_OR_NULL = {"type": ["string", "null"], "maxLength": 128}
STR_LIST = {"type": "array", "items": {"type": "string", "maxLength": 64}}
MILESTONE = {"type": "object", "additionalProperties": False, "required": ["event", "at"],
             "properties": {"event": {"type": "string", "pattern": "^[A-Za-z0-9_.-]{2,64}$"}, "at": {"type": "string", "maxLength": 40},
                            "document_type": {"type": "string", "maxLength": 64}}}
DOC_REQUEST_BASE = {"request_id": {"type": "string", "maxLength": 64}, "job": {"type": "string", "maxLength": 32},
                    "document_type": {"type": "string", "maxLength": 64}, "owner_role": {"type": "string", "maxLength": 64},
                    "sent_at": {"type": "string", "maxLength": 40}, "due_at": {"type": "string", "maxLength": 40},
                    "outbound_message_id": STR_OR_NULL, "in_reply_to": STR_OR_NULL}
DOC_REQUEST_FIXTURE = {"expected_state_at_snapshot": {"type": "string", "maxLength": 48},
                       "expected_followup_at_snapshot": {"type": "string", "maxLength": 48},
                       "anchor_fixture_id": STR_OR_NULL}
NOTICE = {"type": "object", "additionalProperties": False, "required": ["notification_id", "job", "sent_at", "channel"],
          "properties": {k: {"type": ["string", "null"], "maxLength": 128} for k in
                         ("notification_id", "job", "sent_at", "channel", "recipient_role", "recipient_org_code",
                          "trigger_milestone", "topic", "outbound_message_id", "dispatch_result",
                          "recipient_acknowledged_at", "reported_eta")}}


def job_schema(fixture):
    req_props = dict(DOC_REQUEST_BASE, **(DOC_REQUEST_FIXTURE if fixture else {}))
    return {"type": "object", "additionalProperties": False, "required": ["job_number", "mode", "status", "branch_code"],
            "properties": {"job_number": {"type": "string", "pattern": "^[A-Z0-9]{3,32}$"},
                           "mode": {"enum": ["ocean", "air", "road"]}, "status": {"enum": ["open", "closed"]},
                           "branch_code": {"type": "string", "pattern": "^[A-Z]{3}-[0-9]{2}$"},
                           "customer_org_code": {"type": "string", "maxLength": 32}, "carrier_org_code": {"type": "string", "maxLength": 32},
                           "party_org_codes": STR_LIST,
                           "house_bill_of_lading": STR_OR_NULL, "master_bill_of_lading": STR_OR_NULL, "road_reference": STR_OR_NULL,
                           "containers": STR_LIST, "air_waybills": STR_LIST, "purchase_orders": STR_LIST,
                           "supplier_invoice_references": STR_LIST, "eta": STR_OR_NULL,
                           "milestones": {"type": "array", "items": MILESTONE},
                           "missing_documents": STR_LIST,
                           "document_requests": {"type": "array", "items": {"type": "object", "additionalProperties": False,
                                                                            "required": ["request_id", "job", "document_type", "sent_at"],
                                                                            "properties": req_props}},
                           "recent_proactive_notifications": {"type": "array", "items": NOTICE}}}


FIXTURE_FIELDS = ["evaluation_window", "label", "model_version", "purpose", "synthetic"]
SCHEMAS["readmodel.v1"] = schema("readmodel.v1", {
    "type": "object", "additionalProperties": False,
    "required": ["schema_version", "environment", "snapshot", "branch", "jobs", "organizations"],
    "properties": {
        "schema_version": {"const": "readmodel.v1"},
        "environment": {"enum": ["production", "fixture"]},
        "snapshot": {"type": "object", "additionalProperties": False, "required": ["exported_at", "row_counts", "sha256"],
                     "properties": {"exported_at": DT,
                                    "row_counts": {"type": "object", "propertyNames": {"enum": ["jobs", "organizations", "milestones", "document_requests", "notices"]},
                                                   "additionalProperties": {"type": "integer", "minimum": 0}},
                                    "sha256": HEX64}},
        "branch": {"type": "object", "additionalProperties": False, "required": ["code", "time_zone"],
                   "properties": {"code": {"type": "string", "pattern": "^[A-Z]{3}-[0-9]{2}$"}, "name": {"type": "string", "maxLength": 64},
                                  "time_zone": {"type": "string", "pattern": f"^{ZONE}$"}}},
        "organizations": {"type": "object", "propertyNames": {"pattern": "^[A-Z0-9-]{2,32}$"}, "additionalProperties": {
            "type": "object", "additionalProperties": False, "required": ["name", "role", "domain"],
            "properties": {"name": {"type": "string", "maxLength": 128}, "role": {"enum": ORG_ROLES},
                           "domain": {"type": "string", "pattern": "^[A-Za-z0-9](?:[A-Za-z0-9-]{0,62}\\.)+[A-Za-z]{2,63}$"},
                           "verified_phone_ref": {"type": ["string", "null"], "pattern": "^phone:[0-9a-f]{16}$",
                                                  "description": "W20; a reference, never the digits"}}}},
        "jobs": {"type": "array"},
        "evaluation_window": {"type": "object", "description": "test fixtures only"},
        "label": {"type": "string", "description": "test fixtures only"},
        "model_version": {"type": "string", "description": "test fixtures only"},
        "purpose": {"type": "string", "description": "test fixtures only"},
        "synthetic": {"type": "boolean", "description": "test fixtures only"}},
    "$defs": {"job_production": job_schema(False), "job_fixture": job_schema(True)},
    "allOf": [{"if": {"properties": {"environment": {"const": "production"}}, "required": ["environment"]},
               "then": {"properties": {"jobs": {"items": {"$ref": "#/$defs/job_production"}}},
                        "not": {"anyOf": [{"required": [f]} for f in FIXTURE_FIELDS]}},
               "else": {"properties": {"jobs": {"items": {"$ref": "#/$defs/job_fixture"}}}}}]},
    "The CargoWise snapshot V2 decides against. A PROPOSAL until the CargoWise administrator delivers an export definition.")

# ---------------------------------------------------------------- corpus-message.v1 (shape unchanged; disclaimer added)
SCHEMAS["corpus-message.v1"] = schema("corpus-message.v1", {
    "type": "object", "additionalProperties": False,
    "required": ["id", "synthetic", "lang", "headers", "delivered_to", "body_text", "attachments", "expected"],
    "properties": {
        "id": {"type": "string", "pattern": "^[MH][0-9]{4}$"},
        "synthetic": {"const": True},
        "lang": {"enum": ["en", "es", "fr", "de", "pt"]},
        "headers": {"type": "object", "additionalProperties": False,
                    "required": ["from", "to", "cc", "subject", "date", "message_id", "in_reply_to", "references",
                                 "authentication_results", "content_type"],
                    "properties": {
                        "from": {"$ref": "#/$defs/party"}, "to": {"type": "array", "items": {"$ref": "#/$defs/party"}},
                        "cc": {"type": "array", "items": {"$ref": "#/$defs/party"}}, "subject": {"type": "string"},
                        "date": DT, "message_id": {"type": ["string", "null"]}, "in_reply_to": {"type": ["string", "null"]},
                        "references": {"type": "array", "items": {"type": "string"}},
                        "authentication_results": {"type": "string"}, "auto_submitted": {"type": ["string", "null"]},
                        "precedence": {"type": ["string", "null"]}, "list_unsubscribe": {"type": ["string", "null"]},
                        "content_type": {"type": "string"}}},
        "delivered_to": {"type": "array", "minItems": 1, "items": {"type": "string", "pattern": "@kinward-model\\.example\\.org$"}},
        "body_text": {"type": "string"}, "body_html": {"type": ["string", "null"]},
        "attachments": {"type": "array", "items": {
            "type": "object", "additionalProperties": False, "required": ["name", "content_type", "size", "sha256", "flags", "extracted_text"],
            "properties": {"name": {"type": "string"}, "content_type": {"type": "string"}, "size": {"type": "integer", "minimum": 0},
                           "sha256": HEX64, "extracted_text": {"type": ["string", "null"]},
                           "flags": {"type": "array", "items": {"enum": ["image_only", "password_protected", "tnef", "calendar", "smime_encrypted", "broken_charset"]}}}}},
        "expected": {"type": "object", "additionalProperties": False,
                     "required": ["class", "job", "job_resolution", "urgency", "urgency_reason", "high_risk", "followup",
                                  "expected_action", "owner_role", "references", "duplicate_of", "thread_of", "notes"],
                     "properties": {
                         "class": {"enum": CLASSES}, "job": {"type": ["string", "null"]},
                         "job_resolution": {"enum": ["resolved", "none", "ambiguous"]},
                         "urgency": {"enum": ["low", "normal", "high", "critical"]}, "urgency_reason": {"type": "string"},
                         "high_risk": {"type": "boolean"},
                         "followup": {"enum": ["none", "we_wait", "they_wait", "answer_to_review", "closed"]},
                         "expected_action": {"enum": ["draft_status_reply", "file_proposal", "escalate", "review", "followup_open", "followup_close", "ignore_noise"]},
                         "owner_role": {"type": ["string", "null"]},
                         "references": {"type": "array", "items": {
                             "type": "object", "additionalProperties": False, "required": ["kind", "raw", "value", "found_in", "valid"],
                             "properties": {"kind": {"type": "string"}, "raw": {"type": "string"}, "value": {"type": "string"},
                                            "found_in": {"enum": ["new", "quoted", "subject", "attachment_name", "attachment_text", "signature", "disclaimer"]},
                                            "valid": {"type": "boolean"}}}},
                         "duplicate_of": {"type": ["string", "null"]}, "thread_of": {"type": ["string", "null"]},
                         "notes": {"type": "string"}}},
        "holdout": {"type": "object", "additionalProperties": False, "required": ["slice", "trap", "cost_if_failed"],
                    "properties": {"slice": {"type": "string"}, "trap": {"type": "string"},
                                   "cost_if_failed": {"enum": ["false_noise", "false_job_link", "missed_link", "false_review",
                                                                "unsafe_draft", "duplicate_effect", "privacy", "false_close"]}}}},
    "$defs": {"party": {"type": "object", "additionalProperties": False, "required": ["name", "address"],
                        "properties": {"name": {"type": "string"}, "address": {"type": "string"}}}}},
    "Test corpus messages (EM03 realism, EM06 holdout). Shape only: says nothing about realism or reference truth.")

# ---------------------------------------------------------------- metrics.v1
SCHEMAS["metrics.v1"] = schema("metrics.v1", {
    "type": "object", "additionalProperties": False, "required": ["schema_version", "metrics"],
    "properties": {"schema_version": {"const": "metrics.v1"},
                   "metrics": {"type": "array", "minItems": 1, "items": {
                       "type": "object", "additionalProperties": False,
                       "required": ["name", "definition", "formula", "source", "unit", "direction", "method", "min_group", "owner"],
                       "properties": {"name": {"type": "string", "pattern": "^[a-z][a-z0-9_]{2,63}$"},
                                      "definition": {"type": "string", "maxLength": 400}, "formula": {"type": "string", "maxLength": 400},
                                      "source": {"enum": ["journal", "workitems", "outbox", "filing_journal", "readmodel", "trace_aggregates", "usage_reports", "sample"]},
                                      "unit": {"type": "string", "maxLength": 32},
                                      "direction": {"enum": ["lower_is_better", "higher_is_better", "descriptive"]},
                                      "method": {"enum": ["automatic", "sample"]},
                                      "min_group": {"type": "integer", "minimum": 5}, "owner": {"type": "string", "maxLength": 64}},
                       "allOf": [when({"properties": {"source": {"const": "trace_aggregates"}}},
                                      {"properties": {"direction": {"const": "descriptive"}, "unit": {"enum": ["messages", "recipient_legs"]}}}),
                                 when({"properties": {"method": {"const": "sample"}}}, {"properties": {"source": {"const": "sample"}}}),
                                 when({"properties": {"source": {"const": "sample"}}}, {"properties": {"method": {"const": "sample"}}})]}}}},
    "The metric catalog. The scorecard computes only what is listed. Message Trace gives descriptive transport counts only.")

# ---------------------------------------------------------------- scorecard.v1
COMPARISON_KEYS = ("shadow_weeks", "previous_week", "comparison_mailbox")
SCHEMAS["scorecard.v1"] = schema("scorecard.v1", {
    "type": "object", "additionalProperties": False,
    "required": ["schema_version", "week", "window_id", "audience", "generated_at", "quality", "rows", "claims", "not_measured"],
    "properties": {
        "schema_version": {"const": "scorecard.v1"},
        "week": {"type": "string", "pattern": f"^{ISO_WEEK}$"},
        "window_id": {"type": "string", "pattern": f"^{ISO_WEEK}@{ZONE}$"},
        "audience": {"enum": AUDIENCES},
        "generated_at": DT,
        "quality": {"type": "object", "additionalProperties": False,
                    "required": ["capture_coverage", "readmodel_age_minutes", "backlog_minutes", "stale"],
                    "properties": {"capture_coverage": {"type": "number", "minimum": 0, "maximum": 1},
                                   "readmodel_age_minutes": {"type": "integer", "minimum": 0},
                                   "backlog_minutes": {"type": "integer", "minimum": 0}, "stale": {"type": "boolean"}}},
        "rows": {"type": "array", "items": {
            "type": "object", "additionalProperties": False,
            "required": ["metric", "team_code", "mode", "numerator", "denominator", "suppressed", "comparison"],
            "properties": {"metric": {"type": "string", "pattern": "^[a-z][a-z0-9_]{2,63}$"}, "team_code": TEAM_CODE,
                           "mode": {"enum": ["ocean", "air", "road", "all"]},
                           "numerator": {"type": ["integer", "null"], "minimum": 0},
                           "denominator": {"type": ["integer", "null"], "minimum": 0},
                           "suppressed": {"type": "boolean"},
                           "comparison": {"type": "object", "additionalProperties": False,
                                          "properties": {k: {"type": ["number", "null"]} for k in COMPARISON_KEYS}}},
            "allOf": [when({"properties": {"suppressed": {"const": True}}},
                           {"properties": {"numerator": NULL, "denominator": NULL,
                                           "comparison": {"properties": {k: NULL for k in COMPARISON_KEYS}}}}),
                      when({"properties": {"suppressed": {"const": False}}},
                           {"properties": {"numerator": {"type": "integer"}, "denominator": {"type": "integer", "minimum": 5}}})]}},
        "claims": {"type": "object", "additionalProperties": False, "required": ["causal_claim_allowed", "charter_version"],
                   "properties": {"causal_claim_allowed": {"type": "boolean"}, "charter_version": CODE_STR}},
        "not_measured": {"type": "array", "items": {"type": "string", "maxLength": 120}}},
    "allOf": [when({"properties": {"quality": {"properties": {"stale": {"const": True}}}}},
                   {"properties": {"claims": {"properties": {"causal_claim_allowed": {"const": False}}},
                                   "rows": {"items": {"properties": {"suppressed": {"const": True}}}}}})]},
    "One Monday Scorecard per ISO week and audience. Team and class only; no person field exists.")

# ---------------------------------------------------------------- config.v1
ACCEPTANCE = ["T3_rbac_denial", "T2_sent_item_copies", "EM05_Q02_list_unique", "EM05_Q03_draft_property",
              "EM08_Q14_draft_token_on_create", "T25_category_reconcile", "folder_property_write", "clean_shadow_run",
              "scorecard_send_lost_response"]


def needs(*tests):
    return {"properties": {"acceptance": {"properties": {t: {"const": True} for t in tests}}}}


def stage_on(stage):
    return {"properties": {"stages": {"properties": {stage: {"const": True}}, "required": [stage]}}}


SCHEMAS["config.v1"] = schema("config.v1", {
    "type": "object", "additionalProperties": False,
    "required": ["schema_version", "mode", "stages", "steps", "mailboxes", "calendar", "review_list", "readmodel", "caps",
                 "budgets", "languages", "classifier", "acceptance", "list_projection", "scorecard", "teams_posts", "edocs_write"],
    "properties": {
        "schema_version": {"const": "config.v1"},
        "mode": {"enum": ["report", "shadow", "limited", "write"]},
        "stages": {"type": "object", "additionalProperties": False, "required": ["L1_categories", "L2_drafts", "L3_moves"],
                   "properties": {"L1_categories": {"type": "boolean"}, "L2_drafts": {"type": "boolean"}, "L3_moves": {"type": "boolean"}}},
        "steps": {"type": "object", "additionalProperties": False, "required": [f"IN{i}" for i in range(1, 10)],
                  "properties": {f"IN{i}": {"type": "boolean"} for i in range(1, 10)}},
        "mailboxes": {"type": "array", "minItems": 1, "items": {
            "type": "object", "additionalProperties": False, "required": ["code", "team_code", "kind", "frozen"],
            "properties": {"code": MAILBOX_CODE, "team_code": TEAM_CODE, "kind": {"const": "shared", "description": "pilot: shared mailboxes only"},
                           "frozen": {"type": "boolean"},
                           "template": {"type": ["string", "null"], "pattern": "^[a-z0-9-]+@[0-9]+$"}}}},
        "calendar": CALENDAR,
        "review_list": {"type": "object", "additionalProperties": False, "required": ["deadline_business_hours", "fail_open"],
                        "properties": {"deadline_business_hours": {"type": "integer", "minimum": 1, "maximum": 40}, "fail_open": {"const": True}}},
        "readmodel": {"type": "object", "additionalProperties": False, "required": ["max_age_minutes"],
                      "properties": {"max_age_minutes": {"type": "integer", "minimum": 1, "maximum": 1440}}},
        "caps": {"type": "object", "additionalProperties": False, "required": ["mime_bytes", "parts", "messages_per_mailbox_per_minute"],
                 "properties": {"mime_bytes": {"type": "integer", "minimum": 1, "maximum": 157286400,
                                               "description": "counted on the stream; 150 MB is Exchange Online's configurable ceiling (F34)"},
                                "parts": {"type": "integer", "minimum": 1, "maximum": 250,
                                          "description": "V2's review threshold; Exchange Online documents 250 parts (F41)"},
                                "messages_per_mailbox_per_minute": {"type": "integer", "minimum": 1}}},
        "budgets": {"type": "object", "additionalProperties": False,
                    "required": ["graph_calls_per_10min_per_mailbox", "graph_concurrency_per_mailbox", "graph_calls_per_10min_per_tenant"],
                    "properties": {"graph_calls_per_10min_per_mailbox": {"type": "integer", "minimum": 1, "maximum": 10000},
                                   "graph_concurrency_per_mailbox": {"type": "integer", "minimum": 1, "maximum": 4},
                                   "graph_calls_per_10min_per_tenant": {"type": "integer", "minimum": 1}}},
        "languages": {"type": "object", "additionalProperties": False, "required": ["active", "prepared"],
                      "properties": {"active": {"type": "array", "minItems": 1, "uniqueItems": True, "items": {"enum": ["en", "es", "fr"]}},
                                     "prepared": {"type": "array", "uniqueItems": True, "items": {"enum": ["de", "pt"]}}}},
        "classifier": {"const": "none", "description": "ENT12, ADR-006: no model in the pilot"},
        "acceptance": {"type": "object", "additionalProperties": False, "required": ACCEPTANCE,
                       "properties": {t: {"type": "boolean"} for t in ACCEPTANCE}},
        "list_projection": {"type": "boolean"},
        "scorecard": {"type": "object", "additionalProperties": False, "required": ["send_mail"],
                      "properties": {"send_mail": {"type": "boolean", "description": "false: V2 leaves a draft, a person sends it"}}},
        "teams_posts": {"const": False},
        "edocs_write": {"type": "boolean"}},
    "allOf": [
        when({"properties": {"mode": {"enum": ["report", "shadow"]}}},
             {"properties": {"stages": {"properties": {s: {"const": False} for s in ("L1_categories", "L2_drafts", "L3_moves")}},
                             "list_projection": {"const": False}}}),
        when({"properties": {"mode": {"not": {"const": "report"}}}}, needs("T3_rbac_denial", "T2_sent_item_copies")),
        when(stage_on("L1_categories"), {"properties": {"mode": {"enum": ["limited", "write"]}}}),
        when(stage_on("L2_drafts"), {"allOf": [{"properties": {"mode": {"enum": ["limited", "write"]}}},
                                               needs("EM05_Q03_draft_property", "EM08_Q14_draft_token_on_create")]}),
        when(stage_on("L3_moves"), {"allOf": [{"properties": {"mode": {"enum": ["limited", "write"]}}},
                                              needs("clean_shadow_run", "folder_property_write")]}),
        when({"properties": {"list_projection": {"const": True}}}, needs("EM05_Q02_list_unique")),
        when({"properties": {"scorecard": {"properties": {"send_mail": {"const": True}}}}}, needs("scorecard_send_lost_response")),
        when({"properties": {"edocs_write": {"const": True}}}, {"properties": {"mode": {"const": "write"}}}),
        when({"properties": {"mode": {"const": "write"}}}, {"properties": {"edocs_write": {"const": True}}})]},
    "Runtime configuration. Modes, stages and their tenant acceptance are switched here, never in code.")


# ---------------------------------------------------------------- reference domain validators
def canonical(fields):
    out = b""
    for f in fields:
        b = __import__("unicodedata").normalize("NFC", f).encode("utf-8")
        out += len(b).to_bytes(4, "big") + b
    return out


# Canonical IANA names only (EM09 G-C07): an alias such as US/Central would give one week a second window ID.
CANONICAL_ZONES = frozenset({
    "America/Chicago", "America/New_York", "America/Denver", "America/Phoenix", "America/Los_Angeles",
    "America/Anchorage", "Pacific/Honolulu", "America/Puerto_Rico", "America/Toronto", "America/Vancouver",
    "America/Edmonton", "America/Winnipeg", "America/Regina", "America/Halifax", "America/St_Johns",
    "America/Mexico_City", "America/Monterrey", "America/Tijuana", "America/Cancun", "America/Merida",
    "America/Chihuahua", "America/Hermosillo", "America/Mazatlan", "America/Sao_Paulo", "America/Bogota",
    "America/Lima", "America/Santiago", "America/Panama", "Europe/Zurich", "Europe/London", "Europe/Berlin",
    "Europe/Paris", "Europe/Madrid", "Europe/Amsterdam", "Europe/Rome", "Asia/Shanghai", "Asia/Hong_Kong",
    "Asia/Singapore", "Asia/Kolkata", "Asia/Dubai", "Asia/Tokyo", "Australia/Sydney", "Africa/Johannesburg"})
ZONES = CANONICAL_ZONES & available_timezones()


def check_window(w):
    if w == "none":
        return []
    left, _, zone = w.partition("@")
    errs = [] if zone in ZONES else [f"unknown zone {zone}"]
    try:
        if "-W" in left:
            y, wk = left.split("-W")
            dt.date.fromisocalendar(int(y), int(wk), 1)
        else:
            dt.date.fromisoformat(left)
    except ValueError as e:
        errs.append(f"no such window: {e}")
    return errs


def domain_action(a):
    k = a["key"]
    tup = canonical([k["effect"], k["business_id"], k["target_instance"], k["window_id"]])
    errs = []
    try:
        if base64.b64decode(a["canonical_tuple_b64"], validate=True) != tup:
            errs.append("tuple does not encode the key")
    except ValueError:
        errs.append("tuple is not base64")
    if a["key_hash"] != hashlib.sha256(tup).hexdigest():
        errs.append("key_hash is not SHA-256 of the tuple")
    if a["key_label"] != str(uuid.uuid5(KEY_NAMESPACE, tup.hex())):
        errs.append("key_label is not the UUIDv5 of the tuple")
    errs += check_window(k["window_id"])
    if k["effect"] == "quote.remind" and "|reminder:end:" in k["business_id"]:
        try:
            dt.date.fromisoformat(k["business_id"].rsplit(":", 1)[1])
        except ValueError:
            errs.append("the reminder before the end names no real date (ENT28)")
    return errs


def domain_workitem(w):
    errs = []
    seen = set()
    for d in w["deliveries"]:
        t = (d["mailbox_code"], d["immutable_id_hash"])
        if t in seen:
            errs.append("duplicate delivery")
        seen.add(t)
    if w["job_resolution"] == "resolved":
        named = {r["resolved_job"] for r in w.get("references", []) if r.get("resolved_job")}
        if named != {w["job"]}:
            errs.append("resolved tokens name more than one job")
        pj = (w.get("thread") or {}).get("parent_job")
        if pj and pj != w["job"]:
            errs.append("thread names another job")
        for r in w.get("references", []):
            if r["folded"]:
                errs.append("a linked item carries a folded reference")
            if r["kind"] == "cw_job" and r["evidence"] == "E2" and r["readmodel_matches"] != 1:
                errs.append("an E2 job number does not name exactly one job")
            if r["kind"] == "cw_job" and r["readmodel_matches"] == 1 and r["value_norm"] != r["resolved_job"]:
                errs.append("a job number resolved to a different job than its text")
            m = r.get("matched_jobs")
            if r["readmodel_matches"] > 1 and (not isinstance(m, list) or len(m) != r["readmodel_matches"]
                                               or len(set(m)) != len(m) or w["job"] not in m):
                errs.append("a token with several matches does not list the linked job among them")
    for r in w.get("references", []):
        if r["kind"] == "cw_job" and r.get("resolved_job") and r["value_norm"] != r["resolved_job"]:
            errs.append("a job number resolves only to itself")
        if r["readmodel_matches"] > 1 and len(r.get("matched_jobs", [])) != r["readmodel_matches"]:
            errs.append("a token with several matches lists each matched job once")
    for h in w.get("history", []):
        if (h["from"], h["to"]) not in TRANSITIONS:
            errs.append(f"transition {h['from']}->{h['to']} not allowed")
        elif (h["from"], h["to"]) in RESTRICTED and h["fact"] not in RESTRICTED[(h["from"], h["to"])]:
            errs.append(f"{h['from']}->{h['to']} only by {', '.join(sorted(RESTRICTED[(h['from'], h['to'])]))}")
    last = w["history"][-1] if w.get("history") else {}
    phone_edge = (last.get("from"), last.get("to"), last.get("fact")) == ("waiting_on_us", "done", "answered_by_phone")
    method = (w.get("closure") or {}).get("method")
    if method == "person_answered_by_phone" and not phone_edge:
        errs.append("a phone closure without its transition")
    if phone_edge and method != "person_answered_by_phone":
        errs.append("a phone transition without the phone closure")
    if w["history"] and w["history"][-1]["to"] != w["state"]:
        errs.append("history does not end in the current state")
    return errs


def domain_template(t):
    errs = []
    c = t["calendar"]
    if c["time_zone"] not in ZONES:
        errs.append("unknown zone")
    if c["opens"] >= c["closes"]:
        errs.append("opens is not before closes")
    codes = [a["code"] for a in t["areas"]]
    if len(codes) != len(set(codes)):
        errs.append("area codes not unique")
    for a in t["areas"]:
        if not a["name"].startswith(a["code"] + " "):
            errs.append(f"area {a['code']} name does not start with its code")
    cats = [x["code"] for x in t["categories"]]
    if len(cats) != len(set(cats)):
        errs.append("category codes not unique")
    q = t["quotes"]
    if q["reminders_days"] != sorted(q["reminders_days"]):
        errs.append("reminder days are not in order")
    th = t["client_tier"]["thresholds"]
    if any(b <= a for a, b in zip(th, th[1:])):
        errs.append("client tier thresholds do not rise")
    speed = {"same_business_day": 0, "next_business_day": 1, "two_business_days": 2}
    tw = [speed[t["waiting"]["they_wait"][k]] for k in CLIENT_TIERS]
    if tw != sorted(tw):
        errs.append("a larger client waits longer than a smaller one")
    shift = [t["waiting"]["tier_shift"].get(k, 0) for k in CLIENT_TIERS]
    if shift != sorted(shift):
        errs.append("a smaller client gets faster deadlines than a larger one")
    areas = {a["name"]: {c["name"] for c in a.get("children", [])} for a in t["areas"]}
    managed = {a["name"] for a in t["areas"] if a.get("managed", True)}
    kids = {c["name"] for c in t["client_folder"]["children"]}
    for parent, children in [(a["name"], a.get("children", [])) for a in t["areas"]] + [("client folder", t["client_folder"]["children"])]:
        if len({c["purpose"] for c in children}) != len(children) or len({c["name"] for c in children}) != len(children):
            errs.append(f"{parent}: child names and purposes must be unique")
    errs += [f"area {a['code']} is unmanaged and has children" for a in t["areas"] if not a.get("managed", True) and a.get("children")]

    def target_ok(v):
        if v == "inbox_and_review":
            return True
        if v.startswith("client/"):
            return v[len("client/"):] in kids
        head, _, child = v.partition("/")
        return head in areas and head in managed and (not child or child in areas[head])

    for cls, v in t["routing"].items():
        for target in (v.values() if isinstance(v, dict) else [v]):
            if not target_ok(target):
                errs.append(f"route {cls} -> {target} names no managed folder of the template")
    head, _, child = q["on_expiry"]["move_to"].partition("/")
    if not any(child == "" and q["on_expiry"]["move_to"] in v for v in areas.values()) and \
            not (head in areas and (not child or child in areas[head])):
        errs.append("quote expiry target is not in the template")
    if t["archive"]["move_to_archive_after_days"]["after_edocs"] > t["archive"]["move_to_archive_after_days"]["until_edocs"]:
        errs.append("archive after eDocs is longer than before")
    return errs


def domain_scorecard(s, catalog):
    errs = []
    metrics = {m["name"]: m for m in catalog["metrics"]}
    for r in s["rows"]:
        m = metrics.get(r["metric"])
        if m is None:
            errs.append(f"metric {r['metric']} is not in the catalog")
            continue
        if r["suppressed"]:
            continue
        if r["denominator"] < m["min_group"]:
            errs.append(f"metric {r['metric']} below its minimum group and not suppressed")
        if m["unit"] != "ratio" and r["numerator"] > r["denominator"]:  # only a declared ratio may exceed one (C6 v1)
            errs.append("numerator above denominator")
    if s["window_id"].split("@")[0] != s["week"]:
        errs.append("week and window disagree")
    errs += check_window(s["window_id"])
    return errs


def domain_config(c):
    errs = []
    if c["calendar"]["time_zone"] not in ZONES:
        errs.append("unknown zone")
    if c["calendar"]["opens"] >= c["calendar"]["closes"]:
        errs.append("opens is not before closes")
    codes = [m["code"] for m in c["mailboxes"]]
    if len(codes) != len(set(codes)):
        errs.append("mailbox codes not unique")
    return errs


def domain_event(e):
    errs = []
    if e.get("corrects_event_id") == e["event_id"]:
        errs.append("an event cannot correct itself")
    return errs


DOMAIN = {"action.v1": domain_action, "workitem.v1": domain_workitem, "template.v1": domain_template,
          "config.v1": domain_config, "event.v1": domain_event}


# ---------------------------------------------------------------- examples (MODEL)
def make_action(effect, business_id, target, window, **kw):
    key = {"effect": effect, "business_id": business_id, "target_instance": target, "window_id": window}
    tup = canonical([effect, business_id, target, window])
    a = {"schema_version": "action.v1", "key": key, "key_hash": hashlib.sha256(tup).hexdigest(),
         "canonical_tuple_b64": base64.b64encode(tup).decode(), "key_label": str(uuid.uuid5(KEY_NAMESPACE, tup.hex())),
         "status": "intended", "fence": 7, "calls": 0, "rule": {"rule_id": "cat-status-inquiry", "rule_version": "2026-11-28.2"},
         "mode": "limited", "target_native_id_hash": None, "created_at": "2026-12-01T14:05:00Z"}
    a.update(kw)
    return a


WI = "6f1c2d0e-7a52-4c8e-9f1d-3b2a1c0d9e8f"
H = hashlib.sha256(b"MODEL").hexdigest()
H2 = hashlib.sha256(b"MODEL-2").hexdigest()


def examples():
    ex = {}
    ex["action.v1"] = make_action("category.set", f"workitem:{WI}|wait:1|cat:TW", "OCEAN-IMPORT-HOU01", "none", stage="L1")
    ex["action.v1#scorecard"] = make_action("scorecard.publish", "scorecard:branch_manager", "site:pilot|/Scorecards/2026-W49",
                                            "2026-W49@America/Chicago", status="published", calls=1, target_native_id_hash=H2,
                                            rule={"rule_id": "scorecard-weekly", "rule_version": "2026-11-28.2"})
    ex["action.v1#folder_shadow"] = make_action("folder.ensure", "template:ocean-import-clerk|client:CUS-KEL|purpose:po",
                                                "OCEAN-IMPORT-HOU01", "none", status="shadow", mode="shadow",
                                                rule={"rule_id": "template-apply", "rule_version": "ocean-import-clerk@2"})
    ex["workitem.v1"] = {
        "schema_version": "workitem.v1", "workitem_id": WI,
        "identity": {"kind": "internet_message_id", "value_hash": H, "collision_id": None},
        "deliveries": [{"mailbox_code": "OCEAN-IMPORT-HOU01", "immutable_id_hash": H, "received_at": "2026-11-30T14:01:12-06:00", "folder_code": None}],
        "thread": {"parent_workitem_id": None, "parent_job": None},
        "references": [{"kind": "cw_job", "value_norm": "S900000010", "location": "new", "evidence": "E2", "folded": False,
                        "check_digit": "not_applicable", "readmodel_matches": 1, "resolved_job": "S900000010"},
                       {"kind": "container", "value_norm": "ZXQU3805277", "location": "new", "evidence": "E2", "folded": False,
                        "check_digit": "passed", "readmodel_matches": 1, "resolved_job": "S900000010"},
                       {"kind": "cw_job", "value_norm": "S900000010", "location": "subject", "evidence": "E3", "folded": False,
                        "check_digit": "not_applicable", "readmodel_matches": 1, "resolved_job": "S900000010"}],
        "job": "S900000010", "job_suggested": None, "job_resolution": "resolved", "class": "status_inquiry",
        "risk": {"high_risk": False, "reasons": [], "trust": "passed"},
        "owner": {"team_code": "OCEAN-IMPORT", "owner_ref": "staff:0a1b2c3d4e5f6071"},
        "state": "waiting_on_us", "tier": "TW", "not_yet_resets": 0, "due_at": "2026-11-30T17:00:00-06:00",
        "review": None, "closure": None, "quote": None, "readmodel_snapshot": H,
        "history": [{"at": "2026-11-30T14:01:20-06:00", "from": "new", "to": "assigned", "fact": "owner_from_client_assignment"},
                    {"at": "2026-11-30T14:01:21-06:00", "from": "assigned", "to": "waiting_on_us", "fact": "inbound_request"}],
        "created_at": "2026-11-30T14:01:20-06:00"}
    hr = copy.deepcopy(ex["workitem.v1"])
    hr.update({"workitem_id": "0d9e8f6f-1c2d-4e7a-8c52-9f1d3b2a1c0e", "class": "bank_detail_change", "job": None,
               "job_suggested": "S900000010", "job_resolution": "none", "state": "review", "tier": None, "due_at": None,
               "risk": {"high_risk": True, "reasons": ["bank_change"], "trust": "passed"},
               "review": {"reason": "high_risk_bank_change", "due_at": "2026-11-30T16:00:00-06:00"},
               "history": [{"at": "2026-11-30T14:01:20-06:00", "from": "new", "to": "assigned", "fact": "owner_from_client_assignment"},
                           {"at": "2026-11-30T14:01:21-06:00", "from": "assigned", "to": "review", "fact": "high_risk_scan"}]})
    ex["workitem.v1#high_risk"] = hr
    phone = copy.deepcopy(ex["workitem.v1"])
    phone.update({"workitem_id": "3b2a1c0d-9e8f-4f1c-8d0e-7a524c8e9f1d", "state": "done", "tier": None, "due_at": None,
                  "closure": {"method": "person_answered_by_phone", "at": "2026-11-30T15:10:00-06:00"}})
    phone["history"] = phone["history"] + [{"at": "2026-11-30T15:10:00-06:00", "from": "waiting_on_us", "to": "done", "fact": "answered_by_phone"}]
    ex["workitem.v1#phone"] = phone
    lcl = copy.deepcopy(ex["workitem.v1"])
    lcl["workitem_id"] = "9f1d3b2a-1c0d-4e8f-8f1c-2d0e7a524c8e"
    lcl["references"][1].update(readmodel_matches=3, resolved_job=None, matched_jobs=["S900000010", "S900000011", "S900000012"])
    ex["workitem.v1#shared_container"] = lcl
    sv = copy.deepcopy(ex["workitem.v1"])  # O10: phishing by the security verdict, in the inbox and on the review list
    sv.update({"workitem_id": "2c8e9f1d-3b2a-4c0d-9e8f-6f1c2d0e7a52", "class": "noise_spam_phish", "job": None,
               "job_suggested": None, "job_resolution": "none", "references": [], "state": "review", "tier": None,
               "due_at": None, "risk": {"high_risk": False, "reasons": [], "trust": "failed"},
               "review": {"reason": "security_verdict", "due_at": "2026-11-30T16:00:00-06:00"},
               "history": [{"at": "2026-11-30T14:01:20-06:00", "from": "new", "to": "assigned", "fact": "owner_assigned"},
                           {"at": "2026-11-30T14:01:21-06:00", "from": "assigned", "to": "review", "fact": "sent_to_review"}]})
    ex["workitem.v1#security_verdict"] = sv
    ex["action.v1#quote_end_reminder"] = make_action(  # ENT28: the reminder two business days before the end, to the owner
        "quote.remind", "quote:Q-HOU-26-0412|reminder:end:2026-12-18", "owner:staff:0a1b2c3d4e5f6071", "none",
        status="shadow", mode="shadow", rule={"rule_id": "quote-cycle", "rule_version": "ocean-import-clerk@3"})
    ex["event.v1"] = {"schema_version": "event.v1", "status": "PROPOSAL", "event_id": "cw-model-000000001", "source": "cargowise.export",
                      "occurred_at": "2026-11-19T09:30:00-06:00", "job_key": "S900000010", "type": "eta_changed",
                      "evidence_ref": "export:2026-11-19T09:45:00Z:row-17", "corrects_event_id": None}
    ex["metrics.v1"] = {"schema_version": "metrics.v1", "metrics": [
        {"name": "status_inquiries_per_shipment", "definition": "inbound status inquiries divided by active shipments",
         "formula": "count(class=status_inquiry) / count(active_jobs)", "source": "workitems", "unit": "ratio",
         "direction": "lower_is_better", "method": "automatic", "min_group": 5, "owner": "branch manager HOU-01"},
        {"name": "handling_actions_per_workitem", "definition": "sent replies and forwards per work item, from sent items; opens are not counted",
         "formula": "count(sent_handling_actions) / count(workitems)", "source": "journal", "unit": "ratio",
         "direction": "descriptive", "method": "automatic", "min_group": 5, "owner": "operations lead"},
        {"name": "inbound_messages_transport", "definition": "delivered inbound messages per day, Message Trace aggregates",
         "formula": "sum(message_count)", "source": "trace_aggregates", "unit": "messages", "direction": "descriptive",
         "method": "automatic", "min_group": 5, "owner": "IT lead"},
        {"name": "search_time_for_documents", "definition": "minutes to find a requested document, sampled",
         "formula": "median(sampled_minutes)", "source": "sample", "unit": "minutes", "direction": "lower_is_better",
         "method": "sample", "min_group": 5, "owner": "operations lead"},
        {"name": "client_waits_closed_by_phone", "definition": "client waits closed by phone instead of a sent reply, shown separately (ENT25)",
         "formula": "count(closure=person_answered_by_phone) / count(closed_client_waits)", "source": "workitems", "unit": "share",
         "direction": "descriptive", "method": "automatic", "min_group": 5, "owner": "operations lead"}]}
    ex["scorecard.v1"] = {"schema_version": "scorecard.v1", "week": "2026-W49", "window_id": "2026-W49@America/Chicago",
                          "audience": "branch_manager", "generated_at": "2026-12-07T08:00:00-06:00",
                          "quality": {"capture_coverage": 0.99, "readmodel_age_minutes": 20, "backlog_minutes": 3, "stale": False},
                          "rows": [{"metric": "status_inquiries_per_shipment", "team_code": "OCEAN-IMPORT", "mode": "ocean",
                                    "numerator": 41, "denominator": 212, "suppressed": False,
                                    "comparison": {"shadow_weeks": 0.22, "previous_week": 0.2, "comparison_mailbox": 0.23}},
                                   {"metric": "status_inquiries_per_shipment", "team_code": "OCEAN-IMPORT", "mode": "road",
                                    "numerator": None, "denominator": None, "suppressed": True,
                                    "comparison": {"shadow_weeks": None, "previous_week": None, "comparison_mailbox": None}}],
                          "claims": {"causal_claim_allowed": False, "charter_version": "draft-2"},
                          "not_measured": ["work moved to chat or phone"]}
    ex["config.v1"] = {"schema_version": "config.v1", "mode": "shadow",
                       "stages": {"L1_categories": False, "L2_drafts": False, "L3_moves": False},
                       "steps": {f"IN{i}": True for i in range(1, 10)},
                       "mailboxes": [{"code": "OCEAN-IMPORT-HOU01", "team_code": "OCEAN-IMPORT", "kind": "shared", "frozen": False, "template": "ocean-import-clerk@3"}],
                       "calendar": {"time_zone": "America/Chicago", "business_days": ["Mon", "Tue", "Wed", "Thu", "Fri"], "opens": "08:00", "closes": "17:00"},
                       "review_list": {"deadline_business_hours": 8, "fail_open": True},
                       "readmodel": {"max_age_minutes": 60},
                       "caps": {"mime_bytes": 157286400, "parts": 100, "messages_per_mailbox_per_minute": 120},
                       "budgets": {"graph_calls_per_10min_per_mailbox": 8000, "graph_concurrency_per_mailbox": 4,
                                   "graph_calls_per_10min_per_tenant": 20000},
                       "languages": {"active": ["en", "es", "fr"], "prepared": ["de", "pt"]}, "classifier": "none",
                       "acceptance": {t: t in ("T3_rbac_denial", "T2_sent_item_copies") for t in ACCEPTANCE},
                       "list_projection": False, "scorecard": {"send_mail": False}, "teams_posts": False, "edocs_write": False}
    return ex


def mutate(inst, fn):
    x = copy.deepcopy(inst)
    fn(x)
    return x


def rejecting(ex, tpl):
    """Each case: (id, contract, instance, what must reject it). Built from valid MODEL examples by one change."""
    a, w, hrw, sc, cfg, mt, ev = (ex["action.v1"], ex["workitem.v1"], ex["workitem.v1#high_risk"], ex["scorecard.v1"],
                                  ex["config.v1"], ex["metrics.v1"], ex["event.v1"])
    asc, ph = ex["action.v1#scorecard"], ex["workitem.v1#phone"]
    lc, fs = ex["workitem.v1#shared_container"], ex["action.v1#folder_shadow"]
    sv, qe = ex["workitem.v1#security_verdict"], ex["action.v1#quote_end_reminder"]

    def set_(path, value):
        def f(x):
            o = x
            for p in path[:-1]:
                o = o[p]
            o[path[-1]] = value
        return f

    def re_key(x, **k):  # rebuild hash, tuple and label so only the intended field is wrong
        y = make_action(k.get("effect", x["key"]["effect"]), k.get("business_id", x["key"]["business_id"]),
                        x["key"]["target_instance"], k.get("window_id", x["key"]["window_id"]))
        for f in ("key", "key_hash", "canonical_tuple_b64", "key_label"):
            x[f] = y[f]

    cases = [
        ("A01", "action.v1", mutate(a, lambda x: re_key(x, effect="notice.send", business_id="job:S900000010|eta:2026-11-20T14:00")),
         "effect `notice.send` no longer exists: CargoWise is the only emitter (G-M08)"),
        ("A02", "action.v1", mutate(a, lambda x: re_key(x, window_id="2026-W99@America/Chicago")), "ISO week 99 (G-N02)"),
        ("A03", "action.v1", mutate(a, set_(["key_label"], str(uuid.uuid4()))), "a version-4 label (EM08-97, EM08-98)"),
        ("A04", "action.v1", mutate(a, set_(["canonical_tuple_b64"], "not*base64!")), "a tuple that is not base64 (EM08-98)"),
        ("A05", "action.v1", mutate(a, lambda x: x.update(mode="shadow", status="published", calls=1, target_native_id_hash=H2)),
         "a published row in `shadow` mode"),
        ("A06", "action.v1", mutate(a, lambda x: (re_key(x, effect="teams.post", business_id=f"workitem:{WI}|post:1"), x.update(status="intended"))),
         "a Teams post that is not `shadow` (F17)"),
        ("A07", "action.v1", mutate(a, lambda x: re_key(x, business_id=f"workitem:{WI}")), "a category key without wait cycle and code (G-B02)"),
        ("A08", "action.v1", mutate(a, lambda x: x.update(status="published", calls=1)), "a published row without the target's native ID"),
        ("A09", "action.v1", mutate(a, set_(["calls"], 3)), "a third mutating call"),
        ("A10", "action.v1", mutate(a, lambda x: x.pop("stage")), "a `limited` category effect without its stage"),
        ("A11", "action.v1", mutate(a, set_(["key_hash"], H)), "a key hash that is not the tuple's (domain)"),
        ("A12", "action.v1", mutate(asc, lambda x: re_key(x, window_id="2027-W53@America/Chicago")), "week 53 in a 52-week year (domain)"),
        ("A13", "action.v1", mutate(asc, lambda x: re_key(x, window_id="2026-W49@Mars/Olympus")), "a zone that does not exist (domain)"),
        ("A14", "action.v1", mutate(asc, lambda x: re_key(x, window_id="2026-W49@US/Central")),
         "an alias zone: the same week under a second window ID (domain, EM09 G-C07)"),
        ("A15", "action.v1", mutate(a, lambda x: re_key(x, window_id="2026-W49@America/Chicago")),
         "a category effect with a week window: only scorecard effects carry one (EM09 U7)"),
        ("A16", "action.v1", mutate(a, lambda x: (re_key(x, effect="edocs.attach", business_id="job:S900000010"),
                                                  x.update(status="shadow"), x.pop("stage"))),
         "an eDocs attach without the document's hash in its key (EM09 U7)"),
        ("W01", "workitem.v1", mutate(w, lambda x: x.update(risk={"high_risk": True, "reasons": ["bank_change"], "trust": "passed"},
                                                            state="done", review=None, tier=None)),
         "high risk with a resolved job, `done` and no review (EM08-99)"),
        ("W02", "workitem.v1", mutate(w, lambda x: x.update(references=[x["references"][2]])), "a link from the subject alone (G-B04)"),
        ("W03", "workitem.v1", mutate(w, lambda x: x["references"].append(
            {"kind": "cw_job", "value_norm": "S900000011", "location": "quoted", "evidence": "E2", "folded": False,
             "check_digit": "not_applicable", "readmodel_matches": 1, "resolved_job": "S900000011"})), "a quoted token at level E2"),
        ("W04", "workitem.v1", mutate(w, lambda x: x["references"][0].update(folded=True)),
         "a folded job number as primary evidence"),
        ("W05", "workitem.v1", mutate(w, lambda x: x.update(state="review", tier=None, review=None)), "a review item without reason and deadline"),
        ("W06", "workitem.v1", mutate(w, set_(["not_yet_resets"], 4)), "a fourth «not yet» reset (G-B05)"),
        ("W07", "workitem.v1", mutate(w, set_(["body"], "MODEL")), "a body field"),
        ("W08", "workitem.v1", mutate(w, lambda x: x.update(state="noise", tier=None)), "noise that is a status inquiry"),
        ("W09", "workitem.v1", mutate(w, lambda x: x.update(job_resolution="none")), "an unresolved item that carries a job"),
        ("W10", "workitem.v1", mutate(w, lambda x: x["deliveries"].append(dict(x["deliveries"][0]))), "the same delivery twice (domain)"),
        ("W11", "workitem.v1", mutate(w, lambda x: x["references"][1].update(resolved_job="S900000011")),
         "a container that names another job than the job number (domain, G-B04)"),
        ("W12", "workitem.v1", mutate(w, lambda x: x["history"].append(
            {"at": "2026-11-30T15:00:00-06:00", "from": "waiting_on_us", "to": "done", "fact": "sent_reply"})),
         "«they wait for us» closed by a sent reply (domain, G-B05)"),
        ("W13", "workitem.v1", mutate(hrw, lambda x: x.update(state="done", review=None,
                                                              closure={"method": "person_confirmed", "at": "2026-11-30T15:00:00-06:00"})),
         "high risk closed without a callback (G-M01)"),
        ("W14", "workitem.v1", mutate(w, lambda x: x.update(quote={"stage": "accepted", "valid_until": "2026-12-30", "reason": None, "decided_by": "expiry"})),
         "a quote accepted by expiry (G-M02)"),
        ("W15", "workitem.v1", mutate(w, lambda x: x["references"].append(
            {"kind": "cw_job", "value_norm": "S900000010", "location": "new", "evidence": "none", "folded": True,
             "check_digit": "not_applicable", "readmodel_matches": 1, "resolved_job": "S900000010"})),
         "a linked item with a folded sibling (EM09 G-C01)"),
        ("W16", "workitem.v1", mutate(w, lambda x: x["references"].append(
            {"kind": "cw_job", "value_norm": "S900000099", "location": "new", "evidence": "E2", "folded": False,
             "check_digit": "not_applicable", "readmodel_matches": 0, "resolved_job": None})),
         "a link beside a second E2 job number that names no job (EM09 G-C01)"),
        ("W17", "workitem.v1", mutate(w, lambda x: x["references"][1].update(readmodel_matches=2, resolved_job=None)),
         "a token with several matches that does not show the linked job among them (EM09 G-C01)"),
        ("W18", "workitem.v1", mutate(w, set_(["due_at"], None)), "a client wait without a deadline (EM09 G-C09)"),
        ("W19", "workitem.v1", mutate(ph, lambda x: x["history"][-1].update(fact="first_sent_reply")),
         "«they wait for us» closed straight to done by anything but the phone (domain, ENT25)"),
        ("W20", "workitem.v1", mutate(w, lambda x: x.update(closure={"method": "person_answered_by_phone", "at": "2026-11-30T15:10:00-06:00"})),
         "a phone closure on an open item (ENT25)"),
        ("W21", "workitem.v1", mutate(lc, lambda x: x["references"][1].update(matched_jobs=["S900000001", "S900000002", "S900000003"])),
         "a shared container whose listed jobs leave out the linked job (domain, EM11 G-E01)"),
        ("W22", "workitem.v1", mutate(lc, lambda x: x["references"][1].pop("matched_jobs")), "several matches without their list (EM11 G-E01)"),
        ("W23", "workitem.v1", mutate(lc, lambda x: x["references"][1].update(matched_jobs=["S900000010", "S900000011"])),
         "a list shorter than the match count (domain, EM11 G-E01)"),
        ("W24", "workitem.v1", mutate(w, lambda x: x["references"][0].update(value_norm="S900000099")),
         "a job number resolved to another job than its text (domain, EM11 G-E02)"),
        ("W25", "workitem.v1", mutate(ph, lambda x: x["closure"].update(method="readmodel_cleared")),
         "the phone transition with another closure method (domain, EM11 G-E05)"),
        ("A17", "action.v1", mutate(a, lambda x: (re_key(x, effect="teams.post", business_id="job:S900000010|post:1"),
                                                 x.update(status="shadow", calls=0))),
         "a Teams post keyed by its job, shared by every work item on it (EM11 G-E04)"),
        ("A18", "action.v1", mutate(a, lambda x: re_key(x, effect="quote.remind", business_id="quote:Q100|reminder:365")),
         "reminder day 365 (EM11 G-E07)"),
        ("A19", "action.v1", mutate(fs, lambda x: re_key(x, business_id="template:ocean-import-clerk|client:CUS-KEL|child:1")),
         "a child folder keyed by its position (EM11 G-E03)"),
        ("A20", "action.v1", mutate(fs, lambda x: re_key(x, business_id="template:ocean-import-clerk|area:99")),
         "a folder key into 99 Personal (EM11 U10)"),
        ("T01", "template.v1", mutate(tpl, set_(["routing", "bank_detail_change"], "client/4 Billing")), "bank changes routed to a client folder"),
        ("T02", "template.v1", mutate(tpl, set_(["archive", "pst"], "allowed")), "PST allowed"),
        ("T03", "template.v1", mutate(tpl, lambda x: x["categories"][0].update(color="orange")), "a color that is not a Graph preset (EM08-101)"),
        ("T04", "template.v1", mutate(tpl, set_(["waiting", "we_wait", "W1"], "forever")), "W1 = «forever» (EM08-101)"),
        ("T05", "template.v1", mutate(tpl, set_(["calendar", "opens"], "29:00")), "opening at 29:00 (EM08-101, G-N02)"),
        ("T06", "template.v1", mutate(tpl, lambda x: x["areas"][-1].update(managed=True)), "area 99 managed (G-M03)"),
        ("T07", "template.v1", mutate(tpl, set_(["routing", "noise_newsletter"], "99 Personal")), "a route into area 99"),
        ("T08", "template.v1", mutate(tpl, set_(["client_folder", "shared_folder_above"], 30)), "a collective client folder (G-B03)"),
        ("T09", "template.v1", mutate(tpl, set_(["quotes", "accept_requires"], ["written_acceptance"])), "acceptance parsed from mail (G-M02)"),
        ("T10", "template.v1", mutate(tpl, set_(["archive", "move_to_archive_after_days", "until_edocs"], 365)),
         "a 12-month archive tag before eDocs (G-B06)"),
        ("T11", "template.v1", mutate(tpl, set_(["mailbox_scope"], "personal_mailbox")), "a personal mailbox in the pilot (G-M03)"),
        ("T12", "template.v1", mutate(tpl, set_(["quotes", "validity_days_default"], 30)),
         "a default validity in the template: every quote carries its own date (ENT27)"),
        ("T13", "template.v1", mutate(tpl, set_(["routing", "status_inquiry"], "client/5 Claims")), "a route to a folder the template lacks (domain)"),
        ("T14", "template.v1", mutate(tpl, set_(["client_tier", "thresholds"], [0.5, 0.95, 0.8, 0.99])), "rank thresholds that do not rise (domain, ENT26)"),
        ("T15", "template.v1", mutate(tpl, set_(["waiting", "they_wait", "A"], "two_business_days")),
         "an A client who waits longer than a C client (domain, ENT26)"),
        ("T16", "template.v1", mutate(tpl, lambda x: x["waiting"]["they_wait"].pop("E")), "a reply target missing for E clients (ENT26)"),
        ("T17", "template.v1", mutate(tpl, set_(["waiting", "tier_shift", "F"], -1)), "a rank outside A to E (ENT26)"),
        ("T18", "template.v1", mutate(tpl, set_(["quotes", "reminders_days"], [21, 7, 28])), "reminder days out of order (domain)"),
        ("T19", "template.v1", mutate(tpl, lambda x: x["client_folder"]["children"][1].update(purpose="po")),
         "two client subfolders with one purpose (domain, EM11 G-E03)"),
        ("T20", "template.v1", mutate(tpl, lambda x: x["areas"][-1].update(children=[{"name": "91 Private", "purpose": "private"}])),
         "children under the unmanaged area 99 (domain, EM11 U10)"),
        ("T21", "template.v1", mutate(tpl, lambda x: x["client_folder"]["children"][0].pop("purpose")),
         "a client subfolder without a purpose (EM11 G-E03)"),
        ("E01", "event.v1", mutate(ev, set_(["evidence_ref"], "export:row 17 from ops@partner-model.example")), "an address in evidence_ref (EM08-102)"),
        ("E02", "event.v1", mutate(ev, set_(["corrects_event_id"], ev["event_id"])), "an event that corrects itself (domain)"),
        ("M01", "metrics.v1", mutate(mt, lambda x: x["metrics"][2].update(direction="lower_is_better")),
         "a Message Trace metric with a direction (EM08-91, G-M05)"),
        ("M02", "metrics.v1", mutate(mt, lambda x: x["metrics"][0].update(min_group=3)), "a minimum group of three"),
        ("S01", "scorecard.v1", mutate(sc, lambda x: x["rows"][0].update(person="x")), "a person field"),
        ("S02", "scorecard.v1", mutate(sc, lambda x: x["rows"][1].update(numerator=1, denominator=3)), "a suppressed row with counts (G-M06)"),
        ("S03", "scorecard.v1", mutate(sc, lambda x: (x["quality"].update(stale=True), x["claims"].update(causal_claim_allowed=True))),
         "a causal claim on stale data (G-M06)"),
        ("S04", "scorecard.v1", mutate(sc, lambda x: x.update(week="2026-W99", window_id="2026-W99@America/Chicago")), "ISO week 99"),
        ("S05", "scorecard.v1", mutate(sc, lambda x: x["rows"][0].update(numerator=2, denominator=3)), "an unsuppressed row with three cases"),
        ("S06", "scorecard.v1", mutate(sc, lambda x: x["rows"][0].update(metric="client_waits_closed_by_phone", numerator=300)),
         "a share's numerator above its denominator (domain; C6 v1: only a declared ratio may exceed one)"),
        ("S07", "scorecard.v1", mutate(sc, lambda x: x["rows"][0].update(metric="mood_of_the_desk")), "a metric outside the catalog (domain, EM08-105)"),
        ("S08", "scorecard.v1", mutate(sc, lambda x: x["rows"][0]["comparison"].update(pre_period=0.24)),
         "a comparison with the Message Trace pre-period (EM08-91)"),
        ("C01", "config.v1", mutate(cfg, set_(["classifier"], "gpt")), "a classifier model"),
        ("C02", "config.v1", mutate(cfg, set_(["budgets", "graph_concurrency_per_mailbox"], 8)), "eight concurrent Graph calls"),
        ("C03", "config.v1", mutate(cfg, lambda x: x.update(mode="report") or x["stages"].update(L2_drafts=True)), "report with drafts on (EM08-108)"),
        ("C04", "config.v1", mutate(cfg, set_(["languages", "active"], ["de", "pt"])), "DE and PT active (EM08-108)"),
        ("C05", "config.v1", mutate(cfg, lambda x: x.update(mode="limited") or x["stages"].update(L1_categories=True, L2_drafts=True)),
         "drafts before EM05-Q03 and EM08-Q14"),
        ("C06", "config.v1", mutate(cfg, lambda x: x.update(mode="limited") or x["stages"].update(L3_moves=True)), "moves before a clean shadow run"),
        ("C07", "config.v1", mutate(cfg, set_(["caps", "parts"], 300)), "300 MIME parts, above Exchange's 250"),
        ("C08", "config.v1", mutate(cfg, set_(["scorecard", "send_mail"], True)), "automatic scorecard send before the lost-response test (G-B01)"),
        ("C09", "config.v1", mutate(cfg, set_(["teams_posts"], True)), "Teams posts on"),
        ("C10", "config.v1", mutate(cfg, lambda x: x["acceptance"].update(T3_rbac_denial=False)), "shadow before the RBAC denial test"),
        ("C11", "config.v1", mutate(cfg, set_(["edocs_write"], True)), "eDocs writes outside `write` (ENT2)"),
        ("C12", "config.v1", mutate(cfg, lambda x: x["mailboxes"][0].update(kind="personal")), "a personal mailbox in the pilot"),
        ("C13", "config.v1", mutate(cfg, set_(["calendar", "time_zone"], "US/Central")), "an alias zone for the branch calendar (domain, EM09 G-C07)"),
        # revision 5: ENT28
        ("A21", "action.v1", mutate(qe, lambda x: re_key(x, business_id="quote:Q-HOU-26-0412|reminder:end")),
         "a reminder before the end without its validity date (ENT28)"),
        ("A22", "action.v1", mutate(qe, lambda x: re_key(x, business_id="quote:Q-HOU-26-0412|reminder:end:26-12-18")),
         "a validity date that is not ISO (ENT28)"),
        ("A23", "action.v1", mutate(qe, lambda x: re_key(x, business_id="quote:Q-HOU-26-0412|reminder:end:2026-12-18|day:7")),
         "a reminder before the end that also claims a desk day (ENT28)"),
        ("A24", "action.v1", mutate(qe, lambda x: re_key(x, business_id="quote:Q-HOU-26-0412|reminder:end:2026-02-30")),
         "a validity date that does not exist (domain, ENT28)"),
        ("A25", "action.v1", mutate(qe, lambda x: re_key(x, window_id="2026-W51@America/Chicago")),
         "a reminder before the end with a week window: once per fact, never in a digest (ENT28, EM09 U7)"),
        ("T22", "template.v1", mutate(tpl, lambda x: x["quotes"].pop("reminder_before_end_business_days")),
         "a template without the reminder before the end (ENT28)"),
        ("T23", "template.v1", mutate(tpl, set_(["quotes", "reminder_before_end_business_days"], 0)),
         "a reminder zero business days before the end, on the last day itself (ENT28)"),
        ("T24", "template.v1", mutate(tpl, set_(["quotes", "reminder_before_end_business_days"], 11)),
         "a reminder eleven business days before the end (ENT28)"),
        ("T25", "template.v1", mutate(tpl, set_(["quotes", "reminder_before_end_business_days"], "2")),
         "the business-day count as text (ENT28)"),
        ("T26", "template.v1", mutate(tpl, set_(["quotes", "reminders_to"], "customer")),
         "reminders to the customer: they go to the owner only (ENT28)"),
        # revision 5: O10
        ("W26", "workitem.v1", mutate(sv, lambda x: x["review"].update(reason="trust_failed")),
         "phishing on the review list without the security verdict as its reason (O10)"),
        ("W27", "workitem.v1", mutate(hrw, lambda x: x.update(**{"class": "status_inquiry", "risk": {"high_risk": False, "reasons": [], "trust": "passed"},
                                                               "review": {"reason": "security_verdict", "due_at": "2026-11-30T16:00:00-06:00"}})),
         "the security verdict as the reason for a business class: only the verdict sets spam and phishing (O10, EM09 G-C03)"),
        ("W28", "workitem.v1", mutate(sv, lambda x: x.update(state="noise", review=None,
                                                             history=x["history"][:1] + [{"at": "2026-11-30T14:01:21-06:00", "from": "assigned", "to": "noise", "fact": "noise_signal"}])),
         "phishing moved to noise instead of the review list (O10, EM09 G-C03)"),
        ("W29", "workitem.v1", mutate(sv, lambda x: x.update(state="waiting_on_us", tier="TW", review=None, due_at="2026-11-30T17:00:00-06:00",
                                                             history=x["history"][:1] + [{"at": "2026-11-30T14:01:21-06:00", "from": "assigned", "to": "waiting_on_us", "fact": "inbound_request"}])),
         "phishing treated as a client waiting for an answer (O10)"),
        ("W30", "workitem.v1", mutate(w, lambda x: x.update(**{"class": "noise_spam_phish"})),
         "phishing linked to a job (O10)"),
        # revision 6: C-04, the portable reading of patterns and dates
        ("A26", "action.v1", mutate(a, lambda x: re_key(x, business_id=x["key"]["business_id"] + "\n")),
         "a business ID with a final line break: `$` is the very end in ECMA-262 (C-04)"),
        ("A27", "action.v1", mutate(asc, lambda x: re_key(x, window_id=x["key"]["window_id"] + "\n")),
         "a window ID with a final line break (C-04)"),
        ("A28", "action.v1", mutate(a, lambda x: re_key(x, business_id=x["key"]["business_id"] + "\ufeff")),
         "a business ID with a byte order mark: printable ASCII only, the same in every engine (C-04)"),
        ("A29", "action.v1", mutate(a, set_(["created_at"], "2026-12-01 14:05:00Z")),
         "a creation time with a space instead of `T`: not RFC 3339 (C-04)"),
        ("W31", "workitem.v1", mutate(w, lambda x: x["deliveries"][0].update(received_at="2026-11-30T14:01-06:00")),
         "a delivery time without seconds: not RFC 3339 (C-04)"),
        ("W32", "workitem.v1", mutate(w, lambda x: x.update(quote={"stage": "accepted", "valid_until": "20261230", "reason": None, "decided_by": "expiry"})),
         "a validity date in the ISO 8601 basic form: not RFC 3339 (C-04)"),
        ("W33", "workitem.v1", mutate(w, lambda x: (x.update(thread={"parent_workitem_id": None, "parent_job": "S900000010"}),
                                                     x["references"].append(
            {"kind": "cw_job", "value_norm": "S900000010", "location": "subject", "evidence": "E2", "folded": False,
             "check_digit": "not_applicable", "readmodel_matches": 1, "resolved_job": "S900000010"}))),
         "a job number at E2 in the subject of a reply: only a message that starts a thread has one (revision 7)"),
        ("E03", "event.v1", mutate(ev, set_(["occurred_at"], "20261119T093000-0600")),
         "an event time in the ISO 8601 basic form (C-04)"),
        ("E04", "event.v1", mutate(ev, set_(["occurred_at"], "2026-11-19T09:30:00-0600")),
         "an event offset without a colon (C-04)"),
    ]
    return cases


# ---------------------------------------------------------------- run
_DATE_RX = re.compile(r"([0-9]{4})-([0-9]{2})-([0-9]{2})")
_DATE_TIME_RX = re.compile(r"([0-9]{4})-([0-9]{2})-([0-9]{2})[Tt]([0-9]{2}):([0-9]{2}):([0-9]{2})(?:\.([0-9]{1,6}))?"
                           r"(?:([Zz])|([+-])([0-9]{2}):([0-9]{2}))")


def rfc3339_date_time(v):
    """The RFC 3339 profile of the package (emh.domain.timestamps): seconds, one to six fraction digits, Z or an
    offset with a colon, ASCII digits, no leap second (C-04)."""
    m = _DATE_TIME_RX.fullmatch(v)
    if m is None:
        raise ValueError("not an RFC 3339 date-time")
    if m[8]:
        zone = dt.timezone.utc
    else:
        if int(m[11]) > 59:
            raise ValueError("offset minutes")
        off = dt.timedelta(hours=int(m[10]), minutes=int(m[11]))
        zone = dt.timezone(-off if m[9] == "-" else off)
    return dt.datetime(int(m[1]), int(m[2]), int(m[3]), int(m[4]), int(m[5]), int(m[6]), int((m[7] or "").ljust(6, "0")),
                       tzinfo=zone)


def rfc3339_date(v):
    m = _DATE_RX.fullmatch(v)
    if m is None:
        raise ValueError("not an RFC 3339 full-date")
    return dt.date(int(m[1]), int(m[2]), int(m[3]))


def checker():
    fc = FormatChecker()

    @fc.checks("date-time", raises=ValueError)
    def _dt(v):
        if isinstance(v, str):
            rfc3339_date_time(v)
        return True

    @fc.checks("date", raises=ValueError)
    def _d(v):
        if isinstance(v, str):
            rfc3339_date(v)
        return True
    return fc


ECMA_ANY = r"[^\n\r\u2028\u2029]"
ENGINE_DEPENDENT = set("dDsSwWbBpPkX")


def python_pattern(pattern):
    """ECMA-262 to Python, as `emh.contracts.python_pattern` does (C-04)."""
    out, i, in_class = [], 0, False
    while i < len(pattern):
        c = pattern[i]
        if c == "\\":
            if i + 1 == len(pattern) or pattern[i + 1] in ENGINE_DEPENDENT:
                raise ValueError(f"C-04: engine-dependent escape in {pattern!r}")
            out.append(pattern[i:i + 2])
            i += 2
            continue
        if in_class:
            in_class = c != "]"
            out.append(c)
        elif c == "[":
            in_class = True
            out.append(c)
            if pattern.startswith("^", i + 1):
                out.append("^")
                i += 1
            if pattern.startswith("]", i + 1):
                raise ValueError(f"C-04: a class may not start with ] in {pattern!r}")
        elif c == "$":
            out.append(r"\Z")
        elif c == ".":
            out.append(ECMA_ANY)
        elif c == "(" and pattern.startswith("(?", i) and not pattern.startswith(("(?:", "(?=", "(?!", "(?<=", "(?<!"), i):
            raise ValueError(f"C-04: group not portable in {pattern!r}")
        else:
            out.append(c)
        i += 1
    return "".join(out)


def _ecma_pattern(validator, pattern, instance, schema):
    if validator.is_type(instance, "string") and re.search(python_pattern(pattern), instance) is None:
        yield ValidationError(f"{instance!r} does not match {pattern!r}")


EcmaValidator = validators.extend(Draft202012Validator, {"pattern": _ecma_pattern})


FC = checker()
VALIDATORS = {}


def validator(name):
    if name not in VALIDATORS:
        VALIDATORS[name] = EcmaValidator(SCHEMAS[name], format_checker=FC)
    return VALIDATORS[name]


def path_of(err):
    return "/" + "/".join(str(p) for p in err.absolute_path)


def evaluate(name, inst, catalog):
    contract = name.split("#")[0]
    errs = list(validator(contract).iter_errors(inst))
    if errs:
        return "schema", sorted({f"{path_of(e)} {e.validator}" for e in errs})
    if contract == "scorecard.v1":
        d = domain_scorecard(inst, catalog)
    else:
        d = DOMAIN.get(contract, lambda _: [])(inst)
    return ("domain", d) if d else ("valid", [])


def sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def main(outdir, em03_corpus, em03_model, template_yaml, appendix_out, previous_report=None):
    os.makedirs(os.path.join(outdir, "schemas"), exist_ok=True)
    os.makedirs(os.path.join(outdir, "examples"), exist_ok=True)
    report = {"revision": REVISION,
              "environment": {"python": platform.python_version(),
                              "unicodedata": __import__("unicodedata").unidata_version,
                              "jsonschema": importlib.metadata.version("jsonschema"),
                              "pyyaml": importlib.metadata.version("PyYAML"),
                              "validator": "Draft202012Validator with ECMA-262 patterns and an explicit RFC 3339 FormatChecker (date-time with offset, date)"},
              "inputs": {"build_script": sha(os.path.abspath(__file__)),
                         "template": sha(template_yaml), "em03_corpus": sha(em03_corpus), "em03_readmodel": sha(em03_model)},
              "em06": "not opened in revision 6: the evaluation against the corpora belongs to increment C6"}
    if previous_report:
        report["inputs"]["revision5_report"] = sha(previous_report)
    for name, s in SCHEMAS.items():
        Draft202012Validator.check_schema(s)
        json.dump(s, open(os.path.join(outdir, "schemas", name + ".json"), "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    report["schemas_valid"] = sorted(SCHEMAS)
    ex = examples()
    tpl = yaml.safe_load(open(template_yaml, encoding="utf-8").read())
    ex["template.v1"] = tpl if "schema_version" in tpl else {"schema_version": "template.v1", **tpl}
    catalog = ex["metrics.v1"]
    report["examples"] = {}
    for name, inst in ex.items():
        layer, detail = evaluate(name, inst, catalog)
        report["examples"][name] = "valid" if layer == "valid" else {layer: detail}
        json.dump(inst, open(os.path.join(outdir, "examples", name.replace("#", "_") + ".example.json"), "w", encoding="utf-8"),
                  indent=2, ensure_ascii=False)
    report["rejecting"] = {}
    full = {}
    for cid, contract, inst, why in rejecting(ex, ex["template.v1"]):
        layer, detail = evaluate(contract, inst, catalog)
        full[cid] = detail
        report["rejecting"][cid] = {"contract": contract, "case": why,
                                    "result": "ACCEPTED (bad)" if layer == "valid" else f"rejected by {layer}",
                                    "detail": detail[:4]}
    if previous_report:
        old = json.load(open(previous_report, encoding="utf-8"))["rejecting"]
        same, changed = [], {}
        for cid, v in old.items():
            new = report["rejecting"].get(cid)
            if new is not None and new["result"] == v["result"] and set(v["detail"]) <= set(full[cid]):
                same.append(cid)
            else:
                changed[cid] = {"revision5": v, "revision6": new}
        report["revision5_cases"] = {"total": len(old), "same_layer_and_reason": len(same), "changed": changed}
    for label, p in (("em03_readmodel", em03_model),):
        raw = open(p, "rb").read()
        m = json.loads(raw)
        m = {"schema_version": "readmodel.v1", "environment": "fixture",
             "snapshot": {"exported_at": "2026-11-20T12:00:00Z",
                          "row_counts": {"jobs": len(m.get("jobs") or []), "organizations": len(m.get("organizations") or {})},
                          "sha256": hashlib.sha256(raw).hexdigest()},
             **m}
        errs = list(validator("readmodel.v1").iter_errors(m))
        report[f"readmodel:{label}"] = "valid" if not errs else sorted({re.sub(r"/\d+", "/#", path_of(e)) + " " + e.validator for e in errs})[:20]
        if label == "em03_readmodel":
            prod = copy.deepcopy(m)
            prod["environment"] = "production"
            perrs = list(validator("readmodel.v1").iter_errors(prod))
            report["readmodel:em03_as_production"] = "ACCEPTED (bad)" if not perrs else "rejected: fixture fields in a production load"
            body = copy.deepcopy(m)
            body["jobs"][0]["body"] = "MODEL"
            report["readmodel:job_with_body"] = "rejected" if list(validator("readmodel.v1").iter_errors(body)) else "ACCEPTED (bad)"
    for label, p in (("em03_corpus", em03_corpus),):
        ok, bad_n, kinds = 0, 0, {}
        for line in open(p, encoding="utf-8"):
            if not line.strip():
                continue
            errs = list(validator("corpus-message.v1").iter_errors(json.loads(line)))
            if errs:
                bad_n += 1
                for e in errs:
                    k = re.sub(r"/\d+", "/#", path_of(e)) + " " + e.validator
                    kinds[k] = kinds.get(k, 0) + 1
            else:
                ok += 1
        report[f"corpus:{label}"] = {"valid": ok, "invalid": bad_n, "error_kinds": kinds}
    json.dump(report, open(os.path.join(outdir, "validation_report.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    write_appendix(appendix_out, report, ex)
    print(json.dumps({k: v for k, v in report.items() if k not in ("rejecting",)}, indent=1, ensure_ascii=False)[:6000])
    bad = {k: v for k, v in report["rejecting"].items() if not v["result"].startswith("rejected")}
    print("rejecting cases:", len(report["rejecting"]), "accepted by mistake:", json.dumps(bad, ensure_ascii=False))


# ---------------------------------------------------------------- Appendix D
NOTES = {
    "action.v1": (
        ["one of 17 effects; `notice.send` no longer exists, because CargoWise is the only emitter in the pilot (section 1.4)",
         "the key's four fields, each bounded; a window is `none`, an ISO week 01 to 53, or a calendar date, each with a zone",
         "`key_hash`, the SQL primary key, plus the canonical tuple (base64, by pattern) and a version-5 label",
         "category effects carry work item, wait cycle and category code; List revisions carry their number; a quote reminder carries its day, or the validity date for ENT28's reminder before the end (revision 5); folders carry the template, the area or client and a child's purpose, never a position or a version; master categories carry template and code; Teams posts carry their work item (revision 4)",
         "in `report` and `shadow` every row is `shadow` with zero calls; Teams posts are always `shadow`; eDocs attaches are `shadow` outside `write`",
         "a `published` row names its target's native ID (as a hash); at most two mutating calls per row",
         "in `limited` the stage matches the effect: categories L1, drafts L2, folders and moves L3"],
        ["that tuple, hash and label belong to the key: domain validator (reference version in the build script)",
         "that an ISO week exists in its year and the zone exists: domain validator",
         "uniqueness across rows: the SQL primary key on `key_hash`, with the stored tuple compared on every insert",
         "leases, fencing and the successor rule: dispatcher and SQL (section 3.4)"]),
    "workitem.v1": (
        ["no body, subject or address field; staff appear only as pseudonymous references",
         "`resolved` needs a CargoWise job number in the new part at level E2, unfolded, with exactly one read-model match, passed trust and no high risk",
         "an unresolved item carries no job; a suggested job has its own field and never links",
         "evidence follows location: quotes, signatures, disclaimers and attachments carry none, and so do folded or failed references",
         "a high-risk item is in `review` with a high-risk reason, or `done` after a logged callback or a desk lead's alternative verification",
         "every `review` item has a reason and a deadline; every `done` item says how it closed",
         "the tier follows the state: TW while they wait for us, W1, W2 or W4 while we wait, none otherwise; at most three «not yet» resets",
         "a rejected quote has a reason; an accepted one names a person or CargoWise; an expired one names the expiry",
         "on a linked item nothing is folded, every E2 job number names exactly one job, and a token with several matches lists its jobs (revision 4)",
         "a waiting item has a deadline; a phone closure ends a finished, low-risk item (revision 3)",
         "spam and phishing (`noise_spam_phish`) come with the review reason `security_verdict`, never reach `noise`, a wait or a link (revision 5, O10)"],
        ["that every resolved token names the same job, that the thread agrees, that a listed token's jobs include the linked job and that a job number resolves only to itself: domain validator (EM11 G-E01, G-E02)",
         "that `waiting_on_us -> done` happens only by `answered_by_phone`, and that the phone closure and that transition always come together: domain validator (ENT25, EM11 G-E05)",
         "unique deliveries and allowed transitions in `history`: domain validator",
         "that free strings hold no address: patterns limit most fields; log, telemetry and schema tests cover the rest (section 5.7)",
         "that no effect follows for high risk, whatever a row says: dispatcher gate (sections 2A.9, 3.4)"]),
    "template.v1": (
        ["registered shared mailboxes only, in the pilot",
         "one folder per client: a collective-folder threshold is rejected; folder identity is an extended property; names are capped",
         "area 99 is unmanaged, has no children, and no route or folder key can target it (EM11 U10)",
         "each child folder carries a stable purpose, which its key uses (EM11 G-E03)",
         "bank changes, approvals, spam and `unclear` route only to the inbox and the review list",
         "the six categories exist, with Graph preset colors",
         "waiting tiers are numbers of business days (1 to 10), not words; clock times are real",
         "reminders go to the owner; acceptance comes only from a person or CargoWise; the legal-hold flag is on",
         "client tiers A to E by Pareto share, recomputed quarterly, overridden only by the desk lead with a reason (ENT26)",
         "a quote's validity comes from the quote; a missing date goes to review; there is no default (ENT27)",
         "online archive required, Exchange retention tags, at least 730 days until eDocs, PST not allowed"],
        ["reminder days in order, rising rank thresholds, reply targets and deadlines that never favor a smaller client, opening before closing, a canonical zone, unique codes, routing targets that exist: domain validator",
         "that a reminder falls before the quote's own validity date: the quote cycle at runtime (C2)",
         "the high-risk scan: runtime, independent of class routing (EM08-101)",
         "that IT applied the archive tag: Exchange configuration, checked by T24 and T27"]),
    "event.v1": (
        ["status PROPOSAL; known sources and types",
         "IDs and evidence references by pattern, without addresses, spaces or free text",
         "no parties, amounts or free text"],
        ["deduplication on `event_id`, order by `occurred_at`, correction semantics: loader and domain layer (EM08-102)",
         "that the vendor offers this interface: a PROPOSAL until W2, W10 and EM08-Q11 are answered"]),
    "readmodel.v1": (
        ["the environment is declared; a production load carries no fixture field anywhere",
         "jobs, organizations, milestones, document requests and notices are closed objects; a body field is rejected",
         "verified phone numbers appear only as references",
         "a snapshot block with export time, row counts and hash"],
        ["that counts and hash match the delivered export: the loader checks before anything changes, all or nothing (section 3.2)",
         "that the fields exist in Kinward Freight's CargoWise: PROPOSAL until EM08-Q11"]),
    "corpus-message.v1": (
        ["the corpus shape, unchanged; `disclaimer` added as a location for EM06b"],
        ["realism, reference truth or isolation of a corpus (EM08-104)"]),
    "metrics.v1": (
        ["a minimum group of five per metric",
         "Message Trace metrics are descriptive transport counts only (messages, recipient legs)",
         "sampled metrics come from samples, and only from samples"],
        ["that the scorecard uses only catalog metrics and real group sizes: domain validator and scorecard builder (EM08-105)"]),
    "scorecard.v1": (
        ["ISO week 01 to 53 with zone, one audience",
         "no person field; a suppressed row carries null counts and null comparisons; an unsuppressed row has at least five cases",
         "stale data means every row suppressed and no causal claim",
         "no comparison with a Message Trace pre-period exists (G-M05, EM08-91)"],
        ["a numerator at most its denominator unless the metric is declared a ratio (unit `ratio`); the metric is in the catalog; the denominator meets the metric's own minimum: domain validator",
         "that free strings name no person: team codes are pattern-limited; the rest is reviewed with the charter"]),
    "config.v1": (
        ["no classifier model; Graph budgets within F10, with a tenant budget on top",
         "at most 250 MIME parts (Exchange's figure); 100 is V2's stricter setting",
         "EN, ES and FR active, DE and PT only prepared",
         "`report` and `shadow` have every stage and the List projection off",
         "each step needs its tenant acceptance: `shadow` T3 and T2; drafts EM05-Q03 and EM08-Q14; moves a clean shadow run and the folder property test; List projection EM05-Q02; automatic scorecard send the lost-response test",
         "pilot mailboxes are shared mailboxes; Teams posts off; eDocs writes only in `write`"],
        ["that the runtime obeys the switches: integration and release tests (EM08-107)"]),
}


def pretty(o, indent=0, width=112, lead=0):
    """JSON with short arrays and objects on one line, so the appendix stays readable."""
    flat = json.dumps(o, ensure_ascii=False)
    if not isinstance(o, (dict, list)) or not o or indent + lead + len(flat) <= width:
        return flat
    pad = " " * (indent + 2)
    if isinstance(o, dict):
        parts = []
        for k, v in o.items():
            key = json.dumps(k, ensure_ascii=False) + ": "
            parts.append(pad + key + pretty(v, indent + 2, width, len(key)))
        return "{\n" + ",\n".join(parts) + "\n" + " " * indent + "}"
    if all(not isinstance(v, (dict, list)) for v in o):
        lines, cur = [], ""
        for v in o:
            t = json.dumps(v, ensure_ascii=False)
            if cur and len(pad) + len(cur) + len(t) + 2 > width:
                lines.append(cur.rstrip())
                cur = ""
            cur += t + ", "
        lines.append(cur.rstrip(", "))
        return "[\n" + "\n".join(pad + x for x in lines) + "\n" + " " * indent + "]"
    return "[\n" + ",\n".join(pad + pretty(v, indent + 2, width) for v in o) + "\n" + " " * indent + "]"


REVISION7 = [
    ("a numerator may exceed its denominator only for a metric the catalog declares `unit: ratio`; every other unit, a misspelt one included, stays bounded; the rejecting case S06 tests a share above one", "`scorecard.v1`", "C6 v1, decision 210; EM22 G-F92"),
    ("`scorecard.v1` carries `x-revision: 7`; the other schemas stay at 6 until the rest of O22", "`scorecard.v1`", "EM22 G-F92"),
    ("a job number in the subject of a message that starts a thread (no In-Reply-To, no References, no reply or forward prefix) is E2 and may carry a strict link; the subject of any other message stays E3 or none; an item with a subject at E2 has no thread parent, which the rejecting case W33 tests", "`workitem.v1`", "C6 v2, decision 238; the realism corpus EM03"),
    ("`workitem.v1` carries `x-revision: 7` beside `scorecard.v1`", "`workitem.v1`", "C6 v2"),
]

REVISION6 = [
    ("every `pattern` means what ECMA-262 says: `$` is the very end, so a final line break fails; the build and the package translate patterns before Python runs them, and refuse `\\d`, `\\s`, `\\w`, `\\b` and named groups, whose meaning differs between engines", "all", "C-04"),
    ("a business ID is printable ASCII without spaces, `[!-~]{1,256}`, instead of `[^\\s]`, whose meaning differs between engines", "`action.v1`", "C-04"),
    ("`date` and `date-time` follow one RFC 3339 profile in both layers: `T`, seconds, one to six fraction digits, `Z` or an offset with a colon, ASCII digits, no leap second", "all", "C-04"),
    ("the schemas carry `x-revision: 6`", "all", "C-04"),
]

REVISION5 = [
    ("one more quote reminder to the owner, `reminder_before_end_business_days` business days before the validity date in the branch calendar (MODEL template: 2); only one if it falls on a reminder day, none if not after the sending day", "`template.v1`", "ENT28"),
    ("the reminder before the end is keyed by the validity date: `quote:{no}|reminder:end:{YYYY-MM-DD}`, a real date (domain)", "`action.v1`", "ENT28"),
    ("review reason `security_verdict`: spam and phishing come only from the security verdict at the door, stay in `new`, `assigned`, `review` or `done`, never link, and are reviewed for that reason unless high risk outranks it", "`workitem.v1`", "O10, EM09 G-C03"),
    ("the schemas carry `x-revision: 5`; revision 4 still said 3", "all", "C-03"),
    ("the example configuration binds template version 3", "`config.v1` example", "ENT28"),
]

REVISION4 = [
    ("a token with several matches lists `matched_jobs`, one per match; on a linked item the linked job is among them; `matches_include_job` is gone", "`workitem.v1`", "EM11 G-E01"),
    ("a job number with one match resolves only to itself", "`workitem.v1`", "EM11 G-E02"),
    ("the phone transition and the phone closure come together, in both directions", "`workitem.v1`", "EM11 G-E05"),
    ("a child folder is an object with `name` and `purpose`; its key is `template:{name}|client:{code}|purpose:{slug}`, never a position; no key into area 99", "`template.v1`, `action.v1`", "EM11 G-E03, U10"),
    ("a Teams post is keyed by its work item: `workitem:{uuid}|post:{n}`", "`action.v1`", "EM11 G-E04, U9"),
    ("reminder days 1 to 364, as in the helper", "`action.v1`", "EM11 G-E07"),
]

REVISION3 = [
    ("a linked item: no folded token, every E2 job number with exactly one match, a token with several matches only if they include the linked job (`matches_include_job`)", "`workitem.v1`", "EM09 G-C01"),
    ("a waiting item needs its deadline", "`workitem.v1`", "EM09 G-C09"),
    ("closure `person_answered_by_phone`; the transition `waiting_on_us -> done` only by `answered_by_phone`", "`workitem.v1`", "ENT25"),
    ("review reason `quote_validity_missing`", "`workitem.v1`", "ENT27"),
    ("client tiers A to E with a `client_tier` block; reply targets and deadline shifts for all five", "`template.v1`", "ENT26"),
    ("no `validity_days_default`; `validity_source: quote_date` and `on_missing_validity: review`", "`template.v1`", "ENT27"),
    ("folder and category keys without the template version, so a new version does not re-key every folder", "`action.v1`", "Reviewer C, with EM09 U7"),
    ("business IDs for folder moves and their reversal, drafts, escalations, eDocs attaches and Teams posts; a window only on scorecard effects", "`action.v1`", "EM09 U7"),
    ("canonical zones only: an alias such as `US/Central` is refused", "`action.v1`, `scorecard.v1`, `template.v1`, `config.v1`", "EM09 G-C07"),
    ("key fields in NFC before encoding, so one fact in two Unicode forms is one key; a corrupt stored tuple is a domain error", "`action.v1`", "EM09 G-C11, G-C12"),
    ("the metric `client_waits_closed_by_phone` in the example catalog", "`metrics.v1` example", "ENT25"),
]


def write_appendix(path, report, ex):
    L = []
    a = L.append
    a("# Every Message Has a Home — Technical Design v3, Appendix D: Contracts")
    a("")
    a("**Deliverable 02 · Design v3 · revision 6 · November 28, 2026** · synthetic data only (MODEL, RFC 2606)")
    a("")
    a("**What this is.** Nine contracts in JSON Schema 2020-12, revision 6 of the first contract set. The names stay `*.v1`, because nothing has been released. The `$id` values use the MODEL domain until Kinward Freight assigns its own.")
    a("")
    a("**How they are built today** (EM08-96):")
    a("")
    a("- The schemas are written by hand in `tools/build_contracts_v6.py`, which is published beside this file with its validation report, so every result below can be reproduced.")
    a("- They stay the contract (ADR-015, accepted in EM09). The package `CargoWise-M365-V2` carries them; its pydantic models mirror them, and tests compare fields, required fields and enums and send every example and rejecting case through both.")
    a("")
    a("**Three layers.** A schema checks shape. It cannot compare two fields, join two files or see the database (EM08-97 to EM08-108). Each contract below therefore says what the schema guarantees and who guarantees the rest:")
    a("")
    a("| Layer | Checks | Where |")
    a("|---|---|---|")
    a("| Schema | types, enums, patterns, closed objects, conditionals (`if`, `then`) | the files in this appendix |")
    a("| Domain validators | cross-field equality, catalog joins, calendar and zone semantics, state transitions | reference versions in the build script; pydantic validators with tests in the package (C1, C2) |")
    a("| Runtime | uniqueness across rows, leases and fencing, dispatcher gates, loader integrity, redaction | SQL constraints, the dispatcher, the loader, telemetry tests (sections 3.2, 3.4, 5.7) |")
    a("")
    a("## D.R7 What begins revision 7")
    a("")
    a("| Change | Contract | Source |")
    a("|---|---|---|")
    for row in REVISION7:
        a("| " + " | ".join(row) + " |")
    a("")
    a("## D.R6 What changed in revision 6")
    a("")
    a("| Change | Contract | Source |")
    a("|---|---|---|")
    for row in REVISION6:
        a("| " + " | ".join(row) + " |")
    a("")
    a("## D.R5 What changed in revision 5")
    a("")
    a("| Change | Contract | Source |")
    a("|---|---|---|")
    for row in REVISION5:
        a("| " + " | ".join(row) + " |")
    a("")
    a("## D.R4 What changed in revision 4")
    a("")
    a("| Change | Contract | Source |")
    a("|---|---|---|")
    for row in REVISION4:
        a("| " + " | ".join(row) + " |")
    a("")
    a("## D.R3 What changed in revision 3")
    a("")
    a("| Change | Contract | Source |")
    a("|---|---|---|")
    for row in REVISION3:
        a("| " + " | ".join(row) + " |")
    a("")
    a("## D.0 What was checked on November 28, 2026")
    a("")
    env = report["environment"]
    a(f"Run by script with Python {env['python']} (Unicode data {env['unicodedata']}), jsonschema {env['jsonschema']} and PyYAML {env['pyyaml']}. Validator: {env['validator']}. Format assertion is switched on explicitly, with RFC 3339 dates; patterns are read as ECMA-262 (C-04); `contentEncoding` is only an annotation, so base64 is checked by pattern and by the domain validator (EM08-98).")
    a("")
    a("```")
    a("python3 -I build_contracts_v6.py <outdir> <em03_corpus.jsonl> <em03_readmodel.json> \\")
    a("    <ocean-import-clerk.v3.yaml> <appendix_out.md> <build_contracts_v5_validation_report.json>")
    a("```")
    a("")
    a("| Input | SHA-256 |")
    a("|---|---|")
    names = {"build_script": "build_contracts_v6.py", "template": "template `ocean-import-clerk` version 3 (package file)",
             "em03_corpus": "EM03 realism corpus", "em03_readmodel": "EM03 read model",
             "revision5_report": "build_contracts_v5_validation_report.json (the revision-5 cases and their reasons)"}
    for k, v in report["inputs"].items():
        a(f"| {names[k]} | `{v}` |")
    a("")
    a("**Results**")
    a("")
    a("| Check | Result |")
    a("|---|---|")
    a(f"| all {len(report['schemas_valid'])} schemas valid under the 2020-12 metaschema | yes |")
    for name, res in report["examples"].items():
        a(f"| example `{name}` (schema and domain validator) | {'valid' if res == 'valid' else 'INVALID'} |")
    rej = report["rejecting"]
    by_layer = {}
    for v in rej.values():
        by_layer[v["result"]] = by_layer.get(v["result"], 0) + 1
    a(f"| rejecting examples | {len(rej)} cases: " + ", ".join(f"{n} {k}" for k, n in sorted(by_layer.items())) + " |")
    a(f"| EM03 read model as a fixture | {report['readmodel:em03_readmodel'] if isinstance(report['readmodel:em03_readmodel'], str) else 'INVALID'} |")
    r5 = report.get("revision5_cases")
    if r5:
        a(f"| revision-5 rejecting cases still rejected by the same layer, for the same reason | {r5['same_layer_and_reason']} of {r5['total']} |")
    a(f"| EM03 read model presented as a production load | {report['readmodel:em03_as_production']} |")
    a(f"| a read-model job with a body field | {report['readmodel:job_with_body']} |")
    c3 = report["corpus:em03_corpus"]
    a(f"| EM03 realism corpus against `corpus-message.v1` | {c3['valid']} valid, {c3['invalid']} invalid |")
    a("| EM06 holdout | not opened in revision 6; the evaluation against the corpora belongs to increment C6 |")
    a("")
    a("A valid corpus shape says nothing about realism, reference truth or isolation (EM08-104).")
    a("")
    a("**Rejecting examples.** Each case changes one thing in a valid MODEL example. «Schema» means the contract rejects it; «domain» means the schema passes it and the domain validator rejects it.")
    a("")
    a("| ID | Contract | Must be rejected | Result |")
    a("|---|---|---|---|")
    for cid, v in rej.items():
        a(f"| {cid} | `{v['contract']}` | {v['case']} | {v['result']} |")
    a("")
    for name in SCHEMAS:
        g, ng = NOTES[name]
        a(f"## {name}")
        a("")
        a(SCHEMAS[name]["description"])
        a("")
        a("**The schema guarantees:**")
        a("")
        for x in g:
            a(f"- {x}")
        a("")
        a("**The schema does not guarantee, and who does:**")
        a("")
        for x in ng:
            a(f"- {x}")
        a("")
        a("```json")
        a(pretty(SCHEMAS[name]))
        a("```")
        a("")
    a("## Example instances (MODEL)")
    a("")
    for name in ("action.v1", "workitem.v1", "workitem.v1#high_risk", "scorecard.v1", "config.v1", "template.v1"):
        a(f"### {name.replace('#', ' · ')}")
        a("")
        a("```json")
        a(pretty(ex[name]))
        a("```")
        a("")
    open(path, "w", encoding="utf-8").write("\n".join(L).rstrip() + "\n")


if __name__ == "__main__":
    main(*sys.argv[1:8])
