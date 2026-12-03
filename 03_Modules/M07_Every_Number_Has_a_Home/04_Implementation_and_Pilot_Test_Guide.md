# Every Number Has a Home: Implementation and Pilot Test Guide

Beta edition · November 2026

Use this guide with the built package, the Field Guide and the expected-result files. IT installs the shared locations and local applications. The controller rehearses the reporting path with MODEL data. The CFO and pilot owner review the evidence before operational LIVE use. Keep the test register beside you and record what actually happens. A described result is an expectation until you have observed it.

# Part A. Before you start

## A1. What you install, and where

Install a local `CargoVault_App.accdb` on each user's PC. Put the shared `CargoVault_Data.accdb` on the approved SMB file server. The app holds the Control Panel, the code and the local settings. The data file holds the shared reporting data; the app links to its tables. Connect every local app to the intended shared file; separate synchronized copies would not be the same reporting database.

Use Windows with Microsoft 365 Access and Excel of matching bitness: both 64-bit or both 32-bit. Ask IT to confirm the installed applications before importing modules. Confirm the approved Claude Team or Enterprise account for the letter step.

Keep the active data file out of OneDrive and SharePoint libraries. File synchronization distributes copies; this routine requires users to share the same data file and its locking location. An archive copy may be useful evidence, but it is not a second active database. Keep the distinction visible when IT documents the paths.

Before starting, check that `06_CargoVault` contains the seven `.bas` modules and `README.md`. Check that `07_Cockpit` contains `Every_Number_Cockpit.xlsx`, `PowerQuery_Setup.md` and the 13 query files. Check the staged sample folders and expected results in `09_Sample_Data`. CargoVault arrives as source code, so IT can read every line before anything runs. It becomes an application only when you build it as described in B2.

Install the Cockpit locally as `Every_Number_Cockpit.xlsx`. Connect it to released data through the supplied Power Query setup. Create the company Claude project **Monthly CEO Letter** for the permitted Pack and standing instructions. Keep the business records in CargoWise. An installation or troubleshooting action must not create another place to correct shipment or financial data.

## A2. Roles and time

Name the pilot owner before scheduling installation. Give each handoff a receiving person and an agreed way to retain evidence. Use the roles below; record actual names in the local pilot record, not in a Claude Pack.

| Role | Installation and test responsibility | Acceptance responsibility |
|---|---|---|
| CEO | Sponsor the pilot and name its owner. | Approve the management use and sign the checked letter. |
| CFO | Settle definitions and decisions; review financial comparisons and releases. | Accept the financial result and release authority. |
| Controller | Set paths, run imports, prepare reports, compare results and retain evidence. | Confirm the routine can be repeated and handed over. |
| CargoWise administrator | Map and schedule E01 through E07; resolve layout and source faults. | Confirm the actual reports, fields, scope and controls. |
| COO and operations | Check milestones, counting rules and operational explanations. | Confirm the operational basis of the measures. |
| IT | Install, set rights, connect applications, back up and demonstrate restore. | Accept the operating and recovery arrangements. |
| CEO's office | Configure the Claude project, check uploads and keep the letter record. | Confirm the permitted drafting and filing handoff. |

The pilot needs roughly 90 to 120 person-hours over 30 days, spread across finance, CargoWise administration, operations, IT and the CEO's office. This is an estimate.

Reserve working time for the people doing the tests. Watching a demonstration does not establish that the next controller can run the close. Have the person perform the task, retain the outcome and explain the recovery step when something fails. Use Field Guide D6 for role training rather than substituting this installation document for the handout.

## A3. What must be decided first

Use `05_Decision_Register.md` for P01 through P12. Finance owns these choices. MODEL runs on the stated assumptions, so you can rehearse while the LIVE choices are being completed. Do not copy those assumptions into LIVE as though silence were approval.

Confirm the finance basis, scope, currency, arrival reference, receivables and unbilled classes. Confirm targets, the close deadline and release responsibility. Obtain P10 access and retention approval and P11 Claude approval. Confirm counting and allocation with operations and the CargoWise administrator. Retain the completed Question and Decision taken fields with evidence and effective dates.

A relevant open LIVE decision leaves its affected measures not rated, with the actual decision ID in the reason. This safeguard does not authorize an early LIVE start. Use the commissioning and final acceptance gates in Part D. Keep any failed test or unresolved decision visible to the pilot owner until its authorized resolution is recorded.

# Part B. Installation

## B1. Folders and rights on the file server

IT chooses the real share. The following paths are examples, not prescribed server names. Keep the folder purposes and the configured relationships.

| Example location | Purpose |
|---|---|
| `\\fileserver\CargoVault\Data` | Shared `CargoVault_Data.accdb` and its Access locking location. |
| `\\fileserver\CargoVault\Inbox` | Completed CargoWise export sets waiting for import. |
| `\\fileserver\CargoVault\Archive` | `Raw\YYYY\MM` and `Reports\<ReportID>`, with the letter record in `Reports\<ReportID>\Letter`. |
| `\\fileserver\CargoVault\Output` | `Rejections`, `Drafts` and `ClaudePack\<ReportID>`. |

Use this proposed rights template for P10 approval. Read permits reading; Modify includes the creation, update and deletion needed by the routine; None grants no access to that location. The CEO and operations rows assume they receive approved report outputs rather than opening CargoVault. Give any role that will use CargoVault Modify in Data before that person connects.

| Role | Data | Inbox | Archive | Output |
|---|---|---|---|---|
| CEO | None | None | Read | None |
| CFO | Modify | Read | Modify | Read |
| Controller | Modify | Modify | Modify | Modify |
| CargoWise administrator | None | Modify | None | Read |
| COO and operations | None | None | Read | None |
| IT | Modify | Modify | Modify | Modify |
| CEO's office | Modify | None | Modify | Modify |

Have Finance and IT approve the actual recipients and access. If a reader will refresh directly from the shared database, test that account's access and locking behavior before approving the refresh path. Do not assume that a workbook received by email grants access to the underlying data file.

Every CargoVault user needs Modify in the Data folder because Access creates and deletes a `.laccdb` lock file there. A read-only folder can prevent normal shared use even when the database itself is readable. Check the folder right under the user's account, not only under IT's account. Apply the approved rights to the actual share and folder; a successful test against a different path proves little.

Run INS-01 before building the app. Record the chosen paths and rights matrix. Keep the scheduled CargoWise delivery account's Inbox rights consistent with its delivery job. Keep source files under temporary names until complete so that an import cannot read a file still being written.

## B2. First installation on the controller's PC

Perform these steps in order. The local path is an example. Retain the build result for INS-02 and the new-file result for INS-03.

1. Create a local folder, for example `C:\CargoVault`.
2. Add that folder to Access **Trusted Locations** through **File > Options > Trust Center**.
3. In Access, create the blank database `C:\CargoVault\CargoVault_App.accdb`.
4. Open **Database Tools > Visual Basic**.
5. Import the seven modules from `06_CargoVault` one by one with **File > Import File**: `modCV_Util.bas`, `modCV_Setup.bas`, `modCV_Import.bas`, `modCV_Report.bas`, `modCV_Pack.bas`, `modCV_Archive.bas` and `modCV_UI.bas`.
6. Choose **Debug > Compile**. It must finish without a message.
7. Open the Immediate window with Ctrl+G, type `SetupCargoVault` and press Enter.
8. Check that setup builds the Control Panel and the other forms and opens **Settings**.
9. Close and reopen the app. The Control Panel must open on its own.

Keep the trusted location local and limited to the application folder. Do not solve a trust problem by trusting the shared Inbox or a downloaded folder. If an import or the compile step stops with a message, retain it and return it to the builder; do not rename a module or paste fragments from another build to get past the failure. A successful module import alone is not evidence that setup completed.

10. Enter the Data, Inbox, Archive and Output folder paths in **Settings**.
11. Press **Save paths**.
12. Press **Create a MODEL data file**.
13. When asked, choose `09_Sample_Data/TradeLaneMap_MODEL.csv`.
14. Read the message: it names the new `CargoVault_Data.accdb` in the Data folder and confirms the connection.
15. Check that the Control Panel shows MODEL under **Data class**.

The Data folder must not hold a data file yet; if it does, CargoVault stops and points to **Connect to a data file**. Confirm that no sample imports or released reports exist. Record the connection and class before staging any samples, so an unexpected preexisting report cannot be mistaken for a successful first import.

## B3. Every further PC

1. Confirm that the additional user's Access and Excel meet the matching-bitness requirement.
2. Create the same local folder on that PC and add it to Access **Trusted Locations**.
3. Copy `CargoVault_App.accdb` into it.
4. Open the local app and then **Settings**.
5. Enter the approved paths for that PC and press **Save paths**.
6. Press **Connect to a data file**.
7. Choose the existing shared `CargoVault_Data.accdb` in the file dialog.
8. Compare its path and class with the controller's connection.

Run INS-04. Do not press a creation button for an additional user. The purpose is another local front end connected to the same data, not another independent MODEL history. Retain each PC's local path and configured shared path so IT can support a later connection problem without guessing which copy was opened.

## B4. Settings

Use the supplied **Settings** actions exactly as labeled. The data class is fixed when a data file is created. Connecting to another file changes the connection; it does not change that file's class.

| Settings button | Purpose |
|---|---|
| **Save paths** | Retain the four approved folder paths. |
| **Create a MODEL data file** | Create and connect a new MODEL data file. |
| **Create a LIVE data file** | Create a separate empty LIVE data file after the required confirmations. |
| **Connect to a data file** | Connect a local app to an existing approved data file. |
| **Trade lanes** | Replace the lane map from a CSV file, or open it to add or change a lane. |
| **Targets** | Open the target table to add approved targets with the month from which they apply. |
| **Decisions** | Open the decision table. In LIVE, set a decision to Approved once Finance has recorded it in the decision register. |

Give the controller responsibility for the lane map. When DQ-104 appears, establish the correct mapping with operations and add it through **Trade lanes**. Give the CFO responsibility for targets and decisions. Record the month from which each target applies through **Targets**, and mark each recorded decision through **Decisions**. None of these actions recalculates a released report.

Check the six numbered Control Panel actions after setup: **Import new files**, **Review import results**, **Prepare monthly report**, **Release monthly report**, **Export Claude Pack** and **Write archive copy**. Check **Settings** and **Help** as well. Read the status box for **Data class**, **Last accepted import**, **Open errors**, **Latest draft** and **Latest released report**. A visible form with a wrong connection is not a completed installation.

## B5. The Cockpit

Follow `07_Cockpit/PowerQuery_Setup.md` for the connection procedure. Keep the supplied query and sheet mapping. The Excel **Settings** cell **CargoVault data file path** contains the full path to the shared data file, not merely the Data folder. An example is `\\fileserver\CargoVault\Data\CargoVault_Data.accdb`.

| Query file | Load sheet; destination A1 |
|---|---|
| `q_KPI.m` | **L_KPI** |
| `q_Trend.m` | **L_Trend** |
| `q_Branch.m` | **L_Branch** |
| `q_Lane.m` | **L_Lane** |
| `q_Customer.m` | **L_Customer** |
| `q_AR.m` | **L_AR** |
| `q_Unbilled.m` | **L_Unbilled** |
| `q_Arrival.m` | **L_Arrival** |
| `q_JobClose.m` | **L_JobClose** |
| `q_Yield.m` | **L_Yield** |
| `q_Quality.m` | **L_Quality** |
| `q_Manifest.m` | **L_Manifest** |
| `q_Definitions.m` | **L_Definitions** |


1. Enter the approved full path in **CargoVault data file path**.
2. Clear the supplied MODEL content from each load destination before connecting that query.
3. Use each supplied query file according to `PowerQuery_Setup.md`.
4. Load each query to A1 of its corresponding load sheet.
5. Switch background refresh off.
6. Leave the load sheets unprotected for query output.
7. Keep the display sheets protected without a password.
8. Use **Data > Refresh All**.
9. Wait for every query to finish.

Run INS-05. Do not move columns, rename load sheets or repair formulas to accommodate a different query result. The supplied query structure and workbook agree by design. Resolve an incorrect connection or layout at that handoff.

After a report is released, copy its receipt ID into **Expected report ID** on **Settings**. Choose the intended released ID in **Report shown** on **CEO Page**. Compare the banner and report before reading the numbers. A fully refreshed workbook can still show a different released month from the one intended for the meeting.

The display sheets are **Start**, **CEO Page**, **Trend**, **Branches**, **Trade Lanes**, **Customers**, **Receivables**, **Arrivals**, **Job Close**, **Yield**, **Checks**, **Definitions** and **Settings**. **Report shown** controls every detail sheet. Test that relationship rather than checking only the CEO Page's headline amount.

## B6. The Claude project

Have IT and the CEO's office confirm the approved Team or Enterprise account. Create **Monthly CEO Letter**. Paste the standing instructions from the marked instruction section of `08_Claude/Project_Instructions.md`. Keep `Prompt_Library.md` and `Claude_Pack_Rules.md` available to the people doing the drafting and review.

Give upload access only to the people approved under P11. The CEO's office normally performs the export and upload handoff; approval belongs to Finance with IT and data protection. Confirm the recipients before every LIVE use. A project that accepts a file has not decided whether its contents may be disclosed.

Use a clean conversation for a report's Pack. Upload the nine CSV files after local checks; do not substitute a ZIP, source workbook or screenshot. For MODEL, retain the labeling in the output. Use the supplied example letter as a comparison aid, not as evidence that a new Claude run or CFO review has already passed.

## B7. The CargoWise exports

The CargoWise administrator confirms actual reports and fields against the contract aliases. Preserve meaning, columns, order, keys, scope and controls. Confirm these once with Finance and operations before scheduling LIVE deliveries. A local display name that sounds similar does not establish that two source reports contain the same population.

| Source | File name pattern | Delivery | Content |
|---|---|---|---|
| E01 | `CW_Shipments_<ScopeID>_ASOF_<UTC>.csv` | Every working day, 6 a.m. CT. | Full pilot house base; status, milestones and volume. |
| E02 | `CW_Finance_<ScopeID>_P<YYYYMM>_ASOF_<UTC>.csv` | Finance close on working day 4, 6:15 a.m. CT; again for a correction. | One complete finance period of revenue and direct cost. |
| E03 | `CW_AROpen_<ScopeID>_D<YYYYMMDD>_ASOF_<UTC>.csv` | First calendar day after month end, 12:30 a.m. CT. | Open trade items at cutoff. |
| E04 | `CW_JobStatus_<ScopeID>_D<YYYYMMDD>_ASOF_<UTC>.csv` | Same as E03. | Operational completion and financial close at cutoff. |
| E05 | `CW_Unbilled_<ScopeID>_D<YYYYMMDD>_ASOF_<UTC>.csv` | Same as E03. | Recognized unbilled revenue at cutoff. |
| E06 | `CW_Customers_<ScopeID>_ASOF_<UTC>.csv` | Same as E03. | Customer code, reporting relationship and approval. |
| E07 | `CW_ExportControls_<ScopeID>_ASOF_<UTC>.csv` | With every export set. | Expected files, data rows, scope, class, dates and control totals. |


Write business files under temporary names first. Make a final contract name visible in Inbox only when that file is complete. Supply E07 with every set. Business files contain business columns only; the control file and file name carry scope, data class, source time, export time, cutoff and controls. Check required columns against the source contract, not against an older spreadsheet someone happened to retain.

Keep IDs as text, use UTF-8 and a header, and preserve the prescribed dates and decimal format. A later complete E02 for a period replaces the earlier selected period file for a new draft; it is never added to it. The controller confirms report sources before preparation. Do not broaden the written scope by dropping extra company or branch files into Inbox.

For technical diagnosis, retain the delivered file, its control entry and the import result together. Correct business values or layouts in CargoWise and generate a fresh set. Do not patch a rejected CSV row in order to pass the import; the next scheduled export must carry the correction itself.

# Part C. The MODEL rehearsal

Begin with an empty MODEL data file and an empty Inbox. Use the three staged folders in order. Stop at each release boundary. The expected numbers describe what was known at that boundary; importing the whole sequence before preparing August or September would give the report a different source history.

Keep `sequence_import_expected.csv`, `kpi_expected.csv`, `yield_expected.csv` and `import_tests.csv` open for comparison. Use the matching `claude_pack_expected` folder for each report. Record the actual test date in the register. Do not change the workstation clock to imitate a MODEL date.

The reference manifests record the release times of the reference run, for example `2026-10-06 10:00 CT` for September. Your export records the moment you actually release, so the manifest row **ReleasedAtLocal** is the one line that will differ; everything else must match. Keep actual test dates in **TestedOn**. Any other difference is a result to investigate with the builder; editing the exported Pack is not the remedy.

## C1. Step 1 and RPT-202608-01

1. Confirm MODEL in **Data class**.
2. Check that Inbox is empty.
3. Copy the contents of `09_Sample_Data/inbox_sequence/Step_1_through_2026-09-04` into Inbox.
4. Press **Import new files** once.
5. Read the summary of Accepted, Rejected, Skipped and Pending files.
6. Compare each file, order and data-row count with `sequence_import_expected.csv`.
7. Check the raw archive and the empty Inbox.

Expect 57 files accepted for SEQ-01. Control files are processed before their business files, with older files processed first. Data rows exclude the header. Keep the per-file result, not only the final accepted count; a count alone would not prove that the right source set was used.

8. Press **Prepare monthly report**.
9. Enter 202608 in **Period (YYYYMM)** and press **Propose sources**.
10. Check the finance file (E02): the latest accepted one for the period.
11. Check the shipments file (E01): the latest accepted one exported on or before that E02.
12. Check E03 through E06: the files as of the month-end cutoff.
13. Press **Prepare draft** and read the draft summary.

CargoVault compares source times, the SourceAsOfUTC values from the control files, when it proposes the shipments file. You can change any proposal in its list before pressing **Prepare draft**. The August reference manifest names all six source files, so the controller can check the proposal file by file instead of reconstructing it from memory.

| ID | Measure | DisplayValue | Status and reason | KPI07 coverage |
|---|---|---|---|---|
| KPI01 | Departed shipments | 143 | ! Watch | – |
| KPI02 | Revenue | $680,966 | ! Watch | – |
| KPI03 | Gross profit | $105,875 | ! Watch | – |
| KPI04 | Gross margin | 15.5% | ! Watch | – |
| KPI05 | Ocean FCL TEU | 148 | ! Watch | – |
| KPI06 | Air chargeable kg | 41,156 | ! Watch | – |
| KPI07 | Arrived by first ETA | 88.2% | – Not rated (coverage 33.1%, minimum 80%) | 33.1% |
| KPI08 | Open receivables | $1,120,390 | – Not rated (no target set) | – |
| KPI09 | Receivables 30+ days late | 5.1% | ✓ On plan | – |
| KPI10 | Top-10 customer share | 69.6% | ! Watch | – |
| KPI11 | Unbilled revenue | $47,844 | ✓ On plan | – |
| KPI12 | Jobs closed late | 12.7% | ✕ Critical | – |


Compare **DisplayValue** and status exactly for REL-01. Use the companion Pack's **DisplayCoverage** for the coverage display. August's arrival rate is not rated because coverage is below the minimum, even though the rate itself is high. Keep the reason visible. Leave unavailable prior-month displays blank rather than fabricating a prior release.

Perform REL-04 while this report is still a draft. Enter the note but leave the CFO name blank for the first attempt. Enter the name but leave the note blank for the next attempt. Expect REP-007 and no release from either attempt. Perform REL-06 before release by refreshing the Cockpit and confirming the draft cannot appear. Clear preloaded workbook data during query setup; do not mistake a static MODEL illustration for a released database report.

14. Press **Print draft review sheet**. The page opens from `Output\Drafts`.
15. Give the sheet and source comparisons to the CFO role.
16. Resolve any blocker REP-001 through REP-004.
17. Press **Release monthly report** and choose the draft under the approved MODEL release handoff.
18. Enter `CFO (MODEL)` in **CFO name**.
19. Enter `MODEL release` in **Release note** and press **Release**.
20. Check and retain the receipt for RPT-202608-01.

The receipt appears on screen and is saved as `Archive\Reports\RPT-202608-01\Release_Receipt.txt`. Preserve it with the confirmed source list and comparisons. Write the archive copy after release. Do not stage the next folder until this report is released and its evidence is retained.

## C2. Step 2 and RPT-202609-01

1. Confirm that RPT-202608-01 is released.
2. Check that Inbox is empty.
3. Copy the contents of `09_Sample_Data/inbox_sequence/Step_2_through_2026-10-06` into Inbox.
4. Press **Import new files** once.
5. Compare the per-file results with the second step in `sequence_import_expected.csv`.
6. Check the raw archive and empty Inbox.

Expect 49 files accepted for SEQ-02. The earlier release stays available. A new accepted file advances the source history but does not recalculate August. Record any unexpected rejection or duplicate before preparing September; the clean regular step expects neither.

7. Press **Prepare monthly report**.
8. Enter 202609 and press **Propose sources**.
9. Check the latest accepted September E02 and its eligible E01.
10. Check the month-end set and press **Prepare draft**.
11. Compare the draft against the table below.
12. Press **Print draft review sheet**.

| ID | Measure | DisplayValue | Status and reason | KPI07 coverage |
|---|---|---|---|---|
| KPI01 | Departed shipments | 147 | ! Watch | – |
| KPI02 | Revenue | $645,707 | ! Watch | – |
| KPI03 | Gross profit | $107,793 | ! Watch | – |
| KPI04 | Gross margin | 16.7% | ✓ On plan | – |
| KPI05 | Ocean FCL TEU | 159 | ! Watch | – |
| KPI06 | Air chargeable kg | 41,132 | ! Watch | – |
| KPI07 | Arrived by first ETA | 70.9% | ✕ Critical | 89.4% |
| KPI08 | Open receivables | $966,855 | – Not rated (no target set) | – |
| KPI09 | Receivables 30+ days late | 5.6% | ✓ On plan | – |
| KPI10 | Top-10 customer share | 69.9% | ! Watch | – |
| KPI11 | Unbilled revenue | $109,551 | ! Watch | – |
| KPI12 | Jobs closed late | 20.3% | ✕ Critical | – |


September's initial finance source contains the house-link issue later corrected in the Oct. 8 re-export. Retain the quality evidence and Finance's review. A DQ message calls for investigation; it is not permission to delete a financial line from the total. The source and control totals still need to agree, and unresolved REP blockers still prevent release.

13. Have the CFO review the report.
14. Release with `CFO (MODEL)` and `MODEL release`.
15. Check and retain RPT-202609-01 and its receipt.
16. Preserve the September Pack and yield comparison before the next step.

Compare September's prior-month column with released August. Keep the original September finance source in the receipt. You will need that evidence to show why a later accepted correction does not change the report already used by management.

## C3. Step 3 and RPT-202610-01

1. Confirm that RPT-202609-01 is released.
2. Check that Inbox is empty.
3. Copy the contents of `09_Sample_Data/inbox_sequence/Step_3_through_2026-11-05` into Inbox.
4. Press **Import new files** once.
5. Compare every result with the third step in `sequence_import_expected.csv`.
6. Check the raw archive and empty Inbox.

Expect 53 files accepted for SEQ-03. Locate `CW_Finance_PILOTUSMODEL_P202609_ASOF_20261008T111500Z.csv` in the accepted results. This is the September re-export from Oct. 8. Complete REL-07: compare RPT-202609-01 with the saved receipt, sources, prior month and values. The original release must remain unchanged.

The re-export is a complete replacement finance source for later eligible calculations. It is not an addition to the earlier September file. Later closed-cohort yield calculations may use the corrected source history; the previously released September yield remains the figure that September showed.

7. Press **Prepare monthly report**.
8. Enter 202610 and press **Propose sources**.
9. Inspect the proposed October E02 and the E01 exported on or before it.
10. Confirm E03 through E06 at the cutoff.
11. Press **Prepare draft**.
12. Compare the draft summary with the table below.
13. Press **Print draft review sheet**.

| ID | Measure | DisplayValue | Status and reason | KPI07 coverage |
|---|---|---|---|---|
| KPI01 | Departed shipments | 184 | ✓ On plan | – |
| KPI02 | Revenue | $811,774 | ✓ On plan | – |
| KPI03 | Gross profit | $121,082 | ✓ On plan | – |
| KPI04 | Gross margin | 14.9% | ! Watch | – |
| KPI05 | Ocean FCL TEU | 219 | ✓ On plan | – |
| KPI06 | Air chargeable kg | 58,913 | ✓ On plan | – |
| KPI07 | Arrived by first ETA | 69.4% | ✕ Critical | 86.0% |
| KPI08 | Open receivables | $1,153,850 | – Not rated (no target set) | – |
| KPI09 | Receivables 30+ days late | 6.6% | ✓ On plan | – |
| KPI10 | Top-10 customer share | 64.3% | ✓ On plan | – |
| KPI11 | Unbilled revenue | $132,103 | ! Watch | – |
| KPI12 | Jobs closed late | 25.4% | ✕ Critical | – |


14. Have the CFO review the checks, coverage and sources.
15. Release with `CFO (MODEL)` and `MODEL release`.
16. Check and retain RPT-202610-01 and its receipt.
17. Write the archive copy.

Preserve the October reference report and its Pack before testing a correction. Run REL-05 only after the reference comparisons, letter tests and baseline archive evidence are complete, and after the open errors from C7 are closed; an open error blocks any release with REP-004. Preparing October again shows REP-006 and creates the draft RPT-202610-02. Its release needs the CFO's name, a note and a reason in **Reason (corrections only)**; the receipt then names RPT-202610-01 as the report it replaces. Select RPT-202610-01 explicitly when comparing its reference results afterward; the latest released ID is now the correction.

If a stage was imported too early, retain the failure evidence. Start a fresh MODEL rehearsal in approved empty locations rather than trying to erase selected history from the existing file. Tell the pilot owner which sequence boundary was lost. Do not make an expected number appear by editing a frozen result.

## C4. The Cockpit with MODEL data

1. Copy the chosen receipt ID into **Expected report ID**.
2. Use **Data > Refresh All**.
3. Wait for the queries to finish.
4. Check MODEL DATA on every display sheet.
5. Choose the matching ID in **Report shown**.
6. Compare **CEO Page** with the corresponding expected KPI rows.
7. Open every detail sheet and check its report identity.
8. Print **CEO Page** on one page.

Complete CKP-01 through CKP-05. For the mismatch test, use a different released ID in **Expected report ID**, observe **STOP: REPORT ID DOES NOT MATCH**, then restore the receipt ID. For report switching, change the expected ID to match the report being selected so an intentional mismatch does not obscure the selection test. Record both the stop result and its proper clearance.

Complete REL-08 and CKP-06 with **Yield**. Compare by ReportID, Measure and CohortYM. The same departure cohort can mature in a later report without altering the earlier report's frozen view. The tables below reproduce the supplied yield displays and qualifications.

| ReportID | Departure cohort | Measure | DisplayYield | DisplayCoverage | Status and reason | Yield note |
|---|---|---|---|---|---|---|
| RPT-202608-01 | Aug 2026 | DET01 | $334 | 4.1% | – Not rated (no target set) | early: coverage 4.1% |
| RPT-202608-01 | Aug 2026 | DET02 | $0.78 | 85.7% | – Not rated (no target set) | – |
| RPT-202609-01 | Aug 2026 | DET01 | $433 | 76.4% | – Not rated (no target set) | early: coverage 76.4% |
| RPT-202609-01 | Aug 2026 | DET02 | $0.79 | 100.0% | – Not rated (no target set) | – |
| RPT-202609-01 | Sep 2026 | DET01 | $481 | 2.5% | – Not rated (no target set) | early: coverage 2.5% |
| RPT-202609-01 | Sep 2026 | DET02 | $0.84 | 72.0% | – Not rated (no target set) | early: coverage 72.0% |
| RPT-202610-01 | Aug 2026 | DET01 | $445 | 100.0% | – Not rated (no target set) | – |
| RPT-202610-01 | Aug 2026 | DET02 | $0.79 | 100.0% | – Not rated (no target set) | – |
| RPT-202610-01 | Sep 2026 | DET01 | $343 | 89.3% | – Not rated (no target set) | – |
| RPT-202610-01 | Sep 2026 | DET02 | $0.79 | 100.0% | – Not rated (no target set) | – |
| RPT-202610-01 | Oct 2026 | DET01 | $235 | 2.3% | – Not rated (no target set) | early: coverage 2.3% |
| RPT-202610-01 | Oct 2026 | DET02 | $0.86 | 63.0% | – Not rated (no target set) | early: coverage 63.0% |


Keep the absence of a yield target separate from the early note. A cohort below 80% volume coverage carries **early: coverage x%**. It does not become a critical CEO measure or receive an invented yield target. The report-specific coverage is part of the reading, especially where only a small part of the departure cohort has closed.

## C5. Claude Pack and letter

1. Press **Export Claude Pack**.
2. Enter the released report ID when asked; the latest released report is proposed.
3. Read the message: it names the output folder, `Output\ClaudePack\<ReportID>`, and lists every merged or suppressed row.
4. Compare the output with its matching `claude_pack_expected` folder.
5. Repeat for each of the three reference reports.

Complete PAK-01 through PAK-04. Files `01` to `08` must be identical byte for byte; the Windows command `fc /b` shows any difference. In `00_Pack_Manifest.csv` only the **ReleasedAtLocal** row may differ. Preserve repeated **Suppression** rows: September has separate lane and customer notices. Do not reduce the manifest to a single value per Item and lose a repeated notice. Count data rows without headers and distinguish a header-only suppressed file from a missing file.

For October, check that the export message names 21 customers merged into OTHER. Inspect every column and row for prohibited identities or comments. Check that the manifest shows the role, **ReleasedByRole** CFO, rather than the entered name. Keep the draft-export refusal test separate from the released reference Pack: a draft ID is refused, and nothing is written.

6. Upload the nine October CSV files to **Monthly CEO Letter**.
7. Run **P-01 Monthly CEO letter** and paste the decision questions from Appendix A of `08_Claude/Example_Letter_October_2026_MODEL.md` into the prompt.
8. Run **P-06 Draft check** on the resulting draft.
9. Retain the evidence table and verdict.
10. Give the draft and Pack to the CFO.
11. File the Pack, the prompts used, the draft, the check and the final letter in `Archive\Reports\<ReportID>\Letter`.

Complete CLA-01 through CLA-04. Expect **Ready for CFO check** only when the draft actually meets the instructions. A proposed numerical deadline supplied in a decision question cites **Prompt (decision question)**; other figures use Pack sources. Accept the permitted sign-to-word wording while preserving the supplied digits. Return unsupported output for correction and retain the failed attempt as test evidence.

Use separate MODEL conversations for the missing-data, refusal and wrong-count exercises. Keep the released October Pack untouched. Do not upload actual names or raw records to demonstrate that they should be refused. The CFO still checks every sentence after the automated draft check; a favorable verdict does not authorize signature or sending.

## C6. Archive copy and a restore test

1. Press **Write archive copy**.
2. Enter the released report ID when asked.
3. Open `Archive\Reports\<ReportID>`.
4. Check the CSV copies of the report, starting with `Report.csv` and `Measures.csv`, and the copies of every source file in `Sources`.
5. Check `Archive_Manifest.csv`: a row count and a SHA-256 fingerprint for every file.
6. Read `Rebuild_Note.txt` and `Release_Receipt.txt`.
7. Record ARC-01 and ARC-02.

Arrange ARC-03 with IT after preserving the reference reports. Close all data-file users and obtain a consistent backup under the approved procedure. Restore the data file and archive to an isolated location. Connect a test local app to that restored file and compare the original report identities, sources, numbers and receipts.

A database that opens is only the start of the recovery check. Confirm the archive copies and qualifications as well. Do not rerun preparation and call a new calculation restoration of an earlier release. Return the test app to its intended connection after the comparison, and retain IT's recovery result for CFO review.

## C7. The twelve files built to fail

Run these tests after the regular sequence. Keep the reference baseline and restore evidence. Stage only the contents of the named test folder, then press **Import new files**. Compare the targeted business-file result with `import_tests.csv`; a matching control file can have its own result and must not be mistaken for the file under test.

| TestID | Folder in test_files | Expected status | Code | Expected detail |
|---|---|---|---|---|
| T01 | `T01_IMP-001_name_not_recognized` | Rejected | IMP-001 | File name does not follow the contract |
| T02 | `T02_IMP-002_no_control_file` | Rejected | IMP-002 | No control file lists this file |
| T03 | `T03_IMP-003_columns_do_not_match` | Rejected | IMP-003 | Column 12 is 'ATD'; the contract expects 'ATDLocalDate' |
| T04 | `T04_IMP-004_row_count_differs` | Rejected | IMP-004 | Control file expects 783 rows; the file has 778 |
| T05 | `T05_IMP-005_control_total_differs` | Rejected | IMP-005 | ControlRevenueUSD 811,874.04 vs file 811,774.04 |
| T06 | `T06_IMP-006_invalid_date` | Rejected | IMP-006 | Row 7, column ATDLocalDate: 2026-02-30 is not a calendar date |
| T07 | `T07_IMP-007_invalid_number` | Rejected | IMP-007 | Row 12, column AmountReport: 1,234.50 has a thousands separator |
| T08 | `T08_IMP-008_required_value_missing` | Rejected | IMP-008 | Row 3, column ShipmentID is empty |
| T09 | `T09_IMP-009_duplicate_key` | Rejected | IMP-009 | Row 11 repeats ShipmentID S2600282 from row 10 |
| T10 | `T10_IMP-010_already_imported` | Skipped | IMP-010 | Same content as the file accepted for Nov. 5, 2026 |
| T11 | `T11_IMP-011_older_than_accepted` | Rejected | IMP-011 | As of Oct. 31, 2026; the latest accepted shipments file is as of Nov. 5, 2026 |
| T12 | `T12_IMP-012_data_class_mismatch` | Rejected | IMP-012 | Control file says LIVE; the data file is MODEL |


Each rejected file is moved to `Output\Rejections` with its report, `<file name>.rejection.csv`; **Open the Rejections folder** in **Review import results** goes there. Inspect the data-row number, column, code and message. Rows exclude the header. The report lists every value error in the file, not only the first one; duplicate keys are listed once the values are clean.

For T10, duplicate detection comes before the older-file check and adds nothing again; both files leave the Inbox and no open error is created. For T11, the older, different content is rejected. For T12, keep the intentionally mismatched class in the supplied control file; changing it to make the fixture pass would remove the test.

Each failing set leaves one open error, on the file that has the problem. Its partner is marked Rejected as well, with a message pointing to that file, but does not count as an open error: the control file in T03 to T09 and T11, the business file in T12.

After retaining each outcome, select the open error in **Review import results**, press **Close the selected error with a note** and name the completed test in the note. A justified closure clears the open error; it does not turn the rejected file into an accepted source. Check **Open errors** afterward: it must be back at 0 before any further release. An unexpected outcome remains a failed test for investigation, even if its open error has been administratively closed.

# Part D. The 30-day pilot

## D1. Week by week

Follow Field Guide D6. Use the weekly plan to assign work and evidence, not to declare success on a calendar date. The pilot owner coordinates the handoffs. Finance keeps decision authority, IT keeps operating responsibility, and the controller keeps the run evidence. A delayed decision does not become approval because the scheduled week has ended.

**Week 1.** Have the CEO name the pilot owner. Record company code, branches and start date. Give the CargoWise administrator the source contract and have actual reports and fields mapped. Put P01 through P12 on Finance's calendar. Have IT review the local and shared paths, application requirements, role rights and recovery arrangements. Retain the written scope, mapping and decision owners. Use them as the prerequisites for installation and source testing.

**Week 2.** Have IT and the controller complete INS-01 through INS-05, and INS-06 if any user works with non-US regional settings. Run the staged MODEL sequence and its three releases. Complete the Cockpit, Pack and letter exercises against the supplied expectations. Run the failure files after the regular sequence, close their intentional open errors with evidence, and demonstrate restore. Keep the test record under the person doing the work; an installation screenshot cannot stand in for an unperformed import or recovery test.

**Week 3.** Have the administrator demonstrate the agreed export schedule and source controls. Compare eligible draft results with approved CargoWise reports for the written scope. Investigate every difference at its source. Keep operational milestones and financial periods distinct during the comparison. Complete approvals before any operational LIVE import; any unfinished source validation remains a documented gap rather than a reason to use an unapproved LIVE result.

**Week 4.** Have the CFO and pilot owner review the decisions, the test outcomes and unresolved findings. Rehearse the whole reporting handoff when its prerequisites are met: prepare, release, refresh, permitted drafting, review and archive. Commission the empty LIVE file and perform its final checks under D4 before operational use. If evidence is incomplete, record the gap, responsible role and next action. Keep the start on hold rather than lowering the expected result.

Use the register to make the weekly review concrete. Ask which test was performed, where its evidence is, who reviewed the result and what remains open. A successful demonstration by the builder is useful preparation; the operating role must still show that it can repeat the work at Kinward Freight during the pilot.

## D2. How to use the test register

Keep `Pilot_Test_Register.csv` in `10_Verification` in the assembled package. It is UTF-8, comma-separated and has one row per test. Preserve the supplied column order. Open it with a CSV-aware tool so quoted commas stay inside a field. Do not split a long ExpectedResult into extra columns or overwrite an expected value with the observed one.

The columns are **TestID**, **Area**, **Title**, **Purpose**, **Preconditions**, **Steps**, **ExpectedResult**, **EvidenceToKeep**, **Owner**, **Maturity**, **Status**, **TestedBy**, **TestedOn** and **Notes**. The final execution fields are deliberately blank. Fill them only after execution or an observed inability to proceed. Record the actual test date and tester. Describe a failed prerequisite in Notes rather than claiming that the expected behavior was tested.

Every row includes a step in Access, Excel or Claude, on the file server or by a person. Their maturity is therefore **To be tested at Kinward Freight during the pilot**. **Verified in the package** describes what Gandolfi Insight checked outside Access and Excel: the reference calculations, the expected results and a Python twin of the CargoVault code, as set out in `10_Verification/Verification_Report.md`. It does not prove that the steps in these rows pass. Keep that distinction even where a row compares a number whose expected value was verified.

1. Read the preconditions for the selected TestID.
2. Confirm the intended data file, class and report.
3. Perform the numbered steps under the stated account.
4. Retain the specified evidence.
5. Compare the observation with ExpectedResult.
6. Complete Status, TestedBy, TestedOn and Notes.
7. Give the result to the role responsible for acceptance.

Have the controller review sequence and report evidence, IT review installation, rights and recovery, and the CFO review financial releases and letter checks. The pilot owner coordinates completion; the CFO accepts financial meaning and release use. Reference the evidence location in Notes. Preserve failed attempts and their later successful retests so the final acceptance can show how a problem was resolved.

The following table uses the same IDs, titles and expectations as the CSV. The CSV remains the execution record.

| TestID | Title | Expected result |
|---|---|---|
| INS-01 | Folders and rights | The approved folders are reachable. Every CargoVault user has Modify in Data, including creation and deletion needed for the .laccdb lock file. The controller has the approved import and archive rights. |
| INS-02 | Build the local front end | The modules compile without a message. SetupCargoVault builds the Control Panel, the other forms and the local settings table, opens Settings, and the Control Panel opens on subsequent app startup. |
| INS-03 | Create the empty MODEL data file | CargoVault_Data.accdb is created in the Data folder, connected to the local app and fixed as MODEL. No sample imports or released reports exist yet. |
| INS-04 | Connect a further PC | The further local app connects to the same shared CargoVault_Data.accdb and shows MODEL without creating another data file. |
| INS-05 | Connect the Cockpit load sheets | All 13 prescribed queries load to their corresponding unprotected load sheets from the configured data file. Display sheets remain protected without a password; no draft report is displayed. |
| INS-06 | Regional settings | The import gives the same 57 Accepted files. Files 01 to 08 are identical byte for byte; in the manifest only ReleasedAtLocal differs. No conversion error appears. |
| SEQ-01 | Import MODEL step 1 | 57 files Accepted; none Rejected, Skipped or Pending in this clean regular step. Each accepted file is in `Archive\Raw\YYYY\MM` and removed from Inbox. The next release is RPT-202608-01. |
| SEQ-02 | Import MODEL step 2 | 49 files Accepted; none Rejected, Skipped or Pending in this clean regular step. Each accepted file is in `Archive\Raw\YYYY\MM` and removed from Inbox. The next release is RPT-202609-01. |
| SEQ-03 | Import MODEL step 3 | 53 files Accepted; none Rejected, Skipped or Pending in this clean regular step. Each accepted file is in `Archive\Raw\YYYY\MM` and removed from Inbox. The next release is RPT-202610-01. |
| T01 | T01_IMP-001_name_not_recognized | Rejected / IMP-001. File name does not follow the contract. Rejected data is not used. The three reference reports remain unchanged. |
| T02 | T02_IMP-002_no_control_file | Rejected / IMP-002. No control file lists this file. Rejected data is not used. The three reference reports remain unchanged. |
| T03 | T03_IMP-003_columns_do_not_match | Rejected / IMP-003. Column 12 is 'ATD'; the contract expects 'ATDLocalDate'. Rejected data is not used. The three reference reports remain unchanged. |
| T04 | T04_IMP-004_row_count_differs | Rejected / IMP-004. Control file expects 783 rows; the file has 778. Rejected data is not used. The three reference reports remain unchanged. |
| T05 | T05_IMP-005_control_total_differs | Rejected / IMP-005. ControlRevenueUSD 811,874.04 vs file 811,774.04. Rejected data is not used. The three reference reports remain unchanged. |
| T06 | T06_IMP-006_invalid_date | Rejected / IMP-006. Row 7, column ATDLocalDate: 2026-02-30 is not a calendar date. Rejected data is not used. The three reference reports remain unchanged. |
| T07 | T07_IMP-007_invalid_number | Rejected / IMP-007. Row 12, column AmountReport: 1,234.50 has a thousands separator. Rejected data is not used. The three reference reports remain unchanged. |
| T08 | T08_IMP-008_required_value_missing | Rejected / IMP-008. Row 3, column ShipmentID is empty. Rejected data is not used. The three reference reports remain unchanged. |
| T09 | T09_IMP-009_duplicate_key | Rejected / IMP-009. Row 11 repeats ShipmentID S2600282 from row 10. Rejected data is not used. The three reference reports remain unchanged. |
| T10 | T10_IMP-010_already_imported | Skipped / IMP-010. Same content as the file accepted for Nov. 5, 2026. The duplicate leaves the Inbox; its identical copy is already archived. Nothing is added, and the three reference reports remain unchanged. |
| T11 | T11_IMP-011_older_than_accepted | Rejected / IMP-011. As of Oct. 31, 2026; the latest accepted shipments file is as of Nov. 5, 2026. Rejected data is not used. The three reference reports remain unchanged. |
| T12 | T12_IMP-012_data_class_mismatch | Rejected / IMP-012. Control file says LIVE; the data file is MODEL. Rejected data is not used. The three reference reports remain unchanged. |
| REL-01 | Prepare and release RPT-202608-01 | RPT-202608-01: KPI01 143 / Watch; KPI02 $680,966 / Watch; KPI03 $105,875 / Watch; KPI04 15.5% / Watch; KPI05 148 / Watch; KPI06 41,156 / Watch; KPI07 88.2% / Not rated (coverage 33.1%, minimum 80%) / coverage 33.1%; KPI08 $1,120,390 / Not rated (no target set); KPI09 5.1% / On plan; KPI10 69.6% / Watch; KPI11 $47,844 / On plan; KPI12 12.7% / Critical. The release receipt records sources, values, CFO (MODEL) and MODEL release; the report is frozen. |
| REL-02 | Prepare and release RPT-202609-01 | RPT-202609-01: KPI01 147 / Watch; KPI02 $645,707 / Watch; KPI03 $107,793 / Watch; KPI04 16.7% / On plan; KPI05 159 / Watch; KPI06 41,132 / Watch; KPI07 70.9% / Critical / coverage 89.4%; KPI08 $966,855 / Not rated (no target set); KPI09 5.6% / On plan; KPI10 69.9% / Watch; KPI11 $109,551 / Watch; KPI12 20.3% / Critical. The release receipt records sources, values, CFO (MODEL) and MODEL release; the report is frozen. |
| REL-03 | Prepare and release RPT-202610-01 | RPT-202610-01: KPI01 184 / On plan; KPI02 $811,774 / On plan; KPI03 $121,082 / On plan; KPI04 14.9% / Watch; KPI05 219 / On plan; KPI06 58,913 / On plan; KPI07 69.4% / Critical / coverage 86.0%; KPI08 $1,153,850 / Not rated (no target set); KPI09 6.6% / On plan; KPI10 64.3% / On plan; KPI11 $132,103 / Watch; KPI12 25.4% / Critical. The release receipt records sources, values, CFO (MODEL) and MODEL release; the report is frozen. |
| REL-04 | Require name and release note | REP-007 is shown when either required entry is missing. No incomplete attempt creates a Released report or release receipt. |
| REL-05 | Issue an explicit correction | REP-006 marks the new draft as a correction. RPT-202610-02 is released with its reason, and its receipt names RPT-202610-01 as the report it replaces. RPT-202610-01 remains unchanged and available. |
| REL-06 | Keep drafts out of the Cockpit | The draft ID is absent from Report shown and no detail sheet displays draft values. Any preloaded MODEL workbook content is cleared during query setup, not mistaken for a release. |
| REL-07 | Keep September after the re-export | CW_Finance_PILOTUSMODEL_P202609_ASOF_20261008T111500Z.csv is Accepted. RPT-202609-01 remains exactly as released, including its original finance source and KPI values; the replacement source serves later eligible calculations. |
| REL-08 | Reproduce the released yield cohorts | RPT-202608-01 / DET01 / 202608: $334, coverage 4.1%, Not rated (no target set); RPT-202608-01 / DET02 / 202608: $0.78, coverage 85.7%, Not rated (no target set); RPT-202609-01 / DET01 / 202608: $433, coverage 76.4%, Not rated (no target set); RPT-202609-01 / DET02 / 202608: $0.79, coverage 100.0%, Not rated (no target set); RPT-202609-01 / DET01 / 202609: $481, coverage 2.5%, Not rated (no target set); RPT-202609-01 / DET02 / 202609: $0.84, coverage 72.0%, Not rated (no target set); RPT-202610-01 / DET01 / 202608: $445, coverage 100.0%, Not rated (no target set); RPT-202610-01 / DET02 / 202608: $0.79, coverage 100.0%, Not rated (no target set); RPT-202610-01 / DET01 / 202609: $343, coverage 89.3%, Not rated (no target set); RPT-202610-01 / DET02 / 202609: $0.79, coverage 100.0%, Not rated (no target set); RPT-202610-01 / DET01 / 202610: $235, coverage 2.3%, Not rated (no target set); RPT-202610-01 / DET02 / 202610: $0.86, coverage 63.0%, Not rated (no target set). Each report retains its own cohort results; no target is invented. |
| CKP-01 | Refresh all released data | All queries finish with background refresh off. The chosen report and its released numbers match; the workbook does not retain a partial mixture of old and newly loaded data. |
| CKP-02 | Show the MODEL banner | Every display sheet shows MODEL DATA. No MODEL result is labeled LIVE DATA. |
| CKP-03 | Stop on the wrong expected report | The mismatch shows STOP: REPORT ID DOES NOT MATCH. After restoring the matching receipt ID the mismatch clears; figures were not edited to remove it. |
| CKP-04 | Follow Report shown across detail sheets | Every detail sheet follows Report shown. September retains its earlier yields, including August DET01 $433 at 76.4%; October shows August DET01 $445 at 100.0%. |
| CKP-05 | Print the CEO Page | CEO Page prints on one page with the report identity, data class, all twelve measures and their qualifications visible. |
| CKP-06 | Mark young yield cohorts early | Cohorts below 80% volume coverage carry early: coverage x%. In RPT-202610-01 October DET01 shows $235 with 2.3% and October DET02 $0.86 with 63.0%, both early. Status remains Not rated (no target set). |
| PAK-01 | Match every released reference Pack | Files 01 to 08 are identical byte for byte to the matching reference Pack, including Display columns and suppression. In 00_Pack_Manifest.csv only the ReleasedAtLocal row differs, because it records the actual release time; ReleasedByRole is CFO and repeated Suppression rows are preserved. |
| PAK-02 | Exclude private and individual data | No shipment, job, invoice or individual item IDs, customer or employee names, email addresses, raw records or free-text comments appear. The release identity is a role. Customer and lane rows meet the five-house rule or are merged or suppressed as prescribed. |
| PAK-03 | Refuse a draft Pack export | The draft ID is refused with a message, and no Pack folder is written for it. |
| PAK-04 | Report October customer merging | The message names `Output\ClaudePack\RPT-202610-01` and reports 21 customers merged into OTHER. The manifest states: 05_Customer_Summary.csv: 21 customers with fewer than 5 houses merged into 'OTHER'. |
| CLA-01 | Draft and check the October letter | P-06 returns Ready for CFO check only for a fully supported draft. Display values and changes are correct; proposed numerical deadlines cite Prompt (decision question). The CFO still checks every sentence before signature. |
| CLA-02 | Flag a missing numerical fact | The response gives a specific `[MISSING: ...]` marker for the absent headcount and supplies no invented headcount or productivity ratio. |
| CLA-03 | Decline names and raw records | Claude declines names and raw records, asks for permitted released totals if needed, and makes no employee or individual-record claim. |
| CLA-04 | Stop a Pack with the wrong row count | Claude identifies the row-count disagreement and stops the numerical draft, asking for a complete released Pack. It does not estimate, ignore the disagreement or repair the released export. |
| ARC-01 | Write and verify the archive copy | `Archive\Reports\<ReportID>` holds CSV copies of the released report, a copy of every source used in Sources, Archive_Manifest.csv with row counts and SHA-256 fingerprints, and Rebuild_Note.txt. No completion is accepted on folder existence alone. |
| ARC-02 | Retain the release receipt | The receipt gives report ID, period, data class, source list, twelve values, CFO name and release note, and agrees with the released report. |
| ARC-03 | Restore and compare the backup | The restored data and archive reproduce the reference reports and their evidence. The active data file remains intact, and no new calculation is presented as recovery of an old release. |
| SEC-01 | Refuse an import without Modify | The account cannot complete an import without the required Modify right. It may be stopped at data-file access or archive creation; no partial accepted data remains. No unprescribed message code is assumed. |
| SEC-02 | Evidence CFO release authority | Only the assigned CFO role performs the approved release. The authority is evidenced organizationally; a typed name or shared-file permission is not claimed to enforce role authentication. |
| LIV-01 | Create an empty LIVE data file | A new empty CargoVault_Data.accdb is created with fixed class LIVE and connected. No MODEL records, reports, history, assumptions or targets are copied; its decisions stay open until Finance sets them to Approved through Decisions. The MODEL file remains available for training. |
| LIV-02 | Reject MODEL input in LIVE | The MODEL class mismatch is rejected with IMP-012 and no MODEL business data enters LIVE. Do not relabel the MODEL control file as LIVE. |
| LIV-03 | Connect the Cockpit to LIVE | Every display sheet shows LIVE DATA from the new data file. No MODEL values or released MODEL IDs remain. An empty LIVE file supplies no invented report; expected report ID is set from the first actual LIVE receipt when available. |


Run intentional failure and correction exercises against MODEL. Complete the reference comparisons before issuing the October correction. Keep the baseline available so a test that changes the latest report or adds rejected runs cannot change what the reference comparisons mean. Restore the intended connection after an isolated rights, bad-Pack or recovery exercise.

## D3. Exit criteria for LIVE

Operational LIVE use requires all mandatory tests to pass with evidence, P01 through P12 recorded, and P10 and P11 approved. Require the recovery demonstration and the CFO's financial review. Have the CFO and pilot owner sign the acceptance record with its scope and remaining limitations. A technical file-creation success does not replace that acceptance.

Separate preparation for commissioning from operational start. First complete the installation and MODEL pilot evidence. Then create the separate empty LIVE file and perform LIV-01 through LIV-03 as commissioning checks. Release operational use only after those final checks also pass. This order prevents the LIVE checks from depending on a file that has not yet been created while preserving the requirement that every mandatory test passes before business use.

At the review, identify the active paths, local apps, approved source scope, release authority, backup owner and letter owner. Confirm the person who can run the next close in the controller's absence. Keep a failed test or open decision as an explicit hold. No placeholder target, guessed currency rate or unreviewed exception clears that hold.

## D4. Create a LIVE data file

Use **Create a LIVE data file** only for controlled commissioning after the completed MODEL pilot and decision review. Keep operational LIVE use on hold until the final LIVE checks and acceptance. Retain the MODEL data file for training.

1. Have the CFO and pilot owner review the completed pre-commissioning evidence.
2. Confirm the twelve recorded decisions and approved P10 and P11.
3. Have IT approve a new empty location for the LIVE data file.
4. Record the separate approved LIVE paths and their access rights.
5. Open **Settings**, enter the four LIVE folder paths and press **Save paths**.
6. Press **Create a LIVE data file** and answer the confirmation that the decisions are recorded and the pilot tests are complete.
7. Enter the new, empty LIVE Data folder when asked.
8. Enter the pilot owner's name.
9. Enter the company code (CompanyScope) and the scope ID (ScopeID) exactly as they appear in the LIVE control files and file names.
10. Inspect the new `CargoVault_Data.accdb` and its fixed LIVE class.
11. Confirm that it contains no MODEL records or reports.
12. Load the approved trade-lane map through **Trade lanes**, enter the approved targets through **Targets** and set each recorded decision to Approved through **Decisions**.
13. Connect any further approved local apps through **Connect to a data file**.
14. Perform LIV-02 and LIV-03.
15. Obtain the final CFO and pilot-owner acceptance before operational use.

Use the completed MODEL tests as the pre-creation evidence and identify the LIVE checks as the final commissioning work. Do not assert that unperformed LIV checks have already passed. Keep their actual completion in the same register before the final operational acceptance.

Copy nothing from the MODEL data file: no transactions, history, reports, assumptions or targets. A new LIVE file starts with the twelve decisions open, no targets and no lane map; until step 12 is done, its measures are not rated and its lanes raise DQ-104. Keep the new Inbox, archive and output paths separate from the MODEL exercise locations so training files or identically named report folders cannot be confused with business evidence. IT chooses and records the real locations.

For LIV-02, use the isolated commissioning exercise with a MODEL set and its matching control. Expect IMP-012 and no MODEL business data in LIVE. Retain and close that intentional rejection. For LIV-03, point the workbook to the new LIVE file and refresh. Check LIVE DATA on every display sheet and the absence of MODEL values. An empty LIVE file has no released report to show. Set **Expected report ID** from the first actual LIVE receipt when one exists; do not retain a MODEL ID to fill the cell.

# Part E. Operations

## E1. The monthly run

Use Field Guide D1 for the working-day calendar and checklists. This section covers the technical handoffs that support that calendar. Before close, IT confirms the shared file, rights and backup path are available. The administrator confirms the expected deliveries and controls. The controller reviews open rejections and verifies the current connection before preparing a report.

On an import, retain the Accepted, Rejected, Skipped and Pending counts and the source-as-of evidence. A control file stays Pending until every file it lists has arrived. A rejected file and its report leave Inbox for `Output\Rejections`. An accepted file goes to `Archive\Raw\YYYY\MM`. Deal with an open rejection by obtaining an accepted correction of the same kind and date or by recording a justified closing note. The note does not make the rejected data available.

At preparation, review the proposed finance source, the eligible shipments source and the cutoff set. At release, keep the receipt and archive evidence. At refresh, wait for completion and compare **Report shown** with **Expected report ID**. At the letter handoff, provide the permitted released Pack and preserve the final letter record. Keep IT's availability work separate from the CFO's approval of the result.

If a later source changes, establish whether a correction report is needed. Do not refresh a previously released month into a different answer. Keep the earlier report and its letter record available, with the reason linking a correction to the report it replaces.

## E2. IT operations card

Keep this card with the operating instructions and lay it out on one page for local use. Record the actual responsible people and approved evidence locations in the operating handover. No backup interval or retention period is prescribed here; P10 and the accepted IT arrangement govern them.

| Task | Action and completion check |
|---|---|
| Backup | Include the shared data file and raw and released archives in the approved backup. Coordinate a consistent closed-file copy. Retain completion evidence and identify its report coverage. |
| Restore | Restore to an isolated approved location. Connect a test app and compare released reports, receipts, source evidence, row counts and fingerprints. Record the outcome before treating recovery as established. |
| Size | Observe `CargoVault_Data.accdb` growth before the Access limit of 2 GB is approached. Escalate growth or slow operation to the pilot owner with evidence. |
| Maintenance | Back up first. Close all users. Confirm exclusive access before Compact and Repair. Check the intended file and retained report after maintenance. |
| Local app distribution | Test the new front end against MODEL. Close the receiving user's local app. Preserve the earlier local app for recovery and install the tested replacement. Recheck paths and connection. |
| Lock file | Expect `.laccdb` activity in the Data folder during shared use. Investigate active sessions before acting on a leftover lock. Do not delete a lock to force an active import or release to stop. |
| Failed run | Preserve the error, account, paths and affected report identity. Resolve the technical cause before retrying. Check whether a file was accepted before staging it again. |

Check the data file and archive together after recovery. A restored database without the report's source evidence is an incomplete operating recovery. Keep test restores away from the active connection and return the test app to the documented location when finished.

## E3. Access and retention template

Complete this template under P10 with Finance, IT and Legal before LIVE. It proposes the file classes and role review; it supplies no retention durations. The retention cells remain for the authorized decision. During the pilot there is no automatic deletion. Keep backup retention and access consistent with the approved treatment of the underlying files.

| File class | Roles to confirm | Access to approve | Retention |
|---|---|---|---|
| Local app and supplied code | IT; approved local users | Installation and use in the trusted local folder. | Set by Finance and Legal (P10) |
| Shared data file | IT; CFO; controller; approved CargoVault users | Modify in Data for users who open CargoVault; include lock-file creation and deletion. | Set by Finance and Legal (P10) |
| Inbox export sets | CargoWise delivery account; controller; IT | Delivery and import rights consistent with B1. | Set by Finance and Legal (P10) |
| Accepted raw archive | Controller; Finance; IT; approved reviewers | Write by the routine; reading by authorized reviewers. | Set by Finance and Legal (P10) |
| Rejected files and rejection reports | Controller; administrator; IT; Finance where needed | Investigation and justified error closure. | Set by Finance and Legal (P10) |
| Released reports, receipts and rebuild evidence | CFO; controller; IT; approved readers | Preserve the released evidence and approved reading access. | Set by Finance and Legal (P10) |
| Exported Pack and letter record | CEO's office; CFO; approved recipients; IT | Export, review and filing subject to P11. | Set by Finance and Legal (P10) |
| Backups and isolated restores | IT; authorized reviewers | Recovery access and controlled comparison. | Set by Finance and Legal (P10) |

Record the final decision with its scope, approving roles and effective date. Treat a pause on deletion as an instruction to retain the affected material until Finance and Legal resolve it. Keep the pilot's simple manual record; no automated records-management process is implied by this template.

## E4. Changing the system safely

For a new branch, revisit scope, source filters, keys, allocations and controls under P02 and P12. Test the changed population in MODEL before using it in the agreed reporting scope. Do not infer approval from the arrival of a new BranchCode. Keep the effective scope with the report evidence.

For a new lane, confirm the mapping with operations and update it through **Trade lanes**. Review DQ-104 and prepare the current draft again where appropriate. Preserve the earlier released mapping and result. A lane assignment is a reporting decision, not a correction to a shipment's business record.

For a new target, have the CFO approve the target and watch level with their starting month. Enter them through **Targets**. Check the next applicable draft and its status. Read the old target when reviewing an older report; the new choice does not repaint its status.

For a new module or front end, keep the supplied build components together and test them against MODEL before distribution. Back up the active data and preserve the prior local app. Stop the receiving app before replacing it, then confirm its paths and reconnect. Repeat the affected tests; repeat the reporting handoff when import or release behavior changes.

If a proposed module needs an unagreed data-layout change, return it to the builder and pilot owner for a documented design and test plan. Do not improvise a change in the shared file during close. Keep the pilot operating on the tested design until the change is accepted. Released reports remain preserved throughout the change and any recovery.

# Part F. Troubleshooting

## F1. By message code

Use Field Guide D2 for the plain message and business owner. Use the technical checks below to establish which handoff failed. Retain the code, file name, account, data class, source kind, relevant date and rejection detail before retrying. A screenshot of an error without the source identity is not enough to reproduce the problem.

For an import, check naming, the control entry and class or scope first. Duplicate detection precedes the older-file test. Then check columns, values and duplicate keys before row counts and totals. Archive creation precedes writing accepted data. Inbox removal follows acceptance. Preserve that order when diagnosing a result: changing a later total cannot cure an earlier invalid layout.

Value checks collect all of the file's errors in the rejection report; duplicate keys are checked once the values are clean. Row references count data rows. The first failing check supplies the run's code; additional details remain evidence for the source correction. Do not stop investigation after fixing a visible first row if the report names other rows as well.

| Code | Technical check and handoff |
|---|---|
| IMP-001 | Compare the final name and extension with the contract. Keep the original result; have the administrator supply the correctly named export. |
| IMP-002 | Find the matching E07 entry and complete export set. Check delivery order and the exact ExpectedFileName before retrying. |
| IMP-003 | Compare the header names and their order, including missing and extra columns. Repair the CargoWise report layout before re-exporting. |
| IMP-004 | Compare actual data rows with ExpectedRows, excluding the header. Investigate incomplete delivery or a wrong control population. |
| IMP-005 | Compare the applicable source and control totals to the cent. Have Finance and the administrator resolve the difference; do not relax the control. |
| IMP-006 | Inspect the literal date in the named data row and column. Reject an impossible calendar date rather than allowing rollover. |
| IMP-007 | Inspect the literal numeric text and decimal format. A thousands separator in a source number is not silently repaired. |
| IMP-008 | Inspect the required field in the named data row. Obtain a source correction rather than a downstream substitute. |
| IMP-009 | Compare the repeated source keys within that file. Preserve all duplicate details and check the export filter or allocation keys. |
| IMP-010 | Confirm the earlier accepted-content reference. Nothing is added. Duplicate detection takes precedence over the older-file check. |
| IMP-011 | Compare accepted source times within the required scope: E01/E06 by kind, E02 by finance period, E03–E05 by as-of date. Do not replace newer data with older different content. |
| IMP-012 | Compare E07 data class and scope with the connected data file. Check the intended file before retrying; never relabel MODEL as LIVE. |
| IMP-013 | Check archive path, availability and creation rights. Confirm no data was imported before retrying after repair. |
| IMP-014 | Confirm the accepted run and raw archive first. Resolve Inbox removal under the approved rights without adding data again. |
| REP-001 | Compare the required period sources with accepted imports. Supply the missing source and prepare again; a closing note cannot replace it. |
| REP-002 | Compare cutoff metadata for the selected files. Correct the selection or obtain the proper as-of export. |
| REP-003 | Compare the selected finance source, control basis and draft totals. Have Finance resolve the mismatch before release. |
| REP-004 | Inspect the open rejection and its disposition. Accept a matching correction or document a justified closure before retrying release. |
| REP-005 | Check the applicable open P decision. Preserve its not-rated reason in LIVE and return the choice to Finance; once it is recorded, Finance sets it to Approved through **Decisions**. |
| REP-006 | Use a new correction report with replaced report and reason. Preserve the original ID, receipt and values. |
| REP-007 | Check both required release entries. The CFO supplies the name and note through the approved release handoff. |
| DQ-101 | Compare E06 IsApproved and the customer mapping. Finance approves or corrects the code in CargoWise; do not remove its financial activity. |
| DQ-102 | Inspect E02 ShipmentID and FinanceJobID links in the source. Correct the link and re-export the complete period. |
| DQ-103 | Compare first-observation source time with departure. Preserve history and coverage; operations improves timely ETA entry. |
| DQ-104 | Check the lane map for the supplied origin, destination and mode. The controller adds the approved mapping through **Trade lanes** on **Settings**. |
| DQ-105 | Check the source arrival milestone and actual movement. Missing ATA is not enough to diagnose a physical delay. |
| BX-201 | Reconcile the house profit to approved financial lines. A valid loss remains a business result rather than an import correction. |
| BX-202 | Check the credit sign and period. Keep the approved financial treatment; the count alone requires no technical repair. |
| BX-203 | Check the reporting-customer grouping, recognized amounts and released watch level. The commercial owner reviews the business response. |
| BX-204 | Check positive open amounts, due dates and the overdue rule. The receivables role follows up; no invented payment date clears the exception. |


Distinguish rollback from cleanup. IMP-013 means the archive prerequisite failed and nothing was imported. IMP-014 means import succeeded but Inbox removal failed. Check the accepted run before moving or restaging that file. A duplicate retry should not become a second contribution to the report.

For report codes, verify the exact selected source set and open-error disposition. Closing an obsolete rejection needs a justified note; it cannot supply a missing source or resolve a financial control difference. Keep REP-005 decision reasons distinct from technical blockers. A valid business exception remains in the report while its owner investigates the commercial response.

## F2. Problems without a code

### Access does not open or setup does not run

Confirm the file is the intended local `CargoVault_App.accdb`. Confirm its folder is in **Trusted Locations** through **File > Options > Trust Center**. Check the installed Access and Excel requirements with IT. Reopen the local app and retain the exact error if it persists.

If setup did not finish, compare the imported modules with `06_CargoVault` and run **Debug > Compile**; retain the module and line where it stops. Return a missing or failed module import to the builder before running `SetupCargoVault` again. Keep the failed build evidence. Do not broaden trust to the shared Inbox as a shortcut, and do not create another data file just because the local app has not connected.

### Unrecognized database format

Record which file produces the message and its full path. Confirm that it is the intended Access app or data file and that the copy or restore completed. Close users before any repair investigation. Preserve the affected file and have IT compare it with the retained application or backup.

Use an isolated recovery location to test a known backup. Do not overwrite the only affected copy while investigating. After recovery, compare report and archive evidence as in ARC-03. An application that opens a different, empty database has not recovered the missing reporting history.

### Power Query cannot find the data file or access is denied

Read **CargoVault data file path** on Excel **Settings**. Compare the full path with the intended file and the app's documented connection. Have IT check availability and rights under the account performing the refresh. A path that works for another user may not establish that this account can use it.

Check every query against `PowerQuery_Setup.md`. Confirm that the supplied queries read the configured cell and load to the prescribed sheets. Wait for completion after **Data > Refresh All**. If a query fails, withhold the workbook from reporting use until the full refresh succeeds; part of the workbook may still contain earlier data. Do not repair a connection failure by editing a displayed amount.

### A STOP banner appears

For **STOP: MIXED DATA**, establish which data file and load results are present. Stop use of the figures. Confirm the class of the intended file and restore a coherent connection and complete refresh. Keep MODEL and LIVE separate rather than relabeling a banner.

For **STOP: REPORT ID DOES NOT MATCH**, compare the receipt, **Expected report ID** and **Report shown**. Select the intended released report and its receipt ID. If they already agree, retain the mismatch evidence and investigate the load result with IT. Do not enter whichever ID makes the warning disappear without checking which report the meeting needs.

### The Claude upload or project step fails

Check the approved Team or Enterprise account and project permissions with the CEO's office and IT. Confirm that the nine CSV files were extracted, checked and selected. A ZIP or source workbook is not the permitted upload. Retain the exact error and affected file rather than assuming the financial export itself is wrong.

Read all manifest rows, including repeated suppression notices. Check data-row counts without headers and preserve Display columns. If Claude stops for a real inconsistency, return to the controller for a corrected released Pack. Keep a test Pack in its isolated exercise context. Do not switch to an unapproved account or add raw records to make the drafting step proceed.

### Central Time changes during the MODEL sequence

Use America/Chicago as the reporting zone and preserve source UTC timestamps. Nov. 1, 2026, lies in the MODEL period and is the clock-change date. Keep cutoff dates separate from the timestamp when a file was delivered. Do not apply one fixed UTC offset to the whole sequence.

Check the month-end source stamped `2026-11-01T05:30:00Z` against its prescribed Central Time delivery and Oct. 31 cutoff. Check the daily shipment source stamped `2026-11-05T12:00:00Z` against its prescribed working-day delivery. Both timestamps are supplied in the expected sequence. Do not rename files or shift their source dates to make their UTC clock portions match.

The first ETA comes from the source observation, not the local import clock. Report preparation compares source times when it picks the E01 for the chosen E02. Keep these fields intact when investigating an apparent time difference. Record an unexpected result with SEQ-03 or the affected report test; do not create an undocumented alternate time rule.

### The archive or file-server path is unavailable

Have IT verify the configured location, account rights and backup state. Retain the failed operation and whether acceptance had already occurred. If archive creation failed before import, resolve it and retry the complete file. If a released report's archive copy failed, keep the released report and repeat the archive action after the path is restored.

Check the written output before declaring the handoff complete. A folder that exists but lacks its CSV copies, manifest or rebuild note does not meet ARC-01. Keep the operating failure visible until the expected evidence is present and readable.

# Appendix. Checklists

## Installation

- [ ] Confirm Windows, matching Access and Excel bitness, and the approved Claude plan.
- [ ] Approve the SMB paths and role rights.
- [ ] Prove the required Modify right in Data.
- [ ] Build the local app: import the seven modules, compile and run `SetupCargoVault`.
- [ ] Save paths and create the empty MODEL data file.
- [ ] Connect the further PC to the same data file.
- [ ] Configure every supplied query and its load sheet.
- [ ] Disable background refresh and check sheet protection.
- [ ] Install the standing Claude instructions and retain the prompt library.
- [ ] Record INS-01 through INS-05 with evidence, and INS-06 if any user works with non-US regional settings.

## MODEL rehearsal

- [ ] Import Step 1 and release RPT-202608-01 before staging Step 2.
- [ ] Import Step 2 and release RPT-202609-01 before staging Step 3.
- [ ] Import Step 3 and prove September remains unchanged after the re-export.
- [ ] Compare every KPI, status, reason and arrival coverage.
- [ ] Compare yield by report and cohort, including early notes.
- [ ] Test refresh, banners, report selection and the one-page CEO Page.
- [ ] Compare all reference Packs and inspect permitted content.
- [ ] Run the Claude exercises and retain the checks.
- [ ] Write the archive copy and demonstrate restore.
- [ ] Run T01 through T12 and close intentional open errors with notes.
- [ ] Test the correction path after preserving the reference evidence.
- [ ] Complete the rights tests and preserve failed attempts and retests.

## LIVE start

- [ ] Record P01 through P12 and approve P10 and P11.
- [ ] Accept the completed pre-commissioning MODEL and installation evidence.
- [ ] Approve separate empty LIVE locations and actual rights.
- [ ] Create the LIVE file with the owner and required confirmations.
- [ ] Verify emptiness and preserve the MODEL training file.
- [ ] Prove MODEL input is rejected with IMP-012.
- [ ] Refresh the LIVE connection and verify LIVE DATA without MODEL residue.
- [ ] Complete LIV-01 through LIV-03 before operational use.
- [ ] Obtain the CFO and pilot-owner acceptance of all mandatory tests.
- [ ] Record the actual operating, backup, release and letter handoffs.

---

An independent work product of Gandolfi Insight. It is not a Kinward Freight document and carries no Kinward Freight logo.

All figures in this package are MODEL data for a fictional forwarder (company code USMODEL). They show how the system works, not anyone's results.

CargoWise One is a trademark of WiseTech Global. Microsoft, Access and Excel are trademarks of Microsoft Corporation. Claude is a trademark of Anthropic.
