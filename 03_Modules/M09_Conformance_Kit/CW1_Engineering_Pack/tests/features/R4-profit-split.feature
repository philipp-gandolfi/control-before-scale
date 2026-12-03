@R4 @must
Feature: R4 Profit split as a system rule
  A versioned rule on the job; every departure is an approved override.
  Status: PROPOSAL. The split table below is MODEL data, not Kinward Freight policy.
  Band unit: assumption A-01 in ASSUMPTIONS.md. Rules: rules/R4-profit-split.yaml

  Background:
    Given the customer-owned split table "MODEL-SPLIT" version "1" effective from 2026-11-01
    And the table gives origin 50% and destination 50% for Incoterm "FCA"
    And the governed band is plus or minus 10 percentage points of the origin share

  @R4-AC1
  Scenario: The rule result comes from the versioned table keyed by Incoterm
    When job "J-MODEL-4001" with Incoterm "FCA" and job date 2026-12-02 is costed between two business units
    Then the split is origin 50% and destination 50%
    And the job records table "MODEL-SPLIT" version "1"

  @R4-AC1
  Scenario: A new table version applies by effective date only
    Given table "MODEL-SPLIT" version "2" gives origin 55% for Incoterm "FCA" effective from 2027-01-01
    When job "J-MODEL-4002" with job date 2026-12-20 is costed
    Then version "1" applies

  @R4-AC2
  Scenario: An override inside the band is stored with its full record
    When a manager moves the origin share of job "J-MODEL-4001" to 56%
    Then the job stores the rule result 50%, the new result 56%, the reason, the actor and the time
    And no approval workflow is required

  @R4-AC3
  Scenario: An override outside the band cannot post without approval
    When a manager moves the origin share of job "J-MODEL-4001" to 63%
    Then the split does not post
    And an approval workflow for both business units and finance is opened
    When all three approve
    Then the split posts with the approval stored on the job

  @R4-AC4
  Scenario: Both units read the same posted figures
    Given the split of job "J-MODEL-4001" has posted
    When the origin unit and the destination unit open the job
    Then both see the same posted split and the same amounts

  @R4-AC5
  Scenario: A correction is a new posting linked to the original
    Given the split of job "J-MODEL-4001" has posted
    When finance corrects the split
    Then a new posting cites the original posting
    And the original posting is unchanged
