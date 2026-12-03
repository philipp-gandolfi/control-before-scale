# Visual brief: companion prospectus and leadership brief

PROPOSAL. Every figure draws its values from the canon through tools/build_all.py. Use the Kinward Freight series styleguide v1.4 with its addendum for color and type. No carrier or partner logos, no maps, no software screenshots, no traffic-light colors. Verified is a stamp. Every figure that shows a company label also shows the mark MODEL EXAMPLE and this line: {{ labels.disclaimer }}

## A1. The reference thread (Part A, page 2)

Landscape spread. One dark thread runs left to right and passes through a hole in each station card, so it cannot be swapped per leg. The thread is labeled once: Your purchase order {{ po }}. The Kinward Freight display number is not printed until Kinward Freight confirms which number exists before booking (OP-02).

Each station card has five lines: place, role, stamp, time, evidence line.

{{ stations_table }}

Stations 2 to 5 use the same drawing in a lighter ink. Caption under them: Route context. Each station appears in a later module, with its own proof. One sentence is set apart under the Houston terminal card: A terminal move is not delivery.

## A2. The shipper's card (Part A, page 3)

Portrait, the size of a phone. It is a document, not a drawing of a CargoWise screen. Frozen at {{ time.card }}, after the pickup and before any later station. Text exactly as rendered:

{{ card }}

Four numbered callouts sit beside the card: the purchase order as the reference, what Saved rests on, what Picked up rests on and the absent invoice.

## A3. The agreement grid (Part A, page 4)

Two columns side by side: what the logistics lead agrees and what the IT contact agrees, five short lines each. Under them a slim bar with the will-not-claim list. No icons.

## B1. The boundary (Part B, page 2)

The diagram in copy/part_b_it_and_developers.md, redrawn in the series style. Customer channels on the left, partner paths on the right, one rule in the middle, the outbox below it and the three views at the bottom. Draw the booking as the bridge that binds a partner event to the order key. Mark each attachment point OPEN until H0.

## B2. One pickup, three payloads, one evidence (Part B, page 3)

Three narrow cards at the top, one per path, each showing its own field names and its own time format. Arrows converge on one evidence card with the evidence ID {{ pickup.evidence_id }} and the time {{ iso.pickup }}. A single notice card below it. Beside the evidence card, the compared fields in one column and the audit-only fields in a second, lighter column.

## B3. The test ladder (Part B, page 4)

Five rungs from bottom to top: offline reference, H0 in the test company, G1, one customer trial, production support. H0 shows two filled boxes for the success checks and {{ guardrail_count }} small boxes for the guardrails, all marked OPEN.

## L1. The brief figure (leadership brief, page 4)

A compact version of A1 for one page: the thread, two filled stamps (Saved at {{ time.saved }}, Picked up at {{ time.pickup }}) and four light stations. Under it, one line: Each step changes only when its evidence is on file.
