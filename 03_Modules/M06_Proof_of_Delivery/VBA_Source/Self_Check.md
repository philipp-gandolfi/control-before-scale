# Contract self-check, Bauvorgabe 1.1

These locations show implementation coverage. They do not claim a completed Excel compiler or host test.

| Contract | Code location | Implementation |
|---|---|---|
| Six modules, Option Explicit and headers | All six .bas files | Import attribute first, explicit declarations, purpose/version/dependency comments. |
| Five Public Subs without arguments | modImport, modSnapshot, modReport, modInstall | All five named entry points retain their signatures. |
| POD_Version returns 1.0 | modUtil.POD_Version | Retained as required by section 13. |
| Two workbook events; nothing on open | ThisWorkbook.txt | Selection and change events call modLog. No open handler. |
| Exact workbook sheets | modUtil constants and WS | Uses ThisWorkbook; only the chosen manifest has a separate Workbook reference. |
| Row 4 headers, row 5 data | HEADER_ROW, FIRST_ROW, Headers | Target data layout stays fixed. Source manifest follows its row 1/2 contract. |
| No Select or Activate | All modules | Explicit object references. |
| Array reads and writes | Matrix, WriteLiteral, staged arrays | Includes one-cell data writes. Text remains literal. |
| No worksheet row insertion or deletion | All data paths | Writes or clears existing cell values only. |
| Header-based columns | Headers, HeaderCol | No fixed worksheet column letters. Source positions follow the defined manifest order. |
| Named capacities | TableArea, CheckTable, named snapshot columns | Includes Imp_Severity for Import_Report. |
| Password-free protection | BeginWork, EndWork | Captures and restores all existing protection options and selection mode. |
| Restore EnableEvents | BeginWork, EndWork and action cleanup | Restores the prior Boolean on success, cancel and error. |
| Restore ScreenUpdating | Same cleanup | Restores its prior value. |
| Restore Calculation | Same cleanup | Restores the previous calculation mode. |
| Restore StatusBar | Same cleanup | Restores the previous String or Boolean. |
| Restore automation security and logging flag | Same cleanup | Source macros are disabled; previous security and busy flag return afterward. |
| Central runtime Error audit and message | HandleError, WriteLog | English error message; Error audit where space permits. Full-table stops make no additional write. |
| Validation rejection is separate | WriteValidationReport, main error gate | Only Import_Report changes. A failed report write is not described as a completed validation report. |
| Late binding only | Dict, ResolveFolder, WriteUTF8, TryOutlook | Scripting.Dictionary, FSO, WScript.Shell, ADODB.Stream and Outlook. No added reference. |
| No Declare, UserForms, ActiveX or RegExp | All modules | Shape buttons; Like patterns for IDs. |
| URL or empty output base | ResolveFolder | Documents\Proof of Delivery\Reports or Backups with a notice. |
| Windows Documents fallback | ResolveFolder | WScript.Shell first, then USERPROFILE\Documents. |
| Create missing folders | MakeFolderTree | Recursively creates local directories. |
| Cache up to 200 selected cells | CacheSelection, Remember | Tracks all nine specified input sheets. |
| Edit per changed cell | LogChange | Uses known old values; skips known equal values. |
| Bulk above 200 cells | LogChange | One row with address and cell count. |
| Unknown old value | LogChange | [not captured] and an explanatory note. |
| Audit actor | AuditUser, LogEntry | Login from USERNAME; Generic uses Workbook editor. Missing/invalid setting means Login. |
| ISO date audit | DateField, AuditText, LogEntry | All section 6 date columns plus ReportDate and ProgramStart. Dates remain numeric in input tables. |
| Efficient audit append | LogWriteArea, AppendLogRows | Reads only Log_Timestamp; all package callers pass the reserved destination. |
| No self-logging | gLogBusy, BeginWork, EndWork | Explicit action audits only during macro writes. |
| Snapshot month-end | POD_TakeSnapshot, stamp | Derived from ReportDate in the workbook's date system. |
| Every nonblank Calc_Items ID | Snapshot source loop | Includes DECISION and MEASURE records. Rejects duplicate IDs and Excel errors. |
| Append a new snapshot date | Snapshot append branch | Writes and captures only new rows after the last occupied key. |
| Confirm snapshot replacement | Snapshot replacement branch | Default No; replaces that month and retains other months. Only this branch rewrites the full table. |
| LastSnapshot is the youngest date | updateLast guard | A new or replaced older date leaves LastSnapshot untouched. A latest date refreshes the full LastSnapshot range. |
| Snapshot audit | entries in POD_TakeSnapshot | Snapshot action with counts and LastSnapshot outcome. |
| Snapshot transaction | CaptureArea, RestoreAreas | Captures only ranges that the selected branch writes, plus its log destination. |
| PDF file and ReportDate | POD_MonthlyReport | POD_Cockpit_yyyy-mm-dd.pdf from Cockpit. |
| Keep page setup | POD_MonthlyReport | No PageSetup access. Letter landscape is configured in the core workbook. |
| UTF-8 brief and name | WriteUTF8, POD_MonthlyReport | POD_Brief_Input_yyyy-mm-dd.txt; UTF-8 with BOM. |
| All single-cell ck_ names | BuildBrief | Enumerates actual Cockpit names; exports name/tab/value; excludes ck_ButtonArea. |
| ck_TopLate | BuildBrief | Requires five rows and four columns; exports every row in the defined order. |
| Draft subject, attachments and recipients | TryOutlook | English Month yyyy subject; two attachments; To/CC/BCC empty; Display only. No Send. |
| No classic Outlook | TryOutlook, OpenOutputFolder | Both files remain ready; folder-opening attempt and path message. |
| Report file transaction | POD_MonthlyReport | Creates temporary files first; restores previous files after a failed replacement where possible. |
| Report audit | POD_MonthlyReport | One Report entry after both outputs exist. |
| Full table behavior | CapacityFail, preflight helpers | Stops before the operation's data writes. Does not discard old records or create a truncated report. |
| Manual archive only | No archive macro | T2 documents 24-month Log and 36-month snapshot retention. |
| Exact buttons and placement | ChangeButtons | Three exact btnPOD_ names in ck_ButtonArea, navy fill and white text. |
| Repeated install and narrow uninstall | ChangeButtons | Reuses exact names; removes only Cockpit shapes with btnPOD_ prefix. |
| I1: validate first | LoadPlan, validation helpers, error gate | Reads and plans before writing. Rejection changes only the complete fixed Import_Report range. |
| I2: warnings and default-No confirmation | WarningPreview, main prompt | Warnings do not block; cancel preserves even the old Import_Report. |
| I3: backup after confirmation | SaveImportBackup, commit sequence | Capacity checks precede SaveCopyAs. Copy precedes input, report and log writes. |
| Backup seconds and collisions | SaveImportBackup | ProofOfDelivery_yyyy-mm-dd_hhnnss.xlsm. Existing file blocks. |
| I4: Papers and AddedOn | BuildPlan | Metadata updates; AddedOn only for new PaperID. |
| I5: update existing fields | BuildPlan, field loop | Fields 2 through 23; exact stable ID and row remain. |
| I5: preserve POD/Proven evidence facts | ProtectedField, refreshed Calc_Items | Protects the five fields; each differing skipped field gets a Warning. |
| I5: import markers | BuildPlan | InCurrentEdition Yes and today's ImportedOn. |
| I6: new Catalog ID | FreeIndex, BuildPlan | First empty Catalog row; no sort. |
| I6: absent Execution ID | mRepairIDs, BuildPlan, mNewExe | Adds an ID-only row for new or existing Catalog IDs with no Execution row. Warns for an existing missing row and checks capacity. |
| I7: omitted IDs | BuildPlan, final Catalog loop | InCurrentEdition No; IDs stay in place. |
| I8: field audit except ImportedOn | PlanField, BuildPlan | Old/new values for changes; direct ImportedOn refresh without a field audit. |
| I8: change counts and summary | BuildPlan, ImportSummary | Existing changed counts use fields 2 through 23 and InCurrentEdition only; five summary counts and one Import summary audit. |
| I9: Execution ownership | Commit over mNewExe | Writes only ID cells for newly allocated Execution rows. Never rewrites an existing execution record. |
| I10: row order | BuildPlan and direct writes | No Catalog sort or row movement. |
| I11: added validation | ValidateRecord | DECISION parent Error, negative TargetDelta Error, MEASURE AfterVol6 Yes Warning. |
| I12: post-confirmation failure | Failed path and RestoreAreas | Rolls back captured values; Error audit where possible; names the backup or states that no backup was created. |
| Diagnostic source prefix | AddIssue and target checks | Manifest fields refer to source rows; Catalog/Execution/Calc_Items fields refer to workbook rows. Paper metadata is qualified; aggregate findings have no Row. |
| Types, lists, IDs and references | CheckTable, IndexTable, validation helpers | Required values, true numeric dates, numeric fields, integer offsets, duplicate keys, stable ID patterns, parents, paper/edition agreement and KPIs. |
| 1900/1904 conversion | ConvertDate, ExcelSerial, SerialDate | Calendar dates survive import; rejects the fictitious Excel leap-day serial. |

## Verification status

81 static structural and contract checks passed. They check source structure and required implementation paths. They do not run Excel or prove every object-model call succeeds. The seven delivered code files match the document blocks. ZIP CRCs and each SHA-256 entry are checked separately during packaging.

The Excel 2016 compile and host checks H01 through H23 remain open. No completed core workbook was available for integration. No runtime pass is claimed.

## Revision checks for the Excel host

| Finding | Exercise | Expected result | Status |
|---|---|---|---|
| F01 | Exceed Imp_Severity capacity, then run a small rejected import. | Oversize makes no write. Small report replaces the whole fixed area and clears unused rows. | Not run |
| F02 | Import twice in different seconds, then force an identical backup name. | Distinct names normally; an actual collision blocks without overwrite. | Not run |
| F03 | Use Login, Generic, a missing name and an invalid value. | USERNAME, Workbook editor, USERNAME and USERNAME respectively. | Not run |
| F04 | Create a recent snapshot, then create or replace an older month. | LastSnapshot retains the recent month. Replacing the latest refreshes it. | Not run |
| F05 | Trace writes for a new month, then replace that month. | Append captures and writes only added rows; replacement may rewrite the whole history. | Not run |
| F06 | Trace range reads and writes on one edit. | One scan of Log_Timestamp; the same destination is used for capture and append. | Not run |
| F07 | Select a cell, press F2 and Enter without changing it. | No Edit row and no audit write. A changed value still logs. | Not run |
| F08 | Edit and import all date fields under both date systems. | ISO yyyy-mm-dd in audit old/new cells; original numeric values in input cells. | Not run |
| F09 | Remove an existing Catalog ID's Execution row on a copy. | Warning and ID-only repair after confirmation; capacity failure blocks beforehand. | Not run |
| F10 | Reimport unchanged payload on a later day. | ImportedOn updates; existing record stays unchanged in counts; no ImportedOn audit row. | Not run |
| F11 | Supply each of the three added cases. | Two Errors block; AfterVol6 warning alone permits confirmation. | Not run |
| F12 | Export with the configured core page setup. | PDF follows the existing print setup; macro changes no page property. | Not run |
| F13 | Trigger a source error and a target duplicate. | Field prefix makes the Row's source clear. | Not run |
| F14 | Block WScript.Shell while USERPROFILE is available. | Documents fallback works and the output-location notice appears. | Not run |

## Annahmen

- MODEL: Excel 2016 für Windows ist die Zielumgebung; POD_Version bleibt vertragsgemäss 1.0, die Lieferfassung heisst v2.
- MODEL: Die ID-only-Reparatur nach I6 betrifft alle beim Vorabcheck gefundenen Catalog-IDs ohne Execution-Zeile, auch ausserhalb des gerade importierten Papiers. Vorhandene Execution-Daten bleiben unangetastet.
- MODEL: Ein Snapshot ohne Calc_Items-IDs bricht ohne Snapshot-Schreibzugriff ab. Ein leerer Lauf soll den jüngsten vorhandenen Stand nicht entwerten.
- MODEL: LastSnapshot ist vor einem Lauf konsistent mit dem jüngsten vorhandenen Snapshot. Ein älterer Lauf lässt es, wie verlangt, unverändert.
- MODEL: Nach manueller Archivierung werden verbleibende Zeilen bei Bedarf als vollständige Wertzeilen nach oben verdichtet; Excel-Zeilen werden dabei nicht gelöscht. So entsteht freier Platz am Tabellenende für die vorgeschriebenen Anhängeoperationen.

## Offene Punkte

- Kompilierung und Laufzeit in Excel 2016, einschliesslich H01 bis H23 und der Revisionsfälle oben.
- Den Letter-quer-Druckbereich im Kern prüfen; VBA verändert ihn nicht mehr.
- Ein Ausfall von Berechtigungen oder Betriebssystem kann auch Rücknahme und Zustandswiederherstellung verhindern. Die Meldung weist dann auf den verbliebenen Fehler und beim Import auf die Sicherung hin.
- Die Verdichtung nach manueller Archivierung ist als MODEL-Arbeitsschritt beschrieben, weil blosses Leeren früher Zeilen bei einer vollen Append-Tabelle keinen freien Platz am Ende erzeugt.
- F15 wird im Guide von T2 umgesetzt und ist auch für das spätere Handout T3 verbindlich.
