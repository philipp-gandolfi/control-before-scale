# Canon: the single source

Every repeated value in the package comes from these files: route, terms, times, promises, access, fixtures, cases and contracts. Edit here, then run `python -B tools/build_all.py`. Tests fail when a generated file or a fixture disagrees.

| File | Holds | Owner of the content |
|---|---|---|
| case.json | Organizations, the model order, partners, places, test company | Integration Lead (OPEN values: Kinward Freight) |
| route.json | Legs, assigned partners, desks, event sequences, agreed places, releases, stations | Integration Lead with the desks |
| channels.json | Supported-channel register for customer intake and partner paths | Integration Lead |
| parameters.json | Threshold, time precision, overdue window, ID length | IT, desks, Lead |
| promises.json | The offer, the two facts, the pilot scope, later modules, will-not-claim, pause and expansion rules, the card | Integration Lead |
| terms.json | Identifier names, customer labels, glossary, aliases used by the normalizers | Integration Lead |
| timeline.json | Every model time, ISO 8601 UTC, and the pickup evidence ID | Package builder |
| access.json | Contacts, view roles, readback entitlements, Kinward Freight roles, decision rights | IT and the sponsor |
| work_items.json | Each exception kind with owner, deputy, recovery and auto-close | Desks and IT |
| package.json | Edition, approved commercial summary and checked public sources | Package builder |
| labels.json | Approved MODEL EXAMPLE display labels | Package builder |
| messages.json | Message contracts. schemas/ is generated from it | IT |
| cases.json | H0 success checks and guardrails, each with its offline tests | Integration Lead |
| gaps.json | Review gaps, how each was reproduced and fixed, and the tests | Package builder |
| open_points.json | Open decisions with owner, evidence, gate and what each changes | Sponsor and owners |
| fixtures.json | The fixture list with purpose, timeline link and expected outcome | Package builder |

Rules: MODEL values only. No real company, carrier, container or person. Times are UTC with a Z. A label never replaces a technical ID.
