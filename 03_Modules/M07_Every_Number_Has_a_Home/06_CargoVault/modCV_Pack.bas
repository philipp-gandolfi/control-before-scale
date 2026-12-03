Attribute VB_Name = "modCV_Pack"
Option Compare Database
Option Explicit

' CargoVault - Export Claude Pack: the nine files of a released report, with Display columns and
' the small-group rule (a customer or lane row needs at least five houses). Never IDs, names or free text.

Public Function CV_ExportClaudePack(ByVal rid As String) As String
    Dim r As DAO.Recordset, folder As String, notes As Collection, minH As Long, i As Long, man As String, f As Variant
    If Nz(DLookup("Status", "tblReport", "ReportID='" & Q(rid) & "'"), "") <> "Released" Then
        MsgBox "Only a released report can be exported. A draft never leaves CargoVault.", vbExclamation, "Export Claude Pack"
        Exit Function
    End If
    minH = CLng(CV_Get("SmallGroupMin", "5"))
    folder = CV_Path("Output") & "ClaudePack\" & rid & "\"
    CV_EnsureFolder folder
    Set notes = New Collection
    Set r = CurrentDb.OpenRecordset("SELECT * FROM tblReport WHERE ReportID='" & Q(rid) & "'", dbOpenSnapshot)

    CV_WriteUtf8 folder & "01_KPI_Summary.csv", KpiFile(rid)
    CV_WriteUtf8 folder & "02_Trend.csv", TrendFile(r!PeriodYM, rid)
    CV_WriteUtf8 folder & "03_Branch_Summary.csv", BranchFile(rid)
    CV_WriteUtf8 folder & "04_Trade_Lane_Summary.csv", LaneFile(rid, minH, notes)
    CV_WriteUtf8 folder & "05_Customer_Summary.csv", CustomerFile(rid, minH, notes)
    CV_WriteUtf8 folder & "06_AR_Unbilled_Summary.csv", ArFile(rid)
    CV_WriteUtf8 folder & "07_Quality_Summary.csv", QualityFile(rid)
    CV_WriteUtf8 folder & "08_Definitions_and_Targets.csv", DefinitionsFile(rid)

    man = CV_CsvLine("Item", "Value") & CV_CsvLine("ReportID", rid) & CV_CsvLine("DataClass", r!DataClass) & _
          CV_CsvLine("PeriodYM", r!PeriodYM) & CV_CsvLine("CutoffLocalDate", CV_DateText(r!CutoffLocalDate)) & _
          CV_CsvLine("ReleasedAtLocal", Format$(r!ReleasedAt, "yyyy\-mm\-dd hh\:nn") & " CT") & CV_CsvLine("ReleasedByRole", "CFO") & _
          CV_CsvLine("DefinitionSet", Nz(r!DefinitionSet, "")) & CV_CsvLine("TargetSet", Nz(r!TargetSet, "")) & _
          CV_CsvLine("Sources", SourceNames(r))
    For Each f In Array("01_KPI_Summary.csv", "02_Trend.csv", "03_Branch_Summary.csv", "04_Trade_Lane_Summary.csv", _
                        "05_Customer_Summary.csv", "06_AR_Unbilled_Summary.csv", "07_Quality_Summary.csv", "08_Definitions_and_Targets.csv")
        man = man & CV_CsvLine("File " & f, DataRows(folder & f) & " rows")
    Next f
    For i = 1 To notes.Count
        man = man & CV_CsvLine("Suppression", notes(i))
    Next i
    r.Close
    CV_WriteUtf8 folder & "00_Pack_Manifest.csv", man
    MsgBox "Claude Pack written to:" & vbCrLf & folder & vbCrLf & vbCrLf & _
           IIf(notes.Count = 0, "No rows were merged or suppressed.", "Merged or suppressed:" & vbCrLf & JoinNotes(notes)), _
           vbInformation, "Export Claude Pack"
    CV_ExportClaudePack = folder
End Function

Private Function JoinNotes(ByVal notes As Collection) As String
    Dim i As Long
    For i = 1 To notes.Count: JoinNotes = JoinNotes & "- " & notes(i) & vbCrLf: Next i
End Function

Private Function DataRows(ByVal path As String) As Long
    Dim t As String
    t = CV_ReadText(path)
    DataRows = (Len(t) - Len(Replace(t, vbLf, ""))) - 1
End Function

Private Function Plural(ByVal n As Long, ByVal word As String) As String
    Plural = n & " " & word & IIf(n <> 1, "s", "")
End Function

' ---------------------------------------------------------------- the nine files
Private Function RawOf(ByVal unit As String, ByVal v As Variant) As String
    Select Case unit
    Case "usd": RawOf = CV_Raw(v, 2)
    Case "pct": RawOf = CV_Raw(v, 6)
    Case Else: RawOf = CV_Raw(v, 0, True)
    End Select
End Function

Private Function KpiFile(ByVal rid As String) As String
    Dim rs As DAO.Recordset, s As String, isPct As Boolean, numUsd As Boolean
    s = CV_CsvLine("KPI_ID", "Label", "Unit", "Value", "DisplayValue", "PriorValue", "DisplayPriorValue", "Change", "ChangeUnit", _
                   "DisplayChange", "Target", "WatchLevel", "Better", "Status", "StatusReason", "Numerator", "Denominator", "Coverage", _
                   "Basis", "DisplayNumerator", "DisplayDenominator", "DisplayCoverage")
    Set rs = CurrentDb.OpenRecordset("SELECT * FROM tblRptKPI WHERE ReportID='" & Q(rid) & "' ORDER BY SortOrder", dbOpenSnapshot)
    Do While Not rs.EOF
        isPct = (rs!Unit = "pct")
        numUsd = (rs!KPI_ID = "KPI09")
        s = s & CV_CsvLine(rs!KPI_ID, rs!Label, rs!Unit, RawOf(rs!Unit, rs!KValue), rs!DisplayValue, RawOf(rs!Unit, rs!PriorValue), _
            Nz(rs!DisplayPriorValue, ""), CV_Raw(rs!ChangeValue, 1), Nz(rs!ChangeUnit, ""), Nz(rs!DisplayChange, ""), _
            IIf(isPct, CV_Raw(rs!Target, 6), CV_Raw(rs!Target, 0, True)), IIf(isPct, CV_Raw(rs!WatchLevel, 6), CV_Raw(rs!WatchLevel, 0, True)), _
            rs!Better, rs!Status, Nz(rs!StatusReason, ""), IIf(numUsd, CV_Raw(rs!Numerator, 2), CV_Raw(rs!Numerator, 0, True)), _
            IIf(numUsd, CV_Raw(rs!Denominator, 2), CV_Raw(rs!Denominator, 0, True)), CV_Raw(rs!Coverage, 4), rs!Basis, _
            Nz(rs!DisplayNumerator, ""), Nz(rs!DisplayDenominator, ""), Nz(rs!DisplayCoverage, ""))
        rs.MoveNext
    Loop
    rs.Close
    KpiFile = s
End Function

Private Function TrendFile(ByVal period As String, ByVal rid As String) As String
    ' Released history: the latest released report of every month up to this one.
    Dim rs As DAO.Recordset, s As String
    s = CV_CsvLine("PeriodYM", "ReportID", "KPI_ID", "Label", "Value", "DisplayValue", "Status")
    Set rs = CurrentDb.OpenRecordset("SELECT r.PeriodYM, t.ReportID, t.KPI_ID, t.Label, t.Unit, t.KValue, t.DisplayValue, t.Status " & _
        "FROM tblRptKPI AS t INNER JOIN tblReport AS r ON t.ReportID = r.ReportID WHERE r.Status='Released' AND r.PeriodYM<='" & period & _
        "' AND (r.ReportID='" & Q(rid) & "' OR (r.PeriodYM<'" & period & "' AND r.Seq=(SELECT Max(r2.Seq) FROM tblReport AS r2 " & _
        "WHERE r2.PeriodYM=r.PeriodYM AND r2.Status='Released'))) ORDER BY r.PeriodYM, t.SortOrder", dbOpenSnapshot)
    Do While Not rs.EOF
        s = s & CV_CsvLine(rs!PeriodYM, rs!ReportID, rs!KPI_ID, rs!Label, RawOf(rs!Unit, rs!KValue), rs!DisplayValue, rs!Status)
        rs.MoveNext
    Loop
    rs.Close
    TrendFile = s
End Function

Private Function BranchFile(ByVal rid As String) As String
    Dim rs As DAO.Recordset, s As String
    s = CV_CsvLine("BranchCode", "DepartedShipments", "Revenue", "GrossProfit", "GrossMarginPct", "ArrivalsMeasured", "ArrivalsOnTime", _
                   "JobsDue", "JobsClosedLate", "UnbilledRevenue", "DisplayRevenue", "DisplayGrossProfit", "DisplayGrossMarginPct", "DisplayUnbilledRevenue")
    Set rs = CurrentDb.OpenRecordset("SELECT * FROM tblRptBranch WHERE ReportID='" & Q(rid) & "' ORDER BY BranchCode", dbOpenSnapshot)
    Do While Not rs.EOF
        s = s & CV_CsvLine(rs!BranchCode, CV_Raw(rs!DepartedShipments, 0, True), CV_Raw(rs!Revenue, 2), CV_Raw(rs!GrossProfit, 2), _
            CV_Raw(rs!GrossMarginPct, 1), CV_Raw(rs!ArrivalsMeasured, 0, True), CV_Raw(rs!ArrivalsOnTime, 0, True), _
            CV_Raw(rs!JobsDue, 0, True), CV_Raw(rs!JobsClosedLate, 0, True), CV_Raw(rs!UnbilledRevenue, 2), _
            CV_Usd(rs!Revenue), CV_Usd(rs!GrossProfit), CV_PctValue(rs!GrossMarginPct), CV_Usd(rs!UnbilledRevenue))
        rs.MoveNext
    Loop
    rs.Close
    BranchFile = s
End Function

Private Function LaneLine(ByVal lane As String, ByVal md As String, ByVal h As Long, ByVal rev As Double, ByVal gp As Double, _
                          ByVal mea As Long, ByVal met As Long) As String
    Dim m As Variant
    If rev <> 0 Then m = CV_RoundHalfUp(gp / rev * 100, 1) Else m = Null
    LaneLine = CV_CsvLine(lane, md, CV_Raw(h, 0, True), CV_Raw(rev, 2), CV_Raw(gp, 2), CV_Raw(m, 1), CV_Raw(mea, 0, True), _
                          CV_Raw(met, 0, True), CV_Usd(rev), CV_Usd(gp), CV_PctValue(m))
End Function

Private Function LaneFile(ByVal rid As String, ByVal minH As Long, ByVal notes As Collection) As String
    Dim rs As DAO.Recordset, s As String, n As Long, h As Long, rev As Double, gp As Double, mea As Long, met As Long
    s = CV_CsvLine("TradeLane", "Mode", "HousesWithRevenue", "Revenue", "GrossProfit", "GrossMarginPct", "ArrivalsMeasured", _
                   "ArrivalsOnTime", "DisplayRevenue", "DisplayGrossProfit", "DisplayGrossMarginPct")
    Set rs = CurrentDb.OpenRecordset("SELECT * FROM tblRptLane WHERE ReportID='" & Q(rid) & "' ORDER BY SortOrder", dbOpenSnapshot)
    Do While Not rs.EOF
        If rs!HousesWithRevenue < minH And rs!ArrivalsMeasured < minH Then
            n = n + 1: h = h + rs!HousesWithRevenue: rev = rev + rs!Revenue: gp = gp + rs!GrossProfit
            mea = mea + rs!ArrivalsMeasured: met = met + rs!ArrivalsOnTime
        Else
            s = s & LaneLine(rs!TradeLane, rs!Mode, rs!HousesWithRevenue, rs!Revenue, rs!GrossProfit, rs!ArrivalsMeasured, rs!ArrivalsOnTime)
        End If
        rs.MoveNext
    Loop
    rs.Close
    If n > 0 Then
        If h >= minH Or mea >= minH Then
            s = s & LaneLine("Other lanes", "mixed", h, rev, gp, mea, met)
            notes.Add "04_Trade_Lane_Summary.csv: " & Plural(n, "small lane") & " merged into 'Other lanes'"
        Else
            notes.Add "04_Trade_Lane_Summary.csv: " & Plural(n, "small lane") & " suppressed"
        End If
    End If
    LaneFile = s
End Function

Private Function CustomerLine(ByVal grp As String, ByVal h As Long, ByVal rev As Double, ByVal gp As Double, ByVal posAr As Double, _
                              ByVal over As Double) As String
    Dim m As Variant
    If rev <> 0 Then m = CV_RoundHalfUp(gp / rev * 100, 1) Else m = Null
    CustomerLine = CV_CsvLine(grp, CV_Raw(h, 0, True), CV_Raw(rev, 2), CV_Raw(gp, 2), CV_Raw(m, 1), CV_Raw(posAr, 2), CV_Raw(over, 2), _
                              CV_Usd(rev), CV_Usd(gp), CV_PctValue(m), CV_Usd(posAr), CV_Usd(over))
End Function

Private Function CustomerFile(ByVal rid As String, ByVal minH As Long, ByVal notes As Collection) As String
    Dim rs As DAO.Recordset, s As String, n As Long, h As Long, rev As Double, gp As Double, p As Double, o As Double
    s = CV_CsvLine("ReportingCustomer", "Houses", "Revenue", "GrossProfit", "GrossMarginPct", "PositiveOpenAR", "ARMoreThan30DaysPastDue", _
                   "DisplayRevenue", "DisplayGrossProfit", "DisplayGrossMarginPct", "DisplayPositiveOpenAR", "DisplayARMoreThan30DaysPastDue")
    Set rs = CurrentDb.OpenRecordset("SELECT * FROM tblRptCustomer WHERE ReportID='" & Q(rid) & "' ORDER BY SortOrder", dbOpenSnapshot)
    Do While Not rs.EOF
        If rs!Houses < minH Then
            n = n + 1: h = h + rs!Houses: rev = rev + rs!Revenue: gp = gp + rs!GrossProfit
            p = p + rs!PositiveOpenAR: o = o + rs!ARMoreThan30DaysPastDue
        Else
            s = s & CustomerLine(rs!ReportingCustomer, rs!Houses, rs!Revenue, rs!GrossProfit, rs!PositiveOpenAR, rs!ARMoreThan30DaysPastDue)
        End If
        rs.MoveNext
    Loop
    rs.Close
    If n > 0 Then
        If h >= minH Then
            s = s & CustomerLine("OTHER", h, rev, gp, p, o)
            notes.Add "05_Customer_Summary.csv: " & Plural(n, "customer") & " with fewer than " & minH & " houses merged into 'OTHER'"
        Else
            notes.Add "05_Customer_Summary.csv: " & Plural(n, "small customer") & " suppressed"
        End If
    End If
    CustomerFile = s
End Function

Private Function ArFile(ByVal rid As String) As String
    Dim rs As DAO.Recordset, s As String
    s = CV_CsvLine("Section", "Item", "AmountUSD", "Items", "DisplayAmountUSD")
    Set rs = CurrentDb.OpenRecordset("SELECT * FROM tblRptAR WHERE ReportID='" & Q(rid) & "' ORDER BY SortOrder", dbOpenSnapshot)
    Do While Not rs.EOF
        s = s & CV_CsvLine(rs!Section, rs!Item, CV_Raw(rs!AmountUSD, 2), CV_Raw(rs!Items, 0, True), CV_Usd(rs!AmountUSD))
        rs.MoveNext
    Loop
    rs.Close
    ArFile = s
End Function

Private Function QualityFile(ByVal rid As String) As String
    Dim rs As DAO.Recordset, s As String
    s = CV_CsvLine("Code", "Count", "Message")
    Set rs = CurrentDb.OpenRecordset("SELECT * FROM tblRptQuality WHERE ReportID='" & Q(rid) & "' ORDER BY SortOrder", dbOpenSnapshot)
    Do While Not rs.EOF
        s = s & CV_CsvLine(rs!Code, CV_Raw(rs!Cnt, 0, True), rs!Message)
        rs.MoveNext
    Loop
    rs.Close
    QualityFile = s
End Function

Private Function DefinitionsFile(ByVal rid As String) As String
    Dim rs As DAO.Recordset, s As String, eff As String, isPct As Boolean
    eff = CV_Get("DefinitionsEffectiveFrom", "")
    s = CV_CsvLine("KPI_ID", "Label", "FullName", "Definition", "Basis", "Owner", "Better", "Target", "WatchLevel", "EffectiveFrom")
    Set rs = CurrentDb.OpenRecordset("SELECT d.*, k.Target, k.WatchLevel FROM tblDefinition AS d INNER JOIN tblRptKPI AS k " & _
        "ON d.KPI_ID = k.KPI_ID WHERE k.ReportID='" & Q(rid) & "' ORDER BY d.SortOrder", dbOpenSnapshot)
    Do While Not rs.EOF
        isPct = (rs!Unit = "pct")
        s = s & CV_CsvLine(rs!KPI_ID, rs!Label, rs!FullName, rs!Definition, rs!Basis, rs!Owner, rs!Better, _
            IIf(isPct, CV_Raw(rs!Target, 6), CV_Raw(rs!Target, 0, True)), IIf(isPct, CV_Raw(rs!WatchLevel, 6), CV_Raw(rs!WatchLevel, 0, True)), eff)
        rs.MoveNext
    Loop
    rs.Close
    DefinitionsFile = s
End Function
