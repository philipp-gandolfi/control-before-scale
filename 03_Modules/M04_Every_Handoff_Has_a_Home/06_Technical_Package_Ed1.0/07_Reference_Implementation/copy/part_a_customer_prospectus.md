# Shipment Data Exchange with Kinward Freight
<!-- kicker: Part A | Every Handoff Has a Home -->
<!-- deck: See your saved order and verified pickup under your own purchase order -->

### Know Kinward Freight has your order before a carrier books it

When you send an order, your shipping contact should be able to see that Kinward Freight has it. Kinward Freight reads the saved order back for your organization before any carrier booking and shows it under your purchase order.

When the assigned partner collects the container at the Kaiseraugst yard, the same record shows the pickup, its time and its place. An evidence ID on the record identifies the report behind it.

| MODEL EXAMPLE | What your contact sees |
|---|---|
| **Saved** | Jan. 12, 2027, 7:15 a.m. UTC. Kinward Freight matched the saved order to your purchase order and organization. |
| **Picked up** | Jan. 13, 2027, 6:10 a.m. UTC. The assigned pickup partner confirmed the actual collection. |

<!-- panel: Your invitation -->
Let's choose one order from the Kaiseraugst yard with one 40-foot high-cube container. Name one shipping contact to look for the saved order before carrier booking and the verified pickup on the same record. Your account manager will confirm when the trial can start.
<!-- /panel -->

The invitation follows Kinward Freight's test of the customer view and one supported pickup path. We agree the channel and the trial dates with you first.

*MODEL EXAMPLE. It shows no actual booking and no existing customer relationship.*

<!-- page -->
# Keep your purchase order through the route
<!-- kicker: Part A | The reference thread -->

Your purchase order, **PO-MODEL-8801**, is the reference at every step in the model. The two filled stamps show what the first trial covers. The light stations show where later modules could add an evidenced fact.

<!-- figure: route -->
| Station | Place | Role | Stamp | Time | Evidence line |
|---|---|---|---|---|---|
| Before 1 | Your purchase order | Kinward Freight | Saved | Jan. 12, 2027, 7:15 a.m. UTC | Read back for your organization |
| 1 | Kaiseraugst yard | The pickup partner | Picked up | Jan. 13, 2027, 6:10 a.m. UTC | Evidence ID EV-32993425AB28 from the assigned pickup partner |
| 2 | Duisburg terminal | Onto the barge | none (light ink) | no time | Route context. A later module, with its own proof |
| 3 | Rotterdam | Onto the vessel | none (light ink) | no time | Route context. A later module, with its own proof |
| 4 | Houston terminal | Off the vessel | none (light ink) | no time | Route context. A later module, with its own proof |
| 5 | Houston consignee | The last mile | none (light ink) | no time | Route context. A later module, with its own proof |

*Figure A1. Your purchase order stays on the thread. Source: canon/case.json, route.json and timeline.json.*

A terminal move does not establish delivery. Each later station needs its own proof before it appears on the customer record.

### The companies in this model

Shipper Rheinwerk Polymers. Consignee Bayou Compounding. The model partners are Truck Partner A, Barge Partner B, Ocean Carrier C and Drayage Partner D.

*MODEL EXAMPLE. It shows no actual booking and no existing customer relationship.*

<!-- page -->
# What your shipping contact sees
<!-- kicker: Part A | The shipper's card -->

This model card is frozen at Jan. 13, 2027, 7 a.m. UTC, after pickup and before any later station. It shows the words your shipping contact would read.

<!-- figure: card -->
```
MODEL EXAMPLE
It shows no actual booking and no existing customer relationship.

Rheinwerk Polymers · Shipping contact
Your purchase order PO-MODEL-8801

SAVED
Jan. 12, 2027, 7:15 a.m. UTC
Kinward Freight saved your order and read it back for your organization.
No carrier booking was needed for this step.

PICKED UP
Jan. 13, 2027, 6:10 a.m. UTC
Kaiseraugst yard · one 40-foot high-cube container, MODU4400018
Verified by Truck Partner A, the assigned pickup partner.
Evidence ID EV-32993425AB28

As of Jan. 13, 2027, 7 a.m. UTC.
Later stations are route context. Each appears in a later module, with its own proof.
Billing does not use this card.
```

1. **Purchase order.** Your usual customer reference stays visible.
2. **Saved.** Kinward Freight checked the stored order through your organization's authorized view before booking.
3. **Picked up.** Shown once Saved is visible. The evidence ID points to the assigned partner's actual report for this container, leg and place.
4. **Billing.** After Finance releases an invoice, your billing contact uses a separate view.

*Figure A2. The model shipping record. Source: canon/promises.json, labels.json and timeline.json.*

*MODEL EXAMPLE. It shows no actual booking and no existing customer relationship.*

<!-- page -->
# Agree who will read the first order
<!-- kicker: Part A | The agreement -->

Your account manager confirms the order and dates with your logistics lead and IT contact before the trial. Kinward Freight confirms the view and the pickup path before your contact uses it.

<!-- figure: agreement -->
| Your logistics lead | Your IT contact |
|---|---|
| Choose one order with one 40-foot high-cube container from the Kaiseraugst yard. | Confirm the existing registered order channel with Kinward Freight. |
| Choose a purchase order unique in your organization. | Confirm how the channel verifies your organization. |
| Name one shipping contact and a separate billing contact. | Confirm the shipping contact's access with Kinward Freight. |
| Check Saved before booking and Picked up with its evidence. | Agree formats and what to do if a message is resent. |
| Agree when to end the trial or pause publication. | Agree the test data, contact and approval for any change. |

*Figure A3. The customer agreement for the first trial. Source: canon/promises.json and channels.json.*

### What the first trial can show

- No status without named evidence.
- No delivery from a terminal arrival, a release or a gate-out.
- No rewrite of a verified event.
- No invoice on the shipping card.
- No view of another organization's order.
- No booking made and no message sent by the data exchange itself.

Kinward Freight pauses publication for this trial if the wrong organization could see an order, if a status appears without evidence or if you receive a second notice for one fact. Your account manager tells you, and Kinward Freight keeps you informed through your usual contact until the cause is fixed.

*MODEL EXAMPLE. It shows no actual booking and no existing customer relationship.*
