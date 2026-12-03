# The bridge Kinward Freight runs today for R6: what it reads, computes and writes

Status: behavior description of a working tool beside CargoWise (workaround W6). Source: Run It Like a Shipment, Edition 1.0, Build Kit part 6. No code is included: this pack states requirements, and how CargoWise builds is WiseTech's decision. Use at Kinward Freight: OPEN.

## Why it exists

CargoWise does not yet return a step-level touchless rate. A small program outside it reads two approved exports once a week and writes one result file for the program cockpit. The cockpit displays the rate and never recalculates it. The structural weakness is the reason for R6: the system of proof is not the system of record. If the export is late, the measure is late. If a person acts and the log stays quiet, the step must be counted as not touchless.

## Inputs (two weekly CSV exports from CargoWise)

| Export | Columns | Notes |
|---|---|---|
| Jobs, one row per job in scope | JobRef, BranchCode, ProductGroup, CohortDate, SkipSteps (optional) | SkipSteps lists steps that do not apply by the agreed rule |
| Events, one row per recorded activity on a step | JobRef, Step, UserCode, EventTime (optional) | A blank user counts as no evidence |

Configuration: the user codes of service accounts (eAdaptor, workflow, feeds) count as automated; every other user is a person. Product groups map to GeneralCargo, Project or Other. An unmapped value, an unknown step or a duplicate job stops the run.

## Rules it applies

- Eight steps, one decision per job and step; repeated touches do not enlarge the count.
- Any event by a person makes the step manual.
- A step is touchless only when events show it ran and only automation touched it.
- A step with no event, or only events without a user, is not touchless and shows as unknown in the audit.
- A step that does not apply by rule leaves the count.
- All means all standard products. Project logistics is measured on its own and never folded into All.
- ISO weeks; one decimal, rounded half up.
- Never overwrite: a second run for the same week writes a new version of the file.

## Outputs

| File | Content |
|---|---|
| Rate file | Week, branch, product scope, touchless percent, source file names |
| Audit file | Per branch, product class and step: jobs, applicable, touchless, manual, unknown, not applicable. Counts only |
| Manifest | Engine version, week, SHA-256 and row counts of both exports, the config and both outputs, and every warning of the run. No job number |

No job number, customer, rate or name leaves the export in any output.

## What the native measure adds beyond the bridge

| Topic | Bridge today | Canonical measure (R6) |
|---|---|---|
| Actor | automation user or person | human, agent or system, never merged |
| Override | not distinguished | step.override with a reason, citing the completion |
| Reason | logged separately in the program tool | on the human event, from a versioned set mapped to a canonical family |
| Correction | a new file version for the week | step.corrected voids one event; upgrades are reported |
| Timing | weekly, after export | at completion, inside the system of record |
| Evidence | export rows | evidence references that resolve inside CargoWise |

## Retirement

The bridge retires when every acceptance criterion of R6 passes on the pilot scope and both the bridge and the native measure classify the same inspected cases the same way.
