# Power Query setup for the Cockpit

Beta edition · November 2026

The Cockpit reads released reports from the CargoVault data file through 13 Power Query queries, one for each load sheet. You set this up once for each copy of the workbook. Plan on about 30 minutes.

The workbook arrives with MODEL content already in its load sheets, so you can read it before anything is installed. The setup replaces that content with whatever the data file holds. Refreshing is safe: CargoVault offers only released reports to Excel, never a draft.

## Before you start

- Use Excel for Microsoft 365 on Windows, with the same bitness as Access: both 64-bit or both 32-bit.
- Make sure the CargoVault data file exists and your account has Modify rights in its folder.
- Keep this folder at hand. It holds the workbook, this guide and the 13 query files:

| Query file | Load sheet | CargoVault view |
|---|---|---|
| `q_KPI.m` | L_KPI | `qry_L_KPI` |
| `q_Trend.m` | L_Trend | `qry_L_Trend` |
| `q_Branch.m` | L_Branch | `qry_L_Branch` |
| `q_Lane.m` | L_Lane | `qry_L_Lane` |
| `q_Customer.m` | L_Customer | `qry_L_Customer` |
| `q_AR.m` | L_AR | `qry_L_AR` |
| `q_Unbilled.m` | L_Unbilled | `qry_L_Unbilled` |
| `q_Arrival.m` | L_Arrival | `qry_L_Arrival` |
| `q_JobClose.m` | L_JobClose | `qry_L_JobClose` |
| `q_Yield.m` | L_Yield | `qry_L_Yield` |
| `q_Quality.m` | L_Quality | `qry_L_Quality` |
| `q_Manifest.m` | L_Manifest | `qry_L_Manifest` |
| `q_Definitions.m` | L_Definitions | `qry_L_Definitions` |

## 1. Enter the data file path

On the sheet **Settings**, type the full path of the data file into **CargoVault data file path**, for example `\\fileserver\CargoVault\Data\CargoVault_Data.accdb`. Give the path to the file itself, not just its folder. Every query reads this cell through the defined name `CV_DataFile`.

## 2. Clear the MODEL content of the load sheets

Do this for each of the 13 load sheets, L_KPI to L_Definitions:

1. Open the sheet.
2. Press Ctrl+A.
3. Press Delete.

Keep the sheet itself, its name and its position. Until the queries are loaded, the display sheets show a STOP banner or empty values. That is expected.

## 3. Create the 13 queries

Repeat these steps for each query file:

1. Choose **Data > Get Data > From Other Sources > Blank Query**.
2. In the Power Query Editor, choose **Home > Advanced Editor**.
3. Replace the text with the content of the query file, for example `q_KPI.m`, and choose **Done**.
4. Under **Query Settings**, set the name to the file name without `.m`, for example `q_KPI`.
5. Choose **Home > Close & Load > Close & Load To**.
6. Choose **Table** and **Existing worksheet**, enter the start cell of its load sheet, for example `=L_KPI!$A$1`, and choose **OK**.

Each query loads to A1 of its own load sheet, as listed in the table above. Do not move a loaded table or add columns beside it.

## 4. Answer the privacy question

At the first refresh, Excel may ask about privacy levels. Each query combines a cell of this workbook, the path, with the data file. Set both sources to **Organizational**, or follow your IT policy.

If Excel then reports a `Formula.Firewall` error, go to **Data > Get Data > Query Options > Current Workbook > Privacy** and choose **Ignore the Privacy Levels**. This setting applies to this workbook only. Use it only if IT agrees.

## 5. Switch off background refresh

1. Open **Data > Queries & Connections**.
2. For each query, right-click it, choose **Properties** and clear **Enable background refresh**.

With background refresh off, **Refresh All** returns only when every query has finished. That prevents a workbook in which some sheets show new data and others still show old data.

## 6. Refresh and check

1. Choose **Data > Refresh All** and wait until no query is still refreshing.
2. Copy the report ID from the latest release receipt into **Expected report ID** on **Settings**.
3. Check the banner on the **CEO Page**. It must read MODEL DATA or LIVE DATA, never STOP.
4. Check **Workbook status** on **Settings**: data class, released reports loaded and latest released report.

This completes pilot test INS-05. Tests CKP-01 to CKP-06 follow in `04_Implementation_and_Pilot_Test_Guide.md`.

## When something goes wrong

- **The data file cannot be found, or access is denied.** Check the path in **Settings** and the rights of the account that refreshes. A path that works for a colleague does not prove that your account can use it.
- **`Formula.Firewall`.** See step 4.
- **A query loaded to the wrong place.** Delete that table, then load the query again to A1 of the correct load sheet.
- **STOP: MIXED DATA after a refresh.** A query failed or read another file. Check every query's status in **Queries & Connections** and refresh all again.
- **STOP: REPORT ID DOES NOT MATCH.** Select the intended report in **Report shown** on the **CEO Page**, or copy the ID from the receipt into **Expected report ID**. Never edit a figure to clear a banner.

Do not rename load sheets, move columns or change formulas on the display sheets. The display sheets are protected without a password so that nobody overtypes a figure by accident.

---

An independent work product of Gandolfi Insight. It is not a Kinward Freight document and carries no Kinward Freight logo.

All figures in this package are MODEL data for a fictional forwarder (company code USMODEL). They show how the system works, not anyone's results.

CargoWise One is a trademark of WiseTech Global. Microsoft, Access and Excel are trademarks of Microsoft Corporation. Claude is a trademark of Anthropic.
