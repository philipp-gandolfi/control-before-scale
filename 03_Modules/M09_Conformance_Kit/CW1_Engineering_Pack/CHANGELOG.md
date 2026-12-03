# Changelog

## Discussion draft with conformance kit 0.2.0, Nov. 27, 2026

- Decided P-03: a correction never improves the measure. It may not make a step touchless or take a manual or unknown step out of the denominator; such a step keeps its class and is shown as a correction upgrade. Golden case C14 now counts as manual; the expected files are updated (MODEL-A all_standard 79 of 87 touchless, 90.8%).
- Decided P-09: a change that breaks forward compatibility is a major version, because subscribers validate with additionalProperties false.
- Decided P-10: assumption A-07 is confirmed.
- Red team: 7 findings blocked by existing rules, 7 closed in the kit, 8 open.
- 304 tests, offline; mutation self-test with seven broken measures.

## Discussion draft with conformance kit, Nov. 27, 2026

- Conformance kit cw1kit 0.1.0 in Python 3.12 under the Apache License 2.0: reference oracle, 14 metamorphic invariants with a mutation self-test, parallel-run comparison, contract validation and payload guard, schema compatibility, stream subscriber and replay, AI intake evaluation with conformal thresholds, command line.
- 302 tests, offline; `mypy --strict` and `ruff` without findings.
- Adversarial review of the touchless measure: 22 findings with status, ten open proposals.
- Four new derived rules (A-11 to A-14). The golden expected files are unchanged.

## Discussion draft, Nov. 27, 2026

- First edition of the engineering pack, Annex D to "From Case Study to Co-Author".
- Requirements R1 to R8 with 42 acceptance criteria, taken word for word from Annex A and Exhibit 8 of the paper.
- Event contract 0.1.0 as JSON Schema, with 15 example events.
- Touchless definition, measure catalog and measurement charter template.
- Rules as data for R1, R2, R4, R5 and R8.
- Acceptance tests in Gherkin and a synthetic golden dataset (16 jobs, 138 events).
- Workaround ledger and the behavior of the touchless bridge.
- Ten assumptions listed for confirmation in the first working session.
