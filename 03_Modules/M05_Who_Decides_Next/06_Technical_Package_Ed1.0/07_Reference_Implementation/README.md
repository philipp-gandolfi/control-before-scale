# who_decides: the reference implementation

Gandolfi Insight. Ed1.0, Dec. 1, 2026. MODEL data only. Not connected to CargoWise, Outlook or any customer system; no credentials.

This package executes the Who Decides Next? operating rules on one model shipment: Northline Components, PO NL-44821, one 40-foot high-cube container from Venlo via Antwerp to Houston. It shows that the rules are precise enough to enforce and test. It is not production code.

## Run the tests

Python 3.10 or later, nothing else installed, no network:

```
cd 07_Reference_Implementation
python -m unittest discover -s tests -t .
```

Expected: `Ran 398 tests` and `OK` in a few seconds. The Office Script parity test runs the TypeScript roster check with Node 22.6 or later when Node is installed and skips itself otherwise.

Optional, with `pip install coverage jsonschema pytest`:

```
python tools/tests_run.py --write      # tests plus branch coverage, rewrites TESTS_RUN.md
python tools/rule_mutants.py --write   # breaks each rule once, rewrites RULE_MUTANTS.md
python -m pytest                       # the same suite under pytest
```

Last run: 398 tests passed, 100 percent branch coverage, 108 of 108 rule mutants killed. See TESTS_RUN.md and RULE_MUTANTS.md.

## Use it

```
cd 07_Reference_Implementation/src
python -m who_decides replay                          # the 42 steps of the model shipment
python -m who_decides export ../out                   # the 17 working files as CSV
python -m who_decides schemas ../schemas              # the JSON Schemas
python -m who_decides check-roster ../../05_Working_Files/Roster_MODEL.csv --today 2027-01-04
```

`check-roster` reads a roster CSV, prints every finding and exits with 1 if there is one. Try it on Roster_Blank.csv to see the findings a blank roster produces.

## Layout

```
canon/                 the single source: case, people, roster, rights, timeline, events,
                       calendars, channels, cases, scorecard, profiles and the rest
src/who_decides/
  canon.py             loads the canon (WD_CANON can point elsewhere)
  timefmt.py           UTC parsing and AP-style display
  deskclock.py         desk calendars, business minutes, the handover window
  roster.py            people, mandates, availability, the roster check
  authority.py         decision rights: ALLOWED, ESCALATED or DENIED with names
  orders.py            quote book, receipts, conflicts, acceptance
  shipments.py         legs, evidence verification, feeds and IT incidents
  work.py              the queue, handovers on a clock, absence cover
  notices.py           one customer voice
  billing.py           invoice events, readiness, Finance release
  contracts.py         12 data contracts, schema generation, validator
  scenario.py          replays the model shipment step by step
  export.py            generates the working files
  cli.py               the command line
schemas/               generated JSON Schemas, checked byte for byte
office_scripts/        check_roster.ts, the roster check for Excel
tests/                 398 tests; one file per module, plus trace and parity tests
tools/                 tests_run.py and rule_mutants.py
```

## Build decisions

{.small cols 6,56,38}
| ID | Decision | Proof |
|---|---|---|
| D-01 | Python 3.10 or later with the standard library only; one command runs the suite offline. | `test_no_third_party_imports` |
| D-02 | unittest as the runner; pytest also discovers the suite. | `TESTS_RUN.md` |
| D-03 | canon/*.json is the single source; working files and schemas are generated and checked byte for byte. | `test_working_files_match_generation` |
| D-04 | A small JSON Schema validator in the package; jsonschema is an optional cross-check. | `test_contract_examples_validate` |
| D-05 | Fixed UTC offsets valid only inside the MODEL window; outside it the clock refuses. | `test_clock_refuses_outside_window` |
| D-06 | The roster check also exists as an Office Script in TypeScript for Excel; a parity test runs it with Node when available. | `test_office_script_parity` |
| D-07 | Every acceptance case and decision points to a test; a trace test fails if a link breaks. | `test_trace_links_resolve` |
| D-08 | Rule mutants break one business rule at a time in a temporary copy; each must make the suite fail. | `RULE_MUTANTS.md` |

The design decisions E-01 to E-18 are in 02_Technical_Design.md; each points to its test.

## Changing a rule

1. Write the failing test first. Every review finding is reproduced as a test before it is fixed.
2. Change the canon or the module.
3. Run the suite, then `python tools/rule_mutants.py`. Add a mutant when you add a rule.
4. Regenerate the working files and schemas; the tests fail if they drift from the canon.
