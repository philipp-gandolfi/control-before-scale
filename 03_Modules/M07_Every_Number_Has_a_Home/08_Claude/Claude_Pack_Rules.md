# Monthly CEO Letter: Claude Pack Rules

Beta edition · November 2026

## What the Pack is

The Claude Pack is the set of nine files that CargoVault exports for one released report. It is small on purpose. A management letter needs approved totals and definitions, not transactions. CargoVault does the arithmetic. The Cockpit displays the released numbers. Claude writes from the Pack and does no arithmetic of its own.

Press **Export Claude Pack** and choose a released report. The files go to `Output\ClaudePack\<ReportID>`. Read the export message: it names the folder and any suppressed rows or files. A draft can never be exported. A released report is never recalculated; a correction is a new report with a new ID and a reason. Keep every letter tied to the Pack it was written from.

## The nine files and their columns

Column names and order are fixed. A file that looks similar but has other columns is not a Pack file.

| File | Columns, in order | What it holds |
|---|---|---|
| `00_Pack_Manifest.csv` | Item, Value | One control item per row: report ID, data class, period, cutoff, release time and role, definition set, target set, source files, data rows per file and suppression notes. The release role is CFO, never a person's name. |
| `01_KPI_Summary.csv` | KPI_ID, Label, Unit, Value, DisplayValue, PriorValue, DisplayPriorValue, Change, ChangeUnit, DisplayChange, Target, WatchLevel, Better, Status, StatusReason, Numerator, Denominator, Coverage, Basis, DisplayNumerator, DisplayDenominator, DisplayCoverage | The twelve CEO measures with the released prior month, change, target, watch level, status and the reason when a measure is not rated. Numerator, denominator and coverage appear where a measure has them. |
| `02_Trend.csv` | PeriodYM, ReportID, KPI_ID, Label, Value, DisplayValue, Status | Released monthly history of the company. Each month carries its own report ID. |
| `03_Branch_Summary.csv` | BranchCode, DepartedShipments, Revenue, GrossProfit, GrossMarginPct, ArrivalsMeasured, ArrivalsOnTime, JobsDue, JobsClosedLate, UnbilledRevenue, DisplayRevenue, DisplayGrossProfit, DisplayGrossMarginPct, DisplayUnbilledRevenue | Branch totals. Departures follow the departure month, money follows the finance period, arrivals follow the month due, jobs follow the deadline month and unbilled revenue is a cutoff balance. |
| `04_Trade_Lane_Summary.csv` | TradeLane, Mode, HousesWithRevenue, Revenue, GrossProfit, GrossMarginPct, ArrivalsMeasured, ArrivalsOnTime, DisplayRevenue, DisplayGrossProfit, DisplayGrossMarginPct | Trade-lane totals by mode. A lane is a reporting group, not evidence about a carrier. |
| `05_Customer_Summary.csv` | ReportingCustomer, Houses, Revenue, GrossProfit, GrossMarginPct, PositiveOpenAR, ARMoreThan30DaysPastDue, DisplayRevenue, DisplayGrossProfit, DisplayGrossMarginPct, DisplayPositiveOpenAR, DisplayARMoreThan30DaysPastDue | Reporting-customer codes or OTHER, with finance-period results and cutoff receivables. |
| `06_AR_Unbilled_Summary.csv` | Section, Item, AmountUSD, Items, DisplayAmountUSD | Aging of positive open items, credits and unapplied receipts, and unbilled revenue by branch. A row is identified by Section and Item together. |
| `07_Quality_Summary.csv` | Code, Count, Message | Counts by DQ and BX message code, without record keys. An exception count is not a finding about a person. |
| `08_Definitions_and_Targets.csv` | KPI_ID, Label, FullName, Definition, Basis, Owner, Better, Target, WatchLevel, EffectiveFrom | The definitions, owners, directions, targets and effective date used for this report. |

Data rows are counted without the header. Blank cells mean "not supplied", never zero.

## How Claude quotes numbers

**Display columns first.** Every money and percentage column has a companion that starts with "Display": DisplayValue, DisplayPriorValue, DisplayChange, DisplayRevenue, DisplayGrossMarginPct, DisplayCoverage, DisplayAmountUSD and the rest. Claude quotes the Display column, exactly as it stands: sign, dollar sign, commas, "%" and "pts". The raw columns are there for checking. Claude never quotes them, rounds them or converts them.

**Counts as they stand.** Houses, items, jobs, arrivals and message counts have no Display column. Claude quotes them as they stand: "4 of 27 measurable houses."

**Changes in a sentence.** In prose, Claude may write the sign of a DisplayChange as a word and "pts" as "points". The digits stay exactly as supplied: "+25.2%" can read "rose 25.2%"; "-1.8 pts" can read "fell 1.8 points". In a table, DisplayChange is copied as it stands.

**Comparisons in words, no new numbers.** Claude may compare values from the Pack in words: higher, lower, the largest, the thinnest. It never creates a number: no sums, differences, ratios, averages, estimates or shares in words such as "more than half" or "a quarter." Two counts side by side do not license a rate.

**Numbers in decision questions.** A person may give Claude decision questions that carry their own numbers, for example a proposed deadline: "within three working days." Such a number is a proposal, not data. Claude keeps it word for word, presents it as a proposal and cites it as "Prompt (decision question)." It never replaces a Pack figure, and Claude does not calculate with it. Every other number needs a Pack source.

**What must stay visible.** Every relevant not-rated reason. The coverage of Arrived by first ETA whenever that measure is discussed. Every suppression that limits what can be said.

## Small groups and what never enters the Pack

A customer or trade-lane row needs at least five contributing houses. Smaller customers are merged into **OTHER**, smaller lanes into **Other lanes**. If the merged group still has fewer than five houses, it is suppressed and the manifest says why. A fully suppressed file keeps its header. Claude does not reconstruct a hidden group from what remains. Codes and aggregation reduce exposure; they do not make anyone anonymous.

The Pack never contains shipment, job, invoice or item IDs, customer or employee names, email addresses, raw files or free-text comments. Fixed labels, definitions and message texts explain the totals; they are not a channel for record notes. Do not add sheets, screenshots, release receipts or rejection reports to the upload.

## Before upload and after signature

1. Compare report ID, period, data class and cutoff with the release receipt.
2. Read the release role, source files, definition set and target set in the manifest.
3. Confirm every file and its data-row count; the header does not count.
4. Read every suppression note.
5. Open the company Claude project **Monthly CEO Letter** on the approved Team or Enterprise plan.
6. Upload the nine CSV files of this report, not a ZIP and not the source archive.
7. Run **P-01 Monthly CEO letter**, then **P-06 Draft check**.
8. The CFO checks the draft sentence by sentence against the Pack; the CEO edits and signs.
9. A person sends the final letter from Outlook.
10. File the Pack, the prompts used, the draft, the check and the final letter in `Archive\Reports\<ReportID>\Letter`.

Keep MODEL and LIVE apart. Put **MODEL data** on every page of MODEL output and repeat it in the page header when a draft is paginated. Nothing here permits LIVE use before the decisions and the pilot tests are complete.

Decision P10 sets access and retention with Finance, IT and Legal; there is no automatic deletion during the pilot. Decision P11 approves the Pack, its recipients, the account and the small-group rule. While P11 is open, no LIVE Pack is uploaded. A successful export is not a disclosure approval.

---

An independent work product of Gandolfi Insight. It is not a Kinward Freight document and carries no Kinward Freight logo.

All figures in this package are MODEL data for a fictional forwarder (company code USMODEL). They show how the system works, not anyone's results.

CargoWise One is a trademark of WiseTech Global. Microsoft, Access and Excel are trademarks of Microsoft Corporation. Claude is a trademark of Anthropic.
