# Questions and H0 checklist

15 decisions for Kinward Freight. Each is OPEN. Date and keep the evidence before changing the register.

## Before H0

- Confirm the prebooking view, authorized test company, Lead and deputy at G0.
- Provision shipping entitlements for both model organizations and a separate billing entitlement.
- Register the intake and partner path. Ensure a confirmed test booking can bind the assigned source, leg, container and yard.
- Capture the observed order key, matching facts hash and time. Record the earliest booking time separately.
- Start with the authorized comparison. Use only a test write IT named.

## OP-01 · Customer view before booking

**BLOCKING** Blocks H0 and the customer offer. Without it there is no receipt to sell.

Can the existing customer entry point or CargoWise Neo show the saved order to the authorized shipping contact before any booking, for that organization only?

**Owner** CargoWise administrator with IT; sponsor decides at G0  |  **Gate** G0, before H0

**Evidence** H0-S1 record with readback reference, view, entitlement, time and operator

**Updates** canon/promises.json, copy Part A pages 1 and 3, leadership brief pages 1, 9 and 11, H0-S1

## OP-02 · Kinward Freight number before booking

**Scope condition** No. Customer text prints the purchase order alone until answered.

Which CargoWise number, if any, exists before booking and may be shown?

**Owner** CargoWise administrator  |  **Gate** H0

**Evidence** H0-S1 record

**Updates** canon/case.json order.display_number, copy Part A card and route thread

## OP-03 · Native record and fields

**BLOCKING** Blocks a native PASS. The other paths can still run.

Which CargoWise object carries the order before booking and the pickup event, and which fields map to the parity fields?

**Owner** CargoWise integration team  |  **Gate** H0

**Evidence** Signed field map plus an H0-S2 run on the native path

**Updates** src/handoff_home/normalize.py native field map, fixtures/evidence/pickup_native_PU-NATIVE-1.json, run sheet native rows

## OP-04 · Pickup partner profile

**BLOCKING** Blocks H0-S2 on that path.

Which path can the Kaiseraugst pickup partner actually use, how is it authenticated and how does it number and resend messages?

**Owner** Integration Lead with IT  |  **Gate** H0

**Evidence** Supported-channel register entry plus an H0-S2 run on that path

**Updates** canon/channels.json, run sheet, copy Part B attachment points

## OP-05 · Equipment and facility matching

**BLOCKING** Blocks H0-S2 and H0-G09.

What is the Kaiseraugst yard code in Kinward Freight's location master, how do container numbers arrive and how does the booking reference reach the partner?

**Owner** CargoWise administrator with the Duisburg export desk  |  **Gate** H0

**Evidence** Location master extract plus H0-G09 and H0-G10 runs

**Updates** canon/case.json places and aliases, normalize_equipment_id, tests.test_binding

## OP-06 · Publication store and downstream deduplication

**BLOCKING** Blocks the customer trial, not H0.

Which store that IT already backs up holds transport, evidence and outbox identity, and does the customer channel deduplicate on the retry token?

**Owner** IT  |  **Gate** G1

**Evidence** Named store plus H0-G14 and H0-G15 runs in test

**Updates** src/handoff_home/schema.sql port, 02_Technical_Design decisions, H0-G14, H0-G15

## OP-07 · Rights to write

**Scope condition** No. The default is no write: H0 compares normalized evidence only.

May any operation write to CargoWise in the test company, and who approves it?

**Owner** IT with the CargoWise integration team  |  **Gate** H0

**Evidence** Named operation and approval record

**Updates** run sheet, copy Part B attachment points, 02_Technical_Design

## OP-08 · Branch responsibilities

**BLOCKING** Blocks the customer trial.

Who in Duisburg export and Houston import owns each work item kind, who deputizes, during which hours and with which due windows?

**Owner** Branch operations leads  |  **Gate** G1

**Evidence** Signed work-item routing sheet

**Updates** canon/work_items.json, exports/work_item_routing.csv, role card

## OP-09 · Test approval and test company

**BLOCKING** Blocks H0.

Who authorizes the H0 scope, which test company is used and who operates the test?

**Owner** Sponsor with the CargoWise administrator  |  **Gate** G0

**Evidence** G0 record

**Updates** canon/case.json test_company, run sheet header

## OP-10 · Lead and deputy

**BLOCKING** Blocks the customer invitation and H0.

Who is the Customer and Partner Integration Lead, and who is the deputy?

**Owner** Sponsor  |  **Gate** G0

**Evidence** G0 record

**Updates** role card, exports/decision_register.csv

## OP-11 · Thresholds and windows

**Scope condition** No for H0 (MODEL values in tests). Yes for the trial.

Feed failure threshold (proposal 3), pickup overdue window and minute precision for time comparison.

**Owner** IT for the threshold, branch operations for windows, Lead for precision  |  **Gate** G1

**Evidence** Values recorded in canon/parameters.json and signed

**Updates** canon/parameters.json, tests.test_guardrails

## OP-12 · Releases before Houston collection

**Scope condition** No. Not in the first proof.

Does Houston dray wait on customs, line and terminal release as three separate gates?

**Owner** Houston import desk  |  **Gate** Later module

**Evidence** Desk confirmation

**Updates** canon/route.json, tests.test_guardrails

## OP-13 · Email intake join

**Scope condition** Only for email.

Must an emailed order pass through the email intake pilot (authorized extraction) before this intake sees it?

**Owner** Email pilot owner with IT  |  **Gate** H0, if email is in scope

**Evidence** H0-G03 run

**Updates** canon/channels.json, normalize email field map

## OP-14 · Trial scope and pause procedure

**BLOCKING** Blocks the customer trial.

Trial length, the steps of the pause procedure and who is told.

**Owner** Lead with the account manager; sponsor approves  |  **Gate** G1

**Evidence** Written trial agreement

**Updates** copy Part A page 4, role card, canon/promises.json pause_rule

## OP-15 · Partner time zones and precision

**BLOCKING** Blocks H0-S2 on a path that sends time without a zone.

Does each path send UTC, local time with an offset or local time without one, and is minute precision enough?

**Owner** Integration Lead with IT  |  **Gate** H0

**Evidence** H0-S2 per path

**Updates** src/handoff_home/normalize.py, canon/parameters.json time_compare_precision
