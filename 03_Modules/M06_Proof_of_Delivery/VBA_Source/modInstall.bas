Attribute VB_Name = "modInstall"
Option Explicit
' Purpose: install or remove named Cockpit shape buttons. Version 1.0; delivery v2, contract 1.1.
' Dependencies: modUtil; ck_ButtonArea on Cockpit. No ActiveX controls.

Public Sub POD_InstallButtons()
    ChangeButtons True
End Sub

Public Sub POD_UninstallButtons()
    ChangeButtons False
End Sub

Private Sub ChangeButtons(ByVal install As Boolean)
    Dim state As Object, cockpit As Worksheet, area As Range, button As Shape
    Dim names As Variant, labels As Variant, actions As Variant
    Dim i As Long, width As Double, height As Double, gap As Double
    Dim entries As Collection, copies As Collection, logArea As Range
    Dim n As Long, d As String, cleanup As String, note As String, touchedLog As Boolean
    If modLog.gLogBusy Then Exit Sub
    Set entries = New Collection
    Set copies = New Collection
    On Error GoTo Failed
    Set state = BeginWork(Array(SH_COCKPIT, SH_LOG))
    Set cockpit = WS(SH_COCKPIT)
    Set logArea = LogWriteArea(1)
    CaptureArea copies, logArea
    If install Then
        Set area = NamedRange("ck_ButtonArea")
        If area.Parent.Name <> SH_COCKPIT Then Fail "ck_ButtonArea must be on Cockpit."
        gap = 8
        width = (area.Width - 2 * gap) / 3
        height = area.Height
        If height > 30 Then height = 30
        If width < 80 Or height < 20 Then Fail "ck_ButtonArea needs room for three buttons at least 80 points wide and 20 points high."
        names = Array("btnPOD_Import", "btnPOD_Snapshot", "btnPOD_Report")
        labels = Array("Import manifest", "Take snapshot", "Monthly report")
        actions = Array("POD_ImportManifest", "POD_TakeSnapshot", "POD_MonthlyReport")
        For i = 0 To 2
            Set button = Nothing
            On Error Resume Next
            Set button = cockpit.Shapes(CStr(names(i)))
            On Error GoTo Failed
            If button Is Nothing Then
                Set button = cockpit.Shapes.AddShape(5, area.Left + i * (width + gap), area.Top, width, height)
                button.Name = CStr(names(i))
            End If
            With button
                .Left = area.Left + i * (width + gap)
                .Top = area.Top
                .Width = width
                .Height = height
                .Placement = xlFreeFloating
                .Locked = True
                .Fill.Solid
                .Fill.ForeColor.RGB = RGB(24, 54, 80)
                .Line.Visible = 0
                .OnAction = "'" & Replace(ThisWorkbook.Name, "'", "''") & "'!" & CStr(actions(i))
                .AlternativeText = CStr(labels(i))
                With .TextFrame
                    .Characters.Text = CStr(labels(i))
                    .Characters.Font.Color = RGB(255, 255, 255)
                    .Characters.Font.Name = "Calibri"
                    .Characters.Font.Size = 10
                    .HorizontalAlignment = xlHAlignCenter
                    .VerticalAlignment = xlVAlignCenter
                End With
            End With
        Next i
        note = "Installed or updated the three Cockpit buttons."
    Else
        For i = cockpit.Shapes.Count To 1 Step -1
            If Left$(cockpit.Shapes(i).Name, 7) = "btnPOD_" Then cockpit.Shapes(i).Delete
        Next i
        note = "Removed only Cockpit shapes with the btnPOD_ prefix."
    End If
    entries.Add LogEntry("Install", SH_COCKPIT, "", "", "Buttons", "", "", note)
    touchedLog = True
    AppendLogRows entries, logArea
    touchedLog = False
Done:
    cleanup = EndWork(state)
    If n <> 0 Then
        HandleError "Change Cockpit buttons", n, d & cleanup
    ElseIf Len(cleanup) > 0 Then
        HandleError "Restore state after button changes", 0, cleanup
    Else
        MsgBox note, vbInformation, "Proof of Delivery"
    End If
    Exit Sub
Failed:
    n = Err.Number
    d = Err.Description
    If touchedLog Then d = d & " Log rollback: " & RestoreAreas(copies)
    GoTo Done
End Sub
