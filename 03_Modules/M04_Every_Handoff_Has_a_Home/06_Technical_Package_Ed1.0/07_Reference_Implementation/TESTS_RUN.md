# TESTS_RUN

Recorded by tools/record_run.py on 2026-12-01 at 05:04 UTC. Machine: Linux x86_64. SQLite 3.53.1.
Every line below comes from a command this script ran. MODEL data only. Nothing ran against a Kinward Freight system.

## 1. Reference implementation

| Interpreter | Executable | Command (from the project root) | Result |
|---|---|---|---|
| Python 3.13.5 | `python3.13` | `python3.13 -B -m unittest discover -s tests -t .` | Ran 113 tests in 0.627 s. OK. Exit 0. |
| Python 3.12.14 | `python3.12` | `python3.12 -B -m unittest discover -s tests -t .` | Ran 113 tests in 0.522 s. OK. Exit 0. |

## 2. The review sketch, unchanged (baseline/)

| Interpreter | Command | Result |
|---|---|---|
| Python 3.13.5 | `cd baseline && python3.13 -B -m unittest test_ehh_sketch -v` | Ran 13 tests in 0.001 s. OK. Exit 0. |
| Python 3.12.14 | `cd baseline && python3.12 -B -m unittest test_ehh_sketch -v` | Ran 13 tests in 0.001 s. OK. Exit 0. |

## 3. Other runners and the contract cross-check

- pytest 9.2.0 with Python 3.12.14: `python -B -m pytest -q -p no:cacheprovider tests` printed `113 passed, 1 warning, 4 subtests passed in 0.71s` (exit 0).
- jsonschema 4.26.0 was installed, so the cross-check test ran against Draft202012Validator.

## 4. Generated files

`python -B tools/build_all.py --check` printed `33 generated files are current` (exit 0).

## 5. Release check

`python -B tools/build_all.py --release` printed `release inputs complete` (exit 0).

## 6. Branch coverage

coverage 7.18.0 with Python 3.12.14. Total line: `TOTAL                            1084      0    338      0   100%` (statements, missed, branches, partial branches, percent). Full report: COVERAGE.txt. One import under TYPE_CHECKING carries `pragma: no cover`.

## 7. Rule mutants

56 of 56 mutants killed. Details: RULE_MUTANTS.md (exit 0).

## Not measured

- Python 3.10, the declared minimum, was not available on this machine.
- Windows and macOS.
- Any Kinward Freight system, CargoWise object, test company, partner connection, entitlement or store. All stay OPEN.
- Concurrency beyond one process. SQLite serializes writers with immediate transactions. The production store is OPEN.
- Performance.
