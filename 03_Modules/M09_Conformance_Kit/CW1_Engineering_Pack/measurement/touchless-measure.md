# Touchless rate: the canonical definition (R6)

Status: PROPOSAL. Source: "From Case Study to Co-Author", Exhibit 8, Exhibit 9 and Annex B; Run It Like a Shipment, Edition 1.0, chapter 2. Rules marked *derived* make the published rules computable; they are listed in `ASSUMPTIONS.md` for confirmation.

This pack contains no target and no baseline. A product requirement passes or fails on its acceptance criteria, whatever any branch achieves.

## 1. Unit and scope

- **Unit:** the step of a job, never the shipment. Each job has the eight steps in `contract/steps.yaml`.
- **Scope:** company code, reporting scope (`all_standard`, `general_cargo`, `other`, `project`), ISO week (Monday to Sunday, UTC).
- **Cohort:** a job enters a week by its cohort date, a job attribute fixed in the measurement charter. Event times do not move a job between weeks. *(derived, A-04)*
- **Project logistics** is reported on its own and is never part of `all_standard`.

## 2. Classification of one step

Input: all events of the job and step (`contract/step-event.schema.json`).

0. **Integrity and order.** Events are de-duplicated by `event_id`. The same `event_id` with different content is refused. Every "latest" and "later" uses `occurred_at`, then `event_id`; the order of a file or of a delivery is never an input. *(derived, A-11, A-12)*
1. **Voids.** A `step.corrected` event voids the event it cites. Voided events and correction events are left out of steps 2 to 4. *(derived, A-05)*
2. **Applicability.** The latest `step.applicable` event decides. It comes from a rule (`actor_type` system, `rule_version` required). Without such an event, the step is applicable. A not-applicable step leaves the numerator and the denominator. A step that carries a human work event stays applicable, whatever a later scope decision says. *(derived, A-13)*
3. **Work events.** The remaining `step.completed`, `step.override`, `step.exception` and `step.evidence` events.
4. **Class:**

| Condition on the work events | Class | Counts as touchless |
|---|---|---|
| Any event with `actor_type` human *(derived, A-07)* | manual | no |
| No human event, an unvoided blocking exception *(derived, A-14)* | unknown (held); a bare completion by an agent or a system does not release the hold | no |
| No human event, at least one completion by an agent or a system | touchless (actor of the latest completion: agent or system) | yes |
| No completion at all | unknown | no |

The five published cases, as they classify:

| Case | Class |
|---|---|
| An agent completes the step from a valid source, and nobody changes it | touchless |
| A person approves this particular step before it proceeds | manual, with a reason |
| A person touches the same step three times | one manual step; three diagnostic events |
| The record shows no completion at all | unknown: not touchless, lowers the evidence coverage. R6-AC4 says such a step "counts as manual": it counts as not touchless in the rate and as not evidenced in the coverage |
| A person reopens a step an agent had completed | manual (override, with a reason); the agent's completion stays in the history |

## 3. The numbers

- **Applicable steps** = touchless + manual + unknown.
- **Touchless rate (M-R6-01)** = touchless ÷ applicable steps × 100, rounded half up to one decimal.
- **Evidence coverage (M-R6-02)** = (touchless + manual) ÷ applicable steps × 100. An unknown step has no evidence.
- **Reported beside the rate:** touchless by agent and touchless by system, separately; open exceptions; correction upgrades.
- **Correction upgrade:** a step that would be touchless once the voided events are taken out, and is not touchless without the correction. A correction never improves the measure: it may not make a step touchless, and it may not take a manual or unknown step out of the denominator. The step keeps its class before the correction and is counted as a correction upgrade beside the rate. *(decided P-03, A-05)*

## 4. Rules that protect the measure

- Absent evidence never improves the measure. A step without a record counts against the rate.
- Agent and system are never merged into "automatic".
- A person cannot declare a step not applicable. Scope comes from a versioned rule.
- Repeated touches add events, not steps.
- An open exception without a later completion leaves the step unknown and is flagged. The charter's rule for unfinished work may refine this. *(derived, A-06)*
- A week whose data has not arrived shows as **not received**. The previous week is never repeated as current.
- A change of definition is a new definition version, shown beside the trend.

## 5. The rate never travels alone

Four service checks go with every published rate (M-SC-01 to M-SC-04): errors, open exceptions, invoice lag and evidence coverage. A rising rate with falling service, or with falling evidence coverage, is a signal to stop and look. The definitions of errors and invoice lag are frozen in the measurement charter.

## 6. Test vectors

`tests/golden/` holds 16 synthetic jobs and 138 events with the expected class of every step (`expected-step-classification.csv`) and the expected numbers for every scope (`expected-rates.csv`). Cases C01 to C18 are listed in `tests/golden/README.md`. An implementation conforms when it reproduces both files exactly. The reference implementation is `cw1kit.measure`. The invariants in `cw1kit.invariants` check any implementation wrapped as a measure function, and `tests/test_mutants.py` shows that they catch deliberately broken ones.

## 7. Parallel run with the bridge

During a pilot, Kinward Freight's external engine stays in place as a check (`bridges/touchless-engine-bridge.md`). The native measure replaces it only when both classify the same inspected cases the same way. `cw1kit diff` produces that comparison.

## 8. Adversarial review

`red-team-findings.csv` lists 22 ways to make the rate look better than the work, or to count wrongly. Seven are blocked by rules that were already in force, seven are closed in cw1kit 0.2.0, and eight are open. `proposals.yaml` holds the proposals that would close them, each with its decision owner; P-03, P-09 and P-10 are decided.
