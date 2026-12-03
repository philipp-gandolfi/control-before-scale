# Example Letter: October 2026, MODEL

Beta edition · November 2026

This is the draft that P-01 Monthly CEO letter produced from the released October MODEL Pack, with the three decision questions in Appendix A, followed by the P-06 Draft check in Appendix B. It is a draft for the CFO's check. It has not been signed.

---

## October volume jumps as margin thins; arrivals and job closing stay critical

**MODEL data · RPT-202610-01 · October 2026**

### The month in three sentences

Business grew fast in October: departed shipments rose 25.2% to 184, and revenue rose 25.7% to $811,774. Gross profit grew more slowly, rising 12.3% to $121,082, so gross margin fell 1.8 points to 14.9% and is on watch. Arrived by first ETA, at 69.4%, and Jobs closed late, at 25.4%, are critical.

### What moved

Volume led the month. Ocean FCL TEU rose 37.7% to 219, and air chargeable kg rose 43.2% to 58,913. Revenue grew faster than gross profit. The thinnest margins were on ocean lanes out of Asia: Asia - US West Coast at 10.7% and Asia - US Gulf at 11.7%. One possible reading is that the growth came with lower-margin freight. Finance has not confirmed it.

Arrivals stayed critical, as in September. Of 147 measurable houses due, 102 arrived by their first ETA, on coverage of 86.0%. In the Asia - US Gulf ocean lane, 4 of 27 did. Another 24 houses could not be measured because their first ETA was recorded after departure (DQ-103).

Closing slipped. Jobs closed late rose 5.1 points to 25.4%: 44 of 173 jobs due missed their deadline. Atlanta closed 22 of its 26 due jobs late, Los Angeles 14 of 41, Houston 8 of 68 and Chicago 0 of 38.

Unbilled revenue rose 20.6% to $132,103 and is on watch; Los Angeles holds $76,630 of it. Open receivables stood at $1,153,850, up 19.3%, and are not rated because no target is set. Receivables 30+ days late were 6.6%, on plan.

### What needs a decision

- **COO:** Do we review the Asia - US Gulf ocean lane with its carriers this month, before we change any arrival promise? On that lane, 4 of 27 measurable houses arrived by their first ETA.
- **CFO, with the controller:** Do we give Atlanta closing support in November, so that no due job waits past its deadline? Atlanta closed 22 of its 26 due jobs late.
- **CFO:** Do we require Los Angeles to invoice within three working days of recognizing revenue? Los Angeles holds $76,630 in unbilled revenue. The deadline is a proposal, not yet a rule.

### Open questions

No cause is confirmed. Before anyone acts on the margin reading above, Finance would check lane pricing and carrier cost. The arrival result rests on 86.0% coverage. Atlanta's late closes describe a process, not people. In the customer view, 21 customers with fewer than 5 houses are merged into OTHER and cannot be read on their own.

### Numbers used in this letter

| Where | Number as written | Meaning | Pack file | Row key | Field |
|---|---|---|---|---|---|
| Label line | RPT-202610-01 | Report ID | `00_Pack_Manifest.csv` | Item=ReportID | Value |
| Label line | October 2026 | Report month | `00_Pack_Manifest.csv` | Item=PeriodYM | Value |
| Three sentences | 25.2% | Change in departed shipments | `01_KPI_Summary.csv` | KPI01 | DisplayChange |
| Three sentences | 184 | Departed shipments | `01_KPI_Summary.csv` | KPI01 | DisplayValue |
| Three sentences | 25.7% | Change in revenue | `01_KPI_Summary.csv` | KPI02 | DisplayChange |
| Three sentences | $811,774 | Revenue | `01_KPI_Summary.csv` | KPI02 | DisplayValue |
| Three sentences | 12.3% | Change in gross profit | `01_KPI_Summary.csv` | KPI03 | DisplayChange |
| Three sentences | $121,082 | Gross profit | `01_KPI_Summary.csv` | KPI03 | DisplayValue |
| Three sentences | 1.8 points | Change in gross margin | `01_KPI_Summary.csv` | KPI04 | DisplayChange |
| Three sentences | 14.9% | Gross margin | `01_KPI_Summary.csv` | KPI04 | DisplayValue |
| Three sentences | 69.4% | Arrived by first ETA | `01_KPI_Summary.csv` | KPI07 | DisplayValue |
| Three sentences | 25.4% | Jobs closed late | `01_KPI_Summary.csv` | KPI12 | DisplayValue |
| What moved | 37.7% | Change in ocean FCL TEU | `01_KPI_Summary.csv` | KPI05 | DisplayChange |
| What moved | 219 | Ocean FCL TEU | `01_KPI_Summary.csv` | KPI05 | DisplayValue |
| What moved | 43.2% | Change in air chargeable kg | `01_KPI_Summary.csv` | KPI06 | DisplayChange |
| What moved | 58,913 | Air chargeable kg | `01_KPI_Summary.csv` | KPI06 | DisplayValue |
| What moved | 10.7% | Gross margin of the lane | `04_Trade_Lane_Summary.csv` | Asia - US West Coast, ocean | DisplayGrossMarginPct |
| What moved | 11.7% | Gross margin of the lane | `04_Trade_Lane_Summary.csv` | Asia - US Gulf, ocean | DisplayGrossMarginPct |
| What moved | 147 | Measurable houses due | `01_KPI_Summary.csv` | KPI07 | DisplayDenominator |
| What moved | 102 | Measurable houses arrived by first ETA | `01_KPI_Summary.csv` | KPI07 | DisplayNumerator |
| What moved | 86.0% | Coverage of Arrived by first ETA | `01_KPI_Summary.csv` | KPI07 | DisplayCoverage |
| What moved | 4 | Lane arrivals by first ETA | `04_Trade_Lane_Summary.csv` | Asia - US Gulf, ocean | ArrivalsOnTime |
| What moved | 27 | Lane arrivals measured | `04_Trade_Lane_Summary.csv` | Asia - US Gulf, ocean | ArrivalsMeasured |
| What moved | 24 | Houses not measurable | `07_Quality_Summary.csv` | DQ-103 | Count |
| What moved | 5.1 points | Change in jobs closed late | `01_KPI_Summary.csv` | KPI12 | DisplayChange |
| What moved | 25.4% | Jobs closed late | `01_KPI_Summary.csv` | KPI12 | DisplayValue |
| What moved | 44 | Jobs closed late, count | `01_KPI_Summary.csv` | KPI12 | DisplayNumerator |
| What moved | 173 | Jobs due | `01_KPI_Summary.csv` | KPI12 | DisplayDenominator |
| What moved | 22 | Atlanta jobs closed late | `03_Branch_Summary.csv` | ATL | JobsClosedLate |
| What moved | 26 | Atlanta jobs due | `03_Branch_Summary.csv` | ATL | JobsDue |
| What moved | 14 | Los Angeles jobs closed late | `03_Branch_Summary.csv` | LAX | JobsClosedLate |
| What moved | 41 | Los Angeles jobs due | `03_Branch_Summary.csv` | LAX | JobsDue |
| What moved | 8 | Houston jobs closed late | `03_Branch_Summary.csv` | HOU | JobsClosedLate |
| What moved | 68 | Houston jobs due | `03_Branch_Summary.csv` | HOU | JobsDue |
| What moved | 0 | Chicago jobs closed late | `03_Branch_Summary.csv` | CHI | JobsClosedLate |
| What moved | 38 | Chicago jobs due | `03_Branch_Summary.csv` | CHI | JobsDue |
| What moved | 20.6% | Change in unbilled revenue | `01_KPI_Summary.csv` | KPI11 | DisplayChange |
| What moved | $132,103 | Unbilled revenue | `01_KPI_Summary.csv` | KPI11 | DisplayValue |
| What moved | $76,630 | Los Angeles unbilled revenue | `03_Branch_Summary.csv` | LAX | DisplayUnbilledRevenue |
| What moved | $1,153,850 | Open receivables | `01_KPI_Summary.csv` | KPI08 | DisplayValue |
| What moved | 19.3% | Change in open receivables | `01_KPI_Summary.csv` | KPI08 | DisplayChange |
| What moved | 6.6% | Receivables 30+ days late | `01_KPI_Summary.csv` | KPI09 | DisplayValue |
| Decision 1 | 4 | Lane arrivals by first ETA | `04_Trade_Lane_Summary.csv` | Asia - US Gulf, ocean | ArrivalsOnTime |
| Decision 1 | 27 | Lane arrivals measured | `04_Trade_Lane_Summary.csv` | Asia - US Gulf, ocean | ArrivalsMeasured |
| Decision 2 | 22 | Atlanta jobs closed late | `03_Branch_Summary.csv` | ATL | JobsClosedLate |
| Decision 2 | 26 | Atlanta jobs due | `03_Branch_Summary.csv` | ATL | JobsDue |
| Decision 3 | three | Proposed billing deadline, working days | Prompt (decision question 3) | Appendix A |  |
| Decision 3 | $76,630 | Los Angeles unbilled revenue | `03_Branch_Summary.csv` | LAX | DisplayUnbilledRevenue |
| Open questions | 86.0% | Coverage of Arrived by first ETA | `01_KPI_Summary.csv` | KPI07 | DisplayCoverage |
| Open questions | 21 | Customers merged into OTHER | `00_Pack_Manifest.csv` | Item=Suppression | Value |
| Open questions | 5 | Minimum houses per customer row | `00_Pack_Manifest.csv` | Item=Suppression | Value |

A change in a sentence shows its sign as a word ("rose", "fell", "up"); the digits are those of DisplayChange. "Points" stands for "pts". Status words come from the Status column of `01_KPI_Summary.csv`.

---

## Appendix A: Decision questions supplied with P-01

**MODEL data · RPT-202610-01**

The CEO's office pasted these questions into the prompt, word for word:

1. **COO:** Do we review the Asia - US Gulf ocean lane with its carriers this month, before we change any arrival promise?
2. **CFO, with the controller:** Do we give Atlanta closing support in November, so that no due job waits past its deadline?
3. **CFO:** Do we require Los Angeles to invoice within three working days of recognizing revenue?

---

## Appendix B: P-06 Draft check

**MODEL data · RPT-202610-01**

Manifest and completeness: report RPT-202610-01, MODEL, period 202610, cutoff 2026-10-31, released by the CFO role; nine files present; data rows match the manifest; one suppression note, for the customer view.

| Every number in the draft | Pack source (file and row) or NOT IN PACK | Period and unit correct: Yes/No | Points or percent correct: Yes/No | Reading labeled as a reading: Yes/No |
|---|---|---|---|---|
| October 2026 (Label line) | `00_Pack_Manifest.csv`, Item=PeriodYM, Value | Yes | Yes | Yes |
| 25.2% (Three sentences) | `01_KPI_Summary.csv`, KPI01, DisplayChange | Yes | Yes | Yes |
| 184 (Three sentences) | `01_KPI_Summary.csv`, KPI01, DisplayValue | Yes | Yes | Yes |
| 25.7% (Three sentences) | `01_KPI_Summary.csv`, KPI02, DisplayChange | Yes | Yes | Yes |
| $811,774 (Three sentences) | `01_KPI_Summary.csv`, KPI02, DisplayValue | Yes | Yes | Yes |
| 12.3% (Three sentences) | `01_KPI_Summary.csv`, KPI03, DisplayChange | Yes | Yes | Yes |
| $121,082 (Three sentences) | `01_KPI_Summary.csv`, KPI03, DisplayValue | Yes | Yes | Yes |
| 1.8 points (Three sentences) | `01_KPI_Summary.csv`, KPI04, DisplayChange | Yes | Yes | Yes |
| 14.9% (Three sentences) | `01_KPI_Summary.csv`, KPI04, DisplayValue | Yes | Yes | Yes |
| 69.4% (Three sentences) | `01_KPI_Summary.csv`, KPI07, DisplayValue | Yes | Yes | Yes |
| 25.4% (Three sentences; What moved) | `01_KPI_Summary.csv`, KPI12, DisplayValue | Yes | Yes | Yes |
| 37.7% (What moved) | `01_KPI_Summary.csv`, KPI05, DisplayChange | Yes | Yes | Yes |
| 219 (What moved) | `01_KPI_Summary.csv`, KPI05, DisplayValue | Yes | Yes | Yes |
| 43.2% (What moved) | `01_KPI_Summary.csv`, KPI06, DisplayChange | Yes | Yes | Yes |
| 58,913 (What moved) | `01_KPI_Summary.csv`, KPI06, DisplayValue | Yes | Yes | Yes |
| 10.7% (What moved) | `04_Trade_Lane_Summary.csv`, Asia - US West Coast, ocean, DisplayGrossMarginPct | Yes | Yes | Yes |
| 11.7% (What moved) | `04_Trade_Lane_Summary.csv`, Asia - US Gulf, ocean, DisplayGrossMarginPct | Yes | Yes | Yes |
| 147 (What moved) | `01_KPI_Summary.csv`, KPI07, DisplayDenominator | Yes | Yes | Yes |
| 102 (What moved) | `01_KPI_Summary.csv`, KPI07, DisplayNumerator | Yes | Yes | Yes |
| 86.0% (What moved; Open questions) | `01_KPI_Summary.csv`, KPI07, DisplayCoverage | Yes | Yes | Yes |
| 4 (What moved; Decision 1) | `04_Trade_Lane_Summary.csv`, Asia - US Gulf, ocean, ArrivalsOnTime | Yes | Yes | Yes |
| 27 (What moved; Decision 1) | `04_Trade_Lane_Summary.csv`, Asia - US Gulf, ocean, ArrivalsMeasured | Yes | Yes | Yes |
| 24 (What moved) | `07_Quality_Summary.csv`, DQ-103, Count | Yes | Yes | Yes |
| 5.1 points (What moved) | `01_KPI_Summary.csv`, KPI12, DisplayChange | Yes | Yes | Yes |
| 44 (What moved) | `01_KPI_Summary.csv`, KPI12, DisplayNumerator | Yes | Yes | Yes |
| 173 (What moved) | `01_KPI_Summary.csv`, KPI12, DisplayDenominator | Yes | Yes | Yes |
| 22 (What moved; Decision 2) | `03_Branch_Summary.csv`, ATL, JobsClosedLate | Yes | Yes | Yes |
| 26 (What moved; Decision 2) | `03_Branch_Summary.csv`, ATL, JobsDue | Yes | Yes | Yes |
| 14 (What moved) | `03_Branch_Summary.csv`, LAX, JobsClosedLate | Yes | Yes | Yes |
| 41 (What moved) | `03_Branch_Summary.csv`, LAX, JobsDue | Yes | Yes | Yes |
| 8 (What moved) | `03_Branch_Summary.csv`, HOU, JobsClosedLate | Yes | Yes | Yes |
| 68 (What moved) | `03_Branch_Summary.csv`, HOU, JobsDue | Yes | Yes | Yes |
| 0 (What moved) | `03_Branch_Summary.csv`, CHI, JobsClosedLate | Yes | Yes | Yes |
| 38 (What moved) | `03_Branch_Summary.csv`, CHI, JobsDue | Yes | Yes | Yes |
| 20.6% (What moved) | `01_KPI_Summary.csv`, KPI11, DisplayChange | Yes | Yes | Yes |
| $132,103 (What moved) | `01_KPI_Summary.csv`, KPI11, DisplayValue | Yes | Yes | Yes |
| $76,630 (What moved; Decision 3) | `03_Branch_Summary.csv`, LAX, DisplayUnbilledRevenue | Yes | Yes | Yes |
| $1,153,850 (What moved) | `01_KPI_Summary.csv`, KPI08, DisplayValue | Yes | Yes | Yes |
| 19.3% (What moved) | `01_KPI_Summary.csv`, KPI08, DisplayChange | Yes | Yes | Yes |
| 6.6% (What moved) | `01_KPI_Summary.csv`, KPI09, DisplayValue | Yes | Yes | Yes |
| three (Decision 3) | Prompt (decision question 3), Appendix A | Yes | Yes | Yes |
| 21 (Open questions) | `00_Pack_Manifest.csv`, Item=Suppression, Value | Yes | Yes | Yes |
| 5 (Open questions) | `00_Pack_Manifest.csv`, Item=Suppression, Value | Yes | Yes | Yes |

Structure, not figures: the report ID RPT-202610-01, the message code DQ-103, the label "Receivables 30+ days late" and the heading "The month in three sentences."

- **MODEL labeling:** at the top of the letter and of each appendix.
- **Not-rated reasons:** open receivables carry "no target set."
- **Arrival coverage:** shown with the result, 86.0%.
- **Suppression:** the customer merge into OTHER is stated.
- **Owners:** each decision has a role owner and a yes-or-no question.
- **Markers:** none open.
- **Causes:** none claimed. The margin explanation is labeled as a reading, and the late closes are described as a process, not people.
- **Proposals:** the billing deadline of three working days comes from decision question 3 and is presented as a proposal.

**Verdict: Ready for CFO check**

Every number traces to an applicable Pack cell or to the decision question in Appendix A. This check does not replace the CFO's sentence-by-sentence review against the Pack, and it does not approve the letter for signature or sending.

---

An independent work product of Gandolfi Insight. It is not a Kinward Freight document and carries no Kinward Freight logo.

All figures in this package are MODEL data for a fictional forwarder (company code USMODEL). They show how the system works, not anyone's results.

CargoWise One is a trademark of WiseTech Global. Microsoft, Access and Excel are trademarks of Microsoft Corporation. Claude is a trademark of Anthropic.
