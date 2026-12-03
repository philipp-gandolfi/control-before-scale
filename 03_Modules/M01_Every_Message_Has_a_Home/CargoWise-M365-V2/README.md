# CargoWise-M365-V2 · Increment C7 v2: ready for the tenant

**Every Message Has a Home, V2** · version `0.7.0.dev2` · November 30, 2026 · synthetic data only (MODEL, RFC 2606)

C7 v2 answers Reviewer B's review of the writers (EM25) and is the version Kinward Freight receives. Reviewer B's four points are all
adopted (decisions 280 to 283): a reply draft now holds the status text the preview showed and no quote of the
customer's mail; the scorecard's "latest" pointer is part of the page and moves forward on the version it read; a
category a person adds while V2 writes stays; and a folder tree too large to walk within one call moves nothing.

C7 v1 builds what the pilot needs to act: the effect writers. One writer per kind of effect puts a category on a
message, creates a master category, makes and renames a template folder, moves a message and moves it back, writes a
reply draft and publishes the scorecard's page, on Graph v1.0. Each writer behaves as the lost-response fake that the
dispatcher's tests have run against since C3, so a lost response is read back and never repeated, a refused call is
an alarm, and a message a person moved is left where the person put it. Every writer is off until Kinward Freight IT has run
its tenant test (`docs/tenant-tests.md`): the app setting `EMH_WRITERS` names the effects that passed, and only those
are dispatchable; `limited` and `write` need one at least. A category or a draft acts on the copy of a message whose
ID the work item keeps only as a hash, so the page worker now keeps the copy's ID beside its hash (the locator). C7 v1
also adopts Reviewer B's five findings of EM24 and measures the over-caution instead of guessing at it: on EM03 every
suggestion a person got would have been a correct link, but on EM06 seven of 29 would have been false links, so the
linking rules stay as they are until a new holdout (EM06b) can accept a sharper one. Harmful errors stay at zero on
EM03 and, as a regression set, on EM06 (decisions 265 to 279).

C6 v3 answers Reviewer B's review of the dress rehearsal (EM23). Reviewer B found every finding of EM22 closed, no blocker, and
thirteen new points; all thirteen are adopted (decisions 252 to 264). Two of them sharpen the rules the realism corpus
changed: a job number in a first subject counts only when the body is plain, not a reply whose headers were lost, and
`Ref:` is no reply prefix; an account named in a signature or a remittance is no bank change unless the same sentence
says it changes. Five make the evaluation stricter, so it cannot report a better figure than V2 earns: a delivery
report about a failed recipient is mail a person must see, false noise is read from the state and not from the
label, a status draft to someone who is not a party of the job is a harmful error of its own, `answered` is no closed
wait, and only the packaged realism corpus runs without a registration. The rest close gaps in the stale alarm, the
baseline and its output. On EM03, V2 still links 57 messages automatically, all correctly; no failed delivery report
and no business mail becomes noise (n = 181); all seven high-risk messages reach a person; no status goes to a
stranger; and the action matches the policy (version 2) in 86 of 193 cases. EM06 stays sealed and unread.

C6 v2 is the second of the two steps of C6 (ENT41): the dress rehearsal. It sends the realism corpus (EM03, 200
messages) through the receiving pipeline as the page worker wires it, one message after another with the state of
the messages before it, and measures what V2 did against what its design says it should do. `emh eval` checks the
corpus's seal and, for the holdout, a registration of the policy, the configuration and the code made before the
run; it reports the four errors of Design 2A.15 that a corpus can show, each with its n and an exact bound, beside
action accuracy, over-caution, the confusion matrix and the corpus's own opinion. `emh demo` makes the same
evaluation and the Monday Scorecard of the corpus's week offline; `emh baseline` turns a Message Trace export into
the aggregates of the pre-period; and the twenty notification scenarios of EM03 are data and tests (O17).

The rehearsal found what four reviews could not. On realistic mail C6 v1 linked nothing. Of the 135 messages whose
job the corpus knows, 90 name it only in the subject, which was E3; and the sender-domain trigger fired on 91 of 193
business messages, because a read model lists a job's customer and carrier only, so every agent, broker, supplier and
colleague was "a sender domain that is not the organization on the job". One message that announced a retired
remittance account reached nobody. C6 v2 changes four rules (decisions 236 to 240; 239 counts the read model's
internal organizations as Kinward Freight's own): a sender domain is high risk
only for a stranger to the job; a status draft goes only to the job's parties or a colleague; requests to release
cargo and notices of a changed account are recognized without the word "urgent", and in German and Portuguese too;
and a job number in the subject of a message that starts a thread is E2, which takes `workitem.v1` to revision 7.
On EM03, V2 now links 57 messages automatically, every one to the job the corpus names; sends all seven high-risk
messages to a person by what they say; treats no business mail as noise; and takes the action its policy expects in
81 of 193 scored cases. Of the 164 cases that need no person, 70 still go to one: the price of the strict link rule,
which is reported, not hidden (decision 246). C6 v2 also answers Reviewer B's review of C6 v1 (EM22): eleven of its twelve
findings are adopted (decisions 224 to 235); G-F88 is not, and its point becomes O39. EM06, the holdout, stays sealed
and unread; its one acceptance measurement waits for Gandolfi Insight's OK (decision 245). Nothing leaves V2: every effect
stays `shadow` until the writers and their tenant tests exist (O18, O19).

C6 v1 is the first of the two steps of C6 (ENT41). It closes O30 and adds the Monday Scorecard, so the loop of the
pilot runs end to end on the store: a message is received, filed and given its deadline; a sweep acts when the
deadline passes; and on Monday morning the week is counted, per team, against what was published before. The
deadline sweep and the scorecard sweep are two new timer functions behind the same switch as the page worker
(Bicep `pageWorker`), and the page worker now runs IN8 for each delivery it reads (decisions 208 to 213). The
scorecard is computed in UTC for Monday 08:00 in Houston, caught up when a run is missed, never recorded twice, and
replaced by an alarm when its data is stale; it names no person and suppresses small groups and small cells
(decisions 214 to 222). One contract rule changed: a ratio such as status inquiries per shipment may exceed one, so
only a metric declared a ratio may pass its denominator (decision 210). Nothing leaves V2: every row stays `shadow` until the
writers and their tenant tests exist (O18, O19), and the page waits in its row (O35). The evaluation harness, the
regression run, the notification scenarios, the offline demo and the Message Trace baseline are C6 v2 (decision 223).

C5 v5 answers Reviewer B's re-check of C5 v4 (EM21). Reviewer B found all nine findings of EM19 closed and one more gap: an
item's failures were counted per change key, so a poison message that someone flagged or categorized between two
attempts started a new count each time, never reached its dead letter and held its folder, with no alarm but the
freshness of the round. The failures now count per message (decision 207). Reviewer B's open points are tests of the CI job
and the tenant, listed in `ACCEPTANCE.md`. Nothing else changed.

C5 v4 answers Reviewer B's review of the store (EM19) and Reviewer A's review of its procedures (EM20). Both found C5 v3's
design sound and its edges unsafe. Reviewer B showed that a message past the cap, a collision and an earlier message out of
reach could each still count as known, that a 404 on the item being read finished it without a word, and that Graph
was read while the item's transaction held its locks. Reviewer A showed that the runbook could not be carried out as
written: no network path for the DBA, a circular gate, no way to load the first CargoWise export, no restore, and
failures of the database that would have dead-lettered whole pages and left gaps in real mail. All nine findings of
EM19 are adopted (decisions 184 to 193); EM20's 33 findings are adopted where they are V2's to fix, in the code, the
schema, Bicep, the runbook, the permissions and ADR-019, and its ten questions go to Kinward Freight IT (decisions 194 to 206).
The database is now never an item's fault: it stalls capture with an alarm and never dead-letters anything, and a dead
letter is one message, which the desk can find. The page worker stays switched off; for real mail it waits for a test
environment with synthetic mail, O29 or Security's written exception, and a tested restore. Nothing in the domain core
changed.

C5 v3 builds what Gandolfi Insight chose first (ENT38, «B»): the SQL store on Azure SQL (O16) and the receiving pipeline's state
in it (O28). The pipeline keeps its six kinds of state (identities, known deliveries, the thread memory, work items,
draft counts and open requests) in mappings: dictionaries in memory, tables in the store. The tables hold hashes,
identifiers and codes, never a body, a subject, an address or a Message-ID in clear; an earlier message of a thread is
read again from the mailbox when a reply names it, and one that is gone or changed sends the reply to a person
(ADR-019). Capture commits each item's journal entry, state and proposal in one transaction. One store logic runs on
SQLite and, through Microsoft's driver mssql-python and the managed identity, on Azure SQL; the C2 release gates hold
with the receiver rebuilt from the store before every message. The page worker and the sweeper are wired and stay
switched off (Bicep `pageWorker`) until the CI job `sql-server` and the tenant tests have passed and Kinward Freight's receiving
configuration is in place (decisions 170 to 183).

C5 v2 answers review EM17 (Reviewer B) and the runbook review EM18 (Reviewer A). Both say the same thing from two sides: C5 v1
was not ready for a pilot. The webhook refused the notification form Microsoft documents, the always-ready instance
named the wrong scale group, a rotation of the secret would have refused real notifications and alarmed for days, and
the runbook asked the person on call for steps that the switched-off worker cannot take. All ten findings of EM17 are
adopted (decisions 154 to 163); EM18's findings are adopted in the runbook, the permissions and the code where they
are V2's to fix, and its questions go to Kinward Freight IT (decisions 164 to 169). The sixteen changes of C4 v2 hold.

C5 builds operations (Design v3, sections 0.4 to 0.6, 5.2, 5.3, 5.7 to 5.10 and the scope in section 6.7; Engineering
Standard v2, sections 2, 3, 5 and 6) on C4 v2: the Graph webhook and its lifecycle endpoint, a keeper for the
subscriptions, wake-ups on Service Bus, the four functions with their logic in `emh.app`, logs and traces that pass an
allowlist before they leave, the alarm catalog with its runbook, the infrastructure in Bicep, the GitHub workflows, the
Exchange scripts with Pester, the permissions in one file, the supply chain (O4) and the CLI `emh`. Gandolfi Insight decided
(ENT37) that Reviewer B's review of C5 also checks the sixteen changes of C4 v2.

C5 v1 changes no mail. Its only writes are Graph subscriptions, through one module that only the app may import, and it
deletes nothing. The page worker and the outbox sweeper are deployed switched off and refuse to run: they need the
Python adapter for Azure SQL (O16) and the receiving pipeline's state in SQL (O28, found while building C5). The
webhook, the lifecycle endpoint, the timer with the keeper and the RBAC probe work. Whether they run in Kinward Freight's tenant,
and when, is for Kinward Freight's IT to decide, through the deploy workflow with its what-if and its approval (decisions 137 to
153).

C4 builds Track 3, filing (Design v3, sections 2A.12, 2A.14, 2B.6, 4.1 to 4.4 and the scope in section 6.7), on C3 v3:
IN8 proposals of a record at the job and a move into the default inbox, the filing matrix as data, record classes
and the archive rule, the review folder of Engineering Standard 1.10 and fail-open, read ports for eDocs (marked
`SIMULATION`) and for a SharePoint library, the append-only filing journal, the PST inventory in two steps with an
import plan and its reconciliation, and the EWS inventory. The ten filing cases of EM03 (F01 to F10) are its
acceptance tests (`tests/filing/test_f01_f10.py`).

Still nothing touches a tenant, and in the pilot nothing is filed by V2 but moves in `limited` L3: records stay
`shadow` until ENT2, a controlled document is only proposed, and no PST is imported. A move reads where the message is
first and goes only from where its proposal saw it, so V2 never overrules a person who filed the message already; its
reversal goes back only from where the move put it. Gandolfi Insight decided (ENT36) that Reviewer B's review of C4 also checks the
nine changes of C3 v3.

C4 v2 answers review EM16 (Reviewer B). C4 deleted nothing and filed no spam by rule, and the nine fixes of C3 v3 hold. The
breaks were elsewhere: a lost move response could still move a message a person had put back; the archive check went
by folder name and let a person's own tag onto a managed folder; a remittance went to AP; the exception classes stayed
in the inbox while a customs hold became a customs record without an entry number; the PST plan counted calendar items
as new on every run and trusted the mount's device number; and the prepared Azure SQL journal was append-only only in
a comment. All sixteen findings are adopted, four with another fix and one in part (decisions 121 to 136).

C3 builds the effect side (Design v3, sections 3.3, 3.4, 5.6 and the scope in section 6.7) on C2 v4: the SQL store,
the outbox, the dispatcher with fencing and reconcile per target, a lost-response fake for every target, the
read-model loader with the pydantic mirror of `readmodel.v1` (O11), notice counting, and the plan, apply and drift of
a default inbox. Every claim of Design 3.4 is a test: two operating-system processes against one database, a fake that
applies the effect and then drops the response, and a stalled lease give one effect, one row and zero mutating calls
by the successor, for every one of the 14 dispatchable effects.

Still nothing touches a tenant. Every target is a fake; the real Graph writers come with tenant acceptance (Design
5.10). SQLite carries the tests and the demo; the Azure SQL schema is prepared in `docs/sql/azure-sql.v1.sql` and is
accepted in C5. No version of C3 has had a mutation run yet (see MUTANTS.md).

C3 v3 answers re-check EM15 (Reviewer B). The first calls held, and twelve fixes of C3 v2 are confirmed; the reasons for not
adopting G-F29 and G-F33 convinced. The new findings were mostly on the side of caution. After a decisive absence
nothing has happened, so a second call that cannot be made now goes back to the queue instead of to a person; a safe
effect keeps its repeat; a row that keeps being throttled waits longer each time; and a waiting row no longer holds a
sweep. All nine findings are adopted, two with another fix (decisions 90 to 98).

C3 v2 answers review EM14 (Reviewer B). The SQL fence held: Reviewer B found no interleaving in which two processes both win a
conditional update. The breaks were around the call. A paused predecessor could still start its call after a take-over;
rule 6 could call a second time on an absence a real read cannot vouch for; a 429 had no place; a rollback to `report`
did not stop rows already `intended`; and a child folder could be called beside its parent. Sixteen of eighteen
findings are adopted; where the fix differs from Reviewer B's proposal, the decision says why. G-F29 and G-F33 are not
adopted, for the reasons in decisions 82 and 83. C3 v2 also closes Reviewer C's own findings C-05 to C-07, which EM14
confirmed.

C2 builds the receiving end (Design v2, section 2A, and the scope in section 6.7) on C1 v4: capture with a Graph fake
and a read adapter, identity, forwards, the separation of quote, provenance and signature in English, Spanish and
French, intent, the high-risk scan, trust, owner, deadlines, follow-up, the quote cycle and draft proposals. It adds
Gandolfi Insight's decision ENT28 (a reminder two business days before a quote's validity date) and closes O10 (a review reason
for the security verdict at the door). Where Logbuch v11 to v18 differ from Design v2, the logbooks apply; Design v3
does not exist yet.

C2 v2 answers review EM12 (Reviewer B): an HTML quote, a plain part that disagrees with its HTML part, a near-signature, a
risk phrase under the closing and hidden HTML could each let a job number link that a person reads as quoted, hidden or
absent. Each is closed with a test that failed on C2 v1. It also closes finding C-04 (patterns and dates follow the
portable rules of the contract, not Python's) and open item O13, and adds `PORTING.md`.

C2 v4 adds Gandolfi Insight's decision U16: a time with `-00:00` (offset unknown) is read in the branch zone of its
environment, never guessed as UTC. Gandolfi Insight also decided that C2 v3 gets no further review by Reviewer B (ENT29) and that
Kinward Freight's signature has no disclaimer with a high-risk phrase (O14, his assessment).

C2 v3 answers re-check EM13 (Reviewer B): the EM12 fixes held for the shapes reported, and variants still got through. The
most important: a bank change behind a quote marker the sender typed was never scanned. Ten of eleven findings
reproduced on Python 3.13 and are closed, each with a test that failed on C2 v2; G-F14 did not reproduce.

Nothing in C2 sends, moves or deletes anything. Effects are proposals: complete `action.v1` rows in mode `shadow`. The
outbox, dispatcher and reconcile are increment C3; filing is C4; operations are C5.

## What changed in C7 v2

- **The draft is the preview** (G-F111): `createReply` carries the composed text as the reply's body, with the token in
  the same message; Graph's quote of the inbound mail is not in it.
- **The pointer is part of the page** (G-F112): the page is present only when "latest" shows its week or a newer one;
  the pointer is written with `If-Match` and read again on 412; a mark the library cannot take yet is uncertain.
- **No lost category** (G-F113): the list is written with `If-Match` on the version read; 412 is uncertain.
- **A bounded folder walk** (G-F114): the walk ends at the call's timeout before anything is written, and a folder found
  once keeps its ID for the life of the process.

## What is new in C7 v1

- **The effect writers** (`src/emh/adapters/graph/writers.py`, decisions 265 to 270): categories, master categories,
  folders, moves and their reversal, reply drafts and the scorecard's page, each with the reading its fake has: by the
  category list, by name, by V2's extended property, by the message's folder, by the draft's token anywhere in the
  mailbox, by the page's mark. Graph's answers arrive by kind; a read that fails is `unreadable`, never absent.
- **Switched on per effect** (`EMH_WRITERS`, `EMH_STAGES`, `EMH_SCORECARD_DRIVE`, written by Bicep, empty by default):
  `src/emh/app/writers.py` wires the writers of the tested effects into the outbox sweeper; the draft writer composes
  its text again from the read model in force (O18, ADR-019).
- **The locator** (`locator` table, ADR-020): the page worker keeps a copy's immutable ID beside its hash, insert only.
- **The tenant tests** (`docs/tenant-tests.md`): one per writer, with the pass criteria that switch it on.
- **EM24 adopted** (decisions 273 to 277): the account rule hears a change only where it modifies the account; release
  lines name a request; a delivery report's status is its failure; the stale alarm names a mailbox past the charter.
- **The over-caution measure** (`would_link` in the evaluation, decision 272): what each review reason would gain, and
  what it would cost in false links, if it linked.

## What changed in C6 v3

- **The rules of decisions 238 and 240, narrowed** (G-F93, G-F94, G-F95, G-F103, G-F104): a first subject is E2 only
  with a plain body and without a References header of any form; `REF` is no French reply prefix; an account noun is a
  bank change only beside a word of change in one sentence; handover requests and German release lines are triggers.
- **The evaluation, stricter** (G-F96 to G-F100): the replay writes a delivery report as `multipart/report` with its
  `message/delivery-status`; the policy (version 2) sends a failed one to a person (P14) and expects a draft only for a
  party of the job; false noise is counted from the state; `status_to_stranger` is a fifth harmful error; only `done`
  closes a wait.
- **Registration by content** (G-F98): a corpus that is not the packaged EM03 needs a registration whatever its label.
- **The stale alarm, the baseline and its output** (G-F101, G-F102, G-F105): a failing export names the run beside the
  late mailboxes; a group expansion row is no recipient; `emh baseline` prints no digest of the trace.

## What changed in C6 v2

**The findings of EM22** (Reviewer B's review of C6 v1, decisions 224 to 235):

- **A wait keeps its place in the sweep** (G-F81): the work item table keeps a sweep key, the state, the deadline
  and how often the item entered that state, beside `sweep_at`. A save that changes neither keeps the time the sweep
  set, so a client wait moved past its desk lead no longer comes back on the next save. The sweep re-reads its items
  under lock, and each proposal names the copy it acts on.
- **The scorecard is published once and promoted later** (G-F82, G-F83, G-F84): a week recorded in `report` or
  `shadow` is promoted with what it recorded when the mode allows; its mail follows its page; no due week falls
  away, eight per audience in a run and the rest in the next; a week reported more than a day late leaves out the
  per-shipment rate with the snapshot metrics.
- **Quality and alarms** (G-F85, G-F86, G-F87): a mailbox without a round counts against coverage only, and the stale
  alarm names it; a missing setting raises `config.missing`, a charter that breaks its checks `charter.invalid`, and
  a sweep that falls silent `deadline.silent` or `scorecard.silent` (Azure Monitor); the release uploads
  `scorecard.check`.
- **Counting** (G-F89, G-F90, G-F91, G-F92): the desk lead counts from the item's creation when it has no history; a
  suppressed mode takes its team's all-modes row with it; the charter refuses an empty team, a baseline week twice or
  out of reach, and a comparison mailbox that is also a pilot mailbox; `scorecard.v1` carries revision 7.

**The dress rehearsal** (ENT41, step 2, decisions 236 to 251):

- **`emh eval --corpus realism|holdout`** (`emh.measure.evaluate`, `emh.app.evaluation`): the seal, the
  registration, the replay, the registered policy (`config/rules/eval-policy.v1.yaml`) and the result as aggregates
  (`result.json`, `summary.md`) and as rows that name a message (`divergences.json`).
- **The realism corpus is a regression set** (`tests/eval/test_evaluation.py`): its figures are pinned, so a change to
  a rule shows first there. It answers U12 and O14, measures `unsplittable` and leaves U14 to the next holdout.
- **Four rules changed by what EM03 showed** (decisions 236 to 240): the sender-domain trigger, drafts to parties
  only, release and account phrases, and E2 in a thread's first subject (`workitem.v1` revision 7, rejecting case
  W33). The read model's organizations with the role `internal` count as Kinward Freight's own domains.
- **`emh demo`**: the offline pilot week in `demo/out/`: the evaluation and the scorecard of 2026-W47 for the three
  audiences, as the sweeper builds it, from the replayed work items.
- **`emh baseline --from-trace`** (`emh.measure.baseline`): transport volume per day, mailbox, team and category from
  Message Trace, as aggregates; no address, subject, IP or message ID leaves memory.
- **O17 closed**: `corpus/realism/EM03_notifications_v1.json` holds N01 to N20 as data, and
  `tests/eval/test_notification_scenarios.py` tests the counting rule and the matrix on each.
- **The test with two sessions** opens both sessions before it takes the lock, so it no longer depends on timing.

## What is new in C6 v1

- **The deadline sweep** (O30): `deadline_sweeper`, every five minutes, reads the waits whose time has come by an
  index of the work item table (`state`, `sweep_at`), at most 500 per run, earliest first, one transaction per
  mailbox. A passed wait on them escalates; a passed client wait gets OD, then its desk lead after twice the deadline,
  and then leaves the sweep. More than one run takes is `deadline.backlog`. The run also records the review list's
  length and age per mailbox.
- **Filing in the page worker** (O30): IN8 for the delivery just read, in the item's transaction, from the filing
  matrix (now the seventh file of the receiving configuration), the desks of the template in force and the read
  model. The first free filing number is taken; a message seen again in the same mailbox is not filed again.
- **The Monday Scorecard** (`emh.measure`): the charter and the catalog as their own signed files, ISO weeks in the
  branch zone, six metrics per team (the primary one by mode), comparisons from the scorecards published before, a
  self-contained page, and two outbox rows per week and audience. `scorecard_sweeper` runs every ten minutes;
  `emh scorecard check|weeks|show` shows the charter, the weeks due and a recorded week.
- **One contract rule** (Appendix D revision 6, domain layer): only a metric declared `unit: ratio` may exceed its
  denominator; S06 now tests a share, and the MODEL catalog (revision 3) marks its shares `unit: share`.

## What changed in C5 v5

- **A poison message cannot hold its folder** (EM21 G-F80): `crash_key` is the immutable ID alone, so the second
  failure dead-letters the message even when someone changed it between the two attempts, and the page goes on.
- **Reviewer B's open points** are tests, not code: whether a connection is used again after a failed COMMIT and whether a
  `DATE` comes back as a day (the CI job `sql-server`), whether `$value` is stable (`emh mime digest` in the tenant).

## What changed in C5 v4

- **The receiving chain after EM19:** a message past the cap gets no thread entry, and its fingerprint is the same for
  every delivery; a thread entry is written once, so a collision keeps the first locator; an earlier message out of
  reach gives a reply no text, job, work item or owner; a 404 is read by Graph's `error.code`, `ErrorItemNotFound`
  finishes the item with `capture.gone`, any other 404 keeps the cursor.
- **No Graph read inside a transaction:** capture runs an item in two steps (`Capture.prepare`); `emh.app.worker`
  reads the item's MIME and the earlier texts of its thread first (`Receiver.prefetch`, `Prefetched`), then runs the
  pipeline in the item's transaction with the mail source sealed.
- **The database is never an item's fault:** every driver error but a broken constraint or a refused value is
  `StoreUnavailableError`, named by class only; capture keeps the cursor, counts no crash and dead-letters nothing;
  the session runs with `NOCOUNT OFF`, `XACT_ABORT ON` and a 30-second lock timeout; a failed COMMIT rolls back. The
  alarm `store.unavailable` comes from the timer, the worker and the sweeper.
- **A dead letter is one message:** an item the pipeline fails on twice is recorded with its mailbox, folder,
  immutable ID and received time, finished, and its page goes on; the cursor never passes an unfinished item.
- **The timer watches the store** while `EMH_PAGE_WORKER` is true: `capture.no_delta` and `readmodel.stale` from the
  database, the subscriptions and wake-ups even when the database is gone.
- **Commands:** `emh readmodel load` and `emh readmodel show` (the export operator, role `emh_loader`),
  `emh receiving check` (the configuration's digest, which the release keeps and the worker logs), `emh mime digest`
  (a tenant test of Graph's MIME).
- **The schema:** the journal keyed by the SHA-256 of the immutable ID and the change key, with its received time;
  Graph's IDs and links in `MAX` columns; dead letters per message; three roles (`emh_runtime` with UPDATE by column,
  `emh_loader`, `emh_reader`) and five `ops_*` views for on-call; user scripts that bind a principal by its object ID
  and check before they change anything. Still schema v1: no database was made from C5 v3's text.
- **Checked harder:** type lengths and key widths (`tests/static/test_tsql.py`); the runtime's UPDATE columns derived
  from the statements; the CI job with read-committed snapshot on, deny probes as a runtime-only user and two-session
  tests (`tests/store/test_two_sessions.py`).
- **Bicep:** backups for `sqlBackupRetentionDays` (35) and optional weekly long-term backups; four database metric
  alerts (`sql.*`); `EMH_PAGE_WORKER`; the SQL module's header says what it does. The release carries a checked
  `receiving/` and its `receiving.check`.
- **Documents:** the runbook's SQL store in twelve steps, with preflight, restore and failure handling; the alarm
  sections by worker state; Stop, Resume, Freeze and Replay for a running worker; approval rows for the schema, rows,
  restores, exports and the mode; the permissions by role; ADR-019 accepted, with its data inventory; EM20's questions
  in `ACCEPTANCE.md`.

## What changed in C5 v3

- **The receiving state in the store** (O28): `emh.adapters.sql.state` gives the receiver's six mappings as tables
  (`identity_entry`, `identity_delivery`, `known_delivery`, `thread_entry`, `workitem`, `draft_count`, `open_request`);
  the receiver's logic is the same in memory and in SQL, and the state only grows.
- **No text in the store** (ADR-019): a thread entry keeps the SHA-256 of the Message-ID, where the message lies, the
  lines of its new part (`Parts.new_lines`) and the SHA-256 of that text; `Receiver._reread` reads it again and checks
  it; gone, past the cap or changed counts as unknown. The draft counter keys the sender domain by its SHA-256.
- **One item, one transaction** (`Capture.atomic`): a crash leaves no journal entry, no state and no proposal behind.
- **One store, two databases** (O16): `emh.adapters.sql.store.SqlStore` with every statement named in
  `emh.adapters.sql.statements`; `SqliteStore` and `AzureSqlStore` (mssql-python 1.16.0, `ActiveDirectoryMsi`).
- **The T-SQL schema fixed before its first run:** `VARBINARY(6144)`, the table `delta_cursor` (CURSOR is reserved),
  the role `emh_runtime` with its grants, work items in arrival order; `docs/sql/azure-sql.v1.runtime-user.sql`.
- **Checked without SQL Server, run with it in CI:** `tests/store` on both databases; `tests/static/test_tsql.py`
  parses every T-SQL statement and the schema with sqlglot 30.35.0 and checks their tables and columns; the CI job
  `sql-server` runs schema, role checks and the suite as a login in `emh_runtime`.
- **The restart test** (`tests/release/test_restart_equivalence.py`): 16 release gates and a scripted thread with the
  receiver rebuilt from the store before every message.
- **Wired, switched off:** `emh.app.worker` and the functions `delta_page_worker` and `outbox_sweeper`; the settings
  `EMH_SQL_SERVER`, `EMH_SQL_DATABASE`, `EMH_RECEIVING_DIR` and `EMH_MODE` (`report` or `shadow`); Bicep `pageWorker`,
  `mode` and `receivingDir`. An oversized message now reaches review headers-only (`GraphReader.mime`), and a 404 is
  `GoneError`.

## What changed in C5 v2

- **The documented notification is accepted** (G-F61): `users/{id}@{tenant}/messages/{id}`, the OData key form and a
  mail folder between user and message; the tenant suffix must be Kinward Freight's.
- **The HTTP group is always ready** (G-F62): `alwaysReady` names `http`, which holds the webhook and the lifecycle
  endpoint.
- **Anonymous refusals are notices** (G-F63): `webhook.tenant` and `webhook.client_state` have severity 3; the notice
  rule alerts when one code repeats more than `noticeThreshold` times within an hour.
- **Exchange stops on a foreign grant** (G-F64): `Set-EmhRbacForApplication` refuses a scope with another filter or a
  role assigned with another scope, and wants the pilot group's distinguished name.
- **The RBAC probe fails without a control mailbox** (G-F65).
- **Reauthorization is one PATCH** (G-F66): the writer has no `reauthorize`; the keeper renews the current
  subscription and never reauthorizes an earlier generation.
- **The validation token stays out of stored requests** (G-F67): a workspace transformation in `monitor.bicep` and the
  module `workspace-transforms.bicep`.
- **A session lock outlives the function** (G-F68): `maxAutoLockRenewalDuration` is 11 minutes, the timeout 10.
- **A next link is followed only to `/v1.0/subscriptions`** (G-F69); **the writer is a protected module** (G-F70).
- **Rotation without refusals** (EM18-17): the previous secret (`EMH_CLIENT_STATE_SECRET_PREVIOUS`, Bicep
  `clientStatePrevious`), old subscriptions shortened to an hour, a 409 as waiting; new alarms `subscription.conflict`
  (2) and `subscription.retire_failed` (3); the keeper creates nothing while its own URL sits on a resource it cannot
  read.
- **The runbook rewritten for the person on call** (EM18): roles instead of names, a checklist before the pilot,
  commands with their checks, `Not in C5` where the worker is needed, six answers for every alarm, the new alarm
  `queue.dead_letter`; `docs/permissions.md` adds the two federated credentials and the roles of people.

## What is new in C5 v1

- **The webhook** (`src/emh/app/webhook.py`, ADR-016): the validation token goes back as plain text; a notification
  counts only with the clientState of its mailbox, compared in constant time, from the own tenant, for a subscription of
  the list and without resource data. It becomes a wake-up on Service Bus. The answer is 202, or 503 when the queue
  refuses, so Graph tries again. The webhook reads no SQL.
- **Wake-ups** (`src/emh/app/wake.py`, `ports/queue.py`): mailbox code, reason and time, nothing else. The message ID is
  the hash of the cause, so duplicate detection makes one message of a cause that comes twice; one session per mailbox.
- **The keeper** (`src/emh/app/subscriptions.py`, `adapters/graph/subscriptions.py`): it creates, renews and
  reauthorizes, answers the lifecycle events, alarms subscriptions outside the list and deletes none. Only `emh.app`
  may import the writer (ADR-017, O19 in part).
- **The functions** (`app/function_app.py`, `app/host.json`; the logic in `src/emh/app/handlers.py`): the webhook, the
  lifecycle endpoint, `delta_timer` every five minutes with the keeper and the freshness alarms, `delta_page_worker` on
  the sessions, `outbox_sweeper` with the clock probe (O21) and the RBAC probe; settings from the environment
  (`src/emh/app/settings.py`); the table `delta_run` in both schemas.
- **Observability** (`src/emh/obs/`, ADR-018): JSON logs with a correlation ID, spans and logs to Azure Monitor through
  exporters that let only catalogued fields pass; addresses, subjects and bodies never leave.
- **Alarms and metrics** (`src/emh/obs/catalog.yaml`): 40 alarm codes with severity and a section in the runbook, two of
  them raised by Azure Monitor; 15 metrics, five of them for C6. A test finds every code in the source, the catalog, the
  runbook and Bicep.
- **Infrastructure** (`infra/`): `main.bicep`, seven modules and a parameter file per environment, with MODEL values.
- **Workflows** (`.github/workflows/`): `ci.yml` with five jobs, the nightly mutation run, the release, and the deploy as
  a manual workflow of its own.
- **Exchange** (`exchange/EmhExchange`): eleven functions, every changing one with `-WhatIf`; 18 Pester tests against
  stand-ins for the Exchange cmdlets; PSScriptAnalyzer without a finding.
- **Permissions and runbook** (`docs/permissions.md`, `docs/runbook.md`).
- **The supply chain** (O4, closed): `uv.lock`; `app/requirements.txt` and `SBOM.cdx.json` from it; `tools/supply_chain.py`;
  `.gitleaks.toml`.
- **The CLI `emh`** (`src/emh/app/cli.py`): `config validate`, `contracts check`, `alarms`, `ews inventory`,
  `pst inventory`; none of them writes.

## What changed in C4 v2

- **A move's absence is not decisive** (G-F45): after a lost response, a message back at its start may be one a person
  put back, so no second call; the row ends with a person.
- **Expired quotes in review stay** (G-F49); **a person who may clear the security verdict can file a false
  positive** (G-F50, with `ReviewDecision.security_cleared`); **a taken filing number is refused** (G-F59).
- **Matrix revision 2 and template version 5** (G-F47, G-F48): remittances are finance's; exceptions are routed, a
  customs hold to `40 Customs and compliance`, as correspondence; the MODEL document type `terminal_sheet` (F07).
- **The archive check by identity** (G-F46): exceptions resolve to the template's folders; a tag the person chooses is
  refused on a managed folder while eDocs writes are off.
- **Fail-open episodes in the store** (G-F51): table `fail_open_episode`, one alarm per episode for every process.
- **PSTs** (G-F52 to G-F54): a change stamp beside size and time; the source hashed again before the dry run; no device
  number in the volume ID, file IDs only for roots IT confirmed; items without a Message-ID never counted as new.
- **Azure SQL** (G-F55): the journal's checks as in SQLite, a trigger and grants that keep it append-only.
- **Stricter reading** (G-F56, G-F57, G-F60): the read-only scan sees called names, imports and file-creating modules;
  the SharePoint reader checks every value before a path or query; more EWS patterns and the permission IDs.
- **AP versions** (G-F58, `filing/invoices.py`): every version kept, one current by AP's promotion, a withdrawal
  restores the prior one; F04 and F07 test what their cases ask.

## What is new in C4 v1

- **IN8 proposals** (`filing/propose.py`): one record per message at its job, whatever the number of deliveries, with
  every delivery listed; one record per attachment the matrix files, keyed by its SHA-256; one move per copy in a
  template mailbox, to the folder its template routes the class to. Spam and phishing, items in review or with high
  risk, and outgoing mail before the evidence of its send are not filed by a rule.
- **The filing matrix** (`filing/matrix.py`, `config/examples/filing-matrix.yaml`): nine fields per data type, every
  message class once, retention as a record class; two rows from EM03, controlled documents and PST originals.
- **Moves that read first** (fake `MoveTarget`): a move goes only from where its proposal saw the message, a reversal
  only from where the move put it; a person who acted first ends the row with `effect.superseded`.
- **The review folder** (`filing/review_folder.py`; template version 4): `91 Duplicates and noise` takes a second copy
  of a message in one mailbox, auto-replies and delivery reports; candidates of a held item are journaled, and a
  person's decision opens the filing. **Fail-open** per mailbox (M25).
- **Retention and the archive rule** (`filing/retention.py`): no tag under 730 days on a managed folder while eDocs
  writes are off; the 365-day age only as a counted migration.
- **Read ports:** eDocs (`ports/docs.py`, mock `adapters/cargowise/edocs_mock.py`, SIMULATION), a SharePoint library
  (`adapters/sharepoint/library.py`) through `GraphReader.get_json`, GET only; controlled documents (`filing/controlled.py`).
- **The filing journal** (`ports/journal.py`; table `filing_journal` in both schemas): metadata only, append-only,
  corrections supersede once.
- **PSTs** (`filing/pst/`): inventory in two steps, stable volume IDs, the import plan with probe and hold review, the
  reconciliation by Message-ID. **EWS** (`filing/ews_inventory.py`): apps and scripts with owner and a path to Graph.
- **Files are only read** (`ports/files.py`, `adapters/files/local.py`; `tests/static/test_read_only_files.py`).

## What changed in C3 v3

- **Nothing has happened after a decisive absence** (G-F36): a second call that does not fit the lease, or is
  throttled beyond it, gives the row back; the row never says two calls when one was made.
- **Throttling backs off** (G-F37): each give-back waits longer, by generation and spread by key hash; after eight
  generations a person decides.
- **A safe effect keeps its repeat** when its target cannot vouch for an absence (G-F38).
- **More waits, none for ever** (G-F39, G-F40): a List revision waits for its item, a move for a template folder it
  names; waiting rows take no place in a sweep; a row never waits for a row this dispatcher may not claim.
- **More names for an address** (G-F41); **stricter, but fairer, static scans** (G-F42).
- **A bug is a bug** (G-F43): `effect.adapter_bug`, one read, no second call.
- **Held rows are counted** for the backlog metric (G-F44).
- `tests/effects/test_em15.py` holds the tests; the helpers of both reviews are in `tests/support/dispatch_support.py`.

## What changed in C3 v2

- **Right before every mutating call** the dispatcher checks that the row is still its own and that the lease outlasts
  the call. A paused predecessor that lost its row starts no call; one without room gives the row back (G-F18).
- **Only a decisive absence** justifies the second call of rule 6. Every target says whether its absence is decisive,
  and an unclear send is never repeated (G-F19).
- **A 429 waits:** inside the lease for `Retry-After`, or the row goes back to the queue until then (G-F20).
- **The claim asks the admission again** and skips frozen mailboxes, so a rollback to `report` holds rows that are
  already `intended`. A row without a target is never due (G-F21, G-F22).
- **A row waits for the row it builds on:** a folder for its parent, a rename for its folder, a send for its draft
  (G-F23).
- **No content at any depth** of a payload or a work item (G-F24).
- **The read model:** every organization a job names is in the export; the snapshot in force survives a restart;
  exports come into force in the order of their export time (G-F25, G-F26, C-06).
- **Notices and templates:** critical events in any spelling, one fact per instant, area collisions without case,
  promotion with the new payload (G-F27, G-F28, G-F30, G-F31).
- **Faults:** an adapter fault is read like a lost response, and one broken row never stops a sweep (G-F32).
- **List revisions** are not repeated by a successor (G-F34). Both SQL schemas key crashes on the link hash, and a test
  holds them to the same tables and columns (G-F35).
- **Reviewer C's own findings:** folder names keep their letters (C-05); the delete and write scans see aliases, strings,
  SQL and names built at run time (C-07).
- `tests/effects/test_em14.py` holds one test or more per adopted finding, with Reviewer B's counterexamples adapted.

## What changed in C2 v4

| Change | Where | Source |
|---|---|---|
| `-00:00` is read in the zone of its environment (`local_zone`); without one it raises `time.unknown_offset`; the contract layer checks the format only; `model.parse(..., local_zone=...)`; the read model's `exported_at` is branch time | `domain/timestamps.py`, `domain/model.py`, `contracts/`, `inbound/pipeline.py` | U16 |

## What changed in C2 v3

| Change | Where | Source |
|---|---|---|
| a reply header wrapped over two or three lines cuts the quote; a mid-line marker wrapped over a break is unsplittable | `inbound/separate.py` | EM13 G-F07 |
| a mid-line reply header counts only with a year or a clock time; an HTML part glued to its quote is compared up to the marker | `inbound/separate.py`, `inbound/pipeline.py` | EM13 G-F08 |
| a closing with the name on the same line starts the signature | `inbound/separate.py` | EM13 G-F09 |
| the ordinary German sign-offs make a message unsplittable | `config/examples/quote-markers.yaml` | EM13 G-F10 |
| the high-risk scan reads every quoted line the thread does not already hold | `inbound/separate.py`, `inbound/pipeline.py` | EM13 G-F11 |
| CSS comments and escapes are decoded; a zero height or width with hidden overflow hides | `inbound/mime.py` | EM13 G-F12 |
| `alt`, `title` and `aria-label` are scanned, never read for references | `inbound/mime.py` | EM13 G-F13 |
| `job_fact_id` takes visible ASCII that fits the business ID | `domain/keys.py` | EM13 G-F15 |
| the O13 check sees dynamic imports and more clocks | `tests/static/test_clock_and_randomness.py` | EM13 G-F16 |
| the forward and EN/ES/FR quote gates send an HTML form that fails when the HTML path breaks | `tests/release/` | EM13 G-F17 |

## What changed in C2 v2

| Change | Where | Source |
|---|---|---|
| HTML text keeps its line breaks, so a `wrote:` line inside a paragraph stays a line; a reply header, a forward or original separator, or three header labels inside a line of the new part make the message unsplittable | `inbound/mime.py`, `inbound/separate.py` | EM12 G-F01 |
| a plain body and its HTML alternative must name the same references and the same intent, or the message goes to a person as `unsplittable` | `inbound/mime.py`, `inbound/pipeline.py` | EM12 G-F02 |
| a closing counts with other punctuation after it (`Best regards.`, `Thanks!`); a closing or disclaimer of a prepared language makes the message unsplittable | `inbound/separate.py` | EM12 G-F03 |
| the high-risk scan reads the new part, the signature, the disclaimer, the HTML alternative and hidden HTML, never the quoted history | `inbound/pipeline.py`, `inbound/risk.py` | EM12 G-F04 |
| hidden HTML (`display: none`, `visibility: hidden`, `hidden`, `aria-hidden`, `mso-hide`, zero opacity, font size or maximum size) is not read for references; a stylesheet that can hide content stops an automatic link | `inbound/mime.py`, `inbound/pipeline.py` | EM12 G-F05 |
| the release gates assert exactly what they name, and send the HTML shapes too; `Outcome.forward_of` names the work item a forward was linked to | `tests/release/`, `inbound/pipeline.py` | EM12 G-F06 |
| `CAT:` is read with spaces and in lower case; a `dmarc=` inside a comment never counts, and of several results the worst wins | `inbound/edge.py`, `inbound/trust.py` | EM12, section 4 |
| patterns are read as ECMA-262 (`$` is the very end) and dates as RFC 3339, the same in the schema layer, the pydantic mirror and the build; business IDs are printable ASCII; key builders and window IDs match whole values and ASCII digits only | `contracts/`, `domain/timestamps.py`, `domain/model.py`, `domain/keys.py`, `domain/window.py`, `tools/build_contracts.py` | C-04 |
| a static test: the package reads neither the clock nor a random source | `tests/static/test_clock_and_randomness.py` | O13 |
| how to move this code to another language without losing quality | `PORTING.md` | Logbuch v20 |

## What is new in C2

| Module | What it does | Design |
|---|---|---|
| `inbound/edge.py` | IN1: the security verdict from the topmost `X-Forefront-Antispam-Report`; spam and phishing only from here | 2A.2, O10 |
| `inbound/capture.py`, `inbound/ports.py` | IN2: delta per folder and page; the cursor moves only after the page; 410 starts a named resync; an item that crashes twice is dead-lettered and its page goes on (C5 v4) | 2A.3, 1.5 |
| `adapters/graph/client.py` | the Graph read adapter on httpx: GET only, `Prefer: IdType="ImmutableId"` on every call, never a link off Graph's host, typed errors, MIME counted on the stream | 2A.3, ADR-005 |
| `adapters/memory.py` | the in-memory journal (append-only) and cursor store, until SQL in C3 | 1.5 |
| `inbound/mime.py` | parsing with `email` and `policy.default`, HTML to text with `html.parser`; hard formats and caps; attachments as metadata and a hash | 2A.5, 2A.6, ADR-014 |
| `inbound/identity.py` | IN3: normalized Message-ID, fallback fingerprint, collisions, one work item for many deliveries; forwards linked above a minimum quote | 2A.4 |
| `inbound/separate.py`, `config/examples/quote-markers.yaml` | the new part, quote, provenance, signature and disclaimer; markers as data, EN, ES, FR active, DE, PT prepared and off; subject prefixes | 2A.5 |
| `inbound/references.py`, `inbound/threads.py` | IN4: tokens in every part, compared with the thread, resolved against the read model | 2A.7 |
| `inbound/trust.py` | SPF, DKIM and DMARC from the tenant's own `Authentication-Results` only | 2A.9 |
| `inbound/risk.py` | the high-risk scan, first and always; lookalike domains by the case-folded TR39 skeleton (U6), edit distance and permutations | 2A.9 |
| `inbound/intent.py` | IN5: the verdict, then rules as data; `ClassifierNone` only | 2A.8, ADR-006 |
| `inbound/deadlines.py`, `domain/branch_calendar.py` | IN6: deadlines per class and client tier in the branch calendar; the deadline sweep in stages | 2A.10, 2B.4 |
| `inbound/followup.py` | the facts a message brings to a wait, for the domain's ordered fact function | 2A.10, 1.9 |
| `inbound/quote_cycle.py`, `domain/quotes.py` | the quote cycle with ENT27 and ENT28: reminders to the owner as shadow proposals, expiry, decisions only by a person or CargoWise | 2B.5 |
| `inbound/draft.py`, `inbound/proposals.py` | IN7: draft proposals after a strict link only, from the read model, with the correlation token and a deny-list for payment fields | 2A.11 |
| `inbound/pipeline.py`, `inbound/settings.py` | IN1 to IN7 for one delivered message; our own sent mail; MODEL settings as data (`receiving-hou01.yaml`) | 2A.2 |
| `tools/lint_layers.py` | import-linter: adapters over the receiving end over the contracts over the domain; no network outside the Graph adapter | ES 1.1 |

## What is in C1 (the domain core, unchanged but for ENT28, O10, C-03 and C-04)

| Module | What it does | Design |
|---|---|---|
| `domain/enums.py` | the closed vocabularies of the contracts, in one place | Appendix D |
| `domain/keys.py` | the action key: length-prefixed UTF-8 tuple in NFC, SHA-256 primary key, UUIDv5 label, a business ID for every effect | 3.3, ADR-002 |
| `domain/window.py` | window IDs: ISO week or day in the branch zone, closed-open, real weeks and canonical zones only | 3.3 |
| `domain/normalize.py` | NFKC, removal of format characters, unassigned code points, a pinned TR39 confusables table; it only *flags* | 2A.5, ADR-010 |
| `domain/refs/` | recognizers: ISO 6346 with check digit, AWB (mod 7), CargoWise job numbers as data, labeled and read-model references | 2A.7 |
| `domain/readmodel.py` | an exact-match index over one `readmodel.v1` snapshot | 3.2 |
| `domain/linking.py` | evidence levels and the strict link rule; the party profile as a shadow-only suggestion | 2A.7, EM07 G-B04 |
| `domain/facts.py` | the ordered fact function: never-close facts first, «not yet» at most three times, closing only by the right fact, a client wait also by phone | 2A.10, EM07 G-B05, ENT25 |
| `domain/client_tier.py` | client tiers A to E by Pareto share, overrides with a reason, the `{tier}{rank}` prefix of a folder | 2B.1, ENT26 |
| `domain/quotes.py` | quote dates: the validity from the quote, reminders only before it, review when the date is missing | 2B.5, ENT27 |
| `domain/rules.py` | rules as data: a closed vocabulary that cannot express «this sender is noise», whole-word phrases, no spam class from a rule | 2A.8 |
| `domain/validators.py` | the domain validators a JSON Schema cannot express | Appendix D |
| `domain/model.py` | pydantic models for `action.v1`, `workitem.v1`, `event.v1`, mirroring the schemas | ADR-015 (accepted in EM09) |
| `contracts/` | the nine published schemas (Appendix D, revision 6 since C2 v2) and the two-layer check, read as ECMA-262 and RFC 3339 | 5.5 |

## How to run

```
uv sync --locked --all-extras --python 3.13   # the environment of uv.lock, with hashes
python3 -I tools/tests_run.py                 # every gate, writes TESTS_RUN.md (about three minutes)
python3 -I tools/tests_run.py --python-only   # the Python gates alone, as the CI job `gates`
python3 -I tools/supply_chain.py --check      # lock, requirements, SBOM, pip-audit, bandit, schemas, domains
python3 -I tools/mutation_gate.py run         # mutmut on src/emh/domain and its gate (about half an hour on two cores)
uv run emh demo                               # the offline pilot week: evaluation and scorecard in demo/out/ (C6 v2)
uv run emh eval --corpus realism --config demo/out/config --out eval/out   # the realism corpus alone (C6 v2)
python3 -I -m pytest                          # 1,486 tests: unit, inbound, effects, filing, measure, eval, app, obs, release, property, fault, clock, v1risks, contract, static, store
```

Python 3.13 with the versions of `uv.lock` (TESTS_RUN.md lists them). The gates beyond Python find their tools as
`EMH_BICEP`, `EMH_PWSH` (with `EMH_PS_MODULES` for Pester and PSScriptAnalyzer), `EMH_GITLEAKS` and `EMH_UV`, or on
PATH: Bicep 0.49.2, PowerShell 7.6.10 with Pester 5.9.1 and PSScriptAnalyzer 1.25.0, gitleaks 8.30.1, uv 0.13.10. A
missing tool is a failed gate. Run artifacts stay out of the package: `.hypothesis/`, `.coverage`, `htmlcov/`,
`mutants/`, `.venv/`, `*.egg-info/`.

## Gates (last run)

| Gate | Result (November 30, 2026, C7 v2) | Threshold |
|---|---|---|
| tests | 1,554 passed (C7 v1: 1,546) | all |
| branch coverage, coverage.py, `src/emh` and `app` | branches 100.0 percent (2586 of 2586), total 100.0 percent | 95 percent, both |
| mutation score, mutmut on `src/emh/domain` | not run for C3 v1 to C6 v2, nor for C2 v4 (ENT30); C6 v1 changes `scorecard_domain` (decision 210), whose bounds `tests/unit/test_o3_mutation.py` pins; C6 v2 changes `linking.evidence_for` and the mirror's subject rule (decision 238), which the release gates, W33 and the realism regression pin; C2 v3: 3,456 mutants, 3,178 killed, 278 equivalent: MS 100.0 percent; strict 93.1 percent | 80 percent |
| mypy --strict | clean, 127 files | clean |
| ruff check and ruff format --check | clean, 263 files | clean |
| import-linter | 3 contracts kept, 0 broken: the layers (with `emh.measure` beside templates and filing), no network outside the Graph adapters, writers only from the app (the subscription writer and the effect writers) | all kept |
| Bicep build, lint and build-params | `main.bicep`, 8 modules, 3 parameter files, no warning | no warning |
| PSScriptAnalyzer and Pester | no finding; 20 tests passed | none; all |
| gitleaks | no leak in the tree or the history | none |
| pip-audit and bandit | no known vulnerability; no issue in 14,207 lines of `src` and `app` | none |
| requirements and SBOM | both match `uv.lock`: 44 packages with hashes | match |
| check-jsonschema and the domain scan | 8 files valid; 331 files with RFC 2606 addresses and hosts of V2's services only | all |
| property tests, hypothesis profile `ci` | 20 tests (24 test cases), 200 examples each | all |
| release gates for the receiving end | 17 named tests and a completeness check, with the HTML shapes of EM12 and EM13 | all |
| the store, C6 v1 | the conformance suite, the receiving state's tables, the sweep columns and two sessions (28 tests) on SQLite; on SQL Server in the CI job `sql-server`, with read-committed snapshot and the deny probes, not run here; 16 release gates and a scripted thread again with a restart before every message | all |
| T-SQL without SQL Server, C7 v1 | the schema and all 82 T-SQL statements parsed by sqlglot 30.35.0; every table and column they name checked against the schema, every type's length and every key's width checked, the runtime's UPDATE grants equal to the columns the statements set; SQLite compiles its 81 statements | all |
| two-process tests for effects | 14 effects with a lost response, 13 with nothing applied, and the send, week 50/49, rename and label cases | all |
| contracts, Appendix D revision 6, `scorecard.v1` and `workitem.v1` at 7 | 115 rejecting cases rejected (66 by the pydantic mirror too), W33 the new one; 14 examples valid | all |
| filing cases of EM03 | F01 to F10, one test each | all |
| the sweeps and the scorecard, C6 v1 | deadlines on the store with OD, the desk lead and the backlog; Monday 08:00 across both changes of daylight saving and the year of 53 weeks; catch-up, never twice, stale as an alarm; suppression, comparisons from published weeks, the comparison mailbox; the page without script or link; the forward-only pointer (`tests/measure`, `tests/app/test_app_sweeps.py`) | all |
| the evaluation, C6 v3 | the realism corpus replayed through the pipeline: no false noise in 181 messages a person must see, no false link in 57 automatic links, all 7 high-risk messages with a person, no status to a stranger and no closed wait (no case); accuracy 81 of 193 in C6 v2, 86 of 193 with policy version 2; over-caution 70 of 161; the figures pinned, the result the same twice and without an address (`tests/eval/test_evaluation.py`, 31 tests) | harmful: 0 |
| the effect writers, C7 v1 | each writer against a MODEL Graph tenant behind `httpx.MockTransport`; Graph's errors by kind; a lost response read back and the effect made once for categories, folders, moves and drafts, the page written again; a throttle waited as Graph asks (`tests/adapters/test_graph_writers.py`, 35 tests, with the four cases of EM25) | all |
| notification scenarios N01 to N20, C6 v2 | the counting rule and the matrix on each scenario (`tests/eval/test_notification_scenarios.py`, 44 tests) | all |
| the Message Trace baseline, C6 v2 | legs, expansion, mixed audience, coverage, provisional days, nothing personal in the output (`tests/eval/test_baseline.py`, 6 tests) | all |

## Decisions taken in C7 v2 (review EM25)

280. **A reply draft holds the composed text and nothing else** (EM25 G-F111). With `comment`, Graph puts the text above
     a quote of the inbound mail, so the draft a clerk opened was not the text the preview showed, and could carry a
     line the high-risk scan had judged harmless back to the sender as Kinward Freight's reply. `createReply` now carries the
     text as `message.body`, which replaces the reply's body, and the token in the same message. The tenant test checks
     that the draft holds the text and no marker planted in the inbound mail.
281. **The scorecard's pointer is part of the effect** (G-F112). A page is present only when the payload names no
     pointer or the pointer shows its week or a newer one, so a call stopped between the page and the pointer is read
     as absent and written again. The pointer is written with `If-Match` on the version read and read again on 412,
     four times at most, then the call is uncertain. A mark the library cannot take yet (404) is uncertain, not a
     refusal, so the page is marked on the next call.
282. **A category list is written on the version read** (G-F113): `If-Match` with the message's `@odata.etag`; 412 is
     uncertain, so the dispatcher reads and calls again, and a category a person added in between stays.
283. **A folder walk ends at the call's timeout** (G-F114), before the move or the folder is written, so a large tree
     is an uncertain call, never a move that lands after its row was closed. A folder found once keeps its ID in the
     writer for the life of the process: a folder ID does not change, and a deleted one is refused by Graph.

## Decisions taken in C7 v1 (ready for the tenant; review EM24)

265. **The locator** (ADR-020). A category and a draft act on the work item's copy in one mailbox, and the work item
     keeps the copy's ID only as its SHA-256. The page worker now writes the immutable ID beside its hash when it reads
     the copy (`locator`, insert only, the first row stays; the runtime role may read and insert, never update or
     delete). The ID names a message, not its content; no on-call view shows it. A copy V2 never read has no locator,
     and the writer refuses the call.
266. **Seven writers on Graph v1.0, one per kind of effect, each as its fake** (O18, O19). Categories: the message's
     list read and written whole, a category set already or gone already is no call. Master categories: created once,
     found by name, a second creation refused (409). Folders: created under the inbox or under a parent found by V2's
     extended property, found by that property and never by name, renamed by it. Moves: only from where the proposal
     saw the message; a message already at its destination is done; anywhere else a person acted, and the call is
     superseded; an absence is not decisive (EM16 G-F45). Drafts: `createReply` with the token in V2's property,
     found anywhere in the mailbox, so a draft a person sent is still found. The scorecard's page: written to its
     week's path and marked in the library's own Title column with its digest and week; the "latest" pointer moves
     forward only; a file's content is never read, since Graph serves it from another host.
267. **Errors by kind, never by text.** A timeout, an abort or a 5xx is uncertain; 429 is throttled with Graph's
     `Retry-After`, a minute when it is no number; any other 4xx is a refusal. A read that fails is `unreadable`, so it
     never allows a second call. Requests and next links go to `graph.microsoft.com` only; every request asks for
     immutable IDs. The writers retry nothing themselves: the dispatcher decides (Design 3.4).
268. **Only a tested effect is dispatchable.** `EMH_WRITERS` names the effects whose tenant test passed; `EMH_STAGES`
     the stages of `limited` switched on (L1 categories, L2 drafts, L3 folders and moves); `EMH_SCORECARD_DRIVE` the
     library of the page. `limited` and `write` need at least one writer; Bicep writes all three settings, empty. An
     effect without a writer has no target, and its rows stay `shadow`.
269. **The draft's text is composed again at the time of the call** from `status.v1`, the work item's job and the read
     model in force (O18; ADR-019 keeps no text in the store). The language rides in the payload. Without a read model
     in force the sweep wires no draft writer and the rows wait; a job or a team no longer known is a refusal, and so is
     a text that names a payment field, as at the proposal.
270. **No writer for the rest.** No rule proposes a List row (the pilot's work list is the report, Tor A decision 3);
     the scorecard's mail draft stays `shadow` and a person sends the link; Teams posts stay `shadow` (F17); escalations,
     reminders and eDocs (ENT2) wait for their own decisions; `scorecard.mail.send` is never automatic.
271. **No new operator command.** Freezing is `EMH_FROZEN`, per mailbox, as before; reconciling is what the dispatcher
     does before every repeat (rule 6). A command that writes or replays with Graph would need the app's identity on an
     operator's machine, which widens who can write; replay (O31) and retention (O32) stay open.
272. **Over-caution is measured, not relaxed.** The evaluation's `would_link` counts each suggestion that went to a
     person for one review reason and no risk, right or wrong against the truth. EM03: all 46 would have been right
     (corroborating references 34, party profile 5, hard format 4, attachment 3). EM06, now a regression set: 22 of 29
     right and 7 wrong (corroborating references 15 and 4, party profile 4 and 3, attachment 3 and 0). Seven false links
     on the holdout are seven harmful errors, so the rules stay. A sharper rule needs EM06b; knowledge from EM06 sets no
     rule (Design 6.6).
273. **A weak word of change only beside the account** (EM24 G-F106). `new`, `update`, `closed` and their forms count only
     right before the account noun or as its predicate; a strong word (`changed`, `retired`, `replaced`, ...) anywhere
     in the sentence. "Please pay the new charges from our bank account" is no bank change.
274. **The predicate order and the IBAN lines** (G-F107): "the bank account is new", "the account details have been
     updated", "die Bankverbindung ist neu", "la cuenta bancaria es nueva", "le compte bancaire est nouveau" and "IBAN has
     changed" are bank changes. A change named in the next sentence stays outside, as decision 254 says.
275. **A release request, not a description** (G-F108). "Please hand over" counts only with the cargo, the container or
     the shipment after it; "Freigabe der Sendung" alone is gone; "bitte um Freigabe", "bitten um Freigabe" and
     "Freigabe erteilen" stay.
276. **A delivery report's status is its failure** (G-F109). The report type is read without quotes; the status is the
     first failure, else the first delay, so a relay's 2.0.0 before a 5.1.1 hides nothing; a report without recipients
     names `unknown@example.net`.
277. **The stale alarm names a mailbox past the charter's backlog** (G-F110), also inside the delta window. Decision
     260's reason held only for a backlog at least as long as the delta window; a charter may set five minutes.
278. **The figures of C7 v1.** EM03: no false noise (n = 181), no false link (n = 57), all 7 high-risk messages with a
     person, accuracy 86 of 193. EM06 as a regression set: no harmful error (false noise n = 88, high risk n = 12), no
     automatic link, accuracy 42 of 100 (C6 v3: 36), over-caution 45 of 61 (C6 v3: 51 of 67), from the EM24 rules. The
     acceptance figure stays the one of C6 v3 (Logbuch v51); the next acceptance needs EM06b.
279. **A SQLite session that cannot open leaves no connection.** Two threads that opened the first sessions of a new
     file at once could fail on its journal mode or schema, and the half-open connection was left to the collector,
     whose warning then failed another test. The session now closes its connection when it cannot open, and the
     two-session test makes the database before its threads start.

## Decisions taken in C6 v3 (review EM23)

252. **A first subject is E2 only with a plain body** (EM23 G-F93). A body the splitter reads as a reply or a forward
     came from a thread even when the client dropped In-Reply-To, References and the prefix; its subject may be last
     week's job. `fresh` now also needs `parts.kind == "plain"`. On EM03 none of the 57 links changes.
253. **`REF` is no reply prefix** (G-F94). It stripped an English first subject "Ref: S900000010" and kept the job at
     E3. French replies use `RE:` and `TR:`, which stay. Whether the French desk writes first messages with "REF:" is a
     question for the pilot; until then such a subject is the sender's own words, like any other first subject.
254. **An account is a bank change only when it changes** (G-F95). The bare nouns of decision 240 (remittance account,
     vendor master, bank destination, datos de pago, cuenta de cobro, compte de règlement) matched a signature line or a
     remittance advice and made every later message high risk. They now count only beside a word of change (changed, new,
     retired, replaced, out of date, no longer, and their Spanish, French, German and Portuguese forms) in the same
     sentence; the list gains bank account, account details and their translations on the same terms. "Can be handed
     over" is gone: it describes a handover, it does not request one. All seven high-risk messages of EM03 are still
     caught by their content, and no other message gains a trigger.
255. **The replay keeps a delivery report's form** (G-F96). `corpus.mime` read no `content_type`, so a report became
     `text/plain` and `dsn_failed` never held. A message whose content type names `report-type=delivery-status` is now
     `multipart/report` with a `message/delivery-status` part whose Action is `failed` for the first enhanced status of
     class 5 in its body and `delayed` for class 4 (RFC 3464). `corpus.dsn` gives the same fact to the policy, which
     sends a failed report to a person (rule P14, Design 2A.8); a failed report that becomes noise is false noise. On
     EM03 three reports failed (M0177, M0179, M0194) and now go to the review list with `delivery_failure_report`; the
     delay report M0178 stays noise.
256. **A status to a stranger is a harmful error** (G-F97). A draft whose sender is neither a party of the linked job
     nor a colleague is counted as `status_to_stranger`, against the drafts and the refusals `not_a_party`; target zero.
     The policy expects a draft only when the sender's organization is a party of the job the truth names, per the read
     model, else a filed message (P09/not_a_party). On EM03 that holds for 8 of the 16 status inquiries about a clean
     job; decision 237 said the inquiries came from the job's customers, which was wrong: the thin read model (O41)
     makes half of them non-parties. No draft went to one.
257. **Only EM03 runs without a registration** (G-F98). The label `--corpus realism` skipped the registration for any
     file. A corpus whose SHA-256 is not the packaged EM03's needs a registration made before the run, whatever its
     label, and stops with exit 2 and no result otherwise.
258. **False noise is read from the state** (G-F99): a new item in `noise` whose truth is business mail, whatever label
     the action got (a forward is labeled `same_item` first).
259. **Only `done` closes a wait** (G-F100). `answered` leaves a client's wait open (Design 2A.10), so it no longer counts
     as a closed wait or as `followup_close`.
260. **A failing export names the run** (G-F101). The stale alarm names each mailbox without a fresh round, and the run
     too when the export is missing or too old, or when no mailbox is named. A backlog past the charter is a mailbox
     whose round is older than the delta window, which the mailbox alarm names already.
261. **A group expansion row is no recipient** (G-F102): it no longer makes a message mixed.
262. **A References header blocks a fresh subject in any form** (G-F103): a header without a bracketed ID kept no ID, so
     it did not count; the parser now keeps the header's presence.
263. **Handover and German release requests are triggers** (G-F104): "please hand over", "hand over the cargo", the
     container or the shipment, "bitte um Freigabe", "Freigabe der Sendung", "Freigabe erteilen".
264. **`emh baseline` prints no digest of the trace** (G-F105). The trace holds addresses and subjects; its SHA-256 left
     the operator's machine with every run. The output names the package version, the zone, the coverage and the row
     counts only.

## Decisions taken in C6 v2 (review EM22; ENT41, step 2: Design v3, sections 2A.9, 2A.15, 6.2 and 6.6)

224. **A wait keeps the time the sweep gave it** (EM22 G-F81). `reschedule` moved a client wait past its desk lead by
     writing `sweep_at`, and the next save of the item wrote the old deadline back, so the wait returned to every run.
     The work item table now keeps `sweep_key` beside `sweep_at`: the state, the deadline in UTC and how often the item
     entered that state. A save whose key is unchanged keeps `sweep_at`; a new state, a new deadline or a new round
     sets it again. Both schemas carry the column, the runtime's UPDATE grant names it, and SQLite and T-SQL each gain
     one statement (`action.status`). The sweep re-reads its items under lock in the mailbox's transaction, and each
     proposal carries the copy it acts on (mailbox and hashed immutable ID).
225. **A week recorded in `report` or `shadow` is promoted, not rebuilt** (G-F82). A row was taken as published whatever
     its status, so a week recorded before `limited` never went out. The sweep now reads the row's status: a `shadow`
     page is promoted with the document it recorded when the mode allows, and its mail only after it; the store's
     `promote` allows the scorecard's effects in `report` and `shadow`, every other effect still needs `limited` or
     `write`. A promotion of a missing row is an error, never a new row.
226. **No due week falls away** (G-F83). `reportable` returned the newest eight weeks and dropped the rest without a
     word. It now returns every due week; the sweep builds at most eight per audience in a run (`WEEKS_PER_RUN`) and
     logs how many remain, so a long outage is caught up over several runs, oldest first.
227. **A late week leaves out the per-shipment rate** (G-F84). Its denominator is the open shipments of the export in
     force at the run, not of that Monday; more than a day late it joins the snapshot metrics in `not_measured`.
228. **A missing round counts against coverage, and only there** (G-F85). One pilot mailbox that never completed a
     round made the whole card stale, stricter than `min_coverage`. `quality` now counts it against coverage; the
     stale alarm is raised once per mailbox without a fresh round (`not_fresh`), or once for the run when the export or
     the backlog is the reason.
229. **Every way a sweep can fail alarms** (G-F86). A missing setting or receiving folder raises `config.missing`, a
     charter or catalog that breaks its checks `charter.invalid`, both severity 2 with runbook sections; a store that
     cannot be reached `store.unavailable`. Azure Monitor alarms `deadline.silent` and `scorecard.silent` when the
     sweepers' completion lines stop (15 and 30 minutes), only when `pageWorker` is on.
230. **The release uploads `scorecard.check`** (G-F87), which it already hashed into `SHA256SUMS`; the static test
     names every file the release writes.
231. **G-F88 is not adopted.** Reviewer B asks for client folders for every customer of the read model. A desk's client
     folders are planned from its client list (W21: `owner.client_assignment`), and the template plan builds exactly
     those; filing to a customer outside the list would target a folder that no plan made. A desk's own client list,
     apart from the owners, is O39.
232. **The desk lead counts from the creation** (G-F89). A client wait without history had no desk-lead time and was
     proposed OD for ever; it now counts from `created_at`, never later than the deadline.
233. **A suppressed mode takes the all-modes row with it** (G-F90, O38). The suppressed cell could be computed as the
     difference of the all-modes row and the modes shown. A team's all-modes row is now suppressed whenever one of its
     mode rows is.
234. **The charter checks what the scorecard relies on** (G-F91): every team has at least one person; baseline weeks are
     distinct and lie within the first four weeks; and a comparison mailbox that is also a pilot mailbox is refused
     with `charter.invalid`, because its mail would vanish from the team counts.
235. **`scorecard.v1` carries `x-revision: 7`** (G-F92); the rule of decision 210 changed what a valid scorecard is.
     The other schemas stay at 6, except `workitem.v1` (decision 238).
236. **A sender domain is high risk only for a stranger to the job.** Design 2A.9 names "a `Reply-To` or sender domain
     that is not the organization on the job". On EM03 the sender rule fired on 91 of 193 business messages and on none
     of the seven high-risk ones on its own: a read model lists a job's customer and carrier, and every agent, broker,
     supplier, trucker, consignee and colleague who writes about the job is someone else. A sender domain is now a
     trigger when it is neither an organization of the job nor any organization the read model knows nor one of
     Kinward Freight's own. The `Reply-To` rule is unchanged, and so is the lookalike rule. A known organization that writes
     a bank change, a release request or a new address still trips the content triggers (decision 240).
237. **A status draft goes only to the job's parties or a colleague.** Decision 236 lets a known organization that is
     not on the job reach a clean link; a draft would then tell it the job's status. The draft builder refuses with
     `not_a_party` unless the sender's organization is a party of the linked job or the sender writes from one of
     Kinward Freight's domains. On EM03 it refuses none: the status inquiries about a clean job come from the job's customers.
     Eight of those sixteen get no draft because the intent rules do not read them as status inquiries (IN5), and seven
     go to a person; four drafts are proposed. A pilot export that lists all parties (`party_org_codes`) keeps the
     guard from refusing a consignee or a shipper who is on the job (O41).
238. **A job number in the subject of a message that starts a thread is E2.** E3 guards against a subject carried along
     a thread: a reply that keeps "S900000010" while it speaks of another job. A message without In-Reply-To, without
     References and without a reply or forward prefix has no thread to carry anything; its subject is the sender's own
     words, as its new part is. On EM03, 73 messages name their job only in such a subject: 65 now link to the job the
     corpus names, and the other eight are stopped by rules that already existed (two jobs, a high-risk text, a number
     that matches nothing, a folded or confusable character). The 25 replies and forwards that name their job only in
     the subject stay E3. Every other part of the strict rule holds: one match, every other token agrees, trust passed,
     no high risk. `workitem.v1` goes to revision 7 in both layers: the subject may carry E2, a strict link may rest on
     it, and an item with a subject at E2 has no thread parent (rejecting case W33).
239. **The read model's own organizations are Kinward Freight's.** An organization with the role `internal` counts as one of
     Kinward Freight's domains beside `internal_domains`, for the filing matrix, the sender rule and drafts. In EM03 the branch
     writes from its own domain; eight messages are internal.
240. **Release and account changes are recognized as they are written.** The triggers needed "urgent" or "today". EM03's
     release requests ask to "confirm the release before today's 17:00 close", for "collection authority" or for a
     "confirmación de liberación", and one supplier announces that its "remittance account is being retired". The
     phrase lists gain requests to confirm or authorize a release or handover, a remittance account, the vendor master
     and a bank destination, in the active languages, and the core phrases in German and Portuguese, which are prepared.
     All seven high-risk messages of EM03 now reach a person by what they say, and no other message carries a trigger.
241. **`emh eval` follows Design 6.6 in order.** It verifies the seal; for the holdout it checks the registration; it
     replays the corpus as a stream in the order the messages were sent, the corpus ID breaking ties, through the
     receiving pipeline of the page worker with the state of the messages before; it derives the expected action from
     the truth and the registered policy; and it writes the result. A seal or a registration that does not match, a
     line that breaks `corpus-message.v1`, a policy that is not well formed or a read model that breaks `readmodel.v1`
     stops the run with no result (exit 2); a harmful error is exit 1.
242. **The policy is data, registered by its SHA-256.** `config/rules/eval-policy.v1.yaml` says what V2 is designed to do
     with a message from its truth alone: thirteen rules, the first that holds decides, each with the section of the
     design it follows. Beside the corpus's seven actions it has three of V2's own: `same_item` (a transport copy or a
     forward joins the work item V2 holds), `assign` (to its owner, without a job and without the review list) and
     `outside_stream` (an answer to a request the corpus does not contain, which a replay cannot follow up; seven
     messages of EM03, not scored). The corpus's own `expected_action` is the second opinion: it agrees with the policy
     in 102 of 193 cases, mostly where the corpus escalates on receipt what V2 escalates on its deadline.
243. **What V2 did is one label per message, in a fixed order**: a copy of a held message, noise, high risk with a
     person, the review list, a closed wait, a draft, a wait opened, a job filed, else assigned. Each harmful error is
     counted against the cases that could have made it, so its n is honest: business mail for false noise, V2's
     automatic links for a false link, V2's closed waits for a false close, the high-risk messages for one not with a
     person. The bound is the exact one-sided 95% Clopper-Pearson bound, 1 − 0.05^(1/n) for zero events; without a case
     it is "no case", never a zero.
244. **The replay's world is the corpus's.** One mailbox per address the corpus delivers to, on the pilot's template;
     the read model as its envelope or wrapped in one, environment `fixture`, with its export taken one minute before
     each message, because a replay measures decisions, not a stale export; the tenant's `authserv-id` in front of the
     corpus's `Authentication-Results`, as T28 has the boundary write it; and an attachment as a MODEL stand-in named
     after its hash, because the corpus keeps no bytes. Nothing in a message's truth reaches its MIME.
245. **The holdout is measured once, against a registration, and not in C6 v2.** `emh eval --register FILE` writes the
     corpus's SHA-256 from its seal, the read model's, the policy and its hash, the configuration's digest, the rule
     version, the SHA-256 of the package's code and its version. `emh eval --corpus holdout --registration FILE` refuses
     any difference and names the fields. The result holds aggregates only; the divergences are a file of their own,
     read after the figure is recorded. EM06 is not opened in this increment; its measurement runs after Gandolfi Insight's OK,
     and afterwards EM06 is a regression set (Design 6.6).
246. **The realism corpus is a regression set, and its figures are pinned.** EM03 gives: no false noise in 178 business
     messages (bound 1.7%), no false link in 57 automatic links (5.1%), all seven high-risk messages with a person
     (34.8%), no closed wait (no case, O40); accuracy 81 of 193; over-caution 70 of 164. The over-caution is mostly the
     strict rule: 48 messages name their job only by container, bill or order number, which corroborates and never
     links, and 12 come in a format V2 does not read (S/MIME, TNEF, password-protected). A change to a rule changes
     these numbers, and the test shows it.
247. **What EM03 answers.** U12: four messages quote a token of another job; all four go to a person, as decided.
     `unsplittable` sends 18 messages of 200 (9%) to a person, most of them forwards whose original the corpus does not
     hold (U11) and the closings of German and Portuguese, which are prepared, not active. O14: none of the eight
     internal messages trips the high-risk scan; Gandolfi Insight's assessment holds, and O14 is closed. U14: EM03 has no hiding
     stylesheet, so U14 waits for the next holdout, which has HTML bodies (Design 6.6).
248. **O17: the twenty scenarios are data and tests.** `corpus/realism/EM03_notifications_v1.json` transcribes N01 to
     N20: each event with its arrival, its trigger and reported value, replays marked; each expected output with its
     profile; the count the counting rule must give. CargoWise is the emitter, so each notice event becomes a notice
     row as CargoWise reports it, and the test checks that every fact counts once, every replay as a repeat and a failed
     dispatch apart; an invoice's fact is its supplier, reference and financial terms, so the supplier scope and a
     changed amount count as the scenarios say. The expected outputs pass the notification matrix: one emitter, and a
     critical event never in a digest.
249. **`emh demo` is the pilot week offline.** It copies the package's MODEL configuration to `demo/out/config`, runs the
     realism evaluation and builds the Monday Scorecard of the corpus's week (2026-W47) for the three audiences from the
     replayed work items, as the sweeper does: due Monday 08:00, every corpus mailbox in the pilot's team, fresh rounds.
     No tenant, no database, no clock.
250. **`emh baseline` counts transport only** (Design 6.2). Per day in the branch zone, mailbox, team and category
     (`inbound_external`, `inbound_internal`, `outbound`): distinct messages, recipient legs, group expansion rows apart,
     outcome counts, unknown statuses and messages that also went outside the pilot mailboxes, marked not additive.
     Every queried day is listed, an empty one with zeros; a day outside the range is missing; a day within a day of the
     query is provisional. Addresses, subjects, IPs and message IDs stay in memory and leave no hash.
251. **The test with two sessions opens both before the lock**, so the second session's connection no longer races the
     first session's lock (the fresh copy of Build 1 failed once on it).

## Decisions taken in C6 v1 (ENT41, step 1: Design v3, sections 2A.10, 2A.12, 6.4, 6.5 and 6.7)

208. **The deadline sweep has a timer of its own and finds what is due by an index** (O30). The work item table keeps
     the document's `state` and a column `sweep_at`, when a sweep looks at the item next: a wait at its deadline, a
     review item at the review list's deadline, anything else never. `deadline_sweeper` runs every five minutes,
     half a minute after the delta timer, and takes at most 500 due waits per run, earliest first, in one
     transaction per mailbox (the mailbox of the first delivery, as C2's sweep proposes). The transaction reads each
     work item again under its lock, so a reply the page worker committed after the index was read decides, and the
     sweep never writes an older copy back over it (found in the review of this increment). Its proposals are shadow
     rows with an empty payload: which message the category is set on and where the escalation goes are the
     locators of the target adapters (O18, O19); the keys of C2 make a repeated or late run idempotent. More than one
     run takes raises `deadline.backlog` (severity 2), and the rest waits five minutes; a database lost during a run
     raises `store.unavailable`, as everywhere since C5 v4. The runtime's grant on `workitem` covers the three columns
     it writes (`docs/permissions.md`). The schema stays v1 with the two columns added: no database holds it yet (O16:
     the CI job has not run green, and no environment was set up), so a database built from C5 v5 is built again; there
     is no migration.
209. **A client wait leaves the sweep once its desk lead is proposed.** A passed client wait stays `waiting_on_us`
     (EM09 U1), so with its deadline alone it would be due on every run, and the oldest such waits would fill every
     batch and keep the newest from their escalation. The sweep moves it on to the desk lead's time once OD is
     proposed (`deadlines.next_sweep`), and off the sweep once the escalation is; the next write of its document
     starts again from its deadline, which costs one idempotent run at most.
210. **Only a declared ratio may exceed its denominator** (Appendix D revision 6, domain layer). Status inquiries per
     shipment is a ratio: in a week of disruption a desk can get more inquiries than it has open shipments, and the
     rule "numerator at most the denominator" would have refused that week's scorecard exactly when it matters. The
     rule now spares a metric whose catalog entry says `unit: ratio` and binds every other unit, so a misspelt unit
     fails closed; the MODEL catalog (revision 3) marks its shares `unit: share`. The schemas are unchanged; the domain
     validator and the reference build change together, and the rejecting case S06 now tests a share above one, so
     the 114 cases stay rejected.
211. **IN8 runs in the item's transaction, for the delivery just read** (O30). The filing context comes from the
     matrix, the desks (each mailbox of config.v1 whose template is the one in force, with the clients of the desk's
     assignment, W21) and the read model; the eDocs target is the branch's CargoWise instance. A work item keeps only
     the hash of its deliveries' immutable IDs (ADR-019), so each capture files its own copy: each mailbox's copy is
     filed when that mailbox reads it, and a record lists the deliveries of the capture that proposed it, which is a
     limit while records stay shadow (ENT2). The filing number is the first whose move keys are free or hold the same
     move (EM16 G-F59), at most 20 tries. A message seen again in the same mailbox, as a person's flag gives it a new
     change key, is not filed again (`Outcome.delivered`). `Outcome.internal` says whether the sender writes from one
     of Kinward Freight's own domains, for the matrix; a second mailbox's copy carries it and the message's attachments too, so
     it is routed as the first copy was. config.v1 `steps.IN8` switches it; the other step switches are not read
     anywhere (O36).
212. **The filing matrix is the seventh file of the receiving configuration.** `manifest`, the digest the owner signs,
     `emh receiving check` and the release name seven files; a release of C5's six fails its check, so Kinward Freight's
     configuration owner signs the new digest with the matrix (O22 keeps the matrix out of config.v1 until revision
     7).
213. **The fail-open gate reads the review list only when it acts.** Its moves pass the gate of their mailbox (M25),
     and the gate needs the open review items only in `limited` and `write`, which the app refuses: the worker hands it
     a view that reads them from the store each time it looks, by their deadline (`sweep_at`), at most 1,000.
214. **The Monday Scorecard is due Monday 08:00 in the branch, computed from UTC** (Design 6.4, F45, EM08-82).
     `scorecard_sweeper` runs every ten minutes; each run computes which weeks from the charter's first week have
     reached their Monday 08:00 in America/Chicago and have no report yet, oldest first and at most the newest eight,
     so a change of daylight saving moves the UTC time and never the local one, and a missed Monday is caught up. A
     week is recorded once per audience: the action key `(scorecard.publish, scorecard:<audience>, <site>,
     <week>@<zone>)` refuses a second row, and the sweeper skips a week that has one.
215. **Stale data raises `scorecard.stale` and records nothing** (Design 6.4). The quality of the numbers is judged
     first: every pilot mailbox needs a completed delta round within the delta window, the share of fresh mailboxes
     must reach the charter's coverage (MODEL 0.95), the read model must be within its age limit and the backlog
     within the charter's (MODEL 60 minutes). When one fails, the alarm replaces the report, and a later run with
     fresh data catches the week up. A document that is stale anyway, as the contract allows, has every rate
     suppressed and no claim; the page can show one, the publisher refuses it.
216. **What the scorecard counts** (Design 6.4, 6.5; catalog revision 3). Six metrics, per team: status inquiries
     per open shipment, by mode and for all modes (the primary metric); business mail V2 linked to a job; client waits
     closed by phone (ENT25); and, as the state when the report is made, client waits past their deadline, our
     requests escalated, and review items past the list's deadline. A message counts in the week it arrived (its
     first delivery, not when V2 handled it), for the team of every pilot mailbox it was delivered to. The
     per-shipment denominator is the branch's open shipments in the read model in force, by mode, for every team: the
     export assigns no job to a desk (O34). Handling actions, times to owner and first answer, the share of correct
     folder targets, quote measures and work moved to chat or the phone are listed as not measured, with the reason.
217. **Comparisons come from the scorecards published before.** A count made again today would use today's export and
     today's states; the baseline weeks and last week were counted against their own Monday's. So the previous week
     is last week's published cell, the baseline is the sum of the baseline weeks' numerators over the sum of their
     denominators, and a week that was not published, or a cell it suppressed, gives no comparison, never a zero. The
     comparison mailbox (charter, Design 6.5) is counted for the same week and shown only as a comparison; its copies
     are never part of a pilot team's cell.
218. **The state of today appears only in a report made on time.** The three state metrics describe the moment the
     report is made; a report caught up more than a day after its time leaves them out and says so in
     `not_measured`, so Monday's state is never shown for a week three weeks back.
219. **Privacy: teams and classes only, small groups and cells withheld** (Design 6.4, threat model). A team with
     fewer people than the charter's smallest group (at least five), and a team the charter does not list, is never
     shown; a cell below its minimum (the per-shipment metric: the charter's minimum shipments, MODEL 20; the others:
     the catalog's, at least five) is suppressed with null counts and no comparison. The page is built from the
     document alone, escapes every text, and carries no script, font, image or link outside itself.
220. **The page and its mail are outbox rows; a person sends the mail** (ENT19, EM07 G-B01). Per week and audience:
     `scorecard.publish` with the page at `<site>/<week>/<audience>.html`, its SHA-256, the document and the path of
     the "latest" pointer, and `scorecard.mail.draft` in the service mailbox. V2 proposes no `scorecard.mail.send`.
     Until the SharePoint writer and its tenant test exist (O18, O19), both stay `shadow` and the page waits in the
     row: `emh scorecard show --html` writes it out. A week recorded in shadow stays so, because the sweeper skips a
     week with a row and the store promotes only in `limited` and `write` (O35).
221. **The "latest" pointer moves forward only** (Design 6.4, threat model). The payload names the pointer and the
     week; the fake target moves it only to a newer week, so a week caught up late has its own file and never
     replaces a newer one as the latest. The SharePoint writer must keep that rule (PORTING.md).
222. **The charter is its own file with a digest of its own** (Design 6.5, T11). `scorecard.yaml`
     (`scorecard.v1-settings`, local to the package) holds the charter version, whether it is signed, the first and
     the baseline weeks, the smallest group and cell, the people per team, the audiences, the comparison mailbox, the
     quality bars, the site and the service mailbox; `metrics.yaml` is the catalog. Both live in the receiving folder,
     but their digest is their own (`emh scorecard check`), because the branch manager, IT and data protection sign
     the charter apart from the receiving configuration. The release copies and checks both, or fails. Every value
     is MODEL until Kinward Freight signs; the page says so while `signed` is false.
223. **The baseline from Message Trace moves to C6 v2.** The collector is Kinward Freight's (Design 6.2), and its aggregates
     are transport volume only, which the scorecard of C6 v1 does not show; C6 v2 adds `emh baseline` with the
     evaluation harness and the demo, where the pre-period is read beside the first weeks.

## Decisions taken in C5 v5 (re-check EM21)

207. **An item's failures count per message, not per change key** (EM21 G-F80, adopted). `crash_key` is the
     immutable ID alone. Graph gives a message a new change key whenever it changes; keyed by both, a poison message
     that someone flagged or categorized between two attempts started a new count each time, never reached its dead
     letter and held its folder, with no alarm but `capture.no_delta` once the round was overdue. Now its second
     failure dead-letters the version read then, and the page goes on. A later version that fails again is
     dead-lettered at once, because its message already failed twice; a later version that succeeds is handled as
     usual. The SQL store keeps the SHA-256 of the new key in the same column: the schema stays v1, and no database
     holds counts of C5 v4. The rest of EM21 confirms EM19's fixes; its open points are tests of the CI job and the
     tenant (`ACCEPTANCE.md`).

## Decisions taken in C5 v4 (reviews EM19 and EM20)

184. **A message past the cap is never a text V2 knows** (G-F71, adopted). V2 reads no more than its headers, so it
     gets no thread entry, in memory and in the store alike, and an earlier message that is past the byte cap or the
     part cap when it is read again counts as never seen. Before, both kept the hash of an empty text, and a reply that
     quoted such a message linked without review.
185. **One fingerprint for an oversized message** (G-F72, adopted): its sender, recipients, date and subject with the
     fixed body `emh:body-not-read`; before, the hash of the bytes read, transport headers included, gave two
     deliveries two identities. Two different oversized messages with the same four fields and no Message-ID now
     share one: they go to review with `cap_exceeded` in any case, and Exchange Online's own limit of 150 MB keeps the
     cap of 150 MiB almost unreachable.
186. **No Graph read inside an item's transaction** (G-F73, adopted). Capture asks `prepare` for the item outside the
     transaction; the worker reads the item's MIME there and lets the receiver ask for the reply's thread view
     (`Receiver.prefetch`), so the earlier texts are read then (`Prefetched`). Inside the transaction the mail source
     is sealed: a text it did not read counts as out of reach. A thread entry that another process adds in between is
     met as unknown, the safe side; in one process nothing changes, so the restart test holds. `journal.done`, read
     without a lock, keeps a page read again from costing a Graph read for what is finished. The thread entry is read
     without a lock: it is written once (decision 187).
187. **A thread entry is written once** (G-F74, adopted). `ThreadMemory.add` keeps the first entry of a Message-ID, as
     the identity keeps its first entry; the table inserts only if absent and refuses a replacement
     (`StateGrowsOnlyError`). Both work items of a collision go to review with `identity_collision`.
188. **A 404 by Graph's code** (G-F75, adopted). The reader keeps Graph's `error.code` and nothing else of the body
     (R3). For the item being read, `ErrorItemNotFound` means it was deleted or moved out of the mailbox: capture
     finishes it and the worker raises `capture.gone` (3), so a stream of them alerts. Any other 404 is an unknown
     source error: an alarm, and the cursor stays. A reread of an earlier text still takes any 404 as out of reach.
189. **An earlier message out of reach gives nothing** (G-F76, adopted): no text, no job (E1), no work item and no
     owner; ADR-019 said so and the code still took the job and the owner from such an entry. Replies to it get an
     owner by client or rotation, and a quoting one goes to review.
190. **A failed COMMIT rolls back** (G-F77, adopted): `SqlStore.transaction` runs ROLLBACK when COMMIT raises, keeping
     the error that caused it, so the connection never keeps an open transaction for the next statement.
191. **The CI job runs SQL Server as Azure SQL Database runs** (G-F78, adopted). `prepare.sql` turns read-committed
     snapshot on and checks it; `tests/store/test_two_sessions.py` shows that a transaction is invisible to a second
     session until it commits, and that two sessions upserting one new key both commit with one row; the deny probes
     run as a user in `emh_runtime` alone and must be refused for a permission (229, 230, 262), not by a trigger. The
     static test checks every type's length (sqlglot takes `VARBINARY(8192)`) and every key's width.
192. **Graph values of any length** (G-F79, adopted, with another fix for the keys): Graph publishes no maximum for an
     immutable ID, a change key or a delta link. A key cannot be `MAX`, so the journal keys on their SHA-256; the
     columns that hold one in clear (`thread_entry`, `dead_letter`, `delta_cursor`) and the JSON columns are `MAX`.
     A long value can no longer fail an item or stop a page.
193. **Reviewer B's uncertain points, answered or tested.** `filing.append` no longer sets `NOCOUNT ON`, which would have
     stayed for the session and hidden the row counts every upsert decides by; the session sets `NOCOUNT OFF`, and a
     write without a row count stops the store instead of losing a row. A `DATE` read back as a datetime becomes a
     date. An explicit transaction on the autocommit connection is a test of the CI job. Whether Graph gives an
     unchanged message the same text twice is a tenant test, with `emh mime digest`; the lengths Kinward Freight's tenant
     returns are recorded, no longer a limit.
194. **The database is never an item's fault** (EM20-14 to EM20-16). Every driver error but a broken constraint or a
     refused value leaves the store as `StoreUnavailableError`, with the driver's class and its fixed description,
     never the server's message. Capture keeps the cursor for it, counts no crash and dead-letters nothing; a
     transient error of Graph does the same. A deadlock victim, a lock wait past 30 seconds (`XACT_ABORT ON` ends its
     transaction), a lost connection and a lost reply to COMMIT all end the same way: the page is read again and the
     journal skips what committed. `store.unavailable` (1) comes from the timer, the worker and the sweeper through
     Application Insights, which needs no database. Before, two database failures on one page dead-lettered it and
     moved the cursor past its unread mail.
195. **A dead letter is one message** (EM20-17). An item the pipeline fails on twice is recorded with its mailbox,
     folder, immutable ID and received time, finished in the same transaction, and its page goes on; the cursor never
     moves past an item that is neither finished nor dead-lettered. The desk finds the message by its received time
     and handles it by hand; there is no replay tool yet (O31). Crashes are counted per item.
196. **The timer watches the store while the worker is meant to run** (EM20-18, EM20-20): `EMH_PAGE_WORKER`, written
     from `pageWorker` with both Disabled settings, lets the timer read the last round of each mailbox
     (`capture.no_delta`) and the snapshot's age from its control document (`readmodel.stale`). With it false, a
     database that does not exist yet and mailboxes nobody reads are no alarm. Stopping the worker at once sets all
     three settings in one change.
197. **The first read model has a command** (EM20-10). `emh readmodel load` runs every check of the loader, writes the
     snapshot only when the export passes and reads it back; `--check` writes nothing; `emh readmodel show --verify`
     checks the stored export as a restart does. The export operator signs in as themselves, in the role
     `emh_loader`; the runtime only reads snapshots.
198. **The receiving configuration has a digest** (EM20-09). `emh receiving check` prints the SHA-256 of each of the six
     files and of all of them; the owner signs it, the release checks `receiving/` again, copies it into the package
     and keeps `receiving.check`, and the worker logs the digest at its start (`worker.configuration`). A relative
     `EMH_RECEIVING_DIR` is read from the package.
199. **Least privilege by column** (EM20-23, EM20-24). `emh_runtime` reads every table, inserts where V2 writes and
     updates only the columns its statements set; a static test derives that list from the statements, so grants and
     code cannot drift. It cannot change a key, a tuple, a locator, a thread entry, a dead letter or a snapshot, and
     holds no DELETE. `emh_reader` sees five views without locators, links or message hashes. Deleting or correcting
     rows is a DBA's step under the runbook's approval row, never the runtime's.
200. **Database users bound by their object ID** (EM20-04, EM20-05). The user scripts refuse before they change
     anything when the role is missing, the name is taken or an ID is no GUID, create the user `WITH OBJECT_ID`, and
     the runtime's script removes the user again unless Azure SQL keeps the identity's client ID as its SID.
201. **Backups and a restore procedure** (EM20-30): point-in-time restore for `sqlBackupRetentionDays` (default 35, 7
     to 35), weekly long-term backups only by decision (`sqlLongTermWeeklyRetention`, default none), and the runbook's
     restore into a new database with its checks, its reconciliation and a cutover by renaming. Geo-restore needs
     geo-redundant backups, which this deployment does not request: a regional outage is Kinward Freight's decision.
202. **The database's own alerts** (EM20-20): `sql.storage`, `sql.connection_failed`, `sql.login_failed` and
     `sql.deadlock`, metric alerts beside the database in `sql.bicep`, to the on-call group, with MODEL thresholds.
203. **The SQL module says what it does** (EM20-25): Bicep creates the server and an empty database; a person applies
     the schema and the users under a change record; no workflow runs DDL.
204. **The runbook for a running worker** (EM20-01 to EM20-08, EM20-11 to EM20-13, EM20-19, EM20-21, EM20-22, EM20-31
     to EM20-33). The SQL store in twelve steps: preflight of the DBA's path and sign-in, an empty target, the schema
     once with its checks, the users, the network, the first read model, the configuration's digest, switching on in a
     test environment first, the check by views, failure handling, switching off and restore. Before the pilot no
     longer asks for a test with the worker on before the worker may be switched on: a test environment with synthetic
     mail comes first, and real mail needs O29 or Security's written exception and a tested restore. Every alarm says
     whether the worker off or on raises it; Stop, Resume, Freeze and Replay are written for a running worker.
205. **A data inventory, and the questions only Kinward Freight can answer** (EM20-26 to EM20-29). ADR-019 is accepted with a
     table of what each table, backup and log holds and its time anchor. V2's store is not a records system: whether
     49 CFR 371.3, 46 CFR 515.33, a litigation hold, or California's or Texas's privacy rules apply, and to what, is
     Kinward Freight Legal's decision (EM20-Q08, EM20-Q09). The ten questions EM20-Q01 to EM20-Q10 are in `ACCEPTANCE.md`.
206. **Not in C5 v4:** a replay tool for dead letters (O31), row-level retention (O32), network isolation (O29), filing
     and the deadline sweep in the worker (O30), the effect writers (O18, O19). The CI job `sql-server` has still not
     run here; O16 stays closed in code only.

## Decisions taken in C5 v3 (ENT38: the store first)

170. **The receiving state lives in mappings** (O28). `Receiver` keeps identities, known deliveries, the thread
    memory, work items, draft counts and open requests in `MutableMapping`s: dictionaries in memory, the tables of
    `emh.adapters.sql.state` in the store. The pipeline's decisions run the same code on both; every change is written
    back to its mapping, so a store that hands out copies sees it. The tables refuse a removal and a replaced entry.
171. **No text and no Message-ID in clear in the store** (ADR-019, Design v3 storage and privacy). A thread entry is
    keyed by the SHA-256 of the normalized Message-ID and names the mailbox and immutable ID of its message, the lines
    V2 counted and their SHA-256. A reply reads the earlier message again; one that is gone, past the cap or not the
    text V2 counted counts as unknown, and a reply that quotes it goes to a person (`archived_thread_reference`).
172. **The new part is found again by its line numbers.** `separate.split` returns `new_lines`; `separate.select`
    gives the same text from the same message. Re-deriving the new part without its own thread would count lines its
    sender had quoted.
173. **The draft counter keys the sender domain by its SHA-256**, in memory and in the store.
174. **One item, one transaction** (`Capture.atomic`, the store's `transaction`). The journal entry, the state and the
    proposal of an item commit together. A crash leaves nothing; the retry meets the message as new, never as another
    delivery of itself.
175. **One store logic for SQLite and Azure SQL** (O16). `SqlStore` runs named statements; an upsert is an UPDATE and,
    when it changed no row, an INSERT, and an insert-if-absent is `INSERT ... SELECT ... WHERE NOT EXISTS`. On Azure SQL
    a read that decides a write carries `WITH (UPDLOCK, HOLDLOCK)`: under read-committed snapshot a second process
    would otherwise decide on the row before the first one's commit.
176. **What T-SQL needs of its own:** `TOP (?)`, the new journal row's number by `SCOPE_IDENTITY()` in the same batch
    with `SET NOCOUNT ON` (OUTPUT is refused on a table with a trigger), `IF @@TRANCOUNT > 0 ROLLBACK TRANSACTION`, a lock
    timeout of 30 seconds and times bound as DATETIMEOFFSET in UTC. What both return is read the same way.
177. **The schema is fixed before its first run.** `VARBINARY(8192)` is no T-SQL type (8000 at most; action.v1 caps the
    tuple at 6144 bytes); CURSOR is a reserved word, so the table is `delta_cursor` in both schemas; the schema creates
    the role `emh_runtime` and grants it per table, DELETE nowhere; work items keep their arrival order (`seq`) for a
    sweep that sorts by deadline.
178. **mssql-python 1.16.0, Microsoft's driver,** with its own ODBC driver and `Authentication=ActiveDirectoryMsi`, the
    identity's client ID as UID. The connection string is built from checked parts only. Each invocation opens its own
    connection: sessions run side by side, and the driver's connections are not shared between threads.
179. **Tested without SQL Server, run against it in CI.** One conformance suite (`tests/store`) runs on SQLite in every
    gate and on SQL Server in the CI job `sql-server`, as a login in the role `emh_runtime`. Every T-SQL statement and
    the schema are parsed by sqlglot 30.35.0, and every table and column they name must exist in the schema; three
    schema statements beyond the parser are matched whole. SQLite compiles each of its statements with EXPLAIN. Until
    that CI job is green, O16 is closed in code only (ACCEPTANCE.md).
180. **A restart behaves like one long run.** The C2 release gates run once more with the state in SQL and the receiver
    rebuilt before every message, earlier texts coming from a fake mailbox; the gate that no file is written stays with
    the memory twin. A scripted thread gives the same outcomes and work items as one long run.
181. **No message is lost to the cap or to a deletion.** Past the byte cap `GraphReader.mime` returns the first
    `max_bytes + 1` bytes, so the parser reads the headers and the message reaches review with `cap_exceeded`; a 404 is
    `GoneError`: an item gone before its MIME is read is skipped like a removal, an earlier text gone is unknown.
182. **The page worker and the sweeper are wired and switched off.** The worker rebuilds the receiver per item on the
    store's state and the stored snapshot; without a read model in force it reads nothing (`worker.no_readmodel`).
    A draft proposal becomes a shadow row whose payload names the text by its ID (`status.v1`). The sweeper has no
    target and only measures the clock and counts. `EMH_MODE` takes `report` or `shadow`. Bicep `pageWorker` stays
    `false` until the CI job, the tenant tests and Kinward Freight's receiving configuration are there.
183. **Not in C5 v3:** filing (IN8) and the deadline sweep in the worker (O30), the effect writers (O18, O19) and the
    network isolation (O29).

## Decisions taken in C5 v2 (reviews EM17 and EM18)

154. **The webhook accepts the resource forms Microsoft documents** (G-F61). The webhook page's example, updated April
    22, 2026, writes `users/{user}@{tenant}/messages/{id}`, which C5 v1 refused. V2 also accepts the OData key form and
    a mail folder segment. The user ID must still be the mailbox the clientState names, and a tenant suffix must be
    Kinward Freight's. Which form the tenant really sends is recorded at the first notification (ACCEPTANCE.md).
155. **The always-ready instance belongs to the group `http`** (G-F62): Flex Consumption scales all HTTP functions as one
    group; `function:<name>` is for the other triggers.
156. **A refusal before the clientState matched is a notice** (G-F63, adopted). Anyone who knows the URL can cause
    `webhook.tenant` and `webhook.client_state`; they are severity 3, and the notice rule alerts only when one code
    repeats more than `noticeThreshold` (MODEL 20) times within an hour. A refusal after the match stays severity 2.
    The rule for notices also serves the other severity-3 codes, whose runbook says "unless it repeats".
157. **The RBAC setup never reuses a grant it did not make** (G-F64, extended): a scope of the same name with another
    filter, or a role assigned to the app with another scope, stops the function before anything is written. The pilot
    group is named by its distinguished name, which `MemberOfGroup` requires (Reviewer B's UNCERTAIN, confirmed in
    Microsoft's filter reference). Removing an old grant stays a decision of its own.
158. **The RBAC probe fails without a control mailbox** (G-F65): the deny half is what shows a tenant-wide grant.
159. **Reauthorization is one PATCH** (G-F66, adopted). Microsoft says not to send `POST .../reauthorize` and a PATCH of
    one subscription within ten minutes, and that a PATCH of the expiry does both. The writer lost `reauthorize`; on
    `reauthorizationRequired` the keeper renews the current subscription, and never one of an earlier generation.
160. **The validation token is cut from stored requests** (G-F67, adopted): a workspace transformation (DCR) strips the
    query from `AppRequests.Url` and empties a property bag or message that names `validationToken`, in `AppRequests`
    and `AppTraces`, using only functions transformations allow. The workspace is declared a second time in its own
    module to link the DCR; whether a redeployment opens a short window without the link is a tenant test.
161. **A session lock outlives the function** (G-F68): `maxAutoLockRenewalDuration` is 11 minutes against a function
    timeout of 10, and a test keeps that order.
162. **A next link is a path, not a prefix** (G-F69): only `https://graph.microsoft.com/v1.0/subscriptions` with a query.
163. **The writer contract is `protected`** (G-F70): only `emh.app` may import the subscription writer; an import from
    `emh.adapters.graph` itself now breaks the contract, which a probe test shows for the contract type.
164. **A rotation replaces subscriptions without refusing notifications** (EM18-17, another fix). Graph cannot change
    a subscription's clientState and documents a 409 for a second subscription of the same resource and change type;
    reports in Microsoft's forums of 2026 say it sometimes creates the duplicate instead. V2 handles both: the webhook accepts
    the previous secret during a rotation, the keeper shortens every subscription of the earlier generation to end
    within an hour (`RETIRE`) instead of renewing it, and creates the new one once Graph accepts it; a 409 meanwhile is
    waiting. A 409 that no earlier generation explains is `subscription.conflict` (2), a failed shortening
    `subscription.retire_failed` (3). Duplicates collapse in the queue, whose message ID ignores the subscription.
165. **No runaway subscriptions** (Reviewer B's UNCERTAIN on the resource Graph lists): a subscription with V2's own URL on a
    resource the keeper cannot attribute stops all creates of that run, so a resource Graph wrote differently cannot
    mean a new subscription every five minutes toward the limit of 1,000. The keeper also reads the inbox resource
    with a leading slash, the OData key form and a tenant suffix.
166. **Every alert rule has a code** (EM18-63): the dead-letter rule of the queue `wake` is the catalog code
    `queue.dead_letter`, with its runbook section; a test maps every rule of `monitor.bicep` to a catalog code.
167. **The runbook is written for the person on call** (EM18). It names roles, and Kinward Freight IT writes the names, response
    times and incident system into its copy. It opens with who may change what, says what runs in C5, lists what must
    be shown before the pilot, gives commands with their checks, marks every procedure that needs the worker
    `Not in C5`, and gives every alarm the same six answers. Phrases that promised too much ("nothing is lost") or
    asked for a repair by hand are gone, and a test keeps them out. `main.bicep` accepts only `Allow` for the storage
    firewall until networking exists (EM18-01, O29). `docs/permissions.md` adds the two federated credentials of the
    deployment identity (EM18-07) and the roles people hold just in time (EM18-05).
168. **The severity reaches the alert rules as text** (Reviewer B's UNCERTAIN): the pinned exporter makes every log attribute
    a string property and takes measurements only from its own attribute, so `Properties["alarm.severity"]` holds "1";
    a test pins that.
169. **What C5 v2 does not do** (EM18). The names, response times, paging route, just-in-time paths and thresholds are
    Kinward Freight's; they are the questions EM18-Q01 to Q17 in ACCEPTANCE.md. Procedures that need the worker (mode change,
    reversal, replay, cursor reset and the capture alarms) stay marked `Not in C5` instead of being made executable.
    Private endpoints and virtual network integration are O29.

## Decisions taken in C5 v1 (Design v3, 0.4 to 0.6, 5.2, 5.3, 5.7 to 5.10; ENT37)

137. **The webhook reads no SQL** (ADR-016). It answers the validation token as plain text, checks each notification and
    puts a wake-up on Service Bus; Graph gets 202 within its three seconds, or 503 when the queue refuses, and tries again
    for up to four hours. A refused notification is alarmed once per code and batch, never with its content. The work,
    and every SQL read, is the page worker's.
138. **A wake-up names a cause, not a message**: mailbox code, reason and time. Its message ID is the SHA-256 of the
    cause (change type and resource of a notification, subscription and expiry of a lifecycle event, the five-minute
    stamp of the timer), so duplicate detection (a ten-minute window, chosen when the queue is created) makes one message
    of a cause that comes twice. One session per mailbox keeps one delta run per mailbox at a time.
139. **clientState per mailbox, secret by generation.** clientState is HMAC-SHA256 over tenant and mailbox with a secret
    of at least 32 characters from Key Vault; the webhook compares it in constant time with every registered mailbox.
    The notification URL carries the secret's generation (`?v=` and eight hex digits of its SHA-256), so after a
    rotation the keeper treats subscriptions of the old URL as stale and replaces them; they run out, none is deleted.
140. **The keeper** (`src/emh/app/subscriptions.py`): one subscription per registered mailbox for new messages in the
    inbox, for three days (Outlook allows 10,080 minutes), renewed within 36 hours of its end. `reauthorizationRequired`
    reauthorizes; `subscriptionRemoved` creates it again and alarms; `missed` wakes a delta run and alarms. A
    subscription outside the list is alarmed and left alone.
141. **Writers only from the app** (ADR-017, O19 in part): `adapters/graph/subscriptions.py` is the one module that
    writes to Graph, with GET, POST and PATCH on `/subscriptions` only and no `DELETE` anywhere; an import-linter
    contract lets only `emh.app` import it. The writing adapters for categories, drafts and moves follow this pattern
    after the tenant tests (O18).
142. **Redaction by allowlist** (ADR-018): a log field or span attribute passes only if the catalog lists it, with a value
    of its kind; anything else is dropped or `[redacted]`. A URL keeps its template, an exception its type and frames.
    The exporters to Azure Monitor sit behind the redaction, and a test sends forced Graph errors, error texts and URLs
    through the export.
143. **One alarm catalog** (`src/emh/obs/catalog.yaml`): every code with its severity and its section in the runbook. A
    test finds each code in the source, the catalog and the runbook, and each monitor rule in Bicep; an unknown code is
    `alarm.unknown`. A key that is a mailbox code stays readable; any other key is hashed.
144. **The clock against the database** (O21 in part): the sweeper compares its clock with the database's time, records
    `emh.clock.skew_s` and alarms `clock.skew` above 2 seconds, the skew the lease inequality assumes. The measurement
    on the pilot hosts remains open.
145. **Infrastructure in Bicep**: Functions on Flex Consumption with Python 3.13 and one instance always ready for the
    webhook; Service Bus Standard with sessions and duplicate detection; Azure SQL with Entra authentication only; Key
    Vault with RBAC; Azure Monitor rules; a managed identity for the runtime; TLS 1.2 at least; a parameter file per
    environment with MODEL values. `bicep build`, the linter and `build-params` run here; `what-if` needs Azure.
146. **Switched off until wired**: `delta_page_worker` and `outbox_sweeper` are deployed with
    `AzureWebJobs.<name>.Disabled` and raise `NotWiredError` if started, because the SQL adapter (O16) and the
    pipeline's state in SQL (O28) are missing. Their logic is in `emh.app.handlers` and tested without Azure. While the
    worker is off, wake-ups expire after one day, without a dead letter.
147. **CI/CD** (`.github/workflows/`): `ci.yml` runs the Python gates, the supply chain, Bicep, PowerShell and the T-SQL
    schema on SQL Server in a container; a nightly mutation run; a release that packages the app, the ARM template, the
    SBOM and checksums; and the deploy as a manual workflow with what-if before an approved apply. OIDC to Azure, every
    action pinned by commit SHA, no secret in the checks, no kept credential, every downloaded tool checked by SHA-256.
    A test reads every workflow.
148. **Exchange scripts with Pester** (`exchange/EmhExchange`): RBAC for Applications on the pilot mailboxes, tested with
    an allowed and a refused mailbox; mail-flow rules in `Audit` mode; the mailbox inventory; message traces as counts
    only; the EWS inventory; an MRM policy of at least 730 days unless eDocs holds the record and the items are counted,
    never on the `Default MRM Policy`; an OWA policy without PST files. Every changing function takes `-WhatIf`.
149. **The RBAC probe** (`src/emh/app/probe.py`, `ops/rbac-probe` with the admin key): it reads the inbox of each pilot
    mailbox, which must pass, and of a control mailbox, which must be refused; 200 if all hold, 409 otherwise.
150. **The permissions in one file** (`docs/permissions.md`): identities, Azure roles, Graph permissions, Exchange roles
    and database grants. A test compares Bicep, the scripts and the code with it; a broader scope fails.
151. **The supply chain** (O4, closed): `uv.lock` with hashes for 110 packages; `app/requirements.txt` and the CycloneDX
    SBOM come from it (41 packages) and the release ships them as checked; pip-audit with hashes, bandit, gitleaks over
    tree and history with two exact allowlisted values, check-jsonschema and the RFC 2606 scan are gates.
152. **The runbook** (`docs/runbook.md`): its first section says who may change what; then start, stop, mode change,
    freezing a mailbox, reversal, reprocessing, resetting a cursor, rotating rights and secrets, the emergency, and a
    section for every alarm. Reviewer A reads it in EM18.
153. **Deferred**: the pydantic mirror of config.v1, which ADR-015 placed in C5, comes with config.v1 revision 7 (O22);
    until then the mailboxes' directory IDs are deployment settings. The CLI has only commands whose functions exist.

## Decisions taken in C4 v2 (review EM16)

121. **A move's absence is not decisive** (G-F45). After a call that may have applied, a message at its start may be
    one that a person put back, and a second call would overrule that person. The move target declares
    `absence_is_decisive = False`, so such a row ends `outcome_unknown` with a person. A real move adapter may declare
    otherwise only if it can show that the move did not apply (O18). This narrows decision 100.
122. **An expired quote in review or with high risk is not moved** (G-F49): `expire` keeps the same early reasons as
    `propose`.
123. **A person can file a false security verdict, explicitly** (G-F50, another fix). Reviewer B proposed that any decision
    lifts the verdict. A message the door judged spam or phishing may carry a payload, so a decision lifts it only with
    `security_cleared`, which a person with that right sets; the review list of C5 checks the right.
124. **The archive check goes by identity** (G-F46): each exception resolves to the template's folder, its business ID,
    and a name that names no folder or two is refused. While eDocs writes are off, a tag the person chooses is refused
    on a managed folder, like a short one. template.v1 revision 6 keys exceptions by name; identity keys come with
    revision 7 (O22), and the MRM script of C5 tags the folder that carries the identity, never a display name. This
    extends decision 112.
125. **A remittance is no supplier invoice** (G-F47): `payment_or_remittance` maps to none; finance files the record,
    and AP is not asked. The move to `4 Billing` stays.
126. **Exceptions are filed, a customs hold as correspondence** (G-F48): MODEL template version 5 routes delays, damages
    and demurrage or detention to the client's `2 Shipments`, a customs hold to `40 Customs and compliance`; the desk
    lead confirms the routes. A customs record needs its entry number, which V2 does not recognize yet (O23), so no
    rule maps to that data type; a certificate of origin is a shipment document. Matrix revision 2.
127. **Fail-open episodes live in the store** (G-F51, another fix): Reviewer B proposed lines in the filing journal, which
    names a work item or a job. An episode is a mailbox's, so it has its own table, `fail_open_episode`: one open
    episode per mailbox, closed and never removed, never closed before it opened. Every process and a restart see it,
    and only the call that opens it alarms. This replaces the memory of decision 108.
128. **A volume's ID carries no device number** (G-F53): the device is the host's mount, which a remount changes. The
    file ID counts only for a root whose IDs IT confirmed as persistent, and not for two files with one ID in a root;
    the path is the identity otherwise. This replaces the device in decision 115.
129. **A change stamp beside size and time** (G-F52, another fix): POSIX moves the change time on every write, a time
    set back included. Windows reports no such stamp to the adapter, so equal size and times are no proof there; the
    import plan therefore hashes the PST again before its dry run (`verify_source`, `import_plan.verify`).
130. **An item without a Message-ID is never counted as new** (G-F54): it is unidentified, and the import service's skip
    by SourceEntryId keeps it from a second import into the same folder. A second identical batch adds none.
131. **The prepared Azure SQL journal keeps the SQLite rules** (G-F55): the same checks, a code starting with a letter,
    an `INSTEAD OF UPDATE, DELETE` trigger, and `DENY UPDATE, DELETE` for the runtime user. A test reads both texts;
    running the T-SQL waits for Azure SQL in C5 (O16).
132. **The read-only scan sees more** (G-F56): changing names as attributes, as called names and in imports, and the
    modules that can create a file (`os`, `io`, `shutil`, `tempfile`, `sqlite3` and a few more) are banned in
    `emh.filing` and the file adapter.
133. **No value changes a SharePoint path or query** (G-F57): site and list IDs and column names are checked when the
    reader is built, an item ID from Graph before it is used.
134. **AP keeps every version and makes one current** (G-F58, in part; `filing/invoices.py`). A promotion is AP's
    decision in the journal; withdrawing it is a correction, and the version before it is current again. F07 files the
    terminal sheet as a typed record keyed by its hash; the rescan is a record beside it; labeling it a version is
    document control's, in eDocs. Not adopted: a hold that blocks the promotion. EM03 F04 says the hold overrides
    disposition, which is Records Management's and which V2 never does.
135. **A filing number that holds another move is refused** (G-F59, another fix): Reviewer B proposed an alarm in the outbox
    on a different payload. Filing knows the case, so `record` refuses it before anything is written, inside the
    decision's transaction, and the caller uses `Plan.next_filing`.
136. **More EWS is found** (G-F60): `ExchangeServiceBinding`, the SOAP Autodiscover endpoint and IndependentSoft, Java
    and batch files, and the two permissions by ID as well as by name. A mailbox's own `EwsEnabled` comes with the
    Exchange export of C5; a URL split over two lines is not seen.

## Decisions taken in C4 v1 (Design v3, 2A.12, 2A.14, 2B.6, 4.1 to 4.4; ENT36)

99. **A record is proposed once per message** (EM03 F01): its key is the job and the hash of the message's identity,
    its payload lists every delivery. An attachment is its own record when the matrix files its document type, keyed by
    its SHA-256, so a renamed copy is the same record and another job its own (F03). The rows stay `shadow` until ENT2;
    the outbox sees to that. What the job holds already is journaled as a receipt, not proposed again.
100. **A move reads first and never overrules a person** (Design 2A.12, EM07 G-M07). Design 2A.12 says a move goes
    where the message is not yet; C4 also requires that it is still where its proposal saw it (`source`). A reversal
    goes back (`back_to`) only from where the move put it (`folder_label`). A message already at the end is left
    alone and the call succeeds. A refusal because a person acted first is `CallSupersededError`: the row ends
    `outcome_unknown`, as action.v1 revision 6 has no status for it (O22), with the alarm `effect.superseded`, which is
    no fault of the target. A read is unreadable where the message is neither at the start nor at the end.
101. **The move payload carries the copy's immutable ID** in its mailbox; the work item keeps only its hash. The action
    store holds it, as the capture journal does. A copy that is not a delivery of the work item is refused.
102. **The filing matrix is its own file** (`filing-matrix.v1`), validated by its model; config.v1 stays at revision 6
    and takes the matrix over with revision 7 (O22). EM03 adds two data types: controlled documents (F02) and PST
    originals (F10). Retention names a record class; only the scorecards' three years are a number, as a proposal.
103. **Every message class maps to a data type or to none:** spam and phishing, bank detail changes, approvals and
    releases, and `unclear` are never filed by a rule. Internal mail is a message from the branch's own domain without
    a job; the template has no route for it, so it stays in the inbox.
104. **Supplier invoices go to the AP register, never to eDocs**, and AP approves every one (F03, F04). The journal
    keeps the invoice key and each version's hash; an amendment never supersedes the original by itself.
105. **The review folder of Engineering Standard 1.10** is `91 Duplicates and noise` under `90 Read later`, in MODEL
    template version 4. Auto-replies and delivery reports are routed there; a report that needs a person is in review
    and stays in the inbox. A second copy of a message in the same mailbox goes there. Nothing in it is deleted.
106. **A duplicate's move is its own filing decision** and takes the next filing number, because action.v1 revision 6
    allows no suffix on a move's business ID. `Plan.next_filing` is the number the next decision must use.
107. **What is in review stays in the inbox** (F05). The candidate jobs are journaled with the message hash and the
    reason, never linked. A person's `ReviewDecision` names the jobs, the class and, where the jobs belong to more
    than one client, the client; two jobs make two records; without a client choice the copy stays.
108. **Fail-open per mailbox** (M25): while the oldest open review item of a mailbox is past its deadline, new mail
    there is recorded without categories and moves (`limited` and `write`), and `review.fail_open` is raised once per
    episode. Reversals and rows recorded before go on. The switch is `review_list.fail_open`. In C4 the filing
    records its moves through the gate; the receiving worker of C5 records its category rows through the same gate.
109. **Outgoing mail is filed after the evidence of its send** (F06), as `sent_correspondence`; a sent copy stays in
    Sent Items.
110. **An archived copy is never moved or copied** (F09). Graph cannot read the in-place archive (F1); the verified
    locator is journaled, and the archive stays the source.
111. **The filing journal** (F08) holds codes and hashes, never text. SQLite refuses an update or a removal by trigger;
    Azure SQL by grant. A correction names the entry it supersedes, and an entry is superseded once.
112. **The archive rule across configuration and template** (Design 2B.6): the default age is at least 730 days (the
    template contract too); while eDocs writes are off, no personal-tag exception under 730 days on a folder the
    template manages; `99 Personal` is the person's. A shorter age is counted before it applies.
113. **Read ports for eDocs and SharePoint.** The eDocs mock is marked `SIMULATION`, and a test fails without the mark.
    The library reader filters list items by the document-control number, checked against its pattern first, and
    reads the versions; a version waiting for approval is pending, not current. Both wait for their tenant tests.
114. **Controlled documents are proposed, never written** (F02): the number and version from the subject or an
    attachment name, the library's current version, and one of six answers for document control. Two numbers in one
    message are a question for a person.
115. **The PST inventory in two steps** (ENT17): metadata without reading a byte, then a hash scan within a byte budget
    per run, without parsing a message. A file that changed, cannot be read, is gone or exceeds a run gets no digest
    and says why. The volume ID derives from the root's stable name, the device and the file system's ID of the file;
    without a file ID, from the path.
116. **The PST import plan:** a dry run, a probe into an isolated folder and its reconciliation, the import and its
    reconciliation, and the review of the retention hold by a named role, 30 days on. It counts by Internet-Message-ID
    across the batch and against the target, because the import service skips only what it imported into the same
    folder before. An item over 150 MB is counted as skipped. The mapping file follows the service's columns; its
    SHA-256 is the control file ID. A twelve-item PST with one duplicate gives eleven, and a second identical batch
    adds none (F10).
117. **The EWS inventory** lists apps with `full_access_as_app` or `EWS.AccessAsUser.All` on Exchange Online, and
    scripts by patterns (six in C4 v1, eight since C4 v2, decision 136) with line numbers, never a line; the deadline is April 1, 2027 (F7).
118. **Files are only read:** a port that can list, stat and read; the local adapter never follows a link and refuses a
    path outside its root. A static test bans every write, rename and open mode other than `r` and `rb` in
    `emh.filing` and the file adapter, and every message parser in the PST inventory.
119. **The pipeline hands IN8 the document type and SHA-256 of each attachment** (`Outcome.documents`), never its bytes
    or its name.
120. **`emh.filing` sits beside `emh.templates`**, over the effects and the receiving end; the no-network contract
    covers it, the file adapter and the SharePoint adapter.

## Decisions taken in C3 v3 (re-check EM15)

90. **After an absence the dispatcher may act on, nothing has happened yet** (G-F36). When the second call cannot be
    made, for want of room in the lease, or is throttled beyond it, the row goes back to `intended` with no counted
    call instead of to a person; `release` takes a row with one or two counted calls. This replaces the last sentence
    of decision 75. A row ends `outcome_unknown` only after a request whose answer was not a 429: lost, refused, or a
    fault.
91. **A row that keeps being throttled waits longer each time** (G-F37): at least `Retry-After`, at least 2 to the power
    of its generation in seconds, up to 64, spread up to twice that by its key hash, so no random source is read (O13).
    Inside one lease the waits double from one second. A row throttled through eight generations ends
    `outcome_unknown` with `effect.throttled`. The circuit breaker per target of Design 3.6 comes with C5 (O19).
92. **A safe effect keeps its repeat** (G-F38): an absence counts where the target vouches for it or where a second call
    is safe by nature; for a send never. This narrows decision 74.
93. **More rows wait for the row they build on** (G-F39): a List revision for its item; a move for a template folder
    when its payload names the folder in `folder_label`, which C4 writes. `destination` alone names no row.
94. **A wait never holds a sweep, and never lasts for ever** (G-F40). Waiting rows do not count toward `limit`; a sweep
    reads at most ten times `limit` due rows. A row waits only for a row this dispatcher could finish: a prerequisite
    it may not claim, not admitted or frozen, no longer holds it, and the target answers, once. Reviewer B proposed an alarm
    `effect.waiting`; a dispatcher built per sweep would raise it on every pass, so the target's answer replaces it.
95. **More names for an address** (G-F41): `recipient`, `toAddress`, `senderAddress`, `senderEmail`, `smtp` and
    `smtpAddress`; `to` and `from` only with a state as their value. Free text is not scanned for addresses: that needs
    a policy, and it would flag tokens.
96. **The static scans** (G-F42): `remove` is a delete name, and strings joined with `+` are read whole. `getattr`,
    `setattr` and `delattr` take a constant name, which the scans read, or work on `self`; this relaxes decision 89 for
    constant names. HTTP outside the adapters is already impossible: `test_static.py` bans the network modules there.
97. **A bug is a bug** (G-F43): an exception that is not a `CallError` raises `effect.adapter_bug`, is read once, and
    gets no second call. The alarm never carries the exception's text, which can hold payload. This replaces the alarm
    code of decision 86.
98. **Held rows are a metric, not an alarm** (G-F44): `Dispatcher.held()` counts the `intended` rows this dispatcher may
    not claim and names the oldest; the backlog of Design 5.9 adds them (C5). After a rollback to `report`, held rows
    are expected, and an alarm on every sweep would be noise.

## Decisions taken in C3 v2 (review EM14, C-05 to C-07)

71. **A call is checked right before it is made** (G-F18). The row must still be `calling` with this generation's
    fence, and its lease must last beyond the call's end, call timeout and clock skew included. A paused predecessor
    that lost the row starts no call. One that still holds it without room gives it back untouched: `intended`, no
    counted call. The check narrows the window to the moment between the read and the request; a target that checks
    the generation itself would close it, and no Microsoft target does.
72. **One lease holds one generation's work** (G-F18): the visibility wait, three call timeouts (first call, reconcile
    read, second call) and the clock skew are below the lease, checked at wiring. Every adapter aborts a call at its
    `call_timeout_seconds`.
73. **A late predecessor that knows its effect raises `effect.late_result`** (G-F18). It still writes nothing
    (decision 62); a person finds the effect by its key label, and the target ID is never stored in clear.
74. **Only a decisive absence justifies a second call** (G-F19). Every target says whether an absent read, after its
    visibility window, proves the call did not take effect (`absence_is_decisive`). An absence it cannot vouch for is
    recorded as `unreadable`; the absence of a send is never decisive.
75. **A 429 is no mutation** (G-F20, Design 3.6). `CallThrottledError` carries `Retry-After`. The dispatcher waits
    inside the lease, at most three times. Otherwise it gives the row back with a time before which no dispatcher
    claims it (`not_before`, a column of the store like `lease_until`, not a field of `action.v1`, so no revision 7 is
    needed). A throttled second call that does not fit ends `outcome_unknown` with `effect.throttled`.
76. **The claim asks the admission again** (G-F21). The dispatcher holds the current admission and the frozen
    mailboxes; `due` returns only rows it may claim, and a held row stays `intended` as it is. The wiring builds a
    dispatcher per sweep with the configuration in force (O19).
77. **A row without a target is never due** (G-F22). The wiring refuses an admission whose dispatchable effects lack a
    target. Reviewer B proposed to end such rows `outcome_unknown`; C3 v2 keeps them `intended`, because a misconfiguration
    fixed later should not leave work for a person.
78. **A row waits for the row it builds on** (G-F23): a folder for its parent, a rename for its folder, a send for its
    draft, while that row is `intended` or `calling`. In every other state the target decides: a missing parent is a
    404, a refusal. Reviewer B proposed to end a child `outcome_unknown` when its parent is; C3 v2 lets the target answer,
    because a parent whose response was lost may well exist.
79. **No content at any depth** (G-F24): a payload, a promoted payload and a work item are refused if any key, at any
    depth, names a body, a subject, an address, a person or a recipient list, in Graph's spelling or with underscores.
    `to` and `from` stay allowed: `workitem.v1` uses them for the states of its history. A draft in C5 composes its
    text and recipients at call time and stores neither.
80. **Every organization a job names is in the export** (G-F25): `readmodel.unknown_org`. The export definition must
    therefore carry carriers and parties too (EM08-Q11).
81. **The snapshot in force survives a restart** (G-F26). The store keeps the last accepted export per environment;
    `restore` checks it again like a new export. Until one is in force, `readmodel.absent` says why nothing links.
82. **Not adopted: G-F29.** Without a reported time, a notice's fact is its job and trigger, and a second notice for it
    is a repeat. That is what counting is for: CargoWise sending the same news twice. Adding `notification_id`, as
    proposed, would make every notice a new fact and hide exactly those repeats. A real second event on the same
    trigger needs the trigger's own time in the export (O20).
83. **Not adopted: G-F33.** A master category is reconciled by its name, which is unique and fixed (Design 2B.2, F38):
    a category of that name is the category. A different color is a drift line, reported weekly and never repaired by
    the system; ending the row `outcome_unknown`, as proposed, would only give the same fact to a person twice.
84. **Notices** (G-F27, G-F28): events, emitters and timings in the matrix are compared without case and surrounding
    spaces. A notice's job is read without surrounding spaces, and a time with `-00:00` in the branch zone, so one
    instant written two ways is one fact.
85. **Templates and promotion** (G-F30, G-F31): a client folder name collides with an area name after the same
    sanitizing and without case. A promoted shadow row takes the payload of the decision that promotes it; a row on its
    way keeps its own.
86. **Faults** (G-F32): any other exception from a call is read like a lost response, with `effect.adapter_error`. A row
    whose run fails is alarmed with `effect.dispatch_error`, and the sweep goes on.
87. **List revisions** (G-F34): rule 7 is the successor's list, and it does not name revisions. A successor never
    repeats one; the same generation may after a decisive absence, and the write carries `If-Match`, so a changed item
    is a 412.
88. **Both SQL schemas** (G-F35): crashes are keyed on the SHA-256 of the delta link in SQLite too, and a test holds the
    two schemas to the same tables and columns. Azure SQL runs READ COMMITTED, never SNAPSHOT isolation.
89. **Reviewer C's own findings, confirmed by EM14:** C-05, a Latin letter keeps its base letter in a folder name; C-06,
    exports in the order of their export time, and the same bytes again change nothing (Reviewer B's refinement); C-07, the
    delete and write scans see every way to name a delete or a write, and the package builds no name at run time.

## Decisions taken in C3 v1 (Design v3, 3.3, 3.4, 3.2, 1.4, 2B)

59. **The SQL store decides the winner.** Every state change is one conditional update that names the status and the
    generation it expects (`adapters/sql/sqlite.py`); the caller never decides by reading first. Times are passed in
    and stored as fixed-width UTC text, so text order is time order (O13).
60. **A shadow row is promoted, never duplicated.** When the mode later allows an effect that was recorded in shadow,
    the same decision promotes the existing row to `intended`; it keeps its key and its creation time
    (`effects/outbox.py`). A shadow decision never demotes a row that is already on its way.
61. **A definite refusal ends `outcome_unknown`.** `action.v1` revision 6 has no `failed` status, so a 4xx ends the row
    in `outcome_unknown` with the last result `absent` and the alarm `effect.rejected`; a person decides.
62. **A late predecessor writes nothing.** Design 3.4 allows its `published` under conditions; C3 is stricter: every
    write names its generation, so after a take-over only the successor's read decides.
63. **A failed read is unreadable,** never absent: it never justifies a call (the eDocs row of Design 3.4).
64. **A safe effect is judged by its state.** A category set or removed, a moved message or a scorecard file that is
    already as intended reads `present`, and the row is published without a call.
65. **The fakes share one SQLite world,** so two processes see the same target, and nothing is ever removed from it:
    labels are rewritten, folders renamed, messages moved. Fakes are marked FAKE; the eDocs fake is a SIMULATION.
66. **The export and its control file** are a PROPOSAL until the CargoWise administrator delivers the export
    definition (EM08-Q11): a JSON document with `branch`, `organizations` and `jobs`, and a control file with
    `exported_at`, `row_counts` and the SHA-256 of the export bytes. Anything that does not match is rejected whole,
    the previous snapshot stays, and an alarm names the reason.
67. **The mirror of `readmodel.v1` parses the fixture superset** and refuses every fixture field in production,
    including the three expected-result fields of a fixture's document request (O11 closed).
68. **A notice's fact** is its job, its triggering milestone and its reported time in UTC; a time that does not parse
    still separates facts by its text. A failed dispatch and a notice without job or trigger are counted apart.
69. **Template rows are recorded parent first,** one microsecond apart, so the dispatcher, which takes due rows by
    creation time, creates a parent before its children. A child's payload names its parent by the parent's key label.
70. **One rename key per folder.** `folder.rename` has the folder's business ID and nothing else (revision 6), so a
    second rename of the same folder is not recorded again; it stays a drift line for a person (O15).

## Decisions taken in C2 v3 and v4 (re-check EM13, U16)

48. **A wrapped reply header is cut, not escalated** (G-F07). Clients wrap a long `On … wrote:` line; treating it as
    unsplittable would send every such reply to a person. Cutting only moves text into the quote, which never links and,
    since G-F11, is scanned when the thread does not hold it. A header that a later line holds on its own is left to that
    line, so the line before it is not swallowed.
49. **A mid-line reply header needs a date** (G-F08): a four-digit year or a clock time between the opening word and
    `wrote:`. Every client writes one; prose does not. Separators and three header labels stay as in C2 v2.
50. **An HTML part glued to its quote is compared up to the marker** (G-F08). Reviewer B proposed to ignore the
    unsplittable alternative when references and intent agree; that would let `Thanks, no action needed. On … wrote:
    Where is S900000010?` pass beside a plain `Where is S900000010?`. Comparing the text before the marker closes both.
51. **A name on the closing line** (G-F09) is one to six tokens of letters, apostrophes, dots and hyphens, each
    capitalized or a particle (`van`, `de`, `la`, …), at most 80 characters. `Thanks, I will send …` stays new text.
52. **The quoted history is what the thread holds** (G-F11). A quoted line the thread memory does not hold is scanned:
    either the sender wrote it, or its parent arrived before V2 saw the thread. The first is the attack; the second
    sends a real quoted bank notice to a person, which is the safe direction. Open item O14 asks whether Kinward Freight's own
    signature or disclaimer contains a high-risk phrase.
53. **CSS is decoded before it is judged** (G-F12); a zero height or width hides only with `overflow: hidden` or
    `clip`, because without it the text still shows.
54. **G-F14 is not a finding.** ECMA-262 `$` without the `m` flag is the end of input (Node: `/^a$/.test("a\n")` is
    false), so `\Z` is the right translation; pydantic's mirror rejects a final line break as well (checked).
55. **`-00:00` takes the zone of its environment** (U16, Gandolfi Insight, November 29, 2026). RFC 3339 reads it as «offset
    unknown». V2 reads it as the wall time in the branch zone of the record it belongs to; in a daylight-saving overlap
    the earlier instant, in a gap the offset before it (`zoneinfo`, `fold=0`). Without an environment it is refused
    (`time.unknown_offset`), never guessed as UTC. The contract layer checks the format only, because `-00:00` is valid
    RFC 3339; the pydantic mirror takes the zone from `model.parse(..., local_zone=...)`. The read model's
    `exported_at` is read in the calendar's zone.
56. **No further review of C2 v3** (ENT29, Gandolfi Insight). The open questions are about frequency in real mail, which the
    realism corpus in C6 measures.
57. **O14: Kinward Freight's signature has no disclaimer with a high-risk phrase** (Gandolfi Insight's assessment). No code change; the
    scan of unseen quoted lines stays, and C6 shows it if the assessment is wrong.
58. **No mutation run for C2 v4** (ENT30, Gandolfi Insight). The last run is C2 v3's; `timestamps.py` and `model.py` changed
    since, with full branch coverage and the U16 tests.

## Decisions taken in C2 v2 (review EM12, C-04, O13)

37. **A line break in HTML text is a line** (EM12 G-F01), so a reply header inside a paragraph is found. A structural
    marker that starts inside a line of the new part, in HTML or in plain text, makes the message unsplittable: what
    cannot be cut safely goes to a person.
38. **Two alternatives must agree** (EM12 G-F02). The plain part stays the text V2 reads; when an HTML alternative
    exists, both are separated, and their new parts must name the same references and give the same intent. If not,
    the message is `unsplittable`, never linked and never drafted. The high-risk scan reads both.
39. **Near-signatures** (EM12 G-F03): a closing line counts with punctuation or symbols after it. A closing or a
    disclaimer of a prepared language (DE, PT) makes the message unsplittable, like its reply header. The list of
    closings is unchanged; whether more variants are needed is measured on the realism corpus in C6.
40. **The scan reads what the sender wrote** (EM12 G-F04): the new part, the signature, the disclaimer, the HTML
    alternative and hidden HTML. Quoted history stays out, so a quoted old notice does not flag the reply.
41. **Hidden HTML is not what a person sees** (EM12 G-F05). Elements hidden by an attribute or an inline style are not
    read for references; their text is still scanned for high risk. A stylesheet that can hide content by selector
    is not evaluated, so such a body never links on its own (question U14).
42. **No new review reason.** Disagreeing alternatives and a hiding stylesheet use `unsplittable`, so the contract
    stays as it is; whether the review list needs reasons of their own is question U15 for Design v3.
43. **Release gates assert exactly their names** (EM12 G-F06). The quote gate requires no link, no suggestion of the
    quoted job and the review list; the forward gate names the linked work item (`Outcome.forward_of`); the quote,
    canary and high-risk gates also send the HTML shapes of G-F01, G-F02 and G-F05.
44. **The parsers that failed open** (EM12, section 4): `CAT: SPM` is spam, `cat:phsh` phishing; RFC 5322 comments are
    removed before `dmarc=` is read, and of several DMARC results the worst counts. T28 still decides which header copy
    the tenant writes.
45. **C-04, the portable contract** (Logbuch v20). The schema layer translates every pattern to the ECMA-262 meaning
    before Python runs it and refuses engine-dependent constructs; `date` and `date-time` follow one RFC 3339 profile
    (`domain/timestamps.py`) in the schema layer, the pydantic mirror and the build. A business ID is `[!-~]{1,256}`
    instead of `[^\s]`. Key builders and window IDs match whole values and ASCII digits. Appendix D revision 6 adds
    eight rejecting cases (A26 to A29, W31, W32, E03, E04); the 106 cases of revision 5 are still rejected by the same
    layer for the same reason.
46. **O13:** a static test checks that `src/emh` reads neither the clock nor a random source.
47. **`PORTING.md`** describes how a port to another language keeps or gains quality; the decision of November 28,
    2026 (Logbuch v20) is that the reference stays Python.

## Decisions taken in C2 v1

22. **ENT28: one more reminder before the validity date** (Logbuch v16, section 3). `quotes.reminder_dates` adds a
    reminder `reminder_before_end_business_days` business days before the validity date, counted in the branch calendar
    (template version 3: 2). If that day is one of the desk's reminder days (7, 21, 28), only one reminder goes, the desk
    day's. If it does not lie after the sending day, it is dropped. It goes to the owner only, as `owner:staff:…`. Its key
    is `quote:{no}|reminder:end:{validity date}`: a repeated run is the same key, a corrected date a new fact. Template
    version 3 carries the field; version 2 is retired from the package.
23. **O10: the security verdict has its review reason** `security_verdict`. Only the verdict at the door sets
    `noise_spam_phish` (EM09 G-C03). Such an item is `new`, `assigned`, `review` or `done`, never `noise`, a wait or a
    link, and in review its reason is `security_verdict`, unless high risk outranks it. No filing proposal: it stays in
    the inbox. Contract, pydantic model and five rejecting cases (W26 to W30) agree.
24. **Finding C-03: the contract build stamped revision 4 as `x-revision: 3`.** A C1 defect in contract metadata, no
    behavior. Revision 5 stamps 5, and `test_c03_every_schema_carries_its_revision` proves it.
25. **Whatever goes to a person is not linked.** Any review reason turns a strict link into a suggested job, so an
    archived thread, a stale read model or a collision never links automatically.
26. **An unlinked forward is reviewed as `unsplittable`.** The closed list has no reason for it (question U11).
27. **A quoted token of another job blocks the strict rule**, because Design 2A.7 says «every other resolved token, at any
    level». The quoted job never links; the item goes to a person (question U12).
28. **Attachments are hashed on receipt**, in memory, within the cap, never parsed or stored, because a later forward can
    link only to an original whose hashes are known (ADR-014; question U13).
29. **Trust and the verdict read the topmost header only**, with the tenant's `authserv-id` for trust (T28 decides).
30. **Lookalike domains (U6):** the TR39 skeleton of the label as written, case-folded, for labels of five characters and
    more, when the labels differ; the same label under another suffix is a top-level swap, from eight characters, like the
    other permutations.
31. **High risk names `no_verified_phone`** when the job's organization has no verified number, or no job is named; the
    triggers stay in `risk.reasons`.
32. **Holidays are not in the calendar contract** (O12). Until Kinward Freight names them, a holiday counts as a business day.
33. **Static network test, scoped:** every module but `adapters/graph/client.py` stays free of network and process
    imports, as in C1; that one file may import httpx and `urllib.parse` and nothing else of the kind. import-linter adds
    the layer contracts on top.
34. **EM06 is not opened.** `build_contracts_v5.py` drops the holdout arguments and takes the template from the package.
35. **`test_ent26_pareto_properties` runs on hypothesis** (Logbuch v17, section 3).
36. **The MODEL rule set is unchanged.** A reviewed rule set needs the regression run on the realism corpus in shadow (C6).

## Decisions taken in C1

1. **The schemas stay the contract; pydantic mirrors them** (ADR-015, accepted in EM09).
   - Pydantic cannot export the schemas' conditionals (`if`, `then`), so the hand-written JSON Schemas of
     Appendix D remain the published contract.
   - The pydantic models implement the same rules as validators, plus the domain checks.
   - A test fails if field names, required fields or enum values drift. Every example passes both paths, and
     every one of the 79 rejecting cases of Appendix D, revision 3, is rejected by both.
2. **High risk enters with its review.** The contract forbids high risk outside `review` and `done`. The scan's
   fact therefore sets the risk reasons and moves the item to review in one step.
3. **Corroborating references match open jobs only;** job numbers match every job. A container is reused over time.
4. **References without a grammar** (PO, invoice, HBL, MBL) count only when the read model knows the exact value or
   a label in the text names them. They never link on their own.
5. **Numbers in a signature or disclaimer are ignored** by the link rule (Design 2A.5: never references).
6. **One check beyond the reference build:** a work item's history must be a chain.

## Decisions taken in C1 v2 (review EM09 and Logbuch v11)

7. **Every E2 job number must name exactly one job** (EM09 G-C01). A second job number without a match stops the
   link. A token with several matches agrees only if its matches include the linked job, so an LCL container on
   several open jobs does not block a named job; the stored work item lists every matched job in `matched_jobs`, so
   the contract checks the evidence instead of trusting a flag (EM11 G-E01).
8. **Spam and phishing never come from a rule** (EM09 G-C03). The security verdict at the door sets them, and they
   go to the inbox and the review list, never to `noise`. Noise from a content type needs a report type (G-C02).
9. **Canonical zones only** (EM09 G-C07). An alias such as `US/Central` is refused, not resolved: the list of branch
   zones is data and does not depend on how a system stores its zone files.
10. **Folder and category keys carry no template version** (found by Reviewer C while applying ENT26). Template
    version 2 would otherwise have re-keyed every folder and created each one twice.
11. **A passed client reply target is not a state** (EM09 U1). OD and the desk lead after twice the deadline follow
    from `due_at`; a wait cannot open without its deadline (G-C09).
12. **Gandolfi Insight's decisions:** a client wait closes by phone, counted separately (ENT25); client tiers A to E by
    Pareto (ENT26); the validity of a quote comes only from the quote (ENT27).

## Decisions taken in C1 v3 (review EM11 and Logbuch v16)

13. **A child folder is keyed by its purpose** (EM11 G-E03). `template:{name}|client:{code}|purpose:po`: a rename
    keeps the key, a new meaning needs a new purpose, and a master category keeps its name across versions, because
    Graph cannot rename one. No key reaches area 99 (U10).
14. **Recognition leaves ASCII alone** (C-02, U6). The real TR39 table maps `0` to `O` and `1` to `l`; applied to
    ASCII it would fold every job number. Only characters outside ASCII are mapped; the case-folded skeleton is kept
    for comparing domains in the high-risk scan (C2).
15. **Only a job number without a match stops a link** (EM11 U8). A container, PO or bill without a match is stored
    and shown, and does not block, because absence is not a contradiction.
16. **Per-item keys** (EM11 G-E04, U9). Teams posts, like drafts, moves and escalations, belong to one work item.

## Decisions taken in C1 v4 (open items O1, O2, O3 and O8)

17. **Property tests are hypothesis strategies** (O1). The eleven tests of `tests/property/test_properties.py` (15 test
    cases) draw their inputs from strategies, and the `ci` profile in `tests/conftest.py` derandomizes, runs 200 examples
    per test with a deadline of one second and keeps no example database, so every run tests the same cases. Explicit
    examples pin what a property must always see: the DST and week-53 minutes, a refused step, and a path into each of the
    ten states. The fact-machine walks follow a hint of the state table half of the time, so they leave `new`. The C1 v3
    AWB rate test now checks the exact rule behind the rates: of the ten final digits exactly one passes, the serial
    modulo 7.
18. **Branch coverage is a gate** (O2). coverage.py with `branch = true` measures `src/emh`; `fail_under = 95` in
    pyproject.toml is the gate, and `tools/tests_run.py` applies it twice: to coverage.py's total of statements and
    branches, and to the branches alone. Result: 100.0 percent of 512 branches, 100.0 percent in total.
    The trace substitute `tools/linecov.py` is retired.
19. **The mutation score is a gate** (O3). mutmut 3.9.0 mutates `src/emh/domain`; `tools/mutation_gate.py` computes
    MS = (K + T) / (N - E) and fails below 80 percent or when a survivor is not explained in `MUTANTS.md`. Every survivor of
    the first run (495) was killed by a new test or explained there. Equivalent means the same behavior for every input
    the domain accepts, or a change of free text only: the text after the stable code of a `DomainError`, which errors.py
    leaves to people, since callers and tests match on the code. Result: 100.0 percent; 94.2 percent if the free-text mutants counted
    against the score. mutmut does not reach module-level code, class bodies or decorated methods, so the pydantic
    validators of `model.py` and `rules.py` are tested but not mutated.
20. **jsonschema and PyYAML are checked against their stubs** (O8). types-jsonschema and types-PyYAML replace the
    `ignore_missing_imports` override; mypy --strict stays clean on 23 files, and fails without the stubs.
21. **No finding C-03.** No mutation showed a real defect, and the domain code is unchanged.

## Open items

| ID | Item | Today | Needs |
|---|---|---|---|
| O1 to O3, O5, O8 | hypothesis, branch coverage, mutation score, Unicode file, type stubs | closed in C1 v3 and v4; kept as gates in C2 | – |
| O4 | `uv.lock` with hashes, SBOM, pip-audit, gitleaks, bandit | **closed in C5 v1:** gates in `tools/tests_run.py` and CI (decision 151) | – |
| O6 | ISO 6346 edition and authority test vectors (EM08-Q21) | letter values, check digit, 27 EM03 containers cross-checked | the vectors |
| O7 | Houston job number grammar (W6) | the MODEL pattern `S9` plus eight digits, as data | W6 |
| O9 | reminders for short and long quotes | **closed in C2 v1 by ENT28** | – |
| O10 | a review reason for the security verdict at the door | **closed in C2 v1:** `security_verdict` in `workitem.v1`, revision 5 | – |
| O11 | the pydantic mirror of `readmodel.v1` that ADR-015 placed in C2 | **closed in C3 v1:** `domain/model.py` `ReadModel`, used by the loader | – |
| O12 | branch holidays in the calendar | not in the calendar contract; an empty set | Kinward Freight HOU-01; Design v3 |
| U11 | a review reason for a forward that links to no known original | `unsplittable` | Design v3 |
| U12 | does «every other resolved token, at any level» include quoted tokens? | **answered in C6 v2:** yes; on EM03 four messages quote a token of another job, and all four go to a person (decision 247) | – |
| U13 | ADR-014 and forwards: hash every attachment on receipt? | yes, in memory, within the cap | Design v3 |
| O13 | a test that the package reads neither the clock nor a random source | **closed in C2 v2:** `tests/static/test_clock_and_randomness.py` | – |
| U14 | hiding V2 does not evaluate: CSS selectors in a stylesheet, white on white, text outside the visible area | a stylesheet that can hide content stops an automatic link; colors and positions are not checked; EM03 has no hiding stylesheet (decision 247) | the next holdout, EM06b, with HTML bodies (Design 6.6) |
| U15 | review reasons of their own for disagreeing alternatives and a hiding stylesheet | `unsplittable` | Design v3 |
| O14 | does Kinward Freight's own signature or disclaimer contain a high-risk phrase? | **closed in C6 v2:** none of EM03's eight internal messages trips the scan, so Gandolfi Insight's assessment holds (decision 247); a quoted line the thread does not hold is still scanned (EM13 G-F11) | – |
| U16 | `-00:00` in a timestamp | **closed in C2 v4:** the zone of its environment; refused without one | – |
| T28 | which copy of `Authentication-Results` and `X-Forefront-Antispam-Report` is topmost in the stored MIME, also for journal and connector mail; whether Exchange writes a space after `CAT:` or a second `dmarc=` in a comment | V2 reads the topmost copy, tolerates the space and ignores comments | tenant test (ACCEPTANCE.md) |

| O15 | a second rename of the same folder (a tier change and back) | one `folder.rename` key per folder; the second stays drift | Appendix D revision 7: a rename counter in the business ID |
| O16 | Azure SQL | **closed in code in C5 v3:** `AzureSqlStore` on mssql-python, the schema fixed and checked by sqlglot; since C5 v4 type lengths, key widths and the grants by column are checked too, and the CI job `sql-server` runs with read-committed snapshot, deny probes and two sessions; that job has still not been seen green, since this environment cannot run it | the CI job green on the release's commit, then the schema and the users in a test database and in the pilot database (ACCEPTANCE.md) |
| O17 | the 20 notification scenarios of EM03 (N01 to N20) as tests | **closed in C6 v2:** the scenarios as data and tests of the counting rule and the notification matrix (decision 248) | – |
| O18 | per real target: the visibility window, whether an absence is decisive, the call timeout, what a 429 returns | the fakes declare 0 s, decisive (but the send and the move), 0 s; EM14 and EM16 list the open questions: whether a Graph move honors `If-Match`, what an unknown destination returns, whether an Outlook drag in a shared mailbox keeps the immutable ID | tenant tests per target (Design 5.10); increment C5 |
| O19 | writing adapters and the wiring per sweep | **closed in code in C7 v1:** the subscription writer (C5 v1) and the effect writers (C7 v1), both in modules only `emh.app` imports; each effect is switched on by `EMH_WRITERS` after its tenant test | the effect writers after the tenant tests (O18) |
| O20 | a second real event on the same trigger without a reported time | counted as a repeat (decision 82) | the trigger's own time in the notice rows of the export (EM08-Q11) |
| O21 | the clock offset of the pilot hosts | the lease inequality assumes a skew of 2 s; **since C5 v1** the sweeper compares its clock with the database's and alarms above 2 s | a measurement on the pilot hosts |
| O22 | contract changes C4 points to | a refusal by a person's prior act ends `outcome_unknown`; the filing matrix is its own file; a duplicate's move takes the next filing number; archive exceptions are keyed by name | Appendix D revision 7, with O15: a terminal status `superseded` for a refusal without a write (EM16), the matrix in config.v1, the review folder as a template key, exceptions keyed by identity; the pydantic mirror of config.v1 (ADR-015) and the mailboxes' directory IDs in it (C5) |
| O23 | Kinward Freight's document types and document-control numbers | five MODEL document types; the MODEL pattern `XXXX-SOP-n vN` | CargoWise document types (W2), document control of HOU-01; the realism corpus in C6 |
| O24 | a tool that lists PST items with their Message-ID; which roots keep persistent file IDs; the service's exact size limit | the import plan reads a listing through `PstLister`; only a MODEL lister exists; no root is confirmed; 157,286,400 bytes | IT's choice of an approved tool and its confirmation per root, before the import plan runs |
| O25 | the SharePoint library's columns and approval field; the eDocs interface | MODEL column names; moderation status 2 read as pending, the version as the major number; eDocs a SIMULATION | the tenant test of the library (O18, C5); WiseTech for eDocs (ENT2, EM08-Q13) |
| O26 | file owners and change stamps on Windows; whether reading a PST keeps Outlook from writing it | the local adapter reports no owner and no change stamp there | a resolver for Windows accounts, and a test on the pilot hosts; increment C5 |
| O27 | a category that a person removes while the response of V2's call is lost | V2 sets it again: the category's absence is decisive and setting it is safe to repeat (seen while building C4 v2, after G-F45) | whether a category's absence may be decisive, with the tenant test of categories (O18) |
| O29 | network isolation | every service has a public endpoint; the storage firewall must stay `Allow`, because the app has no virtual network integration (EM17, EM18-01). C5 v4 reconciles the gate (EM20-06): a test environment with synthetic mail may use an approved firewall rule; real mail needs O29 or Security's written, time-limited exception (runbook, Before the pilot, line 11) | private endpoints for Service Bus, SQL, Key Vault and storage, the Function app in a virtual network, private DNS, and Kinward Freight's network design (EM20-Q02) |
| O28 | the receiving pipeline's state between runs | **closed in C5 v3:** six mappings, tables in both schemas, no text and no Message-ID in clear (ADR-019); the restart test on the C2 gates | – |
| O30 | filing (IN8) and the deadline sweep in the page worker | **closed in C6 v1:** IN8 for each delivery in the item's transaction, the deadline sweep a timer of its own (decisions 208 to 213) | Kinward Freight's filing matrix and desks in its receiving configuration |
| O31 | a replay tool for dead letters | since C5 v4 a dead letter is one message with its immutable ID and received time, and the desk handles it by hand (runbook, Replay of dead letters) | a command that reads dead-lettered items again by their IDs, journals them and records who approved it (EM20-17, EM20-Q07) |
| O32 | row-level retention in the store | none: every table only grows; the time anchors are in ADR-019's data inventory; for the pilot an end-of-pilot review and the environment's disposition | Kinward Freight's schedule by table (EM20-Q09), then a reviewed migration and a DBA-run job that keeps deduplication safe (EM20-29) |
| O33 | the comparison mailbox in `report` while the pilot runs `limited` (Design 6.5) | config.v1 has one mode for every mailbox; the scorecard counts the comparison mailbox apart, but nothing keeps its effects in `report` once the pilot leaves it | a mode cap per mailbox in config.v1 revision 7 (with O22), before P4 |
| O34 | a team's own shipments | the per-shipment denominator is the branch's open shipments by mode, the same for every team (decision 216) | a desk or department field in the CargoWise export (W2, W21, EM08-Q11) |
| O35 | the scorecard page in SharePoint | the page and the draft stay `shadow` with the page in the row; `emh scorecard show --html` writes it; a week recorded before the writer exists stays shadow (decision 220) | the SharePoint writer and the draft writer after their tenant tests (O18, O19), and a decision whether to publish earlier weeks again |
| O36 | the step switches of config.v1 | only `steps.IN8` is read (C6 v1); IN1 to IN7 and IN9 are on whatever they say | each switch honored, or removed from config.v1 revision 7 |
| O38 | complementary cells | a suppressed mode cell can be bounded from the same team's "all modes" row and its other mode rows; the counts are messages and shipments of a team of at least five people, never of a person | data protection decides in the charter whether a second cell must be withheld with it |
| O37 | gaps and capture lag in the scorecard's quality (Design 6.4) | coverage, backlog and the read model's age are judged at the report; the store keeps each mailbox's last round only, so a gap within the week is not seen | a history of delta rounds, or the capture journal read by hour; scorecard.v1 has no field for gaps yet |
| O39 | a desk's own client list for its client folders (EM22 G-F88) | the client folders are those of the desk's owners, W21's client assignment, as the template plan builds them (decision 231) | a client list per desk in the template or the export (W21) |
| O40 | our own requests in the realism corpus | seven answers to requests the corpus does not contain are not scored and no wait is closed in the replay, so a false close has no case on EM03 (decision 242) | the requests REQ-04 to REQ-12 as data beside EM03, or a holdout with its requests (Design 6.6) |
| O41 | every party of a job in the read model | the sender rule and the drafts read a job's customer and carrier, and `party_org_codes` when the export fills it; EM03 fills none (decisions 236, 237) | the pilot export's party list (W2, `readmodel.v1` `party_org_codes`) |

## Layout

```
src/emh/domain/     the domain core (C1), with the branch calendar and ENT28 (C2), RFC 3339 times (C2 v2)
src/emh/inbound/    the receiving end, IN1 to IN7, pure or through ports (C2)
src/emh/adapters/   the Graph read adapter on httpx, the in-memory store (C2); the SQL store with the snapshot in force,
                    the export reader, the lost-response fakes of every target (C3); one store logic on SQLite and Azure
                    SQL, its statements and the receiving state's tables (C5 v3); typed unavailability (C5 v4)
src/emh/ports/      the effect, store and layout ports (C3); documents, files and the filing journal (C4)
src/emh/effects/    the outbox, the fence and the dispatcher with reconcile per target (C3)
src/emh/notify/     counting CargoWise's notices once per fact; the matrix check (C3)
src/emh/templates/  plan, apply and drift of a default inbox (C3)
src/emh/filing/     IN8 proposals, the matrix, routing, the review folder, retention, AP versions, controlled documents, PSTs, EWS (C4)
src/emh/measure/    the Monday Scorecard: charter, weeks, the scorecard document, its page and its outbox rows (C6 v1);
                    the corpus, the evaluation and the Message Trace baseline (C6 v2)
src/emh/app/        the webhook, wake-ups, the keeper, the handlers of the functions, settings, the RBAC probe, the CLI (C5);
                    IN8 in the worker and the deadline and scorecard sweeps (C6 v1); `emh eval` and `emh demo` (C6 v2)
src/emh/obs/        redaction, JSON logs, telemetry exporters, the alarm catalog, alarms and metrics (C5)
src/emh/contracts/  the nine schemas of Appendix D, revision 6 (`scorecard.v1` and `workitem.v1` at 7), read as ECMA-262 and RFC 3339
config/             MODEL rule set, template versions 3 to 5, pilot configuration, receiving settings, quote markers, metrics,
                    filing matrix, the measurement charter (C6 v1), the evaluation's policy (C6 v2)
app/                the Function app: function_app.py, host.json, requirements.txt from uv.lock (C5)
infra/              Bicep: main.bicep, eight modules (the workspace link since C5 v2), a parameter file per environment (C5)
exchange/           the PowerShell module EmhExchange, its MODEL data and the Pester tests (C5)
.github/workflows/  ci, nightly mutation, release, deploy (C5)
tests/              unit, inbound, effects, filing, measure (C6 v1), eval (C6 v2), app, obs, release, property, fault, clock, v1risks,
                    contract, static, sql, store (the conformance suite and two sessions, C5 v3 and v4; the sweep columns,
                    C6 v1); support (MODEL mails, Graph fake, app fakes, MODEL work items for C6)
data/unicode/       the TR39 confusables file for Unicode 18.0.0, pinned (O5)
corpus/realism/     EM03 read model and corpus (Reviewer A, synthetic), their seal and the scenarios N01 to N20 (C6 v2); the EM06
                    holdout is not in the package
demo/              the offline demo's README; `emh demo` writes demo/out/ (C6 v2)
tools/              build_contracts.py (build_contracts_v6.py), tests_run.py, mutation_gate.py, lint_layers.py, supply_chain.py
docs/               permissions.md, runbook.md, the Azure SQL schema and its user scripts (sql/) (C5)
docs/adr/           ADR-015 to ADR-019
uv.lock, SBOM.cdx.json  the lock with hashes and the CycloneDX SBOM of the app's requirements (C5)
MUTANTS.md          the mutation score, the runs, every equivalent mutant (O3)
TESTS_RUN.md        the real output of tools/tests_run.py
PORTING.md          how to move the code to another language without losing quality
```
