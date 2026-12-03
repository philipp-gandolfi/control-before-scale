@R8
Feature: R8 First-class routes for the hard cases
  Compliance gates that can hold a milestone, and project logistics measured on its own.
  Status: PROPOSAL. Must for the gate, Should for project logistics.
  Rules: rules/R8-compliance-gate-and-project.yaml

  @R8-AC1 @must
  Scenario: A closed compliance gate holds its milestone
    Given the customer-defined gate "MODEL-GATE-SCREEN" blocks the milestone "customs data ready"
    And job "J-MODEL-0009" has an unresolved screening hit
    When the customs data step tries to complete
    Then the step does not complete
    And the step emits "step.exception" with reason family "compliance_hold" and blocking true

  @R8-AC1 @must
  Scenario: An override needs a named role, a reason and a record
    When a user without the role "compliance-officer" tries to override "MODEL-GATE-SCREEN"
    Then the override is refused
    When a "compliance-officer" overrides it with a reason
    Then the job records the override, the role, the reason and the time

  @R8-AC1 @must
  Scenario: There is no silent bypass
    When the milestone "customs data ready" is set by any route other than a passed gate or a recorded override
    Then the test fails

  @R8-AC2 @must
  Scenario: Classification and risk reviews write their result onto the job
    When a classification review completes for job "J-MODEL-5001"
    Then the job stores the result, the source relied on and the actor type of the reviewer

  @R8-AC3 @should
  Scenario: Project jobs leave the general-cargo denominator
    When the golden events are classified
    Then "J-MODEL-0010" and "J-MODEL-0016" appear only in scope "project"
    And the carrier booking step of "J-MODEL-0010" is not applicable by declared rule

  @R8-AC4 @should
  Scenario: Standard and project rates are requested separately
    When the touchless rate for "ALL_BRANCHES" in 2026-W49 is requested for scopes "all_standard" and "project"
    Then the results are 91.3 and 80.0
    And neither result contains steps of the other scope

  @R8-AC5 @must
  Scenario: The gate and the class are configuration and data
    When a second tenant defines its own gate and its own product classes
    Then no tenant-specific code is required
