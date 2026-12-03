EVERY QUOTE HAS A HOME
Pilot working files
Gandolfi Insight · Edition 1.0 · December 2026

For Houston, Pricing, Operations and Kinward Freight IT.

Work in a copy of each file and keep the delivered files unchanged, so the
package check still passes. Give each pilot run a date, an environment, a
case ID, a responsible owner and an evidence link. Timestamps are written in
ISO 8601 with their offset: 9:40 a.m. on Jan. 19, 2027, in Houston is
2027-01-19T09:40:00-06:00.

Files marked ILLUSTRATION show how a filled row looks. They are not results
from Kinward Freight's tenant or pilot, and their rows never go into the working
registers.

The folder holds seven registers and templates and three worked examples.

Tenant_Evidence_Register.csv

One row for each of the two B-A0 cases, one for each release test, A01 to
A05, B01 to B03, W01 to W05 and R01, and one for K02. Every row starts as
NOT_RUN and ends as PASS, FAIL or BLOCKED. Fill the external reference, the
record and file IDs and the hashes only in Kinward Freight's authorized workspace.

- Write the expected and the returned SHA-256 of each file, and reconcile
  the counts.
- A technical write receipt alone is never a pass. A pass needs an evidence
  link from Kinward Freight's workspace and an owner.
- The last ten columns record the B-A0 facts: the write and read operations,
  the role that ran them, the number of submissions including the repeated
  write, the record and file counts after that repeat, the submission time,
  the first customer view and the time between the two.
- An unclear acknowledgment leaves first_customer_view_at empty and sets the
  row to BLOCKED.

BA0_Register_Example.csv · ILLUSTRATION

Two filled rows for the two B-A0 cases. The firm row passes: the hashes
matched before the first view, and the repeated write added no record. The
budget row is BLOCKED: the acknowledgment was unclear, a delayed lookup did
not prove the write, and no customer saw a price. The hashes in the firm row
are those of the specimen files in 06_IT_Kit/evidence/BA0_Test_Data.

Inquiry_Export_Template.csv

A proposed mapping for the authorized read-only export, or for a sanitized
copy used for analysis. The grouping key needs the original customer scope,
both places, the direction, the transport mode, the equipment and the
business area. Keep one stable family reference per inquiry, and keep quote
revisions separate. Record gaps in the data by period and channel, and use
Kinward Freight's authorized organization identifiers. The model's own sample data in
06_IT_Kit/source/model/data uses a simpler format.

Rate_Gap_Worklist.csv

Join the last verified pricing result for each original scope to the rate
component that was missing or expired. Record the number of distinct inquiry
families affected and the latest date for each gap. Track each rate refresh
or master-data correction with an owner, a check date and a representative
rerun. One request can count toward more than one gap.

Pilot_Measurement_Template.csv

Before the first customer run, Houston, Pricing and IT agree the period, the
cohorts and the eligibility rule from 02_Houston_Pilot_Plan.txt, section 8.

- Use one row for each attempt and a unique attempt reference. A customer
  who reuses earlier inputs keeps the same inquiry family.
- Mark technical retries with original_attempt_reference. A retry is never a
  second K02 measurement.
- elapsed_ms runs from submission to the first visible archived price. The
  other timestamps explain where the time went.
- An eligible request that fails, or whose archive confirmation comes too
  late, stays in the K02 denominator, even without a first-view time.
- Count bookings by one booking reference. Keep budget estimates that become
  firm quotes, and comparisons with actual costs, tied to the same scope and
  currency.

The last three columns score K02:

k02_population        Y only for the original, eligible firm request on the
                      pilot lane; N for a retry, a budget estimate, an
                      ineligible request or a scope change
k02_success           Y when the population is Y, the archive confirmation
                      and the first view are recorded and elapsed_ms is at
                      most 10000; N when the population is Y and the view is
                      missing or later; empty when the population is N
k02_exclusion_reason  retry, budget, ineligible or scope_change

Score = rows with k02_success Y / rows with k02_population Y

K02_Scoring_Example.csv · ILLUSTRATION

Ten original firm requests on the pilot lane. Eight show the archived price
between 1.2 and 9 seconds after submission, and one at exactly 10,000
milliseconds: nine successes. One request fails on a technical interruption
and has no first view; it stays in the denominator as a miss. The score is 9
of 10.

Two more rows stay visible but outside the population: a budget estimate and
a technical retry of request K02-EX-03.

A control run: Set elapsed_ms of K02-EX-08 to 10001. Its k02_success becomes
N, and the score falls to 8 of 10. The row at exactly 10000 stays a success.

Pilot_Value_Worksheet.csv

Houston and Finance fill the baseline and pilot columns for the same scope
and period. Give the population and, where possible, the counts behind each
figure. Manual effort includes handling and rate upkeep. Record throughput
and margin with evidence, and agree how any value is attributed before the
results go to the leadership team.

Rate_Coverage_Report_Template.csv

The weekly report of the rate coverage policy, one row for each tariff on
each leg. The coverage check writes it directly: python -m model coverage
--csv, run on Kinward Freight's rate and inquiry exports. in_scope is yes for the
legs the policy covers and watch for legs outside it where inquiries were
turned away for a missing rate.

- leg_status is the worst status of the leg's checks: COVERED, RENEW, URGENT
  or GAP, or EXCEPTION while an approved exception runs.
- covered_until and days_left show how long approved coverage lasts. A check
  is COVERED at 14 days or more.
- engine_result names the rate the pricing engine would use today, or the
  reason it cannot price the leg.
- notify lists who is told: the rate owner from RENEW on, and the Pricing
  lead as well from URGENT on.

The Pricing lead sends the report each week and signs off the legs that meet
the rule.

Rate_Coverage_Report_Example.csv · ILLUSTRATION

The check on the model data, as of Nov. 29, 2026. It takes 3 of 9 legs,
which carry 2 of 3 bookings in the window. All three are RENEW: their rates
end within nine days, so each owner is warned. The watch row shows the
Houston delivery leg, where three door-to-door inquiries were turned away
for a missing rate. Every leg, owner and rate in it is invented.

Coverage_Exceptions_Register.csv

One row for each approved exception to the policy: leg, reason, owner,
approved_by and expires_on. Only volatile spot legs qualify; they may run
with shorter validity or as a budget range. An exception lapses on its end
date, and the leg is checked again the next night. The coverage check reads
this file as it is: python -m model coverage --exceptions
Coverage_Exceptions_Register.csv.
