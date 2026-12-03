Attribute VB_Name = "modCV_Setup"
Option Compare Database
Option Explicit

' CargoVault - first installation, data files (MODEL and LIVE), linking, reference tables.
' Run SetupCargoVault once from the Immediate window (Ctrl+G) in a blank CargoVault_App.accdb.

Private Const DATA_FILE_NAME As String = "CargoVault_Data.accdb"

Public Sub SetupCargoVault()
    Dim db As DAO.Database
    Set db = CurrentDb
    If Not TableExists(db, "tblLocalSettings") Then
        db.Execute "CREATE TABLE tblLocalSettings (SettingKey TEXT(64) CONSTRAINT pkLocal PRIMARY KEY, SettingValue TEXT(255))", dbFailOnError
    End If
    CV_BuildForms
    SetStartupForm "frmControlPanel"
    DoCmd.OpenForm "frmSettings"
    MsgBox "CargoVault is set up. Enter the four folder paths in Settings, press Save paths, " & _
           "then Create a MODEL data file or Connect to a data file.", vbInformation, "CargoVault"
End Sub

Private Sub SetStartupForm(ByVal formName As String)
    Dim db As DAO.Database, p As DAO.Property
    Set db = CurrentDb
    On Error Resume Next
    db.Properties("StartupForm") = formName
    If Err.Number <> 0 Then
        Err.Clear
        Set p = db.CreateProperty("StartupForm", dbText, formName)
        db.Properties.Append p
    End If
    On Error GoTo 0
End Sub

Public Function TableExists(ByVal db As DAO.Database, ByVal name As String) As Boolean
    Dim td As DAO.TableDef
    For Each td In db.TableDefs
        If td.Name = name Then TableExists = True: Exit Function
    Next td
End Function

' ---------------------------------------------------------------- data files
Public Sub CV_CreateModelDataFile()
    Dim folder As String, path As String, laneMap As String
    folder = CV_GetLocal("PathData")
    If Len(folder) = 0 Then MsgBox "Enter and save the Data folder first.", vbExclamation, "CargoVault": Exit Sub
    If Right$(folder, 1) <> "\" Then folder = folder & "\"
    path = folder & DATA_FILE_NAME
    If CV_FSO.FileExists(path) Then
        MsgBox "A data file already exists in this folder: " & path & vbCrLf & _
               "Use Connect to a data file, or choose another Data folder.", vbExclamation, "CargoVault"
        Exit Sub
    End If
    laneMap = PickFile("Choose TradeLaneMap_MODEL.csv from 09_Sample_Data")
    CreateDataFile path, "MODEL", "USMODEL", "PILOTUSMODEL", "", laneMap
    CV_ConnectDataFile path
    MsgBox "MODEL data file created and connected:" & vbCrLf & path, vbInformation, "CargoVault"
End Sub

Public Sub CV_CreateLiveDataFile()
    Dim folder As String, path As String, owner As String, company As String, scope As String
    If MsgBox("Create a LIVE data file only when the twelve decisions are recorded in the decision register " & _
              "and the pilot tests are complete." & vbCrLf & vbCrLf & "Are both true?", vbYesNo + vbQuestion, _
              "Create a LIVE data file") <> vbYes Then Exit Sub
    folder = InputBox("New, empty folder for the LIVE data file (on the file server):", "Create a LIVE data file")
    If Len(folder) = 0 Then Exit Sub
    If Right$(folder, 1) <> "\" Then folder = folder & "\"
    CV_EnsureFolder folder
    path = folder & DATA_FILE_NAME
    If CV_FSO.FileExists(path) Then MsgBox "That folder already holds a data file. Choose an empty folder.", vbExclamation, "CargoVault": Exit Sub
    owner = InputBox("Name of the pilot owner:", "Create a LIVE data file")
    company = InputBox("Company code exactly as in the control files (CompanyScope):", "Create a LIVE data file")
    scope = InputBox("Scope ID exactly as in the file names (ScopeID):", "Create a LIVE data file")
    If Len(owner) = 0 Or Len(company) = 0 Or Len(scope) = 0 Then MsgBox "Nothing was created.", vbInformation, "CargoVault": Exit Sub
    CreateDataFile path, "LIVE", company, scope, owner, ""
    CV_ConnectDataFile path
    MsgBox "LIVE data file created and connected. Nothing was copied from the MODEL data file." & vbCrLf & _
           "Next: trade-lane map, targets and decisions in Settings.", vbInformation, "CargoVault"
End Sub

Private Function PickFile(ByVal title As String) As String
    Dim fd As Object
    Set fd = Application.FileDialog(3)
    fd.Title = title
    fd.AllowMultiSelect = False
    If fd.Show = -1 Then PickFile = fd.SelectedItems(1)
End Function

Private Sub CreateDataFile(ByVal path As String, ByVal dataClass As String, ByVal company As String, _
                           ByVal scope As String, ByVal owner As String, ByVal laneMapCsv As String)
    Dim db As DAO.Database
    Set db = DBEngine.CreateDatabase(path, dbLangGeneral)
    CreateSchema db
    SeedSettings db, dataClass, company, scope, owner
    SeedDefinitions db
    SeedDecisions db, dataClass
    If dataClass = "MODEL" Then SeedModelTargets db
    If Len(laneMapCsv) > 0 Then LoadLaneMap db, laneMapCsv
    CreatePowerQueryViews db
    db.Close
End Sub

Public Sub CV_ConnectDataFile(Optional ByVal path As String = "")
    Dim db As DAO.Database, be As DAO.Database, td As DAO.TableDef, i As Long, name As String, fn As Variant
    If Len(path) = 0 Then
        path = PickFile("Choose the CargoVault data file (CargoVault_Data.accdb)")
        If Len(path) = 0 Then Exit Sub
    End If
    ' forms whose lists read linked tables must be closed before the links are replaced
    On Error Resume Next
    For Each fn In Array("frmImportResults", "frmPrepare", "frmRelease")
        DoCmd.Close acForm, fn, acSaveNo
    Next fn
    On Error GoTo 0
    Set db = CurrentDb
    For i = db.TableDefs.Count - 1 To 0 Step -1
        If Len(db.TableDefs(i).Connect) > 0 Then db.TableDefs.Delete db.TableDefs(i).Name
    Next i
    Set be = DBEngine.OpenDatabase(path)
    For Each td In be.TableDefs
        name = td.Name
        If Left$(name, 4) <> "MSys" And Left$(name, 1) <> "~" Then
            Dim lt As DAO.TableDef
            Set lt = db.CreateTableDef(name)
            lt.Connect = ";DATABASE=" & path
            lt.SourceTableName = name
            db.TableDefs.Append lt
        End If
    Next td
    be.Close
    db.TableDefs.Refresh
    CV_SetLocal "DataFile", path
End Sub

' ---------------------------------------------------------------- schema
Private Sub CreateSchema(ByVal db As DAO.Database)
    Dim k As Variant
    db.Execute "CREATE TABLE tblSettings (SettingKey TEXT(64) CONSTRAINT pkSettings PRIMARY KEY, SettingValue TEXT(255))"
    db.Execute "CREATE TABLE tblImportRun (RunID COUNTER CONSTRAINT pkRun PRIMARY KEY, StartedAt DATETIME, FinishedAt DATETIME, " & _
               "UserName TEXT(64), Accepted LONG, Rejected LONG, Skipped LONG, Pending LONG)"
    db.Execute "CREATE TABLE tblImportFile (FileID COUNTER CONSTRAINT pkFile PRIMARY KEY, RunID LONG, FileName TEXT(255), " & _
               "Kind TEXT(3), ExportSetID TEXT(64), ScopeID TEXT(32), DataClass TEXT(8), ReportAsOfLocalDate DATETIME, " & _
               "SourceAsOfUTC DATETIME, ExportedAtUTC DATETIME, FinancePeriodYM TEXT(6), ExpectedRows LONG, DataRows LONG, " & _
               "ContentHash TEXT(64), Status TEXT(10), Code TEXT(8), Message TEXT(255), StoredPath TEXT(255), ImportedAt DATETIME, " & _
               "IsOpenError YESNO, ClosedNote TEXT(255), ClosedBy TEXT(64), ClosedAt DATETIME)"
    db.Execute "CREATE INDEX ixFileName ON tblImportFile (FileName)"
    db.Execute "CREATE INDEX ixFileHash ON tblImportFile (ContentHash)"
    db.Execute "CREATE TABLE tblImportIssue (IssueID COUNTER CONSTRAINT pkIssue PRIMARY KEY, FileID LONG, RowNo LONG, " & _
               "ColName TEXT(64), Code TEXT(8), Message TEXT(255))"
    For Each k In Array("E01", "E02", "E03", "E04", "E05", "E06", "E07")
        db.Execute RawTableDdl(CStr(k))
        db.Execute "CREATE INDEX ixFile" & k & " ON " & RawTableName(CStr(k)) & " (FileID)"
        If Len(CV_KeyColumn(CStr(k))) > 0 Then
            db.Execute "CREATE INDEX ixKey" & k & " ON " & RawTableName(CStr(k)) & " (" & CV_KeyColumn(CStr(k)) & ")"
        End If
    Next k
    db.Execute "CREATE INDEX ixCtlName ON ctlE07 (ExpectedFileName)"
    db.Execute "CREATE TABLE tblFirstETA (ShipmentID TEXT(64) CONSTRAINT pkFirst PRIMARY KEY, BaseETA DATETIME, " & _
               "ObsLocalDate DATETIME, ObsAsOfUTC DATETIME, FileID LONG)"
    db.Execute "CREATE TABLE tblTradeLane (OriginCode TEXT(8), DestinationCode TEXT(8), Mode TEXT(4), TradeLane TEXT(100), " & _
               "CONSTRAINT pkLane PRIMARY KEY (OriginCode, DestinationCode, Mode))"
    db.Execute "CREATE TABLE tblDefinition (KPI_ID TEXT(8) CONSTRAINT pkDef PRIMARY KEY, SortOrder LONG, Label TEXT(64), " & _
               "FullName TEXT(128), Unit TEXT(8), Definition MEMO, Basis TEXT(64), Owner TEXT(16), Better TEXT(8))"
    db.Execute "CREATE TABLE tblTarget (KPI_ID TEXT(8), EffectiveFromYM TEXT(6), Target DOUBLE, WatchLevel DOUBLE, " & _
               "CONSTRAINT pkTarget PRIMARY KEY (KPI_ID, EffectiveFromYM))"
    db.Execute "CREATE TABLE tblDecision (DecisionID TEXT(4) CONSTRAINT pkDecision PRIMARY KEY, Title TEXT(128), " & _
               "Status TEXT(32), AffectedMeasures TEXT(255), RecordedBy TEXT(64), RecordedOn DATETIME)"
    db.Execute "CREATE TABLE tblReport (ReportID TEXT(16) CONSTRAINT pkReport PRIMARY KEY, PeriodYM TEXT(6), Seq LONG, " & _
               "Status TEXT(10), DataClass TEXT(8), CutoffLocalDate DATETIME, SrcE01 LONG, SrcE02 LONG, SrcE03 LONG, SrcE04 LONG, " & _
               "SrcE05 LONG, SrcE06 LONG, PreparedAt DATETIME, PreparedBy TEXT(64), ReleasedAt DATETIME, ReleasedBy TEXT(64), " & _
               "ReleaseNote TEXT(255), ReplacesReportID TEXT(16), Reason TEXT(255), DefinitionSet TEXT(128), TargetSet TEXT(128), " & _
               "Blockers TEXT(255))"
    db.Execute "CREATE TABLE tblRptKPI (ReportID TEXT(16), KPI_ID TEXT(8), SortOrder LONG, Label TEXT(64), Unit TEXT(8), " & _
               "KValue DOUBLE, PriorValue DOUBLE, ChangeValue DOUBLE, ChangeUnit TEXT(8), Target DOUBLE, WatchLevel DOUBLE, " & _
               "Better TEXT(8), Status TEXT(16), StatusReason TEXT(128), Numerator DOUBLE, Denominator DOUBLE, Coverage DOUBLE, " & _
               "Basis TEXT(64), DisplayValue TEXT(32), DisplayPriorValue TEXT(32), DisplayChange TEXT(32), DisplayNumerator TEXT(32), " & _
               "DisplayDenominator TEXT(32), DisplayCoverage TEXT(32), CONSTRAINT pkRK PRIMARY KEY (ReportID, KPI_ID))"
    db.Execute "CREATE TABLE tblRptBranch (ReportID TEXT(16), BranchCode TEXT(8), DepartedShipments LONG, Revenue CURRENCY, " & _
               "GrossProfit CURRENCY, GrossMarginPct DOUBLE, ArrivalsMeasured LONG, ArrivalsOnTime LONG, JobsDue LONG, " & _
               "JobsClosedLate LONG, UnbilledRevenue CURRENCY, UnbilledItems LONG)"
    db.Execute "CREATE TABLE tblRptLane (ReportID TEXT(16), SortOrder LONG, TradeLane TEXT(100), Mode TEXT(8), " & _
               "HousesWithRevenue LONG, Revenue CURRENCY, GrossProfit CURRENCY, GrossMarginPct DOUBLE, ArrivalsMeasured LONG, " & _
               "ArrivalsOnTime LONG)"
    db.Execute "CREATE TABLE tblRptCustomer (ReportID TEXT(16), SortOrder LONG, ReportingCustomer TEXT(64), Houses LONG, " & _
               "Revenue CURRENCY, GrossProfit CURRENCY, GrossMarginPct DOUBLE, PositiveOpenAR CURRENCY, ARMoreThan30DaysPastDue CURRENCY)"
    db.Execute "CREATE TABLE tblRptAR (ReportID TEXT(16), SortOrder LONG, Section TEXT(64), Item TEXT(64), AmountUSD CURRENCY, Items LONG)"
    db.Execute "CREATE TABLE tblRptQuality (ReportID TEXT(16), SortOrder LONG, Code TEXT(8), Cnt LONG, Message TEXT(255))"
    db.Execute "CREATE TABLE tblRptYield (ReportID TEXT(16), Measure TEXT(8), CohortYM TEXT(6), HousesDeparted LONG, " & _
               "HousesClosed LONG, VolumeDeparted DOUBLE, VolumeClosed DOUBLE, Coverage DOUBLE, GPClosed CURRENCY, YieldValue DOUBLE, " & _
               "DisplayYield TEXT(16), DisplayCoverage TEXT(16), Status TEXT(16), StatusReason TEXT(64), IsEarly YESNO)"
End Sub

Public Function RawTableName(ByVal kind As String) As String
    If kind = "E07" Then RawTableName = "ctlE07" Else RawTableName = "raw" & kind
End Function

Private Function RawTableDdl(ByVal kind As String) As String
    Dim cols() As String, i As Long, p() As String, s As String, t As String
    cols = Split(CV_Spec(kind), ";")
    s = "CREATE TABLE " & RawTableName(kind) & " (FileID LONG, RowNo LONG"
    For i = 0 To UBound(cols)
        p = Split(cols(i), "|")
        Select Case p(1)
        Case "T": t = "TEXT(255)"
        Case "D", "U": t = "DATETIME"
        Case "C": t = "CURRENCY"
        Case "N": t = "DOUBLE"
        Case "F": t = "TEXT(1)"
        End Select
        s = s & ", " & p(0) & " " & t
    Next i
    RawTableDdl = s & ")"
End Function

' ---------------------------------------------------------------- reference data
Private Sub SeedSettings(ByVal db As DAO.Database, ByVal dataClass As String, ByVal company As String, _
                         ByVal scope As String, ByVal owner As String)
    Dim pairs As Variant, i As Long, effective As String
    If dataClass = "MODEL" Then effective = "2026-08-01" Else effective = "the approved effective date"
    pairs = Array("DataClass", dataClass, "CompanyScope", company, "ScopeID", scope, _
                  "CreatedAt", Format$(Now, "yyyy\-mm\-dd hh\:nn"), "CreatedBy", CV_UserName(), "PilotOwner", owner, _
                  "MinCoverage", "0.8", "ArrivalToleranceDays", "1", "JobCloseDays", "10", "SmallGroupMin", "5", _
                  "BX203MinRevenue", "5000", "BX204MinPositiveAR", "5000", "EarlyCoverage", "0.8", _
                  "DefinitionSet", dataClass & " definitions effective " & effective, _
                  "TargetSet", dataClass & " targets effective " & effective, "DefinitionsEffectiveFrom", IIf(dataClass = "MODEL", "2026-08-01", ""))
    For i = 0 To UBound(pairs) Step 2
        db.Execute "INSERT INTO tblSettings (SettingKey, SettingValue) VALUES ('" & Q(CStr(pairs(i))) & "','" & Q(CStr(pairs(i + 1))) & "')", dbFailOnError
    Next i
End Sub

Private Sub AddDef(ByVal db As DAO.Database, ByVal id As String, ByVal sortOrder As Long, ByVal label As String, _
                   ByVal fullName As String, ByVal unit As String, ByVal definition As String, ByVal basis As String, _
                   ByVal owner As String, ByVal better As String)
    db.Execute "INSERT INTO tblDefinition (KPI_ID, SortOrder, Label, FullName, Unit, Definition, Basis, Owner, Better) VALUES ('" & _
               id & "'," & sortOrder & ",'" & Q(label) & "','" & Q(fullName) & "','" & unit & "','" & Q(definition) & "','" & _
               Q(basis) & "','" & owner & "','" & better & "')", dbFailOnError
End Sub

Private Sub SeedDefinitions(ByVal db As DAO.Database)
    AddDef db, "KPI01", 1, "Departed shipments", "Departed house shipments", "count", _
        "Number of valid house shipments whose main-carriage departure (ATD) falls in the month.", _
        "ATD month", "COO", "higher"
    AddDef db, "KPI02", 2, "Revenue", "Recognized revenue", "usd", _
        "Revenue recognized in the finance period, in USD, from the approved CargoWise finance report, credit notes included.", _
        "Finance period", "CFO", "higher"
    AddDef db, "KPI03", 3, "Gross profit", "Gross profit", "usd", _
        "Recognized revenue minus recognized direct cost, accruals included, for the same finance period.", _
        "Finance period", "CFO", "higher"
    AddDef db, "KPI04", 4, "Gross margin", "Gross margin", "pct", _
        "Gross profit divided by recognized revenue; not rated when revenue is zero or negative.", _
        "Finance period", "CFO", "higher"
    AddDef db, "KPI05", 5, "Ocean FCL TEU", "Departed FCL TEU", "count", _
        "TEU allocated to valid FCL house shipments that departed in the month, counted once per house.", _
        "ATD month", "COO", "higher"
    AddDef db, "KPI06", 6, "Air chargeable kg", "Departed air chargeable weight", "count", _
        "Chargeable weight of valid air house shipments that departed in the month, counted once per house.", _
        "ATD month", "COO", "higher"
    AddDef db, "KPI07", 7, "Arrived by first ETA", "Arrival by first observed ETA", "pct", _
        "Share of measurable house shipments due in the month that arrived no later than one day after their first ETA; a due house without an arrival counts as late.", _
        "Month of first ETA, up to cutoff", "COO", "higher"
    AddDef db, "KPI08", 8, "Open receivables", "Net open trade receivables", "usd", _
        "Signed open trade receivables in USD at cutoff, after payments, credit notes and unapplied receipts.", _
        "Cutoff", "CFO", "lower"
    AddDef db, "KPI09", 9, "Receivables 30+ days late", "Share of receivables more than 30 days past due", "pct", _
        "Positive open receivables more than 30 days past due divided by all positive open receivables at cutoff.", _
        "Cutoff", "CFO", "lower"
    AddDef db, "KPI10", 10, "Top-10 customer share", "Top-10 customer share of revenue", "pct", _
        "Revenue of the ten largest reporting customers divided by the revenue of all reporting customers with positive revenue in the finance period.", _
        "Finance period", "CFO", "lower"
    AddDef db, "KPI11", 11, "Unbilled revenue", "Recognized unbilled revenue", "usd", _
        "Revenue already recognized but not yet invoiced at cutoff, from the approved unbilled report.", _
        "Cutoff", "CFO", "lower"
    AddDef db, "KPI12", 12, "Jobs closed late", "Late financial job close rate", "pct", _
        "Share of finance jobs whose close deadline (operations complete plus 10 calendar days) fell in the month and that were not closed by that deadline.", _
        "Deadline month, up to cutoff", "Controller", "lower"
    AddDef db, "DET01", 13, "GP per FCL TEU, closed jobs", "Gross profit per FCL TEU, closed finance jobs", "usd", _
        "Gross profit of FCL houses that departed in a month and whose finance job is closed, divided by their TEU. The volume coverage is shown next to it.", _
        "ATD month, closed jobs", "CFO", "higher"
    AddDef db, "DET02", 14, "GP per air chargeable kg, closed jobs", "Gross profit per air chargeable kg, closed finance jobs", "usd", _
        "Gross profit of air houses that departed in a month and whose finance job is closed, divided by their chargeable kg. The volume coverage is shown next to it.", _
        "ATD month, closed jobs", "CFO", "higher"
End Sub

Private Sub AddTarget(ByVal db As DAO.Database, ByVal id As String, ByVal target As Variant, ByVal watch As Variant)
    db.Execute "INSERT INTO tblTarget (KPI_ID, EffectiveFromYM, Target, WatchLevel) VALUES ('" & id & "','202608'," & _
               Str$(target) & "," & Str$(watch) & ")", dbFailOnError
End Sub

Private Sub SeedModelTargets(ByVal db As DAO.Database)
    AddTarget db, "KPI01", 155, 140
    AddTarget db, "KPI02", 750000, 625000
    AddTarget db, "KPI03", 115000, 100000
    AddTarget db, "KPI04", 0.16, 0.145
    AddTarget db, "KPI05", 170, 140
    AddTarget db, "KPI06", 45000, 38000
    AddTarget db, "KPI07", 0.85, 0.75
    AddTarget db, "KPI09", 0.08, 0.12
    AddTarget db, "KPI10", 0.65, 0.75
    AddTarget db, "KPI11", 90000, 140000
    AddTarget db, "KPI12", 0.08, 0.12
End Sub

Private Sub SeedDecisions(ByVal db As DAO.Database, ByVal dataClass As String)
    Dim st As String
    If dataClass = "MODEL" Then st = "MODEL assumption" Else st = "Open"
    AddDecision db, "P01", "Finance period and revenue presentation", st, "KPI02,KPI03,KPI04,KPI10,KPI11,DET01,DET02"
    AddDecision db, "P02", "Scope, keys and allocation", st, "KPI01,KPI02,KPI03,KPI04,KPI05,KPI06,KPI07,KPI08,KPI09,KPI10,KPI11,KPI12,DET01,DET02"
    AddDecision db, "P03", "Currency", st, "KPI02,KPI03,KPI04,KPI08,KPI09,KPI10,KPI11,DET01,DET02"
    AddDecision db, "P04", "Arrival reference and tolerance", st, "KPI07"
    AddDecision db, "P05", "Receivables scope", st, "KPI08,KPI09"
    AddDecision db, "P06", "Unbilled class", st, "KPI11"
    AddDecision db, "P07", "Targets and coverage", st, "KPI01,KPI02,KPI03,KPI04,KPI05,KPI06,KPI07,KPI08,KPI09,KPI10,KPI11,KPI12"
    AddDecision db, "P08", "Job close deadline", st, "KPI12"
    AddDecision db, "P09", "Close calendar and release", st, "KPI01,KPI02,KPI03,KPI04,KPI05,KPI06,KPI07,KPI08,KPI09,KPI10,KPI11,KPI12,DET01,DET02"
    AddDecision db, "P10", "Retention and access", st, "KPI01,KPI02,KPI03,KPI04,KPI05,KPI06,KPI07,KPI08,KPI09,KPI10,KPI11,KPI12,DET01,DET02"
    AddDecision db, "P11", "What Claude may receive", st, "KPI01,KPI02,KPI03,KPI04,KPI05,KPI06,KPI07,KPI08,KPI09,KPI10,KPI11,KPI12"
    AddDecision db, "P12", "Counting rules", st, "KPI01,KPI05,KPI06,KPI07,DET01,DET02"
End Sub

Private Sub AddDecision(ByVal db As DAO.Database, ByVal id As String, ByVal title As String, ByVal st As String, ByVal affects As String)
    db.Execute "INSERT INTO tblDecision (DecisionID, Title, Status, AffectedMeasures) VALUES ('" & id & "','" & Q(title) & "','" & _
               Q(st) & "','" & affects & "')", dbFailOnError
End Sub

Private Sub LoadLaneMap(ByVal db As DAO.Database, ByVal csvPath As String)
    Dim rows As Collection, i As Long, r() As String
    Set rows = CV_ParseCsv(CV_ReadText(csvPath))
    For i = 2 To rows.Count
        r = rows(i)
        If UBound(r) >= 3 Then
            db.Execute "INSERT INTO tblTradeLane (OriginCode, DestinationCode, Mode, TradeLane) VALUES ('" & Q(r(0)) & "','" & _
                       Q(r(1)) & "','" & Q(r(2)) & "','" & Q(r(3)) & "')", dbFailOnError
        End If
    Next i
End Sub

Public Sub CV_TradeLanes()
    Dim f As String, db As DAO.Database
    Select Case MsgBox("Yes: replace the trade-lane map with a CSV file (OriginCode, DestinationCode, Mode, TradeLane)." & vbCrLf & _
                       "No: open the map to add or change a lane.", vbYesNoCancel + vbQuestion, "Trade lanes")
    Case vbYes
        f = PickFile("Choose the trade-lane map (CSV)")
        If Len(f) = 0 Then Exit Sub
        Set db = CurrentDb
        db.Execute "DELETE FROM tblTradeLane", dbFailOnError
        LoadLaneMap db, f
        MsgBox DCount("*", "tblTradeLane") & " lanes loaded.", vbInformation, "Trade lanes"
    Case vbNo
        DoCmd.OpenTable "tblTradeLane", acViewNormal, acEdit
    End Select
End Sub

Public Sub CV_Decisions()
    MsgBox "Set a decision's Status to Approved only after Finance has recorded it in 05_Decision_Register.md, " & _
           "and fill in RecordedBy and RecordedOn. In a LIVE data file, a measure stays not rated while a decision " & _
           "it depends on is not Approved. In MODEL the decisions are stated assumptions and do not change any rating.", _
           vbInformation, "Decisions"
    DoCmd.OpenTable "tblDecision", acViewNormal, acEdit
End Sub

Public Sub CV_Targets()
    MsgBox "Enter new targets as new rows with the month from which they apply (EffectiveFromYM, for example 202701). " & _
           "Do not change rows that released reports already used.", vbInformation, "Targets"
    DoCmd.OpenTable "tblTarget", acViewNormal, acEdit
End Sub

' ---------------------------------------------------------------- views for Power Query (released reports only)
Private Sub CreatePowerQueryViews(ByVal db As DAO.Database)
    Const REL As String = " INNER JOIN tblReport AS r ON t.ReportID = r.ReportID WHERE r.Status = 'Released'"
    MakeView db, "qry_L_KPI", "SELECT t.ReportID, r.PeriodYM, t.SortOrder, t.KPI_ID, t.Label, t.Unit, t.KValue AS [Value], " & _
        "t.DisplayValue, t.PriorValue, t.DisplayPriorValue, t.ChangeValue AS [Change], t.ChangeUnit, t.DisplayChange, t.Target, " & _
        "t.WatchLevel, t.Better, t.Status, t.StatusReason, t.Numerator, t.Denominator, t.Coverage, t.DisplayNumerator, " & _
        "t.DisplayDenominator, t.DisplayCoverage, t.Basis FROM tblRptKPI AS t" & REL & " ORDER BY t.ReportID, t.SortOrder"
    MakeView db, "qry_L_Trend", "SELECT r.PeriodYM, t.ReportID, t.KPI_ID, t.Label, t.KValue AS [Value], t.DisplayValue, t.Status " & _
        "FROM tblRptKPI AS t" & REL & " AND r.Seq = (SELECT Max(r2.Seq) FROM tblReport AS r2 WHERE r2.PeriodYM = r.PeriodYM " & _
        "AND r2.Status = 'Released')" & " ORDER BY r.PeriodYM, t.SortOrder"
    MakeView db, "qry_L_Branch", "SELECT t.* FROM tblRptBranch AS t" & REL & " ORDER BY t.ReportID, t.BranchCode"
    MakeView db, "qry_L_Lane", "SELECT t.* FROM tblRptLane AS t" & REL & " ORDER BY t.ReportID, t.SortOrder"
    MakeView db, "qry_L_Customer", "SELECT t.* FROM tblRptCustomer AS t" & REL & " ORDER BY t.ReportID, t.SortOrder"
    MakeView db, "qry_L_AR", "SELECT t.* FROM tblRptAR AS t" & REL & " AND t.Section <> 'Unbilled revenue by branch'" & " ORDER BY t.ReportID, t.SortOrder"
    MakeView db, "qry_L_Unbilled", "SELECT t.ReportID, t.Item AS BranchCode, t.AmountUSD, t.Items FROM tblRptAR AS t" & REL & _
        " AND t.Section = 'Unbilled revenue by branch'" & " ORDER BY t.ReportID, t.SortOrder"
    MakeView db, "qry_L_Arrival", "SELECT t.ReportID, t.SortOrder, t.TradeLane, t.Mode, t.ArrivalsMeasured, t.ArrivalsOnTime " & _
        "FROM tblRptLane AS t" & REL & " ORDER BY t.ReportID, t.SortOrder"
    MakeView db, "qry_L_JobClose", "SELECT t.ReportID, t.BranchCode, t.JobsDue, t.JobsClosedLate FROM tblRptBranch AS t" & REL & " ORDER BY t.ReportID, t.BranchCode"
    MakeView db, "qry_L_Yield", "SELECT t.ReportID, t.Measure, t.CohortYM, t.HousesDeparted, t.HousesClosed, t.VolumeDeparted, " & _
        "t.VolumeClosed, t.Coverage, t.GPClosed, t.YieldValue AS [Yield], t.DisplayYield, t.DisplayCoverage, t.Status, t.StatusReason " & _
        "FROM tblRptYield AS t" & REL & " ORDER BY t.ReportID, t.Measure, t.CohortYM"
    MakeView db, "qry_L_Quality", "SELECT t.ReportID, t.SortOrder, t.Code, t.Cnt AS [Count], t.Message FROM tblRptQuality AS t" & REL & " ORDER BY t.ReportID, t.SortOrder"
    MakeView db, "qry_L_Manifest", "SELECT t.ReportID, t.PeriodYM, t.Seq, t.DataClass, t.CutoffLocalDate, t.ReleasedAt, " & _
        "t.ReplacesReportID, t.Reason, t.DefinitionSet, t.TargetSet, (SELECT Max(r2.Seq) FROM tblReport AS r2 WHERE " & _
        "r2.PeriodYM = t.PeriodYM AND r2.Status = 'Released') = t.Seq AS IsLatestForPeriod FROM tblReport AS t WHERE t.Status = 'Released'" & " ORDER BY t.ReportID"
    MakeView db, "qry_L_Definitions", "SELECT d.KPI_ID, d.SortOrder, d.Label, d.FullName, d.Unit, d.Definition, d.Basis, d.Owner, " & _
        "d.Better, (SELECT s.SettingValue FROM tblSettings AS s WHERE s.SettingKey = 'DataClass') AS DataClass FROM tblDefinition AS d" & " ORDER BY d.SortOrder"
End Sub

Private Sub MakeView(ByVal db As DAO.Database, ByVal name As String, ByVal sql As String)
    db.CreateQueryDef name, sql
End Sub
