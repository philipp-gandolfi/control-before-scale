# ADR-015 · The JSON Schemas stay the contract; pydantic models mirror them (accepted in EM09)

- **Status:** proposed in increment C1; accepted in review EM09 (Reviewer B); confirmed with Kinward Freight's acceptance of C1
- **Context:**
  - Design v2, section 5.5, planned that pydantic v2 models would generate the schemas in C1.
  - The published contracts (Appendix D, revision 2) carry conditionals: a resolved job needs a job number at E2,
    high risk needs review or a verified closure, `report` and `shadow` keep every stage off.
  - Pydantic exports types, enums and patterns, but not conditionals. A generated schema would be weaker than the
    one already published and reviewed (EM07, EM08).
- **Decision:**
  - The hand-written JSON Schemas remain the published contract, built and checked by `tools/build_contracts.py`.
  - Pydantic models for the core contracts (`action.v1`, `workitem.v1`, `event.v1`) implement every conditional
    as a model validator, and call the same domain validators.
  - CI fails if the models and the schemas disagree:
    - field names, required fields and enum values are compared
    - every MODEL example must pass both paths
    - every rejecting case of Appendix D must fail both paths
  - Input is parsed as JSON text in strict mode, so no value is coerced.
- **Consequences:**
  - The schema and the model are two sources that must agree; the tests make disagreement visible.
  - Models for the other six contracts follow with their increments: `readmodel.v1` in C2, `template.v1` in C3,
    `config.v1` in C5, `metrics.v1`, `scorecard.v1` and `corpus-message.v1` in C6. Until then, those six are
    checked by schema and domain validator only.
- **Rejected:** generating the schemas from pydantic, which would drop the conditionals; keeping only pydantic,
  which leaves non-Python consumers without a contract.
