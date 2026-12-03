# T1_VBA_v2

Prepared Nov. 25, 2026, against Bauvorgabe 1.1 and review R_T1_v1. This is a new delivery. Version 1 remains unchanged. The public POD_Version function still returns `1.0`, as the current contract requires.

| Finding | Procedure | Change |
|---|---|---|
| F01 | modImport.ImportReportArea, WriteValidationReport | Uses Imp_Severity capacity, checks room first and replaces the whole fixed report range. A full report stops without writing or claiming a new report exists. |
| F02 | modUtil.SaveImportBackup | Uses yyyy-mm-dd_hhnnss. An existing file still blocks the import. |
| F03 | modUtil.LogEntry, AuditUser | LogUserSource selects the Windows login or Workbook editor. A missing or invalid setting defaults to Login. |
| F04 | modSnapshot.POD_TakeSnapshot | Updates LastSnapshot only when the current month-end is at least the latest existing snapshot date. |
| F05 | modSnapshot.POD_TakeSnapshot | A new month writes and captures only its appended rows. Only replacement reads and rewrites the full history table. |
| F06 | modUtil.LogWriteArea, AppendLogRows; audit callers | Scans only Log_Timestamp. Callers pass the calculated destination through to the write. |
| F07 | modLog.LogChange | Skips a cell when its old value is known and unchanged. An entirely unchanged edit makes no audit write. |
| F08 | modUtil.AuditText, DateField, LogEntry | Writes OldValue and NewValue dates as ISO text for the specified columns and named dates. Import field audits use the same path. |
| F09 | modImport.LoadPlan, BuildPlan | Warns about missing Execution rows, checks capacity and stages an ID-only repair. Other Execution values remain untouched. |
| F10 | modImport.BuildPlan | Refreshes ImportedOn without a field audit. Existing Catalog change counts use only fields 2 through 23 and InCurrentEdition. |
| F11 | modImport.ValidateRecord | Rejects a DECISION parent and negative TargetDelta. Warns about AfterVol6 Yes on a MEASURE. |
| F12 | modReport.POD_MonthlyReport | Exports with the core workbook's page setup. Does not read or change PaperSize or Orientation. |
| F13 | modImport.AddIssue and target checks | Qualifies diagnostic fields by source, including Manifest, Paper, Catalog, Execution and Calc_Items. |
| F14 | modUtil.ResolveFolder | Falls back to USERPROFILE\Documents if WScript.Shell cannot return Documents. |
| F15 | Guide and handout handoff | T2 explains Undo loss and manual archives. T3 must carry the same instructions in its later delivery. |

All three Must findings and all 11 Should findings are implemented. F15 concerns later workbook and handout text. The source still uses the established capture/restore transaction, literal array writes, workbook date-system conversions and temporary report files.
