Attribute VB_Name = "modCV_Import"
Option Compare Database
Option Explicit

' CargoVault - Import new files. Checks run in the order of Reference Sheet 18:
' IMP-001 name, IMP-002 control file, IMP-012 class and scope, IMP-010 same content (Skipped),
' IMP-011 older file, IMP-003 columns, IMP-006/007/008 values (all errors), IMP-009 duplicate keys,
' IMP-004 rows, IMP-005 control totals, IMP-013 archive copy, data written, IMP-014 Inbox removal.

Private Const NAME_PATTERN As String = "^CW_(Shipments|Finance|AROpen|JobStatus|Unbilled|Customers|ExportControls)_" & _
    "([A-Za-z0-9]+)(_P\d{6}|_D\d{8})?_ASOF_(\d{8}T\d{6}Z)\.csv$"
Private Const MAX_ISSUES As Long = 1000

Private mRunID As Long
Private mAccepted As Long, mRejected As Long, mSkipped As Long, mPending As Long
Private mIssues As Collection

' ---------------------------------------------------------------- entry point
Public Function CV_ImportNewFiles() As Boolean
    Dim inbox As String, f As Object, names As Collection, ctlFiles As Collection, dataFiles As Collection
    Dim nm As Variant, kindWord As String, scope As String, part As String, asof As String
    Dim ctlStatus As Object, ctlListed As Object, ctlCode As Object, i As Long, order() As Variant
    If Not CV_Ready(True) Then Exit Function
    inbox = CV_Path("Inbox")
    mAccepted = 0: mRejected = 0: mSkipped = 0: mPending = 0
    mRunID = NewRun()
    Set ctlFiles = New Collection
    Set dataFiles = New Collection
    For Each f In CV_FSO.GetFolder(inbox).Files
        If ParseName(f.Name, kindWord, scope, part, asof) Then
            If kindWord = "ExportControls" Then ctlFiles.Add f.Name Else dataFiles.Add f.Name
        Else
            RejectWithoutControl f.Name, "IMP-001", "File name does not follow the contract"
        End If
    Next f

    ' control files first, oldest first
    Set ctlStatus = CreateObject("Scripting.Dictionary")   ' control file name -> FileID
    Set ctlListed = CreateObject("Scripting.Dictionary")   ' data file name -> control file name (this run)
    Set ctlCode = CreateObject("Scripting.Dictionary")     ' data file name -> code when its control was rejected
    For Each nm In SortByAsOf(ctlFiles)
        ProcessControlFile CStr(nm), ctlStatus, ctlListed, ctlCode
    Next nm

    ' data files, oldest source time first
    order = SortDataFiles(dataFiles)
    For i = 0 To UBound(order)
        If Len(order(i)) > 0 Then ProcessDataFile CStr(order(i)), ctlCode
    Next i

    ' close the control files of this run
    For Each nm In ctlStatus.Keys
        FinishControlFile CStr(nm), CLng(ctlStatus(nm))
    Next nm

    CurrentDb.Execute "UPDATE tblImportRun SET FinishedAt=Now(), Accepted=" & mAccepted & ", Rejected=" & mRejected & _
                      ", Skipped=" & mSkipped & ", Pending=" & mPending & " WHERE RunID=" & mRunID, dbFailOnError
    MsgBox "Import finished." & vbCrLf & vbCrLf & "Accepted: " & mAccepted & vbCrLf & "Rejected: " & mRejected & vbCrLf & _
           "Skipped: " & mSkipped & vbCrLf & "Pending: " & mPending & vbCrLf & vbCrLf & _
           "Open errors: " & DCount("*", "tblImportFile", "IsOpenError=True"), vbInformation, "Import new files"
    CV_ImportNewFiles = True
End Function

Public Function CV_Ready(ByVal needFolders As Boolean) As Boolean
    If Len(CV_GetLocal("DataFile")) = 0 Or Not CV_FSO.FileExists(CV_GetLocal("DataFile")) Then
        MsgBox "No data file is connected. Open Settings.", vbExclamation, "CargoVault": Exit Function
    End If
    If needFolders Then
        If Not CV_FSO.FolderExists(CV_Path("Inbox")) Or Len(CV_Path("Archive")) = 0 Or Len(CV_Path("Output")) = 0 Then
            MsgBox "The Inbox, Archive and Output folders must be set in Settings.", vbExclamation, "CargoVault": Exit Function
        End If
    End If
    CV_Ready = True
End Function

Private Function NewRun() As Long
    Dim rs As DAO.Recordset
    Set rs = CurrentDb.OpenRecordset("tblImportRun", dbOpenDynaset, dbAppendOnly)
    rs.AddNew
    NewRun = rs!RunID          ' Access assigns the AutoNumber at AddNew; no bookmark needed
    rs!StartedAt = Now
    rs!UserName = CV_UserName()
    rs.Update
    rs.Close
End Function

' ---------------------------------------------------------------- names and order
Public Function ParseName(ByVal fileName As String, ByRef kindWord As String, ByRef scope As String, _
                          ByRef part As String, ByRef asof As String) As Boolean
    Dim r As Object, m As Object
    Set r = CreateObject("VBScript.RegExp")
    r.Pattern = NAME_PATTERN
    If Not r.Test(fileName) Then Exit Function
    Set m = r.Execute(fileName)(0)
    kindWord = m.SubMatches(0)
    scope = m.SubMatches(1)
    part = Nz(m.SubMatches(2), "")
    asof = m.SubMatches(3)
    ParseName = True
End Function

Private Function AsOfKey(ByVal fileName As String) As String
    Dim k As String, s As String, p As String, a As String
    If ParseName(fileName, k, s, p, a) Then AsOfKey = a & "|" & CV_KindFromName(k) Else AsOfKey = "0|" & fileName
End Function

Private Function SortByAsOf(ByVal items As Collection) As Collection
    Dim arr() As String, i As Long, j As Long, t As String, out As New Collection
    If items.Count = 0 Then Set SortByAsOf = out: Exit Function
    ReDim arr(1 To items.Count)
    For i = 1 To items.Count: arr(i) = AsOfKey(items(i)) & "|" & items(i): Next i
    For i = 1 To UBound(arr) - 1
        For j = i + 1 To UBound(arr)
            If arr(j) < arr(i) Then t = arr(i): arr(i) = arr(j): arr(j) = t
        Next j
    Next i
    For i = 1 To UBound(arr): out.Add Mid$(arr(i), InStrRev(arr(i), "|") + 1): Next i
    Set SortByAsOf = out
End Function

Private Function SortDataFiles(ByVal items As Collection) As Variant()
    ' Order by the control file's SourceAsOfUTC (files without a control row first), then by kind.
    Dim arr() As Variant, keys() As String, i As Long, j As Long, t As Variant, tk As String, ctl As Object
    If items.Count = 0 Then
        ReDim arr(0 To 0): arr(0) = "": SortDataFiles = arr: Exit Function
    End If
    ReDim arr(0 To items.Count - 1): ReDim keys(0 To items.Count - 1)
    For i = 1 To items.Count
        arr(i - 1) = items(i)
        Set ctl = ControlRow(items(i))
        If ctl Is Nothing Then
            keys(i - 1) = "0000|" & items(i)
        Else
            keys(i - 1) = Format$(ctl("SourceAsOfUTC"), "yyyymmddhhnnss") & "|" & ctl("SourceKind") & "|" & items(i)
        End If
    Next i
    For i = 0 To UBound(arr) - 1
        For j = i + 1 To UBound(arr)
            If keys(j) < keys(i) Then
                t = arr(i): arr(i) = arr(j): arr(j) = t
                tk = keys(i): keys(i) = keys(j): keys(j) = tk
            End If
        Next j
    Next i
    SortDataFiles = arr
End Function

Private Function ControlRow(ByVal fileName As String) As Object
    ' Latest control row that lists this file, as a dictionary of typed values; Nothing if none.
    Dim rs As DAO.Recordset, d As Object, fld As DAO.Field
    Set rs = CurrentDb.OpenRecordset("SELECT TOP 1 * FROM ctlE07 WHERE ExpectedFileName='" & Q(fileName) & _
                                     "' ORDER BY FileID DESC", dbOpenSnapshot)
    If Not rs.EOF Then
        Set d = CreateObject("Scripting.Dictionary")
        For Each fld In rs.Fields
            d(fld.Name) = fld.Value
        Next fld
        Set ControlRow = d
    End If
    rs.Close
End Function

' ---------------------------------------------------------------- control files
Private Sub ProcessControlFile(ByVal fileName As String, ByVal ctlStatus As Object, ByVal ctlListed As Object, _
                               ByVal ctlCode As Object)
    Dim path As String, rows As Collection, fileID As Long, hash As String, code As String, msg As String
    Dim i As Long, r() As String, hdr() As String, kindWord As String, scope As String, part As String, asof As String
    path = CV_Path("Inbox") & fileName
    ParseName fileName, kindWord, scope, part, asof
    Set mIssues = New Collection
    hash = CV_FileHash(path)
    Set rows = CV_ParseCsv(CV_ReadText(path))
    fileID = RecordFile(fileName, "E07", Null, hash)

    If rows.Count = 0 Then
        code = "IMP-003"
    Else
        hdr = rows(1)
        If Not HeaderMatches(hdr, "E07") Then code = "IMP-003"
    End If
    If Len(code) = 0 Then ValidateRows rows, "E07"
    If Len(code) = 0 And mIssues.Count > 0 Then code = mIssues(1)(2)
    If Len(code) = 0 Then
        For i = 2 To rows.Count
            r = rows(i)
            If r(6) <> CV_Get("DataClass") Or r(4) <> CV_Get("ScopeID") Or r(3) <> CV_Get("CompanyScope") Or scope <> CV_Get("ScopeID") Then
                code = "IMP-012"
                msg = ClassProblem(r(6), r(4), r(3), scope)
                Exit For
            End If
        Next i
    End If
    If Len(code) > 0 Then
        If Len(msg) = 0 Then
            If code = "IMP-003" Then msg = "The control file columns do not match the contract" Else msg = mIssues(1)(3)
        End If
        For i = 2 To rows.Count
            r = rows(i)
            If UBound(r) >= 1 Then ctlCode(r(1)) = code & "|" & msg
        Next i
        RejectFile fileID, path, code, msg
        Exit Sub
    End If
    If IsDuplicateContent(hash, fileID) Then
        SetFile fileID, "Skipped", "IMP-010", DuplicateNote(hash), False
        mSkipped = mSkipped + 1
        On Error Resume Next
        Kill path
        On Error GoTo 0
        Exit Sub
    End If
    StoreRows rows, "E07", fileID
    For i = 2 To rows.Count
        r = rows(i)
        ctlListed(r(1)) = fileName
    Next i
    ctlStatus(fileName) = fileID
End Sub

Private Sub FinishControlFile(ByVal fileName As String, ByVal fileID As Long)
    ' Accepted when at least one listed file is accepted, Skipped when all were skipped,
    ' Pending while a listed file has not arrived, otherwise Rejected.
    ' A control file rejected only because a listed file failed is not an open error of its own:
    ' the listed file carries it, so one failed set leaves one open error.
    Dim rs As DAO.Recordset, nAcc As Long, nSkip As Long, nRej As Long, nWait As Long, st As Variant, path As String
    Dim firstRej As String, firstCode As Variant
    Set rs = CurrentDb.OpenRecordset("SELECT ExpectedFileName, ReportAsOfLocalDate FROM ctlE07 WHERE FileID=" & fileID, dbOpenSnapshot)
    Do While Not rs.EOF
        st = DLookup("Status", "tblImportFile", "FileName='" & Q(rs!ExpectedFileName) & "' AND Kind<>'E07' AND FileID>" & fileID)
        If IsNull(st) Then
            st = DLookup("Status", "tblImportFile", "FileName='" & Q(rs!ExpectedFileName) & "' AND Status='Accepted'")
        End If
        Select Case Nz(st, "")
        Case "Accepted": nAcc = nAcc + 1
        Case "Skipped": nSkip = nSkip + 1
        Case "Rejected"
            nRej = nRej + 1
            If Len(firstRej) = 0 Then
                firstRej = rs!ExpectedFileName
                firstCode = DLookup("Code", "tblImportFile", "FileName='" & Q(rs!ExpectedFileName) & "' AND Kind<>'E07' AND FileID>" & fileID)
            End If
        Case Else: nWait = nWait + 1
        End Select
        rs.MoveNext
    Loop
    rs.Close
    path = CV_Path("Inbox") & fileName
    If nWait > 0 Then
        SetFile fileID, "Pending", "", nWait & " listed file(s) not yet in the Inbox.", False
        mPending = mPending + 1
    ElseIf nAcc > 0 Then
        If StoreCopy(path, fileID) Then
            SetFile fileID, "Accepted", "", "", False
            mAccepted = mAccepted + 1
            RemoveFromInbox path, fileID
        Else
            RejectFile fileID, path, "IMP-013", CV_Msg("IMP-013")
        End If
    ElseIf nSkip > 0 And nRej = 0 Then
        SetFile fileID, "Skipped", "IMP-010", "All listed files were already imported.", False
        mSkipped = mSkipped + 1
        RemoveFromInbox path, fileID
    ElseIf nRej > 0 Then
        RejectFile fileID, path, Nz(firstCode, "IMP-002"), "Listed file " & firstRej & " was rejected; its result has the details"
        CurrentDb.Execute "UPDATE tblImportFile SET IsOpenError=False WHERE FileID=" & fileID, dbFailOnError
    Else
        RejectFile fileID, path, "IMP-002", "The control file lists no file"
    End If
End Sub

' ---------------------------------------------------------------- data files
Private Sub ProcessDataFile(ByVal fileName As String, ByVal ctlCode As Object)
    Dim path As String, ctl As Object, kind As String, fileID As Long, hash As String, rows As Collection
    Dim kindWord As String, scope As String, part As String, asof As String, code As String, msg As String
    Dim hdr() As String, nRows As Long
    path = CV_Path("Inbox") & fileName
    ParseName fileName, kindWord, scope, part, asof
    kind = CV_KindFromName(kindWord)
    Set mIssues = New Collection
    Set ctl = ControlRow(fileName)
    hash = CV_FileHash(path)

    ' IMP-002 listed in a control file
    If ctl Is Nothing Then
        fileID = RecordFile(fileName, kind, Null, hash)
        If ctlCode.Exists(fileName) Then
            ' its control file was rejected and carries the open error
            code = Split(ctlCode(fileName), "|")(0)
            msg = Mid$(ctlCode(fileName), Len(code) + 2)
            RejectFile fileID, path, code, msg
            CurrentDb.Execute "UPDATE tblImportFile SET IsOpenError=False WHERE FileID=" & fileID, dbFailOnError
        Else
            RejectFile fileID, path, "IMP-002", "No control file lists this file"
        End If
        Exit Sub
    End If
    fileID = RecordFile(fileName, kind, ctl, hash)

    ' IMP-012 data class and scope
    msg = ClassProblem(ctl("DataClass"), ctl("ScopeID"), ctl("CompanyScope"), scope)
    If Len(msg) > 0 Then
        RejectFile fileID, path, "IMP-012", msg
        Exit Sub
    End If
    ' IMP-010 same content as an accepted file
    If IsDuplicateContent(hash, fileID) Then
        SetFile fileID, "Skipped", "IMP-010", DuplicateNote(hash), False
        mSkipped = mSkipped + 1
        On Error Resume Next
        Kill path
        On Error GoTo 0
        Exit Sub
    End If
    ' IMP-011 older than the latest accepted file of the same stream
    msg = NewerAccepted(kind, ctl)
    If Len(msg) > 0 Then
        RejectFile fileID, path, "IMP-011", msg
        Exit Sub
    End If
    ' IMP-003 columns
    Set rows = CV_ParseCsv(CV_ReadText(path))
    If rows.Count = 0 Then
        RejectFile fileID, path, "IMP-003", "The file is empty"
        Exit Sub
    End If
    hdr = rows(1)
    If Not HeaderMatches(hdr, kind) Then
        RejectFile fileID, path, "IMP-003", HeaderProblem(hdr, kind)
        Exit Sub
    End If
    ' IMP-006/007/008 values, then IMP-009 keys: every error is listed
    ValidateRows rows, kind
    If mIssues.Count = 0 Then CheckDuplicateKeys rows, kind
    If mIssues.Count > 0 Then
        RejectFile fileID, path, mIssues(1)(2), mIssues(1)(3)
        Exit Sub
    End If
    ' IMP-004 rows
    nRows = rows.Count - 1
    If nRows <> Nz(ctl("ExpectedRows"), -1) Then
        RejectFile fileID, path, "IMP-004", "Control file expects " & ctl("ExpectedRows") & " rows; the file has " & nRows
        Exit Sub
    End If
    ' IMP-005 control totals
    msg = ControlTotalProblem(rows, kind, ctl)
    If Right$(msg, 2) = "; " Then msg = Left$(msg, Len(msg) - 2)
    If Len(msg) > 0 Then
        RejectFile fileID, path, "IMP-005", msg
        Exit Sub
    End If
    ' IMP-013 archive copy, then the data
    If Not StoreCopy(path, fileID) Then
        RejectFile fileID, path, "IMP-013", CV_Msg("IMP-013")
        Exit Sub
    End If
    If Not CommitData(rows, kind, fileID) Then
        RejectFile fileID, path, "IMP-013", "The data could not be written; nothing was imported."
        Exit Sub
    End If
    CurrentDb.Execute "UPDATE tblImportFile SET DataRows=" & nRows & " WHERE FileID=" & fileID, dbFailOnError
    SetFile fileID, "Accepted", "", "", False
    mAccepted = mAccepted + 1
    CloseCorrectedErrors kind, ctl, fileName
    RemoveFromInbox path, fileID
End Sub

Private Function NewerAccepted(ByVal kind As String, ByVal ctl As Object) As String
    Dim crit As String, latest As Variant
    crit = "Kind='" & kind & "' AND Status='Accepted'"
    Select Case kind
    Case "E02": crit = crit & " AND FinancePeriodYM='" & Q(Nz(ctl("FinancePeriodYM"), "")) & "'"
    Case "E03", "E04", "E05": crit = crit & " AND ReportAsOfLocalDate=" & JetDate(ctl("ReportAsOfLocalDate"))
    End Select
    latest = DMax("SourceAsOfUTC", "tblImportFile", crit)
    If Not IsNull(latest) Then
        If ctl("SourceAsOfUTC") < latest Then
            NewerAccepted = "As of " & CV_APDate(ctl("SourceAsOfUTC")) & "; the latest accepted " & KindLabel(kind) & _
                            " file is as of " & CV_APDate(latest)
        End If
    End If
End Function

Private Function DuplicateNote(ByVal hash As String) As String
    Dim d As String
    d = CV_APDate(DLookup("SourceAsOfUTC", "tblImportFile", "ContentHash='" & hash & "' AND Status='Accepted'"))
    If Len(d) = 0 Then DuplicateNote = CV_Msg("IMP-010") Else DuplicateNote = "Same content as the file accepted for " & d
End Function

Private Function KindLabel(ByVal kind As String) As String
    Select Case kind
    Case "E01": KindLabel = "shipments"
    Case "E02": KindLabel = "finance"
    Case "E03": KindLabel = "receivables"
    Case "E04": KindLabel = "job status"
    Case "E05": KindLabel = "unbilled"
    Case "E06": KindLabel = "customers"
    End Select
End Function

Private Function ClassProblem(ByVal cls As Variant, ByVal scopeId As Variant, ByVal company As Variant, ByVal nameScope As String) As String
    If Nz(cls, "") <> CV_Get("DataClass") Then
        ClassProblem = "Control file says " & Nz(cls, "(blank)") & "; the data file is " & CV_Get("DataClass")
    ElseIf Nz(scopeId, "") <> CV_Get("ScopeID") Or nameScope <> CV_Get("ScopeID") Then
        ClassProblem = "Control file says scope " & Nz(scopeId, "(blank)") & "; the data file is scope " & CV_Get("ScopeID")
    ElseIf Nz(company, "") <> CV_Get("CompanyScope") Then
        ClassProblem = "Control file says company " & Nz(company, "(blank)") & "; the data file is company " & CV_Get("CompanyScope")
    End If
End Function

Public Function JetDate(ByVal d As Variant) As String
    If IsNull(d) Then JetDate = "Null" Else JetDate = "#" & Format$(d, "mm\/dd\/yyyy hh\:nn\:ss") & "#"
End Function

Private Function IsDuplicateContent(ByVal hash As String, ByVal fileID As Long) As Boolean
    If Len(hash) = 0 Then Exit Function
    IsDuplicateContent = DCount("*", "tblImportFile", "ContentHash='" & hash & "' AND Status='Accepted' AND FileID<>" & fileID) > 0
End Function

' ---------------------------------------------------------------- column and value checks
Private Function HeaderMatches(ByRef hdr() As String, ByVal kind As String) As Boolean
    Dim cols() As String, i As Long
    cols = Split(CV_Spec(kind), ";")
    If UBound(hdr) <> UBound(cols) Then Exit Function
    For i = 0 To UBound(cols)
        If hdr(i) <> Split(cols(i), "|")(0) Then Exit Function
    Next i
    HeaderMatches = True
End Function

Private Function HeaderProblem(ByRef hdr() As String, ByVal kind As String) As String
    Dim cols() As String, i As Long, expected As String
    cols = Split(CV_Spec(kind), ";")
    For i = 0 To UBound(cols)
        expected = Split(cols(i), "|")(0)
        If i > UBound(hdr) Then HeaderProblem = "Column " & expected & " is missing": Exit Function
        If hdr(i) <> expected Then
            HeaderProblem = "Column " & (i + 1) & " is '" & hdr(i) & "'; the contract expects '" & expected & "'"
            Exit Function
        End If
    Next i
    HeaderProblem = "The file has " & (UBound(hdr) + 1) & " columns; the contract has " & (UBound(cols) + 1)
End Function

Private Sub AddIssue(ByVal rowNo As Long, ByVal colName As String, ByVal code As String, ByVal msg As String)
    If mIssues.Count < MAX_ISSUES Then mIssues.Add Array(rowNo, colName, code, msg)
End Sub

Private Sub ValidateRows(ByVal rows As Collection, ByVal kind As String)
    Dim cols() As String, p() As String, i As Long, j As Long, r() As String, v As String
    cols = Split(CV_Spec(kind), ";")
    For i = 2 To rows.Count
        r = rows(i)
        If UBound(r) <> UBound(cols) Then
            AddIssue i - 1, "", "IMP-003", "Row " & (i - 1) & " has " & (UBound(r) + 1) & " values; the header has " & (UBound(cols) + 1) & "."
        Else
            For j = 0 To UBound(cols)
                p = Split(cols(j), "|")
                v = r(j)
                If Len(v) = 0 Then
                    If p(2) = "1" Then AddIssue i - 1, p(0), "IMP-008", "Row " & (i - 1) & ", column " & p(0) & " is empty"
                Else
                    Select Case p(1)
                    Case "D"
                        If Not CV_IsDate(v) Then AddIssue i - 1, p(0), "IMP-006", "Row " & (i - 1) & ", column " & p(0) & ": " & v & " is not a calendar date"
                    Case "U"
                        If Not CV_IsUtc(v) Then AddIssue i - 1, p(0), "IMP-006", "Row " & (i - 1) & ", column " & p(0) & ": " & v & " is not a valid UTC time"
                    Case "C", "N"
                        If Not CV_IsNum(v) Then
                            If CV_Matches(v, "^-?\d{1,3}(,\d{3})+(\.\d+)?$") Then
                                AddIssue i - 1, p(0), "IMP-007", "Row " & (i - 1) & ", column " & p(0) & ": " & v & " has a thousands separator"
                            Else
                                AddIssue i - 1, p(0), "IMP-007", "Row " & (i - 1) & ", column " & p(0) & ": " & v & " is not a number"
                            End If
                        End If
                    Case "F"
                        If v <> "0" And v <> "1" Then AddIssue i - 1, p(0), "IMP-007", "Row " & (i - 1) & ", column " & p(0) & ": " & v & " must be 0 or 1"
                    End Select
                End If
            Next j
        End If
    Next i
End Sub

Private Sub CheckDuplicateKeys(ByVal rows As Collection, ByVal kind As String)
    Dim keyCol As String, idx As Long, seen As Object, i As Long, r() As String
    keyCol = CV_KeyColumn(kind)
    idx = ColumnIndex(kind, keyCol)
    Set seen = CreateObject("Scripting.Dictionary")
    For i = 2 To rows.Count
        r = rows(i)
        If seen.Exists(r(idx)) Then
            AddIssue i - 1, keyCol, "IMP-009", "Row " & (i - 1) & " repeats " & keyCol & " " & r(idx) & " from row " & seen(r(idx))
        Else
            seen(r(idx)) = i - 1
        End If
    Next i
End Sub

Public Function ColumnIndex(ByVal kind As String, ByVal colName As String) As Long
    Dim cols() As String, i As Long
    cols = Split(CV_Spec(kind), ";")
    For i = 0 To UBound(cols)
        If Split(cols(i), "|")(0) = colName Then ColumnIndex = i: Exit Function
    Next i
    ColumnIndex = -1
End Function

Private Function ControlTotalProblem(ByVal rows As Collection, ByVal kind As String, ByVal ctl As Object) As String
    Dim i As Long, r() As String, a As Currency, n1 As Double, n2 As Double
    Dim c1 As Currency, c2 As Currency, cls As Long, amt As Long
    Select Case kind
    Case "E01"
        For i = 2 To rows.Count
            r = rows(i)
            n1 = n1 + Val(r(ColumnIndex("E01", "AllocatedFCLTEU")))
            n2 = n2 + Val(r(ColumnIndex("E01", "AirChargeableKg")))
        Next i
        ControlTotalProblem = CompareTotal("ControlHouseCount", ctl, CDbl(rows.Count - 1)) & _
                              CompareTotal("ControlFCLTEU", ctl, n1) & CompareTotal("ControlAirKg", ctl, n2)
    Case "E02"
        cls = ColumnIndex("E02", "LineClass"): amt = ColumnIndex("E02", "AmountReport")
        For i = 2 To rows.Count
            r = rows(i)
            If r(cls) = "Revenue" Then c1 = c1 + CCur(Val(r(amt)))
            If r(cls) = "DirectCost" Then c2 = c2 + CCur(Val(r(amt)))
        Next i
        ControlTotalProblem = CompareTotal("ControlRevenueUSD", ctl, c1) & CompareTotal("ControlDirectCostUSD", ctl, c2) & _
                              CompareTotal("ControlGPUSD", ctl, c1 - c2)
    Case "E03"
        amt = ColumnIndex("E03", "OpenAmountReport")
        For i = 2 To rows.Count
            r = rows(i)
            a = CCur(Val(r(amt)))
            If a > 0 Then c1 = c1 + a Else c2 = c2 + a
        Next i
        ControlTotalProblem = CompareTotal("ControlPositiveARUSD", ctl, c1) & CompareTotal("ControlNegativeARUSD", ctl, c2)
    Case "E05"
        amt = ColumnIndex("E05", "BalanceReport")
        For i = 2 To rows.Count
            r = rows(i)
            c1 = c1 + CCur(Val(r(amt)))
        Next i
        ControlTotalProblem = CompareTotal("ControlUnbilledUSD", ctl, c1)
    End Select
End Function

Private Function CompareTotal(ByVal colName As String, ByVal ctl As Object, ByVal actual As Variant) As String
    Dim expected As Variant
    expected = ctl(colName)
    If IsNull(expected) Then Exit Function
    If Abs(CDbl(expected) - CDbl(actual)) >= 0.005 Then
        CompareTotal = colName & " " & CV_Group3Num(expected, Right$(colName, 3) = "USD") & " vs file " & _
                       CV_Group3Num(actual, Right$(colName, 3) = "USD") & "; "
    End If
End Function

Private Function CV_Group3Num(ByVal v As Variant, Optional ByVal money As Boolean = False) As String
    ' "811,874.04" for money (always two decimals); "783" or "941.5" for counts and weights
    Dim s As String, p As Long
    If Not money And CDbl(v) = Int(CDbl(v)) Then
        s = CV_Raw(Abs(CDbl(v)), 0, True)
    Else
        s = CV_Raw(Abs(CDbl(v)), 2)
    End If
    p = InStr(s, ".")
    If money Then
        If p = 0 Then
            s = s & ".00"
        ElseIf Len(s) - p = 1 Then
            s = s & "0"
        End If
        p = InStr(s, ".")
    End If
    If p > 0 Then
        CV_Group3Num = IIf(CDbl(v) < 0, "-", "") & CV_Group3(Left$(s, p - 1)) & Mid$(s, p)
    Else
        CV_Group3Num = IIf(CDbl(v) < 0, "-", "") & CV_Group3(s)
    End If
End Function

' ---------------------------------------------------------------- writing data
Private Sub StoreRows(ByVal rows As Collection, ByVal kind As String, ByVal fileID As Long)
    Dim ok As Boolean
    ok = CommitData(rows, kind, fileID)
End Sub

Private Function CommitData(ByVal rows As Collection, ByVal kind As String, ByVal fileID As Long) As Boolean
    Dim ws As DAO.Workspace, rs As DAO.Recordset, cols() As String, p() As String, i As Long, j As Long, r() As String
    On Error GoTo Fail
    Set ws = DBEngine.Workspaces(0)
    cols = Split(CV_Spec(kind), ";")
    ws.BeginTrans
    Set rs = CurrentDb.OpenRecordset(RawTableName(kind), dbOpenDynaset, dbAppendOnly)
    For i = 2 To rows.Count
        r = rows(i)
        rs.AddNew
        rs!FileID = fileID
        rs!RowNo = i - 1
        For j = 0 To UBound(cols)
            p = Split(cols(j), "|")
            If Len(r(j)) > 0 Then
                Select Case p(1)
                Case "D": rs.Fields(p(0)).Value = CV_ToDate(r(j))
                Case "U": rs.Fields(p(0)).Value = CV_ToUtc(r(j))
                Case "C": rs.Fields(p(0)).Value = CV_ToCur(r(j))
                Case "N": rs.Fields(p(0)).Value = CV_ToNum(r(j))
                Case Else: rs.Fields(p(0)).Value = r(j)
                End Select
            End If
        Next j
        rs.Update
    Next i
    rs.Close
    If kind = "E01" Then UpdateFirstETA fileID
    ws.CommitTrans
    CommitData = True
    Exit Function
Fail:
    On Error Resume Next
    ws.Rollback
    CommitData = False
End Function

Private Sub UpdateFirstETA(ByVal fileID As Long)
    ' The first accepted shipments file that holds a house fixes its first ETA (files are imported oldest first).
    CurrentDb.Execute "INSERT INTO tblFirstETA (ShipmentID, BaseETA, ObsLocalDate, ObsAsOfUTC, FileID) " & _
        "SELECT r.ShipmentID, r.CurrentETALocalDate, f.ReportAsOfLocalDate, f.SourceAsOfUTC, r.FileID " & _
        "FROM rawE01 AS r INNER JOIN tblImportFile AS f ON r.FileID = f.FileID " & _
        "WHERE r.FileID = " & fileID & " AND r.ShipmentID NOT IN (SELECT ShipmentID FROM tblFirstETA)", dbFailOnError
End Sub

' ---------------------------------------------------------------- file records, archive, rejection
Private Function RecordFile(ByVal fileName As String, ByVal kind As String, ByVal ctl As Variant, ByVal hash As String) As Long
    Dim rs As DAO.Recordset, k As String, s As String, p As String, a As String
    Set rs = CurrentDb.OpenRecordset("tblImportFile", dbOpenDynaset, dbAppendOnly)
    rs.AddNew
    RecordFile = rs!FileID     ' Access assigns the AutoNumber at AddNew; no bookmark needed
    rs!RunID = mRunID
    rs!FileName = fileName
    rs!Kind = kind
    rs!ContentHash = hash
    rs!Status = "Pending"
    rs!IsOpenError = False
    If IsObject(ctl) Then
        If Not ctl Is Nothing Then
            rs!ExportSetID = ctl("ExportSetID")
            rs!ScopeID = ctl("ScopeID")
            rs!DataClass = ctl("DataClass")
            rs!ReportAsOfLocalDate = ctl("ReportAsOfLocalDate")
            rs!SourceAsOfUTC = ctl("SourceAsOfUTC")
            rs!ExportedAtUTC = ctl("ExportedAtUTC")
            rs!FinancePeriodYM = ctl("FinancePeriodYM")
            rs!ExpectedRows = ctl("ExpectedRows")
        End If
    ElseIf kind = "E07" Then
        If ParseName(fileName, k, s, p, a) Then
            rs!SourceAsOfUTC = CV_ToUtc(Left$(a, 4) & "-" & Mid$(a, 5, 2) & "-" & Mid$(a, 7, 2) & "T" & Mid$(a, 10, 2) & ":" & _
                                        Mid$(a, 12, 2) & ":" & Mid$(a, 14, 2) & "Z")
            rs!ScopeID = s
        End If
    End If
    rs.Update
    rs.Close
End Function

Private Sub SetFile(ByVal fileID As Long, ByVal status As String, ByVal code As String, ByVal msg As String, ByVal openError As Boolean)
    CurrentDb.Execute "UPDATE tblImportFile SET Status='" & status & "', Code='" & code & "', Message='" & Q(Left$(msg, 255)) & _
                      "', IsOpenError=" & IIf(openError, "True", "False") & ", ImportedAt=Now() WHERE FileID=" & fileID, dbFailOnError
End Sub

Private Function StoreCopy(ByVal path As String, ByVal fileID As Long) As Boolean
    Dim asofDate As Variant, folder As String, target As String
    On Error GoTo Fail
    asofDate = DLookup("ReportAsOfLocalDate", "tblImportFile", "FileID=" & fileID)
    If IsNull(asofDate) Then asofDate = DLookup("SourceAsOfUTC", "tblImportFile", "FileID=" & fileID)
    If IsNull(asofDate) Then asofDate = Date
    folder = CV_Path("Archive") & "Raw\" & Format$(asofDate, "yyyy") & "\" & Format$(asofDate, "mm") & "\"
    CV_EnsureFolder folder
    target = folder & CV_FSO.GetFileName(path)
    If CV_FSO.FileExists(target) Then
        If CV_FileHash(target) <> DLookup("ContentHash", "tblImportFile", "FileID=" & fileID) Then
            target = folder & CV_FSO.GetBaseName(path) & "_" & fileID & ".csv"
        End If
    End If
    If Not CV_FSO.FileExists(target) Then CV_FSO.CopyFile path, target, False
    CurrentDb.Execute "UPDATE tblImportFile SET StoredPath='" & Q(target) & "' WHERE FileID=" & fileID, dbFailOnError
    StoreCopy = CV_FSO.FileExists(target)
    Exit Function
Fail:
    StoreCopy = False
End Function

Private Sub RemoveFromInbox(ByVal path As String, ByVal fileID As Long)
    On Error GoTo Fail
    If CV_FSO.FileExists(path) Then CV_FSO.DeleteFile path, True
    Exit Sub
Fail:
    CurrentDb.Execute "UPDATE tblImportFile SET Code='IMP-014', Message='" & Q(CV_Msg("IMP-014")) & "' WHERE FileID=" & fileID
End Sub

Private Sub RejectWithoutControl(ByVal fileName As String, ByVal code As String, ByVal msg As String)
    Dim fileID As Long
    Set mIssues = New Collection
    fileID = RecordFile(fileName, "", Null, CV_FileHash(CV_Path("Inbox") & fileName))
    RejectFile fileID, CV_Path("Inbox") & fileName, code, msg
End Sub

Private Sub RejectFile(ByVal fileID As Long, ByVal path As String, ByVal code As String, ByVal msg As String)
    Dim folder As String, target As String, rpt As String, i As Long, it As Variant
    folder = CV_Path("Output") & "Rejections\"
    On Error Resume Next
    CV_EnsureFolder folder
    target = folder & CV_FSO.GetFileName(path)
    If CV_FSO.FileExists(target) Then target = folder & CV_FSO.GetBaseName(path) & "_" & fileID & "." & CV_FSO.GetExtensionName(path)
    If CV_FSO.FileExists(path) Then CV_FSO.MoveFile path, target
    rpt = CV_CsvLine("File", CV_FSO.GetFileName(path)) & CV_CsvLine("Status", "Rejected") & CV_CsvLine("Code", code) & _
          CV_CsvLine("Message", msg) & CV_CsvLine("What to do", CV_MsgTodo(code)) & vbCrLf & CV_CsvLine("Row", "Column", "Code", "Message")
    If Not mIssues Is Nothing Then
        For i = 1 To mIssues.Count
            it = mIssues(i)
            rpt = rpt & CV_CsvLine(CStr(it(0)), it(1), it(2), it(3))
            CurrentDb.Execute "INSERT INTO tblImportIssue (FileID, RowNo, ColName, Code, Message) VALUES (" & fileID & "," & it(0) & _
                              ",'" & Q(it(1)) & "','" & it(2) & "','" & Q(Left$(it(3), 255)) & "')"
        Next i
    End If
    CV_WriteUtf8 target & ".rejection.csv", rpt
    On Error GoTo 0
    CurrentDb.Execute "UPDATE tblImportFile SET StoredPath='" & Q(target) & "' WHERE FileID=" & fileID
    SetFile fileID, "Rejected", code, msg, True
    mRejected = mRejected + 1
End Sub

Private Sub CloseCorrectedErrors(ByVal kind As String, ByVal ctl As Object, ByVal fileName As String)
    Dim crit As String
    crit = "IsOpenError=True AND Kind='" & kind & "'"
    Select Case kind
    Case "E02": crit = crit & " AND FinancePeriodYM='" & Q(Nz(ctl("FinancePeriodYM"), "")) & "'"
    Case Else: crit = crit & " AND ReportAsOfLocalDate=" & JetDate(ctl("ReportAsOfLocalDate"))
    End Select
    CurrentDb.Execute "UPDATE tblImportFile SET IsOpenError=False, ClosedAt=Now(), ClosedBy='CargoVault', ClosedNote='" & _
                      Q("Corrected file accepted: " & fileName) & "' WHERE " & crit, dbFailOnError
End Sub

' ---------------------------------------------------------------- Review import results
Public Sub CV_CloseOpenError(ByVal fileID As Long)
    Dim note As String
    note = InputBox("Note for closing this error (what was done or why it no longer matters):", "Close an open error")
    If Len(Trim$(note)) = 0 Then Exit Sub
    CurrentDb.Execute "UPDATE tblImportFile SET IsOpenError=False, ClosedAt=Now(), ClosedBy='" & Q(CV_UserName()) & _
                      "', ClosedNote='" & Q(note) & "' WHERE FileID=" & fileID, dbFailOnError
End Sub
