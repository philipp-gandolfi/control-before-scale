# BK10 · The code standard

Kinward Freight Control Tower · Build Kit v4 · Gandolfi Insight · Nov. 26, 2026
Part 10 of 11. In force since Tor E, Nov. 26, 2026. Merged from two independent reviews: CT08 (engineering) and CT09 (Power Platform and readability).

---

## 1. What this standard is for

Build Kit v4 does exactly what v3 does. This standard governs how the code is written, checked and handed over. Every rule names its check. A rule without evidence is not met.

**Scope.** Python: the setup script, the Touchless Engine, the kit tools that generate the contract, seeds and tables. Power Platform: the Power Fx of the app and the fallback loader, the six flows and the helper, the M, DAX and theme of the cockpit.

**Fixed.** Gates A to C, decisions BK-1 to BK-23, the approved words, five screens, six flows plus the helper, five tiles, Microsoft 365 standard licences only, CargoWise holds the freight, one app for every branch, exit codes 0 to 3, no deletes.

## 2. Where the two reviews agree

Both reviewers named the same four levers independently. They carry the most weight.

1. **One source.** Every generated file is regenerated and diffed; a hand edit fails the check (G1, C2).
2. **No silent half-states.** A run shows its plan, then applies it, and a stopped run finishes cleanly (G2, C5, C6).
3. **Errors end in a named state.** Bad input, refused calls and unexpected faults each have one exit and one next step (G6, C7).
4. **The sign-in code never reaches the log** (G4, G7, CT09 gap 19). Both found it.

## 3. The rules

| ID | Rule | Check | From |
|---|---|---|---|
| S1 | One model generates the contract, seed CSVs, the column and view tables of BK01, the starter formulas of BK02 and the samples. Paths are arguments. | `kit check` regenerates into a temp folder; any diff fails | G1, G9, C2 |
| S2 | Setup reads the site, writes a plan file, stops for YES, then applies only that plan. Multi-call actions (view columns, task plus TaskCode) carry a resume mark. | A dry run makes zero writes; a test breaks each multi-call action and the next run completes it | G2, C6 |
| S3 | Input problems exit 2 before sign-in and before any write, including a contract that fails its schema. SharePoint or sign-in failures and any unexpected fault exit 3 with the step named. Nothing guesses: a failed time-zone call stops the run. | Tests per exit path, each asserting the stand-in saw no write | G6, C5 |
| S4 | Sign-in uses the authorization code with PKCE on a loopback address. Device code only behind a flag. Tokens stay in memory. | The default path never calls `/devicecode`; a log test finds no code and no token | G4 |
| S5 | Logs keep the build record (account, holders, counts) and never a token, a sign-in code or a job number. | Redaction test with a bearer token and a job-shaped string | G7, C1 |
| S6 | Supported Python only (3.12 or newer). The runtime uses the standard library only (decision E3). | Version check at start; import check | G8, G9 |
| S7 | Typed code, one formatter, one type checker: ruff (lint and format) and pyright. | Both clean in the release check | G11 |
| S8 | Tests in pytest. The strict SharePoint stand-in stays the main test, plus pure tests for the plan and the measurement, plus the sample week as a golden file. | All green; coverage gate on plan and measurement | G10 |
| S9 | The engine checks the export schema before it writes, writes through temp files, and leaves a manifest: version, file hashes, row counts, no job numbers. | Golden test 80.6 / 83.3 / 31.3; manifest test | G12 |
| S10 | Power Fx: derived values in named formulas; Set only for selection, busy and undo state; every write sequence inside IfError with one success branch and busy cleanup; no layout that depends on loaded-row counts. | Studio App checker clean; denied-write and double-tap tests | C3, C4, C5 |
| S11 | Flows: Try, Catch and Finally where a step can fail; every state change rechecks the current row; a failed post never leaves NotifySent on; exactly one response from the helper. | Run-after table per flow; fault tests in BK07 | C6, C7, C8 |
| S12 | Time and data in the cockpit are explicit: daylight-saving-correct Central time, a deterministic choice between corrections, rejected malformed drop files, guarded grain. | Winter, summer, Sunday-Monday and year-end tests; malformed-file test | C9 |
| S13 | Handover is recoverable: Kinward Freight IT exports the app and flows and keeps a restore test; every ID and binding is in one sheet; the approved words stay. | Restore into a test team; binding sheet complete | C10, C11 |
| S14 | Every rule has evidence: artifact, version, checker, date, result, and whether it is static (Gandolfi Insight) or runtime (Kinward Freight). | Evidence matrix filed with the release | C12 |

## 4. Defects found in v3

Confirmed in the files. All are fixed in the files of v4 (BK00 §6 says how); their runtime proof is in §5.

| # | Where | Defect | Rule |
|---|---|---|---|
| 1 | BK09 setup | The device message, with the live sign-in code, goes into the log file | S5 |
| 2 | BK09 setup | If the time-zone call fails, Day 0 is guessed with UTC−6 | S3 |
| 3 | BK09 setup | An unexpected error exits 1 ("done, with problems") instead of 3 | S3 |
| 4 | BK09 setup | A stop while view columns are reset can leave a view without columns | S2 |
| 5 | Kit tools | Generators point at fixed paths on the author's machine; nothing diffs their output against the kit | S1 |
| 6 | BK04 Flow 4 | NotifySent is set before the post; a failed post leaves the task silent | S11 |
| 7 | BK04 Flow 3 | Escalation writes a fetched snapshot and can overwrite a newer answer | S11 |
| 8 | BK05 clock | A fixed UTC−6 offset is wrong for about eight months a year (daylight saving) | S12 |
| 9 | BK05 drops | Two files of the same version tie arbitrarily; malformed rows are not rejected | S12 |
| 10 | BK03 desk | Empty states and heights read AllItems, which holds only loaded rows | S10 |
| 11 | BK02 loader | Each button reports success after ForAll, even after partial writes | S10 |

## 5. Evidence matrix, release 4.0.2

Four results. **Passed**: a tool or a test ran and passed. **Reviewed**: read line by line against the rule, because no tool outside Studio, Power Automate or Power BI Desktop can run it. **Open**: still to be proven. **Not applicable**, with a reason. Static evidence is checked in the files by Gandolfi Insight before release; runtime evidence is checked by Kinward Freight on its tenant, by the testers Kinward Freight names before Tor F (decision E8). A rule is met when every line for it reads Passed or, for the static review of Power Platform text, Reviewed together with a Passed runtime line. Every artifact below is listed with its SHA-256 in `RELEASE_4.0.2.md` in the kit; `python -m control_tower.kit verify` checks them all.

| Rule | Evidence | Artifact | Checker | Kind | Date | Result | Limit |
|---|---|---|---|---|---|---|---|
| S1 | Regenerate into a temporary folder, compare, scan the documents | `control_tower/kit` | `python -m control_tower.kit check` | Static, tool | Nov. 26, 2026 | Passed, 0 problems | Compares text and structure; compiles no Power Fx, M or DAX |
| S2 | Plan-only makes no write; the plan file lists every change; a change outside the plan stops; a broken task load and a broken view are completed; a new list's plain default view is planned (CT10 finding 1) | `tests/test_setup.py` | unittest | Static, tool | Nov. 26, 2026 | Passed | Against the stand-in, not SharePoint |
| S2 | First real run on a test team, then on the Control Tower team | BK07 T21, T22 | Kinward Freight IT | Runtime | | Open | |
| S3 | Exit paths 2 and 3 with no write; a Day 0 that cannot be converted stops | `tests/test_setup.py` | unittest | Static, tool | Nov. 26, 2026 | Passed | |
| S4 | PKCE by default; device code only with the flag; one port on both loopback addresses (CT10 finding 5) | `tests/test_setup.py` | unittest | Static, tool | Nov. 26, 2026 | Passed; the IPv6 case is skipped on the build machine, which has no IPv6 | The IPv6 listener runs on the first PC with IPv6 |
| S4 | Browser sign-in on Kinward Freight's tenant under its Conditional Access | BK07 T21 | Kinward Freight IT | Runtime | | Open | |
| S5 | The log holds no code, token, state, sign-in address or job-shaped string (CT10 finding 6) | `tests/test_setup.py` | unittest | Static, tool | Nov. 26, 2026 | Passed | The job pattern is an assumption until BK11 B14 |
| S6 | Version check at start; no import outside the standard library | `control_tower` | pyright, review | Static, tool | Nov. 26, 2026 | Passed | |
| S7 | Lint and types | `control_tower`, `tests` | ruff, pyright | Static, tool | Nov. 26, 2026 | Passed, 0 findings | |
| S8 | 69 tests: the stand-in, the plan, the measurement, the sample week as golden file, the release check | `tests/` | unittest | Static, tool | Nov. 26, 2026 | Passed: 68, 1 skipped (IPv6) | The IPv6 case passed on a reviewer's PC with IPv6 (CT13) |
| S9 | Sample week 80.6 / 83.3 / 31.3; the manifest holds every warning and the rates; a failed audit or drop write leaves nothing; placement never replaces, and its refusal names the file that was there; no temporary file left (CT10 findings 3 and 4, CT13 N1) | `tests/test_engine.py` | unittest, 31 tests | Static, tool | Nov. 26, 2026 | Passed | |
| S9 | Engine tests and one real baseline week on the engine PC | BK07 T17 | CargoWise Specialist | Runtime | | Open | |
| S10 | Named formulas for derived values; existence by LookUp, never First on a list; every fallible step its own IfError value, and none handed to Set unchecked; OnError reports only; approved words restored; the count lines from collections loaded in full; loader reads first, returns a Boolean per row and checks one row per key (CT11 K1 to K3, CT12 K2, K3, N1, N2) | BK03, BK02 | Gandolfi Insight, line by line; kit check for brackets and delegation patterns | Static, review | Nov. 26, 2026 | Reviewed | No Power Fx compiler outside Studio |
| S10 | App checker clean; a row past 2,000 and a row limit of 1; desk counts with 83 tasks and without network; FAQ at 451 and 501 answers; a stopped starter load; refused writes | BK07 T1, T3, T9, T23, T27, T28 | Kinward Freight IT | Runtime | | Open | |
| S11 | Claim and post in one scope, Release after it from a fresh read; a recheck of answers after the claim; the sweep's age check; Flow 5 without Terminate in its loop; Flow 6 status first; Retry policy None on the posts of Flows 3 and 4; one Respond in H1; a failure table for all seven flows; the one-second window named with its repair (CT11 K4 to K6, CT12 K4 to K6, N3, N4) | BK04 | Gandolfi Insight, line by line | Static, review | Nov. 26, 2026 | Reviewed | Run-after settings are proven only in the built flows |
| S11 | A burst of 15 deliveries; a broken Teams connection; four injected faults; answered questions left Open and Escalated; H1 at 1, 25,000,000 and 25,000,001 bytes | BK07 T25 | Kinward Freight IT | Runtime | | Open | |
| S12 | Daylight-saving clock, nine times computed; a file valid as a whole or refused as a whole; a deterministic choice; guarded measures; the end state after the last gate; refresh as an operating target; a refusal open until a valid file for its own week arrives (CT11 K7 to K10, CT12 K8) | BK05 | Gandolfi Insight, line by line and by arithmetic | Static, review | Nov. 26, 2026 | Reviewed | No M or DAX engine outside Power BI Desktop |
| S12 | The same in Power Query and in the model; every refused-file case of BK05 §8 | BK07 T15, T16, T24; BK05 §8 | Report author | Runtime | | Open | |
| S13 | Binding sheet with technical IDs, connection IDs included; one export path per component; a rehearsal of every component; the daily and weekly look (CT11 K11, CT12 K11) | BK11 | Gandolfi Insight, line by line | Static, review | Nov. 26, 2026 | Reviewed | |
| S13 | Rehearsal on a test team with the deputy's account, time measured | BK07 T26 | Kinward Freight IT | Runtime | | Open | |
| S14 | This matrix, and `RELEASE_4.0.2.md` with the SHA-256 of every file of the release, checked by `python -m control_tower.kit verify` | BK10, `RELEASE_4.0.2.md` | Gandolfi Insight at Tor F | Release | | Open until Tor F | |

## 6. What does not change

No deletes; column drift reported, not patched; tasks in use left alone; Day 0 mismatch stops before a write; exit codes 0 to 3; the User-Agent; noon UTC; the sample rates 80.6 / 83.3 / 31.3; the frozen drop header; project logistics never in All; classic controls; standard-licence flows.

## 7. Sources

Each rule traces to CT08 and CT09, which list their sources with dates (checked Nov. 26, 2026). Added in the synthesis:

- Microsoft Learn, "Block authentication flows with Conditional Access policy" (Microsoft recommends blocking or restricting device code flow). https://learn.microsoft.com/entra/identity/conditional-access/policy-block-authentication-flows
- Microsoft Learn, "Understanding Resource Specific Consent for Microsoft Graph and SharePoint Online" (Sites.Selected for SharePoint REST as an application permission). https://learn.microsoft.com/sharepoint/dev/sp-add-ins-modernize/understanding-rsc-for-msgraph-and-sharepoint-online
