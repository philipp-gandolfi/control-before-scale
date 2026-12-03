@R7 @must
Feature: R7 Open, governed events
  Customer programs receive step signals, not copies of the shipment.
  Status: PROPOSAL. Contract: contract/step-event.schema.json and contract/payload-policy.yaml

  @R7-AC1
  Scenario: The contract is published on a supported channel
    Given a subscription for "svc:model-program" on a supported outbound channel
    When the order intake step of a job in scope completes
    Then the subscriber receives one message that validates against step-event.schema.json

  @R7-AC2
  Scenario: The default is no subscriber
    Given a new tenant with no grant
    When any step completes
    Then no message leaves CargoWise

  @R7-AC3
  Scenario Outline: The default payload refuses commercial and personal content
    When the event <file> is validated
    Then it is rejected

    Examples:
      | file                                                    |
      | contract/examples/invalid/03-amount-in-payload.json     |
      | contract/examples/invalid/04-person-name-as-actor.json  |
      | contract/examples/invalid/08-free-text-note.json        |

  @R7-AC3
  Scenario: Evidence references resolve only inside CargoWise
    Given an event carries the evidence reference "cw1-ref:MODEL/J1/intake-src"
    When the subscriber tries to resolve it outside CargoWise
    Then nothing is returned
    When an authorized CargoWise user opens it inside CargoWise
    Then the evidence is shown

  @R7-AC4
  Scenario: Events are append-only and corrections cite what they correct
    When the golden events of "J-MODEL-0011" are read
    Then the step.corrected event cites the system completion it voids
    And the voided completion is still present and unchanged

  @R7-AC5
  Scenario: A delivery failure is visible and the job does not wait
    Given the endpoint of "svc:model-program" is unavailable
    When the rate step of a job completes
    Then the job proceeds to the next step
    And the owner of "svc:model-program" sees the failed delivery

  @R7-AC6
  Scenario: Every message carries its schema version
    When any golden event is read
    Then it carries schema_version "0.1.0"
    And a breaking change of the contract would carry a new major version
