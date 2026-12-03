# Changelog · Kinward Freight Control Tower Build Kit

## 4.0.2 · Nov. 26, 2026

The third review round: CT12 (Reviewer A, Power Platform) and CT13 (Reviewer B, Python and a cold start from the ZIP). BK00 §6 lists every finding and what was done with it. Gandolfi Insight decided BK-36 and BK-37 and approved the two cockpit lines.

- BK02: button 5 reads HOU-01 and the roles first and writes nothing if either fails; every check counts exactly one row per key; each FAQ answer must point back to its question (CT12 K3).
- BK03: no fallible result reaches Set unchecked, `With(Patch(…) As saved, …)`; the count lines come from two collections loaded in full, empty rather than wrong; the FAQ labels test the hit table; the File button as decision BK-36 with a fallback form (CT12 K2, N1, N2, N5).
- BK04: claim and post in one scope, Release after it from a fresh read; Flow 3 rechecks answers after the claim and repairs Open and Escalated questions; the sweep rechecks the age of a new delivery; Flow 5 skips a cut branch and fails after the loop; Flow 6 closes the question before it posts; Retry policy None on the posts of Flows 3 and 4; honest timing (CT12 K4 to K6, N3, N4).
- BK05: a refusal stays open until a valid file for its own week arrives; the second footer sentence only when true (CT12 K8, BK-37). Both new cockpit lines approved.
- BK07: T3, T23, T25 and T27 sharpened, T28 new. BK10 and BK11 follow (CT12 K11, K12).
- Engine 2.0.2: a refusal to place a file names the file that was there (CT13 N1). Setup messages point at the right steps (CT13 N2). Test files run with unittest from top to bottom (CT13 N3).
- New: `python -m control_tower.kit verify` checks every unpacked file against `RELEASE_4.0.2.md`. BK06 §8 has the sample week as ready commands.
- Tests: 69 (one skipped without IPv6). ruff and pyright clean.

## 4.0.1 · Nov. 26, 2026

The second review round: CT10 (Reviewer B, Python) and CT11 (Reviewer A, Power Platform and readability). BK00 §6 lists every finding and what was done with it.

- Setup: a new list's default view is planned as an edit, so apply never meets an unplanned view change (CT10 1). One port on both loopback addresses for the browser sign-in (CT10 5). Job-shaped strings are blanked out of the log, with the pattern marked as an assumption (CT10 6). Dead code removed (CT10 7).
- Engine 2.0.1: the manifest holds every warning and the rates. Files are staged in the audit folder and placed in one step that never replaces; a failed write removes the run's own files. Audit and drop folders must share a drive (CT10 3, 4).
- BK02: each loader row returns a Boolean, reads sit inside the handler, and every seed row is checked before the success line (CT11 3).
- BK03: existence by LookUp, never First on a list; derived values as named formulas; one IfError value per fallible step; OnError reports only; the task screen repairs a missing ProofOnFile; approved words restored (CT11 1, 2).
- BK04: Flow 4 sweeps every five minutes with claim and release; Flow 3 claims, posts, releases on failure and repairs answered questions; Flows 2 and 6 post first; H1 has one Respond; a failure table for all seven flows; the one-second window named (CT11 4, 5, 6; decisions BK-33, BK-34).
- BK05: a weekly file is valid or refused as a whole; the newest valid file wins whole; RejectedDrops as a reference of one staging query; guarded measures; "All gates reached." and the refused-file line, both pending Tor F; refresh as an operating target (CT11 7 to 10).
- BK07: T5, T6, T9, T23 to T27 sharpened. BK10: the evidence matrix separates Passed, Reviewed and Open. BK11: technical IDs, one export path per component, the daily and weekly look, a rehearsal of every component (CT11 11, 12).
- Tests: 64 (one skipped without IPv6). ruff and pyright clean. `RELEASE_4.0.1.md` lists the SHA-256 of every file.

## 4.0.0 · Nov. 26, 2026

Follows the code standard BK10, approved at Tor E. The pilot does the same things; the kit is rebuilt underneath.

- Setup: one package, `python -m control_tower.setup`. Plan file, YES, then only the planned changes. Browser sign-in with PKCE; device code behind `--device-code`. Inputs checked before sign-in. Day 0 never guessed. Unexpected errors exit 3 with the step named. Views keep their columns through a stopped run.
- Engine 2.0.0: `python -m control_tower.touchless`. Manifest with SHA-256 of exports and config. Audit and manifest written before the drop file, each through a temporary file. Unknown config keys and exports over 500,000 rows stop the run.
- Kit: one model writes BK01, BK02, the contract, seed files and samples; `python -m control_tower.kit check` fails on any drift.
- BK02: the Starter Load app adds only missing rows and reports success only when all are there.
- BK03: desk on named formulas, no loaded-row counts, App.OnError, busy cleanup on every write.
- BK04: Flow 4 posts before it sets NotifySent; Flows 2 and 3 reread the row before writing; Flow 5 bounds last week on both sides; H1 names files with a short GUID and refuses empty files; run-after table.
- BK05: Central time with daylight saving; malformed drop rows refused and counted; ties broken by version, upload time, name; red only for overdue.
- BK07: tests T23 to T27. BK10 and BK11 are new.
- Tests: 56, run with `python -m unittest discover -s tests`. ruff and pyright clean.

## 3.0.0 · Nov. 26, 2026

Setup script BK09, QuestionLink (BK-20), one app for every branch (BK-22), named views (BK-23). See BK00 §7.

## 2.0.0

Review CT07: twelve findings fixed. See BK00 §8.
