VERIFICATION
Control Before Scale kit · Gandolfi Insight · Edition 1.0 · December 2026

This folder records what the tests found on 2 December 2026, with Python 3.13.18, and what
tools/core_proof.py proved about each module.

expected_counts.json
    One entry per suite: module, working folder, environment, number of test ids, number skipped,
    a checksum of the sorted ids and the tests that may be skipped on some computers, with the
    reason. tools/run_all.py compares every run with it.
    The counts follow the suites, not the board document. M02_typecheck counts the TypeScript check
    as one id, and M07 counts its reference check as one id. M09 counts 305: the test
    test_ingest_request_and_optional_http_receiver needs the optional http extra, which
    tools/env/py-m09.txt installs; the pack's own README counts 304 tests, because
    pip install -e ".[test]" leaves the extra out and pytest then skips that test. The board
    document counts 2,948 tests from the documented runs of the archive; these three ids make the
    difference to the 2,951 ids here.

test_ids/<suite>.txt
    The sorted test ids of each suite. A run passes only if it collects exactly these ids.

results/<suite>.json
    Every test id with its result from the recorded run. results/M07_reference_kpis.json holds the
    twelve KPIs for the three MODEL months as the reference check computed them.

run_all_2026-12-02.json
    The report of python tools/run_all.py on a fresh copy of the kit, with environments built from
    tools/env: every automated suite matched.

regenerated.json
    The 28 files that were rebuilt after the change, each with the command of its module or the
    rule by which it was recomputed, and the digest prefixes replaced in the five files that quote
    checksums of changed files.

M06_Proof_of_Delivery/TEST_RECORD.txt
    The formula tests of M06 in the original delivery and the acceptance in Excel that is still
    open.
M06_Proof_of_Delivery/HOST_CASES.json and M01_Brief_expected.txt
    The 25 host cases for that acceptance, in English, with protocol, fixtures and expected values,
    and the expected monthly brief for case M01.

<module>/proof.json
    The core proof of one module. result is PASS or FAIL. The fields:
    tree         files added or missing; only MODULE.txt may be added
    data         files that differ from the frozen file after the closed list is applied
    ast          Python files whose syntax trees differ once docstrings and strings are set aside
    tokens       other code files whose token streams differ once comments and strings are set
                 aside (TypeScript, JavaScript, VBA, Power Query M, SQL, PowerShell, Bicep)
    renames      each name renamed in the code: the new name, that it is a valid identifier and
                 that it did not exist before
    regenerated  each rebuilt file with its rule; checksum files are recomputed and verified
    tests        per suite: the ids before, mapped through the closed list, and the ids after;
                 whether ids and results are the same, counts and the reasons for any skip
    inputs       checksums of the module before and after, of the replacement list and the number
                 of its pairs

Run the tests yourself from the root of the kit:

    python tools/run_all.py --setup
    python tools/run_all.py --report my_run.json

The proof needs the frozen state before the change and the replacement list. Both name the
original client and stay with Gandolfi Insight. With them, an auditor runs:

    python tools/core_proof.py --before FROZEN --after . --list LIST.json
        --regenerated 04_Verification/regenerated.json --tests-before RUN_BEFORE
        --tests-after RUN_AFTER --out OUT

and compares the checksums in inputs with the files received.
