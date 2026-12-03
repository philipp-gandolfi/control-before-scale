@R1 @must
Feature: R1 Intake once
  An order enters once, on whichever lane the customer can use, and becomes one job.
  Status: PROPOSAL. All identifiers are synthetic. Rules: rules/R1-intake.yaml

  Background:
    Given the intake lanes "edi_api", "portal" and "ai_inbox" deliver into one CargoWise intake
    And the customer organization "MODEL-CUST-1" exists in CargoWise master data

  @R1-AC1
  Scenario: A repeated customer reference on the same lane updates the same job
    Given job "J-MODEL-2001" was created from customer reference "PO-778" on lane "edi_api"
    When a second message with customer reference "PO-778" arrives on lane "edi_api"
    Then no second job is created
    And job "J-MODEL-2001" records the second message as an update with its own source reference

  @R1-AC2
  Scenario: A field the system cannot confirm is stored as unconfirmed
    Given an intake agent reads a PDF order and cannot confirm the consignee postal code
    When the job is created
    Then the consignee postal code has the state "unconfirmed"
    And no value for that field is shown as confirmed

  @R1-AC3
  Scenario: A person corrects one flagged field and nothing else
    Given job "J-MODEL-2002" holds 14 confirmed fields and 1 unconfirmed field
    When an operator corrects the unconfirmed field
    Then the 14 confirmed fields keep their values and their source references
    And the order intake step records one human event with a reason code

  @R1-AC4
  Scenario: The source stays attached to the job and to the field it informed
    Given job "J-MODEL-2003" was created from the document "cw1-ref:MODEL/doc-17"
    When an authorized user opens the shipper reference field on the job
    Then the field shows the source "cw1-ref:MODEL/doc-17"

  @R1-AC5
  Scenario: A failed master-data match stops the step and never invents a party
    Given an order names a consignee that matches no organization in CargoWise master data
    When the intake runs
    Then the order intake step emits "step.exception" with reason family "data_unavailable"
    And no organization is created
    And the job is not usable until the party is resolved
