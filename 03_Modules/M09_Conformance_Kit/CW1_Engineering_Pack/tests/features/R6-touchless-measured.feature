@R6 @must
Feature: R6 Touchless, measured natively, step by step
  Every applicable step records whether a person, an agent or a system completed it.
  Status: PROPOSAL. Definition: measurement/touchless-measure.md
  Test vectors: tests/golden (synthetic, 16 jobs, 138 events, expected results)

  @R6-AC1
  Scenario: The step set is fixed and a step that does not apply leaves the denominator
    Given job "J-MODEL-0006" whose customs data step is not applicable by rule "MODEL-SCOPE-1"
    When the touchless rate for "MODEL-A", scope "general_cargo", week 2026-W49 is computed
    Then the customs data step of "J-MODEL-0006" is not in the denominator
    And every job in scope has exactly eight steps, each applicable or not applicable

  @R6-AC2
  Scenario: Agent and system completions are kept apart
    When the golden events are classified
    Then "J-MODEL-0001" order intake is touchless by "agent"
    And "J-MODEL-0001" rate is touchless by "system"
    And no event carries an actor type other than human, agent or system

  @R6-AC3
  Scenario: A human completion or override without a reason code is rejected
    When the event "contract/examples/invalid/01-human-completion-without-reason.json" is validated
    Then it is rejected

  @R6-AC4
  Scenario Outline: A step without a completion record counts as manual
    When the golden events are classified
    Then the <step> step of <job> is "unknown"
    And it counts as not touchless and lowers the evidence coverage

    Examples:
      | job            | step         |
      | J-MODEL-0004   | status       |
      | J-MODEL-0009   | customs_data |

  @R6-AC5
  Scenario: Repeated touches add events, not steps
    When the golden events are classified
    Then the documents step of "J-MODEL-0003" is "manual" with 3 human events
    And it counts once in the denominator

  @R6-AC6
  Scenario Outline: CargoWise returns the rate for a stated scope without a customer-built engine
    When CargoWise is asked for the touchless rate of <company> and scope <scope> in week 2026-W49
    Then it returns <applicable> applicable steps, <touchless> touchless, a rate of <rate> and an evidence coverage of <coverage>

    Examples:
      | company      | scope         | applicable | touchless | rate | coverage |
      | MODEL-A      | all_standard  | 87         | 79        | 90.8 | 97.7     |
      | MODEL-A      | general_cargo | 71         | 64        | 90.1 | 97.2     |
      | MODEL-A      | project       | 7          | 5         | 71.4 | 100.0    |
      | MODEL-B      | all_standard  | 16         | 15        | 93.8 | 100.0    |
      | ALL_BRANCHES | all_standard  | 103        | 94        | 91.3 | 98.1     |
      | ALL_BRANCHES | project       | 15         | 12        | 80.0 | 100.0    |

  @R6-AC4 @R7-AC4
  Scenario: A correction never raises the touchless count, and it is always reported
    When the golden events are classified
    Then the rate step of "J-MODEL-0012" is "manual", as before the correction
    And the audit reports 1 correction upgrade for "MODEL-A" in 2026-W49

  @R6-AC2
  Scenario: A person who reopens an agent completion makes the step manual
    When the golden events are classified
    Then the invoice step of "J-MODEL-0005" is "manual"
    And the agent completion remains in the history of the step
