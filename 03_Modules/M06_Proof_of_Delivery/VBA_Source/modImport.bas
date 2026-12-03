Attribute VB_Name = "modImport"
Option Explicit
' Purpose: validate and stage a manifest before a guarded import. Version 1.0; delivery v2, contract 1.1.
' Dependencies: modUtil and modLog; late-bound Scripting.Dictionary.

Private Const CAT_FIELDS As String = "ID|RecordType|PaperID|Edition|Title|Description|Level|ParentDecision|SourceRef|ValueUSD|ScarceHours|LegalDate|IsBaseline|IsPilot|ClearanceRequired|ProofType|KPI_ID|TargetDelta|StartOffsetDays|DurationDays|FixedStart|FixedEnd|AfterVol6"
Private Const EXE_FIELDS As String = "ID|OwnerRole|PlannedStart|PlannedEnd|DecisionDue|Outcome|OutcomeDate|DecidedByRole|StartDate|ClearedDate|DeliveredDate|ProofDue|ProofDate|EvidenceRef|ApprovedByRole|OnHold|OnHoldReason|Progress|Notes"
Private Const PAPER_FIELDS As String = "PaperID|Title|Series|Edition|IssueDate|AddedOn|Notes"
Private mIssues As Collection
Private mLogs As Collection
Private mNewExe As Collection
Private mRepairIDs As Collection
Private mPaper As Object
Private mCatH As Object, mExeH As Object, mPapH As Object, mCalcH As Object
Private mCatIndex As Object, mExeIndex As Object, mPapIndex As Object
Private mIncoming As Object, mKPIIndex As Object, mLists As Object
Private mCat As Variant, mExe As Variant, mPap As Variant, mCalc As Variant, mManifest As Variant
Private mCount As Long, mErrors As Long, mWarnings As Long
Private mNew As Long, mChanged As Long, mUnchanged As Long, mMissing As Long, mSkipped As Long

Public Sub POD_ImportManifest()
    Dim picker As Object, source As Workbook, book As Workbook, state As Object
    Dim path As String, backup As String, summary As String, cleanup As String
    Dim copies As Collection, reportArea As Range, logArea As Range
    Dim n As Long, d As String, v As Variant, rowNumber As Long
    Dim one(1 To 1, 1 To 1) As Variant, writing As Boolean, accepted As Boolean
    If modLog.gLogBusy Then Exit Sub
    Set copies = New Collection
    ResetPlan
    On Error GoTo Failed
    Set picker = Application.FileDialog(3)
    With picker
        .Title = "Choose a Proof of Delivery manifest"
        .AllowMultiSelect = False
        .Filters.Clear
        .Filters.Add "Excel manifests", "*.xlsx"
        If .Show <> -1 Then Exit Sub
        path = CStr(.SelectedItems(1))
    End With
    If LCase$(Right$(path, 5)) <> ".xlsx" Then Fail "Choose an .xlsx manifest."
    For Each book In Application.Workbooks
        If StrComp(book.FullName, path, vbTextCompare) = 0 Then
            Fail "Close the selected manifest before importing it."
        End If
    Next book
    Set state = BeginWork(Array())
    Application.AutomationSecurity = 3
    Set source = Application.Workbooks.Open(Filename:=path, UpdateLinks:=0, ReadOnly:=True, _
                 Password:="", WriteResPassword:="", IgnoreReadOnlyRecommended:=True, _
                 Notify:=False, AddToMru:=False)
    If source.FileFormat <> xlOpenXMLWorkbook Then Fail "The manifest must be a standard .xlsx workbook."
    LoadPlan source
    source.Close SaveChanges:=False
    Set source = Nothing
    If mErrors = 0 Then BuildPlan
    cleanup = EndWork(state)
    Set state = Nothing
    If Len(cleanup) > 0 Then Fail "Could not restore the workbook state: " & cleanup
    If mErrors > 0 Then
        If WriteValidationReport() Then
            MsgBox CStr(mErrors) & " error(s) block this import." & vbCrLf & _
                   "Read Import_Report. No other workbook data changed.", vbExclamation, "Proof of Delivery"
        End If
        Exit Sub
    End If
    summary = ImportSummary()
    If MsgBox(summary & vbCrLf & CStr(mWarnings) & " warning(s)." & vbCrLf & _
        WarningPreview() & vbCrLf & "Import this manifest?", vbQuestion + vbYesNo + vbDefaultButton2, _
        "Proof of Delivery") <> vbYes Then Exit Sub
    accepted = True
    ' I3: copy the unchanged workbook before writing reports, audit rows or input data.
    Set logArea = LogWriteArea(mLogs.Count)
    Set reportArea = ImportReportArea(mIssues.Count)
    backup = SaveImportBackup()
    Set state = BeginWork(Array(SH_CATALOG, SH_PAPERS, SH_EXECUTION, SH_IMPORTREPORT, SH_LOG))
    CaptureArea copies, TableArea(SH_CATALOG, "Cat", "ID")
    CaptureArea copies, TableArea(SH_PAPERS, "Pap", "PaperID")
    CaptureArea copies, reportArea
    CaptureArea copies, logArea
    For Each v In mNewExe
        rowNumber = CLng(v) + FIRST_ROW - 1
        CaptureArea copies, WS(SH_EXECUTION).Cells(rowNumber, mExeH("ID"))
    Next v
    writing = True
    WriteLiteral TableArea(SH_CATALOG, "Cat", "ID"), mCat
    WriteLiteral TableArea(SH_PAPERS, "Pap", "PaperID"), mPap
    For Each v In mNewExe
        rowNumber = CLng(v) + FIRST_ROW - 1
        one(1, 1) = mExe(CLng(v), mExeH("ID"))
        WriteLiteral WS(SH_EXECUTION).Cells(rowNumber, mExeH("ID")), one
    Next v
    PutImportReport reportArea
    AppendLogRows mLogs, logArea
    Application.Calculate
    writing = False
    modLog.ClearCache
Done:
    cleanup = EndWork(state)
    Set state = Nothing
    If n <> 0 Then
        HandleError "Import a manifest", n, d & cleanup
    ElseIf Len(cleanup) > 0 Then
        HandleError "Restore state after import", 0, cleanup
    ElseIf accepted Then
        MsgBox ImportSummary() & vbCrLf & "Backup: " & backup & vbCrLf & _
            "Read Import_Report for details.", vbInformation, "Proof of Delivery"
    End If
    Exit Sub
Failed:
    n = Err.Number
    d = Err.Description
    On Error Resume Next
    If Not source Is Nothing Then source.Close SaveChanges:=False
    On Error GoTo 0
    If writing Then
        cleanup = RestoreAreas(copies)
        If Len(cleanup) > 0 Then
            d = d & " Rollback needs attention: " & cleanup & " Restore from: " & backup
        Else
            d = d & " Workbook data was rolled back. Backup: " & backup
        End If
        modLog.ClearCache
    ElseIf Not accepted Then
        ' Structural and validation failures follow I1, rather than adding an audit row.
        AddIssue "Error", 0, "", "Structure", d
        cleanup = EndWork(state)
        Set state = Nothing
        If Len(cleanup) = 0 Then
            If WriteValidationReport() Then
                MsgBox "The import failed validation. Read Import_Report." & vbCrLf & d, _
                       vbExclamation, "Proof of Delivery"
            End If
            Exit Sub
        End If
        d = d & " Restore: " & cleanup
    End If
    If accepted Then
        If Len(backup) = 0 Then
            d = d & " No backup was created. No workbook data was written."
        ElseIf InStr(1, d, backup, vbBinaryCompare) = 0 Then
            d = d & " Backup: " & backup
        End If
    End If
    GoTo Done
End Sub

Private Sub ResetPlan()
    Set mIssues = New Collection
    Set mLogs = New Collection
    Set mNewExe = New Collection
    Set mRepairIDs = New Collection
    Set mPaper = Dict()
    Set mIncoming = Dict()
    Set mLists = Dict()
    mCount = 0: mErrors = 0: mWarnings = 0
    mNew = 0: mChanged = 0: mUnchanged = 0: mMissing = 0: mSkipped = 0
End Sub

Private Sub AddIssue(ByVal severity As String, ByVal rowNumber As Long, ByVal id As String, _
                     ByVal field As String, ByVal message As String)
    If InStr(1, field, ".", vbBinaryCompare) = 0 Then
        Select Case field
            Case "New", "Changed", "Unchanged", "Skipped", "InCurrentEdition"
                field = "Catalog." & field
            Case "Catalog", "Execution", "Papers"
                field = field & ".Capacity"
            Case "Capacity": field = "Catalog.Capacity"
            Case "Manifest": field = "Manifest.ID"
            Case Else: field = "Manifest." & field
        End Select
    End If
    mIssues.Add Array(severity, rowNumber, id, field, message)
    If severity = "Error" Then mErrors = mErrors + 1
    If severity = "Warning" Then mWarnings = mWarnings + 1
End Sub

Private Sub CheckTable(ByVal sheetName As String, ByVal prefix As String, _
                       ByVal key As String, ByVal fields As String)
    Dim h As Object, area As Range, r As Range, v As Variant
    RequireHeaders WS(sheetName), fields
    Set h = Headers(WS(sheetName))
    Set area = TableArea(sheetName, prefix, key)
    For Each v In Split(fields, "|")
        Set r = NamedRange(prefix & "_" & CStr(v))
        If r.Parent.Name <> sheetName Or r.Row <> FIRST_ROW Or _
           r.Column <> CLng(h(CStr(v))) Or r.Columns.Count <> 1 Or r.Rows.Count <> area.Rows.Count Then
            Fail "Invalid named column: " & prefix & "_" & CStr(v) & "."
        End If
    Next v
    If ContainsFormula(area) Then Fail sheetName & " contains formulas in an input table."
End Sub

Private Function IndexTable(ByVal a As Variant, ByVal h As Object, ByVal key As String, _
                            ByVal sheetName As String) As Object
    Dim index As Object, i As Long, j As Long, id As String, otherData As Boolean
    Set index = Dict()
    For i = 1 To UBound(a, 1)
        If IsError(a(i, h(key))) Then
            AddIssue "Error", i + FIRST_ROW - 1, "", sheetName & "." & key, "The key contains an Excel error."
        ElseIf Not IsBlank(a(i, h(key))) Then
            id = CStr(a(i, h(key)))
            If index.Exists(id) Then
                AddIssue "Error", i + FIRST_ROW - 1, id, sheetName & "." & key, "Duplicate key in the destination table."
            Else
                index.Add id, i
            End If
        Else
            otherData = False
            For j = 1 To UBound(a, 2)
                If Not IsBlank(a(i, j)) Then otherData = True
            Next j
            If otherData Then AddIssue "Error", i + FIRST_ROW - 1, "", sheetName & "." & key, "A row has data but no key."
        End If
    Next i
    Set IndexTable = index
End Function

Private Sub LoadPlan(ByVal source As Workbook)
    Dim paperSheet As Worksheet, manifestSheet As Worksheet, a As Variant, kpi As Variant
    Dim fields As Variant, labels As Variant, f As Variant, i As Long, j As Long
    Dim last As Long, paperID As String, id As String, incomingType As String
    Dim rowNumber As Long, idx As Long, needed As Long, key As Variant
    CheckTable SH_CATALOG, "Cat", "ID", CAT_FIELDS & "|InCurrentEdition|ImportedOn"
    CheckTable SH_EXECUTION, "Exe", "ID", EXE_FIELDS
    CheckTable SH_PAPERS, "Pap", "PaperID", PAPER_FIELDS
    CheckTable SH_KPIS, "KPI", "KPI_ID", "KPI_ID|Name|Definition|Unit|Direction|OwnerRole|SourceReport|InCockpit"
    RequireHeaders WS(SH_CALCITEMS), "ID|RecordType|PaperID|Level|Title|Status|StatusRank|Progress|EffStart|EffEnd|EffProofDue|LateType|DaysLate|Critical|ProofValid|Class|SortKey|Rank|ValueProven|PrevStatus|Backward"
    RequireHeaders WS(SH_IMPORTREPORT), "Severity|Row|ID|Field|Message"
    Set mCatH = Headers(WS(SH_CATALOG))
    Set mExeH = Headers(WS(SH_EXECUTION))
    Set mPapH = Headers(WS(SH_PAPERS))
    Set mCalcH = Headers(WS(SH_CALCITEMS))
    mCat = Matrix(TableArea(SH_CATALOG, "Cat", "ID"))
    mExe = Matrix(TableArea(SH_EXECUTION, "Exe", "ID"))
    mPap = Matrix(TableArea(SH_PAPERS, "Pap", "PaperID"))
    Set mCatIndex = IndexTable(mCat, mCatH, "ID", SH_CATALOG)
    Set mExeIndex = IndexTable(mExe, mExeH, "ID", SH_EXECUTION)
    Set mPapIndex = IndexTable(mPap, mPapH, "PaperID", SH_PAPERS)
    kpi = Matrix(TableArea(SH_KPIS, "KPI", "KPI_ID"))
    Set mKPIIndex = IndexTable(kpi, Headers(WS(SH_KPIS)), "KPI_ID", SH_KPIS)
    Application.Calculate
    mCalc = Matrix(WS(SH_CALCITEMS).Cells(FIRST_ROW, 1).Resize(UBound(mCat, 1), _
                          WS(SH_CALCITEMS).Cells(HEADER_ROW, WS(SH_CALCITEMS).Columns.Count).End(xlToLeft).Column))
    For Each key In mCatIndex.Keys
        idx = CLng(mCatIndex(key))
        If Not mExeIndex.Exists(key) Then
            AddIssue "Warning", idx + FIRST_ROW - 1, CStr(key), "Catalog.ID", "Missing Execution row will be created with this ID only."
            mRepairIDs.Add CStr(key)
        End If
        If Not SameValue(mCalc(idx, mCalcH("ID")), key) Then
            AddIssue "Error", idx + FIRST_ROW - 1, CStr(key), "Calc_Items.ID", "Calculated ID does not match the Catalog row."
        End If
        If IsError(mCalc(idx, mCalcH("Status"))) Then
            AddIssue "Error", idx + FIRST_ROW - 1, CStr(key), "Calc_Items.Status", "Status contains an Excel error."
        ElseIf IsBlank(mCalc(idx, mCalcH("Status"))) Then
            AddIssue "Error", idx + FIRST_ROW - 1, CStr(key), "Calc_Items.Status", "Status is blank. Calculate and repair the workbook first."
        End If
    Next key
    Set paperSheet = source.Worksheets("Paper")
    Set manifestSheet = source.Worksheets("Manifest")
    a = Matrix(paperSheet.Cells(1, 1).Resize(6, 2))
    If ContainsFormula(paperSheet.Cells(1, 1).Resize(6, 2)) Then Fail "Paper metadata must contain values, not formulas."
    labels = Split("PaperID|Title|Series|Edition|IssueDate|Notes", "|")
    For i = 1 To 6
        If IsError(a(i, 1)) Or IsError(a(i, 2)) Then Fail "Paper metadata contains an Excel error."
        If CStr(a(i, 1)) <> labels(i - 1) Then Fail "Paper labels must match the six specified labels in order."
        mPaper.Add CStr(labels(i - 1)), a(i, 2)
    Next i
    For Each f In labels
        If CStr(f) <> "IssueDate" Then
            If Not IsBlank(mPaper(f)) And VarType(mPaper(f)) <> vbString Then
                AddIssue "Error", 0, "", "Paper." & CStr(f), "Use a text value for this metadata field."
            End If
        End If
    Next f
    For Each f In Split("PaperID|Title|Edition", "|")
        If Len(Trim$(PlainText(mPaper(f)))) = 0 Then AddIssue "Error", 0, "", "Paper." & CStr(f), "Required metadata is missing."
    Next f
    paperID = PlainText(mPaper("PaperID"))
    If Not (paperID Like "[A-Z][A-Z0-9]" Or paperID Like "[A-Z][A-Z0-9][A-Z0-9]") Then
        AddIssue "Error", 0, "", "Paper.PaperID", "PaperID must have two or three uppercase letters or digits and start with a letter."
    End If
    If Not IsBlank(mPaper("IssueDate")) Then
        If ValidSerial(mPaper("IssueDate"), source.Date1904) Then
            mPaper("IssueDate") = ConvertDate(mPaper("IssueDate"), source.Date1904)
        Else
            AddIssue "Error", 0, "", "Paper.IssueDate", "Use a real Excel date, not date text."
        End If
    End If
    fields = Split(CAT_FIELDS, "|")
    a = Matrix(manifestSheet.Cells(1, 1).Resize(1, UBound(fields) + 1))
    For j = 0 To UBound(fields)
        If IsError(a(1, j + 1)) Then Fail "Manifest has an invalid header."
        If CStr(a(1, j + 1)) <> CStr(fields(j)) Then Fail "Manifest headers must match Catalog columns 1 through 23 in order."
    Next j
    If LastContentCol(manifestSheet) > UBound(fields) + 1 Then Fail "Manifest contains unexpected extra columns."
    If ContainsFormula(manifestSheet.UsedRange) Then Fail "Manifest must contain values, not formulas."
    last = LastContentRow(manifestSheet)
    mCount = last - 1
    If mCount < 0 Then mCount = 0
    If mCount > UBound(mCat, 1) Then
        AddIssue "Error", 0, "", "Capacity", "Manifest has more rows than Catalog capacity."
        Exit Sub
    End If
    If mCount > 0 Then
        mManifest = Matrix(manifestSheet.Cells(2, 1).Resize(mCount, UBound(fields) + 1))
    Else
        ReDim mManifest(1 To 1, 1 To UBound(fields) + 1)
        AddIssue "Warning", 0, "", "Manifest", "The manifest is empty. All existing IDs for this paper will leave the current edition."
    End If
    For i = 1 To mCount
        rowNumber = i + 1
        For j = 0 To UBound(fields)
            ValidateField i, j + 1, CStr(fields(j)), source.Date1904
        Next j
        id = PlainText(mManifest(i, 1))
        incomingType = PlainText(mManifest(i, 2))
        If mIncoming.Exists(id) Then
            AddIssue "Error", rowNumber, id, "ID", "Duplicate ID in the manifest."
        ElseIf Len(id) > 0 Then
            mIncoming.Add id, i
        End If
        If Not (id Like "[A-Z][A-Z0-9]-[DM]###" Or id Like "[A-Z][A-Z0-9][A-Z0-9]-[DM]###") Then
            AddIssue "Error", rowNumber, id, "ID", "ID does not match the required pattern."
        Else
            If Left$(id, Len(paperID) + 1) <> paperID & "-" Then AddIssue "Error", rowNumber, id, "ID", "ID belongs to a different paper."
            If incomingType = "DECISION" And Mid$(id, Len(id) - 3, 1) <> "D" Then AddIssue "Error", rowNumber, id, "RecordType", "A DECISION ID must use D."
            If incomingType = "MEASURE" And Mid$(id, Len(id) - 3, 1) <> "M" Then AddIssue "Error", rowNumber, id, "RecordType", "A MEASURE ID must use M."
        End If
        If Not SameValue(mManifest(i, 3), mPaper("PaperID")) Then AddIssue "Error", rowNumber, id, "PaperID", "PaperID must match Paper metadata."
        If Not SameValue(mManifest(i, 4), mPaper("Edition")) Then AddIssue "Error", rowNumber, id, "Edition", "Edition must match Paper metadata."
        If mCatIndex.Exists(id) Then
            idx = CLng(mCatIndex(id))
            If Not SameValue(mCat(idx, mCatH("PaperID")), mPaper("PaperID")) Then
                AddIssue "Error", rowNumber, id, "PaperID", "An existing ID cannot move to another paper."
            End If
        Else
            needed = needed + 1
        End If
        ValidateRecord i
    Next i
    For i = 1 To mCount
        ValidateParent i
    Next i
    If needed > FreeRows(mCat, mCatH("ID")) Then AddIssue "Error", 0, "", "Catalog", "Not enough free Catalog rows."
    needed = mRepairIDs.Count
    For Each key In mIncoming.Keys
        If Not mCatIndex.Exists(key) And Not mExeIndex.Exists(key) Then needed = needed + 1
    Next key
    If needed > FreeRows(mExe, mExeH("ID")) Then AddIssue "Error", 0, "", "Execution", "Not enough free Execution rows."
    If Not mPapIndex.Exists(paperID) Then
        If FreeRows(mPap, mPapH("PaperID")) = 0 Then AddIssue "Error", 0, "", "Papers", "Not enough free Papers rows."
    End If
End Sub

Private Function ConvertDate(ByVal value As Variant, ByVal source1904 As Boolean) As Double
    Dim n As Double
    n = CDbl(value)
    If source1904 And Not ThisWorkbook.Date1904 Then n = n + 1462#
    If Not source1904 And ThisWorkbook.Date1904 Then n = n - 1462#
    If Not ValidSerial(n, ThisWorkbook.Date1904) Then Fail "A manifest date is outside the workbook's date system."
    ConvertDate = n
End Function

Private Function InList(ByVal value As Variant, ByVal listName As String) As Boolean
    Dim entries As Object, r As Range, a As Variant, i As Long, j As Long
    If IsError(value) Or IsNull(value) Then Exit Function
    If Not mLists.Exists(listName) Then
        Set entries = Dict()
        Set r = NamedRange(listName)
        If r.Parent.Name <> SH_SETTINGS Then Fail "List must be on Settings: " & listName & "."
        a = Matrix(r)
        For i = 1 To UBound(a, 1)
            For j = 1 To UBound(a, 2)
                If Not IsBlank(a(i, j)) And Not IsError(a(i, j)) Then entries(PlainText(a(i, j))) = True
            Next j
        Next i
        mLists.Add listName, entries
    End If
    Set entries = mLists(listName)
    If VarType(value) = vbString Then InList = entries.Exists(CStr(value))
End Function

Private Sub ValidateField(ByVal rowIndex As Long, ByVal col As Long, ByVal field As String, ByVal source1904 As Boolean)
    Dim value As Variant, id As String, listName As String, required As Boolean
    value = mManifest(rowIndex, col)
    id = PlainText(mManifest(rowIndex, 1))
    If IsError(value) Then
        AddIssue "Error", rowIndex + 1, id, field, "Excel errors are not allowed in a manifest."
        Exit Sub
    End If
    Select Case field
        Case "ID", "RecordType", "PaperID", "Edition", "Title", "Level", "SourceRef": required = True
    End Select
    If required And Len(Trim$(PlainText(value))) = 0 Then
        AddIssue "Error", rowIndex + 1, id, field, "A required value is missing."
        Exit Sub
    End If
    If IsBlank(value) Then Exit Sub
    Select Case field
        Case "RecordType": listName = "L_RecordTypes"
        Case "Level": listName = "L_Levels"
        Case "IsBaseline", "IsPilot", "AfterVol6": listName = "L_YesNo"
        Case "ClearanceRequired": listName = "L_Clearance"
        Case "ProofType": listName = "L_ProofTypes"
        Case "LegalDate", "FixedStart", "FixedEnd"
            If Not ValidSerial(value, source1904) Then
                AddIssue "Error", rowIndex + 1, id, field, "Use a real Excel date, not date text."
            Else
                mManifest(rowIndex, col) = ConvertDate(value, source1904)
            End If
            Exit Sub
        Case "ValueUSD", "ScarceHours", "TargetDelta", "StartOffsetDays", "DurationDays"
            If Not IsNumberValue(value) Then
                AddIssue "Error", rowIndex + 1, id, field, "Use a number, not number text."
            ElseIf field = "StartOffsetDays" Or field = "DurationDays" Then
                If CDbl(value) < 0 Or CDbl(value) <> Fix(CDbl(value)) Then
                    AddIssue "Error", rowIndex + 1, id, field, "Use a whole number of zero or more."
                End If
            End If
            Exit Sub
        Case Else
            If VarType(value) <> vbString Then AddIssue "Error", rowIndex + 1, id, field, "Use a text value for this field."
    End Select
    If Len(listName) > 0 Then
        If Not InList(value, listName) Then AddIssue "Error", rowIndex + 1, id, field, "Value is not in " & listName & "."
    End If
End Sub

Private Sub ValidateRecord(ByVal i As Long)
    Dim id As String, recordType As String, proofType As String, kpi As String
    id = PlainText(mManifest(i, 1))
    recordType = PlainText(mManifest(i, 2))
    proofType = PlainText(mManifest(i, 16))
    kpi = PlainText(mManifest(i, 17))
    If recordType = "MEASURE" Then
        If Not IsBlank(mManifest(i, 10)) Or Not IsBlank(mManifest(i, 11)) Then
            AddIssue "Error", i + 1, id, "ValueUSD/ScarceHours", "These values belong only to DECISION records."
        End If
        If Len(proofType) = 0 Then AddIssue "Error", i + 1, id, "ProofType", "A MEASURE needs a ProofType."
        If Len(Trim$(PlainText(mManifest(i, 8)))) = 0 Then
            AddIssue "Warning", i + 1, id, "ParentDecision", "No parent decision. The measure needs its own Outcome."
        End If
    ElseIf recordType = "DECISION" Then
        If Not IsBlank(mManifest(i, 16)) Then AddIssue "Error", i + 1, id, "ProofType", "ProofType belongs only to a MEASURE."
        If Not IsBlank(mManifest(i, 8)) Then AddIssue "Error", i + 1, id, "ParentDecision", "A DECISION must not have ParentDecision."
    End If
    If IsNumberValue(mManifest(i, 18)) Then
        If CDbl(mManifest(i, 18)) < 0 Then AddIssue "Error", i + 1, id, "TargetDelta", "TargetDelta must not be negative."
    End If
    If recordType = "MEASURE" And SameValue(mManifest(i, 23), "Yes") Then
        AddIssue "Warning", i + 1, id, "AfterVol6", "AfterVol6 is intended for a DECISION, not a MEASURE."
    End If
    If proofType = "KPI" Then
        If Len(kpi) = 0 Then AddIssue "Error", i + 1, id, "KPI_ID", "KPI proof needs a KPI_ID."
        If IsBlank(mManifest(i, 18)) Then AddIssue "Error", i + 1, id, "TargetDelta", "KPI proof needs a TargetDelta."
    End If
    If Len(kpi) > 0 Then
        If Not mKPIIndex.Exists(kpi) Then AddIssue "Error", i + 1, id, "KPI_ID", "KPI_ID is not in KPIs."
    End If
End Sub

Private Sub ValidateParent(ByVal i As Long)
    Dim parent As String, id As String, recordType As String, idx As Long
    parent = PlainText(mManifest(i, 8))
    If Len(parent) = 0 Then Exit Sub
    id = PlainText(mManifest(i, 1))
    If mIncoming.Exists(parent) Then
        idx = CLng(mIncoming(parent))
        recordType = PlainText(mManifest(idx, 2))
    ElseIf mCatIndex.Exists(parent) Then
        idx = CLng(mCatIndex(parent))
        recordType = PlainText(mCat(idx, mCatH("RecordType")))
    End If
    If recordType <> "DECISION" Then AddIssue "Error", i + 1, id, "ParentDecision", "ParentDecision must identify a DECISION in the resulting Catalog."
End Sub

Private Function FreeRows(ByVal a As Variant, ByVal keyCol As Long) As Long
    Dim i As Long
    For i = 1 To UBound(a, 1)
        If IsBlank(a(i, keyCol)) Then FreeRows = FreeRows + 1
    Next i
End Function

Private Function FreeIndex(ByVal a As Variant, ByVal keyCol As Long) As Long
    Dim i As Long
    For i = 1 To UBound(a, 1)
        If IsBlank(a(i, keyCol)) Then
            FreeIndex = i
            Exit Function
        End If
    Next i
    Fail "A destination table has no free row."
End Function

Private Sub PlanField(ByRef a As Variant, ByVal h As Object, ByVal rowIndex As Long, _
    ByVal field As String, ByVal value As Variant, ByVal sheetName As String, ByVal id As String)
    Dim col As Long
    col = CLng(h(field))
    If SameValue(a(rowIndex, col), value) Then Exit Sub
    mLogs.Add LogEntry("Import", sheetName, WS(sheetName).Cells(rowIndex + FIRST_ROW - 1, col).Address(False, False), _
                      id, field, a(rowIndex, col), value)
    a(rowIndex, col) = value
End Sub

Private Function ProtectedField(ByVal field As String) As Boolean
    Select Case field
        Case "ProofType", "KPI_ID", "TargetDelta", "ValueUSD", "ScarceHours": ProtectedField = True
    End Select
End Function

Private Sub BuildPlan()
    Dim i As Long, j As Long, idx As Long, exeIdx As Long, papIdx As Long, before As Long
    Dim fields As Variant, f As Variant, id As String, paperID As String, status As String, repair As Variant
    Dim isNew As Boolean, locked As Boolean, todayValue As Double
    todayValue = ExcelSerial(Date)
    paperID = CStr(mPaper("PaperID"))
    If mPapIndex.Exists(paperID) Then
        papIdx = CLng(mPapIndex(paperID))
    Else
        papIdx = FreeIndex(mPap, mPapH("PaperID"))
        PlanField mPap, mPapH, papIdx, "PaperID", paperID, SH_PAPERS, paperID
        PlanField mPap, mPapH, papIdx, "AddedOn", todayValue, SH_PAPERS, paperID
    End If
    For Each f In Split("Title|Series|Edition|IssueDate|Notes", "|")
        PlanField mPap, mPapH, papIdx, CStr(f), mPaper(f), SH_PAPERS, paperID
    Next f
    For Each repair In mRepairIDs
        exeIdx = FreeIndex(mExe, mExeH("ID"))
        PlanField mExe, mExeH, exeIdx, "ID", CStr(repair), SH_EXECUTION, CStr(repair)
        mExeIndex.Add CStr(repair), exeIdx
        mNewExe.Add exeIdx
    Next repair
    fields = Split(CAT_FIELDS, "|")
    For i = 1 To mCount
        id = CStr(mManifest(i, 1))
        isNew = Not mCatIndex.Exists(id)
        If isNew Then
            idx = FreeIndex(mCat, mCatH("ID"))
            mCatIndex.Add id, idx
            status = vbNullString
        Else
            idx = CLng(mCatIndex(id))
            status = CStr(mCalc(idx, mCalcH("Status")))
        End If
        locked = (status = "POD" Or status = "Proven")
        before = mLogs.Count
        For j = 0 To UBound(fields)
            f = fields(j)
            If locked And ProtectedField(CStr(f)) Then
                If Not SameValue(mCat(idx, mCatH(f)), mManifest(i, j + 1)) Then
                    mSkipped = mSkipped + 1
                    AddIssue "Warning", i + 1, id, CStr(f), _
                        "Protected " & status & " field kept. Incoming change was skipped."
                End If
            Else
                PlanField mCat, mCatH, idx, CStr(f), mManifest(i, j + 1), SH_CATALOG, id
            End If
        Next j
        PlanField mCat, mCatH, idx, "InCurrentEdition", "Yes", SH_CATALOG, id
        ' I8: refresh ImportedOn without audit noise or a changed-entry count.
        mCat(idx, mCatH("ImportedOn")) = todayValue
        If isNew Then
            mNew = mNew + 1
            If Not mExeIndex.Exists(id) Then
                exeIdx = FreeIndex(mExe, mExeH("ID"))
                PlanField mExe, mExeH, exeIdx, "ID", id, SH_EXECUTION, id
                mExeIndex.Add id, exeIdx
                mNewExe.Add exeIdx
            End If
        ElseIf mLogs.Count > before Then
            mChanged = mChanged + 1
        Else
            mUnchanged = mUnchanged + 1
        End If
    Next i
    For i = 1 To UBound(mCat, 1)
        If SameValue(mCat(i, mCatH("PaperID")), paperID) Then
            id = PlainText(mCat(i, mCatH("ID")))
            If Len(id) > 0 And Not mIncoming.Exists(id) Then
                mMissing = mMissing + 1
                PlanField mCat, mCatH, i, "InCurrentEdition", "No", SH_CATALOG, id
            End If
        End If
    Next i
    AddIssue "Info", 0, paperID, "New", "New entries: " & CStr(mNew) & "."
    AddIssue "Info", 0, paperID, "Changed", "Changed existing entries: " & CStr(mChanged) & "."
    AddIssue "Info", 0, paperID, "Unchanged", "Unchanged existing entries: " & CStr(mUnchanged) & "."
    AddIssue "Info", 0, paperID, "InCurrentEdition", "Entries outside this edition: " & CStr(mMissing) & "."
    AddIssue "Info", 0, paperID, "Skipped", "Protected field changes skipped: " & CStr(mSkipped) & "."
    ' Include a summary even when a repeated import changes no fields.
    mLogs.Add LogEntry("Import", SH_IMPORTREPORT, "", paperID, "Summary", "", "", ImportSummary())
End Sub

Private Function ImportSummary() As String
    ImportSummary = "New: " & CStr(mNew) & "; changed: " & CStr(mChanged) & _
        "; unchanged: " & CStr(mUnchanged) & "; outside this edition: " & CStr(mMissing) & _
        "; protected changes skipped: " & CStr(mSkipped) & "."
End Function

Private Function WarningPreview() As String
    Dim item As Variant, shown As Long, result As String
    For Each item In mIssues
        If item(0) = "Warning" Then
            shown = shown + 1
            If shown <= 6 Then result = result & CStr(item(2)) & " " & CStr(item(3)) & ": " & CStr(item(4)) & vbCrLf
        End If
    Next item
    If shown > 6 Then result = result & "More warnings will appear in Import_Report." & vbCrLf
    WarningPreview = result
End Function

Private Function ImportReportArea(ByVal count As Long) As Range
    Dim area As Range
    CheckTable SH_IMPORTREPORT, "Imp", "Severity", "Severity|Row|ID|Field|Message"
    Set area = TableArea(SH_IMPORTREPORT, "Imp", "Severity")
    If count > area.Rows.Count Then CapacityFail "Import_Report has no room for all diagnostics. No report was written."
    Set ImportReportArea = area
End Function

Private Sub PutImportReport(ByVal area As Range)
    Dim a As Variant, item As Variant, h As Object, fields As Variant, i As Long, j As Long
    Set h = Headers(WS(SH_IMPORTREPORT))
    fields = Split("Severity|Row|ID|Field|Message", "|")
    ReDim a(1 To area.Rows.Count, 1 To area.Columns.Count)
    For i = 1 To mIssues.Count
        item = mIssues(i)
        For j = 0 To UBound(fields)
            a(i, h(fields(j))) = item(j)
            If j = 1 Then
                If CLng(item(j)) = 0 Then a(i, h(fields(j))) = Empty
            End If
        Next j
    Next i
    WriteLiteral area, a
End Sub

Private Function WriteValidationReport() As Boolean
    Dim state As Object, copies As Collection, area As Range, n As Long, d As String, cleanup As String
    Set copies = New Collection
    On Error GoTo Failed
    Set area = ImportReportArea(mIssues.Count)
    Set state = BeginWork(Array(SH_IMPORTREPORT))
    CaptureArea copies, area
    PutImportReport area
    WriteValidationReport = True
Done:
    cleanup = EndWork(state)
    If n <> 0 Then
        HandleError "Write Import_Report", n, d & cleanup
    ElseIf Len(cleanup) > 0 Then
        HandleError "Restore state after validation", 0, cleanup
    End If
    Exit Function
Failed:
    n = Err.Number
    d = Err.Description & " " & RestoreAreas(copies)
    GoTo Done
End Function
