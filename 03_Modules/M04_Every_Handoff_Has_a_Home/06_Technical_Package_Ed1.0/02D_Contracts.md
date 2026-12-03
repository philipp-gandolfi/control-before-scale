# Data contracts

15 versioned messages. The schemas are generated from `canon/messages.json`.

Each contract names its reader and writer. Organization, namespace and customer order ID travel in the order envelope where required. The raw transport message ID stays in internal audit.

The readback contract describes the recorded result. The readback adapter must supply the observed order key separately to the reference check. A readback reference is bound to its original check.

## order.submitted.v1

One customer order message as received, after channel normalization.

**Visibility** internal  |  **Producer** intake boundary (EDI, email after authorized extraction, portal)  |  **Consumer** handoff home  |  **Order key** required

| Body field | Type or value | Required |
| --- | --- | --- |
| channel | channel | Yes |
| verified_org | string | Yes |
| transport_message_id | id | Yes |
| received_at | utc_timestamp | Yes |
| payload_hash | hash | Yes |
| facts | facts | Yes |
| extraction | object | No |

Schema `07_Reference_Implementation/schemas/order.submitted.v1.schema.json`.

## order.technical_receipt.v1

One transport message arrived. Not a customer status.

**Visibility** internal  |  **Producer** handoff home  |  **Consumer** desk, IT  |  **Order key** optional

| Body field | Type or value | Required |
| --- | --- | --- |
| receipt_id | id | Yes |
| channel | channel | Yes |
| transport_message_id | id | Yes |
| received_at | utc_timestamp | Yes |
| disposition | created, copy, amendment, held | Yes |
| reason | nullable_text | Yes |

Schema `07_Reference_Implementation/schemas/order.technical_receipt.v1.schema.json`.

## order.readback.v1

Kinward Freight read the saved order back through a shipping-view entitlement.

**Visibility** internal  |  **Producer** readback service  |  **Consumer** handoff home  |  **Order key** required

| Body field | Type or value | Required |
| --- | --- | --- |
| readback_ref | id | Yes |
| reader | string | Yes |
| view_org | string | Yes |
| entitlement | string | Yes |
| facts_hash | hash | Yes |
| at | utc_timestamp | Yes |
| authorized | boolean | Yes |
| reason | nullable_text | Yes |

Schema `07_Reference_Implementation/schemas/order.readback.v1.schema.json`.

## order.customer_receipt.v1

Saved. Published only after an authorized readback.

**Visibility** customer (shipping view)  |  **Producer** handoff home  |  **Consumer** customer view  |  **Order key** required

| Body field | Type or value | Required |
| --- | --- | --- |
| receipt_id | id | Yes |
| purchase_order_reference | string | Yes |
| saved_at | utc_timestamp | Yes |
| readback_ref | id | Yes |
| token | id | Yes |

Schema `07_Reference_Implementation/schemas/order.customer_receipt.v1.schema.json`.

## order.amendment_proposed.v1

Different facts arrived under the same order key. Stored facts stay.

**Visibility** internal (the shipping view shows only that a change is in review)  |  **Producer** handoff home  |  **Consumer** Duisburg export desk  |  **Order key** required

| Body field | Type or value | Required |
| --- | --- | --- |
| amendment_id | id | Yes |
| proposed_facts_hash | hash | Yes |
| proposed_at | utc_timestamp | Yes |
| status | proposed | Yes |

Schema `07_Reference_Implementation/schemas/order.amendment_proposed.v1.schema.json`.

## order.accepted.v1

The desk accepted the order against the quote edition on the order. Not a milestone.

**Visibility** internal  |  **Producer** Duisburg export desk  |  **Consumer** handoff home  |  **Order key** required

| Body field | Type or value | Required |
| --- | --- | --- |
| accepted_at | utc_timestamp | Yes |
| accepted_by | role | Yes |
| quote_id | string | Yes |
| quote_edition | integer | Yes |

Schema `07_Reference_Implementation/schemas/order.accepted.v1.schema.json`.

## leg.booking_confirmed.v1

A partner confirmed the booking for one leg. It assigns the partner and binds later partner events. Not a milestone.

**Visibility** internal  |  **Producer** operating desk from the partner confirmation  |  **Consumer** handoff home  |  **Order key** required

| Body field | Type or value | Required |
| --- | --- | --- |
| booking_ref | id | Yes |
| leg_id | leg | Yes |
| partner_id | string | Yes |
| confirmed_at | utc_timestamp | Yes |

Schema `07_Reference_Implementation/schemas/leg.booking_confirmed.v1.schema.json`.

## handoff.observation.v1

One partner message on one path, with its path-specific identifiers.

**Visibility** internal (audit)  |  **Producer** ingestion boundary  |  **Consumer** audit, Integration Lead  |  **Order key** optional

| Body field | Type or value | Required |
| --- | --- | --- |
| observation_id | id | Yes |
| path | path | Yes |
| source | string | Yes |
| transport_message_id | id | Yes |
| path_ref | nullable_text | Yes |
| received_at | utc_timestamp | Yes |
| payload_hash | hash | Yes |
| disposition | accepted, coalesced, rejected, held, planned | Yes |
| reason | nullable_text | Yes |
| evidence_id | nullable_text | Yes |

Schema `07_Reference_Implementation/schemas/handoff.observation.v1.schema.json`.

## handoff.evidence.v1

The normalized business evidence. Every path produces the same object.

**Visibility** internal  |  **Producer** ingestion boundary  |  **Consumer** rules, desks, IT  |  **Order key** required

| Body field | Type or value | Required |
| --- | --- | --- |
| evidence_id | id | Yes |
| booking_ref | id | Yes |
| leg_id | leg | Yes |
| equipment_id | string | Yes |
| kind | kind | Yes |
| place | string | Yes |
| classifier | classifier | Yes |
| occurred_at | utc_timestamp | Yes |
| source | string | Yes |
| status | verified, held, planned | Yes |
| reason | nullable_text | Yes |
| parity_hash | hash | Yes |

Schema `07_Reference_Implementation/schemas/handoff.evidence.v1.schema.json`.

## handoff.milestone_published.v1

One customer notice for one verified milestone in the published scope.

**Visibility** customer (shipping view)  |  **Producer** outbox  |  **Consumer** customer view  |  **Order key** required

| Body field | Type or value | Required |
| --- | --- | --- |
| token | id | Yes |
| label | string | Yes |
| leg_id | leg | Yes |
| kind | kind | Yes |
| place | string | Yes |
| occurred_at | utc_timestamp | Yes |
| evidence_id | id | Yes |

Schema `07_Reference_Implementation/schemas/handoff.milestone_published.v1.schema.json`.

## release.recorded.v1

One release with its own record. A release is never delivery.

**Visibility** internal  |  **Producer** Houston import desk  |  **Consumer** handoff home  |  **Order key** required

| Body field | Type or value | Required |
| --- | --- | --- |
| kind | customs, line, terminal | Yes |
| reference | id | Yes |
| released_at | utc_timestamp | Yes |
| source | string | Yes |

Schema `07_Reference_Implementation/schemas/release.recorded.v1.schema.json`.

## delivery.verified.v1

Delivery from an authorized last-mile confirmation with a proof-of-delivery ID.

**Visibility** later module  |  **Producer** handoff home  |  **Consumer** customer view in a later module  |  **Order key** required

| Body field | Type or value | Required |
| --- | --- | --- |
| evidence_id | id | Yes |
| delivered_at | utc_timestamp | Yes |
| pod_id | id | Yes |
| authorizer | last_mile | Yes |

Schema `07_Reference_Implementation/schemas/delivery.verified.v1.schema.json`.

## feed.incident.v1

One incident per feed outage, not one per container.

**Visibility** internal (IT)  |  **Producer** handoff home  |  **Consumer** IT  |  **Order key** none

| Body field | Type or value | Required |
| --- | --- | --- |
| feed_id | id | Yes |
| incident_id | id | Yes |
| opened_at | utc_timestamp | Yes |
| failures | integer | Yes |
| affected_orders | array | Yes |
| status | open, closed | Yes |
| closed_at | ['string', 'null'] | Yes |

Schema `07_Reference_Implementation/schemas/feed.incident.v1.schema.json`.

## work.item.v1

One exception with an owner, a deputy and a recovery.

**Visibility** internal  |  **Producer** handoff home  |  **Consumer** owning desk or IT  |  **Order key** optional

| Body field | Type or value | Required |
| --- | --- | --- |
| work_id | id | Yes |
| kind | string | Yes |
| owner_role | role | Yes |
| deputy_role | role | Yes |
| opened_at | utc_timestamp | Yes |
| status | open, closed | Yes |
| detail | string | Yes |
| recovery | string | Yes |
| closed_at | ['string', 'null'] | Yes |
| resolution | nullable_text | Yes |

Schema `07_Reference_Implementation/schemas/work.item.v1.schema.json`.

## invoice.released.v1

Finance released an invoice. Never part of the shipping projection.

**Visibility** billing view only  |  **Producer** Finance  |  **Consumer** billing view  |  **Order key** required

| Body field | Type or value | Required |
| --- | --- | --- |
| invoice_ref | id | Yes |
| released_at | utc_timestamp | Yes |
| released_by | finance | Yes |

Schema `07_Reference_Implementation/schemas/invoice.released.v1.schema.json`.
