# Kinward Freight · CargoWise engineering pack

**Annex D to "From Case Study to Co-Author"** · Discussion draft for Kinward Freight's review · November 2026
Sender: Kinward Freight. Prepared with Gandolfi Insight. Not a statement of Kinward Freight policy until Kinward Freight releases it.

## What this is

The machine-readable form of the eight requirements in the paper, for the teams that build and test CargoWise: product management, solution architecture, engineering, data, QA and security. Every file is plain text (CSV, YAML, JSON, Gherkin, Markdown) and can be imported, validated or diffed as it is.

The pack states outcomes and tests. It prescribes no build. Its code tests and never builds: the conformance kit checks an implementation from the outside. The pack holds no Kinward Freight data, no customer data, no targets, no baselines and no prices.

## The first task: the capability map

The paper's 90-day plan starts with one piece of work: classify each requirement against what CargoWise already does. This pack makes that work a file.

1. Open `requirements/acceptance-criteria.csv`: 42 acceptance criteria across R1 to R8.
2. For each criterion, set `cw1_class` to one of four values and add a short `cw1_answer`:

| cw1_class | Meaning |
|---|---|
| `in_cargowise` | CargoWise meets the criterion today; `cw1_answer` names the capability |
| `configuration` | Existing capability, configured differently |
| `data_or_policy_at_kinward` | The fix is Kinward Freight's data or operating rule, not the product |
| `product_question` | A question for the product roadmap |

Only `product_question` enters the product discussion. The completed file is the capability map.

## Start here, by role

| Role | Files |
|---|---|
| Product management | `requirements/requirements.csv` (8 epics), `requirements/acceptance-criteria.csv` (42 items) |
| Architecture and engineering | `contract/` (event contract), `rules/` (rules as data) |
| Data and analytics | `measurement/` (touchless definition, measure catalog, charter template) |
| QA | `tests/features/` (acceptance tests), `tests/golden/` (test vectors with expected results), `pytest` and the `cw1kit` command line |
| Security | `contract/payload-policy.yaml`, `contract/step-event.schema.json` |
| Account team | `bridges/workaround-ledger.csv`, `bridges/touchless-engine-bridge.md` |

Both CSV files in `requirements/` import directly into Jira or Azure DevOps: requirements as epics, acceptance criteria as items linked by `requirement_id`.

## Contents

| Path | What it holds |
|---|---|
| `requirements/requirements.csv` | R1 to R8: priority, problem, requirement, outcome, measures, boundary, what each builds on |
| `requirements/acceptance-criteria.csv` | One row per acceptance criterion, with its test and empty columns for CargoWise's answer |
| `contract/step-event.schema.json` | JSON Schema (2020-12) of the step event: six event types, common fields, default payload |
| `contract/steps.yaml` | The eight canonical steps, what touchless means for each, product classes, actor types |
| `contract/reason-families.yaml` | The eight canonical reason families |
| `contract/reason-code-mapping.template.csv` | How a customer maps its own reason codes onto the families |
| `contract/payload-policy.yaml` | Default grant, refused content, subscriptions, channels, security review items |
| `contract/examples/` | 7 valid and 8 invalid events, with the expected result for each |
| `measurement/touchless-measure.md` | The canonical touchless definition, counting cases and protecting rules |
| `measurement/measures.yaml` | One definition per measure, for all eight requirements and the four service checks |
| `measurement/measurement-charter.template.yaml` | What both sides freeze before the first release |
| `rules/` | Rules for intake (R1), rate governance (R2), profit split (R4), extract (R5), compliance gate and project logistics (R8) |
| `tests/features/` | Gherkin acceptance tests, one file per requirement, tagged by criterion |
| `tests/golden/` | Synthetic jobs and events with the expected class of every step and the expected rates |
| `bridges/` | The eight workarounds Kinward Freight specified beside CargoWise, and the behavior of the touchless bridge |
| `measurement/red-team-findings.csv` | 22 ways to make the rate look better than the work, or to count wrongly, with their status and test |
| `measurement/proposals.yaml` | Ten proposals from the review, three of them decided, each with its decision owner |
| `pyproject.toml`, `src/cw1kit/` | The conformance kit (Python 3.12) |
| `tests/test_*.py` | 304 tests of the kit, offline |
| `docs/modules.md` | Data formats and use of the modules contract, diff and intake_eval |
| `LICENSE`, `NOTICE` | Apache License 2.0 for the conformance kit |
| `ASSUMPTIONS.md` | Fourteen assumptions that make published rules computable, each with its decision owner |
| `CHANGELOG.md` | Changes to this pack |
| `MANIFEST.sha256` | SHA-256 of every file; check with `sha256sum -c MANIFEST.sha256` |

## Conformance

- **Event producer:** every message validates against `contract/step-event.schema.json`, and the examples in `contract/examples/` are accepted or rejected as `expected-results.csv` states.
- **Touchless measure:** from `tests/golden/jobs.csv` and `events.jsonl`, an implementation reproduces `expected-step-classification.csv` and `expected-rates.csv` exactly.
- **Each requirement:** passes or fails on its acceptance criteria, whatever any branch achieves.

## The conformance kit (cw1kit)

Code that tests, never code that builds. The kit reads files and messages in the formats of this pack and checks any implementation from the outside.

| Module | What it does | Requirements |
|---|---|---|
| `measure` | Reference oracle of the touchless definition: every job step classified, numbers per scope; reproduces the golden files exactly | R6, R8 |
| `invariants`, `synth` | 14 metamorphic invariants on seeded synthetic histories, such as "absent evidence never improves the rate"; `tests/test_mutants.py` shows that they catch seven deliberately broken measures | R6 |
| `diff` | Parallel run: native results against the oracle, case by case, with a verdict and a Wilson interval for the agreement | R6-AC6 |
| `contract` | Event validation with line numbers, conflicting redelivery, payload guard for amounts, e-mail addresses and names in text fields, reason mappings, charter lint | R6, R7 |
| `compat` | Classifies every change between two schema versions (BACKWARD, FORWARD, FULL) and checks the version bump | R7-AC6 |
| `stream` | Reference subscriber and replay: de-duplication, watermark, order, latency percentiles, completeness M-R7-01; file bridge and optional HTTP | R7 |
| `intake_eval` | AI intake on field level: wrongly confirmed fields, review load, duplicates, invented parties; risk-coverage curve; confirmation thresholds by conformal risk control and learn-then-test | R1 |

```sh
python -m pip install -e ".[test]"
pytest                                   # 304 tests, offline
cw1kit measure --jobs tests/golden/jobs.csv --events tests/golden/events.jsonl --week 2026-W49
cw1kit diff --jobs tests/golden/jobs.csv --events tests/golden/events.jsonl --week 2026-W49 --native-steps native.csv
cw1kit validate events.jsonl
cw1kit compat old.schema.json new.schema.json --old-version 0.1.0 --new-version 0.2.0
cw1kit props --runs 200
```

Python 3.12, `mypy --strict` and `ruff` without findings. Runtime dependencies: `jsonschema` and `pyyaml`. Optional: `starlette` and `uvicorn` for HTTP intake, `hypothesis` for extra property runs. The Gherkin files in `tests/features/` run in SpecFlow; WiseTech binds the steps to its own system.

**License:** the kit is licensed under the Apache License 2.0 (`LICENSE`, `NOTICE`).

## Status marks

| Mark | Meaning |
|---|---|
| PROPOSAL | A rule, requirement, definition or step this pack proposes. Not a result |
| OPEN | Not yet measured or decided. Never zero, never an estimate |
| SOURCED | Checked at a public source on Nov. 27, 2026; listed in the paper's notes |
| UNVERIFIED | A product capability not established from public pages; to be confirmed with the CargoWise product team |
| MODEL | Synthetic data for tests. Not Kinward Freight's |

## Principles

- **Requirements, not builds.** Kinward Freight supplies problems, outcomes, tests and cases. WiseTech decides how to build and owns what it builds, including the canonical step codes, the actor taxonomy and the event schema.
- **Kinward Freight keeps what is Kinward Freight's:** its policies, its tables (such as the profit-split defaults), its reason labels and its operational data. They are shared in the working session at Kinward Freight's discretion.
- **Configuration, not tenant code.** What generalizes is the event, the actor type and the gate. What stays local is the content of the tables.
- **One canonical definition.** WiseTech owns the step codes, the actor taxonomy and the rule that a step without evidence counts as manual. The customer owns its labels and decides which steps apply to which products.
- **The boundary test.** Shipment facts are emitted. Program facts only subscribe. A tool that needs both in one writable store is a second system.
- **Data moves only under agreed safeguards.** No use beyond the pilot, including any training of models, is implied unless both sides agree to it separately.

## What this pack does not contain

No Kinward Freight figures, baselines or targets. No customer, party or rate data. No prices or contract terms. No production code and no code that rebuilds CargoWise or reads its internals. No statement about other WiseTech customers. All identifiers in examples and tests are synthetic.

CargoWise and eAdaptor are trademarks of WiseTech Global. Microsoft 365, Teams, Access, Excel and Power BI are trademarks of Microsoft Corporation.
