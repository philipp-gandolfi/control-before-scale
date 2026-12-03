# Sample data

Beta edition · November 2026

Everything in this folder is MODEL data for a fictional forwarder: company code USMODEL, scope PILOTUSMODEL, four branches, August to October 2026. Use it to rehearse the routine before any live file moves.

## What is here

| Folder or file | What it is |
|---|---|
| `inbox_sequence/Step_1_through_2026-09-04` | 57 regular files. Import them, then prepare and release RPT-202608-01. |
| `inbox_sequence/Step_2_through_2026-10-06` | 49 regular files. Then RPT-202609-01. |
| `inbox_sequence/Step_3_through_2026-11-05` | 53 regular files, including the September finance re-export of Oct. 8. Then RPT-202610-01. |
| `test_files/` | Twelve files built to fail, T01 to T12, one folder each. |
| `TradeLaneMap_MODEL.csv` | The trade-lane map. CargoVault asks for it when it creates the MODEL data file. |
| `expected_results/` | What CargoVault, the Cockpit and the Claude Pack must show: `sequence_import_expected.csv`, `kpi_expected.csv`, `yield_expected.csv`, `import_tests.csv` and `claude_pack_expected/`. |
| `generator/` | The Python scripts that generated the data, the test files and the expected results, and the two reference calculations. |

The rehearsal itself is described in Part C of `04_Implementation_and_Pilot_Test_Guide.md`. Copy one step folder at a time into the Inbox; the expected results match only in that order.

## Repeating the reference calculations

The twelve measures were calculated twice, with no shared code: calculation A in Python with pandas, calculation B in SQL with SQLite. You can repeat both with Python 3.11 or later and pandas. Work in this folder.

1. Put the 159 regular files into one folder. In Windows PowerShell:
   `New-Item -ItemType Directory all\inbox_sequence`, then `Copy-Item inbox_sequence\*\*.csv all\inbox_sequence\` and `Copy-Item TradeLaneMap_MODEL.csv all\`.
2. Run calculation A: `python generator\reference_kpis.py --data all --out reference_results`.
3. Run calculation B and compare: `python generator\reference_sqlite.py --data all --compare reference_results\reference_pandas.json`.

The last line must read ALL MATCH.

---

An independent work product of Gandolfi Insight. It is not a Kinward Freight document and carries no Kinward Freight logo.

All figures in this package are MODEL data for a fictional forwarder (company code USMODEL). They show how the system works, not anyone's results.

CargoWise One is a trademark of WiseTech Global. Microsoft, Access and Excel are trademarks of Microsoft Corporation. Claude is a trademark of Anthropic.
