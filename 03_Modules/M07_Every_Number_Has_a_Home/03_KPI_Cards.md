# Every Number Has a Home: KPI Cards

Beta edition · November 2026

Use a card to settle what a measure includes, which clock it follows and who answers for it. The twelve CEO measures appear on the **CEO Page**; the two yield details appear only on the **Yield** sheet. Read the released report ID before you compare figures.

Three rules apply to every card. A measure is not rated, always with its reason, when its value or its target is missing, when coverage is too low (Arrived by first ETA) or, in LIVE, while a related decision is open: "Not rated (decision Pxx open)." A valid zero is not a missing value. Report and field names are contract aliases that the CargoWise administrator confirms before LIVE use; the control file E07 carries scope, data class and source times, which are not repeated in the business files.

The MODEL results come from the three released MODEL reports, RPT-202608-01, RPT-202609-01 and RPT-202610-01. The targets are MODEL values for practice (decision P07). The questions under "When it turns red" are the same as in Field Guide C2. A released report keeps its sources, definitions and targets; a correction is a new report with a reason.

## KPI01. Departed shipments

**Header**

KPI01 · Departed shipments · Departed house shipments

**The question**

How many valid house shipments left?

**Definition**

Number of valid house shipments whose main-carriage departure (ATD) falls in the month.

**How it is calculated**

Count each valid house once when its main-carriage actual departure date falls in the report month. There is no denominator. A master carrying several houses does not add a shipment, and a second leg does not add a departure.

**What counts and what does not**

Use the agreed company and branch scope and the valid-house rules. A house counts at main-carriage departure, not at booking or delivery. A missing departure date does not prove that a house left; it stays visible as an open milestone for operations. Cancellations follow the approved counting rules; activity is never deleted to tidy the result.

**Clock**

ATD month, by ATDLocalDate in Central Time (America/Chicago), through the last day of the month. CargoVault keeps the shipments file it used with the released report. A later milestone correction changes a released result only through a correction report.

**Source**

E01: CompanyCode, ShipmentID, FinanceJobID, BranchCode, ATDLocalDate, IsCancelled, CancelledAtLocal. E07: CompanyScope, ScopeID, DataClass, SourceAsOfUTC, ReportTimeZone, ExpectedRows, ControlHouseCount.

**Owner and direction**

COO; higher is better against the approved volume plan. Read revenue and margin next to volume before choosing a response.

**Target and status**

MODEL target 155; watch level 140. On plan at or above 155; on watch at or above 140 but below 155; critical below 140. An unknown departure is not a house with zero volume.

**MODEL results**

| Month | Released value | Change vs. prior month | Status |
|---|---|---|---|
| Aug 2026 | 143 | first report | ! Watch |
| Sep 2026 | 147 | +2.8% | ! Watch |
| Oct 2026 | 184 | +25.2% | ✓ On plan |

**When it turns red**

1. Which valid houses departed in the month?
2. Are the main-carriage dates and scope correct?
3. Which branches account for the movement?

**Common misreadings**

- A booking count is not a departure count.
- A master or a second transport leg is not another house.
- Revenue need not move with departures: Finance runs on a different clock.

**Related decisions**

P02, P07, P09, P10, P11, P12.

**Where to look**

CEO Page for the measure; Trend for the released months; Branches for the branch movement; Checks for recording issues.

## KPI02. Revenue

**Header**

KPI02 · Revenue · Recognized revenue

**The question**

How much revenue did Finance recognize?

**Definition**

Revenue recognized in the finance period, in USD, from the approved CargoWise finance report, credit notes included.

**How it is calculated**

Add AmountReport for the approved revenue lines of the finance period (FinancePeriodYM). Credit notes keep their source sign. There is no denominator. CargoVault uses the complete finance file of the period once; a later complete export replaces the earlier one for the next draft and is never added to it.

**What counts and what does not**

Use the approved CargoWise finance report within the agreed scope. The MODEL uses principal (gross) presentation and excludes taxes and disbursements at the source. Valid negative revenue lines stay in. A missing finance file or an unreconciled control total is never filled with invoice totals or departure-month estimates.

**Clock**

Finance period of the approved report, in Central Time (America/Chicago). FinancePeriodYM selects the lines; PostingDateLocal and RecognitionDateLocal support review but add no second filter. The prior month is its released figure.

**Source**

E02: CompanyCode, FinanceLineID, SourceLedgerLineID, AllocationID, FinancePeriodYM, LineClass, AmountReport, ReportCurrency, BranchCode, ReportingCustomerID. E07: FinancePeriodYM, ControlRevenueUSD, ControlBasisRef, SourceAsOfUTC.

**Owner and direction**

CFO; higher is better against the approved revenue plan. Revenue describes recognized business, not cash collected or freight delivered.

**Target and status**

MODEL target $750,000; watch level $625,000. On plan at or above $750,000; on watch at or above $625,000 but below $750,000; critical below $625,000. Finance totals that disagree with the control totals block release (REP-003).

**MODEL results**

| Month | Released value | Change vs. prior month | Status |
|---|---|---|---|
| Aug 2026 | $680,966 | first report | ! Watch |
| Sep 2026 | $645,707 | -5.2% | ! Watch |
| Oct 2026 | $811,774 | +25.7% | ✓ On plan |

**When it turns red**

1. Is this the approved Finance period?
2. Which revenue lines and credit notes are included?
3. Do the source and control totals agree?

**Common misreadings**

- The invoice date is not automatically the recognition period.
- Credit notes are not removed to improve the result.
- Revenue is not a collection measure, and departures are not its denominator.

**Related decisions**

P01, P02, P03, P07, P09, P10, P11.

**Where to look**

CEO Page, Trend and Branches; Checks for the finance controls; the approved CargoWise finance report for source questions.

## KPI03. Gross profit

**Header**

KPI03 · Gross profit · Gross profit

**The question**

What remained after recognized direct costs, accruals included?

**Definition**

Recognized revenue minus recognized direct cost, accruals included, for the same finance period.

**How it is calculated**

Recognized revenue lines minus recognized direct-cost lines for the same finance period and scope, accruals included. There is no denominator. CargoVault keeps the allocations CargoWise supplies and never spreads a master cost across houses with an estimate of its own.

**What counts and what does not**

Include the approved revenue and direct-cost classes with their credit and reversal signs. A loss-making house stays in the result and appears as BX-201, a business exception. A finance line without a house link (DQ-102) calls for a source correction; it is never dropped to show a cleaner margin.

**Clock**

Finance period, not departure month, in Central Time (America/Chicago). Revenue and cost share the period and the scope. A cost recognized later does not rewrite a released report.

**Source**

E02: CompanyCode, FinanceLineID, SourceLedgerLineID, AllocationID, FinanceJobID, ShipmentID, FinancePeriodYM, LineClass, AmountReport, ReportCurrency, BranchCode, OriginCode, DestinationCode. E07: ControlRevenueUSD, ControlDirectCostUSD, ControlGPUSD, ControlBasisRef.

**Owner and direction**

CFO; higher is better against the gross-profit plan. Ask how the result relates to revenue and volume; growth alone explains nothing.

**Target and status**

MODEL target $115,000; watch level $100,000. On plan at or above $115,000; on watch at or above $100,000 but below $115,000; critical below $100,000. A valid negative gross profit is a result, not a missing value.

**MODEL results**

| Month | Released value | Change vs. prior month | Status |
|---|---|---|---|
| Aug 2026 | $105,875 | first report | ! Watch |
| Sep 2026 | $107,793 | +1.8% | ! Watch |
| Oct 2026 | $121,082 | +12.3% | ✓ On plan |

**When it turns red**

1. Are revenue and cost for the same period and scope?
2. Are recognized accruals included?
3. Which branch or lane results account for the movement?

**Common misreadings**

- Gross profit is not operating profit after overhead.
- An accrual is not dropped because the final invoice has not arrived.
- A negative house profit is not, by itself, a data error.

**Related decisions**

P01, P02, P03, P07, P09, P10, P11.

**Where to look**

CEO Page and Trend; Branches and Trade Lanes for the movement; Checks for DQ and BX messages.

## KPI04. Gross margin

**Header**

KPI04 · Gross margin · Gross margin

**The question**

What share of recognized revenue was gross profit?

**Definition**

Gross profit divided by recognized revenue; not rated when revenue is zero or negative.

**How it is calculated**

Released gross profit divided by recognized revenue of the same finance period, calculated in CargoVault. Branch, lane or customer percentages are never averaged. A change in the margin is stated in points; a change in revenue is a percentage.

**What counts and what does not**

The same population as Revenue and Gross profit. When revenue is zero or negative, the margin is not rated. A missing revenue or cost figure never becomes a favorable percentage.

**Clock**

Finance period, in Central Time (America/Chicago). The comparison is with the released prior-month margin. The target is the one kept with the report, even if Finance has since set a new one.

**Source**

The totals behind Gross profit and Revenue (E02), checked against ControlRevenueUSD, ControlDirectCostUSD and ControlGPUSD in E07.

**Owner and direction**

CFO; higher is better against the approved margin plan. Lane and customer detail can locate a question; it cannot confirm why the margin moved.

**Target and status**

MODEL target 16.0%; watch level 14.5%. On plan at or above 16.0%; on watch at or above 14.5% but below 16.0%; critical below 14.5%. Not rated when revenue is zero or less.

**MODEL results**

| Month | Released value | Change vs. prior month | Status |
|---|---|---|---|
| Aug 2026 | 15.5% | first report | ! Watch |
| Sep 2026 | 16.7% | +1.1 pts | ✓ On plan |
| Oct 2026 | 14.9% | -1.8 pts | ! Watch |

**When it turns red**

1. Do GP and revenue match the released report?
2. Which customer and lane margins are below the watch level?
3. What do the underlying revenue and cost records show?

**Common misreadings**

- A margin change is in points, not a growth percentage.
- A simple average of branch margins is not the company margin.
- Thin lane margins do not prove a pricing, carrier-cost or mix cause until an owner confirms it.

**Related decisions**

P01, P02, P03, P07, P09, P10, P11.

**Where to look**

CEO Page and Trend; Trade Lanes and Customers for the underlying question; Definitions for the released target.

## KPI05. Ocean FCL TEU

**Header**

KPI05 · Ocean FCL TEU · Departed FCL TEU

**The question**

How much allocated full-container ocean volume departed?

**Definition**

TEU allocated to valid FCL house shipments that departed in the month, counted once per house.

**How it is calculated**

Add AllocatedFCLTEU once for each valid FCL house that departed in the month. There is no denominator. CargoWise supplies the allocation; CargoVault neither repeats the master container on every house nor derives TEU from a count of shipments.

**What counts and what does not**

Valid houses in scope with Mode SEA and ServiceType FCL; LCL, air and road are out. A missing allocation is a source question, never an assumed container size or a zero.

**Clock**

ATD month, by main-carriage ATDLocalDate in Central Time (America/Chicago), through the last day of the month. Booking month, gate events and invoice month do not replace it.

**Source**

E01: CompanyCode, ShipmentID, BranchCode, Mode, ServiceType, ATDLocalDate, AllocatedFCLTEU, IsCancelled, CancelledAtLocal. E07: ControlHouseCount, ControlFCLTEU, SourceAsOfUTC, ScopeID.

**Owner and direction**

COO; higher is better against the approved FCL volume plan. Discuss the quality of the growth with the CFO, using the profit measures.

**Target and status**

MODEL target 170 TEU; watch level 140 TEU. On plan at or above 170 TEU; on watch at or above 140 TEU but below 170 TEU; critical below 140 TEU. A control disagreement is resolved before release.

**MODEL results**

| Month | Released value | Change vs. prior month | Status |
|---|---|---|---|
| Aug 2026 | 148 | first report | ! Watch |
| Sep 2026 | 159 | +7.4% | ! Watch |
| Oct 2026 | 219 | +37.7% | ✓ On plan |

**When it turns red**

1. Which FCL houses departed?
2. Are TEU allocated once per house?
3. Do volumes agree with the source controls?

**Common misreadings**

- TEU is not the number of houses.
- A master container repeated across its houses overstates volume.
- Company gross profit divided by this volume is not DET01.

**Related decisions**

P02, P07, P09, P10, P11, P12.

**Where to look**

CEO Page and Trend; Branches and Trade Lanes for context; Checks for the source controls; Yield for the closed-job detail.

## KPI06. Air chargeable kg

**Header**

KPI06 · Air chargeable kg · Departed air chargeable weight

**The question**

How much chargeable air weight departed?

**Definition**

Chargeable weight of valid air house shipments that departed in the month, counted once per house.

**How it is calculated**

Add AirChargeableKg once for each valid air house whose main-carriage departure falls in the month. There is no denominator. The chargeable kilograms of the house count; gross physical weight and repeated master air waybill totals do not.

**What counts and what does not**

Mode AIR within scope, with the valid-house and cancellation rules. Ocean and road weight are out. A missing chargeable weight is missing evidence; kilograms are never estimated from revenue or rates.

**Clock**

ATD month, by ATDLocalDate in Central Time (America/Chicago). The weight stays with the departure month even when the revenue is recognized later.

**Source**

E01: CompanyCode, ShipmentID, BranchCode, Mode, ServiceType, ATDLocalDate, AirChargeableKg, IsCancelled, CancelledAtLocal. E07: ControlHouseCount, ControlAirKg, SourceAsOfUTC, ScopeID.

**Owner and direction**

COO; higher is better against the approved air-volume plan. Review the financial result with the CFO on its own clock.

**Target and status**

MODEL target 45,000 kg; watch level 38,000 kg. On plan at or above 45,000 kg; on watch at or above 38,000 kg but below 45,000 kg; critical below 38,000 kg.

**MODEL results**

| Month | Released value | Change vs. prior month | Status |
|---|---|---|---|
| Aug 2026 | 41,156 | first report | ! Watch |
| Sep 2026 | 41,132 | -0.1% | ! Watch |
| Oct 2026 | 58,913 | +43.2% | ✓ On plan |

**When it turns red**

1. Which air houses departed?
2. Is chargeable weight counted once per house?
3. Which branches account for the change?

**Common misreadings**

- Chargeable weight need not equal gross weight.
- A master and its houses are not separate contributions to the same total.
- Gross profit divided by all departed air kilograms is not DET02.

**Related decisions**

P02, P07, P09, P10, P11, P12.

**Where to look**

CEO Page and Trend; Branches and Trade Lanes for the movement; Checks for the controls; Yield for DET02.

## KPI07. Arrived by first ETA

**Header**

KPI07 · Arrived by first ETA · Arrival by first observed ETA

**The question**

What share of measurable houses due in the month arrived no later than one day after their first ETA?

**Definition**

Share of measurable house shipments due in the month that arrived no later than one day after their first ETA; a due house without an arrival counts as late.

**How it is calculated**

Numerator: measurable houses due in the month that arrived no later than one day after their first ETA. Denominator: all measurable houses due in the month. A due house without an arrival counts as late. Coverage is measurable due houses divided by all due houses; CargoVault releases it with the rate.

**What counts and what does not**

The first ETA is the ETA in the first accepted shipments file that holds the house, by the file's as-of time, not by the import time and never the latest estimate. A house is measurable if its first ETA was recorded on or before its departure day; a house that has not yet departed is measurable. Houses cancelled before the first ETA date are excluded. Late-recorded first ETAs stay out of the denominator and show up in the coverage and as DQ-103.

**Clock**

Month of the first ETA, up to the cutoff, in Central Time (America/Chicago). This is a group of houses due, not the month's departures. A later ETA revision does not reset the reference, and a late import does not change it.

**Source**

E01 history: CompanyCode, ShipmentID, ATDLocalDate, CurrentETALocalDate, ATALocalDate, IsCancelled, CancelledAtLocal. E07: SourceAsOfUTC, ReportAsOfLocalDate, ReportTimeZone. ConfirmedPromiseLocalDate is not used for this measure.

**Owner and direction**

COO; higher is better. Operations explains the milestones; the controller checks the coverage. The first recorded ETA is not automatically the customer's promise.

**Target and status**

MODEL target 85.0%; watch level 75.0%. On plan at or above 85.0%; on watch at or above 75.0% but below 85.0%; critical below 75.0%. Rated only when coverage is at least 80%; below that, the result is not rated and the reason gives the coverage. The coverage is always shown with the result.

**MODEL results**

| Month | Released value | Change vs. prior month | Coverage | Status |
|---|---|---|---|---|
| Aug 2026 | 88.2% | first report | 33.1% | – Not rated (coverage 33.1%, minimum 80%) |
| Sep 2026 | 70.9% | -17.4 pts | 89.4% | ✕ Critical |
| Oct 2026 | 69.4% | -1.5 pts | 86.0% | ✕ Critical |

In October, 147 of 171 houses due were measurable, a coverage of 86.0%, and 102 of the 147 arrived by their first ETA. Read the result and the coverage together.

**When it turns red**

1. Which houses were due and measurable?
2. Is coverage at least 80%?
3. Which due houses arrived after first ETA plus one day or have no arrival?

**Common misreadings**

- A high rate on low coverage is not on plan.
- A later current ETA does not replace the first reference.
- A missing arrival may be an unrecorded milestone; it does not prove a carrier delay.

**Related decisions**

P02, P04, P07, P09, P10, P11, P12.

**Where to look**

CEO Page and Trend; Arrivals for houses due, measurable houses and coverage; Checks for DQ-103 and DQ-105.

## KPI08. Open receivables

**Header**

KPI08 · Open receivables · Net open trade receivables

**The question**

What net trade amount remained unpaid?

**Definition**

Signed open trade receivables in USD at cutoff, after payments, credit notes and unapplied receipts.

**How it is calculated**

Add the signed OpenAmountReport of the approved open trade items at the cutoff. Payments, credit notes and unapplied receipts keep their source treatment. There is no denominator. The open-item report is used as it stands; balances are never rebuilt from an invoice list and a paid flag.

**What counts and what does not**

The trade classes approved under P05, within scope; positive and negative items both count. Excluded classes stay out at the source. A missing month-end file is not a zero balance. Credits are never removed to make the balance look like the positive-only base of the overdue share.

**Clock**

Balance at the last day of the month, in Central Time (America/Chicago). E03 arrives at 12:30 a.m. on the first day after month end and represents that cutoff.

**Source**

E03: CompanyCode, ARItemID, DocumentType, CustomerCode, BranchCode, OpenAmountReport, ReportCurrency, FXBasis, FXRateDateLocal. E07: ReportAsOfLocalDate, ControlPositiveARUSD, ControlNegativeARUSD, ControlBasisRef.

**Owner and direction**

CFO; lower is better at comparable business. A larger balance next to more business is a question, not proof that collections got worse.

**Target and status**

No MODEL target or watch level is set, so the measure is not rated (no target set), and the valid balance is still shown. No limit is invented from the prior month, and the thresholds of Receivables 30+ days late do not apply to this dollar amount.

**MODEL results**

| Month | Released value | Change vs. prior month | Status |
|---|---|---|---|
| Aug 2026 | $1,120,390 | first report | – Not rated (no target set) |
| Sep 2026 | $966,855 | -13.7% | – Not rated (no target set) |
| Oct 2026 | $1,153,850 | +19.3% | – Not rated (no target set) |

**When it turns red**

1. Is the balance at the right cutoff?
2. Are payments, credit notes and unapplied receipts reflected?
3. Which customer balances need attention?

**Common misreadings**

- Net open receivables is not the positive-only base of the overdue share.
- An open amount can be not yet due.
- A missing target is not a missing balance, and it does not mean on plan.

**Related decisions**

P02, P03, P05, P07, P09, P10, P11.

**Where to look**

CEO Page and Trend; Receivables for signed balances and aging; Customers for the reporting-customer view.

## KPI09. Receivables 30+ days late

**Header**

KPI09 · Receivables 30+ days late · Share of receivables more than 30 days past due

**The question**

What share of positive open receivables was more than 30 days overdue?

**Definition**

Positive open receivables more than 30 days past due divided by all positive open receivables at cutoff.

**How it is calculated**

Numerator: positive OpenAmountReport on items more than 30 days past their DueDateLocal at the cutoff. Denominator: all positive open trade items at the same cutoff. An item exactly 30 days late is outside the numerator. Credits and unapplied receipts do not reduce the denominator.

**What counts and what does not**

The approved E03 trade population and positive remaining amounts. Negative items count in Open receivables, not in this share. A missing due date cannot be assumed current. An empty denominator never yields a favorable share.

**Clock**

Cutoff, in Central Time (America/Chicago). Age is measured against month end, not against the import date or the date of the letter. A payment received next month does not change the released result.

**Source**

E03: CompanyCode, ARItemID, CustomerCode, BranchCode, DueDateLocal, OpenAmountReport, ReportCurrency. E07: ReportAsOfLocalDate, ControlPositiveARUSD, ControlBasisRef. CargoVault releases numerator, denominator and share.

**Owner and direction**

CFO; lower is better. The receivables team follows up with the permitted customer detail and checks the items in CargoWise.

**Target and status**

MODEL target 8.0%; watch level 12.0%. On plan at or below 8.0%; on watch above 8.0% up to and including 12.0%; critical above 12.0%.

**MODEL results**

| Month | Released value | Change vs. prior month | Status |
|---|---|---|---|
| Aug 2026 | 5.1% | first report | ✓ On plan |
| Sep 2026 | 5.6% | +0.5 pts | ✓ On plan |
| Oct 2026 | 6.6% | +1.0 pts | ✓ On plan |

In October, $77,242 of $1,170,471 in positive open receivables were more than 30 days past due.

**When it turns red**

1. Which positive open items are more than 30 days past due?
2. Is the denominator all positive open items?
3. Are the due dates correct?

**Common misreadings**

- An item exactly 30 days overdue does not count.
- The denominator is not net receivables after credits.
- The company share can be on plan while one customer still needs a collections call.

**Related decisions**

P02, P03, P05, P07, P09, P10, P11.

**Where to look**

CEO Page and Trend; Receivables for the aging; Customers for concentrations; Definitions for the strict overdue rule.

## KPI10. Top-10 customer share

**Header**

KPI10 · Top-10 customer share · Top-10 customer share of revenue

**The question**

How concentrated was revenue among reporting customers?

**Definition**

Revenue of the ten largest reporting customers divided by the revenue of all reporting customers with positive revenue in the finance period.

**How it is calculated**

Add recognized revenue by ReportingCustomerID for the finance period and keep the reporting customers with positive totals. Numerator: revenue of the ten largest. Denominator: revenue of all reporting customers with positive totals. CargoVault computes the share before the Claude Pack merges small customers into OTHER.

**What counts and what does not**

Reporting customers, not billing codes that belong to the same relationship. Credit notes count before the positive totals are selected. Zero and negative totals are out of the denominator. A missing mapping is resolved; no new group is invented.

**Clock**

Finance period, with the E02 lines and the E06 customer mapping selected for the report, in Central Time (America/Chicago). The change is computed from the released values, never from rounded displays.

**Source**

E02: CompanyCode, CustomerCode, ReportingCustomerID, FinancePeriodYM, LineClass, AmountReport, ReportCurrency. E06: CompanyCode, CustomerCode, ReportingCustomerID, IsApproved, MasterAsOfLocalDate.

**Owner and direction**

CFO; lower is better against the MODEL concentration plan. A lower share means broader revenue; it does not mean credit or commercial risk has gone.

**Target and status**

MODEL target 65.0%; watch level 75.0%. On plan at or below 65.0%; on watch above 65.0% up to and including 75.0%; critical above 75.0%.

**MODEL results**

| Month | Released value | Change vs. prior month | Status |
|---|---|---|---|
| Aug 2026 | 69.6% | first report | ! Watch |
| Sep 2026 | 69.9% | +0.3 pts | ! Watch |
| Oct 2026 | 64.3% | -5.5 pts | ✓ On plan |

**When it turns red**

1. Are reporting-customer codes assigned correctly?
2. Which customers make up the top ten?
3. Does the comparison use the same positive-revenue basis?

**Common misreadings**

- Ten billing codes are not necessarily ten reporting customers.
- OTHER in the Claude Pack is a disclosure group, not a customer.
- Re-ranking the merged Pack rows cannot reproduce the released share.

**Related decisions**

P01, P02, P03, P07, P09, P10, P11.

**Where to look**

CEO Page and Trend; Customers and Definitions; the customer mapping in CargoWise when the grouping is questioned.

## KPI11. Unbilled revenue

**Header**

KPI11 · Unbilled revenue · Recognized unbilled revenue

**The question**

How much recognized revenue had not been invoiced?

**Definition**

Revenue already recognized but not yet invoiced at cutoff, from the approved unbilled report.

**How it is calculated**

Add BalanceReport of the approved recognized-unbilled class at the cutoff. There is no denominator. The separate unbilled report is used as Finance approves it; the balance is never made by subtracting invoices from a revenue total or by adding estimated work.

**What counts and what does not**

Recognized revenue not yet invoiced, within scope and the approved BalanceClass. Other work in progress and cost accruals are out. A large balance is a billing question; it does not mean every item can be invoiced today.

**Clock**

Balance at the last day of the month, in Central Time (America/Chicago). E05 arrives at 12:30 a.m. on the first day after month end and states its BalanceAsOfLocalDate.

**Source**

E05: CompanyCode, UnbilledItemID, FinanceJobID, ShipmentID, BranchCode, CustomerCode, BalanceClass, BalanceAsOfLocalDate, BalanceReport, ReportCurrency. E07: ReportAsOfLocalDate, ControlUnbilledUSD, ControlBasisRef.

**Owner and direction**

CFO; lower is better at comparable business. Finance and the branch agree the next billing step from the records.

**Target and status**

MODEL target $90,000; watch level $140,000. On plan at or below $90,000; on watch above $90,000 up to and including $140,000; critical above $140,000.

**MODEL results**

| Month | Released value | Change vs. prior month | Status |
|---|---|---|---|
| Aug 2026 | $47,844 | first report | ✓ On plan |
| Sep 2026 | $109,551 | +129.0% | ! Watch |
| Oct 2026 | $132,103 | +20.6% | ! Watch |

**When it turns red**

1. Is this recognized unbilled revenue at cutoff?
2. Which branches and items hold the balance?
3. Which of those items have not yet been invoiced?

**Common misreadings**

- Unbilled revenue is not all work in progress.
- Cost accruals are not added to a revenue balance.
- A request to invoice is a proposed action, not proof of a failure.

**Related decisions**

P01, P02, P03, P06, P07, P09, P10, P11.

**Where to look**

CEO Page and Trend; Receivables and Branches for the balance; the approved CargoWise unbilled report for the items.

## KPI12. Jobs closed late

**Header**

KPI12 · Jobs closed late · Late financial job close rate

**The question**

What share of jobs missed the financial close deadline?

**Definition**

Share of finance jobs whose close deadline (operations complete plus 10 calendar days) fell in the month and that were not closed by that deadline.

**How it is calculated**

For each eligible finance job, the MODEL deadline is OpsCompletedDateLocal plus 10 calendar days. Denominator: jobs whose deadline falls in the report month, up to the cutoff. Numerator: those closed after the deadline or not closed by it. A close on the deadline day is on time.

**What counts and what does not**

Each FinanceJobID once, within scope, with the agreed valid-job and cancellation rules. A missing operations-complete date is investigated, never read as not due. A job closed late stays late in its deadline group.

**Clock**

Deadline month, up to the cutoff, in Central Time (America/Chicago). Calendar days, weekends included. E04 reports operational completion and financial close as of month end.

**Source**

E04: CompanyCode, FinanceJobID, BranchCode, IsOperationallyComplete, OpsCompletedDateLocal, IsFinanciallyClosed, FinancialClosedDateLocal, IsCancelled, CancelledAtLocal. E07: ReportAsOfLocalDate, SourceAsOfUTC, ExpectedRows.

**Owner and direction**

Controller; lower is better. Finance and operations help establish the dates. The measure describes a process, not a person.

**Target and status**

MODEL target 8.0%; watch level 12.0%. On plan at or below 8.0%; on watch above 8.0% up to and including 12.0%; critical above 12.0%.

**MODEL results**

| Month | Released value | Change vs. prior month | Status |
|---|---|---|---|
| Aug 2026 | 12.7% | first report | ✕ Critical |
| Sep 2026 | 20.3% | +7.7 pts | ✕ Critical |
| Oct 2026 | 25.4% | +5.1 pts | ✕ Critical |

In October, 44 of 173 jobs due closed late.

**When it turns red**

1. Which jobs had deadlines in the month?
2. Are operations-complete dates correct?
3. Which jobs were not closed by those deadlines?

**Common misreadings**

- Ten calendar days are not ten working days.
- A close on the deadline day is on time.
- A branch pattern shows where to look; it does not prove who caused a delay.

**Related decisions**

P02, P07, P08, P09, P10, P11.

**Where to look**

CEO Page and Trend; Job Close for the deadline group; Checks; CargoWise for the actual dates.

## DET01. GP per FCL TEU, closed jobs

**Header**

DET01 · GP per FCL TEU, closed jobs · Gross profit per FCL TEU, closed finance jobs

**The question**

What gross profit per TEU did the FCL houses of a departure month earn, counting only houses whose finance job is closed?

**Definition**

Gross profit of FCL houses that departed in a month and whose finance job is closed, divided by their TEU. The volume coverage is shown next to it.

**How it is calculated**

Numerator: the gross profit of the FCL houses of the departure month whose finance job is closed at the cutoff, summed over every finance period up to the report month, from the latest accepted finance file of each period. Denominator: the AllocatedFCLTEU of the same houses. Coverage: their volume divided by the volume of all FCL houses of the month. The same houses sit on both sides of the division.

**What counts and what does not**

Valid houses with Mode SEA and ServiceType FCL that departed in the month, and of those only the ones whose finance job is closed at the cutoff (E04, IsFinanciallyClosed). Open jobs stay out of numerator and denominator but remain in the coverage base. A missing link, close status or volume leaves a gap; it is never treated as zero profit or zero volume.

**Clock**

Departure month, with job status and finance periods taken at the report cutoff, in Central Time (America/Chicago). Each report shows every departure month from the pilot start up to its own month. A young month has low coverage and can read high or low by chance; it matures over the following reports.

**Source**

E01: ShipmentID, FinanceJobID, ATDLocalDate, Mode, ServiceType, AllocatedFCLTEU, IsCancelled. E02: ShipmentID, FinancePeriodYM, LineClass, AmountReport. E04: FinanceJobID, IsFinanciallyClosed, FinancialClosedDateLocal.

**Owner and direction**

CFO, with the COO checking volume; higher is better on a comparable basis. Read the coverage before comparing months, branches or lanes.

**Target and status**

No MODEL target or watch level is set, so the measure is not rated (no target set) and is always shown with its coverage. It is a detail on the Yield sheet, not a thirteenth CEO measure. The 80% rule of Arrived by first ETA does not apply; instead, the Yield sheet marks a month below 80% volume coverage as "early."

**MODEL results**

As shown in RPT-202610-01:

| Departure month | GP per FCL TEU | Volume coverage | Closed houses | Status |
|---|---|---|---|---|
| Aug 2026 | $445 | 100.0% (148 of 148 TEU) | 73 of 73 | – Not rated (no target set) |
| Sep 2026 | $343 | 89.3% (142 of 159 TEU) | 68 of 76 | – Not rated (no target set) |
| Oct 2026 | $235 | 2.3% (5 of 219 TEU), early | 2 of 99 | – Not rated (no target set) |

The August departures matured across the three reports: $334 on 4.1% coverage in RPT-202608-01, $433 on 76.4% in RPT-202609-01 and $445 on 100.0% in RPT-202610-01. Compare months only once their coverage is comparable.

**When it drops**

1. Is the volume coverage high enough to compare?
2. Which lanes and branches carry the closed houses?
3. Did a credit note or a late cost reach a closed house in a later finance period?

**Common misreadings**

- Company gross profit divided by all FCL volume mixes populations; that is not DET01.
- Closed jobs are a selection of the month; the coverage says how large.
- A closed job can still receive a correction in a later finance period.

**Related decisions**

P01, P02, P03, P09, P10, P12.

**Where to look**

Yield only; Definitions for the basis; Checks for finance lines without a house link (DQ-102).

## DET02. GP per air chargeable kg, closed jobs

**Header**

DET02 · GP per air chargeable kg, closed jobs · Gross profit per air chargeable kg, closed finance jobs

**The question**

What gross profit per chargeable kg did the air houses of a departure month earn, counting only houses whose finance job is closed?

**Definition**

Gross profit of air houses that departed in a month and whose finance job is closed, divided by their chargeable kg. The volume coverage is shown next to it.

**How it is calculated**

Numerator: the gross profit of the air houses of the departure month whose finance job is closed at the cutoff, summed over every finance period up to the report month, from the latest accepted finance file of each period. Denominator: the AirChargeableKg of the same houses. Coverage: their volume divided by the volume of all air houses of the month. The same houses sit on both sides of the division.

**What counts and what does not**

Valid houses with Mode AIR that departed in the month, and of those only the ones whose finance job is closed at the cutoff (E04, IsFinanciallyClosed). Open jobs stay out of numerator and denominator but remain in the coverage base. A missing link, close status or volume leaves a gap; it is never treated as zero profit or zero volume.

**Clock**

Departure month, with job status and finance periods taken at the report cutoff, in Central Time (America/Chicago). Each report shows every departure month from the pilot start up to its own month. A young month has low coverage and can read high or low by chance; it matures over the following reports.

**Source**

E01: ShipmentID, FinanceJobID, ATDLocalDate, Mode, ServiceType, AirChargeableKg, IsCancelled. E02: ShipmentID, FinancePeriodYM, LineClass, AmountReport. E04: FinanceJobID, IsFinanciallyClosed, FinancialClosedDateLocal.

**Owner and direction**

CFO, with the COO checking volume; higher is better on a comparable basis. Read the coverage before comparing months, branches or lanes.

**Target and status**

No MODEL target or watch level is set, so the measure is not rated (no target set) and is always shown with its coverage. It is a detail on the Yield sheet, not a thirteenth CEO measure. The 80% rule of Arrived by first ETA does not apply; instead, the Yield sheet marks a month below 80% volume coverage as "early."

**MODEL results**

As shown in RPT-202610-01:

| Departure month | GP per air chargeable kg | Volume coverage | Closed houses | Status |
|---|---|---|---|---|
| Aug 2026 | $0.79 | 100.0% (41,156 of 41,156 kg) | 45 of 45 | – Not rated (no target set) |
| Sep 2026 | $0.79 | 100.0% (41,132 of 41,132 kg) | 48 of 48 | – Not rated (no target set) |
| Oct 2026 | $0.86 | 63.0% (37,087 of 58,913 kg), early | 40 of 59 | – Not rated (no target set) |

The August departures matured across the three reports: $0.78 on 85.7% coverage in RPT-202608-01, $0.79 on 100.0% in RPT-202609-01 and $0.79 on 100.0% in RPT-202610-01. Compare months only once their coverage is comparable.

**When it drops**

1. Is the volume coverage high enough to compare?
2. Which lanes and branches carry the closed houses?
3. Did a credit note or a late cost reach a closed house in a later finance period?

**Common misreadings**

- Company gross profit divided by all air volume mixes populations; that is not DET02.
- Closed jobs are a selection of the month; the coverage says how large.
- A closed job can still receive a correction in a later finance period.

**Related decisions**

P01, P02, P03, P09, P10, P12.

**Where to look**

Yield only; Definitions for the basis; Checks for finance lines without a house link (DQ-102).

---

An independent work product of Gandolfi Insight. It is not a Kinward Freight document and carries no Kinward Freight logo.

All figures in this package are MODEL data for a fictional forwarder (company code USMODEL). They show how the system works, not anyone's results.

CargoWise One is a trademark of WiseTech Global. Microsoft, Access and Excel are trademarks of Microsoft Corporation. Claude is a trademark of Anthropic.
