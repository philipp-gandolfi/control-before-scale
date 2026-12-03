CONTROL BEFORE SCALE
The kit to the board document · Gandolfi Insight · Edition 1.0 · December 2026

Two doors.

THE COMPANY. Start in 01_Board with the board document. 02_Architecture shows how the modules fit
together. Then open 03_Modules, M01 to M08, in the order of the business flow. One command runs
every automated test of the kit (RUN THE TESTS below).

THE VENDOR OF THE CORE SYSTEM. Open only 03_Modules/M09_Conformance_Kit. That folder holds no
customer figures, no prices and no board document. Its conformance kit is licensed under the
Apache License 2.0. The company may pass the whole folder unchanged to the vendor of its core
system (LICENSE.txt, section 4); M09's MODULE.txt says how it runs on its own.


WHAT IS IN THE KIT

00_README.txt       this page
MODULES.txt         the nine modules on one page
01_Board/           the board document and its fact register
02_Architecture/    how the modules fit together and what changes in another environment
03_Modules/         M01 to M09; each module has MODULE.txt on top of its code part
04_Verification/    expected test ids, recorded results and the core proof of each module
tools/              run_all.py, core_proof.py and the exact package versions in tools/env
LICENSE.txt         who may use what
NOTICE.txt          third-party material and the packages the setup installs
CHANGELOG.txt       what this edition contains
SHA256SUMS.txt      a checksum for every file


RUN THE TESTS

You need Python 3.13 and internet access for the setup. The browser suite and the TypeScript check
of M02 also need Node.js 20 or later.

    python tools/run_all.py --setup          builds the test environments in .venvs
    python tools/run_all.py                  runs every suite on a temporary copy of 03_Modules
    python tools/run_all.py --python-only    the same without the two Node.js suites of M02

The runner knows 15 suites. M06 is not automated and is always reported as not_automated. The full
run covers the other 14 suites with 2,951 test ids. With --python-only, M02_web and M02_typecheck
are reported as skipped_by_option, and 12 suites run with 2,946 test ids.

Exit codes:
    0   every suite that ran collected exactly the test ids in 04_Verification, no test failed and
        no test was skipped beyond the allowed ones
    1   a suite differs or a test failed
    2   not Python 3.13; nothing was run
    3   an environment is missing or the setup is incomplete; run --setup

One test of M08 is skipped on a computer without an IPv6 loopback; that is allowed. Exit 0 does not
cover the checks done by hand: the acceptance of M06 in desktop Excel on Windows and the Access and
Excel parts of M07. Their MODULE.txt files say what to do.

The run of 2 December 2026: 2,951 test ids in 14 automated suites, all matched.


WHAT THE RECORDS SHOW

The modules come from archived engagement work that the board document describes. For this kit,
names, places and references were changed to the fictional case by a closed list of replacements.
tools/core_proof.py compared every module before and after the change. It shows three things:

- every changed text matches an entry of the closed list;
- the code has the same syntax trees and token streams once strings and comments are set aside,
  apart from nine names in the code that were renamed the same way everywhere, each one checked;
- every suite collected the same test ids, once the ids from before are mapped through the list,
  with the same results.

The proof does not show by itself that a replaced string cannot change behavior. For that, the
evidence is the tests, which ran with the same results. 04_Verification/<module>/proof.json holds
the result. All nine modules passed.

The list and the earlier state name the original client, so they stay with Gandolfi Insight.
proof.json records their checksums. A party that holds the earlier state can confirm with them
that this kit derives from it; without that state, the checksums reveal nothing. An auditor can
rerun the proof under a nondisclosure agreement.


MODEL DATA

Every record in the kit is invented and marked MODEL. People, companies, addresses, rates and
shipments are fictional; email addresses use reserved example domains (RFC 2606). Kinward, Inc.
and Kinward Freight, Inc. are the fictional case companies of the board document. Use model data
for the first run.


Gandolfi Insight · Pratteln, Switzerland
