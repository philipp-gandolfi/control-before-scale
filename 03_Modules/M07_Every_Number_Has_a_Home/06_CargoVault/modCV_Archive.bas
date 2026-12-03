Attribute VB_Name = "modCV_Archive"
Option Compare Database
Option Explicit

' CargoVault - Write archive copy: plain-text copies of a released report and of every source file it used,
' a manifest with row counts and SHA-256 fingerprints, and a rebuild note. Folder: Archive\Reports\<ReportID>.

Public Function CV_WriteArchiveCopy(ByVal rid As String) As Boolean
    Dim folder As String, src As String, r As DAO.Recordset, k As Long, stored As Variant, f As Object, man As String
    If Nz(DLookup("Status", "tblReport", "ReportID='" & Q(rid) & "'"), "") <> "Released" Then
        MsgBox "Only a released report has an archive copy.", vbExclamation, "Write archive copy": Exit Function
    End If
    folder = CV_Path("Archive") & "Reports\" & rid & "\"
    src = folder & "Sources\"
    CV_EnsureFolder src
    TableToCsv "SELECT * FROM tblReport WHERE ReportID='" & Q(rid) & "'", folder & "Report.csv"
    TableToCsv "SELECT * FROM tblRptKPI WHERE ReportID='" & Q(rid) & "' ORDER BY SortOrder", folder & "Measures.csv"
    TableToCsv "SELECT * FROM tblRptBranch WHERE ReportID='" & Q(rid) & "' ORDER BY BranchCode", folder & "Branches.csv"
    TableToCsv "SELECT * FROM tblRptLane WHERE ReportID='" & Q(rid) & "' ORDER BY SortOrder", folder & "TradeLanes.csv"
    TableToCsv "SELECT * FROM tblRptCustomer WHERE ReportID='" & Q(rid) & "' ORDER BY SortOrder", folder & "Customers.csv"
    TableToCsv "SELECT * FROM tblRptAR WHERE ReportID='" & Q(rid) & "' ORDER BY SortOrder", folder & "Receivables_Unbilled.csv"
    TableToCsv "SELECT * FROM tblRptQuality WHERE ReportID='" & Q(rid) & "' ORDER BY SortOrder", folder & "Checks.csv"
    TableToCsv "SELECT * FROM tblRptYield WHERE ReportID='" & Q(rid) & "' ORDER BY Measure, CohortYM", folder & "Yield.csv"
    TableToCsv "SELECT * FROM tblDefinition ORDER BY SortOrder", folder & "Definitions.csv"
    Set r = CurrentDb.OpenRecordset("SELECT * FROM tblReport WHERE ReportID='" & Q(rid) & "'", dbOpenSnapshot)
    For k = 1 To 6
        stored = DLookup("StoredPath", "tblImportFile", "FileID=" & Nz(r.Fields("SrcE0" & k).Value, 0))
        If Not IsNull(stored) Then
            If CV_FSO.FileExists(stored) Then CV_FSO.CopyFile stored, src & CV_FSO.GetFileName(stored), True
        End If
    Next k
    r.Close
    CV_WriteUtf8 folder & "Rebuild_Note.txt", RebuildNote(rid)
    man = CV_CsvLine("File", "DataRows", "SHA256")
    For Each f In CV_FSO.GetFolder(folder).Files
        If f.Name <> "Archive_Manifest.csv" Then man = man & CV_CsvLine(f.Name, LineCount(f.Path), CV_FileHash(f.Path))
    Next f
    For Each f In CV_FSO.GetFolder(src).Files
        man = man & CV_CsvLine("Sources\" & f.Name, LineCount(f.Path), CV_FileHash(f.Path))
    Next f
    CV_WriteUtf8 folder & "Archive_Manifest.csv", man
    MsgBox "Archive copy written to:" & vbCrLf & folder, vbInformation, "Write archive copy"
    CV_WriteArchiveCopy = True
End Function

Private Function LineCount(ByVal path As String) As String
    Dim t As String
    If LCase$(CV_FSO.GetExtensionName(path)) <> "csv" Then LineCount = "": Exit Function
    t = CV_ReadText(path)
    LineCount = CStr((Len(t) - Len(Replace(t, vbLf, ""))) - 1)
End Function

Private Function RebuildNote(ByVal rid As String) As String
    RebuildNote = "HOW TO REBUILD " & rid & vbCrLf & vbCrLf & _
        "1. Create an empty data file of the same data class (Settings)." & vbCrLf & _
        "2. Copy the files in Sources, with the control files from Archive\Raw, into the Inbox and press Import new files." & vbCrLf & _
        "3. Prepare monthly report for the same period and choose exactly the source files listed in Report.csv." & vbCrLf & _
        "4. Compare the draft with Measures.csv. The values must match to the cent." & vbCrLf & vbCrLf & _
        "Fingerprints of every file are in Archive_Manifest.csv. A released report is never changed; a correction is a new report." & vbCrLf
End Function

Public Sub TableToCsv(ByVal sql As String, ByVal path As String)
    Dim rs As DAO.Recordset, s As String, i As Long, line As String, v As Variant
    Set rs = CurrentDb.OpenRecordset(sql, dbOpenSnapshot)
    For i = 0 To rs.Fields.Count - 1
        line = line & IIf(i > 0, ",", "") & CV_CsvField(rs.Fields(i).Name)
    Next i
    s = line & vbCrLf
    Do While Not rs.EOF
        line = ""
        For i = 0 To rs.Fields.Count - 1
            v = rs.Fields(i).Value
            line = line & IIf(i > 0, ",", "") & CV_CsvField(PlainText(v, rs.Fields(i).Type))
        Next i
        s = s & line & vbCrLf
        rs.MoveNext
    Loop
    rs.Close
    CV_WriteUtf8 path, s
End Sub

Private Function PlainText(ByVal v As Variant, ByVal t As Integer) As String
    If IsNull(v) Then PlainText = "": Exit Function
    Select Case t
    Case dbDate
        If v = Int(v) Then PlainText = Format$(v, "yyyy\-mm\-dd") Else PlainText = Format$(v, "yyyy\-mm\-dd\Thh\:nn\:ss")
    Case dbCurrency: PlainText = CV_Raw(v, 4)
    Case dbDouble, dbSingle: PlainText = CV_Raw(v, 6)
    Case dbLong, dbInteger, dbByte: PlainText = CV_Raw(v, 0, True)
    Case dbBoolean: PlainText = IIf(v, "1", "0")
    Case Else: PlainText = CStr(v)
    End Select
End Function
