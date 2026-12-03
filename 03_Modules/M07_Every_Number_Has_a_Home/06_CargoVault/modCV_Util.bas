Attribute VB_Name = "modCV_Util"
Option Compare Database
Option Explicit

' CargoVault - shared helpers: settings, messages, CSV reading and writing, parsing,
' files, fingerprints and number formats. Late binding only; DAO is part of Access.

' ---------------------------------------------------------------- settings
' Local settings live in the front end (tblLocalSettings): folder paths and the data file.
' Data-file settings live in the data file (tblSettings, linked): data class, scope, rules.

Public Function Q(ByVal s As String) As String
    Q = Replace(s, "'", "''")
End Function

Public Function CV_GetLocal(ByVal k As String, Optional ByVal def As String = "") As String
    Dim v As Variant
    On Error Resume Next
    v = DLookup("SettingValue", "tblLocalSettings", "SettingKey='" & Q(k) & "'")
    On Error GoTo 0
    If IsNull(v) Or IsEmpty(v) Then CV_GetLocal = def Else CV_GetLocal = CStr(v)
End Function

Public Sub CV_SetLocal(ByVal k As String, ByVal v As String)
    Dim db As DAO.Database
    Set db = CurrentDb
    If DCount("*", "tblLocalSettings", "SettingKey='" & Q(k) & "'") = 0 Then
        db.Execute "INSERT INTO tblLocalSettings (SettingKey, SettingValue) VALUES ('" & Q(k) & "','" & Q(v) & "')", dbFailOnError
    Else
        db.Execute "UPDATE tblLocalSettings SET SettingValue='" & Q(v) & "' WHERE SettingKey='" & Q(k) & "'", dbFailOnError
    End If
End Sub

Public Function CV_Get(ByVal k As String, Optional ByVal def As String = "") As String
    Dim v As Variant
    On Error Resume Next
    v = DLookup("SettingValue", "tblSettings", "SettingKey='" & Q(k) & "'")
    On Error GoTo 0
    If IsNull(v) Or IsEmpty(v) Then CV_Get = def Else CV_Get = CStr(v)
End Function

Public Sub CV_Set(ByVal k As String, ByVal v As String)
    Dim db As DAO.Database
    Set db = CurrentDb
    If DCount("*", "tblSettings", "SettingKey='" & Q(k) & "'") = 0 Then
        db.Execute "INSERT INTO tblSettings (SettingKey, SettingValue) VALUES ('" & Q(k) & "','" & Q(v) & "')", dbFailOnError
    Else
        db.Execute "UPDATE tblSettings SET SettingValue='" & Q(v) & "' WHERE SettingKey='" & Q(k) & "'", dbFailOnError
    End If
End Sub

Public Function CV_Path(ByVal folderKey As String) As String
    ' folderKey: Inbox, Archive, Output, DataFile
    Dim p As String
    p = CV_GetLocal("Path" & folderKey)
    If folderKey <> "DataFile" And Len(p) > 0 And Right$(p, 1) <> "\" Then p = p & "\"
    CV_Path = p
End Function

Public Function CV_UserName() As String
    CV_UserName = Environ$("USERNAME")
End Function

' ---------------------------------------------------------------- messages (Reference Sheet 8)
Public Function CV_Msg(ByVal code As String) As String
    Select Case code
    Case "IMP-001": CV_Msg = "File name not recognized."
    Case "IMP-002": CV_Msg = "No control file lists this file."
    Case "IMP-003": CV_Msg = "The columns do not match the contract (missing, extra or out of order)."
    Case "IMP-004": CV_Msg = "The number of rows differs from the control file."
    Case "IMP-005": CV_Msg = "A control total differs from the file."
    Case "IMP-006": CV_Msg = "Invalid date."
    Case "IMP-007": CV_Msg = "Invalid number."
    Case "IMP-008": CV_Msg = "Required value missing."
    Case "IMP-009": CV_Msg = "Duplicate key."
    Case "IMP-010": CV_Msg = "Already imported: same content as an accepted file. Skipped."
    Case "IMP-011": CV_Msg = "Older than the latest accepted file of this kind. Rejected."
    Case "IMP-012": CV_Msg = "Data class or scope does not match (MODEL/LIVE or company)."
    Case "IMP-013": CV_Msg = "The archive copy failed; nothing was imported."
    Case "IMP-014": CV_Msg = "Imported, but the file could not be removed from the Inbox."
    Case "REP-001": CV_Msg = "A required source is missing for the period."
    Case "REP-002": CV_Msg = "A source does not match the cutoff date."
    Case "REP-003": CV_Msg = "Finance totals do not match the control totals."
    Case "REP-004": CV_Msg = "An open import error blocks release."
    Case "REP-005": CV_Msg = "A finance decision is open; affected measures are not rated."
    Case "REP-006": CV_Msg = "This month already has a released report."
    Case "REP-007": CV_Msg = "The release needs the CFO's name and a release note."
    Case "DQ-101": CV_Msg = "Customer code not approved in the customer master."
    Case "DQ-102": CV_Msg = "Finance line without a house link."
    Case "DQ-103": CV_Msg = "First ETA recorded after departure; the house is not measurable."
    Case "DQ-104": CV_Msg = "Lane not in the trade-lane map."
    Case "DQ-105": CV_Msg = "ETA passed, no arrival recorded."
    Case "BX-201": CV_Msg = "House with negative gross profit."
    Case "BX-202": CV_Msg = "Credit note issued in the period."
    Case "BX-203": CV_Msg = "Customer margin below the watch level."
    Case "BX-204": CV_Msg = "Customer receivables more than 30 days past due above the watch level."
    Case Else: CV_Msg = ""
    End Select
End Function

Public Function CV_MsgTodo(ByVal code As String) As String
    Select Case code
    Case "IMP-001": CV_MsgTodo = "Rename to the contract pattern or ask the CargoWise administrator."
    Case "IMP-002": CV_MsgTodo = "Wait for the control file or ask the CargoWise administrator."
    Case "IMP-003": CV_MsgTodo = "The CargoWise administrator fixes the report layout."
    Case "IMP-004": CV_MsgTodo = "Ask for a fresh export."
    Case "IMP-005": CV_MsgTodo = "Ask for a fresh export and tell Finance."
    Case "IMP-006", "IMP-008": CV_MsgTodo = "Fix in CargoWise and export again."
    Case "IMP-007": CV_MsgTodo = "Fix the export format: decimal point, no thousands separator."
    Case "IMP-009": CV_MsgTodo = "The CargoWise administrator checks the report filter."
    Case "IMP-010": CV_MsgTodo = "Nothing to do."
    Case "IMP-011": CV_MsgTodo = "Nothing to do, unless the newer file was wrong."
    Case "IMP-012": CV_MsgTodo = "Stop and check Settings."
    Case "IMP-013": CV_MsgTodo = "Check folder rights and run again."
    Case "IMP-014": CV_MsgTodo = "The data is safe. Move the file by hand."
    Case Else: CV_MsgTodo = ""
    End Select
End Function

' ---------------------------------------------------------------- column contract (Reference Sheet 7)
' One entry per column: Name|Type|Required. Types: T text, D date YYYY-MM-DD, U UTC time,
' C money (decimal point, no separators), N number, F flag 0/1.
Public Function CV_Spec(ByVal kind As String) As String
    Select Case kind
    Case "E01": CV_Spec = "CompanyCode|T|1;ShipmentID|T|1;FinanceJobID|T|1;BranchCode|T|1;Mode|T|1;ServiceType|T|1;" & _
        "Direction|T|0;CustomerCode|T|0;OriginCode|T|0;DestinationCode|T|0;BookedDateLocal|D|0;ATDLocalDate|D|0;" & _
        "CurrentETALocalDate|D|0;ATALocalDate|D|0;DeliveryDateLocal|D|0;IsCancelled|F|1;CancelledAtLocal|D|0;" & _
        "AllocatedFCLTEU|N|0;AirChargeableKg|N|0;ConfirmedPromiseLocalDate|D|0"
    Case "E02": CV_Spec = "CompanyCode|T|1;FinanceLineID|T|1;SourceLedgerLineID|T|0;AllocationID|T|0;FinanceJobID|T|0;" & _
        "ShipmentID|T|0;BranchCode|T|0;CustomerCode|T|0;ReportingCustomerID|T|0;Mode|T|0;OriginCode|T|0;DestinationCode|T|0;" & _
        "FinancePeriodYM|T|1;PostingDateLocal|D|0;RecognitionDateLocal|D|0;LineClass|T|1;AmountTxn|C|0;TxnCurrency|T|0;" & _
        "AmountLocal|C|0;LocalCurrency|T|0;AmountReport|C|1;ReportCurrency|T|1;FXBasis|T|0;FXRateDateLocal|D|0"
    Case "E03": CV_Spec = "CompanyCode|T|1;ARItemID|T|1;DocumentNo|T|0;DocumentType|T|1;CustomerCode|T|1;BranchCode|T|0;" & _
        "DocumentDateLocal|D|0;DueDateLocal|D|1;OpenAmountTxn|C|0;TxnCurrency|T|0;OpenAmountLocal|C|0;LocalCurrency|T|0;" & _
        "OpenAmountReport|C|1;ReportCurrency|T|0;FXBasis|T|0;FXRateDateLocal|D|0"
    Case "E04": CV_Spec = "CompanyCode|T|1;FinanceJobID|T|1;BranchCode|T|0;IsOperationallyComplete|F|1;" & _
        "OpsCompletedDateLocal|D|0;IsFinanciallyClosed|F|1;FinancialClosedDateLocal|D|0;IsCancelled|F|1;CancelledAtLocal|D|0"
    Case "E05": CV_Spec = "CompanyCode|T|1;UnbilledItemID|T|1;FinanceJobID|T|0;ShipmentID|T|0;BranchCode|T|1;CustomerCode|T|0;" & _
        "BalanceClass|T|1;BalanceAsOfLocalDate|D|1;BalanceTxn|C|0;TxnCurrency|T|0;BalanceLocal|C|0;LocalCurrency|T|0;" & _
        "BalanceReport|C|1;ReportCurrency|T|0;FXBasis|T|0;FXRateDateLocal|D|0"
    Case "E06": CV_Spec = "CompanyCode|T|1;CustomerCode|T|1;ReportingCustomerID|T|0;CustomerName|T|0;Segment|T|0;" & _
        "IsApproved|F|1;MasterAsOfLocalDate|D|0"
    Case "E07": CV_Spec = "ExportSetID|T|1;ExpectedFileName|T|1;SourceKind|T|1;CompanyScope|T|1;ScopeID|T|1;" & _
        "ScopeDefinitionID|T|0;DataClass|T|1;ReportAsOfLocalDate|D|1;SourceAsOfUTC|U|1;ExportedAtUTC|U|1;ReportTimeZone|T|0;" & _
        "FinancePeriodYM|T|0;IsComplete|F|0;ExpectedRows|N|1;ControlHouseCount|N|0;ControlFCLTEU|N|0;ControlAirKg|N|0;" & _
        "ControlRevenueUSD|C|0;ControlDirectCostUSD|C|0;ControlGPUSD|C|0;ControlPositiveARUSD|C|0;ControlNegativeARUSD|C|0;" & _
        "ControlUnbilledUSD|C|0;ControlBasisRef|T|0"
    End Select
End Function

Public Function CV_KeyColumn(ByVal kind As String) As String
    Select Case kind
    Case "E01": CV_KeyColumn = "ShipmentID"
    Case "E02": CV_KeyColumn = "FinanceLineID"
    Case "E03": CV_KeyColumn = "ARItemID"
    Case "E04": CV_KeyColumn = "FinanceJobID"
    Case "E05": CV_KeyColumn = "UnbilledItemID"
    Case "E06": CV_KeyColumn = "CustomerCode"
    Case Else: CV_KeyColumn = ""
    End Select
End Function

Public Function CV_KindFromName(ByVal word As String) As String
    Select Case word
    Case "Shipments": CV_KindFromName = "E01"
    Case "Finance": CV_KindFromName = "E02"
    Case "AROpen": CV_KindFromName = "E03"
    Case "JobStatus": CV_KindFromName = "E04"
    Case "Unbilled": CV_KindFromName = "E05"
    Case "Customers": CV_KindFromName = "E06"
    Case "ExportControls": CV_KindFromName = "E07"
    Case Else: CV_KindFromName = ""
    End Select
End Function

' ---------------------------------------------------------------- reading CSV (UTF-8, RFC 4180)
Public Function CV_ReadText(ByVal path As String) As String
    Dim st As Object, t As String
    Set st = CreateObject("ADODB.Stream")
    st.Type = 2
    st.Charset = "utf-8"
    st.Open
    st.LoadFromFile path
    t = st.ReadText(-1)
    st.Close
    If Len(t) > 0 Then
        If AscW(Left$(t, 1)) = &HFEFF Then t = Mid$(t, 2)
    End If
    CV_ReadText = t
End Function

Public Function CV_ParseCsv(ByVal txt As String) As Collection
    ' Returns a collection of rows; each row is a zero-based String array.
    Dim rows As New Collection, f() As String, n As Long
    Dim i As Long, L As Long, ch As String, inQ As Boolean, cur As String, rowOpen As Boolean
    ReDim f(0 To 63)
    L = Len(txt)
    i = 1
    Do While i <= L
        ch = Mid$(txt, i, 1)
        If inQ Then
            If ch = """" Then
                If i < L Then
                    If Mid$(txt, i + 1, 1) = """" Then
                        cur = cur & """"
                        i = i + 1
                    Else
                        inQ = False
                    End If
                Else
                    inQ = False
                End If
            Else
                cur = cur & ch
            End If
        Else
            Select Case ch
            Case """"
                inQ = True
                rowOpen = True
            Case ","
                PushField f, n, cur
                cur = vbNullString
                rowOpen = True
            Case vbCr
                ' handled by the following line feed
            Case vbLf
                If rowOpen Or n > 0 Then
                    PushField f, n, cur
                    rows.Add CutRow(f, n)
                End If
                cur = vbNullString
                n = 0
                rowOpen = False
            Case Else
                cur = cur & ch
                rowOpen = True
            End Select
        End If
        i = i + 1
    Loop
    If rowOpen Then
        PushField f, n, cur
        rows.Add CutRow(f, n)
    End If
    Set CV_ParseCsv = rows
End Function

Private Sub PushField(ByRef f() As String, ByRef n As Long, ByVal v As String)
    If n > UBound(f) Then ReDim Preserve f(0 To UBound(f) * 2 + 1)
    f(n) = v
    n = n + 1
End Sub

Private Function CutRow(ByRef f() As String, ByVal n As Long) As String()
    Dim r() As String, j As Long
    ReDim r(0 To n - 1)
    For j = 0 To n - 1
        r(j) = f(j)
    Next j
    CutRow = r
End Function

' ---------------------------------------------------------------- parsing values
Private Function Rx(ByVal pattern As String) As Object
    Dim r As Object
    Set r = CreateObject("VBScript.RegExp")
    r.Pattern = pattern
    r.IgnoreCase = False
    r.Global = False
    Set Rx = r
End Function

Public Function CV_Matches(ByVal s As String, ByVal pattern As String) As Boolean
    CV_Matches = Rx(pattern).Test(s)
End Function

Public Function CV_IsDate(ByVal s As String) As Boolean
    Dim y As Integer, m As Integer, d As Integer
    If Not CV_Matches(s, "^\d{4}-\d{2}-\d{2}$") Then Exit Function
    y = CInt(Left$(s, 4)): m = CInt(Mid$(s, 6, 2)): d = CInt(Mid$(s, 9, 2))
    If m < 1 Or m > 12 Or d < 1 Then Exit Function
    If d > Day(DateSerial(y, m + 1, 0)) Then Exit Function
    CV_IsDate = True
End Function

Public Function CV_ToDate(ByVal s As String) As Variant
    If Len(s) = 0 Then
        CV_ToDate = Null
    Else
        CV_ToDate = DateSerial(CInt(Left$(s, 4)), CInt(Mid$(s, 6, 2)), CInt(Mid$(s, 9, 2)))
    End If
End Function

Public Function CV_IsUtc(ByVal s As String) As Boolean
    If Not CV_Matches(s, "^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$") Then Exit Function
    If Not CV_IsDate(Left$(s, 10)) Then Exit Function
    If CInt(Mid$(s, 12, 2)) > 23 Or CInt(Mid$(s, 15, 2)) > 59 Or CInt(Mid$(s, 18, 2)) > 59 Then Exit Function
    CV_IsUtc = True
End Function

Public Function CV_ToUtc(ByVal s As String) As Variant
    If Len(s) = 0 Then
        CV_ToUtc = Null
    Else
        CV_ToUtc = CV_ToDate(Left$(s, 10)) + TimeSerial(CInt(Mid$(s, 12, 2)), CInt(Mid$(s, 15, 2)), CInt(Mid$(s, 18, 2)))
    End If
End Function

Public Function CV_UtcText(ByVal d As Date) As String
    CV_UtcText = Format$(d, "yyyy\-mm\-dd") & "T" & Format$(d, "hh\:nn\:ss") & "Z"
End Function

Public Function CV_IsNum(ByVal s As String) As Boolean
    CV_IsNum = CV_Matches(s, "^-?\d+(\.\d+)?$")
End Function

Public Function CV_ToNum(ByVal s As String) As Variant
    ' Val() always reads a decimal point, whatever the Windows region settings.
    If Len(s) = 0 Then CV_ToNum = Null Else CV_ToNum = Val(s)
End Function

Public Function CV_ToCur(ByVal s As String) As Variant
    If Len(s) = 0 Then CV_ToCur = Null Else CV_ToCur = CCur(Val(s))
End Function

Public Function CV_DateText(ByVal v As Variant) As String
    v = V_(v)
    If IsNull(v) Or IsEmpty(v) Then CV_DateText = "" Else CV_DateText = Format$(v, "yyyy\-mm\-dd")
End Function

Public Function CV_APDate(ByVal d As Variant) As String
    ' AP style: "Nov. 5, 2026", "March 3, 2026" (independent of region settings)
    Dim m As Variant
    d = V_(d)
    If IsNull(d) Or IsEmpty(d) Then Exit Function
    m = Array("Jan.", "Feb.", "March", "April", "May", "June", "July", "Aug.", "Sept.", "Oct.", "Nov.", "Dec.")
    CV_APDate = m(Month(d) - 1) & " " & Day(d) & ", " & Year(d)
End Function

Public Function CV_YM(ByVal d As Date) As Long
    CV_YM = Year(d) * 100 + Month(d)
End Function

Public Function CV_MonthEnd(ByVal ym As Long) As Date
    CV_MonthEnd = DateSerial(ym \ 100, (ym Mod 100) + 1, 0)
End Function

Public Function CV_PriorYM(ByVal ym As Long) As Long
    If ym Mod 100 = 1 Then CV_PriorYM = (ym \ 100 - 1) * 100 + 12 Else CV_PriorYM = ym - 1
End Function

' ---------------------------------------------------------------- numbers as text (independent of region settings)
Public Function V_(ByVal x As Variant) As Variant
    ' A DAO field passed as an argument arrives as an object; use its value.
    If IsObject(x) Then V_ = x.Value Else V_ = x
End Function

Public Function CV_RoundHalfUp(ByVal v As Double, ByVal digits As Integer) As Double
    Dim f As Double, a As Double
    f = 10 ^ digits
    a = Int(Abs(v) * f + 0.5 + 0.0000001) / f
    If v < 0 Then CV_RoundHalfUp = -a Else CV_RoundHalfUp = a
End Function

Private Function DigitsOf(ByVal a As Double, ByVal digits As Integer) As String
    ' a >= 0, already rounded to `digits`; returns "intpart.frac" with exactly `digits` decimals.
    Dim scaled As Variant, s As String
    scaled = CDec(Int(a * 10 ^ digits + 0.5))
    s = CStr(scaled)
    If digits = 0 Then
        DigitsOf = s
    Else
        If Len(s) <= digits Then s = String$(digits - Len(s) + 1, "0") & s
        DigitsOf = Left$(s, Len(s) - digits) & "." & Right$(s, digits)
    End If
End Function

Public Function CV_Group3(ByVal s As String) As String
    Dim out As String, i As Long, k As Long
    For i = Len(s) To 1 Step -1
        out = Mid$(s, i, 1) & out
        k = k + 1
        If k Mod 3 = 0 And i > 1 Then out = "," & out
    Next i
    CV_Group3 = out
End Function

Public Function CV_Raw(ByVal v As Variant, ByVal maxDigits As Integer, Optional ByVal asInteger As Boolean = False) As String
    ' Plain number text as the reference files write it: no separators, decimal point,
    ' trailing zeros removed but at least one decimal ("12859.5", "0.0"); integers without decimals.
    Dim a As Double, s As String
    v = V_(v)
    If IsNull(v) Or IsEmpty(v) Then CV_Raw = "": Exit Function
    If asInteger Then
        a = CV_RoundHalfUp(CDbl(v), 0)
        CV_Raw = IIf(a < 0, "-", "") & DigitsOf(Abs(a), 0)
        Exit Function
    End If
    a = CV_RoundHalfUp(CDbl(v), maxDigits)
    s = DigitsOf(Abs(a), maxDigits)
    Do While Right$(s, 1) = "0" And Right$(s, 2) <> ".0"
        s = Left$(s, Len(s) - 1)
    Loop
    If a < 0 Then s = "-" & s
    CV_Raw = s
End Function

Public Function CV_Usd(ByVal v As Variant) As String
    ' "$811,774" / "-$16,622"
    Dim a As Double
    v = V_(v)
    If IsNull(v) Or IsEmpty(v) Then CV_Usd = "": Exit Function
    a = CV_RoundHalfUp(CDbl(v), 0)
    CV_Usd = IIf(a < 0, "-", "") & "$" & CV_Group3(DigitsOf(Abs(a), 0))
End Function

Public Function CV_Count(ByVal v As Variant) As String
    v = V_(v)
    If IsNull(v) Or IsEmpty(v) Then CV_Count = "" Else CV_Count = CV_Group3(DigitsOf(Abs(CV_RoundHalfUp(CDbl(v), 0)), 0))
End Function

Public Function CV_Pct(ByVal fraction As Variant) As String
    ' fraction 0.8596 -> "86.0%"
    Dim a As Double
    fraction = V_(fraction)
    If IsNull(fraction) Or IsEmpty(fraction) Then CV_Pct = "": Exit Function
    a = CV_RoundHalfUp(CDbl(fraction) * 100, 1)
    CV_Pct = IIf(a < 0, "-", "") & DigitsOf(Abs(a), 1) & "%"
End Function

Public Function CV_PctValue(ByVal pctNumber As Variant) As String
    ' value already in percent units: 13.6 -> "13.6%"
    pctNumber = V_(pctNumber)
    If IsNull(pctNumber) Or IsEmpty(pctNumber) Or pctNumber = "" Then CV_PctValue = "": Exit Function
    CV_PctValue = CV_Pct(CDbl(pctNumber) / 100)
End Function

Public Function CV_Signed1(ByVal v As Double) As String
    ' +25.2 / -1.8
    Dim a As Double
    a = CV_RoundHalfUp(v, 1)
    CV_Signed1 = IIf(a < 0, "-", "+") & DigitsOf(Abs(a), 1)
End Function

' ---------------------------------------------------------------- writing text files
Public Function CV_CsvField(ByVal s As String) As String
    If InStr(s, ",") > 0 Or InStr(s, """") > 0 Or InStr(s, vbLf) > 0 Or InStr(s, vbCr) > 0 Then
        CV_CsvField = """" & Replace(s, """", """""") & """"
    Else
        CV_CsvField = s
    End If
End Function

Public Function CV_CsvLine(ParamArray parts() As Variant) As String
    Dim i As Long, s As String
    For i = LBound(parts) To UBound(parts)
        If i > LBound(parts) Then s = s & ","
        s = s & CV_CsvField(Nz(V_(parts(i)), ""))
    Next i
    CV_CsvLine = s & vbCrLf
End Function

Public Sub CV_WriteUtf8(ByVal path As String, ByVal txt As String)
    ' UTF-8 without byte order mark, so files compare byte for byte with the expected results.
    Dim st As Object, bin As Object
    Set st = CreateObject("ADODB.Stream")
    st.Type = 2
    st.Charset = "utf-8"
    st.Open
    st.WriteText txt
    st.Position = 3
    Set bin = CreateObject("ADODB.Stream")
    bin.Type = 1
    bin.Open
    st.CopyTo bin
    bin.SaveToFile path, 2
    bin.Close
    st.Close
End Sub

' ---------------------------------------------------------------- files and folders
Public Function CV_FSO() As Object
    Static f As Object
    If f Is Nothing Then Set f = CreateObject("Scripting.FileSystemObject")
    Set CV_FSO = f
End Function

Public Sub CV_EnsureFolder(ByVal path As String)
    Dim parent As String
    If Right$(path, 1) = "\" Then path = Left$(path, Len(path) - 1)
    If Len(path) = 0 Then Exit Sub
    If CV_FSO.FolderExists(path) Then Exit Sub
    parent = CV_FSO.GetParentFolderName(path)
    If Len(parent) > 0 Then CV_EnsureFolder parent
    CV_FSO.CreateFolder path
End Sub

Public Function CV_FileHash(ByVal path As String) As String
    ' SHA-256 of the file through the Windows tool certutil (no window, no extra software).
    Dim sh As Object, tmp As String, txt As String, lines() As String, i As Long
    tmp = Environ$("TEMP") & "\cv_hash_" & Format$(Now, "yyyymmddhhnnss") & "_" & CV_FSO.GetTempName
    Set sh = CreateObject("WScript.Shell")
    sh.Run "cmd /c certutil -hashfile """ & path & """ SHA256 > """ & tmp & """", 0, True
    If CV_FSO.FileExists(tmp) Then
        txt = CV_FSO.OpenTextFile(tmp, 1).ReadAll
        CV_FSO.DeleteFile tmp, True
        lines = Split(Replace(txt, vbCr, ""), vbLf)
        For i = 1 To UBound(lines)
            If CV_Matches(Replace(Trim$(lines(i)), " ", ""), "^[0-9a-fA-F]{64}$") Then
                CV_FileHash = LCase$(Replace(Trim$(lines(i)), " ", ""))
                Exit Function
            End If
        Next i
    End If
End Function

Public Sub CV_OpenFile(ByVal path As String)
    Application.FollowHyperlink path
End Sub
