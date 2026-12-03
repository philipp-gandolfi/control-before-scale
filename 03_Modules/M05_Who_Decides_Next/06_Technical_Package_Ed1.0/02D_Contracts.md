# Who Decides Next? Data Contracts

Gandolfi Insight. Ed1.0, Dec. 1, 2026. MODEL data only.

12 versioned contracts carry the work between the records. Each contract is defined once in `07_Reference_Implementation/src/who_decides/contracts.py`; the JSON Schemas (draft 2020-12) in `07_Reference_Implementation/schemas/` are generated from it and checked byte for byte by `test_schema_files_match_generation`. Model examples drawn from the replayed shipment validate against every contract with the built-in validator and, when installed, with the `jsonschema` package.

Regenerate the schemas after a change:

```
cd 07_Reference_Implementation/src
python -m who_decides schemas ../schemas
```

## Rules for every contract

- **Version in the name.** A change that removes or renames a field, or narrows a type, is a new version. The old version stays readable until every consumer has moved.
- **No extra fields.** Every object schema sets `additionalProperties` to false, so a misspelled field fails validation instead of passing silently.
- **Time.** Timestamps are UTC in ISO 8601 with seconds and a trailing Z. Dates without time use `YYYY-MM-DD`.
- **Identity.** Every record carries its own ID and the IDs it links to: a receipt names its order candidate, an acceptance its quote version, an event its shipment and leg, a release its invoice event.
- **Money.** Whole U.S. dollars as integers in the model. A production contract would add currency and minor units.
- **MODEL marking.** Example payloads use fictional organizations and references. No credentials, no customer data.

## The contracts

{.small cols 22,38,40}
| Contract | What it carries | Required fields |
|---|---|---|
| `quote_version.v1` | One version of a quote: kind, status, scope, charges by invoice event, validity, calculation and read-back. | approver, author, calculation_ref, charges, currency, equipment, incoterm, kind, missing_charges, named_place, price_exception, quote_id, read_back, status, valid_through, version |
| `order_receipt.v1` | One submission on one channel, with the fields it states, linked to one order candidate. | channel, customer, fields, order_id, po, receipt_id, received_at |
| `order_acceptance.v1` | The decision to accept an order against one exact quote version, by its holder. | accepted_at, accepted_by, conflicts, order_id, quote_id, quote_version, receipts, scope |
| `shipment.v1` | The shipment with its legs, owner, deputy, desk and verified milestones. | booking, container, customer, customs_state, deputy, desk, interim, legs, milestones, order_id, owner, pod_state, shipment_id |
| `leg_evidence.v1` | A partner event and its verdict: verified, quarantined or duplicate, with reasons. | actual, channel, container, kind, leg, location, received, refs, source, verdict |
| `task.v1` | A work item with assignee, deputy, due time, state and closing evidence. | assignee, created, dedupe_key, deputy, desk, due, evidence, kind, shipment_id, state, task_id |
| `handover.v1` | A file sent between desks: checklist, window, acceptance or interim custody. | accepted_at, accepted_by, checklist, from_desk, handover_id, interim_owner, sender, sent_at, shipment_id, state, to_desk, to_person, window_end |
| `customer_notice.v1` | One customer update: sender, last verified fact, action underway, next update time, state. | fact_key, kind, last_verified, next_update_at, notice_id, recipient, sender, sent_at, shipment_id, state, underway |
| `invoice_event_release.v1` | One invoice event: charges, prerequisites, readiness, Finance release and recipient. | amount_usd, charges, event_id, kind, ready_at, recipient, released_at, released_by, shipment_id, state |
| `roster_row.v1` | One mandate on the roster: holder, deputy, limit, review date and service window. | critical, deputy, limit, mandate, primary, review, scope |
| `desk_calendar.v1` | A desk's time zone, business hours, valid window and holidays. | business_days, closes, code, holidays, opens, time_zone, utc_offset_minutes |
| `channel.v1` | An approved or blocked channel for one purpose, with owner and sender identity. | address, id, medium, note, owner, purpose, status |

## Fields

### quote_version.v1

One version of a quote: kind, status, scope, charges by invoice event, validity, calculation and read-back.

| Field | Type | Required | Rule |
|---|---|---|---|
| `quote_id` | string | yes | at least 1 character |
| `version` | integer | yes | at least 1 |
| `kind` | string | yes | one of `firm`, `budgetary` |
| `status` | string | yes | one of `issued`, `withdrawn`, `superseded` |
| `currency` | string | yes | one of `USD` |
| `incoterm` | string | yes | at least 1 character |
| `named_place` | string | yes | at least 1 character |
| `equipment` | string | yes | at least 1 character |
| `valid_through` | string/null | yes | pattern `^\d{4}-\d{2}-\d{2}$` |
| `author` | string/null | yes | – |
| `approver` | string/null | yes | – |
| `price_exception` | boolean | yes | – |
| `calculation_ref` | string/null | yes | – |
| `read_back` | boolean | yes | – |
| `charges` | array | yes | items: object |
| `missing_charges` | array | yes | items: string |

### order_receipt.v1

One submission on one channel, with the fields it states, linked to one order candidate.

| Field | Type | Required | Rule |
|---|---|---|---|
| `receipt_id` | string | yes | at least 1 character |
| `order_id` | string | yes | at least 1 character |
| `channel` | string | yes | one of `EMAIL`, `EDI`, `PORTAL`, `CONFIRMATION` |
| `customer` | string | yes | at least 1 character |
| `po` | string | yes | at least 1 character |
| `received_at` | string | yes | pattern `^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$` |
| `fields` | object | yes | – |

### order_acceptance.v1

The decision to accept an order against one exact quote version, by its holder.

| Field | Type | Required | Rule |
|---|---|---|---|
| `order_id` | string | yes | at least 1 character |
| `accepted_by` | string | yes | at least 1 character |
| `accepted_at` | string | yes | pattern `^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$` |
| `quote_id` | string | yes | at least 1 character |
| `quote_version` | integer | yes | at least 1 |
| `scope` | object | yes | – |
| `receipts` | array | yes | items: string |
| `conflicts` | array | yes | items: object |

### shipment.v1

The shipment with its legs, owner, deputy, desk and verified milestones.

| Field | Type | Required | Rule |
|---|---|---|---|
| `shipment_id` | string | yes | at least 1 character |
| `order_id` | string | yes | at least 1 character |
| `customer` | string | yes | at least 1 character |
| `container` | string | yes | at least 1 character |
| `booking` | string | yes | at least 1 character |
| `owner` | string | yes | at least 1 character |
| `deputy` | string/null | yes | – |
| `desk` | string | yes | at least 1 character |
| `interim` | boolean | yes | – |
| `legs` | array | yes | items: object |
| `milestones` | array | yes | items: object |
| `pod_state` | string | yes | one of `NONE`, `RECEIVED`, `VERIFIED`, `RELEASED` |
| `customs_state` | string | yes | one of `NONE`, `HOLD`, `RELEASED` |

### leg_evidence.v1

A partner event and its verdict: verified, quarantined or duplicate, with reasons.

| Field | Type | Required | Rule |
|---|---|---|---|
| `source` | string | yes | at least 1 character |
| `kind` | string | yes | one of `PICKUP`, `GATE_IN`, `DEPARTURE`, `ARRIVAL`, `DISCHARGE`, `DELIVERY` |
| `refs` | object | yes | – |
| `container` | string | yes | at least 1 character |
| `leg` | string/null | yes | – |
| `location` | string | yes | at least 1 character |
| `actual` | string | yes | pattern `^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$` |
| `received` | string | yes | pattern `^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$` |
| `channel` | string | yes | at least 1 character |
| `verdict` | object | yes | – |

### task.v1

A work item with assignee, deputy, due time, state and closing evidence.

| Field | Type | Required | Rule |
|---|---|---|---|
| `task_id` | string | yes | at least 1 character |
| `kind` | string | yes | at least 1 character |
| `shipment_id` | string | yes | at least 1 character |
| `desk` | string | yes | at least 1 character |
| `assignee` | string | yes | at least 1 character |
| `deputy` | string/null | yes | – |
| `due` | string | yes | pattern `^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$` |
| `created` | string | yes | pattern `^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$` |
| `state` | string | yes | one of `OPEN`, `DONE` |
| `evidence` | string/null | yes | – |
| `dedupe_key` | string/null | yes | – |

### handover.v1

A file sent between desks: checklist, window, acceptance or interim custody.

| Field | Type | Required | Rule |
|---|---|---|---|
| `handover_id` | string | yes | at least 1 character |
| `shipment_id` | string | yes | at least 1 character |
| `sender` | string | yes | at least 1 character |
| `from_desk` | string | yes | at least 1 character |
| `to_desk` | string | yes | at least 1 character |
| `to_person` | string/null | yes | – |
| `sent_at` | string | yes | pattern `^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$` |
| `window_end` | string | yes | pattern `^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$` |
| `checklist` | object | yes | – |
| `state` | string | yes | one of `SENT`, `ACCEPTED`, `EXPIRED` |
| `accepted_by` | string/null | yes | – |
| `accepted_at` | string/null | yes | pattern `^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$` |
| `interim_owner` | string/null | yes | – |

### customer_notice.v1

One customer update: sender, last verified fact, action underway, next update time, state.

| Field | Type | Required | Rule |
|---|---|---|---|
| `notice_id` | string | yes | at least 1 character |
| `shipment_id` | string | yes | at least 1 character |
| `kind` | string | yes | one of `RECEIPT`, `OPERATIONAL` |
| `sender` | string | yes | at least 1 character |
| `fact_key` | string | yes | at least 1 character |
| `last_verified` | string | yes | at least 1 character |
| `underway` | string | yes | at least 1 character |
| `next_update_at` | string/null | yes | pattern `^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$` |
| `recipient` | string | yes | at least 1 character |
| `state` | string | yes | one of `DRAFT`, `REVIEW`, `BLOCKED`, `SENT` |
| `sent_at` | string/null | yes | pattern `^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$` |

### invoice_event_release.v1

One invoice event: charges, prerequisites, readiness, Finance release and recipient.

| Field | Type | Required | Rule |
|---|---|---|---|
| `event_id` | string | yes | at least 1 character |
| `kind` | string | yes | one of `FREIGHT`, `DESTINATION` |
| `shipment_id` | string | yes | at least 1 character |
| `amount_usd` | integer | yes | at least 0 |
| `charges` | array | yes | items: string |
| `state` | string | yes | one of `OPEN`, `READY`, `RELEASED` |
| `ready_at` | string/null | yes | pattern `^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$` |
| `released_at` | string/null | yes | pattern `^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$` |
| `released_by` | string/null | yes | – |
| `recipient` | string/null | yes | – |

### roster_row.v1

One mandate on the roster: holder, deputy, limit, review date and service window.

| Field | Type | Required | Rule |
|---|---|---|---|
| `mandate` | string | yes | at least 1 character |
| `scope` | string | yes | at least 1 character |
| `primary` | string | yes | – |
| `deputy` | string | yes | – |
| `limit` | string | yes | – |
| `review` | string | yes | – |
| `critical` | string | yes | one of `yes`, `no` |

### desk_calendar.v1

A desk's time zone, business hours, valid window and holidays.

| Field | Type | Required | Rule |
|---|---|---|---|
| `code` | string | yes | at least 1 character |
| `time_zone` | string | yes | at least 1 character |
| `utc_offset_minutes` | integer | yes | – |
| `opens` | string | yes | pattern `^\d{2}:\d{2}$` |
| `closes` | string | yes | pattern `^\d{2}:\d{2}$` |
| `business_days` | array | yes | items: string |
| `holidays` | array | yes | items: string |

### channel.v1

An approved or blocked channel for one purpose, with owner and sender identity.

| Field | Type | Required | Rule |
|---|---|---|---|
| `id` | string | yes | at least 1 character |
| `purpose` | string | yes | one of `customer_update`, `order_intake`, `partner_evidence`, `billing` |
| `medium` | string | yes | at least 1 character |
| `address` | string | yes | at least 1 character |
| `owner` | string | yes | at least 1 character |
| `status` | string | yes | one of `approved`, `test`, `blocked` |
| `note` | string | yes | – |
