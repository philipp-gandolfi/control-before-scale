# {{ offer.title }}
<!-- kicker: Part A | {{ offer.series }} -->
<!-- deck: {{ offer.subtitle }} -->

### {{ offer.headline }}

When you send an order, your shipping contact should be able to see that Kinward Freight has it. Kinward Freight reads the saved order back for your organization before any carrier booking and shows it under your purchase order.

When the assigned partner collects the container at the {{ pickup.place }}, the same record shows the pickup, its time and its place. An evidence ID on the record identifies the report behind it.

| MODEL EXAMPLE | What your contact sees |
|---|---|
| **Saved** | {{ time.saved }}. Kinward Freight matched the saved order to your purchase order and organization. |
| **Picked up** | {{ time.pickup }}. The assigned pickup partner confirmed the actual collection. |

<!-- panel: Your invitation -->
Let's choose one order from the {{ pickup.place }} with {{ equipment.label }}. Name one shipping contact to look for the saved order before carrier booking and the verified pickup on the same record. Your account manager will confirm when the trial can start.
<!-- /panel -->

The invitation follows Kinward Freight's test of the customer view and one supported pickup path. We agree the channel and the trial dates with you first.

*MODEL EXAMPLE. {{ labels.disclaimer }}*

<!-- page -->
# Keep your purchase order through the route
<!-- kicker: Part A | The reference thread -->

Your purchase order, **{{ po }}**, is the reference at every step in the model. The two filled stamps show what the first trial covers. The light stations show where later modules could add an evidenced fact.

<!-- figure: route -->
{{ stations_table }}

*Figure A1. Your purchase order stays on the thread. Source: canon/case.json, route.json and timeline.json.*

A terminal move does not establish delivery. Each later station needs its own proof before it appears on the customer record.

### The companies in this model

Shipper {{ label.shipper }}. Consignee {{ label.consignee }}. The model partners are {{ label.pickup_partner }}, {{ label.barge_partner }}, {{ label.ocean_partner }} and {{ label.dray_partner }}.

*MODEL EXAMPLE. {{ labels.disclaimer }}*

<!-- page -->
# What your shipping contact sees
<!-- kicker: Part A | The shipper's card -->

This model card is frozen at {{ time.card }}, after pickup and before any later station. It shows the words your shipping contact would read.

<!-- figure: card -->
{{ card }}

1. **Purchase order.** Your usual customer reference stays visible.
2. **Saved.** Kinward Freight checked the stored order through your organization's authorized view before booking.
3. **Picked up.** Shown once Saved is visible. The evidence ID points to the assigned partner's actual report for this container, leg and place.
4. **Billing.** After Finance releases an invoice, your billing contact uses a separate view.

*Figure A2. The model shipping record. Source: canon/promises.json, labels.json and timeline.json.*

*MODEL EXAMPLE. {{ labels.disclaimer }}*

<!-- page -->
# Agree who will read the first order
<!-- kicker: Part A | The agreement -->

Your account manager confirms the order and dates with your logistics lead and IT contact before the trial. Kinward Freight confirms the view and the pickup path before your contact uses it.

<!-- figure: agreement -->
| Your logistics lead | Your IT contact |
|---|---|
| Choose one order with {{ equipment.label }} from the {{ pickup.place }}. | Confirm the existing registered order channel with Kinward Freight. |
| Choose a purchase order unique in your organization. | Confirm how the channel verifies your organization. |
| Name one shipping contact and a separate billing contact. | Confirm the shipping contact's access with Kinward Freight. |
| Check Saved before booking and Picked up with its evidence. | Agree formats and what to do if a message is resent. |
| Agree when to end the trial or pause publication. | Agree the test data, contact and approval for any change. |

*Figure A3. The customer agreement for the first trial. Source: canon/promises.json and channels.json.*

### What the first trial can show

{{ will_not_claim }}

{{ pause_rule_customer }}

*MODEL EXAMPLE. {{ labels.disclaimer }}*
