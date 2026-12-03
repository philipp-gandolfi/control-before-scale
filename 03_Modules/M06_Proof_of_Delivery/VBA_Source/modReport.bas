Attribute VB_Name = "modReport"
Option Explicit
' Purpose: export Cockpit PDF and UTF-8 brief, then display a draft. Version 1.0; delivery v2, contract 1.1.
' Dependencies: modUtil; late-bound FSO, ADODB.Stream and classic Outlook.

Public Sub POD_MonthlyReport()
    Dim state As Object, fso As Object, copies As Collection, entries As Collection
    Dim folder As String, pdf As String, txt As String, tempPDF As String, tempTXT As String
    Dim oldPDF As String, oldTXT As String, brief As String, reportDate As Date
    Dim movedPDF As Boolean, movedTXT As Boolean, promotedPDF As Boolean, promotedTXT As Boolean
    Dim complete As Boolean, touched As Boolean
    Dim n As Long, d As String, cleanup As String, logArea As Range
    Dim cockpit As Worksheet, outlookDetail As String
    If modLog.gLogBusy Then Exit Sub
    Set copies = New Collection
    Set entries = New Collection
    On Error GoTo Failed
    Set state = BeginWork(Array(SH_COCKPIT, SH_LOG))
    Set cockpit = WS(SH_COCKPIT)
    reportDate = SerialDate(SettingValue("ReportDate"))
    Application.Calculate
    brief = BuildBrief()
    Set fso = CreateObject("Scripting.FileSystemObject")
    folder = ResolveFolder("ReportFolder", "Reports")
    pdf = fso.BuildPath(folder, "POD_Cockpit_" & Format$(reportDate, "yyyy-mm-dd") & ".pdf")
    txt = fso.BuildPath(folder, "POD_Brief_Input_" & Format$(reportDate, "yyyy-mm-dd") & ".txt")
    If fso.FileExists(pdf) Or fso.FileExists(txt) Then
        If MsgBox("Report files already exist for " & APDate(reportDate) & "." & vbCrLf & _
            "Replace both files?", vbQuestion + vbYesNo + vbDefaultButton2, "Proof of Delivery") <> vbYes Then GoTo Done
    End If
    Set logArea = LogWriteArea(1)
    CaptureArea copies, logArea
    tempPDF = fso.BuildPath(folder, fso.GetTempName & ".pdf")
    tempTXT = fso.BuildPath(folder, fso.GetTempName & ".txt")
    oldPDF = fso.BuildPath(folder, fso.GetTempName & ".previous.pdf")
    oldTXT = fso.BuildPath(folder, fso.GetTempName & ".previous.txt")
    cockpit.ExportAsFixedFormat Type:=xlTypePDF, Filename:=tempPDF, Quality:=xlQualityStandard, _
        IncludeDocProperties:=True, IgnorePrintAreas:=False, OpenAfterPublish:=False
    WriteUTF8 tempTXT, brief
    If Not fso.FileExists(tempPDF) Or Not fso.FileExists(tempTXT) Then Fail "One or both report files were not created."
    If fso.GetFile(tempPDF).Size = 0 Or fso.GetFile(tempTXT).Size = 0 Then Fail "One or both report files are empty."
    If fso.FileExists(pdf) Then
        fso.MoveFile pdf, oldPDF
        movedPDF = True
    End If
    If fso.FileExists(txt) Then
        fso.MoveFile txt, oldTXT
        movedTXT = True
    End If
    fso.MoveFile tempPDF, pdf
    promotedPDF = True
    fso.MoveFile tempTXT, txt
    promotedTXT = True
    entries.Add LogEntry("Report", SH_COCKPIT, "", "", "ReportDate", "", ExcelSerial(reportDate), _
                        "Created PDF and UTF-8 brief. Folder: " & folder)
    touched = True
    AppendLogRows entries, logArea
    touched = False
    complete = True
    ' Once both files and the audit row exist, removal of temporary copies is best effort.
    DeleteTemporary fso, oldPDF
    DeleteTemporary fso, oldTXT
Done:
    cleanup = EndWork(state)
    Set state = Nothing
    If n <> 0 Then
        HandleError "Create a monthly report", n, d & cleanup
    ElseIf Len(cleanup) > 0 Then
        HandleError "Restore state after report", 0, cleanup
    ElseIf complete Then
        If TryOutlook(reportDate, pdf, txt, outlookDetail) Then
            MsgBox "The report files are ready. An Outlook draft is open with both attachments." & vbCrLf & _
                   "Add recipients and review it. Folder: " & folder, vbInformation, "Proof of Delivery"
        Else
            OpenOutputFolder folder
            MsgBox "The report files are ready. Outlook could not display a draft." & vbCrLf & _
                "Open your mail app and attach both files from: " & folder & vbCrLf & _
                outlookDetail, vbInformation, "Proof of Delivery"
        End If
    End If
    Exit Sub
Failed:
    n = Err.Number
    d = Err.Description
    If touched Then d = d & " Log rollback: " & RestoreAreas(copies)
    If Not fso Is Nothing Then
        On Error Resume Next
        If promotedPDF Then fso.DeleteFile pdf, True
        If promotedTXT Then fso.DeleteFile txt, True
        If movedPDF Then fso.MoveFile oldPDF, pdf
        If movedTXT Then fso.MoveFile oldTXT, txt
        If Err.Number <> 0 Then d = d & " File rollback needs attention: " & Err.Description & ". Folder: " & folder
        On Error GoTo 0
        DeleteTemporary fso, tempPDF
        DeleteTemporary fso, tempTXT
    End If
    GoTo Done
End Sub

Private Function BuildBrief() As String
    Dim names As Object, nm As Name, r As Range, top As Range, a As Variant
    Dim shortName As String, cut As Long, keys As Variant, swap As Variant
    Dim i As Long, j As Long, result As String, value As String
    Set names = Dict()
    result = "OrgName" & vbTab & CleanField(SettingValue("OrgName")) & vbCrLf
    For Each nm In ThisWorkbook.Names
        shortName = nm.Name
        cut = InStrRev(shortName, "!")
        If cut > 0 Then shortName = Mid$(shortName, cut + 1)
        If Left$(shortName, 3) = "ck_" And shortName <> "ck_ButtonArea" Then
            Set r = Nothing
            On Error Resume Next
            Set r = nm.RefersToRange
            On Error GoTo 0
            If Not r Is Nothing Then
                If Not (r.Parent.Parent Is ThisWorkbook) Then Fail "Cockpit export contains an external range."
                If r.Parent.Name <> SH_COCKPIT Then Fail "Cockpit export name points to another sheet: " & shortName & "."
                If shortName = "ck_TopLate" Then
                    If Not top Is Nothing Then Fail "Duplicate ck_TopLate names. Use workbook scope."
                    If r.Areas.Count <> 1 Or r.Rows.Count <> 5 Or r.Columns.Count <> 4 Then Fail "ck_TopLate must have five rows and four columns."
                    Set top = r
                ElseIf r.CountLarge = 1 Then
                    If names.Exists(shortName) Then Fail "Duplicate Cockpit export name: " & shortName & "."
                    a = Matrix(r)
                    If shortName = "ck_ReportDate" Or shortName = "ck_ProgramStart" Then
                        If IsBlank(a(1, 1)) Then
                            value = ""
                        Else
                            value = APDate(SerialDate(a(1, 1)))
                        End If
                    Else
                        value = CleanField(a(1, 1))
                    End If
                    names.Add shortName, value
                End If
            End If
        End If
    Next nm
    If names.Count = 0 Then Fail "No single-cell ck_ names were found."
    If top Is Nothing Then Fail "Missing ck_TopLate range."
    keys = names.Keys
    For i = LBound(keys) To UBound(keys) - 1
        For j = i + 1 To UBound(keys)
            If StrComp(CStr(keys(i)), CStr(keys(j)), vbBinaryCompare) > 0 Then
                swap = keys(i): keys(i) = keys(j): keys(j) = swap
            End If
        Next j
    Next i
    For i = LBound(keys) To UBound(keys)
        result = result & CStr(keys(i)) & vbTab & CStr(names(keys(i))) & vbCrLf
    Next i
    result = result & "ck_TopLate" & vbTab & "ID" & vbTab & "Title" & vbTab & "OwnerRole" & vbTab & "DaysLate" & vbCrLf
    a = Matrix(top)
    For i = 1 To UBound(a, 1)
        result = result & "ck_TopLate"
        For j = 1 To UBound(a, 2)
            result = result & vbTab & CleanField(a(i, j))
        Next j
        result = result & vbCrLf
    Next i
    BuildBrief = result
End Function

Private Sub WriteUTF8(ByVal path As String, ByVal content As String)
    Dim stream As Object, n As Long, d As String
    On Error GoTo Failed
    Set stream = CreateObject("ADODB.Stream")
    stream.Type = 2
    stream.Charset = "utf-8"
    stream.Open
    stream.WriteText content
    stream.SaveToFile path, 2
    stream.Close
    Exit Sub
Failed:
    n = Err.Number
    d = Err.Description
    On Error Resume Next
    If Not stream Is Nothing Then stream.Close
    On Error GoTo 0
    Err.Raise n, "WriteUTF8", d
End Sub

Private Function TryOutlook(ByVal reportDate As Date, ByVal pdf As String, _
                            ByVal txt As String, ByRef detail As String) As Boolean
    Dim outlookApp As Object, mail As Object
    On Error GoTo Unavailable
    Set outlookApp = CreateObject("Outlook.Application")
    Set mail = outlookApp.CreateItem(0)
    With mail
        .To = ""
        .CC = ""
        .BCC = ""
        .Subject = "Proof of Delivery: monthly report " & EnglishMonth(reportDate)
        .Body = "The Cockpit and brief input are attached for " & APDate(reportDate) & "." & vbCrLf & _
                "Review the files and add recipients before sending."
        .Attachments.Add pdf
        .Attachments.Add txt
        .Display
    End With
    TryOutlook = True
    Exit Function
Unavailable:
    detail = "Classic Outlook automation is unavailable: " & Err.Description
    On Error Resume Next
    If Not mail Is Nothing Then mail.Close 1
    On Error GoTo 0
End Function

Private Sub OpenOutputFolder(ByVal folder As String)
    On Error Resume Next
    ThisWorkbook.FollowHyperlink Address:=folder, NewWindow:=True
    On Error GoTo 0
End Sub

Private Sub DeleteTemporary(ByVal fso As Object, ByVal path As String)
    On Error Resume Next
    If Len(path) > 0 Then
        If fso.FileExists(path) Then fso.DeleteFile path, True
    End If
    On Error GoTo 0
End Sub
