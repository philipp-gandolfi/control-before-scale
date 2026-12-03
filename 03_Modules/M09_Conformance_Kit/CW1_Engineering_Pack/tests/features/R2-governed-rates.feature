@R2 @must
Feature: R2 Rates as governed live data
  Only an approved, valid rate inside CargoWise can be sold.
  Status: PROPOSAL. All identifiers are synthetic. Rules: rules/R2-rate-governance.yaml

  Background:
    Given business unit "MODEL-BU-ORIGIN" owns rate row "MODEL-RATE-100"
    And "MODEL-RATE-100" is approved and valid from 2026-11-01 to 2026-11-30

  @R2-AC1
  Scenario: An expired row cannot reach a job
    When job "J-MODEL-3001" with job date 2026-12-02 is rated on the lane of "MODEL-RATE-100"
    Then "MODEL-RATE-100" is not applied
    And the rate step emits "step.exception" with reason family "data_unavailable"

  @R2-AC1
  Scenario: An unapproved row cannot reach a quote
    Given rate row "MODEL-RATE-101" is valid on 2026-11-20 and has the state "in_review"
    When a quote dated 2026-11-20 is priced on the lane of "MODEL-RATE-101"
    Then "MODEL-RATE-101" is not applied

  @R2-AC2
  Scenario: A carrier file becomes a review set, not a live rate
    When a carrier rate file with 40 rows is ingested
    Then a review set with 40 proposed changes exists
    And no live row has changed
    And the rows become live only after the role "rate-owner" accepts the set

  @R2-AC3
  Scenario: A replacement must state the window it replaces
    When a replacement for "MODEL-RATE-100" valid from 2026-11-15 is submitted without stating the window it replaces
    Then the replacement is rejected
    And the window of "MODEL-RATE-100" is unchanged

  @R2-AC3
  Scenario: An accepted replacement changes only the stated window and records the change
    When a replacement valid from 2026-11-15 to 2026-11-30 states that it replaces "MODEL-RATE-100" from 2026-11-15
    And the role "rate-owner" accepts it
    Then "MODEL-RATE-100" is valid from 2026-11-01 to 2026-11-14
    And both rows record the change, its actor and its time
    And no other row changes its window

  @R2-AC4
  Scenario: Other units rate with a row but cannot change it
    When a user of business unit "MODEL-BU-DEST" rates a job with "MODEL-RATE-100"
    Then the rate is applied
    When the same user tries to change "MODEL-RATE-100"
    Then the change is refused

  @R2-AC5
  Scenario: No valid rate means an exception, never a silent hand-typed rate
    Given no approved row is valid for the lane and the job date of job "J-MODEL-3002"
    When an operator types a rate on the job
    Then the rate step records "step.override" or a human "step.completed" with a reason code
    And the measure M-R2-02 counts one override
