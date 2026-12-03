Attribute VB_Name = "modLog"
Option Explicit
' Purpose: selection cache and Edit/Bulk audit rows. Version 1.0; delivery v2, contract 1.1.
' Dependencies: modUtil and the two ThisWorkbook events.

Public gLogBusy As Boolean
Private mOld As Object
Private mSheet As String

Private Function Tracked(ByVal sheet As Object) As Boolean
    If Not TypeOf sheet Is Worksheet Then Exit Function
    If Not (sheet.Parent Is ThisWorkbook) Then Exit Function
    Select Case sheet.Name
        Case SH_SETTINGS, SH_EXECUTION, SH_REVIEWS, SH_BASELINE, SH_KPIVALUES, _
             SH_KPIS, SH_FIXEDDATES, SH_EXCEPTIONS, SH_CATALOG
            Tracked = True
    End Select
End Function

Public Sub ClearCache()
    Set mOld = Nothing
    mSheet = vbNullString
End Sub

Public Sub CacheSelection(ByVal sheet As Object, ByVal target As Range)
    On Error GoTo Failed
    If gLogBusy Then Exit Sub
    ClearCache
    If Not Tracked(sheet) Then Exit Sub
    If target.CountLarge > 200 Then Exit Sub
    Set mOld = Dict()
    mSheet = sheet.Name
    Remember target
    Exit Sub
Failed:
    ClearCache
    HandleError "Cache selected values", Err.Number, Err.Description
End Sub

Private Sub Remember(ByVal target As Range)
    Dim area As Range, a As Variant, i As Long, j As Long, key As String
    For Each area In target.Areas
        a = Matrix(area)
        For i = 1 To UBound(a, 1)
            For j = 1 To UBound(a, 2)
                key = area.Cells(i, j).Address(False, False)
                mOld(key) = a(i, j)
            Next j
        Next i
    Next area
End Sub

Private Function FieldName(ByVal sheet As Worksheet, ByVal cell As Range) As String
    Dim nm As Name, r As Range, a As Variant, shortName As String, cut As Long
    If sheet.Name = SH_SETTINGS Then
        For Each nm In ThisWorkbook.Names
            Set r = Nothing
            On Error Resume Next
            Set r = nm.RefersToRange
            On Error GoTo 0
            If Not r Is Nothing Then
                If r.Parent Is sheet Then
                    If r.CountLarge = 1 Then
                        If Not Application.Intersect(r, cell) Is Nothing Then
                            shortName = nm.Name
                            cut = InStrRev(shortName, "!")
                            If cut > 0 Then shortName = Mid$(shortName, cut + 1)
                            FieldName = shortName
                            Exit Function
                        End If
                    End If
                End If
            End If
        Next nm
    ElseIf cell.Row >= FIRST_ROW Then
        a = Matrix(sheet.Cells(HEADER_ROW, cell.Column))
        FieldName = PlainText(a(1, 1))
        Exit Function
    End If
    FieldName = "Row " & CStr(cell.Row)
End Function

Private Function RowID(ByVal sheet As Worksheet, ByVal rowNumber As Long) As String
    Dim h As Object, a As Variant, title As String
    If rowNumber < FIRST_ROW Or sheet.Name = SH_SETTINGS Then Exit Function
    Set h = Headers(sheet)
    Select Case sheet.Name
        Case SH_KPIS, SH_BASELINE, SH_KPIVALUES: title = "KPI_ID"
        Case SH_EXCEPTIONS: title = "ExceptionID"
        Case SH_FIXEDDATES: title = "FixedID"
        Case Else: title = "ID"
    End Select
    If h.Exists(title) Then
        a = Matrix(sheet.Cells(rowNumber, CLng(h(title))))
        RowID = PlainText(a(1, 1))
    End If
End Function

Public Sub LogChange(ByVal sheet As Object, ByVal target As Range)
    Dim rows As Collection, copies As Collection, state As Object
    Dim area As Range, cell As Range, a As Variant, oldValue As Variant
    Dim i As Long, j As Long, address As String, note As String
    Dim n As Long, d As String, cleanup As String, touched As Boolean, knownOld As Boolean
    Dim destination As Range
    If gLogBusy Then Exit Sub
    If Not Tracked(sheet) Then Exit Sub
    Set rows = New Collection
    Set copies = New Collection
    On Error GoTo Failed
    If target.CountLarge > 200 Then
        rows.Add LogEntry("Bulk", sheet.Name, target.Address(False, False), "", "", "", "", _
                         "Changed cells: " & Trim$(Str$(target.CountLarge)) & ". Old values were not cached.")
    Else
        For Each area In target.Areas
            a = Matrix(area)
            For i = 1 To UBound(a, 1)
                For j = 1 To UBound(a, 2)
                    Set cell = area.Cells(i, j)
                    address = cell.Address(False, False)
                    oldValue = "[not captured]"
                    knownOld = False
                    note = "Old value was not available in the selection cache."
                    If Not mOld Is Nothing Then
                        If mSheet = sheet.Name Then
                            If mOld.Exists(address) Then
                                oldValue = mOld(address)
                                knownOld = True
                                note = vbNullString
                            End If
                        End If
                    End If
                    If Not knownOld Or Not SameValue(oldValue, a(i, j)) Then
                        rows.Add LogEntry("Edit", sheet.Name, address, RowID(sheet, cell.Row), _
                                         FieldName(sheet, cell), oldValue, a(i, j), note)
                    End If
                Next j
            Next i
        Next area
    End If
    If rows.Count = 0 Then GoTo Done
    Set state = BeginWork(Array(SH_LOG))
    Set destination = LogWriteArea(rows.Count)
    CaptureArea copies, destination
    touched = True
    AppendLogRows rows, destination
Done:
    cleanup = EndWork(state)
    If target.CountLarge <= 200 Then
        If mOld Is Nothing Then Set mOld = Dict()
        If mSheet <> sheet.Name Then Set mOld = Dict()
        mSheet = sheet.Name
        On Error Resume Next
        Remember target
        On Error GoTo 0
    Else
        ClearCache
    End If
    If n <> 0 Then
        HandleError "Log an edit", n, "The input change remains in place. " & d & cleanup
    ElseIf Len(cleanup) > 0 Then
        HandleError "Restore state after logging", 0, cleanup
    End If
    Exit Sub
Failed:
    n = Err.Number
    d = Err.Description
    If touched Then d = d & " " & RestoreAreas(copies)
    GoTo Done
End Sub
