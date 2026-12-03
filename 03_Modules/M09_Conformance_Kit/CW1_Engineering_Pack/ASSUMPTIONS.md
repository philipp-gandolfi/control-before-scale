# Assumptions and derived rules

Each item makes a published rule computable or testable. None is a Kinward Freight decision yet. Each is to be confirmed or changed in the first working session; the owner named decides.

| ID | Assumption or derived rule | Where it is used | Decides |
|---|---|---|---|
| A-01 | The profit-split band of plus or minus 10% is read as 10 percentage points of the origin share. The policy may define it relative to the profit amount instead. | rules/R4-profit-split.yaml; R4 feature | Kinward Freight finance |
| A-02 | The duplicate key for intake is customer organization, customer reference and intake lane. A resend on another lane is flagged as a possible duplicate for a person to decide, never merged automatically. | rules/R1-intake.yaml; R1-AC1 | Kinward Freight operations with WiseTech |
| A-03 | Product classes are general_cargo, other and project. all_standard means general_cargo plus other. Customers map their own product codes onto these. | contract/steps.yaml; schema; golden data | WiseTech, with Kinward Freight's mapping |
| A-04 | A job enters an ISO week by its cohort date, a job attribute. Event times do not move a job between weeks. | measurement; golden case C15 | Measurement charter |
| A-05 | A correction voids the event it cites; a replacement fact is a new event. A correction never improves the measure: a step that would become touchless, or leave the denominator, only through a correction keeps its class and is shown as a correction upgrade (decided P-03, Nov. 27, 2026). Correction events themselves do not make a step manual. | measurement section 2; golden C13, C14 | WiseTech, with Kinward Freight |
| A-06 | An open exception without a later completion leaves the step unknown and flags it. | measurement section 4; golden C11 | Measurement charter |
| A-07 | Any event by a person on an applicable step (completion, override, exception or evidence) makes the step manual. This follows the published case that a person approving a step makes it manual. Confirmed by Kinward Freight's adviser (P-10, Nov. 27, 2026). | measurement section 2; golden C03, C04, C06, C10, C17 | WiseTech, with Kinward Freight |
| A-08 | A scope decision (step.applicable) comes only from a rule, with actor type system and a rule version. | schema; invalid example 06 | WiseTech |
| A-09 | External subscribers receive a role, service or agent as actor_id, never a person's name or user id. | schema; invalid example 04 | WiseTech security review |
| A-11 | Every "latest" and "later" uses occurred_at, then event_id. File or delivery order is never an input (red team RT-03). | measurement section 2; invariant I-02 | WiseTech |
| A-12 | The same event_id with different content is refused: the measure raises an integrity error, the stream subscriber reports it and keeps the first body (RT-02). | cw1kit.model, cw1kit.stream; invariant I-12 | WiseTech |
| A-13 | A step that carries a human work event stays applicable, whatever a later scope decision says (RT-12). | measurement section 2; invariant I-10 | WiseTech, with Kinward Freight |
| A-14 | An unvoided blocking exception holds the step: without a human event it is unknown, even after a completion by an agent or a system (RT-18; see proposal P-07). | measurement section 2; invariant I-11 | WiseTech, with Kinward Freight |
| A-10 | The envelope is transport-neutral JSON. How it maps onto eAdaptor Next or another WiseTech message format is WiseTech's choice. | contract/payload-policy.yaml | WiseTech |
