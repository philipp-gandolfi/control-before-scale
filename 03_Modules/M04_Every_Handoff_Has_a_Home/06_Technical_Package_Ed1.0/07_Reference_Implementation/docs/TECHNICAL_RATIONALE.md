# Technical rationale: Every Handoff Has a Home

PROPOSAL. MODEL data only. This file explains the choices in the offline reference so the package builder can carry them into 02_Technical_Design.md (decisions E-01 ff.) and the README of 07_Reference_Implementation (decisions D-01 ff.) without reinventing them.

## The shape in one paragraph

CargoWise remains the proposed system of record. CargoWise holds the operational record. It is one ingestion boundary with a small durable store: every customer order message and every partner message passes through it. Each message keeps its transport identity for audit. Each order keeps its business identity from Every Order Has a Home. Each physical event gets one evidence ID, whatever path delivered it. A fact and the outbox row that announces it commit in one transaction. Two projections read the store: shipping and billing. Exceptions become work items with an owner and a deputy.

## Decisions

| ID | Decision | Why | Proven by |
|---|---|---|---|
| D-01 | CargoWise stays the system of record. The reference holds identity, evidence and publication state only. | A portal or an adapter that computes its own status drifts from CargoWise and becomes a second record. | Part B, H0-S2 compare |
| D-02 | Two identities, never mixed. Order key: verified organization, namespace, customer order ID. Transport key: verified organization, channel and transport message ID for customers; authenticated source, path and transport message ID for partners. | A message ID is private and only unique inside its sender's scope. Keying it alone swallowed a second organization's order (GAP-01). | tests.test_identity |
| D-03 | The organization and the partner come from the channel envelope, never from the payload. A payload claim must match or the message is held. | The envelope is set by the adapter that authenticated the sender. The payload is content. | ORG_MISMATCH, SOURCE_MISMATCH tests |
| D-04 | Saved needs an authorized readback by a listed reader in the order's organization scope with a shipping-view entitlement. The observed key and facts hash must match. The readback must occur at or after receipt and strictly before the earliest booking. A reused reference must match the original check. | H0-S1 requires evidence that the customer can see the saved order before booking (GAP-09). | tests.test_readback |
| D-05 | Partner events bind through the booking. The booking assigns one partner to one leg of one order. The event must come from that authenticated partner, on that leg, for the ordered container, at the agreed place. | Partners know the booking they received, not the customer's order. The booking is also what makes a source authorized (GAP-03). | tests.test_binding |
| D-06 | The evidence ID is derived from the physical event: order key, leg, container, event, classifier, place and minute in UTC. Source and path are excluded. | The same pickup on three paths must be one fact with one notice (GAP-02). Each observation keeps its own IDs for audit. | tests.test_coalescing |
| D-07 | Parity compares eleven normalized fields and hashes them. Path, transport message ID, path reference, receive time and raw payload are excluded. | These are what decide what the customer sees. The excluded fields differ by design (GAP-06). | tests.test_parity, docs/PARITY_RECORD.md |
| D-08 | Exchanged times are ISO 8601 UTC with a Z, compared at minute precision. Explicit offsets convert. A time without a zone is refused as one work item. | A local portal time is normal. Guessing a zone is not (GAP-07). | tests.test_parity, tests.test_binding |
| D-09 | Customer facts and their outbox rows commit together. A verified pickup can wait internally for Saved. Dispatch checks pause before each attempt and uses a stable retry token. | A crash between two writes must not leave a customer fact without its notice (GAP-05). | tests.test_durability |
| D-10 | The pilot publishes Saved and Picked up under the same order. Picked up waits for the prebooking Saved receipt. Later-module events stay as internal evidence. | Publication stays within the evidence and stage Kinward Freight can prove. | tests.test_projection and tests.test_readback |
| D-11 | Holds recover by rule where the rule can tell. OUT_OF_ORDER and RELEASE_MISSING are promoted once the missing fact arrives. DELIVERY_UNVERIFIED upgrades when the proof arrives. CONFLICTING_ACTUAL and TIME_ORDER wait for Operations. | Recovery must be testable. Only the desk can choose between two real-world claims. | tests.test_guardrails |
| D-12 | An unusable partner payload in a verified envelope becomes one work item with an owner and a deputy from canon/work_items.json. A replay never opens a second item. | A message that does not bind is a work item, not a lost message and not a crash (GAP-08). | tests.test_binding |
| D-13 | Planned and estimated reports are stored as planned. They never publish and open no item. | Estimates are normal in partner feeds. They also set the reference time for the overdue check. | tests.test_binding, tests.test_guardrails |
| D-14 | Feed failures open one incident per outage at a configurable threshold (PROPOSAL: 3). A valid empty reply resets the count and keeps the last verified record. The next good reply closes the incident. | One incident per feed, not one ticket per container. | tests.test_guardrails |
| D-15 | Two projections. The shipping projection has no invoice field and never reads the invoices table. The billing view shows invoices after a Finance release. | A null field is still a field (GAP-04). Billing and shipping are different people. | tests.test_projection |
| D-16 | Decision rights come from canon/access.json and are enforced in code: pause and resume, invoice release, order acceptance, booking. | The role card is only real if the system refuses the calls a role may not make. | tests.test_guardrails |
| D-17 | Language per component: Python with the standard library for rules, normalizers, tests and tools; SQL for the store; JSON Schema 2020-12 for contracts; CSV for working files; Markdown for copy. | Each is the best fit for its job. Python runs offline with one command. SQL constraints are what survive a restart and port to the store IT names. JSON Schema can be validated from any language a path is built in. | tests.test_contracts |
| D-18 | The canon is the single source. Schemas, working files, the run sheet, the parity record, the fix map, the fixture manifest and the copy are generated. Fixtures are validated against the timeline. A test fails on any drift. | Three documents that each type a time will eventually disagree. | tests.test_canon |

## Data model (schema.sql)

| Table | Identity | Purpose |
|---|---|---|
| orders | order key | Business identity and the stored facts with their hash |
| transport_receipts | verified org, channel, transport message ID | One row per customer message, with its disposition |
| amendments | order key, proposed facts hash | Proposed changes. Stored facts never change here |
| readbacks | readback reference | Every readback, authorized or refused, with its reason |
| customer_receipts | order key | Saved. At most one per order, after an authorized prebooking readback |
| acceptances | order key | The desk's acceptance against the quote edition. Not a milestone |
| bookings | booking reference; order key and leg | Assigns one partner to one leg. Binds partner events |
| observations | authenticated source, path, transport message ID | Every partner message for audit, with its disposition |
| evidence | evidence ID | One physical event: verified, held or planned |
| milestones | order key, leg, container, kind | One verified milestone per slot |
| releases | order key, kind | Customs, line and terminal release, each its own record |
| outbox | retry token; order key, kind, subject | One notice per fact, written with the fact |
| work_items | dedupe key | One exception with owner, deputy, status and resolution |
| feeds, feed_incidents | feed; feed and incident number | Failure count and one incident per outage |
| invoices | order key, invoice reference | Billing only |
| publication_pauses | organization | The Lead's pause control |

## Delivery guarantee

The outbox delivers at least once. Every notice carries a stable retry token derived from the order key and the fact. If the process dies after the channel accepted a notice and before the outbox recorded it, the same token is sent again. The customer sees exactly one notice only if the customer channel deduplicates on the token. That behavior is OPEN (OP-06, owner IT).

## Scope limits of the offline reference

- CargoWise objects and field names. The native field map is fictional on purpose (OP-03).
- Network adapters, credentials and entitlements. The envelope stands in for what an adapter would verify.
- The desk flows that decide an amendment or choose the survivor of a conflict. They stay with Operations and are recorded as decisions, not automated.
- Orders with more than one container, rebooking of a leg and sequencing across legs.
- Whether a customer's purchase order is case-sensitive. The reference trims and upper-cases it (PROPOSAL, OPEN).
- An overdue check for legs other than the truck leg.
