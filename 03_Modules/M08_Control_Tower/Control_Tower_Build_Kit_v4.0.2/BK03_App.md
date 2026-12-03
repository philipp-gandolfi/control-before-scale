# BK03 · The app: five screens in Teams

Kinward Freight Control Tower · Build Kit v4 · Gandolfi Insight · Nov. 26, 2026
Part 3 of 11. Build it after Parts 1 and 2. The approved prototype (`Control_Tower_Prototype_v2.html`) shows every screen. This part says how to build each one in Power Apps.

---

## 1. What you build

| Item | Value |
|---|---|
| App | One canvas app, **Control Tower**, built in make.powerapps.com in the environment from BK01 §1. Not in Power Apps inside Teams |
| Format | Tablet, 1366 × 768. Settings, Display: Scale to fit **off**, Lock aspect ratio **off**. The layout follows the window |
| Controls | Classic controls: Button, Label, Text input, Toggle, Drop down, Vertical gallery, Timer, Attachments, Add picture. Layout with vertical and horizontal containers |
| Font | Open Sans, everywhere. No second face |
| Screens | `scrDesk` My Desk · `scrTask` the task · `scrAsk` Ask a role and Answer · `scrTouch` Log a touch · `scrMap` Map |
| The cockpit | Not a screen. It is the Power BI tab in the Stewards channel (BK05). The app only opens it |
| Data | SharePoint: Branches, Roles, ReasonCodes, Milestones, RoleHolders, Tasks, Questions, Answers, TouchLog, and the library Evidence. Plus the flow SaveEvidence: build it from BK04 §9 and add it to the app before section 8 |
| Settings | Data row limit stays **500**. Formula-level error management on. Delayed load on |

## 2. Seven rules that fail the build

1. **A delegation warning is a failed build.** The App checker must show none. SharePoint delegates `=` on text, numbers, dates, Yes/No and choices; `<`, `>`, `<=`, `>=` on numbers and dates; And, Or and StartsWith. It does not delegate `<>` on text, `in`, Search, Not or IsBlank on a column, and Microsoft documents First, FirstN, Last and LastN as never delegated when used with a list. Every list formula below stays inside that set: existence is LookUp, never First (CT11 K1).
2. **No ClearCollect of a growing list.** Allowed collections: `colRoles`, `colReasons`, `colMilestones` (small reference lists), `colFaq` (the FAQ, capped by EX-1), `colHolders` (one branch's primary holders, on the Map) `colMine` (the signed-in person's own RoleHolders rows, a handful), and for the two count lines `colDeskOpen` and `colDeskDone` (ID, Due and Status of this desk's open tasks, and the IDs of the tasks it delivered today: one branch, one or two roles; reloaded whenever the desk opens and after every write on it).
3. **No gallery inside a gallery.** No control at a fixed X and Y inside a screen; containers place everything. The toast and the timer are the two exceptions, positioned by formula.
4. **Every write disables its button first and uses IfError, with one success branch and the busy flag cleared on both branches.** Nothing leaves the desk before the Patch returns. In a chain `A; B` an error in A does not stop B, and IfError sees only the result it is given, so every step that can fail is its own value inside IfError: `IfError(step1, fallback1, step2, fallback2, success)` stops at the first failure. Set stores an error in its variable without reporting it, so a fallible result is never handed to Set inside IfError: `With(Patch(…) As saved, Set(varTask, saved))` returns Patch's error before Set runs, and IfError sees it (Microsoft: With and Error handling, BK00 §10; CT12 N1). App.OnError (section 4) reports what slips through; it never releases a running write (CT11 K2).
5. **Status is never colour alone.** Every chip carries its word.
6. **No layout and no number reads a loaded-row count.** A gallery's AllItems and AllItemsCount hold only the rows it has loaded, and more load as it scrolls (Microsoft: Gallery control, BK00 §10). Empty states and visibility read named Booleans built on LookUp, which SharePoint answers itself; gallery heights are fixed. The two approved count lines, "{n} in transit · {m} overdue" and "Delivered today · {n}", count `colDeskOpen` and `colDeskDone`, collected in full when the desk opens and after each write there (section 7, CT12 N2). If a load fails, or a collection reaches the data row limit of 500, the count line stays empty and Delivered today hides until the next load: no number rather than a wrong one. The FAQ hit labels test the hit table itself with IsEmpty, never a gallery (section 9). BK07 T23 checks it.
7. **Derived values are named formulas** (BK10 rule S10). Set holds only selection, busy, toast and undo state.

## 3. App.Formulas

Select **App**, property **Formulas**, paste:

```powerfx
// Kinward Freight colours, styleguide v1.3
cNavy = ColorValue("#183650");
cBlue = ColorValue("#007DBA");
cInk = ColorValue("#15222E");
cSlate = ColorValue("#56677A");
cMist = ColorValue("#F2F6FA");
cIce = ColorValue("#DFEEFF");
cRed = ColorValue("#B42318");
cLine = ColorValue("#D3DCE5");
cWhite = ColorValue("#FFFFFF");

// Layout
IsPhone = App.Width < 640;
Pad = If(IsPhone, 16, 24);
ColumnWidth = Min(720, App.Width - 2 * Pad);
OnMobileOS = Host.OSType = "iOS" Or Host.OSType = "Android";

// Who is at the desk. OnStart fills colMine with the signed-in person's own RoleHolders rows
MyEmail = Lower(User().Email);
MyPerson = {Claims: "i:0#.f|membership|" & MyEmail, DisplayName: User().FullName, Email: MyEmail, Department: "", JobTitle: "", Picture: ""};
Role1 = First(Sort(colMine, RoleCode, SortOrder.Ascending)).RoleCode;
Role2 = Coalesce(First(Sort(colMine, RoleCode, SortOrder.Descending)).RoleCode, Role1);
IsSteward = !IsBlank(LookUp(colMine, RoleCode = "CEO" Or RoleCode = "CTL"));
CompanyWide = !IsBlank(LookUp(colMine, BranchCode = "ALL"));
PilotBranch = LookUp(Branches, Active = true And Wave.Value = "Pilot", BranchCode);

// The branch on the desk. varBranch is the selection; everything about the branch follows from it
BranchRec = LookUp(Branches, BranchCode = varBranch);
Day0 = If(IsBlank(BranchRec.GoLive), Blank(), Date(Year(BranchRec.GoLive), Month(BranchRec.GoLive), Day(BranchRec.GoLive)));

// The Map
MapGate = BranchRec.CurrentGate.Value;
MapGateDay = LookUp(colMilestones, Title = MapGate).GateDay;
MapNextGate = First(Filter(colMilestones, GateDay > MapGateDay));
MapPilotDay = If(IsBlank(Day0), Blank(), DateDiff(Day0, Today(), TimeUnit.Days));

// The FAQ (EX-1): over 450 answers, the Ask box falls back to StartsWith on the list
FaqFull = CountRows(colFaq) > 450;

// Dates
ThisMonday = DateAdd(Today(), 1 - Weekday(Today(), StartOfWeek.Monday), TimeUnit.Days);
WeekStartUtcNoon = DateAdd(DateAdd(ThisMonday, 12, TimeUnit.Hours), -TimeZoneOffset(ThisMonday), TimeUnit.Minutes);

// The desk (BK10 rule S10, CT11 K1): the gallery sources, and Booleans that SharePoint answers with LookUp
DeskOverdue = Sort(Filter(Tasks, BranchCode = varBranch, OwnerRoleCode = Role1 Or OwnerRoleCode = Role2, Status.Value = "Booked" Or Status.Value = "In Transit", Due < Today()), Due, SortOrder.Ascending);
DeskTransit = Sort(Filter(Tasks, BranchCode = varBranch, OwnerRoleCode = Role1 Or OwnerRoleCode = Role2, Status.Value = "In Transit", Due >= Today()), Due, SortOrder.Ascending);
DeskBooked = Sort(Filter(Tasks, BranchCode = varBranch, OwnerRoleCode = Role1 Or OwnerRoleCode = Role2, Status.Value = "Booked", Due >= Today()), Due, SortOrder.Ascending);
DeskDoneToday = Filter(Tasks, BranchCode = varBranch, OwnerRoleCode = Role1 Or OwnerRoleCode = Role2, Status.Value = "Delivered", Modified >= Today());
DeskQuestions = Sort(Filter(Questions, BranchCode = varBranch, ToRoleCode = Role1 Or ToRoleCode = Role2, Status.Value = "Open" Or Status.Value = "Escalated"), Due, SortOrder.Ascending);
DeskHasOverdue = !IsBlank(LookUp(Tasks, BranchCode = varBranch And (OwnerRoleCode = Role1 Or OwnerRoleCode = Role2) And (Status.Value = "Booked" Or Status.Value = "In Transit") And Due < Today(), ID));
DeskHasTransit = !IsBlank(LookUp(Tasks, BranchCode = varBranch And (OwnerRoleCode = Role1 Or OwnerRoleCode = Role2) And Status.Value = "In Transit" And Due >= Today(), ID));
DeskHasBooked = !IsBlank(LookUp(Tasks, BranchCode = varBranch And (OwnerRoleCode = Role1 Or OwnerRoleCode = Role2) And Status.Value = "Booked" And Due >= Today(), ID));
DeskHasDoneToday = !IsBlank(LookUp(Tasks, BranchCode = varBranch And (OwnerRoleCode = Role1 Or OwnerRoleCode = Role2) And Status.Value = "Delivered" And Modified >= Today(), ID));
DeskHasQuestions = !IsBlank(LookUp(Questions, BranchCode = varBranch And (ToRoleCode = Role1 Or ToRoleCode = Role2) And (Status.Value = "Open" Or Status.Value = "Escalated"), ID));
DeskClear = !DeskHasOverdue And !DeskHasTransit And !DeskHasBooked;

// The two count lines (CT12 N2): counted in collections loaded in full, never in a gallery
DeskOpenRows = ShowColumns(Filter(Tasks, BranchCode = varBranch, OwnerRoleCode = Role1 Or OwnerRoleCode = Role2, Status.Value = "Booked" Or Status.Value = "In Transit"), ID, Due, Status);
DeskDoneRows = ShowColumns(DeskDoneToday, ID);
CountTransit = CountRows(Filter(colDeskOpen, Status.Value = "In Transit" And Due >= Today()));
CountOverdue = CountRows(Filter(colDeskOpen, Due < Today()));
CountDone = CountRows(colDeskDone);
CountsKnown = CountRows(colDeskOpen) < 500 And CountRows(colDeskDone) < 500;
RowHeight = If(IsPhone, 124, 76);
StackHeight = 4 * RowHeight + 8;

// The cockpit tab in Stewards. Paste the tab link from BK05 section 7.
CockpitUrl = "https://teams.microsoft.com/l/entity/PASTE-THE-TAB-LINK";

// Words the FAQ match ignores
StopWords = ["that", "this", "with", "from", "what", "when", "where", "which", "have", "does", "will", "your", "about", "there", "their", "they", "into", "than", "then", "them", "been", "were", "would", "could", "should", "still", "just", "need", "want"];
```

`colMine` is filled once in OnStart with an equality filter on the indexed PersonEmail column, so SharePoint returns only that person's rows. A row with an email is a current holder (BK-15). Role1, Role2, IsSteward and CompanyWide are named formulas over it. A change in RoleHolders reaches a person the next time the app starts.

Named formulas recalculate when what they read changes: `varBranch` (the branch switcher), the collections and the lists. A named formula does not reload a list by itself; the desk reloads Tasks and Questions whenever it opens (section 7) and the Map reloads Branches. The Desk Booleans use LookUp, which SharePoint answers itself, so an empty state never depends on how many rows a gallery has loaded. BK07 T23 checks this at runtime.

## 4. App.OnStart

```powerfx
ClearCollect(colMine, Filter(RoleHolders, PersonEmail = MyEmail));
Set(varBranch, If(CompanyWide, PilotBranch, First(colMine).BranchCode));
ClearCollect(colRoles, Sort(Roles, SortRank, SortOrder.Ascending));
ClearCollect(colReasons, Sort(Filter(ReasonCodes, Active = true), SortRank, SortOrder.Ascending));
ClearCollect(colMilestones, Sort(Milestones, GateDay, SortOrder.Ascending));
Set(varToast, {Text: "", Undo: false});
Set(varToastUntil, Now());
Set(varToastOn, false);
Set(varBusyId, Blank());
Set(varDoneOpen, false)
```

App, property **OnError**. It reports what no IfError caught. It does not undo anything and does not release a write that is still running (CT11 K2):

```powerfx
Trace("Unhandled app error", TraceSeverity.Error, {Source: FirstError.Source, Observed: FirstError.Observed});
Notify("It did not leave the yard. Check the signal and try once more.", NotificationType.Error)
```

The trace carries where the error arose, never task or question text. It shows in Power Apps Monitor when IT runs a session with it.

`Day0` is Day 0 as a calendar date at local midnight. Every day count in the app starts from it. GoLive is stored like Due, at 12:00 UTC (BK-5), so the date is the same in every pilot time zone.

| Who | Branch on the desk | Branch switcher | Primary button |
|---|---|---|---|
| No RoleHolders row for this sign-in | none | no | none. The desk says "No role on this desk yet. The Control Tower Lead adds you." It never shows every task |
| A branch holder | their BranchCode | no | Log a touch |
| A company holder (ALL), such as IT or the CargoWise Specialist | the pilot branch | yes | Log a touch |
| CEO or Control Tower Lead | the pilot branch | yes | Open the cockpit |

A person holds one or two roles: `Role1` and `Role2` (the same code when there is only one). Every desk filter uses both with `Or`.

## 5. Styles

Set these once per control type. Sizes are points in Power Apps, pixels in brackets.

| Element | Properties |
|---|---|
| Screen | Fill `cMist` |
| Card (container) | Fill `cWhite`, BorderColor `cLine`, BorderThickness 1, all four radius properties 8, padding 16, gap 8 |
| Screen title | Label, Size 21 (28 px), FontWeight Bold, Color `cNavy` |
| Section label | Label, `Upper()` text, Size 9 (12 px), FontWeight Semibold, Color `cNavy`. Blue small type is allowed on white only |
| Row title | Button styled as text: Fill Transparent, BorderThickness 0, Align Left, Size 12 (16 px), FontWeight Semibold, Color `cInk` |
| Body | Label, Size 12 phone / 11 desktop (16 / 15 px), Color `cInk` |
| Meta line | Label, Size 10 (13 px), Color `cSlate` |
| Primary button | Fill `cNavy`, Color `cWhite`, Height 48, radius 8, Size 12, FontWeight Semibold. Disabled: DisabledFill `cLine`, DisabledColor `cSlate` |
| Secondary button | Fill `cWhite`, BorderColor `cNavy`, BorderThickness 1, Color `cNavy`, Height 48, radius 8 |
| Text action | Button: Fill Transparent, BorderThickness 0, Color `cNavy`, Underline true, Size 12. Navy, not Blue: Blue on Mist is 4.17:1 and fails |
| Chip | Button with DisplayMode View, Height 32, radius 16, Size 10.5 (14 px), FontWeight Bold. Booked: Fill `cIce`, Color `cNavy`. In Transit: `cBlue` / `cWhite`. Delivered: `cNavy` / `cWhite`. Overdue: `cRed` / `cWhite` |
| Reason and role chips | Secondary button, Height 48, minimum width 48 |
| Toast | Container, Fill `cNavy`, radius 8; label Color `cWhite`, Size 10.5 |

## 6. The same frame on every screen

```
scrX
├─ conPage          vertical container · X 0 · Y 0 · Width App.Width · Height App.Height · Fill cMist
│  ├─ conScroll     vertical container · flexible height (Fill portions 1) · VerticalOverflow Scroll
│  │                LayoutAlignItems Center · PaddingTop Pad · PaddingBottom Pad · LayoutGap 12
│  │  └─ the screen's controls, each Width ColumnWidth
│  └─ conPin        horizontal container · Visible IsPhone · Height 96 · Fill cWhite · Padding 16
│                   holds the screen's primary button, Width Parent.Width - 32, Height 64
├─ conToast         (scrDesk only) see 7.4
└─ tmrToast         (scrDesk only) see 7.4
```

On a desktop the primary button sits at the end of `conScroll` in a horizontal container `conActions` (Visible `!IsPhone`) with the text actions beside it. On a phone the text actions of My Desk move into the header and the primary button moves to `conPin`, the last control in the tab order. Every non-desk screen starts with `btnBack`: text action, Text `"‹ My Desk"`, OnSelect `Navigate(scrDesk)`.

## 7. scrDesk · My Desk

```powerfx
// scrDesk.OnVisible: fresh rows whenever someone returns to the desk (CT11 K2)
IfError(
    Refresh(Tasks), Notify("It did not leave the yard. Check the signal and try once more.", NotificationType.Error),
    Refresh(Questions), Notify("It did not leave the yard. Check the signal and try once more.", NotificationType.Error)
);
// The counts in full (CT12 N2). The same six lines run after every write on this screen: "Reload the counts" below
UpdateContext({locCountsOk: false});
IfError(
    ClearCollect(colDeskOpen, DeskOpenRows), UpdateContext({locCountsOk: false}),
    ClearCollect(colDeskDone, DeskDoneRows), UpdateContext({locCountsOk: false}),
    UpdateContext({locCountsOk: true})
)
```

**Reload the counts** is the last six lines above, from `UpdateContext({locCountsOk: false})` on. The same six lines close the success branch of btnDeliver, btnReopen and btnUndo, after a comment of that name. While they load, the count line is empty.

### 7.1 Header and state

| Control | Property | Formula |
|---|---|---|
| lblDeskTitle | Text | `"My Desk"` |
| btnHeadAsk, btnHeadMap | Visible | `IsPhone And !IsBlank(Role1)` · text actions "Ask a role" and "Map", same OnSelect as 7.5 |
| lblDeskSub | Text | `BranchRec.Title & " · " & LookUp(colRoles, RoleCode = Role1).HolderTitle & If(Role2 <> Role1, " · " & LookUp(colRoles, RoleCode = Role2).HolderTitle, "")` |
| lblDeskSub | Visible | `!IsBlank(Role1)` |
| lblBoundary | Text | `"Your program tasks. Live shipment work stays in CargoWise."` |
| ddBranch | Visible · Items · Value · Default | `CompanyWide` · `Filter(Branches, Active = true)` · Title · `BranchRec.Title` |
| ddBranch | OnChange | `Set(varBranch, Self.Selected.BranchCode)`. BranchRec, Day0 and the desk follow by themselves |
| lblNoRole | Text · Visible | `"No role on this desk yet. The Control Tower Lead adds you."` · `IsBlank(Role1)` |
| lblSummary | Text | see below |
| lblSummary | Visible | `!IsBlank(Role1)` |

```powerfx
// lblSummary.Text: the approved line. Empty, never "Clear desk.", when the desk could not be read (CT11 K1).
// Empty, never a wrong number, while the counts are not loaded in full (CT12 N2)
IfError(
    If(
        DeskClear, "Clear desk.",
        locCountsOk And CountsKnown, CountTransit & " in transit · " & CountOverdue & " overdue",
        ""
    ),
    ""
)
```

### 7.2 The three stacks

Three galleries, same template, three filters. Each stack has a section label, the gallery and an empty line.

| Stack | Section label | Gallery Items |
|---|---|---|
| Overdue | `"OVERDUE · past its date"` | `DeskOverdue` |
| In Transit | `"IN TRANSIT · work underway"` | `DeskTransit` |
| Booked | `"BOOKED · ready to start"` | `DeskBooked` |

The desk is the role's desk. A named assignee does not hide a row from the rest of the role; "Held by" is information, not the filter.

| Control | Property | Formula |
|---|---|---|
| Section labels | Visible | `!DeskClear` |
| galOverdue, galTransit, galBooked | TemplateHeight · Height · Visible | `RowHeight` · `StackHeight`, four rows, the gallery scrolls for more · `DeskHasOverdue` (and DeskHasTransit, DeskHasBooked) |
| lblEmptyOverdue (and the two others) | Text · Visible | `"Nothing here."` · `!DeskClear And !DeskHasOverdue` (and DeskHasTransit, DeskHasBooked) |

Gallery template: one card container `conRow`, LayoutDirection `If(IsPhone, LayoutDirection.Vertical, LayoutDirection.Horizontal)`, holding:

| Control | Property | Formula |
|---|---|---|
| btnRowTitle | Text · OnSelect | `ThisItem.Title` · `Set(varTask, ThisItem); Navigate(scrTask)` |
| lblRowMeta | Text | see below |
| btnChip | Text · Fill · Color | Overdue gallery `"Overdue"`, `cRed`, `cWhite` · In Transit `"In Transit"`, `cBlue`, `cWhite` · Booked `"Booked"`, `cIce`, `cNavy` |
| btnDeliver | Text · DisplayMode | `"Mark delivered"` · `If(varBusyId = ThisItem.ID, DisplayMode.Disabled, DisplayMode.Edit)` |
| btnDeliver | OnSelect | see below |

```powerfx
// lblRowMeta.Text
With(
    {d: Date(Year(ThisItem.Due), Month(ThisItem.Due), Day(ThisItem.Due))},
    With(
        {dd: DateDiff(Today(), d, TimeUnit.Days)},
        "Asked by " & LookUp(colRoles, RoleCode = ThisItem.RequestedByRoleCode).ShortName & " · " &
        Switch(
            true,
            dd < -1, Text(-dd) & " days late",
            dd = -1, "1 day late",
            dd = 0, "Due today",
            dd = 1, "Due tomorrow",
            dd <= 6, "Due " & Text(d, "ddd"),
            IsBlank(Day0), "Due " & Text(d, "mmm d"),
            "Due Day " & Text(DateDiff(Day0, d, TimeUnit.Days))
        ) &
        If(ThisItem.ProofRequired And !ThisItem.ProofOnFile, " · evidence needed", "")
    )
)
```

```powerfx
// btnDeliver.OnSelect: one tap. Patch now; the toast only offers Undo (CT05 A1).
If(
    ThisItem.ProofRequired And !ThisItem.ProofOnFile,
    Set(varTask, ThisItem); Navigate(scrTask),
    Set(varBusyId, ThisItem.ID);
    With(
        {rec: ThisItem, prev: ThisItem.Status.Value},
        IfError(
            Patch(Tasks, rec, {Status: {Value: "Delivered"}, NotifySent: false}),
            Set(varBusyId, Blank());
            Notify("It did not leave the yard. Check the signal and try once more.", NotificationType.Error),
            Set(varBusyId, Blank());
            Set(varUndo, {ID: rec.ID, Title: rec.Title, Prev: prev});
            Set(varToast, {Text: "Delivered · " & rec.Title, Undo: true});
            Set(varToastUntil, DateAdd(Now(), 5, TimeUnit.Seconds));
            Set(varToastOn, true);
            // Reload the counts (section 7)
            UpdateContext({locCountsOk: false});
            IfError(
                ClearCollect(colDeskOpen, DeskOpenRows), UpdateContext({locCountsOk: false}),
                ClearCollect(colDeskDone, DeskDoneRows), UpdateContext({locCountsOk: false}),
                UpdateContext({locCountsOk: true})
            )
        )
    )
)
```

### 7.3 Delivered today and the questions

| Control | Property | Formula |
|---|---|---|
| btnDoneToggle | Text · Visible | `"Delivered today · " & CountDone` · `DeskHasDoneToday And locCountsOk And CountsKnown` |
| btnDoneToggle | OnSelect | `Set(varDoneOpen, !varDoneOpen)` |
| galDone | Items · Visible · Height | `DeskDoneToday` · `varDoneOpen And btnDoneToggle.Visible` · `StackHeight`. The count on btnDoneToggle comes from colDeskDone, so the list loads only when it is open (CT12 N2) |
| lblDoneLine | Text | `"Delivered today. Reopen it if that was a mistake."` |
| btnReopen | Text · DisplayMode · OnSelect | `"Reopen"` · `If(varBusyId = ThisItem.ID, DisplayMode.Disabled, DisplayMode.Edit)` · see below |
| lblSecQuestions | Text | `"QUESTIONS FOR MY ROLE"` |
| galQuestions | Items | `DeskQuestions` |
| btnQTitle, btnAnswer | Text · OnSelect | `ThisItem.Title` and `"Answer"` · `Set(varQuestion, ThisItem); Set(varMode, "answer"); Navigate(scrAsk)` |
| lblQMeta | Text | see below |
| lblNoQuestions | Text · Visible | `"No questions waiting for your role."` · `!DeskHasQuestions` |

```powerfx
// btnReopen.OnSelect: any change away from Delivered also clears NotifySent (CT05 A1)
Set(varBusyId, ThisItem.ID);
With(
    {t: ThisItem.Title},
    IfError(
        Patch(Tasks, ThisItem, {Status: {Value: "In Transit"}, NotifySent: false, ClosedOn: Blank()}),
        Set(varBusyId, Blank());
        Notify("It did not leave the yard. Check the signal and try once more.", NotificationType.Error),
        Set(varBusyId, Blank());
        Set(varToast, {Text: "Reopened · " & t, Undo: false}); Set(varToastUntil, DateAdd(Now(), 2, TimeUnit.Seconds)); Set(varToastOn, true);
        // Reload the counts (section 7)
        UpdateContext({locCountsOk: false});
        IfError(
            ClearCollect(colDeskOpen, DeskOpenRows), UpdateContext({locCountsOk: false}),
            ClearCollect(colDeskDone, DeskDoneRows), UpdateContext({locCountsOk: false}),
            UpdateContext({locCountsOk: true})
        )
    )
)
```

```powerfx
// lblQMeta.Text
LookUp(colRoles, RoleCode = ThisItem.AskedByRoleCode).HolderTitle & " asks · " &
If(
    ThisItem.Status.Value = "Escalated",
    "Escalated · still yours to answer",
    With({h: DateDiff(Now(), ThisItem.Due, TimeUnit.Hours)}, If(h <= 0, "Due now", Text(h) & " h left"))
)
```

### 7.4 The toast with Undo

Top-level controls on scrDesk, outside the containers.

| Control | Property | Formula |
|---|---|---|
| conToast | Visible · Width · X · Y | `varToastOn` · `Min(560, App.Width - 32)` · `(App.Width - Self.Width) / 2` · `App.Height - Self.Height - If(IsPhone, 112, 24)` |
| lblToast | Text | `varToast.Text` |
| btnUndo | Text · Visible · DisplayMode | `"Undo"` · `varToast.Undo` · `If(varBusyId = varUndo.ID, DisplayMode.Disabled, DisplayMode.Edit)` |
| btnUndo | OnSelect | see below |
| tmrToast | Duration · Start · AutoStart · Repeat · Visible | `500` · `true` · true · true · false |
| tmrToast | OnTimerEnd | `If(varToastOn And Now() >= varToastUntil, Set(varToastOn, false))` |

```powerfx
// btnUndo.OnSelect: the second Patch. Flow 4 posts a delivery only after it has stood for two minutes,
// so an undone delivery is never posted.
If(
    varBusyId <> varUndo.ID,
    Set(varBusyId, varUndo.ID);
    IfError(
        Patch(Tasks, LookUp(Tasks, ID = varUndo.ID), {Status: {Value: varUndo.Prev}, NotifySent: false, ClosedOn: Blank()}),
        Set(varBusyId, Blank());
        Notify("It did not leave the yard. Check the signal and try once more.", NotificationType.Error),
        Set(varBusyId, Blank());
        Set(varToastOn, false);
        // Reload the counts (section 7)
        UpdateContext({locCountsOk: false});
        IfError(
            ClearCollect(colDeskOpen, DeskOpenRows), UpdateContext({locCountsOk: false}),
            ClearCollect(colDeskDone, DeskDoneRows), UpdateContext({locCountsOk: false}),
            UpdateContext({locCountsOk: true})
        )
    )
)
```

The toast is not the record. The status was written at the tap. Every screen that shows a toast sets its text, its end time (5 seconds with Undo, otherwise 2) and `varToastOn`, then goes to the desk. The timer on the desk ticks every half second and hides the toast once its time is up, so it works the same whether the toast was set on the desk or on another screen. A timer pauses when a phone puts Teams in the background, which is why nothing important waits for it.

### 7.5 Actions

| Control | Property | Formula |
|---|---|---|
| btnPrimary (in conActions and in conPin) | Text | `If(IsSteward, "Open the cockpit", "Log a touch")` |
| btnPrimary | OnSelect | `If(IsSteward, Launch(CockpitUrl), Navigate(scrTouch))` |
| btnPrimary, conActions, conPin | Visible | `!IsBlank(Role1)` and, for conActions `!IsPhone`, for conPin `IsPhone` |
| btnLogText | Visible · OnSelect | `IsSteward And !IsPhone` · `Navigate(scrTouch)` · text action "Log a touch" |
| btnAsk | OnSelect | `Set(varMode, "ask"); Set(varAskRole, Blank()); Navigate(scrAsk)` · text action "Ask a role" |
| btnMap | OnSelect | `Navigate(scrMap)` · text action "Map" |

The app cannot switch its own Teams channel. "Open the cockpit" launches the copied link to the Power BI tab in Stewards. On a phone, Teams may open that link in a browser; the tab stays pinned in Stewards either way.

## 8. scrTask · One task, with evidence

```powerfx
// scrTask.OnVisible: reload the task, complete a missing TaskCode, and set ProofOnFile if evidence is already
// on file but the flag was not written (CT11 K2). Any failure keeps the screen locked; open the task again.
// Set would store an error silently, so every result is checked before Set sees it (CT12 N1).
UpdateContext({locBusy: true, locLoaded: false, locLinkOpen: false});
Reset(attFile);
IfError(
    // 1 · the task as it is now. A task that is no longer in the list stops here too
    With(
        {t: LookUp(Tasks, ID = varTask.ID)},
        If(
            IsBlank(t.ID),
            Error({Kind: ErrorKind.NotFound, Message: "The task is no longer in the list."}),
            Set(varTask, t)
        )
    ),
        Notify("It did not leave the yard. Check the signal and try once more.", NotificationType.Error),
    // 2 · a missing TaskCode
    If(
        IsBlank(varTask.TaskCode),
        With(Patch(Tasks, varTask, {TaskCode: "CT-" & Text(varTask.ID, "0000")}) As saved, Set(varTask, saved))
    ),
        Notify("It did not leave the yard. Check the signal and try once more.", NotificationType.Error),
    // 3 · evidence on file whose flag was not written
    If(
        !varTask.ProofOnFile And !IsBlank(LookUp(Evidence, TaskCode = varTask.TaskCode, ID)),
        With(Patch(Tasks, varTask, {ProofOnFile: true}) As saved, Set(varTask, saved))
    ),
        Notify("It did not leave the yard. Check the signal and try once more.", NotificationType.Error),
    UpdateContext({locLoaded: true})
);
UpdateContext({locBusy: !locLoaded})
```

| Control | Property | Formula |
|---|---|---|
| lblTaskTitle | Text | `varTask.Title` |
| btnTaskChip | Text | `If(varTask.Status.Value <> "Delivered" And varTask.Due < Today(), "Overdue", varTask.Status.Value)` |
| btnTaskChip | Fill · Color | `Switch(Self.Text, "Overdue", cRed, "In Transit", cBlue, "Delivered", cNavy, cIce)` · `If(Self.Text = "Booked", cNavy, cWhite)` |
| lblRoleKey / lblRoleVal | Text | `"Responsible role"` / `LookUp(colRoles, RoleCode = varTask.OwnerRoleCode).Title` |
| lblDueKey / lblDueVal | Text | `"Due"` / see below |
| lblAskedKey / lblAskedVal | Text | `"Asked by"` / `LookUp(colRoles, RoleCode = varTask.RequestedByRoleCode).Title` |
| lblWhatKey, conHintCard | Visible | `!IsBlank(varTask.ProofHint)` · label "What delivered means", card text `varTask.ProofHint` |
| lblEvidenceKey | Text | `"Evidence" & If(varTask.ProofRequired, ", required", ", if you have it")` |
| attFile | see below | the File button |
| addPhoto | see below | the Photo button |
| btnLink | Text · DisplayMode · OnSelect | `"Link"` · `If(locBusy, DisplayMode.Disabled, DisplayMode.Edit)` · `UpdateContext({locLinkOpen: true}); SetFocus(txtLink)` |
| lblEvidenceHint | Text | `If(varTask.ProofRequired, "One is enough. Program evidence only: no customer, shipment or rate data.", "optional · one is enough") & If(OnMobileOS, " On the phone: Photo or Link. Send files from the desktop.", "")` |
| conLinkRow | Visible | `locLinkOpen` · holds txtLink (HintText `"Paste a link to the evidence"`) and btnLinkAdd (`"Add"`, DisplayMode `If(locBusy, DisplayMode.Disabled, DisplayMode.Edit)`) |
| galEvidence | Items · row text | `Filter(Evidence, TaskCode = varTask.TaskCode)` · `ThisItem.Kind.Value & " · " & ThisItem.'File name with extension' & " ✓"` |
| lblLinkOnFile | Text · Visible | `"Link · " & Left(varTask.ProofLink, 40) & " ✓"` · `!IsBlank(varTask.ProofLink)` |
| lblNeed | Text | `"Add evidence first" & If(IsBlank(varTask.ProofHint), ".", ": " & varTask.ProofHint & If(EndsWith(varTask.ProofHint, "."), "", "."))` |
| lblNeed | Visible · Color | `varTask.ProofRequired And !varTask.ProofOnFile` · `cRed` |
| btnDeliverTask | Text · DisplayMode | `"Mark delivered"` · `If(locBusy Or varTask.Status.Value = "Delivered" Or (varTask.ProofRequired And !varTask.ProofOnFile), DisplayMode.Disabled, DisplayMode.Edit)` |

```powerfx
// lblDueVal.Text
With(
    {d: Date(Year(varTask.Due), Month(varTask.Due), Day(varTask.Due))},
    With(
        {dd: DateDiff(Today(), d, TimeUnit.Days), n: DateDiff(Day0, d, TimeUnit.Days)},
        If(
            IsBlank(Day0),
            Text(d, "dddd, mmmm d"),
            Switch(
                true,
                dd < -1, Text(-dd) & " days late (Day " & n & ")",
                dd = -1, "1 day late (Day " & n & ")",
                dd = 0, "Today (Day " & n & ")",
                dd = 1, "Tomorrow (Day " & n & ")",
                dd <= 6, Text(d, "dddd") & " (Day " & n & ")",
                "Day " & n & ", in " & dd & " days"
            )
        )
    )
)
```

**Before the evidence formulas:** build the helper flow SaveEvidence from BK04 §9 and add it to this app in the Power Automate pane. Until then the name SaveEvidence is unknown and the App checker cannot be clean.

**Evidence: three doors, one is enough.** A link is a Patch. A file or a photo travels to the helper flow SaveEvidence (BK04, H1), which stores it in the Evidence library with TaskCode, BranchCode and Kind. Lists keep attachments off.

| Door | Control | Where it works |
|---|---|---|
| File | Attachments control `attFile` | Teams on a desktop or in a browser. Microsoft does not support uploading attachments in canvas apps in Teams on iOS or Android, so the app hides it there (BK-7) |
| Photo | Add picture button `addPhoto` | Desktop and phone. *Assumption: Teams on the phone opens the picture picker. Test one iPhone and one Android in week 1 (BK07, T6)* |
| Link | Text input and Add | Everywhere |

How to get the Attachments control: in any test list that has attachments on (outside the Control Tower site), add an Edit form to this app, copy its Attachments control, paste it into `conEvidenceButtons`, delete the form and remove that data source. Microsoft Learn's exercise "Upload file to SharePoint document library" takes exactly this route. Microsoft's reference for the control says that upload works only inside a form and that the control looks disabled outside one. The two pages disagree (both in BK00 §10). The kit follows the exercise, and T6 decides on Kinward Freight's tenant before go-live (decision BK-36, CT12 N5).

**If T6 fails** (File adds no file, or looks disabled), keep a form instead. In the Control Tower site, create a list `EvidenceForm` with attachments on and no other column; it stays empty. Add an Edit form `frmFile` on it with DefaultMode `FormMode.New` and only the Attachments card, put it in `conEvidenceButtons`, name its Attachments control `attFile` and give it the properties and the OnAddFile formula below, with `ResetForm(frmFile)` in place of `Reset(Self)` and of `Reset(attFile)` in scrTask.OnVisible. The form is never submitted, so nothing is stored in EvidenceForm; the file still goes to H1. Then run T6 again.

| Control | Property | Value |
|---|---|---|
| attFile | Visible · MaxAttachments · MaxAttachmentSize · Items · AddAttachmentText | `!OnMobileOS` · 1 · 25 · `Blank()` · `"File"` |
| attFile | DisplayMode | `If(locBusy, DisplayMode.Disabled, DisplayMode.Edit)` |
| addPhoto | Text · DisplayMode | `"Photo"` · `If(locBusy, DisplayMode.Disabled, DisplayMode.Edit)` |

```powerfx
// attFile.OnAddFile. The control itself refuses a file over 25 MB; the flow checks again.
// Two steps: the flow stores the file, then the task notes it. If only the second fails, the file is safe:
// scrTask.OnVisible sets ProofOnFile the next time the task opens. With hands on no error to Set (CT12 N1).
With(
    {f: First(Self.Attachments)},
    UpdateContext({locBusy: true, locSaved: false});
    IfError(
        With(
            SaveEvidence.Run(varTask.TaskCode, varTask.BranchCode, "File", {contentBytes: f.Value, name: f.Name}) As r,
            If(r.ok = "yes", UpdateContext({locSaved: true}), Notify(r.message, NotificationType.Error))
        ),
        Notify("It did not leave the yard. Check the signal and try once more.", NotificationType.Error)
    );
    If(
        locSaved,
        IfError(
            With(Patch(Tasks, varTask, {ProofOnFile: true}) As saved, Set(varTask, saved)),
            Notify("It did not leave the yard. Check the signal and try once more.", NotificationType.Error),
            Refresh(Evidence)
        )
    );
    UpdateContext({locBusy: false});
    Reset(Self)
)
```

```powerfx
// addPhoto.OnChange: the same two steps as the file
If(
    !IsBlank(Self.Media),
    UpdateContext({locBusy: true, locSaved: false});
    IfError(
        With(
            SaveEvidence.Run(varTask.TaskCode, varTask.BranchCode, "Photo", {contentBytes: Self.Media, name: Coalesce(Self.FileName, "photo.jpg")}) As r,
            If(r.ok = "yes", UpdateContext({locSaved: true}), Notify(r.message, NotificationType.Error))
        ),
        Notify("It did not leave the yard. Check the signal and try once more.", NotificationType.Error)
    );
    If(
        locSaved,
        IfError(
            With(Patch(Tasks, varTask, {ProofOnFile: true}) As saved, Set(varTask, saved)),
            Notify("It did not leave the yard. Check the signal and try once more.", NotificationType.Error),
            Refresh(Evidence)
        )
    );
    UpdateContext({locBusy: false});
    Reset(Self)
)
```

```powerfx
// btnLinkAdd.OnSelect. The link box closes only after the write has returned (CT12 N1)
If(
    !locBusy,
    If(
        StartsWith(Lower(Trim(txtLink.Text)), "https://"),
        UpdateContext({locBusy: true});
        IfError(
            With(
                Patch(Tasks, varTask, {ProofLink: Trim(txtLink.Text), ProofOnFile: true}) As saved,
                Set(varTask, saved);
                UpdateContext({locLinkOpen: false})
            ),
            Notify("It did not leave the yard. Check the signal and try once more.", NotificationType.Error)
        );
        UpdateContext({locBusy: false}),
        Notify("Paste a link that starts with https://.", NotificationType.Warning)
    )
)
```

```powerfx
// btnDeliverTask.OnSelect
UpdateContext({locBusy: true});
With(
    {prev: varTask.Status.Value},
    IfError(
        Patch(Tasks, varTask, {Status: {Value: "Delivered"}, NotifySent: false}),
        UpdateContext({locBusy: false});
        Notify("It did not leave the yard. Check the signal and try once more.", NotificationType.Error),
        Set(varUndo, {ID: varTask.ID, Title: varTask.Title, Prev: prev});
        Set(varToast, {Text: "Delivered · " & varTask.Title, Undo: true});
        Set(varToastUntil, DateAdd(Now(), 5, TimeUnit.Seconds));
        Set(varToastOn, true);
        UpdateContext({locBusy: false});
        Navigate(scrDesk)
    )
)
```

There is no Save. The only primary button is Mark delivered.

## 9. scrAsk · Ask a role, and Answer

One screen, two modes: `varMode = "ask"` from My Desk or the Map, `varMode = "answer"` from a question row. Still five screens.

```powerfx
// scrAsk.OnVisible. EX-1: the FAQ search runs on a local copy, capped at 450 answers.
UpdateContext({locBusy: false, locUsed: false, locAnswer: "", locDetail: ""});
IfError(ClearCollect(colFaq, Filter(Answers, InFAQ = true)), Notify("It did not leave the yard. Check the signal and try once more.", NotificationType.Error));
Reset(txtAsk); Reset(txtAnswer); Reset(txtDetail); Reset(tglFaq)
```

At 451 answers the box falls back to StartsWith on QuestionTitle, and the Control Tower Lead archives old FAQ rows (InFAQ = No). The data row limit stays 500.

**The FAQ match (F1).** Used four times: as the Items of galHits and galSimilar, and inside `!IsEmpty(…)` as the test of their labels lblHitsKey and lblSimilarKey. A gallery's AllItems holds only what it has loaded, so the labels test the hit table itself (CT12 N2). It finds shared words longer than three letters, ignores common words, needs two shared words (or one, if the text has only one), and ranks by the count. A short fragment such as "pdf" matches inside the question.

```powerfx
// F1: replace TEXT with txtAsk.Text (galHits) or varQuestion.Title (galSimilar, and use 2 instead of 3)
With(
    {t: Lower(Trim(TEXT))},
    With(
        {ws: Filter(
            Split(Substitute(Substitute(Substitute(Substitute(t, "?", " "), ",", " "), ".", " "), "!", " "), " ") As w,
            Len(w.Value) > 3 And IsBlank(LookUp(StopWords As s, s.Value = w.Value))
        )},
        If(
            Len(t) < 2,
            Blank(),
            CountRows(ws) = 0,
            FirstN(Filter(colFaq, t in Lower(QuestionTitle)), 3),
            DropColumns(
                FirstN(
                    Sort(
                        Filter(
                            AddColumns(colFaq As f, Score, CountIf(ws As w, w.Value in Lower(f.QuestionTitle))),
                            Score >= Min(2, CountRows(ws))
                        ),
                        Score,
                        SortOrder.Descending
                    ),
                    3
                ),
                Score
            )
        )
    )
)
```

### 9.1 Ask mode (container conAskMode, Visible `varMode = "ask"`)

| Control | Property | Formula |
|---|---|---|
| lblAskTitle · lblAskSub | Text | `"Ask a role"` · `"Choose a role. Its holder or deputy replies. Answers can be added to the FAQ."` |
| lblAskKey · txtAsk | Text · MaxLength · HintText · DelayOutput | `"Your question, one line"` · 255 · `"Matching answers show up as you type"` · true |
| lblHitsKey | Text · Visible | `"Already answered?"` · `Len(Trim(txtAsk.Text)) >= 2 And If(!FaqFull, !IsEmpty(F1), !IsBlank(LookUp(Answers, InFAQ = true And StartsWith(QuestionTitle, Trim(txtAsk.Text)), ID)))`, with F1 pasted for `txtAsk.Text` |
| galHits | Items · Visible | F1 with `txtAsk.Text` · `!FaqFull` |
| galHitsStart | Items · Visible · Height | `Filter(Answers, InFAQ = true, StartsWith(QuestionTitle, Trim(txtAsk.Text)))`, fully delegated · `FaqFull And Len(Trim(txtAsk.Text)) >= 2` · `3 * Self.TemplateHeight`, scrolls for more |
| hit template | three labels | `ThisItem.QuestionTitle` (Semibold) · `LookUp(colRoles, RoleCode = ThisItem.RoleCode).ShortName & " · " & ThisItem.Title` · `ThisItem.Body` with Visible `ThisItem.Body <> ThisItem.Title` |
| lblNoHits | Text · Visible | `"Nothing on file yet. Send it, and the reply can join the FAQ."` · `Len(Trim(txtAsk.Text)) >= 2 And !lblHitsKey.Visible` |
| lblWhoKey | Text | `"Who answers"` |
| galRoleChips | Items · WrapCount · TemplateHeight | `Filter(colRoles, !IsDigital, !IsExternal, RoleCode <> "CEO", RoleCode <> Role1, RoleCode <> Role2)` · `If(IsPhone, 2, 4)` · 56 |
| btnRoleChip | Text · Fill · Color · OnSelect | `ThisItem.ShortName` · `If(varAskRole = ThisItem.RoleCode, cNavy, cWhite)` · `If(varAskRole = ThisItem.RoleCode, cWhite, cNavy)` · `Set(varAskRole, ThisItem.RoleCode)` |
| lblPickRole | Text · Visible | `"Pick the role that should answer. Not a person."` · `!IsBlank(Trim(txtAsk.Text)) And IsBlank(varAskRole)` |
| btnSendQ | Text · DisplayMode | `"Send"` · `If(locBusy Or IsBlank(varAskRole) Or IsBlank(Trim(txtAsk.Text)), DisplayMode.Disabled, DisplayMode.Edit)` |

The CEO is not on the chips: the CEO takes decisions, not questions (CT02). Digital and outside roles are not on them either. `galRoleChips` filters a collection, so `<>` is fine there.

```powerfx
// btnSendQ.OnSelect
UpdateContext({locBusy: true});
IfError(
    Patch(Questions, Defaults(Questions), {
        Title: Trim(txtAsk.Text),
        BranchCode: varBranch,
        ToRoleCode: varAskRole,
        AskedBy: MyPerson,
        AskedByEmail: MyEmail,
        AskedByRoleCode: Role1,
        Status: {Value: "Open"},
        Due: DateAdd(Now(), 48, TimeUnit.Hours),
        Escalated: false
    }),
    UpdateContext({locBusy: false});
    Notify("It did not leave the yard. Check the signal and try once more.", NotificationType.Error),
    UpdateContext({locBusy: false});
    Set(varToast, {Text: "Sent to " & LookUp(colRoles, RoleCode = varAskRole).ShortName & ".", Undo: false});
    Set(varToastUntil, DateAdd(Now(), 2, TimeUnit.Seconds));
    Set(varToastOn, true);
    Navigate(scrDesk)
)
```

### 9.2 Answer mode (container conAnswerMode, Visible `varMode = "answer"`)

| Control | Property | Formula |
|---|---|---|
| lblAnswerTitle | Text | `"Answer"` |
| lblAnswerSub | Text | `LookUp(colRoles, RoleCode = varQuestion.AskedByRoleCode).HolderTitle & " asks " & LookUp(colRoles, RoleCode = varQuestion.ToRoleCode).ShortName & " · " & If(varQuestion.Status.Value = "Escalated", "Escalated. The Control Tower is following up. The reply is still yours.", With({h: DateDiff(Now(), varQuestion.Due, TimeUnit.Hours)}, If(h <= 0, "Due now", Text(h) & " h left")))` |
| conQuote · lblQuote | Text | card with `varQuestion.Title`, Semibold |
| lblSimilarKey | Text · Visible | `"Already in the FAQ"` · `!FaqFull And !IsEmpty(F1)`, with F1 pasted for `varQuestion.Title`, top 2 |
| galSimilar | Items · Visible | F1 with `varQuestion.Title`, top 2 · `!FaqFull` |
| btnUseAnswer | Text · OnSelect | `"Use this answer"` (text action) · `UpdateContext({locAnswer: ThisItem.Title, locDetail: If(ThisItem.Body = ThisItem.Title, "", ThisItem.Body), locUsed: true}); Reset(txtAnswer); Reset(txtDetail); Reset(tglFaq)` |
| lblAnswerKey · txtAnswer | Text · Default · MaxLength | `"Your answer, one line"` · `locAnswer` · 255 |
| lblDetailKey · txtDetail | Text · Default · Mode | `"Detail, if you need it"` · `locDetail` · Multiline |
| lblAnswerHint | Text | `"The one line goes back to whoever asked. The FAQ shows the line and the detail."` |
| tglFaq · lblFaqKey | Default · Text | `!locUsed` · `"Add to FAQ"` |
| lblFaqNote | Text · Visible | `"Already in the FAQ. No new entry needed."` · `locUsed And !tglFaq.Value` |
| btnSendA | Text · DisplayMode | `"Send"` · `If(locBusy Or IsBlank(Trim(txtAnswer.Text)), DisplayMode.Disabled, DisplayMode.Edit)` |

"Use this answer" fills the boxes and switches Add to FAQ off. It never sends.

```powerfx
// btnSendA.OnSelect: the answer, then the question's status. Flow 6 tells the person who asked.
UpdateContext({locBusy: true});
IfError(
    Patch(Answers, Defaults(Answers), {
        Title: Trim(txtAnswer.Text),
        Body: Coalesce(Trim(txtDetail.Text), Trim(txtAnswer.Text)),
        QuestionLink: {Id: varQuestion.ID, Value: varQuestion.Title},
        QuestionId: varQuestion.ID,
        QuestionTitle: varQuestion.Title,
        RoleCode: varQuestion.ToRoleCode,
        AnsweredBy: MyPerson,
        InFAQ: tglFaq.Value
    }),
    UpdateContext({locBusy: false});
    Notify("It did not leave the yard. Check the signal and try once more.", NotificationType.Error),
    IfError(
        Patch(Questions, varQuestion, {Status: {Value: "Answered"}}),
        Notify("The answer is saved. The question will close within minutes.", NotificationType.Warning)
    );
    UpdateContext({locBusy: false});
    Set(varToast, {Text: "Answer sent.", Undo: false});
    Set(varToastUntil, DateAdd(Now(), 2, TimeUnit.Seconds));
    Set(varToastOn, true);
    Navigate(scrDesk)
)
```

If the second Patch fails, Flow 6 sets the question to Answered as its first step, before it posts, within minutes of the answer (BK04 §8). That is why the warning can promise it. If Flow 6 fails too, its red run shows in the daily look (BK11 §4), and Flow 3 sets the status once the question is past due (CT12 K2).

## 10. scrTouch · Log a touch

Two taps from the desk: Log a touch, then the reason. The chip is the log.

```powerfx
// scrTouch.OnVisible
UpdateContext({locNoteOpen: false, locOtPending: false, locBusy: false});
Reset(txtNote)
```

| Control | Property | Formula |
|---|---|---|
| lblTouchTitle · lblTouchSub | Text | `"Log a touch"` · `"When you step in by hand, tap the reason. That logs it. No shipment, customer or rate details."` |
| btnOpenNote | Text · Visible · OnSelect | `"Note, if you need one"` (text action) · `!locNoteOpen` · `UpdateContext({locNoteOpen: true}); SetFocus(txtNote)` |
| conNote | Visible | `locNoteOpen` · holds lblNoteKey `"Note, one line"`, txtNote (MaxLength 255), lblNoteHint, btnLogOther |
| lblNoteHint | Text | `If(locOtPending, "Other reason needs a short note.", "Then tap the reason.")` |
| btnLogOther | Text · Visible · OnSelect | `"Log it"` · `locOtPending` · the T1 formula below with `rc: LookUp(colReasons, Code = "OT01")` and without the first If |
| lblStep1 … lblStep9 | Text | `Upper("Order intake")` … in the order of the nine steps, "Any step" last |
| galStep1 … galStep9 | Items · WrapCount · TemplateHeight | `Filter(colReasons, Step.Value = "Order intake")` … · `If(IsPhone, 1, 2)` · 56 |
| btnReason | Text · DisplayMode | `ThisItem.Code & "  " & ThisItem.Title` · `If(locBusy, DisplayMode.Disabled, DisplayMode.Edit)` |

Build the first group, copy it eight times, change one string. The steps: Order intake, Rate, Carrier booking, Documents, Status, Customs data, Invoice, Cost match, Any step.

```powerfx
// T1 · btnReason.OnSelect
If(
    ThisItem.Code = "OT01" And IsBlank(Trim(txtNote.Text)),
    UpdateContext({locNoteOpen: true, locOtPending: true});
    SetFocus(txtNote),
    UpdateContext({locBusy: true});
    With(
        {rc: ThisItem},
        IfError(
            Patch(TouchLog, Defaults(TouchLog), {
                Title: rc.Title,
                BranchCode: varBranch,
                Reason: {Id: rc.ID, Value: rc.Title},
                ReasonCode: rc.Code,
                Step: {Value: rc.Step.Value},
                Note: Trim(txtNote.Text),
                WeekStart: WeekStartUtcNoon
            }),
            UpdateContext({locBusy: false});
            Notify("It did not leave the yard. Check the signal and try once more.", NotificationType.Error),
            UpdateContext({locBusy: false});
            Set(varToast, {Text: "Logged.", Undo: false});
            Set(varToastUntil, DateAdd(Now(), 2, TimeUnit.Seconds));
            Set(varToastOn, true);
            Navigate(scrDesk)
        )
    )
)
```

No undo on a touch: a wrong tap is harmless, and an owner can delete the row (Blueprint §3 no. 9). The person is the row's Created By; the time is Created.

## 11. scrMap · Map

Orientation, not a place to work. The full drawing stays the exhibit.

```powerfx
// scrMap.OnVisible: the gate and the day follow from MapGate and MapPilotDay (section 3)
IfError(
    Refresh(Branches), Notify("It did not leave the yard. Check the signal and try once more.", NotificationType.Error),
    ClearCollect(colHolders, Filter(RoleHolders, BranchCode = varBranch Or BranchCode = "ALL", IsPrimary = true)),
        Notify("It did not leave the yard. Check the signal and try once more.", NotificationType.Error)
)
```

| Control | Property | Formula |
|---|---|---|
| lblMapTitle · lblMapSub | Text | `"Map"` · `"Where the pilot stands, and who answers what."` |
| galGates | Items · WrapCount | `colMilestones` · `If(IsPhone, 3, 6)` |
| gate tile | Text · Fill · Color | `ThisItem.Title & Char(10) & "Day " & ThisItem.GateDay` · `If(ThisItem.Title = MapGate, cNavy, ThisItem.GateDay < MapGateDay, cIce, cWhite)` · `If(ThisItem.Title = MapGate, cWhite, cNavy)` |
| lblHere | Text | see below |
| lblLayer1 … lblLayer5 | Text | `"STEERING"`, `"BRANCH"`, `"BUILD"`, `"OPERATIONS"`, `"OUTSIDE"` |
| galLayer1 … galLayer5 | Items | `Filter(colRoles, Layer.Value = "Steering")` … one per layer |
| lblRoleName | Text | `ThisItem.Title & If(ThisItem.IsDigital, " · Digital", "") & If(ThisItem.IsExternal, " · Outside", "")` |
| lblMission | Text | `ThisItem.Mission` |
| lblHolder | Text | see below |
| btnAskRole | Text · Visible | `"Ask"` · `!ThisItem.IsDigital And !ThisItem.IsExternal And ThisItem.RoleCode <> "CEO" And ThisItem.RoleCode <> Role1 And ThisItem.RoleCode <> Role2` |
| btnAskRole | OnSelect | `Set(varMode, "ask"); Set(varAskRole, ThisItem.RoleCode); Navigate(scrAsk)` |

```powerfx
// lblHere.Text
If(
    IsBlank(MapPilotDay),
    "The pilot has not started. The Control Tower Lead sets Day 0.",
    "Day " & MapPilotDay & ". " & MapGate & " on Day " & MapGateDay & "." &
    If(IsBlank(MapNextGate), "", " Next: " & MapNextGate.Title & " on Day " & MapNextGate.GateDay & ", in " & (MapNextGate.GateDay - MapPilotDay) & " days.")
)
```

```powerfx
// lblHolder.Text: the primary holder's name, or "No one named yet." Never an invented name.
If(
    ThisItem.IsDigital,
    "Run by " & LookUp(colRoles, RoleCode = ThisItem.CustodianRoleCode).Title,
    ThisItem.IsExternal,
    "Kinward Freight contact: " & LookUp(colRoles, RoleCode = ThisItem.CustodianRoleCode).Title,
    ThisItem.RoleCode = Role1 Or ThisItem.RoleCode = Role2,
    "That is you",
    With(
        {hb: LookUp(colHolders, RoleCode = ThisItem.RoleCode And BranchCode = varBranch)},
        With(
            {h: If(IsBlank(hb), LookUp(colHolders, RoleCode = ThisItem.RoleCode And BranchCode = "ALL"), hb)},
            If(IsBlank(h.PersonEmail), "No one named yet.", h.Person.DisplayName)
        )
    )
)
```

The gate strip reads Branches.CurrentGate, which the Control Tower Lead moves after each gate decision. The day count comes from GoLive through Day0. Neither is stored in the app.

## 12. Put the app in Teams

1. Save and publish.
2. Share the app with the pilot members as User, best through one security group, for example `Control Tower Pilot`. The SharePoint permissions from BK01 do the rest.
3. make.powerapps.com, Apps, the app's menu, **Add to Teams**, Add to a team: Control Tower, channel General. Tab name: Control Tower.
4. Open it once on a desktop and once in Teams on a phone with a test account per role.

## 13. Every string in the app

| Where | Text |
|---|---|
| Desk | My Desk · Your program tasks. Live shipment work stays in CargoWise. · Clear desk. · {n} in transit · {m} overdue · OVERDUE · past its date · IN TRANSIT · work underway · BOOKED · ready to start · Nothing here. · Mark delivered · Delivered today · {n} · Delivered today. Reopen it if that was a mistake. · Reopen · QUESTIONS FOR MY ROLE · {Role} asks · {n} h left · Due now · Escalated · still yours to answer · Answer · No questions waiting for your role. · Log a touch · Open the cockpit · Ask a role · Map · No role on this desk yet. The Control Tower Lead adds you. |
| Row meta | Asked by {Role} · {n} days late · 1 day late · Due today · Due tomorrow · Due {Fri} · Due Day {n} · evidence needed |
| Toasts | Delivered · {Title} [Undo] · Reopened · {Title} · Sent to {Role}. · Answer sent. · Logged. |
| Task | Responsible role · Due · Asked by · What delivered means · Evidence, required · Evidence, if you have it · File · Photo · Link · Add · Paste a link to the evidence · One is enough. Program evidence only: no customer, shipment or rate data. · optional · one is enough · On the phone: Photo or Link. Send files from the desktop. · Add evidence first: {hint}. |
| Ask | Ask a role · Choose a role. Its holder or deputy replies. Answers can be added to the FAQ. · Your question, one line · Matching answers show up as you type · Already answered? · Nothing on file yet. Send it, and the reply can join the FAQ. · Who answers · Pick the role that should answer. Not a person. · Send |
| Answer | Answer · {Role} asks {Role} · Escalated. The Control Tower is following up. The reply is still yours. · Already in the FAQ · Use this answer · Your answer, one line · Detail, if you need it · The one line goes back to whoever asked. The FAQ shows the line and the detail. · Add to FAQ · Already in the FAQ. No new entry needed. |
| Touch | Log a touch · When you step in by hand, tap the reason. That logs it. No shipment, customer or rate details. · Note, if you need one · Note, one line · Then tap the reason. · Other reason needs a short note. · Log it |
| Map | Map · Where the pilot stands, and who answers what. · Day {n}. {Gate} on Day {n}. Next: {Gate} on Day {n}, in {n} days. · The pilot has not started. The Control Tower Lead sets Day 0. · Run by {Role} · Kinward Freight contact: {Role} · That is you · No one named yet. · Ask |
| Errors | It did not leave the yard. Check the signal and try once more. · That file is over 25 MB. Send a link instead. · Paste a link that starts with https://. · The answer is saved. The question will close within minutes. |

Words the app never uses: Submit, Save, OK, Complete, Done, Ticket, Backlog, Sprint, Assignee, Owner, Upload, User. The row is its title.

## 14. Check before Part 4

- [ ] SaveEvidence is added to the app. App checker: no errors, no delegation warnings.
- [ ] No formula uses First, FirstN, Last or LastN on a list: a search in Studio for First finds it only on collections and controls.
- [ ] No IfError hands a fallible result to Set: a search in Studio for "Set(varTask, Patch" and "Set(varTask, LookUp" finds nothing.
- [ ] No AllItems in any formula: the count lines read colDeskOpen and colDeskDone, the FAQ labels test F1 with IsEmpty.
- [ ] No Set assigns a derived value: only varBranch, varTask, varQuestion, varMode, varAskRole, varUndo, varBusyId, varDoneOpen and the toast variables.
- [ ] Five screens with the names above. No sixth.
- [ ] A test account per role (Operator, Branch Manager, Rates, Control Tower Lead, CEO) lands on its own desk. An account without a RoleHolders row sees "No role on this desk yet."
- [ ] "Open the cockpit" shows for the CEO and the Control Tower Lead only.
- [ ] On a phone width the primary button is pinned at the bottom and the text actions sit in the header.
- [ ] The File button is hidden in Teams on a phone; Photo and Link show. On a desktop it adds a file (T6); if not, build the form from section 8.
