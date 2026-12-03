# Who Decides Next? Fact Sheet

Gandolfi Insight. Ed1.0. Sources checked Dec. 1, 2026.

Every outside fact used in the package, with its source and the date it was checked. Everything marked MODEL comes from the model case in `07_Reference_Implementation/canon`; nothing in it describes a real customer, shipment or person, and John Doe is a fictional staff name.

## Outside facts

{.small cols 6,50,34,10}
| ID | Fact | Source | Checked |
|---|---|---|---|
| F01 | WiseTech describes CargoWise workflows as step-by-step processes with milestones, exceptions and triggers, with alerts when milestones or events are late and automated tasks, escalations and notifications. | CargoWise, Workflow and productivity, https://cargowise.com/solutions/cargowise-enterprise/workflow-and-productivity/ | Dec. 1, 2026 |
| F02 | On its liner and agency page, CargoWise describes workflow triggers that can automatically advise customers, suppliers or staff of milestones, trigger data exchange or send documents. | CargoWise, Liner and agency, https://cargowise.com/solutions/cargowise-carrier/liner-and-agency/ | Dec. 1, 2026 |
| F03 | VBA and macros are not supported in new Outlook. | Microsoft Learn, VBA alternatives for new Outlook, https://learn.microsoft.com/en-us/microsoft-365-apps/outlook/get-started/vba-alternatives | Dec. 1, 2026 |
| F04 | Office Scripts are written in TypeScript or JavaScript and act on the Excel workbook only, not on the machine that hosts it. | Microsoft Learn, Office Scripts code editor environment; Differences between Office Scripts and VBA macros, https://learn.microsoft.com/en-us/office/dev/scripts/overview/code-editor-environment | Dec. 1, 2026 |
| F05 | Under FCA the buyer organizes the main carriage; under DAP the seller is responsible for carriage to the named place and the buyer for import clearance. | DSV, Incoterms 2020 FAQ; ICC, Incoterms 2020, https://www.dsv.com/en/support/faq/incoterms-2020 | Dec. 1, 2026 |
| F06 | O*NET lists Freight Forwarder, Import Agent and Ocean Export Specialist among reported titles for freight forwarders (updated 2026). | O*NET OnLine, 43-5011.01 Freight Forwarders, https://onetonline.org/link/details/43-5011.01 | Dec. 1, 2026 |
| F07 | Birthday of Martin Luther King, Jr., is the third Monday in January; in 2027 that is Monday, Jan. 18. | 5 U.S.C. 6103, U.S. Code, https://uscode.house.gov/us/usc/119-118/t5/s6103/ | Dec. 1, 2026 |

## Corrections made while checking

- **Incoterms.** Under DAP the seller arranges and pays carriage to the named place; import clearance stays with the buyer. An earlier draft said DAP moved clearance to the seller. The model's FCA and DAP conflict therefore changes who arranges and pays the main carriage (F05).
- **Holidays.** Jan. 18, 2027, is a federal holiday in the United States (F07). The model keeps the message blueprint's rule that holidays count as business days until the branch names them; a test shows the effect of naming the day.

## Numbers in the package

| Number | Source |
|---|---|
| $5,620 quote, $400 surcharge, $180 recovery truck, $250 and $1,000 limits, $480 premium, $4,405 and $1,215 invoices, all dates and times of the model shipment | MODEL: canon/case.json and canon/timeline.json |
| $1,500 a month, 200 minutes a week, about $13,000 once | MODEL arithmetic: canon/arithmetic.json; Finance attributes before any claim |
| 84.5 person-days, about one-third of the Desk Lead for 13 weeks | Estimate: canon/capacity.json; to validate (O-11) |
| 398 tests, 100 percent branch coverage, 108 of 108 rule mutants | 07_Reference_Implementation/TESTS_RUN.md and RULE_MUTANTS.md, run Dec. 1, 2026 |
| 10 exception threads, 20 handovers, five approval decisions | Proposed diagnostic samples (PROPOSAL) |
| Two business hours handover window | Rule to test (PROPOSAL) |

## Evidence classes

- **VERIFIED**: checked against the named public source on the date shown.
- **STATED**: taken from a Kinward Freight source document without independent check.
- **MODEL**: from the model case; illustrates the rules, describes no real event.
- **PROPOSAL**: a rule or sample the pilot is to test.
- **OPEN**: a fact about Kinward Freight not yet settled; each has an owner and a date in 06_Questions_and_W0_Checklist.md.
