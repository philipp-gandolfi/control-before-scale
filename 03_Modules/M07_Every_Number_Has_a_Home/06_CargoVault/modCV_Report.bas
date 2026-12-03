Attribute VB_Name = "modCV_Report"
Option Compare Database
Option Explicit

' CargoVault - Prepare monthly report (sources, checks REP-001 to REP-005, the twelve measures and all
' detail views), draft review sheet, Release monthly report (REP-004, REP-006, REP-007, receipt).
' The rules mirror the verified reference calculations shipped in 09_Sample_Data/generator.

Private mP As Long, mCutoff As Date, mSrc(1 To 6) As Long, mReport As String
Private mDecisionNote As String

' ---------------------------------------------------------------- sources
Public Function CV_ProposeSources(ByVal periodYM As Long) As Variant
    ' (1) E01 ... (6) E06 as FileIDs; 0 when nothing qualifies.
    Dim s(1 To 6) As Long, v As Variant, asof As Variant, cutoff As Date, k As Long
    cutoff = CV_MonthEnd(periodYM)
    v = DLookup("FileID", "tblImportFile", "Kind='E02' AND Status='Accepted' AND FinancePeriodYM='" & periodYM & _
                "' AND SourceAsOfUTC=" & JetDate(DMax("SourceAsOfUTC", "tblImportFile", "Kind='E02' AND Status='Accepted' AND FinancePeriodYM='" & periodYM & "'")))
    s(2) = Nz(v, 0)
    If s(2) > 0 Then
        asof = DLookup("SourceAsOfUTC", "tblImportFile", "FileID=" & s(2))
        v = DMax("SourceAsOfUTC", "tblImportFile", "Kind='E01' AND Status='Accepted' AND SourceAsOfUTC<=" & JetDate(asof))
        If Not IsNull(v) Then s(1) = Nz(DLookup("FileID", "tblImportFile", "Kind='E01' AND Status='Accepted' AND SourceAsOfUTC=" & JetDate(v)), 0)
    End If
    For k = 3 To 6
        v = DMax("SourceAsOfUTC", "tblImportFile", "Kind='E0" & k & "' AND Status='Accepted' AND ReportAsOfLocalDate=" & JetDate(cutoff))
        If Not IsNull(v) Then
            s(k) = Nz(DLookup("FileID", "tblImportFile", "Kind='E0" & k & "' AND Status='Accepted' AND ReportAsOfLocalDate=" & _
                              JetDate(cutoff) & " AND SourceAsOfUTC=" & JetDate(v)), 0)
        End If
    Next k
    CV_ProposeSources = s
End Function

' ---------------------------------------------------------------- prepare
Public Function CV_PrepareReport(ByVal periodYM As Long, ByVal sources As Variant) As String
    Dim k As Long, problems As String, rid As String, seq As Long, released As Variant, draft As Variant, msg As String
    mP = periodYM
    mCutoff = CV_MonthEnd(periodYM)
    For k = 1 To 6
        mSrc(k) = Nz(sources(k), 0)
        If mSrc(k) = 0 Then problems = problems & "REP-001 " & CV_Msg("REP-001") & " (E0" & k & ")" & vbCrLf
    Next k
    If Len(problems) = 0 Then problems = SourceProblems()
    If Len(problems) > 0 Then
        MsgBox "The draft was not prepared:" & vbCrLf & vbCrLf & problems, vbExclamation, "Prepare monthly report"
        Exit Function
    End If
    released = DMax("Seq", "tblReport", "PeriodYM='" & mP & "' AND Status='Released'")
    draft = DLookup("ReportID", "tblReport", "PeriodYM='" & mP & "' AND Status='Draft'")
    If Not IsNull(draft) Then
        rid = draft
    Else
        seq = Nz(DMax("Seq", "tblReport", "PeriodYM='" & mP & "'"), 0) + 1
        rid = "RPT-" & mP & "-" & Format$(seq, "00")
        CurrentDb.Execute "INSERT INTO tblReport (ReportID, PeriodYM, Seq, Status, DataClass) VALUES ('" & rid & "','" & mP & "'," & _
                          seq & ",'Draft','" & Q(CV_Get("DataClass")) & "')", dbFailOnError
    End If
    If Not IsNull(released) Then
        msg = "REP-006 " & CV_Msg("REP-006") & " This draft is a correction (" & rid & "); its release needs a reason." & vbCrLf
    End If
    mReport = rid
    CurrentDb.Execute "UPDATE tblReport SET CutoffLocalDate=" & JetDate(mCutoff) & ", SrcE01=" & mSrc(1) & ", SrcE02=" & mSrc(2) & _
        ", SrcE03=" & mSrc(3) & ", SrcE04=" & mSrc(4) & ", SrcE05=" & mSrc(5) & ", SrcE06=" & mSrc(6) & ", PreparedAt=Now(), PreparedBy='" & _
        Q(CV_UserName()) & "', DefinitionSet='" & Q(CV_Get("DefinitionSet")) & "', TargetSet='" & Q(CV_Get("TargetSet")) & "' WHERE ReportID='" & rid & "'", dbFailOnError
    Calculate
    If DCount("*", "tblImportFile", "IsOpenError=True") > 0 Then msg = msg & "REP-004 " & CV_Msg("REP-004") & vbCrLf
    If Len(mDecisionNote) > 0 Then msg = msg & "REP-005 " & CV_Msg("REP-005") & " " & mDecisionNote & vbCrLf
    CurrentDb.Execute "UPDATE tblReport SET Blockers='" & Q(Left$(Replace(msg, vbCrLf, " "), 255)) & "' WHERE ReportID='" & rid & "'", dbFailOnError
    MsgBox DraftSummary(rid) & IIf(Len(msg) > 0, vbCrLf & msg, ""), vbInformation, "Draft " & rid
    CV_PrepareReport = rid
End Function

Private Function SourceProblems() As String
    Dim k As Long, f As Variant, s As String, ctlRev As Variant, rev As Variant
    For k = 1 To 6
        f = DLookup("Kind", "tblImportFile", "FileID=" & mSrc(k) & " AND Status='Accepted'")
        If Nz(f, "") <> "E0" & k Then s = s & "REP-001 " & CV_Msg("REP-001") & " (E0" & k & ")" & vbCrLf
    Next k
    If Len(s) > 0 Then SourceProblems = s: Exit Function
    If Nz(DLookup("FinancePeriodYM", "tblImportFile", "FileID=" & mSrc(2)), "") <> CStr(mP) Then s = s & "REP-002 " & CV_Msg("REP-002") & " (E02 period)" & vbCrLf
    If DLookup("ReportAsOfLocalDate", "tblImportFile", "FileID=" & mSrc(1)) <= mCutoff Then s = s & "REP-002 " & CV_Msg("REP-002") & " (E01 is not after the cutoff)" & vbCrLf
    For k = 3 To 6
        If DLookup("ReportAsOfLocalDate", "tblImportFile", "FileID=" & mSrc(k)) <> mCutoff Then s = s & "REP-002 " & CV_Msg("REP-002") & " (E0" & k & ")" & vbCrLf
    Next k
    rev = DSum("AmountReport", "rawE02", "FileID=" & mSrc(2) & " AND LineClass='Revenue'")
    ctlRev = DLookup("ControlRevenueUSD", "ctlE07", "ExpectedFileName='" & Q(DLookup("FileName", "tblImportFile", "FileID=" & mSrc(2))) & "'")
    If Not IsNull(ctlRev) Then
        If Abs(CDbl(Nz(rev, 0)) - CDbl(ctlRev)) >= 0.005 Then s = s & "REP-003 " & CV_Msg("REP-003") & vbCrLf
    End If
    SourceProblems = s
End Function

' ---------------------------------------------------------------- data access helpers
Private Function Fetch(ByVal sql As String, ByRef cols As Object, ByRef n As Long) As Variant
    Dim rs As DAO.Recordset, i As Long
    Set rs = CurrentDb.OpenRecordset(sql, dbOpenSnapshot)
    Set cols = CreateObject("Scripting.Dictionary")
    For i = 0 To rs.Fields.Count - 1
        cols(rs.Fields(i).Name) = i
    Next i
    n = 0
    If Not rs.EOF Then
        rs.MoveLast: rs.MoveFirst
        n = rs.RecordCount
        Fetch = rs.GetRows(n)
    End If
    rs.Close
End Function

Private Function S_(ByRef a As Variant, ByVal c As Object, ByVal col As String, ByVal i As Long) As String
    S_ = Nz(a(c(col), i), "")
End Function

Private Function D_(ByRef a As Variant, ByVal c As Object, ByVal col As String, ByVal i As Long) As Variant
    D_ = a(c(col), i)
End Function

Private Function N_(ByRef a As Variant, ByVal c As Object, ByVal col As String, ByVal i As Long) As Double
    N_ = CDbl(Nz(a(c(col), i), 0))
End Function

Private Sub Bump(ByVal d As Object, ByVal key As String, ByVal amount As Double)
    If d.Exists(key) Then d(key) = d(key) + amount Else d(key) = amount
End Sub

Private Function Lane(ByVal lanes As Object, ByVal o As String, ByVal de As String, ByVal m As String) As String
    If lanes.Exists(o & "|" & de & "|" & m) Then Lane = lanes(o & "|" & de & "|" & m) Else Lane = ""
End Function

' ---------------------------------------------------------------- the calculation
Private Sub Calculate()
    Dim db As DAO.Database, c1 As Object, c2 As Object, c3 As Object, c4 As Object, c5 As Object, c6 As Object, cl As Object
    Dim e1 As Variant, e2 As Variant, e3 As Variant, e4 As Variant, e5 As Variant, e6 As Variant, lm As Variant
    Dim n1 As Long, n2 As Long, n3 As Long, n4 As Long, n5 As Long, n6 As Long, nl As Long, i As Long, j As Long
    Dim lanes As Object, approved As Object, rcid As Object, unapproved As Object
    Dim kv As Object, num As Object, den As Object, cov As Object
    Dim atd As Variant, eta As Variant, base As Variant, ata As Variant, canc As Variant, obs As Variant
    Dim valid As Boolean, isCanc As Boolean, dep As Long, teu As Double, kg As Double, br As String, ln As String, md As String
    Dim depBr As Object, meaBr As Object, metBr As Object, meaLn As Object, metLn As Object, cohort As Long, mea As Long, met As Long
    Dim rev As Double, cost As Double, amt As Double, sgn As Double, revBr As Object, gpBr As Object, revLn As Object, gpLn As Object
    Dim housesLn As Object, seenLn As Object, key As String, grp As String, k10 As Object, cust As Object, custRev As Object
    Dim custGp As Object, custHouses As Object, seenCust As Object, pos As Double, over As Double, posC As Object, overC As Object
    Dim aging(1 To 5) As Double, credits As Double, dpd As Long, openAr As Double, dueBr As Object, lateBr As Object
    Dim due As Long, late As Long, dl As Date, closedD As Variant, unb As Double, unbBr As Object, unbCnt As Object
    Dim q(1 To 9) As Long, gpHouse As Object, recHouse As Object, keysArr As Variant

    Dim tol As Long, closeDays As Long
    Set db = CurrentDb
    tol = CLng(CV_Get("ArrivalToleranceDays", "1")): closeDays = CLng(CV_Get("JobCloseDays", "10"))
    Set kv = CreateObject("Scripting.Dictionary"): Set num = CreateObject("Scripting.Dictionary")
    Set den = CreateObject("Scripting.Dictionary"): Set cov = CreateObject("Scripting.Dictionary")

    ' reference tables
    Set lanes = CreateObject("Scripting.Dictionary")
    lm = Fetch("SELECT OriginCode, DestinationCode, Mode, TradeLane FROM tblTradeLane", cl, nl)
    For i = 0 To nl - 1
        lanes(S_(lm, cl, "OriginCode", i) & "|" & S_(lm, cl, "DestinationCode", i) & "|" & S_(lm, cl, "Mode", i)) = S_(lm, cl, "TradeLane", i)
    Next i
    e6 = Fetch("SELECT CustomerCode, ReportingCustomerID, IsApproved FROM rawE06 WHERE FileID=" & mSrc(6), c6, n6)
    Set approved = CreateObject("Scripting.Dictionary"): Set rcid = CreateObject("Scripting.Dictionary")
    Set unapproved = CreateObject("Scripting.Dictionary")
    For i = 0 To n6 - 1
        approved(S_(e6, c6, "CustomerCode", i)) = (S_(e6, c6, "IsApproved", i) = "1")
        rcid(S_(e6, c6, "CustomerCode", i)) = S_(e6, c6, "ReportingCustomerID", i)
        If S_(e6, c6, "IsApproved", i) = "0" Then unapproved(S_(e6, c6, "CustomerCode", i)) = True
    Next i

    ' ---- shipments (E01) with the first observed ETA
    e1 = Fetch("SELECT r.*, f.BaseETA, f.ObsLocalDate FROM rawE01 AS r LEFT JOIN tblFirstETA AS f ON r.ShipmentID = f.ShipmentID " & _
               "WHERE r.FileID=" & mSrc(1), c1, n1)
    Set depBr = CreateObject("Scripting.Dictionary"): Set meaBr = CreateObject("Scripting.Dictionary")
    Set metBr = CreateObject("Scripting.Dictionary"): Set meaLn = CreateObject("Scripting.Dictionary")
    Set metLn = CreateObject("Scripting.Dictionary")
    For i = 0 To n1 - 1
        atd = D_(e1, c1, "ATDLocalDate", i): ata = D_(e1, c1, "ATALocalDate", i): canc = D_(e1, c1, "CancelledAtLocal", i)
        base = D_(e1, c1, "BaseETA", i): obs = D_(e1, c1, "ObsLocalDate", i): eta = D_(e1, c1, "CurrentETALocalDate", i)
        isCanc = (S_(e1, c1, "IsCancelled", i) = "1")
        br = S_(e1, c1, "BranchCode", i)
        md = S_(e1, c1, "Mode", i)
        ln = Lane(lanes, S_(e1, c1, "OriginCode", i), S_(e1, c1, "DestinationCode", i), md)
        If ln = "" Then ln = "Unmapped lane"
        valid = True
        If isCanc And Not IsNull(canc) Then
            If canc <= mCutoff Then valid = False
        End If
        If valid And Not IsNull(atd) Then
            If CV_YM(atd) = mP And atd <= mCutoff Then
                dep = dep + 1
                Bump depBr, br, 1
                If S_(e1, c1, "ServiceType", i) = "FCL" Then teu = teu + N_(e1, c1, "AllocatedFCLTEU", i)
                If md = "AIR" Then kg = kg + N_(e1, c1, "AirChargeableKg", i)
            End If
        End If
        ' arrivals: houses due in the month by their first observed ETA
        If Not IsNull(base) Then
            If CV_YM(base) = mP And base <= mCutoff Then
                valid = True
                If isCanc And Not IsNull(canc) Then
                    If canc < base Then valid = False
                End If
                If valid Then
                    cohort = cohort + 1
                    If IsNull(atd) Then
                        valid = True
                    Else
                        valid = (obs <= atd)
                    End If
                    If valid Then
                        mea = mea + 1
                        Bump meaBr, br, 1
                        Bump meaLn, ln & "|" & md, 1
                        If Not IsNull(ata) Then
                            If ata <= base + tol Then
                                met = met + 1
                                Bump metBr, br, 1
                                Bump metLn, ln & "|" & md, 1
                            End If
                        End If
                    End If
                End If
            End If
        End If
        ' quality checks on the shipments file
        If Not IsNull(atd) Then
            If CV_YM(atd) = mP Then
                If unapproved.Exists(S_(e1, c1, "CustomerCode", i)) Then q(1) = q(1) + 1
                If Lane(lanes, S_(e1, c1, "OriginCode", i), S_(e1, c1, "DestinationCode", i), md) = "" Then q(4) = q(4) + 1
            End If
        End If
        If Not IsNull(eta) And IsNull(ata) And Not isCanc And Not IsNull(atd) Then
            If eta <= mCutoff Then q(5) = q(5) + 1
        End If
    Next i
    kv("KPI01") = dep: kv("KPI05") = teu: kv("KPI06") = kg
    If mea > 0 Then kv("KPI07") = met / mea Else kv("KPI07") = Null
    num("KPI07") = met: den("KPI07") = mea
    If cohort > 0 Then cov("KPI07") = mea / cohort Else cov("KPI07") = Null
    q(3) = cohort - mea

    ' ---- finance (E02)
    e2 = Fetch("SELECT * FROM rawE02 WHERE FileID=" & mSrc(2), c2, n2)
    Set revBr = CreateObject("Scripting.Dictionary"): Set gpBr = CreateObject("Scripting.Dictionary")
    Set revLn = CreateObject("Scripting.Dictionary"): Set gpLn = CreateObject("Scripting.Dictionary")
    Set housesLn = CreateObject("Scripting.Dictionary"): Set seenLn = CreateObject("Scripting.Dictionary")
    Set k10 = CreateObject("Scripting.Dictionary"): Set custRev = CreateObject("Scripting.Dictionary")
    Set custGp = CreateObject("Scripting.Dictionary"): Set custHouses = CreateObject("Scripting.Dictionary")
    Set seenCust = CreateObject("Scripting.Dictionary"): Set gpHouse = CreateObject("Scripting.Dictionary")
    For i = 0 To n2 - 1
        amt = N_(e2, c2, "AmountReport", i)
        If S_(e2, c2, "LineClass", i) = "Revenue" Then sgn = amt Else sgn = -amt
        br = S_(e2, c2, "BranchCode", i): md = S_(e2, c2, "Mode", i)
        ln = Lane(lanes, S_(e2, c2, "OriginCode", i), S_(e2, c2, "DestinationCode", i), md)
        If ln = "" Then ln = "Unmapped lane"
        key = ln & "|" & md
        Bump gpBr, br, sgn: Bump gpLn, key, sgn
        If S_(e2, c2, "LineClass", i) = "Revenue" Then
            rev = rev + amt
            Bump revBr, br, amt: Bump revLn, key, amt
            ' KPI10 groups: reporting customer from the finance line when the customer is approved
            If S_(e2, c2, "ReportingCustomerID", i) <> "" And IsApproved(approved, S_(e2, c2, "CustomerCode", i)) Then
                grp = S_(e2, c2, "ReportingCustomerID", i)
            Else
                grp = "UNAPPROVED:" & S_(e2, c2, "CustomerCode", i)
            End If
            Bump k10, grp, amt
            If amt < 0 Then q(7) = q(7) + 1
        Else
            cost = cost + amt
        End If
        If S_(e2, c2, "ShipmentID", i) = "" Then
            q(2) = q(2) + 1
        Else
            If Not seenLn.Exists(key & "|" & S_(e2, c2, "ShipmentID", i)) Then
                seenLn(key & "|" & S_(e2, c2, "ShipmentID", i)) = True
                Bump housesLn, key, 1
            End If
            ' customer view: reporting customer from the customer master
            grp = CustomerGroup(S_(e2, c2, "CustomerCode", i), approved, rcid)
            If S_(e2, c2, "LineClass", i) = "Revenue" Then Bump custRev, grp, amt Else Bump custRev, grp, 0
            Bump custGp, grp, sgn
            If Not seenCust.Exists(grp & "|" & S_(e2, c2, "ShipmentID", i)) Then
                seenCust(grp & "|" & S_(e2, c2, "ShipmentID", i)) = True
                Bump custHouses, grp, 1
            End If
            If Not IsNull(D_(e2, c2, "RecognitionDateLocal", i)) Then Bump gpHouse, S_(e2, c2, "ShipmentID", i), sgn
        End If
    Next i
    kv("KPI02") = rev
    kv("KPI03") = rev - cost
    If rev > 0 Then kv("KPI04") = (rev - cost) / rev Else kv("KPI04") = Null
    kv("KPI10") = TopTenShare(k10)
    For Each keysArr In gpHouse.Keys
        If gpHouse(keysArr) < 0 Then q(6) = q(6) + 1
    Next keysArr

    ' ---- receivables (E03)
    e3 = Fetch("SELECT CustomerCode, DueDateLocal, OpenAmountReport FROM rawE03 WHERE FileID=" & mSrc(3), c3, n3)
    Set posC = CreateObject("Scripting.Dictionary"): Set overC = CreateObject("Scripting.Dictionary")
    For i = 0 To n3 - 1
        amt = N_(e3, c3, "OpenAmountReport", i)
        openAr = openAr + amt
        If amt > 0 Then
            pos = pos + amt
            dpd = mCutoff - D_(e3, c3, "DueDateLocal", i)
            grp = CustomerGroup(S_(e3, c3, "CustomerCode", i), approved, rcid)
            Bump posC, grp, amt
            If dpd > 30 Then over = over + amt: Bump overC, grp, amt
            If dpd <= 0 Then
                aging(1) = aging(1) + amt
            ElseIf dpd <= 30 Then
                aging(2) = aging(2) + amt
            ElseIf dpd <= 60 Then
                aging(3) = aging(3) + amt
            ElseIf dpd <= 90 Then
                aging(4) = aging(4) + amt
            Else
                aging(5) = aging(5) + amt
            End If
        ElseIf amt < 0 Then
            credits = credits + amt
        End If
    Next i
    kv("KPI08") = openAr
    If pos > 0 Then kv("KPI09") = over / pos Else kv("KPI09") = Null
    num("KPI09") = over: den("KPI09") = pos

    ' ---- jobs (E04)
    e4 = Fetch("SELECT FinanceJobID, BranchCode, OpsCompletedDateLocal, IsFinanciallyClosed, FinancialClosedDateLocal, IsCancelled " & _
               "FROM rawE04 WHERE FileID=" & mSrc(4), c4, n4)
    Set dueBr = CreateObject("Scripting.Dictionary"): Set lateBr = CreateObject("Scripting.Dictionary")
    For i = 0 To n4 - 1
        If S_(e4, c4, "IsCancelled", i) <> "1" And Not IsNull(D_(e4, c4, "OpsCompletedDateLocal", i)) Then
            dl = D_(e4, c4, "OpsCompletedDateLocal", i) + closeDays
            If CV_YM(dl) = mP And dl <= mCutoff Then
                due = due + 1
                Bump dueBr, S_(e4, c4, "BranchCode", i), 1
                closedD = D_(e4, c4, "FinancialClosedDateLocal", i)
                If IsNull(closedD) Then
                    late = late + 1: Bump lateBr, S_(e4, c4, "BranchCode", i), 1
                ElseIf closedD > dl Then
                    late = late + 1: Bump lateBr, S_(e4, c4, "BranchCode", i), 1
                End If
            End If
        End If
    Next i
    If due > 0 Then kv("KPI12") = late / due Else kv("KPI12") = Null
    num("KPI12") = late: den("KPI12") = due

    ' ---- unbilled (E05)
    e5 = Fetch("SELECT BranchCode, BalanceReport FROM rawE05 WHERE FileID=" & mSrc(5), c5, n5)
    Set unbBr = CreateObject("Scripting.Dictionary"): Set unbCnt = CreateObject("Scripting.Dictionary")
    For i = 0 To n5 - 1
        amt = N_(e5, c5, "BalanceReport", i)
        unb = unb + amt
        Bump unbBr, S_(e5, c5, "BranchCode", i), amt
        Bump unbCnt, S_(e5, c5, "BranchCode", i), 1
    Next i
    kv("KPI11") = unb

    ' ---- write the report
    db.Execute "DELETE FROM tblRptKPI WHERE ReportID='" & mReport & "'", dbFailOnError
    db.Execute "DELETE FROM tblRptBranch WHERE ReportID='" & mReport & "'", dbFailOnError
    db.Execute "DELETE FROM tblRptLane WHERE ReportID='" & mReport & "'", dbFailOnError
    db.Execute "DELETE FROM tblRptCustomer WHERE ReportID='" & mReport & "'", dbFailOnError
    db.Execute "DELETE FROM tblRptAR WHERE ReportID='" & mReport & "'", dbFailOnError
    db.Execute "DELETE FROM tblRptQuality WHERE ReportID='" & mReport & "'", dbFailOnError
    db.Execute "DELETE FROM tblRptYield WHERE ReportID='" & mReport & "'", dbFailOnError
    WriteKpis kv, num, den, cov
    WriteBranches revBr, gpBr, depBr, meaBr, metBr, dueBr, lateBr, unbBr, unbCnt
    WriteLanes revLn, gpLn, housesLn, meaLn, metLn
    WriteCustomers custRev, custGp, custHouses, posC, overC, q
    WriteAR aging, credits, unbBr, unbCnt
    WriteQuality q
    WriteYield e1, c1, n1
End Sub

Private Function IsApproved(ByVal approved As Object, ByVal code As String) As Boolean
    If approved.Exists(code) Then IsApproved = (approved(code) = True)
End Function

Private Function CustomerGroup(ByVal code As String, ByVal approved As Object, ByVal rcid As Object) As String
    CustomerGroup = "UNAPPROVED"
    If approved.Exists(code) Then
        If approved(code) = True And Len(rcid(code)) > 0 Then CustomerGroup = rcid(code)
    End If
End Function

Private Function TopTenShare(ByVal groups As Object) As Variant
    Dim vals() As Double, n As Long, k As Variant, i As Long, j As Long, t As Double, top As Double, tot As Double
    ReDim vals(0 To groups.Count)
    For Each k In groups.Keys
        If groups(k) > 0 Then vals(n) = groups(k): n = n + 1
    Next k
    If n = 0 Then TopTenShare = Null: Exit Function
    For i = 0 To n - 2
        For j = i + 1 To n - 1
            If vals(j) > vals(i) Then t = vals(i): vals(i) = vals(j): vals(j) = t
        Next j
    Next i
    For i = 0 To n - 1
        tot = tot + vals(i)
        If i < 10 Then top = top + vals(i)
    Next i
    TopTenShare = top / tot
End Function

' ---------------------------------------------------------------- measures, targets and status
Private Function TargetOf(ByVal kpi As String, ByRef target As Variant, ByRef watch As Variant) As Boolean
    Dim ym As Variant
    target = Null: watch = Null
    ym = DMax("EffectiveFromYM", "tblTarget", "KPI_ID='" & kpi & "' AND EffectiveFromYM<='" & mP & "'")
    If IsNull(ym) Then Exit Function
    target = DLookup("Target", "tblTarget", "KPI_ID='" & kpi & "' AND EffectiveFromYM='" & ym & "'")
    watch = DLookup("WatchLevel", "tblTarget", "KPI_ID='" & kpi & "' AND EffectiveFromYM='" & ym & "'")
    TargetOf = Not IsNull(target)
End Function

Private Function OpenDecisions(ByVal kpi As String) As String
    Dim rs As DAO.Recordset, s As String
    If CV_Get("DataClass") <> "LIVE" Then Exit Function
    Set rs = CurrentDb.OpenRecordset("SELECT DecisionID FROM tblDecision WHERE Status<>'Approved' AND (','" & _
                                     " & AffectedMeasures & ',') LIKE '*," & kpi & ",*' ORDER BY DecisionID", dbOpenSnapshot)
    Do While Not rs.EOF
        s = s & IIf(Len(s) > 0, ", ", "") & rs!DecisionID
        rs.MoveNext
    Loop
    rs.Close
    OpenDecisions = s
End Function

Private Sub RateMeasure(ByVal kpi As String, ByVal v As Variant, ByVal coverage As Variant, ByVal better As String, _
                        ByVal target As Variant, ByVal watch As Variant, ByRef st As String, ByRef reason As String)
    Dim open_ As String, minCov As Double
    st = "Not rated": reason = ""
    minCov = Val(CV_Get("MinCoverage", "0.8"))
    open_ = OpenDecisions(kpi)
    If IsNull(v) Then reason = "no value": Exit Sub
    If Len(open_) > 0 Then
        If InStr(open_, ",") > 0 Then reason = "decisions " & open_ & " open" Else reason = "decision " & open_ & " open"
        If InStr(mDecisionNote, open_) = 0 Then mDecisionNote = mDecisionNote & kpi & ": " & reason & ". "
        Exit Sub
    End If
    If kpi = "KPI07" And Not IsNull(coverage) Then
        If coverage < minCov Then
            reason = "coverage " & Replace(CV_Pct(coverage), "%", "") & "%, minimum " & CStr(CLng(minCov * 100)) & "%"
            Exit Sub
        End If
    End If
    If IsNull(target) Then reason = "no target set": Exit Sub
    If better = "higher" Then
        If v >= target Then
            st = "On plan"
        ElseIf v >= watch Then
            st = "Watch"
        Else
            st = "Critical"
        End If
    Else
        If v <= target Then
            st = "On plan"
        ElseIf v <= watch Then
            st = "Watch"
        Else
            st = "Critical"
        End If
    End If
End Sub

Private Function Shown(ByVal unit As String, ByVal v As Variant) As String
    v = V_(v)
    If IsNull(v) Then Shown = "n/a": Exit Function
    Select Case unit
    Case "usd": Shown = CV_Usd(v)
    Case "pct": Shown = CV_Pct(v)
    Case Else: Shown = CV_Count(v)
    End Select
End Function

Private Sub WriteKpis(ByVal kv As Object, ByVal num As Object, ByVal den As Object, ByVal cov As Object)
    Dim rs As DAO.Recordset, d As DAO.Recordset, v As Variant, pv As Variant, t As Variant, w As Variant, st As String, why As String
    Dim prior As Variant, ch As Variant, unit As String, coverage As Variant
    prior = PriorReport()
    Set d = CurrentDb.OpenRecordset("SELECT * FROM tblDefinition WHERE KPI_ID LIKE 'KPI*' ORDER BY SortOrder", dbOpenSnapshot)
    Set rs = CurrentDb.OpenRecordset("tblRptKPI", dbOpenDynaset, dbAppendOnly)
    Do While Not d.EOF
        unit = d!Unit
        v = kv(CStr(d!KPI_ID))
        If cov.Exists(CStr(d!KPI_ID)) Then coverage = cov(CStr(d!KPI_ID)) Else coverage = Null
        pv = Null
        If Not IsNull(prior) Then pv = DLookup("KValue", "tblRptKPI", "ReportID='" & prior & "' AND KPI_ID='" & d!KPI_ID & "'")
        TargetOf d!KPI_ID, t, w
        RateMeasure d!KPI_ID, v, coverage, d!Better, t, w, st, why
        rs.AddNew
        rs!ReportID = mReport: rs!KPI_ID = d!KPI_ID: rs!SortOrder = d!SortOrder: rs!Label = d!Label: rs!Unit = unit
        rs!KValue = v: rs!PriorValue = pv: rs!Target = t: rs!WatchLevel = w: rs!Better = d!Better
        rs!Status = st: rs!StatusReason = why: rs!Basis = d!Basis
        rs!DisplayValue = Shown(unit, v)
        If Not IsNull(pv) Then rs!DisplayPriorValue = Shown(unit, pv)
        If Not IsNull(v) And Not IsNull(pv) Then
            If unit = "pct" Then
                ch = CV_RoundHalfUp((v - pv) * 100, 1)
                rs!ChangeValue = ch: rs!ChangeUnit = "points": rs!DisplayChange = CV_Signed1(ch) & " pts"
            ElseIf pv <> 0 Then
                ch = CV_RoundHalfUp((v / pv - 1) * 100, 1)
                rs!ChangeValue = ch: rs!ChangeUnit = "percent": rs!DisplayChange = CV_Signed1(ch) & "%"
            End If
        End If
        If num.Exists(CStr(d!KPI_ID)) Then
            rs!Numerator = num(CStr(d!KPI_ID)): rs!Denominator = den(CStr(d!KPI_ID))
            If unit = "pct" And d!KPI_ID = "KPI09" Then
                rs!DisplayNumerator = CV_Usd(num(CStr(d!KPI_ID))): rs!DisplayDenominator = CV_Usd(den(CStr(d!KPI_ID)))
            Else
                rs!DisplayNumerator = CV_Count(num(CStr(d!KPI_ID))): rs!DisplayDenominator = CV_Count(den(CStr(d!KPI_ID)))
            End If
        End If
        If Not IsNull(coverage) Then rs!Coverage = coverage: rs!DisplayCoverage = CV_Pct(coverage)
        rs.Update
        d.MoveNext
    Loop
    rs.Close: d.Close
End Sub

Private Function PriorReport() As Variant
    ' The released report of the prior month (the latest correction if there is one).
    Dim seq As Variant, p As Long
    p = CV_PriorYM(mP)
    seq = DMax("Seq", "tblReport", "PeriodYM='" & p & "' AND Status='Released'")
    If IsNull(seq) Then PriorReport = Null Else PriorReport = DLookup("ReportID", "tblReport", "PeriodYM='" & p & "' AND Seq=" & seq)
End Function

' ---------------------------------------------------------------- detail views
Private Sub WriteBranches(ByVal revBr As Object, ByVal gpBr As Object, ByVal depBr As Object, ByVal meaBr As Object, _
                          ByVal metBr As Object, ByVal dueBr As Object, ByVal lateBr As Object, ByVal unbBr As Object, ByVal unbCnt As Object)
    Dim all As Object, k As Variant, rs As DAO.Recordset, arr As Variant
    Set all = CreateObject("Scripting.Dictionary")
    For Each k In revBr.Keys: all(k) = True: Next k
    For Each k In gpBr.Keys: all(k) = True: Next k
    For Each k In depBr.Keys: all(k) = True: Next k
    For Each k In dueBr.Keys: all(k) = True: Next k
    For Each k In unbBr.Keys: all(k) = True: Next k
    arr = SortedKeys(all)
    Set rs = CurrentDb.OpenRecordset("tblRptBranch", dbOpenDynaset, dbAppendOnly)
    For Each k In arr
        If Len(k) > 0 Then
            rs.AddNew
            rs!ReportID = mReport: rs!BranchCode = k
            rs!DepartedShipments = Nz(Pick(depBr, k), 0)
            rs!Revenue = CV_RoundHalfUp(Nz(Pick(revBr, k), 0), 2)
            rs!GrossProfit = CV_RoundHalfUp(Nz(Pick(gpBr, k), 0), 2)
            If Nz(Pick(revBr, k), 0) <> 0 Then rs!GrossMarginPct = CV_RoundHalfUp(Pick(gpBr, k) / Pick(revBr, k) * 100, 1)
            rs!ArrivalsMeasured = Nz(Pick(meaBr, k), 0): rs!ArrivalsOnTime = Nz(Pick(metBr, k), 0)
            rs!JobsDue = Nz(Pick(dueBr, k), 0): rs!JobsClosedLate = Nz(Pick(lateBr, k), 0)
            rs!UnbilledRevenue = CV_RoundHalfUp(Nz(Pick(unbBr, k), 0), 2): rs!UnbilledItems = Nz(Pick(unbCnt, k), 0)
            rs.Update
        End If
    Next k
    rs.Close
End Sub

Private Function Pick(ByVal d As Object, ByVal k As Variant) As Variant
    If d.Exists(k) Then Pick = d(k) Else Pick = Null
End Function

Private Function SortedKeys(ByVal d As Object) As Variant
    Dim a() As String, i As Long, j As Long, t As String, k As Variant
    If d.Count = 0 Then SortedKeys = Array(""): Exit Function
    ReDim a(0 To d.Count - 1)
    For Each k In d.Keys: a(i) = k: i = i + 1: Next k
    For i = 0 To UBound(a) - 1
        For j = i + 1 To UBound(a)
            If StrComp(a(j), a(i), vbBinaryCompare) < 0 Then t = a(i): a(i) = a(j): a(j) = t
        Next j
    Next i
    SortedKeys = a
End Function

Private Function ByValueDesc(ByVal d As Object, ByVal by As Object) As Variant
    ' keys of d ordered by the value in `by` (descending), stable on key order for ties
    Dim a() As String, i As Long, j As Long, t As String, k As Variant
    If d.Count = 0 Then ByValueDesc = Array(""): Exit Function
    ReDim a(0 To d.Count - 1)
    For Each k In SortedKeys(d): a(i) = k: i = i + 1: Next k
    For i = 1 To UBound(a)
        t = a(i): j = i - 1
        Do While j >= 0
            If Nz(Pick(by, a(j)), 0) >= Nz(Pick(by, t), 0) Then Exit Do
            a(j + 1) = a(j): j = j - 1
        Loop
        a(j + 1) = t
    Next i
    ByValueDesc = a
End Function

Private Sub WriteLanes(ByVal revLn As Object, ByVal gpLn As Object, ByVal housesLn As Object, ByVal meaLn As Object, ByVal metLn As Object)
    Dim all As Object, k As Variant, rs As DAO.Recordset, n As Long, parts() As String
    Set all = CreateObject("Scripting.Dictionary")
    For Each k In gpLn.Keys: all(k) = True: Next k
    For Each k In meaLn.Keys: all(k) = True: Next k
    Set rs = CurrentDb.OpenRecordset("tblRptLane", dbOpenDynaset, dbAppendOnly)
    For Each k In ByValueDesc(all, gpLn)
        If Len(k) > 0 Then
            n = n + 1
            parts = Split(k, "|")
            rs.AddNew
            rs!ReportID = mReport: rs!SortOrder = n: rs!TradeLane = parts(0): rs!Mode = parts(1)
            rs!HousesWithRevenue = Nz(Pick(housesLn, k), 0)
            rs!Revenue = CV_RoundHalfUp(Nz(Pick(revLn, k), 0), 2)
            rs!GrossProfit = CV_RoundHalfUp(Nz(Pick(gpLn, k), 0), 2)
            If Nz(Pick(revLn, k), 0) <> 0 Then rs!GrossMarginPct = CV_RoundHalfUp(Pick(gpLn, k) / Pick(revLn, k) * 100, 1)
            rs!ArrivalsMeasured = Nz(Pick(meaLn, k), 0): rs!ArrivalsOnTime = Nz(Pick(metLn, k), 0)
            rs.Update
        End If
    Next k
    rs.Close
End Sub

Private Sub WriteCustomers(ByVal custRev As Object, ByVal custGp As Object, ByVal custHouses As Object, ByVal posC As Object, _
                           ByVal overC As Object, ByRef q() As Long)
    Dim k As Variant, rs As DAO.Recordset, n As Long, r As Double, g As Double, p As Double, o As Double
    Dim minRev As Double, minAr As Double, w4 As Variant, w9 As Variant, t As Variant
    minRev = Val(CV_Get("BX203MinRevenue", "5000")): minAr = Val(CV_Get("BX204MinPositiveAR", "5000"))
    TargetOf "KPI04", t, w4
    TargetOf "KPI09", t, w9
    Set rs = CurrentDb.OpenRecordset("tblRptCustomer", dbOpenDynaset, dbAppendOnly)
    For Each k In ByValueDesc(custHouses, custRev)
        If Len(k) > 0 Then
            n = n + 1
            r = Nz(Pick(custRev, k), 0): g = Nz(Pick(custGp, k), 0): p = Nz(Pick(posC, k), 0): o = Nz(Pick(overC, k), 0)
            rs.AddNew
            rs!ReportID = mReport: rs!SortOrder = n: rs!ReportingCustomer = k
            rs!Houses = custHouses(k)
            rs!Revenue = CV_RoundHalfUp(r, 2): rs!GrossProfit = CV_RoundHalfUp(g, 2)
            If r <> 0 Then rs!GrossMarginPct = CV_RoundHalfUp(g / r * 100, 1)
            rs!PositiveOpenAR = CV_RoundHalfUp(p, 2): rs!ARMoreThan30DaysPastDue = CV_RoundHalfUp(o, 2)
            rs.Update
            If Not IsNull(w4) And r >= minRev Then
                If g / r < w4 Then q(8) = q(8) + 1
            End If
            If Not IsNull(w9) And p >= minAr Then
                If o / p > w9 Then q(9) = q(9) + 1
            End If
        End If
    Next k
    rs.Close
End Sub

Private Sub WriteAR(ByRef aging() As Double, ByVal credits As Double, ByVal unbBr As Object, ByVal unbCnt As Object)
    Dim names As Variant, i As Long, k As Variant, n As Long
    names = Array("Not yet due", "1-30 days", "31-60 days", "61-90 days", "Over 90 days")
    For i = 1 To 5
        n = n + 1
        AddAR n, "AR aging, positive items", CStr(names(i - 1)), aging(i), Null
    Next i
    n = n + 1
    AddAR n, "AR credits and unapplied receipts", "All", credits, Null
    For Each k In SortedKeys(unbBr)
        If Len(k) > 0 Then n = n + 1: AddAR n, "Unbilled revenue by branch", CStr(k), unbBr(k), unbCnt(k)
    Next k
End Sub

Private Sub AddAR(ByVal n As Long, ByVal section As String, ByVal item As String, ByVal amount As Double, ByVal items As Variant)
    CurrentDb.Execute "INSERT INTO tblRptAR (ReportID, SortOrder, Section, Item, AmountUSD, Items) VALUES ('" & mReport & "'," & n & _
                      ",'" & Q(section) & "','" & Q(item) & "'," & Str$(CV_RoundHalfUp(amount, 2)) & "," & IIf(IsNull(items), "Null", items) & ")", dbFailOnError
End Sub

Private Sub WriteQuality(ByRef q() As Long)
    Dim codes As Variant, i As Long
    codes = Array("DQ-101", "DQ-102", "DQ-103", "DQ-104", "DQ-105", "BX-201", "BX-202", "BX-203", "BX-204")
    For i = 0 To 8
        CurrentDb.Execute "INSERT INTO tblRptQuality (ReportID, SortOrder, Code, Cnt, Message) VALUES ('" & mReport & "'," & (i + 1) & _
                          ",'" & codes(i) & "'," & q(QIndex(i)) & ",'" & Q(CV_Msg(CStr(codes(i)))) & "')", dbFailOnError
    Next i
End Sub

Private Function QIndex(ByVal i As Long) As Long
    ' q(1..5) = DQ-101..105, q(6) = BX-201, q(7) = BX-202, q(8) = BX-203, q(9) = BX-204
    QIndex = i + 1
End Function

' ---------------------------------------------------------------- yield detail (DET01, DET02)
Private Sub WriteYield(ByRef e1 As Variant, ByVal c1 As Object, ByVal n1 As Long)
    Dim closed As Object, gp As Object, rs As DAO.Recordset, first As Variant, periods As Object, f As Variant
    Dim e2asof As Variant, fid As Variant, i As Long, cohort As Long, det As Variant, m As Long
    Dim hd As Long, hc As Long, vd As Double, vc As Double, g As Double, vol As Double, inMeasure As Boolean
    Dim atd As Variant, id As String, yv As Variant, cv As Variant
    Set closed = CreateObject("Scripting.Dictionary")
    Set rs = CurrentDb.OpenRecordset("SELECT FinanceJobID FROM rawE04 WHERE FileID=" & mSrc(4) & _
                                     " AND IsFinanciallyClosed='1' AND IsCancelled<>'1'", dbOpenSnapshot)
    Do While Not rs.EOF: closed(CStr(rs!FinanceJobID)) = True: rs.MoveNext: Loop
    rs.Close
    ' gross profit per house over every finance period up to the report month
    Set gp = CreateObject("Scripting.Dictionary")
    e2asof = DLookup("SourceAsOfUTC", "tblImportFile", "FileID=" & mSrc(2))
    Set periods = CreateObject("Scripting.Dictionary")
    Set rs = CurrentDb.OpenRecordset("SELECT DISTINCT FinancePeriodYM FROM tblImportFile WHERE Kind='E02' AND Status='Accepted' AND " & _
                                     "FinancePeriodYM<='" & mP & "' ORDER BY FinancePeriodYM", dbOpenSnapshot)
    Do While Not rs.EOF: periods(CStr(rs!FinancePeriodYM)) = True: rs.MoveNext: Loop
    rs.Close
    For Each f In periods.Keys
        fid = DLookup("FileID", "tblImportFile", "Kind='E02' AND Status='Accepted' AND FinancePeriodYM='" & f & "' AND SourceAsOfUTC=" & _
                      JetDate(DMax("SourceAsOfUTC", "tblImportFile", "Kind='E02' AND Status='Accepted' AND FinancePeriodYM='" & f & _
                      "' AND SourceAsOfUTC<=" & JetDate(e2asof))))
        If Not IsNull(fid) Then
            Set rs = CurrentDb.OpenRecordset("SELECT ShipmentID, LineClass, AmountReport FROM rawE02 WHERE FileID=" & fid & _
                                             " AND ShipmentID Is Not Null", dbOpenSnapshot)
            Do While Not rs.EOF
                If rs!LineClass = "Revenue" Then Bump gp, CStr(rs!ShipmentID), CDbl(rs!AmountReport) Else Bump gp, CStr(rs!ShipmentID), -CDbl(rs!AmountReport)
                rs.MoveNext
            Loop
            rs.Close
        End If
    Next f
    Set rs = CurrentDb.OpenRecordset("tblRptYield", dbOpenDynaset, dbAppendOnly)
    For Each f In periods.Keys
        cohort = CLng(f)
        For Each det In Array("DET01", "DET02")
            hd = 0: hc = 0: vd = 0: vc = 0: g = 0
            For i = 0 To n1 - 1
                atd = D_(e1, c1, "ATDLocalDate", i)
                If Not IsNull(atd) And S_(e1, c1, "IsCancelled", i) <> "1" Then
                    If CV_YM(atd) = cohort Then
                        If det = "DET01" Then
                            inMeasure = (S_(e1, c1, "ServiceType", i) = "FCL"): vol = N_(e1, c1, "AllocatedFCLTEU", i)
                        Else
                            inMeasure = (S_(e1, c1, "Mode", i) = "AIR"): vol = N_(e1, c1, "AirChargeableKg", i)
                        End If
                        If inMeasure Then
                            hd = hd + 1: vd = vd + vol
                            If closed.Exists(S_(e1, c1, "FinanceJobID", i)) Then
                                hc = hc + 1: vc = vc + vol
                                id = S_(e1, c1, "ShipmentID", i)
                                If gp.Exists(id) Then g = g + gp(id)
                            End If
                        End If
                    End If
                End If
            Next i
            If hd > 0 Then
                If vc > 0 Then yv = g / vc Else yv = Null
                If vd > 0 Then cv = vc / vd Else cv = Null
                rs.AddNew
                rs!ReportID = mReport: rs!Measure = det: rs!CohortYM = CStr(cohort)
                rs!HousesDeparted = hd: rs!HousesClosed = hc: rs!VolumeDeparted = vd: rs!VolumeClosed = vc
                rs!GPClosed = CV_RoundHalfUp(g, 2): rs!YieldValue = yv: rs!Coverage = cv
                If Not IsNull(yv) Then
                    If det = "DET01" Then rs!DisplayYield = CV_Usd(yv) Else rs!DisplayYield = "$" & CV_Raw2(yv)
                End If
                If Not IsNull(cv) Then rs!DisplayCoverage = CV_Pct(cv): rs!IsEarly = (cv < Val(CV_Get("EarlyCoverage", "0.8")))
                rs!Status = "Not rated": rs!StatusReason = "no target set"
                rs.Update
            End If
        Next det
    Next f
    rs.Close
End Sub

Private Function CV_Raw2(ByVal v As Double) As String
    ' two decimals, always shown: 0.79 -> "0.79", 0.8 -> "0.80"
    Dim s As String
    s = CV_Raw(v, 2)
    If InStr(s, ".") = 0 Then s = s & ".00"
    If Len(s) - InStr(s, ".") = 1 Then s = s & "0"
    CV_Raw2 = s
End Function

' ---------------------------------------------------------------- draft summary and review sheet
Public Function DraftSummary(ByVal rid As String) As String
    Dim rs As DAO.Recordset, s As String
    s = rid & "  (" & DLookup("DataClass", "tblReport", "ReportID='" & rid & "'") & ", draft)" & vbCrLf & vbCrLf
    Set rs = CurrentDb.OpenRecordset("SELECT * FROM tblRptKPI WHERE ReportID='" & rid & "' ORDER BY SortOrder", dbOpenSnapshot)
    Do While Not rs.EOF
        s = s & rs!Label & ": " & rs!DisplayValue & "  " & Nz(rs!DisplayChange, "") & "  " & rs!Status & _
            IIf(Len(Nz(rs!StatusReason, "")) > 0, " (" & rs!StatusReason & ")", "") & _
            IIf(rs!KPI_ID = "KPI07", "  coverage " & Nz(rs!DisplayCoverage, "n/a"), "") & vbCrLf
        rs.MoveNext
    Loop
    rs.Close
    s = s & vbCrLf & "Checks: "
    Set rs = CurrentDb.OpenRecordset("SELECT Code, Cnt FROM tblRptQuality WHERE ReportID='" & rid & "' ORDER BY SortOrder", dbOpenSnapshot)
    Do While Not rs.EOF
        s = s & rs!Code & " " & rs!Cnt & "   "
        rs.MoveNext
    Loop
    rs.Close
    DraftSummary = s
End Function

Public Sub CV_PrintDraftReviewSheet(ByVal rid As String)
    Dim rs As DAO.Recordset, h As String, folder As String, path As String, r As DAO.Recordset
    If IsNull(DLookup("ReportID", "tblReport", "ReportID='" & Q(rid) & "'")) Then MsgBox "No such report.", vbExclamation: Exit Sub
    Set r = CurrentDb.OpenRecordset("SELECT * FROM tblReport WHERE ReportID='" & Q(rid) & "'", dbOpenSnapshot)
    h = "<!DOCTYPE html><html><head><meta charset=""utf-8""><title>" & rid & " draft review</title><style>" & _
        "body{font-family:Arial,sans-serif;font-size:10pt;color:#15222E;margin:18mm}h1{color:#183650;font-size:16pt;margin:0}" & _
        ".tag{color:#007DBA;font-weight:bold}table{border-collapse:collapse;width:100%;margin-top:8pt}" & _
        "th,td{border-bottom:1px solid #D3DCE5;padding:3pt 4pt;text-align:left}th{background:#F2F6FA}" & _
        "td.n{text-align:right}.foot{color:#56677A;font-size:8pt;margin-top:10pt}@page{size:letter;margin:12mm}</style></head><body>"
    h = h & "<div class=""tag"">" & r!DataClass & " DATA &middot; DRAFT, NOT RELEASED</div><h1>Draft review sheet " & rid & "</h1>"
    h = h & "<p>Period " & r!PeriodYM & " &middot; cutoff " & CV_DateText(r!CutoffLocalDate) & " &middot; prepared " & _
        Format$(r!PreparedAt, "yyyy\-mm\-dd hh\:nn") & " by " & r!PreparedBy & "</p>"
    h = h & "<table><tr><th>Measure</th><th>Value</th><th>Prior month</th><th>Change</th><th>Target</th><th>Status</th></tr>"
    Set rs = CurrentDb.OpenRecordset("SELECT * FROM tblRptKPI WHERE ReportID='" & Q(rid) & "' ORDER BY SortOrder", dbOpenSnapshot)
    Do While Not rs.EOF
        h = h & "<tr><td>" & rs!Label & IIf(rs!KPI_ID = "KPI07", " (coverage " & Nz(rs!DisplayCoverage, "n/a") & ")", "") & "</td><td class=""n"">" & _
            rs!DisplayValue & "</td><td class=""n"">" & Nz(rs!DisplayPriorValue, "") & "</td><td class=""n"">" & Nz(rs!DisplayChange, "") & _
            "</td><td class=""n"">" & IIf(IsNull(rs!Target), "", Shown(rs!Unit, rs!Target)) & "</td><td>" & rs!Status & _
            IIf(Len(Nz(rs!StatusReason, "")) > 0, " (" & rs!StatusReason & ")", "") & "</td></tr>"
        rs.MoveNext
    Loop
    rs.Close
    h = h & "</table><table><tr><th>Check</th><th>Count</th><th>Message</th></tr>"
    Set rs = CurrentDb.OpenRecordset("SELECT * FROM tblRptQuality WHERE ReportID='" & Q(rid) & "' ORDER BY SortOrder", dbOpenSnapshot)
    Do While Not rs.EOF
        h = h & "<tr><td>" & rs!Code & "</td><td class=""n"">" & rs!Cnt & "</td><td>" & rs!Message & "</td></tr>"
        rs.MoveNext
    Loop
    rs.Close
    h = h & "</table><p>Sources: " & SourceNames(r) & "</p><p>Open items: " & Nz(r!Blockers, "none") & "</p>" & _
        "<p class=""foot"">CFO review: compare each value with the approved CargoWise reports before release. " & _
        "The Cockpit never shows a draft.</p></body></html>"
    r.Close
    folder = CV_Path("Output") & "Drafts\"
    CV_EnsureFolder folder
    path = folder & rid & "_draft_review.html"
    CV_WriteUtf8 path, h
    CV_OpenFile path
End Sub

Public Function SourceNames(ByVal r As DAO.Recordset) As String
    Dim k As Long, s As String
    For k = 1 To 6
        s = s & IIf(k > 1, "; ", "") & Nz(DLookup("FileName", "tblImportFile", "FileID=" & Nz(r.Fields("SrcE0" & k).Value, 0)), "(none)")
    Next k
    SourceNames = s
End Function

' ---------------------------------------------------------------- release
Public Function CV_ReleaseReport(ByVal rid As String, ByVal cfoName As String, ByVal note As String, ByVal reason As String) As Boolean
    Dim st As Variant, period As String, prev As Variant, folder As String, txt As String, r As DAO.Recordset, rs As DAO.Recordset
    st = DLookup("Status", "tblReport", "ReportID='" & Q(rid) & "'")
    If Nz(st, "") <> "Draft" Then MsgBox "Only a draft can be released. " & rid & " is " & Nz(st, "unknown") & ".", vbExclamation, "Release": Exit Function
    If Len(Trim$(cfoName)) = 0 Or Len(Trim$(note)) = 0 Then MsgBox "REP-007 " & CV_Msg("REP-007"), vbExclamation, "Release": Exit Function
    If DCount("*", "tblImportFile", "IsOpenError=True") > 0 Then
        MsgBox "REP-004 " & CV_Msg("REP-004") & vbCrLf & "Close or correct the open errors in Review import results first.", vbExclamation, "Release"
        Exit Function
    End If
    period = DLookup("PeriodYM", "tblReport", "ReportID='" & Q(rid) & "'")
    prev = DMax("Seq", "tblReport", "PeriodYM='" & period & "' AND Status='Released'")
    If Not IsNull(prev) Then
        If Len(Trim$(reason)) = 0 Then MsgBox "REP-006 " & CV_Msg("REP-006") & " A correction needs a reason.", vbExclamation, "Release": Exit Function
        prev = DLookup("ReportID", "tblReport", "PeriodYM='" & period & "' AND Seq=" & prev)
    End If
    CurrentDb.Execute "UPDATE tblReport SET Status='Released', ReleasedAt=Now(), ReleasedBy='" & Q(cfoName) & "', ReleaseNote='" & _
                      Q(note) & "', Reason='" & Q(reason) & "', ReplacesReportID=" & IIf(IsNull(prev), "Null", "'" & prev & "'") & _
                      " WHERE ReportID='" & Q(rid) & "'", dbFailOnError
    ' release receipt
    Set r = CurrentDb.OpenRecordset("SELECT * FROM tblReport WHERE ReportID='" & Q(rid) & "'", dbOpenSnapshot)
    txt = "RELEASE RECEIPT" & vbCrLf & "Report ID: " & rid & vbCrLf & "Period: " & r!PeriodYM & vbCrLf & "Data class: " & r!DataClass & vbCrLf & _
          "Released: " & Format$(r!ReleasedAt, "yyyy\-mm\-dd hh\:nn") & " by " & r!ReleasedBy & " (CFO)" & vbCrLf & "Note: " & r!ReleaseNote & vbCrLf
    If Not IsNull(r!ReplacesReportID) Then txt = txt & "Replaces: " & r!ReplacesReportID & vbCrLf & "Reason: " & r!Reason & vbCrLf
    txt = txt & "Sources: " & SourceNames(r) & vbCrLf & vbCrLf & "The twelve measures:" & vbCrLf
    r.Close
    Set rs = CurrentDb.OpenRecordset("SELECT * FROM tblRptKPI WHERE ReportID='" & Q(rid) & "' ORDER BY SortOrder", dbOpenSnapshot)
    Do While Not rs.EOF
        txt = txt & rs!KPI_ID & "  " & rs!Label & ": " & rs!DisplayValue & "  " & rs!Status & _
              IIf(Len(Nz(rs!StatusReason, "")) > 0, " (" & rs!StatusReason & ")", "") & vbCrLf
        rs.MoveNext
    Loop
    rs.Close
    txt = txt & vbCrLf & "Copy this report ID into the Cockpit setting ""Expected report ID"": " & rid & vbCrLf
    folder = CV_Path("Archive") & "Reports\" & rid & "\"
    CV_EnsureFolder folder
    CV_WriteUtf8 folder & "Release_Receipt.txt", txt
    MsgBox txt, vbInformation, "Released " & rid
    CV_ReleaseReport = True
End Function
