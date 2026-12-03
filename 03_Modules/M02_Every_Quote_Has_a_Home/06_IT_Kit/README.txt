EVERY QUOTE HAS A HOME
IT kit
Gandolfi Insight · Edition 1.0 · December 2026

The reference model, the prototype customer door, their evidence and the
package check. For Kinward Freight IT and developers.

The IT kit holds a working reference model of the pilot's logic and a
working prototype of the customer door. The door has the quote API, sign-in
by customer code or as a guest, email after filing and the web form.
Everything runs with invented companies, rates and receipts, and a folder
stands in for the CargoWise archive. No Kinward Freight system, credential or
customer record is needed. Read Architecture_and_Release_Checks.txt and
03_CargoWise_Acceptance.txt before choosing the live path, its operations
and its roles.

VERSIONS

Package check          Python 3.9 or later; no packages
Model, door and tests  Python 3.11 or later; recorded on 3.12.3, also
                       run on 3.11.15 and 3.13.18
Web form               runs in any current browser; Node.js 20 or later
                       only to rebuild it or to run the browser tests

An older Python stops at once with a clear message that names the version
needed. The built form is in source/web/dist, so the prototype runs without
Node.js.

WHAT IS IN THE KIT

source/model/        C1 · pricing and demand: rules as data, coverage by
                     rate component, firm quotes, budget ranges, the
                     alternative scope and the demand ranking; C1-P · the
                     rate coverage check; model data in model/data
source/c2/           C2 · filing: frozen bytes and hashes, a journal,
                     read-back, recovery, quote identity, re-quote, expiry
                     before display, the customer PDF and the B-A0 cases
source/c3/           C3 · booking: portal, EDI and verified email on one
                     booking, a lost acknowledgment, late delivery and
                     separate capacity
source/portal/       C4 to C7 · the customer door: quote API, identity,
                     email outbox, worker, the folder archive, the K02 load
                     test and a start command
source/web/          C5 · the web form as a TypeScript web component, its
                     build, its browser tests and the built file in dist/
source/contracts/    the OpenAPI contract of the quote API and the JSON
                     Schema for quote identity
source/build_demo.py and demo_template.html
                     the builder of the offline demo in 07_Demo
evidence/            the recorded runs and the test records
tests/               four tests of the package check
verify_package.py    the package check

CHECK THE DELIVERY FIRST

From the root of the freshly unpacked package, before any local file is
created:

    python 06_IT_Kit/verify_package.py --complete

This checks every listed checksum and confirms that no file is missing and
none was added. In a working copy that holds extra files, run the same
command without --complete, or "sha256sum -c SHA256SUMS.txt". The four tests
of the check itself run from the package root:

    python -m unittest discover -s 06_IT_Kit/tests -v

RUN THE TESTS

From 06_IT_Kit/source, with Python 3.11 or later:

    python -m venv .venv
    source .venv/bin/activate
    python -m pip install -r requirements-portal.txt
    python -m unittest discover -s model/tests -v
    python -m unittest discover -s c2/tests -v
    python -m unittest discover -s c3/tests -v
    python -m unittest discover -s portal/tests -v

On Windows, activate the environment with .venv\Scripts\activate instead.
Expect 77 tests for C1, 31 for C2, 21 for C3 and 25 for the door: 154 in
all. The recorded run used Python 3.12.3 with PYTHONTZPATH set to an empty
value, so that the pinned tzdata package supplies the time zones. After the
packages are installed, the suites need no network. requirements-c2.txt
alone is enough for the model, C2 and C3.

The browser tests start the prototype themselves and check the form with a
keyboard and with axe-core against WCAG 2.2 AA. From source/web:

    npm ci
    npx playwright install chromium
    npm run typecheck
    PYTHON=../.venv/bin/python npm test

Expect four tests. npm run types regenerates the TypeScript types from the
OpenAPI contract, and npm run build rebuilds dist/eq-quote-form.js.

START THE PROTOTYPE

From 06_IT_Kit/source, with the environment active:

    python -m portal

Open http://127.0.0.1:8000 in a browser. Two test doors are ready:

- Customer code ALPHA-24017 with the email john.doe@alpha-model.example.
  Contract rates apply.
- Continue as a guest with any name, company and email. The standard tariff
  applies.

The one-time codes, the quote emails with their PDFs, the sales leads and
the booking confirmations arrive as .eml files in portal-data/mail. Any mail
program opens them. With --smtp localhost:1025, the door sends them to a
local mail catcher instead.

The prototype starts on the recorded model day, Nov. 29, 2026, at noon UTC,
so its prices match the brief. With --as-of today, every date in the
synthetic catalog moves to today; the prices stay the same. python -m portal
--help lists the other options, including --allow-origin for a website that
embeds the form from another address.

To place the form on a website, load source/web/dist/eq-quote-form.js as a
module and write <eq-quote-form
api-base="https://.../api/v1"></eq-quote-form> where it should appear.

A Docker image is not part of this edition. Our test environment could not
run Docker, and the kit ships nothing that was not tested. After decision
D14, Kinward Freight IT can wrap the start command above in its own image.

RUN THE EXAMPLES

From the same folder, with the environment active:

    python -m model quote --org MODEL-ALPHA --product HAM-HOU-FCL-PORT --pickup 2026-12-15 --units 2
    python -m model quote --guest --product HAM-HOU-FCL-PORT --pickup 2026-12-15 --units 2
    python -m model quote --org MODEL-ALPHA --product RUHR-HOU-PROJECT --pickup 2027-04-15 --units 2
    python -m model pareto --as-of 2026-11-29 --target 80
    python -m model coverage
    python -m model coverage --csv
    python -m c2 --output new_archive_demo
    python -m c2 --output ba0_session --as-of 2026-12-15
    python -m c3 --output new_booking_demo.json
    python -m portal.loadtest --quotes 200 --concurrency 20
    python build_demo.py new_browser_demo --trace new_browser_trace.json

The first three commands price the firm quote of $4,370 with contract rates,
the same request on the standard tariff at $4,470 and the budget range of
$24,000 to $32,000. pareto ranks the model demand, and coverage checks the
rate coverage policy as of the model day. The c2 command writes the two B-A0
cases; with --as-of, it dates them for the day of the tenant session, so
that the firm quote is still valid then. c3 replays the booking run,
loadtest measures K02 on the door, and build_demo.py builds a new copy of
the demo from a fresh run of the prototype.

Use new output names. Every fresh run creates new references, and with them
new PDF hashes; the recorded evidence keeps its own. The demo in 07_Demo
needs neither Python nor a network.

THE EVIDENCE

Firm_Price_Model_Run.json        the firm quote for two containers
Guest_Price_Model_Run.json       the same request on the standard tariff
Project_Budget_Model_Run.json    the budget range for two machine modules
Demand_Pareto_Model_Run.json     the demand ranking of the model data
Rate_Coverage_Model_Run.json     the coverage check as of Nov. 29, 2026
BA0_Test_Data/                   the two B-A0 specimens with their PDFs,
                                 internal calculations and checksums,
                                 dated Nov. 29, 2026
C3_Booking_Model_Run.json        one booking across portal, EDI and
                                 verified email, with separate capacity
Portal_Demo_Recording.json       the recorded run of the prototype behind
                                 the offline demo
K02_Load_Test.json               200 quotes through the API, 20 at a time
Tests_C1.txt, Tests_C2.txt,      the recorded runs of the Python suites
Tests_C3.txt, Tests_Portal.txt
Tests_Web.txt                    the recorded run of the browser tests
Tests_Other_Python_Versions.txt  the Python suites on 3.11 and 3.13
Tests_Package_Verifier.txt       the package check on Python 3.9, 3.10
                                 and 3.12

The CargoWise acceptance produces the same kind of evidence in Kinward Freight's
tenant, on the chosen path and with Kinward Freight's own roles.
