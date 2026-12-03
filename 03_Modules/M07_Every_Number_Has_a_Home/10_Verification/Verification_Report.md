# Verification Report

Beta edition · November 2026

This report shows what was checked before delivery, how it was checked, and what remains for the pilot at Kinward Freight.

In short: the numbers, the rules and the files have been checked outside Access and Excel, two ways where it mattered. Nothing in this package has yet run in Microsoft Access, in Excel's Power Query, in a Claude project at Kinward Freight or on a Kinward Freight file server. The 51 tests in `Pilot_Test_Register.csv` cover those steps, and every one of them is marked **To be tested at Kinward Freight during the pilot**.

## What "verified in the package" means

A check counts as verified only if it compares an output with an expected value, file or rule and passes without a hand correction. A reading of code that was not executed is called a desk check, and the report names it that way. Where a figure was computed twice, the two calculations share no code.

| Area | Verified in the package | To be tested at Kinward Freight |
|---|---|---|
| MODEL data and expected results | Two independent calculations agree on all 36 measure values | The same values in Access (REL-01 to REL-03) |
| CargoVault code | Static check; a Python twin reproduces all 27 Claude Pack files byte for byte; two desk checks of the twelve failure files | Compile, setup, imports, release, export and archive in Access |
| Cockpit | 2,522 formulas recalculated without error; every display compared with the expected results | Power Query against a real data file; Excel's own calculation; printing |
| Claude texts | Every number in the example letter tied to its Pack cell by a script | A live Claude run in the company project |
| Documents | Names, codes and numbers checked against the reference sheet and expected results | Use by the people who run the routine |

## 1. MODEL data and expected results

The sample data describe a fictional forwarder with four branches over August to October 2026. The regular sequence holds 159 files in three steps of 57, 49 and 53 files: 75 control files and 84 data files. The data files are 68 daily shipment files, three month-end sets of four files and four finance files, including the September re-export of Oct. 8.

The twelve measures were calculated twice for each of the three months. Calculation A uses pandas; calculation B loads the same export files into SQLite and computes every measure in SQL, with no shared code. All 36 values agree. The yield detail, the import order and the twelve failure files have one reference calculation each. Their results are the expected files in `09_Sample_Data/expected_results`:

| File | Content |
|---|---|
| `sequence_import_expected.csv` | All 159 regular files, in import order, with step, data rows and the expected status Accepted |
| `kpi_expected.csv` | The twelve measures of RPT-202608-01, RPT-202609-01 and RPT-202610-01, with display value, status and reason |
| `yield_expected.csv` | Twelve cohort rows of DET01 and DET02 across the three reports, with coverage |
| `import_tests.csv` | T01 to T12: expected status, code and message |
| `claude_pack_expected/` | The nine Claude Pack files of each of the three reports |

## 2. CargoVault code

CargoVault is delivered as source code: seven modules, 183 procedures, about 3,200 lines. Four checks were made.

**Static check.** No unbalanced blocks, no undeclared variables, no calls to missing procedures, no duplicate public names. No statement uses more than six line continuations; VBA allows 24.

**Python twin.** A second program follows the steps of `modCV_Report` and `modCV_Pack` on the 159 regular files: source selection, calculation, rounding, display text and the small-group rule. It reproduces all 27 reference Claude Pack files byte for byte. The one exception is the release time in the manifest, which records the actual moment of release.

**Failure files.** Two desk checks, one of them independent, traced the twelve failure files through the code. Both give the status, code and message that `import_tests.csv` expects, and both find one open error per failed set and none for T10.

**Independent review.** A second AI model, given only the code and the reference sheet, looked for problems specific to Access. It found no compile error and four robustness issues: how a new record's number is read, the name of a temporary file, relinking tables while a form is open, and replacing an open form during setup. All four are fixed. Two of its proposed fixes were not taken as written. One would have been unsafe with two users importing at once; the other called a Windows function that is not declared and would not have compiled. The review's suggestion of a test under Swiss or German regional settings became INS-06.

**What these checks cannot show.** None of them runs Access. Compiling, building the forms, DAO on linked tables, moving files on a server share, Windows regional settings and two users at once can only be proven at Kinward Freight: INS-01 to INS-06, SEQ-01 to SEQ-03, T01 to T12, REL-01 to REL-08, ARC-01 to ARC-03 and SEC-01 to SEC-02.

## 3. Cockpit

The workbook was recalculated with LibreOffice in seven variants: its 2,522 formulas produce no error. For each of the three reference reports, the check compared the displays with the expected results:

- **CEO Page.** Every value, prior-month value, change, status and reason equals `kpi_expected.csv`.
- **Yield.** Every cohort's yield, coverage and early note equals `yield_expected.csv`.
- **Checks.** Every count equals the reference Pack.
- **Customers.** The BX-203 and BX-204 flags add up to the counts on Checks.
- **Receivables.** Net open receivables equal KPI08.
- **Trend.** The latest month equals the CEO Page.

The banners were checked as well:

- STOP: REPORT ID DOES NOT MATCH when the expected ID differs.
- The latest report when Report shown is empty.
- STOP: MIXED DATA when classes are mixed.
- LIVE DATA with no figures for an empty LIVE file.

The delivered workbook carries the three MODEL reports in its load sheets and recalculates when Excel opens it. The 13 query files have not run against a CargoVault data file. Access.Database, the privacy prompt and refresh behavior belong to INS-05; the displays in Excel belong to CKP-01 to CKP-06.

## 4. Claude texts

The October example letter was built by a script that declares every number it uses together with the Pack file and cell it comes from, and that stops on any mismatch. The appendix holds the decision questions and the P-06 check table; its verdict is Ready for CFO check. The standing instructions, the prompt library and the Pack rules were checked by script against the fixed names of the reference sheet.

Whether Claude follows these instructions in Kinward Freight's company project is a pilot question: CLA-01 to CLA-04.

## 5. Documents

All documents were checked by script:

- names of buttons, sheets, files and folders against the reference sheet
- every message code against the catalog
- every dollar and percent figure against the expected results, the reference Packs or the reference sheet. The one figure written differently there, the 85.0% arrival target, was confirmed by hand.
- the effort estimate word for word

The checks also confirm that no document claims a step ran in Access, Excel, Power Query or Claude. The implementation guide and the test register were compared with the code: every button, folder and message they name exists, and the guide's register table is generated from the CSV.

## 6. What only the pilot can show

| Area | Tests | What they prove |
|---|---|---|
| Installation | INS-01 to INS-06 | Rights, build, data file, further PCs, Cockpit queries, regional settings |
| Regular import | SEQ-01 to SEQ-03 | The 159 files import in order, all accepted |
| Failure files | T01 to T12 | Every check rejects or skips exactly as expected |
| Report | REL-01 to REL-08 | The three releases, refusals, correction, frozen September, yields |
| Cockpit | CKP-01 to CKP-06 | Refresh, banners, report selection, printing, early cohorts |
| Claude Pack | PAK-01 to PAK-04 | Byte-identical export, no private data, no draft export, merge notice |
| Claude | CLA-01 to CLA-04 | Letter and check, missing data, refusals, wrong row count |
| Archive | ARC-01 to ARC-03 | Archive copy, receipt, restore |
| Rights | SEC-01 to SEC-02 | No partial import without rights; release authority |
| LIVE | LIV-01 to LIV-03 | Empty LIVE file, class boundary, Cockpit on LIVE |

A test passes only when the person responsible has observed the result and recorded the evidence. A verified expected value does not replace that observation.

---

An independent work product of Gandolfi Insight. It is not a Kinward Freight document and carries no Kinward Freight logo.

All figures in this package are MODEL data for a fictional forwarder (company code USMODEL). They show how the system works, not anyone's results.

CargoWise One is a trademark of WiseTech Global. Microsoft, Access and Excel are trademarks of Microsoft Corporation. Claude is a trademark of Anthropic.
