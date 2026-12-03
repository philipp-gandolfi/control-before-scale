@R3 @should
Feature: R3 One steering line
  One definition per measure, from the clerk's step to the board's result.
  Status: PROPOSAL. Catalog: measurement/measures.yaml

  @R3-AC1
  Scenario: One measure, one definition, one place of calculation
    Given the measure "M-R6-01" is defined in the measure catalog with definition version "1"
    When the desk view, the branch view and the board view show "M-R6-01" for 2026-W49
    Then all three read the same calculated value from the same place
    And no view holds its own formula for "M-R6-01"

  @R3-AC2
  Scenario: A board figure leads back to its branch and step, or says it cannot
    Given the board figure for "M-R6-01" in 2026-W49
    When a user drills into it
    Then the user reaches each company code and each step that produced it
    And a figure without that lineage is marked "not traceable"

  @R3-AC3
  Scenario: Product classes are filtered, never blended
    When "M-R6-01" is requested for scope "project" and for scope "all_standard" in 2026-W49
    Then two separate values are returned
    And the "all_standard" value contains no project steps

  @R3-AC4
  Scenario: A source week that has not arrived shows as not received
    Given no data for 2026-W50 has been received
    When the trend for "M-R6-01" is shown on 2026-12-15
    Then 2026-W50 shows "not received"
    And the value of 2026-W49 is not shown as the current week

  @R3-AC5
  Scenario: A definition change is versioned and visible beside the trend
    Given definition version "2" of "M-R6-01" is effective from 2027-01-04
    When the trend from 2026-W49 to 2027-W02 is shown
    Then the weeks before 2027-W01 carry version "1" and the later weeks carry version "2"
    And the change of version is visible beside the trend
