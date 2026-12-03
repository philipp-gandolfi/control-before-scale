# Host checks H01 through H23

All remain not run. Bauvorgabe 1.1 and the revision checks take precedence over the v1 baseline.

| Check | Action | Expected result | Status |
|---|---|---|---|
| H01 | Import six modules and paste the workbook events. Compile VBAProject in Excel 2016. | No compile error or missing reference. | Not run |
| H02 | Import a valid new paper with a DECISION and a child MEASURE. | Paper and Catalog rows appear; Execution gets only absent IDs; backup predates writes; each changed field has an Import audit row. | Not run |
| H03 | Import duplicate IDs, bad dates, an invalid parent or an unknown KPI. | Only Import_Report changes. Existing Catalog, Papers, Execution and Log values match their initial values. | Not run |
| H04 | Import a warning-only manifest and answer No. | No workbook data changes and no backup is created. | Not run |
| H05 | Import a new edition that omits one existing ID. | Omitted ID remains in its original row with InCurrentEdition No. Execution is unchanged. | Not run |
| H06 | Change each of the five protected fields for a POD MEASURE and a Proven DECISION. | Old protected values remain. Each differing field produces one Warning. | Not run |
| H07 | Reimport an identical manifest on the same day. | No duplicate IDs; unchanged count increases; only the summary audit row is added. | Not run |
| H08 | Exhaust a named target capacity or Log capacity. | Import aborts before backup/commit; existing data stays intact apart from applicable validation diagnostics. | Not run |
| H09 | Make BackupFolder unwritable or force a backup name collision in the same second. | Import aborts without input changes; existing backup is not overwritten. A runtime error may append an Error audit row. | Not run |
| H10 | Induce a write failure during commit on a disposable copy. | Input and report values are rolled back; any rollback failure names the backup. Application state is restored or the failure is reported. | Not run |
| H11 | Import dates from a manifest using the other Excel date system. | Calendar dates remain equal after import. | Not run |
| H12 | Import text starting with =, +, - or @ and numeric-looking text. | Text stays literal; no new formula appears; text values retain their intended type. | Not run |
| H13 | Take two snapshots in one month; confirm the second replacement. | One set of rows remains for the month-end date. Other months stay intact. LastSnapshot matches the replacement only when that date is the latest. | Not run |
| H14 | Decline snapshot replacement or exhaust snapshot capacity. | Snapshot tables and audit history stay unchanged, except a runtime Error audit if applicable. | Not run |
| H15 | Edit one cell twice without changing the selection, then paste exactly 200 changed cells. | Correct cached old values; one Edit row per changed cell. | Not run |
| H16 | Paste 201 cells; edit a cell whose old value was never cached. | One Bulk row for the paste; the other Edit uses [not captured]. | Not run |
| H17 | Run import and snapshot with logging events installed. | Explicit Import/Snapshot audits only; no duplicate Edit audit from macro writes. | Not run |
| H18 | Create the monthly report with classic Outlook. | PDF using the configured Letter landscape setup and valid UTF-8 text; draft has two attachments and no recipients. Nothing is sent. | Not run |
| H19 | Create the report where classic Outlook is absent or blocked. | Both output files remain available; folder-opening attempt and clear path message complete the workflow. | Not run |
| H20 | Regenerate a report, decline replacement, then induce a file replacement failure. | Decline preserves outputs; failure restores the previous pair or reports the folder needing attention. | Not run |
| H21 | Use an online workbook path, blank output settings and a URL output setting. | Documents\Proof of Delivery subfolders are used with a notice. | Not run |
| H22 | Run installer twice, add an unrelated shape, then uninstall. | Three package buttons after installation; unrelated shape remains after uninstall. | Not run |
| H23 | Reopen the workbook with macros disabled. | No automatic macro runs. Core formulas remain available; VBA actions and edit audits do not run. | Not run |

