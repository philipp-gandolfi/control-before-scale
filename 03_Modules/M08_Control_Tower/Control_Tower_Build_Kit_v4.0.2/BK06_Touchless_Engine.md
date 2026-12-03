# BK06 · The Touchless Engine: the weekly number

Kinward Freight Control Tower · Build Kit v4 · Gandolfi Insight · Nov. 26, 2026
Part 6 of 11. Owner: the CargoWise Specialist, with IT & Integration. First run on the baseline weeks, before Day 20.

---

## 1. What it does

The Touchless Engine is a short Python program. Once a week it reads two exports from CargoWise One and writes one file for the cockpit:

```
touchless-2026-49.csv
Week,BranchCode,Product,TouchlessPct,SourceFile
2026-W49,HOU-01,All,80.6,cw1-jobs-2026-W49.csv + cw1-events-2026-W49.csv
2026-W49,HOU-01,GeneralCargo,83.3,...
2026-W49,HOU-01,Project,31.3,...
```

*The numbers above come from the synthetic sample in this kit, not from Kinward Freight.*

The cockpit takes the rate from this file and nowhere else. The app never calculates it. The Monday post never repeats it.

## 2. The rules it applies

| Rule | In the code |
|---|---|
| The touchless rate is the share of applicable process steps that ran without manual work | `touchless ÷ applicable × 100`, one decimal, rounded half up |
| The eight steps | Order intake, Rate, Carrier booking, Documents, Status, Customs data, Invoice, Cost match |
| Any event by a person makes the step manual. Repeated touches do not enlarge the count | one decision per job and step |
| A step is touchless only when the events show it ran and only automation touched it | automated user codes from the config |
| Missing evidence never improves the rate | a step with no event, or only events without a user, counts as not touchless and shows as **unknown** in the audit |
| A step that does not apply by the agreed rule leaves the count | `SkipSteps` on the job, or `product_skip_steps` in the config |
| All means all standard products. Project logistics is measured on its own and never folded into All | product classes GeneralCargo, Project, Other; All = GeneralCargo + Other |
| One week is an ISO week, Monday to Sunday | `--week 2026-W49`; default: the last full week |
| Never overwrite | a second run for the same week writes `_v2`; the cockpit keeps the highest version |
| No job number, customer, rate or name leaves the export | the outputs hold counts only |

These rules come from the project basis, the paper and CT03's handoff notes. The measurement contract (task "Agree what counts", Day 10) confirms the cutoff, the exclusions and the product groups before the baseline is published.

## 3. The two exports

The CargoWise Specialist builds two CW1 exports once (tasks "Map the eight steps" and "Make touches visible") and runs them every week. *Assumption: CW1 can produce both as CSV through its reporting or data export; IT confirms by Day 10, as the paper's motion asks.*

**Jobs file**, one row per shipment in scope:

| Column | Required | Meaning |
|---|---|---|
| JobRef | Yes | The CW1 job or shipment number. It stays on the PC that runs the engine |
| BranchCode | Yes | `HOU-01`, or a CW1 branch code mapped in the config |
| ProductGroup | Yes | The CW1 value that decides the product, mapped in the config to GeneralCargo, Project or Other |
| CohortDate | Yes | The date that puts the job into a week, by the contract's rule. ISO `2026-12-01` or the config's format (default `12/01/2026`) |
| SkipSteps | No | Steps that do not apply to this job by the agreed rule, separated by a vertical bar, for example `Customs data` or `Carrier booking\|Customs data` |

**Events file**, one row per recorded activity on a step:

| Column | Required | Meaning |
|---|---|---|
| JobRef | Yes | As in the jobs file |
| Step | Yes | One of the eight step names, spelled exactly |
| UserCode | Yes | The CW1 user that did it. Service accounts (eAdaptor, workflow, feeds) are listed in the config. A blank user counts as no evidence |
| EventTime | No | Kept for checks; not used in the rate |

Column names are matched without regard to case or spaces. Comma, semicolon or tab separators and a UTF-8 or Windows-1252 file all work.

## 4. The config

`data/BK06_touchless_config.json` holds **sample values**. Any key not in this table stops the run, so a misspelt key is caught at once. Replace them with Kinward Freight's before the first real run.

| Key | Meaning |
|---|---|
| automation_users | CW1 user codes of service accounts. Their events are automated. Everything else is a person |
| product_map | Every ProductGroup value in the export, mapped to GeneralCargo, Project or Other. An unmapped value stops the run |
| branch_map | Optional: CW1 branch code to Control Tower code, for example `"HOU": "HOU-01"` |
| product_skip_steps | Optional: steps that never apply to a product class, for example `{"Other": ["Carrier booking"]}` |
| date_format | The CohortDate format when it is not ISO, in Python's notation. Default `%m/%d/%Y` |
| unknown_warn_pct | Warn when more than this share of steps has no evidence. Default 5 |

## 5. Run it

On any PC with Python 3.12 or later, installed by IT (decision E4). No packages to install. Open a command prompt in the kit's folder, the one that holds `control_tower`.

```
python -m control_tower.touchless ^
  --jobs   C:\CT\export\cw1-jobs-2026-W49.csv ^
  --events C:\CT\export\cw1-events-2026-W49.csv ^
  --config C:\CT\touchless_config.json ^
  --week   2026-W49 ^
  --out    "C:\Users\you\Kinward Freight\Control Tower - TouchlessDrops"
```

`--out` is the drop folder: the TouchlessDrops library synced with OneDrive, or any folder from which you upload the file. The audit file goes to the export's folder (or `--audit`), never to the drop folder; the engine refuses otherwise.

Exit codes: 0 done, 2 input problem (nothing written, the reason is printed), 3 output problem or an unexpected error (no drop file written).

An export of more than 500,000 rows stops the run: that is a wrong export, not a busy week.

**Safe writing (BK10 rule S9).** Each file is written under a temporary name in the audit folder and then moved to its name in one step that never replaces an existing file. The drop folder, which OneDrive syncs, therefore never holds a half-written file. The order is audit, manifest, drop. If any step fails, the engine removes the files it wrote in that run and says so: nothing half done remains, the library never receives a drop file without its evidence, and no manifest vouches for a drop file that does not exist. The audit folder and the drop folder must be on the same drive; if they are not, the engine stops and says so (CT10 findings 3 and 4).

## 6. The weekly routine

| When | Who | What |
|---|---|---|
| Monday by 10:00 branch time | CargoWise Specialist | Run both exports for last week, run the engine, read the console |
| Same | Same | If a warning says steps have no evidence above the threshold, tell the Control Tower Lead. The file may still go in; the gap needs an owner |
| Same | Same | Drop `touchless-YYYY-WW.csv` into TouchlessDrops. Keep the audit file and the manifest with the export |
| By 10:30 | Power BI | The next scheduled refresh shows the week. Until then, the cockpit says "No file this week" |
| Friday review | Control Tower Lead | Read the audit file by step: where are the manual steps, where is evidence missing |

*Assumption:* the Monday 10:00 run. The measurement contract may move it. The Monday post at 07:00 carries counts only, so it never waits for the file.

A correction is a new run for the same week. It writes `_v2` beside the first file. Do not delete or edit a dropped file.

## 7. The audit file

`touchless-YYYY-WW-audit.csv`, one row per branch, product class and step:

```
Week,BranchCode,ProductClass,Step,Jobs,Applicable,Touchless,Manual,Unknown,NotApplicable
```

It shows where the manual work sits and where evidence is missing. It holds counts only. It stays with the export, because it is a measurement record, not a cockpit input.

Beside it the engine writes `touchless-YYYY-WW-manifest.json` (decision E6): the engine version, the week, the file name, SHA-256 and row count of both exports and the config, the rates of the drop file, every warning of the run (the 6.3% evidence warning of the sample week included), and file name, SHA-256 and row count of the drop file and the audit file. It holds no job number. With the manifest, anyone can later prove which exports produced which number: hash the kept exports and compare.

## 8. The sample and the tests

The kit ships a synthetic week (`BK06_SAMPLE_cw1_jobs_2026-W49.csv`, `BK06_SAMPLE_cw1_events_2026-W49.csv`): twelve sample jobs, ten of them in week 49, covering automated, manual and mixed steps, a missing event, an event without a user, a step that does not apply, two jobs outside the week and one event without a job.

| Product | Applicable steps | Touchless | Manual | Unknown | Rate |
|---|---:|---:|---:|---:|---:|
| All (general cargo and other) | 62 | 50 | 9 | 3 | 80.6 |
| General cargo | 48 | 40 | 6 | 2 | 83.3 |
| Project | 16 | 5 | 10 | 1 | 31.3 |

*Synthetic data, not Kinward Freight's.* The engine also warns that 6.3% of the project steps have no evidence.

Run the sample week yourself, in the kit's folder. Both output folders sit on the same drive, as section 5 requires. On Windows:

```
mkdir %TEMP%\ct-drops %TEMP%\ct-audit
python -m control_tower.touchless --jobs data\BK06_SAMPLE_cw1_jobs_2026-W49.csv --events data\BK06_SAMPLE_cw1_events_2026-W49.csv --config data\BK06_touchless_config.json --week 2026-W49 --out %TEMP%\ct-drops --audit %TEMP%\ct-audit
```

On macOS or Linux:

```
mkdir -p /tmp/ct-drops /tmp/ct-audit
python3 -m control_tower.touchless --jobs data/BK06_SAMPLE_cw1_jobs_2026-W49.csv --events data/BK06_SAMPLE_cw1_events_2026-W49.csv --config data/BK06_touchless_config.json --week 2026-W49 --out /tmp/ct-drops --audit /tmp/ct-audit
```

The console shows 80.6%, 83.3% and 31.3% and three warnings. The drop folder then holds `touchless-2026-49.csv`, the audit folder the audit file and the manifest. A second run writes `touchless-2026-49_v2.csv` and never touches the first.

`tests/test_engine.py` holds 31 tests: the sample numbers, the rules in section 2, the stops (unmapped product, unknown step, duplicate job, audit in the drop folder, unknown config key, row ceiling), the never-overwrite rule for all three files, the manifest with every warning and the rates, a failed audit write and a failed drop write that both leave nothing behind, a placement that refuses to replace a file, no temporary file left anywhere, ISO weeks including week 53 of 2026, and half-up rounding. Run them after any change:

```
python -m unittest discover -s tests -p "test_engine.py"
```

## 9. Check before Part 7

- [ ] The engine tests pass on the PC that will run the engine.
- [ ] The sample week gives 80.6, 83.3 and 31.3.
- [ ] The config holds Kinward Freight's service accounts and product groups, confirmed in the measurement contract.
- [ ] A real baseline week runs without a stop, and its audit file has been read with the Control Tower Lead.
- [ ] The drop file appears in TouchlessDrops and in the cockpit after the next refresh.
