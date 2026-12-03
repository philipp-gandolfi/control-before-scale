# Rule mutants

Each mutant breaks one business rule in a temporary copy of the package. A mutant is killed when the test suite fails.
Run with `python tools/rule_mutants.py`.

| Mutant | File | Rule broken on purpose | Result |
|---|---|---|---|
| M01 | `src/eoh/model.py` | estimates ordered by arrival instead of creation time | killed |
| M02 | `src/eoh/service.py` | missing milestone raised while the feed has not answered | killed |
| M03 | `src/eoh/service.py` | IT incident on the first failure, without a failure window | killed |
| M04 | `src/eoh/service.py` | a further failure is not recorded on the open incident | killed |
| M05 | `src/eoh/service.py` | a confirmation older than the accepted change restores booked | killed |
| M06 | `src/eoh/service.py` | an accepted change leaves the old booking shown as binding | killed |
| M07 | `src/eoh/service.py` | any source may confirm delivery | killed |
| M08 | `src/eoh/view.py` | the view layer stops checking the organization | killed |
| M09 | `src/eoh/view.py` | a shipping contact sees invoices | killed |
| M10 | `src/eoh/view.py` | a booking notice on every publication | killed |
| M11 | `src/eoh/service.py` | an identical copy becomes a change | killed |
| M12 | `src/eoh/service.py` | a resend of the same message is not recognized | killed |
| M13 | `src/eoh/service.py` | an estimate without creation time is applied | killed |
| M14 | `src/eoh/service.py` | one container loaded shows the shipment as loaded | killed |
| M15 | `src/eoh/view.py` | one of two delivered reads Delivered | killed |
| M16 | `src/eoh/service.py` | a delivered shipment is listed in an IT incident | killed |
| M17 | `src/eoh/acceptance.py` | a MODEL environment can pass a gate | killed |
| M18 | `src/eoh/adapters/dcsa_tnt_220.py` | empty container moves count as cargo milestones | killed |
| M19 | `src/eoh/adapters/push.py` | an unsigned push notification is accepted | killed |
| M20 | `src/eoh/service.py` | a restored feed keeps its old failure start | killed |
| M21 | `src/eoh/quotes.py` | an order binds to a superseded quote edition | killed |
| M22 | `src/eoh/service.py` | anyone may release an invoice | killed |
| M23 | `src/eoh/service.py` | a message key alone marks a resend, whatever it carries | killed |
| M24 | `src/eoh/service.py` | a replayed input leaves its intake and master-data items open | killed |
| M25 | `src/eoh/service.py` | a change may rewrite what the carrier already reported | killed |
| M26 | `src/eoh/service.py` | an added line gets no leg | killed |
| M27 | `src/eoh/service.py` | a removed line keeps its leg | killed |
| M28 | `src/eoh/service.py` | the booking of a removed line is never cancelled | killed |
| M29 | `src/eoh/service.py` | carrier evidence still applies to a removed leg | killed |
| M30 | `src/eoh/service.py` | a removed leg is listed in an IT incident | killed |
| M31 | `src/eoh/service.py` | a removed leg is checked for missing milestones | killed |
| M32 | `src/eoh/view.py` | a removed leg stays in the customer view | killed |
| M33 | `src/eoh/service.py` | an accepted route change keeps the old ports | killed |
| M34 | `src/eoh/model.py` | an estimate for the old port survives a destination change | killed |
| M35 | `src/eoh/service.py` | more containers leave the old container milestone standing | killed |
| M36 | `src/eoh/view.py` | a pending change disappears once the leg moves | killed |
| M37 | `src/eoh/view.py` | no notice when the carrier confirms a change on a moving leg | killed |
| M38 | `src/eoh/service.py` | an undated confirmation ends a pending change | killed |
| M39 | `src/eoh/model.py` | a departure counts for a partly loaded leg | killed |
| M40 | `src/eoh/model.py` | a container loaded after its vessel left counts as departed | killed |
| M41 | `src/eoh/service.py` | a failure older than the last success backdates the outage | killed |
| M42 | `src/eoh/service.py` | an older success moves the last success back | killed |
| M43 | `src/eoh/service.py` | a success from before the outage ends it | killed |
| M44 | `src/eoh/model.py` | of two equally new estimates, the first one is shown | killed |
| M45 | `src/eoh/view.py` | a withdrawn estimate leaves no word on the leg | killed |
| M46 | `src/eoh/adapters/dcsa_tnt_220.py` | a UN/LOCODE given only in the event location is lost | killed |
| M47 | `src/eoh/adapters/dcsa_tnt_220.py` | two different places on one event are guessed | killed |

47 of 47 killed.
