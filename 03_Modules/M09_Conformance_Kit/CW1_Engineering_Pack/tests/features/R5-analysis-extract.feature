@R5 @should
Feature: R5 Analysis-ready data out
  A documented, incremental extract instead of rebuilt exports.
  Status: PROPOSAL. Rules: rules/R5-analysis-extract.yaml

  Background:
    Given the extract "MODEL-STEERING" with schema version "1.0.0" is registered for consumer "svc:model-bi"

  @R5-AC1
  Scenario: Incremental delivery reconciles to a full snapshot
    Given the consumer holds watermark "W-1000"
    When the consumer requests changes since "W-1000"
    Then it receives every record created or changed after "W-1000" and a new watermark
    And the union of all increments equals a full snapshot taken at the new watermark

  @R5-AC2
  Scenario: Every field has a documented source under a schema version
    When the field list of "MODEL-STEERING" version "1.0.0" is read
    Then every field names its CargoWise source field and its data type

  @R5-AC3
  Scenario: A sample of jobs matches the screen
    Given an agreed sample of 100 synthetic jobs
    When each extracted record is compared with the job on screen for the fields in scope
    Then every record matches, or each difference is listed with its explanation
    And the measure M-R5-01 reports the misses per 100 sampled jobs

  @R5-AC4
  Scenario: The default steering extract excludes bodies and free text
    When the field list of "MODEL-STEERING" is read
    Then it contains no document body and no free-text customer message

  @R5-AC5
  Scenario: An unregistered destination cannot pull the extract
    When an unregistered consumer requests "MODEL-STEERING"
    Then the request is refused and logged

  @R5-AC2
  Scenario: A schema change without a version change is detected
    When a field of "MODEL-STEERING" changes its type
    Then the schema version changes before the change reaches any consumer
    And the measure M-R5-02 stays at zero
