Attribute VB_Name = "modSnapshot"
Option Explicit
' Purpose: append or replace a month-end snapshot. Version 1.0; delivery v2.
' Dependencies: modUtil and modLog; follows Bauvorgabe 1.1.

Public Sub POD_TakeSnapshot()
    Dim state As Object, copies As Collection, entries As Collection
    Dim source As Variant, history As Variant, nextValues As Variant, lastValues As Variant
    Dim dates As Variant, historyIDs As Variant
    Dim ch As Object, sh As Object, lh As Object, ids As Object
    Dim historyArea As Range, writeArea As Range, lastArea As Range, logArea As Range
    Dim reportDate As Date, stamp As Double, latest As Double
    Dim oldCount As Long, replaceCount As Long, itemCount As Long, lastUsed As Long
    Dim i As Long, j As Long, dest As Long, field As Variant, id As String
    Dim n As Long, d As String, cleanup As String, touched As Boolean
    Dim complete As Boolean, updateLast As Boolean, note As String
    If modLog.gLogBusy Then Exit Sub
    Set copies = New Collection
    Set entries = New Collection
    On Error GoTo Failed
    Set state = BeginWork(Array(SH_SNAPSHOTS, SH_LASTSNAPSHOT, SH_LOG))
    reportDate = SerialDate(SettingValue("ReportDate"))
    stamp = ExcelSerial(DateSerial(Year(reportDate), Month(reportDate) + 1, 0))
    RequireHeaders WS(SH_CALCITEMS), "ID|RecordType|Level|Status|Progress|LateType|DaysLate|ProofValid|ValueProven"
    RequireHeaders WS(SH_SNAPSHOTS), "SnapshotDate|ID|RecordType|Level|Status|Progress|LateType|DaysLate|ProofValid|ValueProven"
    RequireHeaders WS(SH_LASTSNAPSHOT), "ID|SnapshotDate|Status"
    Set ch = Headers(WS(SH_CALCITEMS))
    Set sh = Headers(WS(SH_SNAPSHOTS))
    Set lh = Headers(WS(SH_LASTSNAPSHOT))
    Set historyArea = TableArea(SH_SNAPSHOTS, "Snp", "SnapshotDate")
    Set lastArea = TableArea(SH_LASTSNAPSHOT, "LSn", "ID")
    If ContainsFormula(historyArea) Or ContainsFormula(lastArea) Then Fail "Snapshot tables must contain values, not formulas."
    Application.Calculate
    source = Matrix(WS(SH_CALCITEMS).Cells(FIRST_ROW, 1).Resize(NamedRange("Cat_ID").Rows.Count, _
                        WS(SH_CALCITEMS).Cells(HEADER_ROW, WS(SH_CALCITEMS).Columns.Count).End(xlToLeft).Column))
    Set ids = Dict()
    For i = 1 To UBound(source, 1)
        If IsError(source(i, ch("ID"))) Then Fail "Calc_Items contains an invalid ID."
        id = PlainText(source(i, ch("ID")))
        If Len(id) > 0 Then
            If ids.Exists(id) Then Fail "Calc_Items contains a duplicate ID: " & id & "."
            ids.Add id, True
            itemCount = itemCount + 1
            For Each field In Split("RecordType|Level|Status|Progress|LateType|DaysLate|ProofValid|ValueProven", "|")
                If IsError(source(i, ch(field))) Then Fail "Calc_Items contains an Excel error for " & id & ": " & CStr(field) & "."
            Next field
            If IsBlank(source(i, ch("Status"))) Then Fail "Calc_Items has a blank status for " & id & "."
        End If
    Next i
    If itemCount = 0 Then Fail "Calc_Items has no records to snapshot. No snapshot was created."
    dates = Matrix(NamedRange("Snp_SnapshotDate"))
    historyIDs = Matrix(NamedRange("Snp_ID"))
    If UBound(dates, 1) <> historyArea.Rows.Count Or UBound(historyIDs, 1) <> historyArea.Rows.Count Then
        Fail "Snapshot named columns have different capacities."
    End If
    latest = -1
    For i = 1 To UBound(dates, 1)
        If Not IsBlank(dates(i, 1)) Then
            If Not ValidSerial(dates(i, 1), ThisWorkbook.Date1904) Then Fail "Snapshots contains an invalid date."
            If IsBlank(historyIDs(i, 1)) Or IsError(historyIDs(i, 1)) Then Fail "Snapshots has a date without a valid ID."
            lastUsed = i
            If CDbl(dates(i, 1)) > latest Then latest = CDbl(dates(i, 1))
            If SameValue(dates(i, 1), stamp) Then
                replaceCount = replaceCount + 1
            Else
                oldCount = oldCount + 1
            End If
        ElseIf Not IsBlank(historyIDs(i, 1)) Then
            Fail "Snapshots has an ID without SnapshotDate."
        End If
    Next i
    updateLast = (stamp >= latest)
    If updateLast And itemCount > lastArea.Rows.Count Then CapacityFail "LastSnapshot has insufficient capacity."
    If replaceCount = 0 Then
        If lastUsed + itemCount > historyArea.Rows.Count Then
            CapacityFail "Snapshots has no append space. Ask the program office to archive and compact retained values."
        End If
        Set writeArea = historyArea.Rows(lastUsed + 1).Resize(itemCount, historyArea.Columns.Count)
        ReDim nextValues(1 To itemCount, 1 To historyArea.Columns.Count)
    Else
        If oldCount + itemCount > historyArea.Rows.Count Then CapacityFail "Snapshots has insufficient capacity."
        If MsgBox("A snapshot already exists for " & APDate(SerialDate(stamp)) & "." & vbCrLf & _
            "Replace all " & CStr(replaceCount) & " existing rows for that date?", _
            vbQuestion + vbYesNo + vbDefaultButton2, "Proof of Delivery") <> vbYes Then GoTo Done
        ' Only replacement reads and rewrites the full history table.
        history = Matrix(historyArea)
        ReDim nextValues(1 To historyArea.Rows.Count, 1 To historyArea.Columns.Count)
        Set writeArea = historyArea
        For i = 1 To UBound(history, 1)
            If Not IsBlank(dates(i, 1)) Then
                If Not SameValue(dates(i, 1), stamp) Then
                    dest = dest + 1
                    For j = 1 To UBound(history, 2)
                        nextValues(dest, j) = history(i, j)
                    Next j
                End If
            End If
        Next i
    End If
    If updateLast Then ReDim lastValues(1 To lastArea.Rows.Count, 1 To lastArea.Columns.Count)
    itemCount = 0
    For i = 1 To UBound(source, 1)
        If Not IsBlank(source(i, ch("ID"))) Then
            dest = dest + 1
            itemCount = itemCount + 1
            nextValues(dest, sh("SnapshotDate")) = stamp
            For Each field In Split("ID|RecordType|Level|Status|Progress|LateType|DaysLate|ProofValid|ValueProven", "|")
                nextValues(dest, sh(field)) = source(i, ch(field))
            Next field
            If updateLast Then
                lastValues(itemCount, lh("ID")) = source(i, ch("ID"))
                lastValues(itemCount, lh("SnapshotDate")) = stamp
                lastValues(itemCount, lh("Status")) = source(i, ch("Status"))
            End If
        End If
    Next i
    note = "Rows: " & CStr(itemCount) & "; replaced: " & CStr(replaceCount) & "."
    If updateLast Then
        note = note & " LastSnapshot updated to this date."
    Else
        note = note & " LastSnapshot retained at " & Format$(SerialDate(latest), "yyyy-mm-dd") & "."
    End If
    entries.Add LogEntry("Snapshot", SH_SNAPSHOTS, "", "", "SnapshotDate", "", stamp, note)
    Set logArea = LogWriteArea(entries.Count)
    CaptureArea copies, writeArea
    If updateLast Then CaptureArea copies, lastArea
    CaptureArea copies, logArea
    touched = True
    WriteLiteral writeArea, nextValues
    If updateLast Then WriteLiteral lastArea, lastValues
    AppendLogRows entries, logArea
    Application.Calculate
    touched = False
    complete = True
    modLog.ClearCache
Done:
    cleanup = EndWork(state)
    If n <> 0 Then
        HandleError "Take a snapshot", n, d & cleanup
    ElseIf Len(cleanup) > 0 Then
        HandleError "Restore state after snapshot", 0, cleanup
    ElseIf complete Then
        MsgBox "Snapshot saved for " & APDate(SerialDate(stamp)) & "." & vbCrLf & note, _
               vbInformation, "Proof of Delivery"
    End If
    Exit Sub
Failed:
    n = Err.Number
    d = Err.Description
    If touched Then d = d & " Rollback: " & RestoreAreas(copies)
    GoTo Done
End Sub
