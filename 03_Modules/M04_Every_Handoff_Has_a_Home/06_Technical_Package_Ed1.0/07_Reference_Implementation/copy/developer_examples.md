# Contracts and complete MODEL examples

Companion prospectus Part B uses excerpts from these examples. Kinward Freight's native map, entitlement and supported path remain OPEN until H0.

## What is in the pilot

| What the customer would see | In this offer | Where it belongs |
|---|---|---|
| Saved order under your purchase order | Yes | This offer |
| Pickup at the Kaiseraugst yard | Yes | This offer |
| Duisburg terminal handoff | No | Later module |
| Rotterdam and the vessel | No | Later module |
| Houston terminal | No | Later module |
| Houston consignee | No | Later module |
| Invoice on the same record, for the billing contact | No | Later module |

## Contracts

| Message | Who sees it | Purpose |
|---|---|---|
| `order.submitted.v1` | internal | One customer order message as received, after channel normalization. |
| `order.technical_receipt.v1` | internal | One transport message arrived. Not a customer status. |
| `order.readback.v1` | internal | Kinward Freight read the saved order back through a shipping-view entitlement. |
| `order.customer_receipt.v1` | customer (shipping view) | Saved. Published only after an authorized readback. |
| `order.amendment_proposed.v1` | internal (the shipping view shows only that a change is in review) | Different facts arrived under the same order key. Stored facts stay. |
| `order.accepted.v1` | internal | The desk accepted the order against the quote edition on the order. Not a milestone. |
| `leg.booking_confirmed.v1` | internal | A partner confirmed the booking for one leg. It assigns the partner and binds later partner events. Not a milestone. |
| `handoff.observation.v1` | internal (audit) | One partner message on one path, with its path-specific identifiers. |
| `handoff.evidence.v1` | internal | The normalized business evidence. Every path produces the same object. |
| `handoff.milestone_published.v1` | customer (shipping view) | One customer notice for one verified milestone in the published scope. |
| `release.recorded.v1` | internal | One release with its own record. A release is never delivery. |
| `delivery.verified.v1` | later module | Delivery from an authorized last-mile confirmation with a proof-of-delivery ID. |
| `feed.incident.v1` | internal (IT) | One incident per feed outage, not one per container. |
| `work.item.v1` | internal | One exception with an owner, a deputy and a recovery. |
| `invoice.released.v1` | billing view only | Finance released an invoice. Never part of the shipping projection. |

## Pickup payloads

portal:
```json
{
  "capture_id": "PRT-MODEL-5521",
  "partner": "TRK-MODEL-ALB",
  "job_no": "BK-MODEL-TRK-1",
  "leg": "Truck",
  "unit": "modu 4400018",
  "event": "Pickup completed",
  "status": "Actual",
  "where": "Kaiseraugst yard",
  "local_time": "2027-01-13T07:10",
  "utc_offset": "+01:00"
}
```

api_edi:
```json
{
  "interchange_ref": "IFT-MODEL-000452",
  "sender": "TRK-MODEL-ALB",
  "booking_ref": "BK-MODEL-TRK-1",
  "leg": "TRUCK",
  "equipment": "MODU4400018",
  "status_code": "PUC",
  "classifier": "ACT",
  "location": "KAISERAUGST-YARD",
  "event_datetime": "202701130610",
  "event_tz": "UTC"
}
```

native:
```json
{
  "NativeEventRef": "NTV-MODEL-77101",
  "SenderCode": "ALBTRK-MODEL",
  "TransportOrderRef": "BK-MODEL-TRK-1",
  "LegCode": "TRK",
  "ContainerNo": "MODU-4400018",
  "EventCode": "PUC",
  "EventType": "A",
  "LocationCode": "KAU-YARD-MODEL",
  "EventTimeUTC": "2027-01-13T06:10:27Z"
}
```

## Normalized pickup evidence

```json
{
  "message": "handoff.evidence.v1",
  "message_id": "MSG-6304FDD01295",
  "recorded_at": "2027-01-13T06:11:30Z",
  "order": {
    "org_id": "ORG-MODEL-RHEIN",
    "namespace": "PO",
    "customer_order_id": "PO-MODEL-8801"
  },
  "body": {
    "evidence_id": "EV-32993425AB28",
    "booking_ref": "BK-MODEL-TRK-1",
    "leg_id": "truck",
    "equipment_id": "MODU4400018",
    "kind": "pickup_completed",
    "place": "KAISERAUGST-YARD",
    "classifier": "ACT",
    "occurred_at": "2027-01-13T06:10:00Z",
    "source": "TRK-MODEL-ALB",
    "status": "verified",
    "reason": null,
    "parity_hash": "f6104226e69b3dfc2e2bd223fd98e3305b51168bf43594d68183e5e9ec447e81"
  }
}
```

## Publication payload

```json
{
  "body": {
    "evidence_id": "EV-32993425AB28",
    "kind": "pickup_completed",
    "label": "Picked up",
    "leg_id": "truck",
    "occurred_at": "2027-01-13T06:10:00Z",
    "place": "KAISERAUGST-YARD",
    "token": "NT-B4C5129ADE40"
  },
  "message": "handoff.milestone_published.v1",
  "message_id": "MSG-8B2625CF64AF",
  "order": {
    "customer_order_id": "PO-MODEL-8801",
    "namespace": "PO",
    "org_id": "ORG-MODEL-RHEIN"
  },
  "recorded_at": "2027-01-13T06:11:30Z"
}
```

## Evidence field comparison

| Field | Why it is compared |
|---|---|
| org_id | binds the event to the verified organization |
| namespace | part of the order key |
| customer_order_id | part of the order key |
| booking_ref | the assignment that binds a partner to one leg of one order |
| leg_id | the assigned leg |
| equipment_id | the container the event is about |
| kind | what happened |
| place | where it happened, checked against the agreed facility |
| classifier | actual versus planned |
| occurred_at | when it happened, UTC at minute precision |
| source | who reported it, after authentication |

## Success and guardrail references

- **H0-S1 Matched readback before booking.** One order and one technical receipt. The readback matches organization, namespace, purchase order and facts hash.
- **H0-S2 One authorized Kaiseraugst pickup.** Verified evidence with the canon evidence ID. One notice for the pickup.

- **H0-G01 Duplicate order message.** Duplicate. One order.
- **H0-G02 Same transport ID, different content, same organization.** Held. Stored order and receipt unchanged.
- **H0-G03 Same order by email after authorized extraction.** Without authorization: held with one item for the email pilot owner. With authorization: a copy on the same order.
- **H0-G04 Same transport ID from a second verified organization.** Two orders and two technical receipts. Neither is a duplicate.
- **H0-G05 Same purchase order from a second organization.** A separate order keyed by the other organization. Reads across organizations return nothing.
- **H0-G06 Readback that is not authorized.** No receipt for any refused readback. One IT work item for the order.
- **H0-G07 Same pickup on three paths.** One evidence ID and one milestone. One customer notice.
- **H0-G08 Pickup from a source that is not the assigned partner.** Rejected, no milestone, no notice. One work item each, routed to the Duisburg export desk or IT.
- **H0-G09 Pickup at the wrong facility.** Rejected as WRONG_PLACE. One work item for the Duisburg export desk.
- **H0-G10 Wrong container, wrong leg or wrong event.** Each rejected with its own reason and one work item. No milestone and no notice.
- **H0-G11 Planned versus actual.** The planned report is stored as planned, with no milestone, no notice and no work item. The actual pickup verifies and publishes once.
- **H0-G12 Conflicting second actual.** Held as CONFLICTING_ACTUAL for the Duisburg export desk. The first verified record stays.
- **H0-G13 Invoice stays out of the shipping projection.** The billing contact sees the invoice. The shipping projection has no invoice field at all.
- **H0-G14 Restart and replay.** No new receipt, evidence, milestone or notice. The shipping view is unchanged.
- **H0-G15 Interrupted write and resend.** Nothing half-written survives a failure before commit. The retry records the fact and its notice once.
- **H0-G16 Out-of-order event and recovery.** The early gate-out is held, not delivered. It is promoted by rule once its predecessors verify, and its work item closes.
- **H0-G17 Feed failure and recovery.** The last verified record is unchanged. One IT incident at the threshold, not one per container.
- **H0-G18 Terminal events and releases are not delivery.** No delivery from a terminal arrival, a gate-out or a release. Collection waits for the releases and is promoted when they are on file.
- **H0-G19 Amendment after the pickup.** Stored facts unchanged. Verified pickup unchanged.
- **H0-G20 Pause publication for the pilot scope.** No new notice attempt starts while paused. A send already started can finish. Resume sends each pending notice once.
- **H0-G21 Overdue pickup while the feed answers.** One Operations item for the Duisburg export desk, not an IT incident. It closes when the pickup verifies.
