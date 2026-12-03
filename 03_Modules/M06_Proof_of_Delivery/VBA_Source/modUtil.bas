Attribute VB_Name = "modUtil"
Option Explicit
' Purpose: shared tables, transactions, paths and errors. Version 1.0; delivery v2, contract 1.1.
' Dependencies: modLog; Excel 2016; late-bound FSO and WScript.Shell.

Public Const HEADER_ROW As Long = 4
Public Const FIRST_ROW As Long = 5
Public Const CAPACITY_ERROR As Long = vbObjectError + 1702
Public Const SH_COCKPIT As String = "Cockpit"
Public Const SH_DESTINATION As String = "Destination"
Public Const SH_FIRST90 As String = "First 90 Days"
Public Const SH_REVIEWDAY As String = "Review Day"
Public Const SH_REGISTER As String = "Register"
Public Const SH_DECISIONS As String = "Decisions"
Public Const SH_CALENDAR As String = "Calendar"
Public Const SH_EXCEPTIONS As String = "Exceptions"
Public Const SH_LIBRARY As String = "Library"
Public Const SH_CHECKS As String = "Checks"
Public Const SH_GUIDE As String = "Guide"
Public Const SH_SETTINGS As String = "Settings"
Public Const SH_EXECUTION As String = "Execution"
Public Const SH_REVIEWS As String = "Reviews"
Public Const SH_BASELINE As String = "Baseline"
Public Const SH_KPIVALUES As String = "KPIValues"
Public Const SH_KPIS As String = "KPIs"
Public Const SH_FIXEDDATES As String = "FixedDates"
Public Const SH_CATALOG As String = "Catalog"
Public Const SH_PAPERS As String = "Papers"
Public Const SH_CVIMPORT As String = "CV_Import"
Public Const SH_LASTSNAPSHOT As String = "LastSnapshot"
Public Const SH_SNAPSHOTS As String = "Snapshots"
Public Const SH_LOG As String = "Log"
Public Const SH_IMPORTREPORT As String = "Import_Report"
Public Const SH_CALCITEMS As String = "Calc_Items"

Public Function POD_Version() As String
    POD_Version = "1.0"
End Function

Public Function Dict() As Object
    Set Dict = CreateObject("Scripting.Dictionary")
    Dict.CompareMode = vbBinaryCompare
End Function

Public Function WS(ByVal sheetName As String) As Worksheet
    Set WS = ThisWorkbook.Worksheets(sheetName)
End Function

Public Sub Fail(ByVal message As String)
    Err.Raise vbObjectError + 1701, "Proof of Delivery", message
End Sub

Public Sub CapacityFail(ByVal message As String)
    Err.Raise CAPACITY_ERROR, "Proof of Delivery", message
End Sub

Public Function NamedRange(ByVal rangeName As String) As Range
    Dim r As Range
    On Error Resume Next
    Set r = ThisWorkbook.Names(rangeName).RefersToRange
    On Error GoTo 0
    If r Is Nothing Then Fail "Missing range: " & rangeName & "."
    If Not (r.Parent.Parent Is ThisWorkbook) Then Fail "External range: " & rangeName & "."
    If r.Areas.Count <> 1 Then Fail "Range must be contiguous: " & rangeName & "."
    Set NamedRange = r
End Function

Public Function SettingValue(ByVal settingName As String) As Variant
    Dim r As Range, a As Variant
    Set r = NamedRange(settingName)
    If r.CountLarge <> 1 Or r.Parent.Name <> SH_SETTINGS Then
        Fail "Setting must be one cell on Settings: " & settingName & "."
    End If
    a = Matrix(r)
    If IsError(a(1, 1)) Then Fail "Setting contains an Excel error: " & settingName & "."
    SettingValue = a(1, 1)
End Function

Public Function Matrix(ByVal r As Range) As Variant
    Dim a As Variant
    If r.CountLarge = 1 Then
        ReDim a(1 To 1, 1 To 1)
        a(1, 1) = r.Value2
    Else
        a = r.Value2
    End If
    Matrix = a
End Function

Public Function Headers(ByVal sheet As Worksheet, Optional ByVal rowNumber As Long = HEADER_ROW) As Object
    Dim h As Object, a As Variant, c As Long, last As Long, s As String
    Set h = Dict()
    last = sheet.Cells(rowNumber, sheet.Columns.Count).End(xlToLeft).Column
    a = Matrix(sheet.Cells(rowNumber, 1).Resize(1, last))
    For c = 1 To last
        If IsError(a(1, c)) Then Fail "Invalid header on " & sheet.Name & "."
        s = CStr(a(1, c))
        If Len(s) > 0 Then
            If h.Exists(s) Then Fail "Duplicate header on " & sheet.Name & ": " & s & "."
            h.Add s, c
        End If
    Next c
    Set Headers = h
End Function

Public Function HeaderCol(ByVal sheet As Worksheet, ByVal title As String, _
                          Optional ByVal rowNumber As Long = HEADER_ROW) As Long
    Dim h As Object
    Set h = Headers(sheet, rowNumber)
    If Not h.Exists(title) Then Fail "Missing header on " & sheet.Name & ": " & title & "."
    HeaderCol = CLng(h(title))
End Function

Public Sub RequireHeaders(ByVal sheet As Worksheet, ByVal titles As String, _
                          Optional ByVal rowNumber As Long = HEADER_ROW)
    Dim h As Object, v As Variant
    Set h = Headers(sheet, rowNumber)
    For Each v In Split(titles, "|")
        If Not h.Exists(CStr(v)) Then Fail "Missing header on " & sheet.Name & ": " & CStr(v) & "."
    Next v
End Sub

Public Function TableArea(ByVal sheetName As String, ByVal prefix As String, _
                          ByVal keyHeader As String) As Range
    Dim sheet As Worksheet, r As Range, col As Long, last As Long
    Set sheet = WS(sheetName)
    Set r = NamedRange(prefix & "_" & keyHeader)
    col = HeaderCol(sheet, keyHeader)
    If r.Parent.Name <> sheetName Or r.Row <> FIRST_ROW Or r.Column <> col Or r.Columns.Count <> 1 Then
        Fail "Invalid table range: " & prefix & "_" & keyHeader & "."
    End If
    last = sheet.Cells(HEADER_ROW, sheet.Columns.Count).End(xlToLeft).Column
    Set TableArea = sheet.Cells(FIRST_ROW, 1).Resize(r.Rows.Count, last)
End Function

Public Function FirstEmptyRow(ByVal sheetName As String, ByVal prefix As String, _
                              ByVal keyHeader As String) As Long
    Dim a As Variant, h As Long, i As Long
    a = Matrix(TableArea(sheetName, prefix, keyHeader))
    h = HeaderCol(WS(sheetName), keyHeader)
    For i = 1 To UBound(a, 1)
        If IsBlank(a(i, h)) Then
            FirstEmptyRow = i + FIRST_ROW - 1
            Exit Function
        End If
    Next i
    Fail "No free row in " & sheetName & "."
End Function

Public Function IsBlank(ByVal value As Variant) As Boolean
    If IsError(value) Or IsNull(value) Then Exit Function
    If IsEmpty(value) Then
        IsBlank = True
    ElseIf VarType(value) = vbString Then
        IsBlank = (Len(value) = 0)
    End If
End Function

Public Function IsNumberValue(ByVal value As Variant) As Boolean
    Select Case VarType(value)
        Case vbByte, vbInteger, vbLong, vbSingle, vbDouble, vbCurrency, vbDecimal
            IsNumberValue = True
    End Select
End Function

Public Function ValidSerial(ByVal value As Variant, ByVal use1904 As Boolean) As Boolean
    Dim top As Double
    If Not IsNumberValue(value) Then Exit Function
    top = 2958466#
    If use1904 Then top = top - 1462#
    If CDbl(value) < 0 Or CDbl(value) >= top Then Exit Function
    If Not use1904 Then
        If CDbl(value) < 1 Or Int(CDbl(value)) = 60 Then Exit Function
    End If
    ValidSerial = True
End Function

Public Function ExcelSerial(ByVal value As Date) As Double
    ExcelSerial = CDbl(value)
    If ThisWorkbook.Date1904 Then
        ExcelSerial = ExcelSerial - 1462#
    ElseIf value < DateSerial(1900, 3, 1) Then
        ExcelSerial = ExcelSerial - 1#
    End If
End Function

Public Function SerialDate(ByVal value As Variant) As Date
    Dim n As Double
    If Not ValidSerial(value, ThisWorkbook.Date1904) Then Fail "A valid Excel date is required."
    n = CDbl(value)
    If ThisWorkbook.Date1904 Then
        n = n + 1462#
    ElseIf n < 60# Then
        n = n + 1#
    End If
    SerialDate = CDate(n)
End Function

Public Function SameValue(ByVal a As Variant, ByVal b As Variant) As Boolean
    If IsError(a) Or IsError(b) Then Exit Function
    If IsBlank(a) And IsBlank(b) Then
        SameValue = True
    ElseIf IsNumberValue(a) And IsNumberValue(b) Then
        SameValue = (CDbl(a) = CDbl(b))
    ElseIf VarType(a) = VarType(b) Then
        SameValue = (StrComp(CStr(a), CStr(b), vbBinaryCompare) = 0)
    End If
End Function

Public Function PlainText(ByVal value As Variant) As String
    If IsError(value) Then
        PlainText = "[Excel error]"
    ElseIf IsNull(value) Or IsEmpty(value) Then
        PlainText = vbNullString
    ElseIf IsNumberValue(value) Then
        PlainText = Trim$(Str$(CDbl(value)))
    Else
        PlainText = CStr(value)
    End If
End Function

Public Function CleanField(ByVal value As Variant) As String
    CleanField = Replace(Replace(Replace(PlainText(value), vbTab, " "), vbCr, " "), vbLf, " ")
End Function

Private Function AuditUser() As String
    Dim source As String
    On Error Resume Next
    source = PlainText(SettingValue("LogUserSource"))
    On Error GoTo 0
    If source = "Generic" Then
        AuditUser = "Workbook editor"
    Else
        AuditUser = Environ$("USERNAME")
    End If
End Function

Private Function DateField(ByVal sheetName As String, ByVal field As String) As Boolean
    Dim names As String
    If field = "ReportDate" Or field = "ProgramStart" Then
        DateField = True
        Exit Function
    End If
    Select Case sheetName
        Case SH_PAPERS: names = "|IssueDate|AddedOn|"
        Case SH_CATALOG: names = "|LegalDate|FixedStart|FixedEnd|ImportedOn|"
        Case SH_EXECUTION
            names = "|PlannedStart|PlannedEnd|DecisionDue|OutcomeDate|StartDate|ClearedDate|DeliveredDate|ProofDue|ProofDate|"
        Case SH_BASELINE: names = "|AsOfDate|EnteredOn|"
        Case SH_KPIVALUES: names = "|Period|EnteredOn|"
        Case SH_CVIMPORT: names = "|Period|LoadedOn|"
        Case SH_REVIEWS: names = "|ReviewDate|"
        Case SH_EXCEPTIONS: names = "|Raised|Due|Closed|"
        Case SH_FIXEDDATES: names = "|Date|"
        Case SH_LASTSNAPSHOT, SH_SNAPSHOTS: names = "|SnapshotDate|"
        Case SH_LOG: names = "|Timestamp|"
    End Select
    If Len(field) > 0 Then DateField = (InStr(1, names, "|" & field & "|", vbBinaryCompare) > 0)
End Function

Public Function AuditText(ByVal value As Variant, ByVal sheetName As String, ByVal field As String) As String
    If DateField(sheetName, field) Then
        If ValidSerial(value, ThisWorkbook.Date1904) Then
            AuditText = Format$(SerialDate(value), "yyyy-mm-dd")
            Exit Function
        End If
    End If
    AuditText = PlainText(value)
End Function

Public Function LastContentRow(ByVal sheet As Worksheet) As Long
    Dim r As Range
    Set r = sheet.Cells.Find(What:="*", After:=sheet.Cells(1, 1), LookIn:=xlFormulas, _
             LookAt:=xlPart, SearchOrder:=xlByRows, SearchDirection:=xlPrevious, _
             MatchCase:=False, SearchFormat:=False)
    If Not r Is Nothing Then LastContentRow = r.Row
End Function

Public Function LastContentCol(ByVal sheet As Worksheet) As Long
    Dim r As Range
    Set r = sheet.Cells.Find(What:="*", After:=sheet.Cells(1, 1), LookIn:=xlFormulas, _
             LookAt:=xlPart, SearchOrder:=xlByColumns, SearchDirection:=xlPrevious, _
             MatchCase:=False, SearchFormat:=False)
    If Not r Is Nothing Then LastContentCol = r.Column
End Function

Public Function ContainsFormula(ByVal r As Range) As Boolean
    Dim v As Variant
    v = r.HasFormula
    If IsNull(v) Then
        ContainsFormula = True
    Else
        ContainsFormula = CBool(v)
    End If
End Function

Public Function BeginWork(ByVal sheetNames As Variant) As Object
    Dim state As Object, protections As Collection, p As Object, v As Variant
    Dim sheet As Worksheet, n As Long, d As String, cleanup As String
    Set state = Dict()
    Set protections = New Collection
    state.Add "Events", Application.EnableEvents
    state.Add "Screen", Application.ScreenUpdating
    state.Add "Calculation", Application.Calculation
    state.Add "Status", Application.StatusBar
    state.Add "Security", Application.AutomationSecurity
    state.Add "Busy", modLog.gLogBusy
    state.Add "Protections", protections
    On Error GoTo Failed
    modLog.gLogBusy = True
    Application.EnableEvents = False
    Application.ScreenUpdating = False
    Application.Calculation = xlCalculationManual
    Application.StatusBar = "Proof of Delivery is working."
    For Each v In sheetNames
        Set sheet = WS(CStr(v))
        Set p = Dict()
        p.Add "Sheet", sheet
        p.Add "Contents", sheet.ProtectContents
        p.Add "Drawings", sheet.ProtectDrawingObjects
        p.Add "Scenarios", sheet.ProtectScenarios
        p.Add "UIOnly", sheet.ProtectionMode
        p.Add "Selection", sheet.EnableSelection
        With sheet.Protection
            p.Add "FormatCells", .AllowFormattingCells
            p.Add "FormatColumns", .AllowFormattingColumns
            p.Add "FormatRows", .AllowFormattingRows
            p.Add "InsertColumns", .AllowInsertingColumns
            p.Add "InsertRows", .AllowInsertingRows
            p.Add "InsertLinks", .AllowInsertingHyperlinks
            p.Add "DeleteColumns", .AllowDeletingColumns
            p.Add "DeleteRows", .AllowDeletingRows
            p.Add "Sort", .AllowSorting
            p.Add "Filter", .AllowFiltering
            p.Add "Pivot", .AllowUsingPivotTables
        End With
        protections.Add p
        If sheet.ProtectContents Or sheet.ProtectDrawingObjects Or sheet.ProtectScenarios Then
            sheet.Unprotect Password:=vbNullString
        End If
    Next v
    Set BeginWork = state
    Exit Function
Failed:
    n = Err.Number
    d = Err.Description
    cleanup = EndWork(state)
    If Len(cleanup) > 0 Then d = d & " Restore: " & cleanup
    Err.Raise n, "BeginWork", d
End Function

Public Function EndWork(ByVal state As Object) As String
    Dim p As Variant, sheet As Worksheet, issues As String
    If state Is Nothing Then Exit Function
    On Error Resume Next
    For Each p In state("Protections")
        Err.Clear
        Set sheet = p("Sheet")
        If CBool(p("Contents")) Or CBool(p("Drawings")) Or CBool(p("Scenarios")) Then
            sheet.Protect Password:=vbNullString, DrawingObjects:=p("Drawings"), _
                Contents:=p("Contents"), Scenarios:=p("Scenarios"), _
                UserInterfaceOnly:=p("UIOnly"), AllowFormattingCells:=p("FormatCells"), _
                AllowFormattingColumns:=p("FormatColumns"), AllowFormattingRows:=p("FormatRows"), _
                AllowInsertingColumns:=p("InsertColumns"), AllowInsertingRows:=p("InsertRows"), _
                AllowInsertingHyperlinks:=p("InsertLinks"), AllowDeletingColumns:=p("DeleteColumns"), _
                AllowDeletingRows:=p("DeleteRows"), AllowSorting:=p("Sort"), _
                AllowFiltering:=p("Filter"), AllowUsingPivotTables:=p("Pivot")
        End If
        If Err.Number <> 0 Then issues = issues & sheet.Name & ": " & Err.Description & "; "
        Err.Clear
        sheet.EnableSelection = p("Selection")
        If Err.Number <> 0 Then issues = issues & "Selection: " & Err.Description & "; "
    Next p
    Err.Clear
    Application.AutomationSecurity = state("Security")
    If Err.Number <> 0 Then issues = issues & "AutomationSecurity; "
    Err.Clear
    Application.Calculation = state("Calculation")
    If Err.Number <> 0 Then issues = issues & "Calculation; "
    Err.Clear
    Application.StatusBar = state("Status")
    If Err.Number <> 0 Then issues = issues & "StatusBar; "
    Err.Clear
    Application.ScreenUpdating = state("Screen")
    If Err.Number <> 0 Then issues = issues & "ScreenUpdating; "
    Err.Clear
    modLog.gLogBusy = state("Busy")
    Application.EnableEvents = state("Events")
    If Err.Number <> 0 Then issues = issues & "EnableEvents; "
    On Error GoTo 0
    EndWork = issues
End Function

Public Sub CaptureArea(ByVal copies As Collection, ByVal area As Range)
    Dim item As Collection
    Set item = New Collection
    item.Add area, "Area"
    item.Add Matrix(area), "Values"
    copies.Add item
End Sub

Public Function RestoreAreas(ByVal copies As Collection) As String
    Dim item As Variant, r As Range, a As Variant, issues As String
    If copies Is Nothing Then Exit Function
    On Error Resume Next
    For Each item In copies
        Err.Clear
        Set r = item("Area")
        a = item("Values")
        WriteLiteral r, a
        If Err.Number <> 0 Then issues = issues & r.Parent.Name & ": " & Err.Description & "; "
    Next item
    On Error GoTo 0
    RestoreAreas = issues
End Function

Public Function LogEntry(ByVal action As String, ByVal sheetName As String, _
    ByVal address As String, ByVal id As String, ByVal field As String, _
    ByVal oldValue As Variant, ByVal newValue As Variant, Optional ByVal note As String = "") As Variant
    Dim a(1 To 10) As Variant
    a(1) = ExcelSerial(Now)
    a(2) = AuditUser()
    a(3) = action
    a(4) = sheetName
    a(5) = Left$(address, 32767)
    a(6) = id
    a(7) = field
    a(8) = Left$(AuditText(oldValue, sheetName, field), 32767)
    a(9) = Left$(AuditText(newValue, sheetName, field), 32767)
    a(10) = Left$(note, 32767)
    LogEntry = a
End Function

Public Function LogWriteArea(ByVal count As Long) As Range
    Dim area As Range, a As Variant, i As Long, last As Long
    If count < 1 Then Fail "A positive log count is required."
    RequireHeaders WS(SH_LOG), "Timestamp|User|Action|Sheet|Cell|ID|Field|OldValue|NewValue|Note"
    Set area = TableArea(SH_LOG, "Log", "Timestamp")
    a = Matrix(NamedRange("Log_Timestamp"))
    For i = UBound(a, 1) To 1 Step -1
        If Not IsBlank(a(i, 1)) Then
            last = i
            Exit For
        End If
    Next i
    If last + count > area.Rows.Count Then CapacityFail "Log has no append space. Ask the program office to archive and compact retained values."
    Set LogWriteArea = area.Rows(last + 1).Resize(count, area.Columns.Count)
End Function

Public Sub AppendLogRows(ByVal rows As Collection, Optional ByVal destination As Range = Nothing)
    Dim r As Range, a As Variant, entry As Variant, fields As Variant
    Dim h As Object, i As Long, j As Long
    If rows.Count = 0 Then Exit Sub
    If destination Is Nothing Then
        Set r = LogWriteArea(rows.Count)
    Else
        Set r = destination
    End If
    If r.Rows.Count <> rows.Count Or r.Parent.Name <> SH_LOG Then Fail "Invalid audit destination."
    If Not (r.Parent.Parent Is ThisWorkbook) Then Fail "Audit destination belongs to another workbook."
    Set h = Headers(WS(SH_LOG))
    fields = Split("Timestamp|User|Action|Sheet|Cell|ID|Field|OldValue|NewValue|Note", "|")
    ReDim a(1 To rows.Count, 1 To r.Columns.Count)
    For i = 1 To rows.Count
        entry = rows(i)
        For j = 0 To UBound(fields)
            a(i, h(fields(j))) = entry(j + 1)
        Next j
    Next i
    WriteLiteral r, a
End Sub

Public Sub WriteLiteral(ByVal area As Range, ByVal values As Variant)
    ' Leading apostrophes force literal text, including values starting with =, +, - or @.
    ' Excel removes this storage escape from Value2. Dates and numbers stay numeric.
    Dim a As Variant, i As Long, j As Long
    a = values
    For i = LBound(a, 1) To UBound(a, 1)
        For j = LBound(a, 2) To UBound(a, 2)
            If VarType(a(i, j)) = vbString Then
                If Len(a(i, j)) > 0 Then a(i, j) = "'" & a(i, j)
            End If
        Next j
    Next i
    area.Value2 = a
End Sub

Public Sub WriteLog(ByVal action As String, ByVal sheetName As String, _
    ByVal address As String, ByVal id As String, ByVal field As String, _
    ByVal oldValue As Variant, ByVal newValue As Variant, Optional ByVal note As String = "")
    Dim state As Object, entries As Collection, copies As Collection
    Dim n As Long, d As String, cleanup As String, destination As Range
    Set entries = New Collection
    Set copies = New Collection
    On Error GoTo Failed
    Set state = BeginWork(Array(SH_LOG))
    entries.Add LogEntry(action, sheetName, address, id, field, oldValue, newValue, note)
    Set destination = LogWriteArea(1)
    CaptureArea copies, destination
    AppendLogRows entries, destination
Done:
    cleanup = EndWork(state)
    If n <> 0 Then Err.Raise n, "WriteLog", d & cleanup
    If Len(cleanup) > 0 Then Fail "Could not restore the workbook state: " & cleanup
    Exit Sub
Failed:
    n = Err.Number
    d = Err.Description & " " & RestoreAreas(copies)
    GoTo Done
End Sub

Public Sub HandleError(ByVal context As String, ByVal number As Long, ByVal description As String)
    Dim logError As String
    If number = CAPACITY_ERROR Then
        MsgBox context & " stopped before writing." & vbCrLf & description, vbExclamation, "Proof of Delivery"
        Exit Sub
    End If
    On Error Resume Next
    WriteLog "Error", "", "", "", context, "", "", CStr(number) & ": " & description
    If Err.Number <> 0 Then logError = vbCrLf & "The error could not be logged: " & Err.Description
    On Error GoTo 0
    MsgBox context & " could not finish." & vbCrLf & description & logError, vbExclamation, "Proof of Delivery"
End Sub

Public Function IsURL(ByVal path As String) As Boolean
    IsURL = (InStr(1, path, "://", vbTextCompare) > 0)
End Function

Private Sub MakeFolderTree(ByVal path As String, ByVal fso As Object)
    Dim parent As String
    If fso.FolderExists(path) Then Exit Sub
    If fso.FileExists(path) Then Fail "A file uses the required folder path: " & path
    parent = fso.GetParentFolderName(path)
    If Len(parent) = 0 Or parent = path Then Fail "Folder is unavailable: " & path
    If Not fso.FolderExists(parent) Then MakeFolderTree parent, fso
    fso.CreateFolder path
End Sub

Public Function ResolveFolder(ByVal settingName As String, ByVal child As String) As String
    Dim fso As Object, shellObject As Object, path As String, base As String
    Dim fallback As Boolean, profile As String
    Set fso = CreateObject("Scripting.FileSystemObject")
    base = ThisWorkbook.Path
    path = Trim$(CStr(SettingValue(settingName)))
    fallback = (Len(base) = 0 Or IsURL(base) Or IsURL(path))
    If fallback Then
        base = vbNullString
        On Error Resume Next
        Set shellObject = CreateObject("WScript.Shell")
        If Not shellObject Is Nothing Then base = CStr(shellObject.SpecialFolders("MyDocuments"))
        On Error GoTo 0
        If Len(base) = 0 Then
            profile = Environ$("USERPROFILE")
            If Len(profile) = 0 Then Fail "The user's Documents folder could not be located."
            base = fso.BuildPath(profile, "Documents")
        End If
        path = fso.BuildPath(fso.BuildPath(base, "Proof of Delivery"), child)
        MsgBox "This workbook or its output path is online or has no local folder." & vbCrLf & _
            "Files will use: " & path, vbInformation, "Proof of Delivery"
    ElseIf Len(path) = 0 Then
        path = fso.BuildPath(base, child)
    ElseIf Left$(path, 2) <> "\\" And Mid$(path, 2, 2) <> ":\" Then
        If InStr(path, ":") > 0 Then Fail "Use a full local folder path or a relative folder name."
        path = fso.BuildPath(base, path)
    End If
    path = fso.GetAbsolutePathName(path)
    MakeFolderTree path, fso
    ResolveFolder = path
End Function

Public Function SaveImportBackup() As String
    Dim fso As Object, path As String
    If ThisWorkbook.FileFormat <> xlOpenXMLWorkbookMacroEnabled Then
        Fail "Save this workbook as an .xlsm file before importing."
    End If
    If Len(ThisWorkbook.Path) = 0 Or ThisWorkbook.ReadOnly Then Fail "Save a writable .xlsm copy before importing."
    Set fso = CreateObject("Scripting.FileSystemObject")
    path = fso.BuildPath(ResolveFolder("BackupFolder", "Backups"), _
                        "ProofOfDelivery_" & Format$(Now, "yyyy-mm-dd_hhnnss") & ".xlsm")
    If fso.FileExists(path) Then Fail "A backup already exists for this second. Retry after the clock advances."
    ThisWorkbook.SaveCopyAs path
    If Not fso.FileExists(path) Then Fail "The backup file was not created."
    If fso.GetFile(path).Size = 0 Then Fail "The backup file is empty."
    SaveImportBackup = path
End Function

Public Function APDate(ByVal value As Date) As String
    Dim months As Variant
    months = Split("Jan.|Feb.|March|April|May|June|July|Aug.|Sept.|Oct.|Nov.|Dec.", "|")
    APDate = months(Month(value) - 1) & " " & CStr(Day(value)) & ", " & CStr(Year(value))
End Function

Public Function EnglishMonth(ByVal value As Date) As String
    Dim months As Variant
    months = Split("January|February|March|April|May|June|July|August|September|October|November|December", "|")
    EnglishMonth = months(Month(value) - 1) & " " & CStr(Year(value))
End Function
