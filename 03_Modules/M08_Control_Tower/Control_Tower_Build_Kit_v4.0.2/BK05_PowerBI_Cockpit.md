# BK05 · The cockpit: one Power BI page in the Stewards channel

Kinward Freight Control Tower · Build Kit v4 · Gandolfi Insight · Nov. 26, 2026
Part 5 of 11. Build it in Power BI Desktop after Parts 1 to 4. The CEO reads it on Monday morning.

---

## 1. The page in one look

Five tiles and nothing else, as in the approved prototype (exhibit B, the CEO view):

| Tile | Shows | Source |
|---|---|---|
| 1 Touchless · all products | Last full week against 68%, and the weekly line | Weekly file |
| 2 Touchless · general cargo | Last full week against 84%, and the weekly line | Weekly file |
| 3 Project logistics | Measured on its own, no target mixed in | Weekly file |
| 4 The gate | Last gate reached, elapsed time "Day n of 120", next gate | Branches, Milestones |
| 5 Overdue and reasons | Tasks overdue more than two days with their role; top five reasons since Monday with the role that removes each cause | Tasks, TouchLog, ReasonCodes, Roles |

The header line says: "Touchless = share of process steps completed without manual work." A week without a file says **No file this week**. It never repeats last week's number. Touches rank the backlog; they are not the rate.

## 2. Three locks

| Lock | Rule |
|---|---|
| No gateway | Every source is SharePoint Online, refreshed in the cloud. If the service asks for a gateway, someone pointed the report at CargoWise or a file server. Remove that source |
| Import only | SharePoint lists have no DirectQuery |
| No fill-down | The weeks are built from GoLive. A week without its file stays empty and says so |

## 3. Parameters and helpers

In Power Query (Transform data), create:

| Name | Type | Value |
|---|---|---|
| SiteUrl | Text | `https://YOURTENANT.sharepoint.com/sites/ControlTower` |

```powerquery
// fnCentralTime: a UTC time as US Central time, with daylight saving time (BK10 rule S12).
// Daylight time runs from the second Sunday of March, 2:00 AM local (08:00 UTC),
// to the first Sunday of November, 2:00 AM local (07:00 UTC). Assumption: the pilot branch is HOU-01.
(Utc as datetime) as datetime =>
let
    Y = Date.Year(Utc),
    FirstSunday = (m as number) as date => Date.AddDays(#date(Y, m, 1), Number.Mod(7 - Date.DayOfWeek(#date(Y, m, 1), Day.Sunday), 7)),
    DstStart = DateTime.From(Date.AddDays(FirstSunday(3), 7)) + #duration(0, 8, 0, 0),
    DstEnd = DateTime.From(FirstSunday(11)) + #duration(0, 7, 0, 0),
    Offset = if Utc >= DstStart and Utc < DstEnd then -5 else -6
in
    Utc + #duration(0, Offset, 0, 0)
```

The rule is the US rule since 2007. BK07 T24 checks a winter date, a summer date, both switch nights and New Year's Eve against this function.

```powerquery
// fnValue: a choice may arrive as text or as a record
(v as any) as any => if v is record then Record.FieldOrDefault(v, "Value", null) else v
```

```powerquery
// fnIsoLabel: a date to its ISO week, "2026-W49"
(d as date) as text =>
let
    Thursday = Date.AddDays(d, 3 - Date.DayOfWeek(d, Day.Monday)),
    IsoYear = Date.Year(Thursday),
    Week = Number.IntegerDivide(Date.DayOfYear(Thursday) - 1, 7) + 1
in
    Text.From(IsoYear) & "-W" & Text.PadStart(Text.From(Week), 2, "0")
```

```powerquery
// fnIsoWeekMonday: the Monday of an ISO week label such as "2026-W49", or null if the label is not a real week
(w as nullable text) as nullable date =>
    try (
        let
            Y = Number.FromText(Text.Start(w, 4), "en-US"),
            N = Number.FromText(Text.End(w, 2), "en-US"),
            D = Date.AddDays(Date.StartOfWeek(#date(Y, 1, 4), Day.Monday), 7 * (N - 1))
        in
            if Text.Length(w) = 8 and Text.Middle(w, 4, 2) = "-W" and fnIsoLabel(D) = w then D else null
    ) otherwise null
```

```powerquery
// fnPct: an empty cell means "None measured"; anything else must be a number from 0 to 100
(t as nullable text) as record =>
    if t = null or t = "" then [Valid = true, Pct = null]
    else
        let R = try Number.FromText(t, "en-US")
        in
            if R[HasError] then [Valid = false, Pct = null]
            else if Number.IsNaN(R[Value]) or R[Value] < 0 or R[Value] > 100 then [Valid = false, Pct = null]
            else [Valid = true, Pct = R[Value]]
```

```powerquery
// fnFileVersion: 1 for touchless-YYYY-WW.csv, n for touchless-YYYY-WW_vn.csv, null for any other name
(name as text) as nullable number =>
let
    Stem = Text.BeforeDelimiter(name, ".csv", {0, RelativePosition.FromEnd}),
    Parts = Text.Split(Stem, "_v"),
    V = if List.Count(Parts) = 1 then 1
        else if List.Count(Parts) = 2 then (try Number.FromText(Parts{1}, "en-US") otherwise null)
        else null
in
    if V <> null and V >= 1 and V = Number.Round(V) and Text.Length(Parts{0}) = 17 then V else null
```

```powerquery
// fnCheckDrop: the frozen contract of a drop file (BK06). A file is valid as a whole or refused as a whole:
// the header exactly, one ISO week, every BranchCode known, the three products once per branch, every
// TouchlessPct empty or 0 to 100, SourceFile filled (CT11 K7)
(t as nullable table, version as nullable number) as record =>
let
    Header = {"Week", "BranchCode", "Product", "TouchlessPct", "SourceFile"},
    Products = List.Sort({"All", "GeneralCargo", "Project"}),
    Fail = (why as text) as record => [Week = null, Data = null, Problem = why],
    Result =
        if version = null then Fail("the file name has no valid version")
        else if t = null then Fail("the file cannot be read as CSV")
        else if Table.ColumnNames(t) <> Header then Fail("the header is not Week,BranchCode,Product,TouchlessPct,SourceFile")
        else if Table.IsEmpty(t) then Fail("the file holds no rows")
        else
            let
                Weeks = List.Distinct(t[Week]),
                Codes = List.Distinct(t[BranchCode]),
                PerBranch = List.Transform(Codes, (c) => List.Sort(Table.SelectRows(t, each [BranchCode] = c)[Product])),
                Pcts = List.Transform(t[TouchlessPct], fnPct),
                Problem =
                    if List.Count(Weeks) <> 1 or fnIsoWeekMonday(Weeks{0}) = null then "Week is not one real ISO week, such as 2026-W49"
                    else if List.ContainsAny(Codes, {null, ""}) or not List.ContainsAll(Branches[BranchCode], Codes) then "a BranchCode is not in Branches"
                    else if List.AnyTrue(List.Transform(PerBranch, each _ <> Products)) then "a branch does not have All, GeneralCargo and Project once each"
                    else if List.AnyTrue(List.Transform(Pcts, each not [Valid])) then "a TouchlessPct is not empty or a number from 0 to 100"
                    else if List.ContainsAny(t[SourceFile], {null, ""}) then "SourceFile is empty"
                    else null,
                Data = Table.FromColumns(
                    {t[Week], t[BranchCode], t[Product], List.Transform(Pcts, each [Pct]), t[SourceFile]},
                    type table [Week = text, BranchCode = text, Product = text, TouchlessPct = nullable number, SourceFile = text])
            in
                if Problem = null then [Week = Weeks{0}, Data = Data, Problem = null] else Fail(Problem)
in
    Result
```

## 4. Queries

Get the lists with **Get data, SharePoint Online list, Implementation 2.0**. Power BI writes the first two steps (`Source` and the navigation step). Keep them and add the steps below. Column names are the list's names, because every column has one name (BK-1).

```powerquery
// Branches
let
    Source = SharePoint.Tables(SiteUrl, [Implementation = "2.0", ViewMode = "All"]),
    Items = Source{[Title = "Branches"]}[Items],    // keep Power BI's own navigation step if it differs
    Kept = Table.SelectColumns(Items, {"Title", "BranchCode", "CurrentGate", "Active", "GoLive"}),
    Plain = Table.TransformColumns(Kept, {{"CurrentGate", fnValue}}),
    Typed = Table.TransformColumnTypes(Plain, {{"Title", type text}, {"BranchCode", type text}, {"CurrentGate", type text}, {"Active", type logical}, {"GoLive", type date}})
in
    Typed
```

```powerquery
// Roles
let
    Source = SharePoint.Tables(SiteUrl, [Implementation = "2.0", ViewMode = "All"]),
    Items = Source{[Title = "Roles"]}[Items],
    Kept = Table.SelectColumns(Items, {"RoleCode", "Title", "ShortName"}),
    Typed = Table.TransformColumnTypes(Kept, {{"RoleCode", type text}, {"Title", type text}, {"ShortName", type text}})
in
    Typed
```

```powerquery
// ReasonCodes
let
    Source = SharePoint.Tables(SiteUrl, [Implementation = "2.0", ViewMode = "All"]),
    Items = Source{[Title = "ReasonCodes"]}[Items],
    Kept = Table.SelectColumns(Items, {"Code", "Title", "Step", "OwnerRoleCode"}),
    Plain = Table.TransformColumns(Kept, {{"Step", fnValue}}),
    Typed = Table.TransformColumnTypes(Plain, {{"Code", type text}, {"Title", type text}, {"Step", type text}, {"OwnerRoleCode", type text}})
in
    Typed
```

```powerquery
// Milestones
let
    Source = SharePoint.Tables(SiteUrl, [Implementation = "2.0", ViewMode = "All"]),
    Items = Source{[Title = "Milestones"]}[Items],
    Kept = Table.SelectColumns(Items, {"Title", "Code", "GateDay", "TargetTotal", "TargetGC", "TargetNote"}),
    ToNum = (t) => if t = null or Text.Select(t, {"0".."9"}) = "" then null else Number.From(Text.Select(t, {"0".."9", "."})),
    Total = Table.AddColumn(Kept, "TargetTotalNum", each ToNum([TargetTotal]), type nullable number),
    GC = Table.AddColumn(Total, "TargetGCNum", each ToNum([TargetGC]), type nullable number),
    Typed = Table.TransformColumnTypes(GC, {{"Title", type text}, {"Code", type text}, {"GateDay", Int64.Type}})
in
    Typed
```

```powerquery
// Tasks
let
    Source = SharePoint.Tables(SiteUrl, [Implementation = "2.0", ViewMode = "All"]),
    Items = Source{[Title = "Tasks"]}[Items],
    Kept = Table.SelectColumns(Items, {"Title", "TaskCode", "BranchCode", "OwnerRoleCode", "Status", "Due", "Hot"}),
    Plain = Table.TransformColumns(Kept, {{"Status", fnValue}}),
    DueDate = Table.AddColumn(Plain, "DueDate", each Date.From([Due]), type date),
    Typed = Table.TransformColumnTypes(DueDate, {{"Title", type text}, {"TaskCode", type text}, {"BranchCode", type text}, {"OwnerRoleCode", type text}, {"Status", type text}, {"Hot", type logical}})
in
    Typed
```

```powerquery
// TouchLog
let
    Source = SharePoint.Tables(SiteUrl, [Implementation = "2.0", ViewMode = "All"]),
    Items = Source{[Title = "TouchLog"]}[Items],
    Kept = Table.SelectColumns(Items, {"BranchCode", "ReasonCode", "Step", "WeekStart"}),
    Plain = Table.TransformColumns(Kept, {{"Step", fnValue}}),
    WeekDate = Table.AddColumn(Plain, "WeekStartDate", each Date.From([WeekStart]), type date),
    Typed = Table.TransformColumnTypes(WeekDate, {{"BranchCode", type text}, {"ReasonCode", type text}, {"Step", type text}})
in
    Typed
```

Due, WeekStart and GoLive are stored at 12:00 UTC, so `Date.From` gives the right day whether the connector returns UTC or local time.

```powerquery
// Clock: one row, computed at each refresh in branch time
let
    LocalNow = fnCentralTime(DateTimeZone.RemoveZone(DateTimeZone.UtcNow())),
    Today = Date.From(LocalNow),
    ThisMonday = Date.StartOfWeek(Today, Day.Monday),
    Result = #table(
        type table [Today = date, ThisMonday = date, LastFullWeekStart = date, RefreshedAt = datetime],
        {{Today, ThisMonday, Date.AddDays(ThisMonday, -7), LocalNow}})
in
    Result
```

```powerquery
// DropFilesChecked: one row per file in TouchlessDrops with its verdict. Staging; not loaded (CT11 K7, K8)
let
    Source = SharePoint.Files(SiteUrl, [ApiVersion = 15]),
    InDrops = Table.SelectRows(Source, each Text.Contains([Folder Path], "/TouchlessDrops/")
        and Text.StartsWith([Name], "touchless-") and Text.EndsWith([Name], ".csv") and not Text.Contains([Name], "audit")),
    Keyed = Table.AddColumn(InDrops, "FileKey", each [Folder Path] & [Name], type text),
    Versioned = Table.AddColumn(Keyed, "FileVersion", each fnFileVersion([Name]), type nullable number),
    // Table.Buffer inside try reads the whole file here, so a broken file becomes a verdict, never a refresh error
    Parsed = Table.AddColumn(Versioned, "Parsed", each try Table.Buffer(Table.PromoteHeaders(
        Csv.Document([Content], [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
        [PromoteAllScalars = true])) otherwise null),
    Checked = Table.AddColumn(Parsed, "Check", each fnCheckDrop([Parsed], [FileVersion]), type record),
    Expanded = Table.ExpandRecordColumn(Checked, "Check", {"Week", "Data", "Problem"}),
    Result = Table.SelectColumns(Expanded, {"FileKey", "Name", "FileVersion", "Date modified", "Week", "Data", "Problem"})
in
    Result
```

```powerquery
// TouchlessFiles: for each week and branch, the newest valid file, and only that file's three rows. Not loaded.
// A file is never mixed with another: a refused _v3 leaves the whole _v2 in place
let
    Good = Table.SelectRows(DropFilesChecked, each [Problem] = null),
    Rows = Table.ExpandTableColumn(Table.SelectColumns(Good, {"FileKey", "Name", "FileVersion", "Date modified", "Data"}),
        "Data", {"Week", "BranchCode", "Product", "TouchlessPct", "SourceFile"}),
    // Deterministic: highest version, then the later upload, then the full path
    Newest = Table.Group(Rows, {"Week", "BranchCode"}, {{"Top", each
        let f = Table.First(Table.Sort(_, {{"FileVersion", Order.Descending}, {"Date modified", Order.Descending}, {"FileKey", Order.Descending}}))[FileKey]
        in Table.SelectRows(_, each [FileKey] = f), type table}}),
    Picked = Table.ExpandTableColumn(Table.SelectColumns(Newest, {"Top"}), "Top",
        {"Week", "BranchCode", "Product", "TouchlessPct", "SourceFile", "Name"}),
    Typed = Table.TransformColumnTypes(Picked, {{"Week", type text}, {"BranchCode", type text}, {"Product", type text},
        {"TouchlessPct", type nullable number}, {"SourceFile", type text}, {"Name", type text}})
in
    Typed
```

```powerquery
// RejectedDrops: every refused file and why. Loaded, for the footer (CT11 K8, CT12 K8). A refusal stays open
// until a valid file for the same week arrives after it. The week comes from the file name, touchless-YYYY-WW,
// because a refused file's content may be unreadable; a name without a week is closed by any later valid file
let
    NameWeek = (name as text) as nullable text =>
        let
            Y = Text.Middle(name, 10, 4),
            W = Text.Middle(name, 15, 2)
        in
            if Text.StartsWith(name, "touchless-") and Text.Length(name) >= 17 and Text.Middle(name, 14, 1) = "-"
                and Text.Length(Text.Select(Y & W, {"0".."9"})) = 6 then Y & "-W" & W else null,
    Files = Table.AddColumn(DropFilesChecked, "NameWeek", each NameWeek([Name]), type nullable text),
    Valid = Table.SelectRows(Files, each [Problem] = null),
    Rejected = Table.SelectRows(Files, each [Problem] <> null),
    Flagged = Table.AddColumn(Rejected, "Open", (r) => Table.IsEmpty(Table.SelectRows(Valid,
        each [#"Date modified"] > r[#"Date modified"] and (r[NameWeek] = null or [NameWeek] = r[NameWeek]))), type logical),
    // The second footer sentence is true only if the refused file's week has a valid file to show
    Shown = Table.AddColumn(Flagged, "HasValidWeek", (r) => r[NameWeek] <> null
        and not Table.IsEmpty(Table.SelectRows(Valid, each [NameWeek] = r[NameWeek])), type logical),
    Result = Table.SelectColumns(Shown, {"FileKey", "Name", "NameWeek", "Date modified", "Problem", "Open", "HasValidWeek"})
in
    Result
```

A refused file never reaches a tile; RejectedDrops names it and the reason. A file stays in the library either way (BK06: never delete or edit a dropped file), and the next valid version wins.

```powerquery
// Weeks: from four baseline weeks before GoLive to the last full week
let
    GoLives = List.RemoveNulls(Table.SelectRows(Branches, each [Active] = true)[GoLive]),
    FirstGoLive = if List.IsEmpty(GoLives) then null else List.Min(GoLives),
    LastFull = Clock{0}[LastFullWeekStart],
    GoLiveMonday = if FirstGoLive = null then null else Date.StartOfWeek(FirstGoLive, Day.Monday),
    Start = if GoLiveMonday = null then Date.AddDays(LastFull, -35) else Date.AddDays(GoLiveMonday, -28),
    Count = List.Max({0, Number.IntegerDivide(Duration.Days(LastFull - Start), 7) + 1}),
    Mondays = List.Dates(Start, Count, #duration(7, 0, 0, 0)),
    T = Table.FromList(Mondays, Splitter.SplitByNothing(), {"WeekStart"}),
    Typed = Table.TransformColumnTypes(T, {{"WeekStart", type date}}),
    Labeled = Table.AddColumn(Typed, "Week", each fnIsoLabel([WeekStart]), type text),
    Short = Table.AddColumn(Labeled, "WeekShort", each
        if GoLiveMonday = null then [Week]
        else let n = Duration.Days([WeekStart] - GoLiveMonday) / 7 in
            if n < 0 then "W" & Text.From(n) else "W" & Text.From(n + 1), type text),
    Flag = Table.AddColumn(Short, "IsLastFull", each [WeekStart] = LastFull, type logical)
in
    Flag
```

*Assumption:* four baseline weeks before GoLive, measured from historical CW1 exports. The measurement contract (task "Agree what counts") may set another window; change `-28`.

```powerquery
// TouchlessWeekly: every week × branch × product, with or without a file
let
    Products = {"All", "GeneralCargo", "Project"},
    BranchList = Table.SelectRows(Branches, each [Active] = true)[BranchCode],
    G1 = Table.ExpandListColumn(Table.AddColumn(Weeks, "BranchCode", each BranchList), "BranchCode"),
    G2 = Table.ExpandListColumn(Table.AddColumn(G1, "Product", each Products), "Product"),
    Joined = Table.NestedJoin(G2, {"Week", "BranchCode", "Product"}, TouchlessFiles, {"Week", "BranchCode", "Product"}, "F", JoinKind.LeftOuter),
    Expanded = Table.ExpandTableColumn(Joined, "F", {"TouchlessPct", "SourceFile"}),
    Present = List.Distinct(Table.AddColumn(TouchlessFiles, "K", each [Week] & "|" & [BranchCode])[K]),
    HasFile = Table.AddColumn(Expanded, "HasFile", each if List.Contains(Present, [Week] & "|" & [BranchCode]) then 1 else 0, Int64.Type),
    Typed = Table.TransformColumnTypes(HasFile, {{"BranchCode", type text}, {"Product", type text}, {"TouchlessPct", type nullable number}})
in
    Typed
```

Load to the model: Branches, Roles, ReasonCodes, Milestones, Tasks, TouchLog, Clock, TouchlessWeekly and RejectedDrops. Do not load DropFilesChecked, TouchlessFiles or Weeks (right-click, untick Enable load). RejectedDrops has no relationship.

## 5. Model

| From (one) | To (many) | Direction |
|---|---|---|
| Branches[BranchCode] | Tasks[BranchCode], TouchLog[BranchCode], TouchlessWeekly[BranchCode] | Single |
| Roles[RoleCode] | Tasks[OwnerRoleCode], ReasonCodes[OwnerRoleCode] | Single |
| ReasonCodes[Code] | TouchLog[ReasonCode] | Single |

Milestones and Clock stand alone. In TouchlessWeekly, sort WeekShort by WeekStart.

Calculated columns:

```dax
Tasks[DaysLate] = IF ( Tasks[Status] <> "Delivered", INT ( MAX ( Clock[Today] ) - Tasks[DueDate] ) )
Tasks[ShownTitle] = IF ( Tasks[Hot], "Hot · ", "" ) & Tasks[Title]
Tasks[Role] = RELATED ( Roles[ShortName] )
TouchLog[IsThisWeek] = TouchLog[WeekStartDate] = MAX ( Clock[ThisMonday] )
ReasonCodes[Label] = ReasonCodes[Code] & " " & ReasonCodes[Title] & " · " & RELATED ( Roles[ShortName] )
```

Measures:

```dax
Rate Context OK =
    HASONEVALUE ( Branches[BranchCode] )
        && HASONEVALUE ( TouchlessWeekly[Week] )
        && HASONEVALUE ( TouchlessWeekly[Product] )
        && COUNTROWS ( TouchlessWeekly ) = 1

Rate = IF ( [Rate Context OK], MAX ( TouchlessWeekly[TouchlessPct] ) )

Rate Text =
VAR f = MAX ( TouchlessWeekly[HasFile] )
VAR v = [Rate]
RETURN
    IF ( NOT [Rate Context OK], "",
        IF ( ISBLANK ( f ) || f = 0, "No file this week",
            IF ( ISBLANK ( v ), "None measured", FORMAT ( v, "0.0" ) & "%" ) ) )

Target All = LOOKUPVALUE ( Milestones[TargetTotalNum], Milestones[Code], "DELIVERED" )
Target GC = LOOKUPVALUE ( Milestones[TargetGCNum], Milestones[Code], "DELIVERED" )
Target All Text = "Target " & FORMAT ( [Target All], "0" ) & "% by Day 120 · guide ≈ " & FORMAT ( LOOKUPVALUE ( Milestones[TargetTotalNum], Milestones[Code], "INTRANSIT" ), "0" ) & "% at Day 60"
Target GC Text = "Target " & FORMAT ( [Target GC], "0" ) & "% by Day 120 · guide ≈ " & FORMAT ( LOOKUPVALUE ( Milestones[TargetGCNum], Milestones[Code], "INTRANSIT" ), "0" ) & "% at Day 60"

Last Full Week = CALCULATE ( MAX ( TouchlessWeekly[Week] ), TouchlessWeekly[IsLastFull] = TRUE () )
Header Line = SELECTEDVALUE ( Branches[Title] ) & " (" & SELECTEDVALUE ( Branches[BranchCode] ) & ") · Rate data through " & [Last Full Week] & " (Touchless Engine file)"

Last Gate = SELECTEDVALUE ( Branches[CurrentGate] )
Last Gate Day = LOOKUPVALUE ( Milestones[GateDay], Milestones[Title], [Last Gate] )
Pilot Day =
VAR g = SELECTEDVALUE ( Branches[GoLive] )
RETURN IF ( ISBLANK ( g ), BLANK (), INT ( MAX ( Clock[Today] ) - g ) )
Next Gate Day =
VAR cur = [Last Gate Day]
RETURN IF ( NOT ISBLANK ( cur ), CALCULATE ( MIN ( Milestones[GateDay] ), FILTER ( ALL ( Milestones ), Milestones[GateDay] > cur ) ) )
Next Gate = VAR n = [Next Gate Day] RETURN IF ( NOT ISBLANK ( n ), LOOKUPVALUE ( Milestones[Title], Milestones[GateDay], n ) )
Gate Reached Text = IF ( ISBLANK ( [Last Gate Day] ), "", "on Day " & [Last Gate Day] )
Elapsed Text = IF ( ISBLANK ( [Pilot Day] ), "The pilot has not started", "Elapsed time · Day " & [Pilot Day] & " of 120" )
// "All gates reached." approved by Gandolfi Insight on Nov. 26, 2026
Next Gate Text =
VAR n = [Next Gate Day]
RETURN
    SWITCH (
        TRUE (),
        NOT HASONEVALUE ( Branches[BranchCode] ), "",
        ISBLANK ( [Pilot Day] ), "",
        ISBLANK ( [Last Gate Day] ), "",
        ISBLANK ( n ), "All gates reached.",
        "Next gate: " & [Next Gate] & " on Day " & n & ", in " & ( n - [Pilot Day] ) & " days"
    )

// The footer line, approved by Gandolfi Insight on Nov. 26, 2026. Its second sentence shows only when it is true:
// when every open refusal's week has a valid file that the tiles show (decided Nov. 26, 2026; CT12 K8)
Rejected Files = CALCULATE ( COUNTROWS ( RejectedDrops ), RejectedDrops[Open] = TRUE () )
Rejected Files Text =
VAR n = COALESCE ( [Rejected Files], 0 )
VAR unshown = COALESCE ( CALCULATE ( COUNTROWS ( RejectedDrops ), RejectedDrops[Open] = TRUE (), RejectedDrops[HasValidWeek] = FALSE () ), 0 )
RETURN
    IF ( n = 0, "",
        IF ( n = 1, "1 weekly file refused.", FORMAT ( n, "0" ) & " weekly files refused." )
            & IF ( unshown = 0, " The tiles show the last valid file.", "" ) )

Touches This Week = CALCULATE ( COUNTROWS ( TouchLog ), TouchLog[IsThisWeek] = TRUE () )
Reasons Title = "Top reasons since Monday · " & [Touches This Week] & " touches"
```

## 6. The page

Canvas 16:9. Import the theme `BK05_PowerBI_Theme.json` (View, Themes, Browse). Power BI's font list has no Open Sans, so the report uses Segoe UI with the Kinward Freight colours (BK-13).

| Visual | Build |
|---|---|
| Header | Text box "The Monday cockpit" (Navy, bold); card with [Header Line]; text "Touchless = share of process steps completed without manual work." |
| Branch slicer | Branches[Title], single select, filtered to Active = True. Default: Houston |
| Tile 1 | Card [Rate Text] with visual filters TouchlessWeekly[IsLastFull] = True and Product = All. Card [Target All Text] below. Line chart: axis WeekShort, value Rate, filter Product = All, constant line from [Target All], dashed, Slate |
| Tile 2 | Same with Product = GeneralCargo and the GC measures |
| Tile 3 | Same with Product = Project. Text "Measured on its own · no target mixed in". No constant line |
| Tile 4 | Text "Last gate reached", card [Last Gate], card [Gate Reached Text], card [Elapsed Text], gauge with value [Pilot Day], minimum 0, maximum 120, card [Next Gate Text] |
| Tile 5, left | Table: Tasks[ShownTitle], Tasks[Role], Tasks[DaysLate]. Filters: Status is not Delivered, DaysLate greater than 2. Sort DaysLate descending. Title "Overdue more than two days" |
| Tile 5, right | Bar chart: axis ReasonCodes[Label], value Touches This Week, filter TouchLog[IsThisWeek] = True, Top N 5 by Touches This Week. Title from [Reasons Title] (fx) |
| Footer | Text: "A missing weekly file shows "No file this week", never last week's number. Touches rank the backlog; they are not the rate. Each reason names the role that fixes it." Card with Clock[RefreshedAt] labelled "Refreshed". Card with [Rejected Files Text], no label: empty unless a refused file has no newer valid file for its week |

The rate shows one decimal, as the weekly file has it: 67.6% never reads as the 68% gate. Status words, not colours, carry meaning. Red is for overdue only.

## 7. Publish, refresh, pin

1. Publish to a workspace named **Control Tower** (not My workspace). Access: the author and the Control Tower Lead as Admin or Member; the CEO and the Branch Manager as Viewer.
2. Semantic model settings, Data source credentials: SharePoint, OAuth2, organizational account; privacy level Organizational. No gateway.
3. Scheduled refresh: on, time zone Central, every day at 06:30, 08:30, 10:30, 12:30, 14:30, 16:30, 18:30 and 20:30. Eight is the most a Pro workspace allows (BK-10). A file becomes visible after the next successful refresh. Between 20:30 and 06:30 there is a ten-hour night window. A scheduled time is when Power BI starts trying, and a refresh can start and end later. Before the Monday read, the report author checks the "Refreshed" time on the page and the refresh history. Failure mails go to the owner; after repeated failures Power BI switches the schedule off, and the owner switches it back on (BK11 §4).
4. Teams, channel **Stewards**, +, Power BI, the report, Save. Tab name: Cockpit. Then the tab's menu, **Copy link to tab**, and paste it into `CockpitUrl` in the app (BK03 §3). Republish the app.
5. The Branch Manager opens the report in Power BI or the workspace app. The tab stays in Stewards only.

**Licenses.** Sharing the report needs Power BI Pro for the author and for each viewer, unless Kinward Freight's plan already includes it (Microsoft 365 E5 does). That is the "up to four" in the paper: CEO, Control Tower Lead, Branch Manager, author.

## 8. Check before Part 6

- [ ] With an empty TouchlessDrops, tiles 1 to 3 show "No file this week".
- [ ] Make a test file for the last full week. The cockpit reads the week from the Week column inside the file, not from the file name. Take the drop file of the BK06 sample run (`touchless-2026-49.csv`), set the Week cell of all three rows to the last full week's label (the Week that the Weeks query marks IsLastFull, for example `2026-W50`), and save it as `touchless-YYYY-WW.csv` for that week. Drop it and refresh: the three tiles show 80.6%, 83.3% and 31.3%, labelled with that week.
- [ ] Copy that file as `touchless-YYYY-WW_v2.csv`, change the All value to another number, drop it and refresh. The tile shows the `_v2` number. The first file is still in the folder.
- [ ] Copy that file again as `_v3`, write `abc` into one TouchlessPct cell and drop it. The whole `_v3` is refused: all three tiles keep their `_v2` values, the footer reads "1 weekly file refused. The tiles show the last valid file.", and RejectedDrops names the file and why.
- [ ] Then drop a valid file for the week before (its name and its Week cells set to that week) and refresh: the footer still reads "1 weekly file refused. The tiles show the last valid file.", because the `_v3` has no newer valid file for its own week (CT12 K8). Drop a valid `_v4` for the week of `_v3`: the footer is empty.
- [ ] Drop a refused file for a week that has no valid file at all, for example the `_v3` copied under the next week's name: the footer reads "1 weekly file refused." without the second sentence, and that week's tiles show "No file this week".
- [ ] Each of these test files is refused as a whole, with its reason in RejectedDrops: Week `2026-W99`, `2026-W00`, `2025-W53` (2025 has 52 ISO weeks); a header without SourceFile; an empty file; an unknown BranchCode; `_v0` and `_v1.5` in the name; a branch without its Project row; All twice. None changes a tile.
- [ ] Two valid files with the same version, one renamed by hand and uploaded later: the tile shows the later upload, the same after every refresh.
- [ ] Clear the branch slicer so that no single branch is selected: the rate cards show nothing, never a number across branches.
- [ ] In a test copy, set CurrentGate on HOU-01 to the last gate: the next-gate line reads "All gates reached." Clear GoLive: "The pilot has not started", and the next-gate line stays empty.
- [ ] Model view: BranchCode in Branches and GateDay in Milestones hold each value once.
- [ ] Change TargetTotal on Delivered from 68% to 70% in a test copy: the subtitle follows after a refresh. Change it back.
- [ ] A test task overdue by three days shows in tile 5 with its role; one overdue by one day does not.
- [ ] Log three touches with RT01 in the app: RT01 leads tile 5 with "Rates" as its role.
- [ ] The report opens from the Cockpit tab in Stewards, and "Open the cockpit" in the app lands there.
