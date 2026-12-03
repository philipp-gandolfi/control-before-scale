Attribute VB_Name = "modCV_UI"
Option Compare Database
Option Explicit

' CargoVault - forms built by code (Control Panel, Settings, Review import results, Prepare, Release)
' and the click handler behind every button. Buttons call =CV_Click("...") directly; no form modules.

Private Const TW As Long = 1440   ' twips per inch

' ---------------------------------------------------------------- click handler
Public Function CV_Click(ByVal action As String) As Boolean
    Dim rid As String, f As Form, src(1 To 6) As Variant, k As Long, p As Variant, prop As Variant
    On Error GoTo Fail
    Select Case action
    Case "Import": CV_ImportNewFiles
    Case "Review": DoCmd.OpenForm "frmImportResults"
    Case "Prepare": DoCmd.OpenForm "frmPrepare"
    Case "Release": DoCmd.OpenForm "frmRelease"
    Case "Export"
        rid = PickReleased("Export Claude Pack")
        If Len(rid) > 0 Then CV_ExportClaudePack rid
    Case "Archive"
        rid = PickReleased("Write archive copy")
        If Len(rid) > 0 Then CV_WriteArchiveCopy rid
    Case "Settings": DoCmd.OpenForm "frmSettings"
    Case "Help": CV_Help
    Case "SavePaths"
        Set f = Forms("frmSettings")
        CV_SetLocal "PathData", Nz(f!txtData, ""): CV_SetLocal "PathInbox", Nz(f!txtInbox, "")
        CV_SetLocal "PathArchive", Nz(f!txtArchive, ""): CV_SetLocal "PathOutput", Nz(f!txtOutput, "")
        CV_EnsureFolder Nz(f!txtInbox, ""): CV_EnsureFolder Nz(f!txtArchive, ""): CV_EnsureFolder Nz(f!txtOutput, "")
        MsgBox "Paths saved.", vbInformation, "Settings"
    Case "CreateModel": CV_CreateModelDataFile
    Case "CreateLive": CV_CreateLiveDataFile
    Case "Connect": CV_ConnectDataFile
    Case "TradeLanes": CV_TradeLanes
    Case "Targets": CV_Targets
    Case "Decisions": CV_Decisions
    Case "Propose"
        Set f = Forms("frmPrepare")
        p = Nz(f!txtPeriod, "")
        If Not CV_Matches(CStr(p), "^20\d{2}(0[1-9]|1[0-2])$") Then MsgBox "Enter the period as YYYYMM, for example 202610.", vbExclamation: Exit Function
        prop = CV_ProposeSources(CLng(p))
        For k = 1 To 6
            f.Controls("cboE0" & k).Requery
            If prop(k) > 0 Then f.Controls("cboE0" & k) = prop(k) Else f.Controls("cboE0" & k) = Null
        Next k
    Case "PrepareDraft"
        Set f = Forms("frmPrepare")
        p = Nz(f!txtPeriod, "")
        If Not CV_Matches(CStr(p), "^20\d{2}(0[1-9]|1[0-2])$") Then MsgBox "Enter the period as YYYYMM, for example 202610.", vbExclamation: Exit Function
        For k = 1 To 6: src(k) = Nz(f.Controls("cboE0" & k), 0): Next k
        rid = CV_PrepareReport(CLng(p), src)
        If Len(rid) > 0 Then CV_SetLocal "LastDraft", rid
    Case "PrintDraft"
        rid = CV_GetLocal("LastDraft")
        If Len(rid) = 0 Then rid = Nz(DMax("ReportID", "tblReport", "Status='Draft'"), "")
        If Len(rid) > 0 Then CV_PrintDraftReviewSheet rid Else MsgBox "No draft yet.", vbInformation
    Case "DoRelease"
        Set f = Forms("frmRelease")
        If IsNull(f!cboReport) Then MsgBox "Choose a draft.", vbExclamation: Exit Function
        If CV_ReleaseReport(f!cboReport, Nz(f!txtCFO, ""), Nz(f!txtNote, ""), Nz(f!txtReason, "")) Then
            f!cboReport.Requery: f!cboReport = Null
        End If
    Case "CloseError"
        Set f = Forms("frmImportResults")
        If IsNull(f!lstFiles) Then MsgBox "Select a file first.", vbExclamation: Exit Function
        CV_CloseOpenError CLng(f!lstFiles)
        f!lstFiles.Requery
    Case "OpenOnly"
        Set f = Forms("frmImportResults")
        f!lstFiles.RowSource = ImportListSql(True): f!lstFiles.Requery
    Case "ShowAll"
        Set f = Forms("frmImportResults")
        f!lstFiles.RowSource = ImportListSql(False): f!lstFiles.Requery
    Case "OpenRejections"
        CV_EnsureFolder CV_Path("Output") & "Rejections"
        Application.FollowHyperlink CV_Path("Output") & "Rejections"
    End Select
    CV_RefreshPanel
    CV_Click = True
    Exit Function
Fail:
    MsgBox "Something went wrong: " & Err.Description, vbExclamation, "CargoVault"
End Function

Private Function PickReleased(ByVal title As String) As String
    Dim latest As Variant, s As String
    latest = DMax("ReportID", "tblReport", "Status='Released'")
    If IsNull(latest) Then MsgBox "No report has been released yet.", vbInformation, title: Exit Function
    s = InputBox("Released report ID:", title, latest)
    If Len(s) > 0 Then
        If Nz(DLookup("Status", "tblReport", "ReportID='" & Q(s) & "'"), "") <> "Released" Then
            MsgBox s & " is not a released report.", vbExclamation, title: Exit Function
        End If
    End If
    PickReleased = s
End Function

Public Function CV_Status(ByVal item As String) As String
    Dim v As Variant
    On Error GoTo NoData
    Select Case item
    Case "DataClass": CV_Status = CV_Get("DataClass", "(no data file)")
    Case "DataFile": CV_Status = CV_GetLocal("DataFile", "(none)")
    Case "LastImport"
        v = DMax("ImportedAt", "tblImportFile", "Status='Accepted'")
        If IsNull(v) Then CV_Status = "none" Else CV_Status = Format$(v, "yyyy\-mm\-dd hh\:nn")
    Case "OpenErrors": CV_Status = CStr(DCount("*", "tblImportFile", "IsOpenError=True"))
    Case "LatestDraft": CV_Status = Nz(DMax("ReportID", "tblReport", "Status='Draft'"), "none")
    Case "LatestReleased": CV_Status = Nz(DMax("ReportID", "tblReport", "Status='Released'"), "none")
    End Select
    Exit Function
NoData:
    CV_Status = "(no data file)"
End Function

Public Function CV_RefreshPanel() As Boolean
    On Error Resume Next
    If CurrentProject.AllForms("frmControlPanel").IsLoaded Then Forms("frmControlPanel").Recalc
    CV_RefreshPanel = True
End Function

Public Function CV_LoadSettings() As Boolean
    Dim f As Form
    On Error Resume Next
    Set f = Forms("frmSettings")
    f!txtData = CV_GetLocal("PathData"): f!txtInbox = CV_GetLocal("PathInbox")
    f!txtArchive = CV_GetLocal("PathArchive"): f!txtOutput = CV_GetLocal("PathOutput")
    CV_LoadSettings = True
End Function

Private Function ImportListSql(ByVal openOnly As Boolean) As String
    ImportListSql = "SELECT FileID, FileName, Status, Code, IIf(IsOpenError,'Open','') AS OpenError, Message FROM tblImportFile " & _
                    IIf(openOnly, "WHERE IsOpenError=True ", "") & "ORDER BY FileID DESC"
End Function

' ---------------------------------------------------------------- help
Public Sub CV_Help()
    Dim h As String, codes As Variant, c As Variant, path As String
    codes = Array("IMP-001", "IMP-002", "IMP-003", "IMP-004", "IMP-005", "IMP-006", "IMP-007", "IMP-008", "IMP-009", "IMP-010", _
                  "IMP-011", "IMP-012", "IMP-013", "IMP-014", "REP-001", "REP-002", "REP-003", "REP-004", "REP-005", "REP-006", "REP-007", _
                  "DQ-101", "DQ-102", "DQ-103", "DQ-104", "DQ-105", "BX-201", "BX-202", "BX-203", "BX-204")
    h = "<!DOCTYPE html><html><head><meta charset=""utf-8""><title>CargoVault help</title><style>body{font-family:Arial,sans-serif;" & _
        "font-size:10pt;color:#15222E;margin:18mm}h1{color:#183650}table{border-collapse:collapse}td,th{border-bottom:1px solid #D3DCE5;" & _
        "padding:3pt 6pt;text-align:left}th{background:#F2F6FA}</style></head><body><h1>CargoVault help</h1>" & _
        "<p>How to use the routine: <b>02_Field_Guide.md</b>. Installation, the MODEL rehearsal and the pilot tests: " & _
        "<b>04_Implementation_and_Pilot_Test_Guide.md</b>. Both are in the package folder.</p>" & _
        "<p>Data file: " & CV_GetLocal("DataFile", "(none)") & "<br>Inbox: " & CV_Path("Inbox") & "<br>Archive: " & CV_Path("Archive") & _
        "<br>Output: " & CV_Path("Output") & "</p><table><tr><th>Code</th><th>Message</th><th>What to do</th></tr>"
    For Each c In codes
        h = h & "<tr><td>" & c & "</td><td>" & CV_Msg(CStr(c)) & "</td><td>" & CV_MsgTodo(CStr(c)) & "</td></tr>"
    Next c
    h = h & "</table></body></html>"
    path = Environ$("TEMP") & "\CargoVault_Help.html"
    CV_WriteUtf8 path, h
    CV_OpenFile path
End Sub

' ---------------------------------------------------------------- building the forms
Public Sub CV_BuildForms()
    BuildControlPanel
    BuildSettings
    BuildImportResults
    BuildPrepare
    BuildRelease
End Sub

Private Function NewForm(ByVal caption As String, ByVal widthIn As Double, ByVal heightIn As Double) As Form
    Dim f As Form
    Set f = CreateForm()
    f.Caption = caption
    f.RecordSelectors = False
    f.NavigationButtons = False
    f.DividingLines = False
    f.ScrollBars = 0
    f.AutoCenter = True
    f.Width = widthIn * TW
    f.Section(acDetail).Height = heightIn * TW
    f.Section(acDetail).BackColor = RGB(242, 246, 250)
    Set NewForm = f
End Function

Private Sub SaveAs(ByVal f As Form, ByVal name As String)
    Dim tmp As String
    tmp = f.Name
    DoCmd.Close acForm, tmp, acSaveYes
    On Error Resume Next
    DoCmd.Close acForm, name, acSaveNo     ' an open form cannot be replaced
    DoCmd.DeleteObject acForm, name
    On Error GoTo 0
    DoCmd.Rename name, acForm, tmp
End Sub

Private Function Lbl(ByVal f As Form, ByVal text As String, ByVal x As Double, ByVal y As Double, ByVal w As Double, _
                     Optional ByVal size As Integer = 9, Optional ByVal bold As Boolean = False, Optional ByVal color As Long = -1) As Control
    Dim c As Control
    Set c = CreateControl(f.Name, acLabel, acDetail, , , x * TW, y * TW, w * TW, 0.26 * TW * size / 9)
    c.Caption = text
    c.FontSize = size
    c.FontBold = bold
    c.FontName = "Arial"
    If color = -1 Then c.ForeColor = RGB(21, 34, 46) Else c.ForeColor = color
    Set Lbl = c
End Function

Private Function Btn(ByVal f As Form, ByVal caption As String, ByVal action As String, ByVal x As Double, ByVal y As Double, _
                     ByVal w As Double, Optional ByVal h As Double = 0.32) As Control
    Dim c As Control
    Set c = CreateControl(f.Name, acCommandButton, acDetail, , , x * TW, y * TW, w * TW, h * TW)
    c.Caption = caption
    c.OnClick = "=CV_Click(""" & action & """)"
    c.FontName = "Arial"
    c.FontSize = 9
    Set Btn = c
End Function

Private Function Txt(ByVal f As Form, ByVal name As String, ByVal x As Double, ByVal y As Double, ByVal w As Double, _
                     Optional ByVal source As String = "", Optional ByVal locked As Boolean = False) As Control
    Dim c As Control
    Set c = CreateControl(f.Name, acTextBox, acDetail, , , x * TW, y * TW, w * TW, 0.26 * TW)
    c.Name = name
    If Len(source) > 0 Then c.ControlSource = source
    c.Locked = locked
    c.FontName = "Arial"
    c.FontSize = 9
    Set Txt = c
End Function

Private Function Cbo(ByVal f As Form, ByVal name As String, ByVal x As Double, ByVal y As Double, ByVal w As Double, _
                     ByVal rowSource As String, ByVal colCount As Integer, ByVal widths As String) As Control
    Dim c As Control
    Set c = CreateControl(f.Name, acComboBox, acDetail, , , x * TW, y * TW, w * TW, 0.26 * TW)
    c.Name = name
    c.RowSourceType = "Table/Query"
    c.RowSource = rowSource
    c.ColumnCount = colCount
    c.BoundColumn = 1
    c.ColumnWidths = widths
    c.ListWidth = w * TW
    c.LimitToList = True
    c.FontName = "Arial"
    c.FontSize = 9
    Set Cbo = c
End Function

Private Sub BuildControlPanel()
    Dim f As Form, items As Variant, i As Long, navy As Long, slate As Long
    navy = RGB(24, 54, 80): slate = RGB(86, 103, 122)
    Set f = NewForm("CargoVault", 6.6, 4.4)
    Lbl f, "CargoVault", 0.3, 0.2, 3, 18, True, navy
    Lbl f, "Every Number Has a Home", 0.3, 0.62, 3, 9, False, slate
    items = Array("Import new files", "Import", "Review import results", "Review", "Prepare monthly report", "Prepare", _
                  "Release monthly report", "Release", "Export Claude Pack", "Export", "Write archive copy", "Archive")
    For i = 0 To 5
        Btn f, (i + 1) & "  " & items(i * 2), CStr(items(i * 2 + 1)), 0.3, 1.05 + i * 0.42, 2.6
    Next i
    Btn f, "Settings", "Settings", 0.3, 3.75, 1.25, 0.28
    Btn f, "Help", "Help", 1.65, 3.75, 1.25, 0.28
    Lbl f, "Status", 3.3, 1.05, 2.8, 10, True, navy
    items = Array("Data class", "DataClass", "Last accepted import", "LastImport", "Open errors", "OpenErrors", _
                  "Latest draft", "LatestDraft", "Latest released report", "LatestReleased")
    For i = 0 To 4
        Lbl f, CStr(items(i * 2)), 3.3, 1.45 + i * 0.42, 1.6, 8, False, slate
        Txt f, "txtStatus" & i, 4.9, 1.45 + i * 0.42, 1.5, "=CV_Status(""" & items(i * 2 + 1) & """)", True
    Next i
    f.OnActivate = "=CV_RefreshPanel()"
    SaveAs f, "frmControlPanel"
End Sub

Private Sub BuildSettings()
    Dim f As Form, navy As Long, slate As Long, items As Variant, i As Long
    navy = RGB(24, 54, 80): slate = RGB(86, 103, 122)
    Set f = NewForm("Settings", 7.4, 4.6)
    Lbl f, "Settings", 0.3, 0.2, 3, 14, True, navy
    items = Array("Data folder (file server)", "txtData", "Inbox", "txtInbox", "Archive", "txtArchive", "Output", "txtOutput")
    For i = 0 To 3
        Lbl f, CStr(items(i * 2)), 0.3, 0.75 + i * 0.38, 1.8, 9, False, slate
        Txt f, CStr(items(i * 2 + 1)), 2.1, 0.75 + i * 0.38, 4.9
    Next i
    Btn f, "Save paths", "SavePaths", 2.1, 2.3, 1.6
    Lbl f, "Data file", 0.3, 2.85, 1.8, 9, False, slate
    Txt f, "txtFile", 2.1, 2.85, 4.9, "=CV_Status(""DataFile"") & ""  ("" & CV_Status(""DataClass"") & "")""", True
    Btn f, "Create a MODEL data file", "CreateModel", 0.3, 3.35, 2.2
    Btn f, "Create a LIVE data file", "CreateLive", 2.6, 3.35, 2.2
    Btn f, "Connect to a data file", "Connect", 4.9, 3.35, 2.1
    Btn f, "Trade lanes", "TradeLanes", 0.3, 3.85, 2.2
    Btn f, "Targets", "Targets", 2.6, 3.85, 2.2
    Btn f, "Decisions", "Decisions", 4.9, 3.85, 2.1
    f.OnLoad = "=CV_LoadSettings()"
    SaveAs f, "frmSettings"
End Sub

Private Sub BuildImportResults()
    Dim f As Form, c As Control
    Set f = NewForm("Review import results", 9.6, 5.4)
    Lbl f, "Review import results", 0.3, 0.2, 4, 14, True, RGB(24, 54, 80)
    Set c = CreateControl(f.Name, acListBox, acDetail, , , 0.3 * TW, 0.7 * TW, 9 * TW, 3.9 * TW)
    c.Name = "lstFiles"
    c.RowSourceType = "Table/Query"
    c.RowSource = ImportListSql(False)
    c.ColumnCount = 6
    c.ColumnHeads = True
    c.BoundColumn = 1
    c.ColumnWidths = "0;" & CStr(3.4 * TW) & ";" & CStr(0.8 * TW) & ";" & CStr(0.75 * TW) & ";" & CStr(0.6 * TW) & ";" & CStr(3.4 * TW)
    c.FontName = "Arial"
    c.FontSize = 8
    Btn f, "Close the selected error with a note", "CloseError", 0.3, 4.8, 3
    Btn f, "Show open errors only", "OpenOnly", 3.45, 4.8, 1.9
    Btn f, "Show all", "ShowAll", 5.45, 4.8, 1.2
    Btn f, "Open the Rejections folder", "OpenRejections", 6.75, 4.8, 2.55
    SaveAs f, "frmImportResults"
End Sub

Private Sub BuildPrepare()
    Dim f As Form, names As Variant, i As Long, slate As Long
    slate = RGB(86, 103, 122)
    Set f = NewForm("Prepare monthly report", 8.2, 4.7)
    Lbl f, "Prepare monthly report", 0.3, 0.2, 4, 14, True, RGB(24, 54, 80)
    Lbl f, "Period (YYYYMM)", 0.3, 0.75, 1.8, 9, False, slate
    Txt f, "txtPeriod", 2.1, 0.75, 1.2
    Btn f, "Propose sources", "Propose", 3.5, 0.72, 1.8
    names = Array("Shipments (E01)", "Finance (E02)", "Receivables (E03)", "Job status (E04)", "Unbilled (E05)", "Customers (E06)")
    For i = 1 To 6
        Lbl f, CStr(names(i - 1)), 0.3, 1.2 + (i - 1) * 0.38, 1.8, 9, False, slate
        Cbo f, "cboE0" & i, 2.1, 1.2 + (i - 1) * 0.38, 5.8, _
            "SELECT FileID, FileName FROM tblImportFile WHERE Kind='E0" & i & "' AND Status='Accepted' ORDER BY SourceAsOfUTC DESC", 2, "0;" & CStr(5.6 * TW)
    Next i
    Btn f, "Prepare draft", "PrepareDraft", 2.1, 3.65, 1.8
    Btn f, "Print draft review sheet", "PrintDraft", 4.1, 3.65, 2.3
    Lbl f, "The Cockpit never shows a draft. Release follows in Release monthly report.", 0.3, 4.2, 7.5, 8, False, slate
    SaveAs f, "frmPrepare"
End Sub

Private Sub BuildRelease()
    Dim f As Form, slate As Long
    slate = RGB(86, 103, 122)
    Set f = NewForm("Release monthly report", 7.4, 3.9)
    Lbl f, "Release monthly report", 0.3, 0.2, 4, 14, True, RGB(24, 54, 80)
    Lbl f, "Draft", 0.3, 0.75, 1.8, 9, False, slate
    Cbo f, "cboReport", 2.1, 0.75, 2, "SELECT ReportID FROM tblReport WHERE Status='Draft' ORDER BY ReportID", 1, CStr(2 * TW)
    Lbl f, "CFO name", 0.3, 1.15, 1.8, 9, False, slate
    Txt f, "txtCFO", 2.1, 1.15, 4.9
    Lbl f, "Release note", 0.3, 1.55, 1.8, 9, False, slate
    Txt f, "txtNote", 2.1, 1.55, 4.9
    Lbl f, "Reason (corrections only)", 0.3, 1.95, 1.8, 9, False, slate
    Txt f, "txtReason", 2.1, 1.95, 4.9
    Btn f, "Release", "DoRelease", 2.1, 2.5, 1.6
    Lbl f, "A released report is frozen. A correction becomes a new report with its own ID and needs a reason.", 0.3, 3.1, 6.8, 8, False, slate
    SaveAs f, "frmRelease"
End Sub
