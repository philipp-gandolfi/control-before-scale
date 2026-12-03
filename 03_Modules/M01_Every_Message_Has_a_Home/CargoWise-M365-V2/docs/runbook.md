# Runbook · Every Message Has a Home, V2

Increment C7 v2, version 0.7.0.dev2. Design v3, sections 3.3, 3.4, 5.8, 5.9, 6.4 and 6.6; Engineering Standard v2,
section 6; reviews EM18, EM19 and EM20; ADR-019.
This runbook is for the person on call at Kinward Freight IT who did not build V2. It names roles, not people: Kinward Freight IT
writes the names, the response times and its incident system into its own copy before the pilot (EM18-Q01). Every
value in angle brackets (`<vault>`, `<app>`) is a placeholder; every address and ID in examples is a MODEL value
(RFC 2606).

**Words used here.** A *wake-up* is a queue message that tells V2 which mailbox has work; it holds a mailbox code, a
reason and a time, never mail. A *delta round* reads all pages of changes of one folder and saves the new position
(the *cursor*, table `dbo.delta_cursor`) when it ends. A *subscription* is Graph's promise to notify V2 of new
messages in one mailbox's inbox. An *outbox row* is a database record of an action V2 plans; a *held* row waits for a
person or a decision. The *page worker* reads a woken mailbox; the *store* is V2's Azure SQL database. A *dead letter*
is a message V2 failed on twice and set aside for a person (table `dbo.dead_letter`); the dead-letter queue of Service
Bus is something else.

## Who may change what

Read this page first. A change here can open V2 to the internet, cut it off, or let it read more than the pilot.

| What | Approves | Carries it out | How, and the check afterwards |
|---|---|---|---|
| The storage firewall of the Function app's storage account | the Azure platform owner | the same | Not in C5. `main.bicep` accepts only `storageDefaultAction = 'Allow'`: a firewall that denies would cut the app off its host and deployment storage, because the app has no virtual network integration yet (O29). Changing that is a design change, not a runbook step. |
| The SQL Server firewall (`sqlFirewallRules`), for the Function app | the Azure platform owner, with Kinward Freight IT security for real mail | an Azure operator, just in time | a change to `infra/params/<env>.bicepparam`, deployed with `deploy.yml` after the reviewers of `<env>-apply` approve. A deployment adds and updates rules but does not remove a rule that left the file: remove the live rule with `az sql server firewall-rule delete` under the same change record, then check `az sql server firewall-rule list`. A rule `0.0.0.0` admits all of Azure and needs its own decision by Security; for real mail see [The SQL store](#the-sql-store), step 5. |
| A SQL firewall rule for a DBA's workstation | the Azure platform owner | an Azure operator, just in time | one address, named after the change record, removed by the same operator when the task ends; list the rules before and after (`az sql server firewall-rule list`) |
| The Key Vault's network settings | Kinward Freight IT security | an Azure operator, just in time | only with a tested path for the app's identity to the vault; then check that the Key Vault references still resolve ([Start](#start), step 4) |
| The clientState secret | Kinward Freight IT security | a security operator with *Key Vault Secrets Officer* on this vault, just in time | [The clientState secret](#the-clientstate-secret) |
| Grants of the app in Entra ID (tenant-wide consent) | Kinward Freight IT security | an Entra administrator, just in time | removing any tenant-wide Mail.Read before T3; see [Permission change](#permission-change) |
| RBAC for Applications in Exchange, and the pilot group's members | Kinward Freight IT security, with the pilot lead of HOU-01 | an Exchange administrator, just in time | `exchange/EmhExchange`, `-WhatIf` first; [Permission change](#permission-change) |
| The pilot and control mailboxes (`mailboxes`, `controlMailboxes`) | the pilot lead of HOU-01 with Kinward Freight IT | an Azure operator | the parameter file and a deployment; the pilot group in Exchange must hold the same mailboxes, and there is at least one control mailbox |
| The SQL schema and the database users (roles `emh_runtime`, `emh_loader`, `emh_reader`) | the release owner, with Kinward Freight's DBA and Security | a named DBA, a member of the server's Entra admin group just in time | [The SQL store](#the-sql-store), steps 1 to 4: the script's SHA-256 against the release's `SHA256SUMS`, a verified empty target, the recovery point noted first, the checks afterwards in the change record. The schema is a baseline, applied once; no workflow runs DDL. A later change is a reviewed forward migration of its own; there is none yet: C6 v1 adds two columns to the baseline before any database holds it, so a database built from C5 v5 is built again. |
| Rows of the database: correcting or deleting any | Kinward Freight Records and Legal, with the DBA | a designated DBA, through a reviewed and audited procedure | never the runtime, which holds no DELETE and updates only the columns V2 sets; the filing journal also refuses UPDATE and DELETE through its trigger. A DBA can hold the rights to disable a trigger or truncate a table: such a step needs this row's approval and is recorded. |
| Bringing a CargoWise export into force | the CargoWise export owner | the export operator, a member of `emh_loader` | `emh readmodel load` ([The SQL store](#the-sql-store), step 6) |
| The receiving configuration (`receiving/`, `receivingDir`) | its owner at Kinward Freight, who signs its digest | a release | [The SQL store](#the-sql-store), step 7 |
| The page worker and the three sweepers (`pageWorker`) | the pilot lead of HOU-01 with Kinward Freight IT; for real mail also Security ([Before the pilot](#before-the-pilot), line 11) | a release and a deployment | [The SQL store](#the-sql-store), step 8; switching off at once is [Stop](#stop) |
| The measurement charter and the metric catalog (`scorecard.yaml`, `metrics.yaml` in `receiving/`) | the branch manager HOU-01, the IT lead and data protection, who sign their digest (Design 6.5) | a release | [Monday Scorecard](#monday-scorecard) |
| The mode, `report` or `shadow` | the pilot lead of HOU-01 with Kinward Freight IT | a release and a deployment | [Mode change](#mode-change). The stages of `limited` are not in C5. |
| Restoring the database | the incident authority, with the DBA | an Azure operator with the right to restore, and the DBA | [The SQL store](#the-sql-store), step 12 |
| On-call read access to the database (`emh_reader`) | Kinward Freight IT security | the DBA, for an on-call group | membership of that group just in time; it sees the `ops_*` views and nothing else |
| Freezing a mailbox | the on-call person, at once | the on-call person | [Freezing a mailbox](#freezing-a-mailbox); thawing needs the pilot lead |
| Stopping V2 | the on-call person, under incident authority | the on-call person | [Stop](#stop) and [Emergency stop](#emergency-stop) |
| The GitHub environments `<env>` and `<env>-apply` and their reviewers | the GitHub organization owner | the same | `<env>-apply` requires at least one reviewer other than the person who starts the deployment |

**Alerts.** Azure Monitor sends every alert to the action group `ag-emh-oncall`, which mails `alertEmail` (MODEL:
`emh-oncall-prod@kinward-model.example.org`); Kinward Freight IT adds its paging route there. Severity 1 means act now, 2 the
same working day. A notice (3) alerts only when one code repeats more than `noticeThreshold` times (MODEL: 20) within
an hour; single notices stay in the logs for the next review.

## What runs in C5

- **On:** the webhook and the lifecycle endpoint (they check notifications and queue wake-ups), the delta timer every
  five minutes (it keeps the subscriptions, queues one wake-up per mailbox that is not frozen and logs `timer.done`),
  and the RBAC probe on demand (it reads only the ID of each pilot and control mailbox's inbox folder).
- **Off by default:** the page worker and the three sweepers. The page worker reads the inbox when triggered and,
  since C6 v1, files each delivery it reads (IN8) as proposals. The outbox sweeper checks the database clock and
  counts pending proposals. The deadline sweeper (C6 v1) acts on waits whose deadline passed, every five minutes; the
  scorecard sweeper (C6 v1) records each week's Monday Scorecard once its Monday 08:00 in Houston has come. All four
  start disabled: their app settings `AzureWebJobs.delta_page_worker.Disabled`, `AzureWebJobs.outbox_sweeper.Disabled`,
  `AzureWebJobs.deadline_sweeper.Disabled` and `AzureWebJobs.scorecard_sweeper.Disabled` stay `true`, and
  `EMH_PAGE_WORKER` stays `false`, until the Bicep parameter `pageWorker` is `true` (see
  [The SQL store](#the-sql-store)). Since C5 v3 they are wired to the store on Azure SQL (O16), with the receiving
  pipeline's state in it (O28). While they are off, V2 reads no mail.
- **With the worker on** (`report` or `shadow` only): it reads each woken mailbox's inbox, keeps work items, the
  journal and the pipeline's state in the database and records proposals as `shadow` rows. It sends, moves or
  categorizes nothing: there is no writing adapter for mail (O18, O19), and `limited` and `write` are refused at
  start. The timer then also watches the store: a mailbox without a completed round and a read model past its age.
- **Wake-ups** wait on the queue `wake` and expire after one day without moving to its dead-letter queue. Counts in
  the portal can lag the expiry.

**Two states, two sets of alarms.** Each alarm section below says under **In C5** whether it is raised with the
worker off, with it on, or not at all in C5.

- *Worker off:* `webhook.*`, `subscription.*`, `outage`, `queue.dead_letter`, and the database's own metric alerts
  `sql.*` once the database exists.
- *Worker on,* in addition: `capture.*`, `readmodel.*`, `store.unavailable`, `clock.skew`, `effect.key_collision`,
  since C6 v1 `deadline.backlog` and `scorecard.stale`, and since C6 v2 `config.missing`, `charter.invalid`,
  `deadline.silent` and `scorecard.silent`.
  Another `effect.*` code means that something dispatches where C5 has no target: switch the worker off
  ([Stop](#stop)) and escalate to the application owner.

Sections and steps that need a later release say **Not in C5** and describe what that release will do.

## Before the pilot

Kinward Freight IT holds the pilot's approval until each line below has been shown and recorded (EM18, EM20). The
[tenant tests](#tenant-tests) give the commands.

1. Both GitHub environments of the deployment exist, each with its federated credential; `<env>-apply` has reviewers.
2. The what-if of the release was read, and it changes only the resources and the mailboxes intended.
3. The clientState secret is set and resolved; both Graph URLs pass Graph's validation.
4. A real message to a pilot mailbox produced one accepted notification and no `webhook.*` alarm; the `resource`
   string of that notification is recorded in `ACCEPTANCE.md` (EM17).
5. T3 passed both halves, with at least one control mailbox, after the propagation time.
6. A forced queue failure answered 503 and raised `webhook.queue`, and that alert reached the on-call phone.
7. A planned rotation of the secret ran as described below, with no refused notification.
8. Application Insights holds no `validationToken`, no address, no subject and no body after a test day.
9. The CI job `sql-server` is green on the release's exact commit; its run ID is recorded.
10. **Test environment, synthetic mail only:** a database of its own was set up ([The SQL store](#the-sql-store),
    steps 1 to 7), the worker was switched on in `report` for MODEL test mailboxes only (step 8), the database tenant
    tests passed and are recorded in `ACCEPTANCE.md`, and the worker was switched off again.
11. **Real mail:** O29 is in place, or Kinward Freight IT Security approved a written, time-limited exception with a tested
    path (EM20-Q02); the pilot database passed steps 1 to 7 on its own; the receiving configuration's signed digest
    and an accepted snapshot are in force; a restore was tested and timed (step 12); IT signed off. Only then step 8
    for the first approved mailbox, in `report`.

## Start

1. Record the tag, the commit and the run ID of `release.yml` that built the package.
2. Start `deploy.yml` for the environment with that run ID (`release_run`). The first job (environment `<env>`) logs
   in with OIDC and writes the what-if of the same run as an artifact; read it. The reviewer of `<env>-apply` approves
   the second job, which applies it. Each job needs the variables `AZURE_CLIENT_ID`, `AZURE_TENANT_ID`,
   `AZURE_SUBSCRIPTION_ID` and `EMH_RESOURCE_GROUP` and a federated credential for its own environment name.
3. In a new environment, set the clientState secret as [below](#the-clientstate-secret).
4. Refresh the Key Vault references: `az rest --method post --url "https://management.azure.com<app resource ID>/config/configreferences/appsettings/refresh?api-version=2022-03-01"`.
   Then list their state with `az rest --method get --url "https://management.azure.com<app resource ID>/config/configreferences/appsettings?api-version=2023-12-01"`:
   `EMH_CLIENT_STATE_SECRET` must show as resolved. An unresolved secret stops the app on purpose.
5. Within five minutes `AppTraces | where Message == "timer.done"` shows a record; its field `items` counts the
   subscriptions created, `count` the mailboxes woken. `AppMetrics | where Name == "emh.subscription.lifetime_s"` then
   shows each pilot mailbox with about three days left. Graph has validated both URLs before it created any.
6. Send one MODEL message to a pilot mailbox. Within a minute `AppMetrics | where Name == "emh.webhook.notifications"`
   counts it with the outcome `accepted`, and no `webhook.*` alarm appears.
7. Run the [tenant tests](#tenant-tests). Leave the worker and the sweeper off, except in the test environment of
   line 10 of [Before the pilot](#before-the-pilot), and for real mail until line 11 holds.

## Stop

- **The page worker and the sweepers, at once.** One change sets all five settings, so no function is left
  running and the timer stops watching what is held:

  ```powershell
  $target = @('--subscription', '<subscription>', '--resource-group', '<group>', '--name', '<app>')
  $hold = @(
      'AzureWebJobs.delta_page_worker.Disabled=true',
      'AzureWebJobs.outbox_sweeper.Disabled=true',
      'AzureWebJobs.deadline_sweeper.Disabled=true',
      'AzureWebJobs.scorecard_sweeper.Disabled=true',
      'EMH_PAGE_WORKER=false'
  )
  az functionapp config appsettings set @target --output none --settings @hold
  if ($LASTEXITCODE -ne 0) { throw 'The change is not confirmed: check the app state and stop the whole app.' }
  $query = "[?starts_with(name, 'AzureWebJobs.') || name == 'EMH_PAGE_WORKER'].{name:name, value:value}"
  az functionapp config appsettings list @target --output table --query $query
  ```

  The app restarts. Check that the four `Disabled` values read `true`, that none of the four functions has an
  invocation after the restart (`AppRequests | where Name in ("delta_page_worker", "outbox_sweeper",
  "deadline_sweeper", "scorecard_sweeper")`), and that `timer.done` and the webhook recover. Then put `pageWorker = false` into the environment's parameter file: a deployment writes the settings from
  Bicep again and would switch the worker back on. Hold deployments of that environment until the file says so.
- **All of V2:** `az functionapp stop --subscription <subscription> --resource-group <group> --name <app>`. Check that
  `az functionapp show ... --query state` answers `Stopped` and that no `timer.done` follows within ten minutes (calls
  in flight may still finish). Record the time and the mailboxes affected. Use this when the app itself or its scope
  may be unsafe, under incident authority.
- **What a stop costs.** Graph retries a notification for up to four hours and then drops it; V2's subscriptions run
  out within three days if the timer does not renew them; queued wake-ups expire after a day. With the worker off,
  nothing is read in any case. With the worker on, the first delta round after the restart reads on from each
  mailbox's cursor, so mail that arrived meanwhile is read then; notifications of the stop are not replayed, and a
  rejected delta token (`410`) starts a full resynchronization ([capture.resync](#alarm-capture-resync)). Record the
  last completed round of each affected mailbox before the stop (`SELECT * FROM dbo.ops_progress`).
- **Resume,** after approval: set the five settings back (or deploy with `pageWorker = true`), then check, for every
  affected mailbox: the four `Disabled` values; the age of the queue `wake`; no `store.unavailable`; the snapshot in
  force (`SELECT snapshot_exported_at FROM dbo.ops_store`); a completed round after the resume time in
  `dbo.ops_progress`; and every new dead letter accounted for ([Replay of dead letters](#replay-of-dead-letters)). A
  restarted timer or one webhook notification alone does not prove that capture resumed. For the whole app:
  `az functionapp start ...`, then steps 5 and 6 of [Start](#start).
- **Another single function:** list the names with `az functionapp function list ...`, then
  `az functionapp config appsettings set ... --settings "AzureWebJobs.<name>.Disabled=true"`. The app restarts. Check
  that the function has no new invocations and that the others recover. Without `webhook` Graph retries and then
  drops notifications; without `lifecycle` lifecycle events fail; without `delta_timer` no subscription is renewed
  and `outage` alerts after fifteen minutes. A deployment resets the settings to Bicep, so a lasting change belongs
  in Bicep. An administrator holding the master key can still call a disabled HTTP function.

## Mode change

`limited` and `write` need at least one effect writer that has passed its tenant test (C7 v1, `docs/tenant-tests.md`).
The app refuses them at start otherwise. config.v1 refuses a stage of `limited` whose tenant test has not passed
(Design 5.10).

**Switching a writer on** (C7 v1). The pilot lead and Kinward Freight IT approve each effect after its test.

1. Write the effect into the parameter `writers` of the environment's parameter file, comma-separated, for example
   `category.set,category.remove`. For `limited`, write the stages into `stages` (`L1` categories, `L2` drafts, `L3`
   folders and moves). For `scorecard.publish`, write the library's drive ID into `scorecardDrive`.
2. Deploy, as in steps 1 and 2 of [Start](#start). Check `EMH_WRITERS`, `EMH_STAGES` and `EMH_MODE` afterwards.
3. Until the next sweep has run, a new row of that effect is `intended`, and older `shadow` rows stay as they are.
   `SELECT effect, status, calls FROM dbo.ops_actions WHERE status <> 'shadow'` shows what the sweeper did.
4. To switch a writer off, take it out of `writers` and deploy. Rows already `intended` then have no target and wait;
   nothing is written. To stop at once, freeze the mailboxes ([Freezing a mailbox](#freezing-a-mailbox)).

Between `report` and `shadow`: the pilot lead and Kinward Freight IT approve. Set `mode` in the environment's parameter file
and use steps 1 and 2 of [Start](#start). After the deployment check `EMH_MODE` and both `Disabled` settings. A row
stays as it was recorded; only new proposals take the new mode. After the cutover time, the next MODEL proposal shows
the new mode with `status = 'shadow'` and `calls = 0`, and nothing else changed:
`SELECT * FROM dbo.ops_actions WHERE status <> 'shadow' OR calls <> 0` returns no row, and the rows before the cutover
match the baseline you recorded. Check a candidate config.v1 with `emh config validate <file>` (it must answer `ok`).
If the mode or the worker's state is not what you expected, use [Stop](#stop).

## Freezing a mailbox

1. Read the current value: `az functionapp config appsettings list ... --query "[?name=='EMH_FROZEN']"`.
2. Add the business code, keeping every code already there:
   `az functionapp config appsettings set ... --settings "EMH_FROZEN=<codes, comma-separated>"`. The app restarts.
3. Check the setting, and that the next `timer.done` counts one mailbox less.
4. Put the same code into `frozen` in the environment's parameter file in a pull request: every deployment sets
   `EMH_FROZEN` to that parameter, so a freeze that is only an app setting ends with the next deployment.
5. To thaw, with the pilot lead's approval, remove only that code in both places and check that `timer.done` counts it
   again and that a round completes for it (`dbo.ops_progress`).

What a freeze holds: the timer wakes the mailbox no more; with the worker on, the worker skips every wake-up of a
frozen mailbox before it reads anything, whether the timer, a notification or an earlier queue message sent it; and
the sweeper leaves the mailbox's outbox rows (Design 0.5, M26). The subscription and its notifications go on; after
the thaw the first round reads on from the cursor. Prove the hold once in the test environment before you rely on it
for containment: freeze a MODEL mailbox, send it a message, and check that `dbo.ops_progress` and `dbo.ops_journal`
do not move for it. To stop notifications for one mailbox, remove it from `mailboxes` through a deployment; its
subscription is then outside the list, is never renewed and runs out.

## Reversal

**Not in C5:** C5 moves nothing. In a later release every move has a reversal key. A reversal is made only when a
person asks for it: map the key to the original move in the journal, check that the message is in the same mailbox
and still where V2 put it, and stop if it is missing, unreadable or moved on by a person. The reversal reads first and
refuses without a write when a person moved the message (Design 5.8, C4). Never retry an unknown result without the
reconciliation of [effect.outcome_unknown](#alarm-effect-outcome-unknown).

## Replay of dead letters

There is no replay command in C5 (`emh replay` is **Not in C5**). Since C5 v4 a dead letter is one message: an item
the pipeline failed on twice. V2 recorded its mailbox, folder, immutable ID and received time in `dbo.dead_letter`,
finished it in the journal and went on with the page. The cursor never moves past an item that is neither finished
nor dead-lettered, so apart from messages that left the mailbox before V2 read them
([capture.gone](#alarm-capture-gone)), the dead letters are the whole gap. The dead-letter queue of Service Bus holds
wake-ups, not mail ([queue.dead_letter](#alarm-queue-dead-letter)); never use it to repair anything.

1. **See it:** `SELECT seq, mailbox, folder, received_at, reason FROM dbo.ops_dead_letters ORDER BY seq` (on-call,
   `emh_reader`).
2. **Hand it to the desk:** tell the desk lead of that mailbox that the message received at that time (UTC) needs a
   person: V2 did not decide it. The desk finds it in Outlook by its received time and handles it by hand.
3. **Watch the rate:** more than one dead letter an hour in a mailbox, or a reason other than `item_crashed_twice`,
   means the cause is not one message. Freeze the mailbox ([Freezing a mailbox](#freezing-a-mailbox)) and escalate.
4. **For engineering,** the DBA reads the immutable ID of that row from `dbo.dead_letter`; it goes into the incident
   record, not into a ticket of the desk.
5. Never edit the journal, the cursor or a dead letter, and never delete one.

Closed when the desk has handled each message and recorded it, and the cause is fixed in a release. A replay tool, if
one comes, reads the items again by their immutable IDs and journals them like any other (O31).

## Cursor reset

**Not in C5.** Never set a cursor by hand, and never write a delta link into it. A token that Graph rejects starts a
named full resynchronization by itself ([capture.resync](#alarm-capture-resync)). A manual reset will need an approved
tool that resets one folder, keeps the old state for recovery, blocks other writers of that cursor and starts an
audited round; until it exists, there is no manual reset.

## Permission change

1. **Inventory** what exists: in Entra, the app's API permissions and admin consent (a tenant-wide Mail.Read must be
   absent); in Exchange, `Get-ManagementScope '<scope>' | Format-List Name, RecipientFilter`,
   `Get-ManagementRoleAssignment -RoleAssignee <ObjectId> | Format-List Role, CustomResourceScope` and the members of
   the pilot group; in Azure, `az role assignment list --assignee <principal ID> --all`.
2. **Connect** from PowerShell 7.6 with the just-in-time Exchange role: `Connect-ExchangeOnline`, then
   `Import-Module ./exchange/EmhExchange` and `Assert-EmhModule -Pins (Import-PowerShellDataFile <approved pins file>)`.
   The pins in `exchange/data/pins.model.psd1` are MODEL values; Kinward Freight IT replaces them with the verified version and
   manifest hash of ExchangeOnlineManagement.
3. **Preview:** `Set-EmhRbacForApplication -App <identity map> -PilotGroup '<distinguished name of the pilot group>' -WhatIf`.
   The identity map holds the runtime's client ID (`AppId`), its service principal's object ID (`ObjectId`) and a
   display name. The group is named by its distinguished name, which the `MemberOfGroup` filter requires. The function
   stops before it writes if a scope of that name has another filter or a role is assigned with another scope.
4. **Apply** without `-WhatIf` and record the output. Removing an old grant, scope or assignment is a decision of its
   own, made outside V2 (`Remove-ManagementRoleAssignment`, `Set-ManagementScope`), with its own record.
5. If the set of roles changes, change `docs/permissions.md` in the same pull request; CI compares them.
6. Exchange applies app permissions after 30 minutes to two hours. Then run T3 ([tenant tests](#tenant-tests)).

## Emergency stop

1. If V2 itself or its scope is unsafe, stop the Function app under incident authority ([Stop](#stop)) and check the
   state and the time of the last `timer.done`.
2. Record the running release, `EMH_MAILBOXES`, `EMH_FROZEN` and the alarms of the last hour.
3. Short of a stop: freezing every mailbox is a processing hold (the worker checks the freeze before it reads), and
   switching the worker off ([Stop](#stop), first item) ends all reading of mail.
4. To roll back, start `deploy.yml` with the earlier release's run. Read that what-if first, keep any freeze and the
   worker's state in the parameter file, and run steps 4 to 6 of [Start](#start) afterwards. The schema only goes
   forward: before rolling the app back to a release that did not know the current schema, engineering confirms in
   writing that the older release works on it; otherwise keep the worker off.
5. What a rollback does not undo (Design 5.8): RBAC for Applications and Entra grants, Graph subscriptions (they run
   out), the SQL schema, folders and master categories that provisioning created, auto-expanding archiving, a draft a
   person sent, a sent scorecard mail.

## The clientState secret

V2 has one secret, the key of the subscriptions' clientState: each mailbox's clientState is an HMAC of the tenant and
the mailbox under it, and the webhook accepts no notification without it. Graph cannot change the clientState of a
subscription, and it refuses a second subscription for the same mailbox while the first lives (409). So a rotation
replaces subscriptions, and the webhook accepts the previous secret while it does.

- **Set it (a new environment):** Kinward Freight IT security generates at least 32 characters (64 hex digits are usual) by its
  approved method into a protected file, then
  `az keyvault secret set --vault-name <vault> --name emh-client-state --file <protected file> --encoding utf-8 --output none`.
  The value never goes on a command line, into a shell history, a ticket, a parameter file or a workflow. Dispose of
  the file by Security's procedure, then refresh the references ([Start](#start), step 4).
- **Rotate it (planned):**
  1. Write the current value into the secret `emh-client-state-previous` the same way.
  2. Deploy with `clientStatePrevious = true` in the parameter file; check that `EMH_CLIENT_STATE_SECRET_PREVIOUS`
     resolves.
  3. Write the new value into `emh-client-state` and refresh the references.
  4. Within five minutes the keeper sees the old subscriptions as an earlier generation. It renews none of them,
     shortens each to end within an hour, and creates the new one as soon as Graph accepts it (a 409 meanwhile is
     waiting, not an alarm). Notifications of the old subscriptions still pass with the previous secret.
  5. After about 70 minutes, check that `emh.subscription.lifetime_s` shows every mailbox with about three days left
     and that no `webhook.client_state` notice appeared.
  6. Deploy with `clientStatePrevious = false`, then disable `emh-client-state-previous` by Security's procedure.
- **After a compromise:** Security decides. Skip steps 1 and 2: without a previous secret, notifications of the old
  subscriptions are refused as notices until they end, within about an hour once the keeper has shortened them. The
  timer keeps waking every mailbox, so with the worker on each round reads on from its cursor; record the time.

## The SQL store

C5 v3 and v4 (O16, O28; ADR-019). The database is the one `infra/modules/sql.bicep` creates, empty; its Entra admin is
the group in `sqlAdminGroupName`. The store keeps hashes, identifiers and codes, never a body, a subject, an address
or a Message-ID in clear: an earlier message of a thread is read again from the mailbox when a reply names it, and
read before the item's transaction opens. What each table holds, and for how long, is ADR-019's data inventory.

**Names.** Bicep, app settings, database objects and log events, as they appear in a what-if and in Azure:

| Bicep parameter | App setting | What it means |
|---|---|---|
| `sql.outputs.fqdn` (from the SQL module) | `EMH_SQL_SERVER` | the server, `<name>.database.windows.net` |
| `sql.outputs.databaseName` | `EMH_SQL_DATABASE` | the database, `emh` |
| `receivingDir` | `EMH_RECEIVING_DIR` | the receiving configuration's folder in the app package, `receiving` |
| `mode` | `EMH_MODE` | `report` or `shadow` |
| `pageWorker` | `AzureWebJobs.delta_page_worker.Disabled`, `AzureWebJobs.outbox_sweeper.Disabled`, `EMH_PAGE_WORKER` | `false`: both functions disabled and the timer not watching; `true`: both enabled and watched |
| `sqlBackupRetentionDays`, `sqlLongTermWeeklyRetention` | none | the database's point-in-time restore window and its weekly long-term backups |

The database objects: 16 tables, among them `dbo.delta_cursor` (a folder's cursor), `dbo.journal`,
`dbo.dead_letter`, `dbo.workitem`, `dbo.action` and `dbo.snapshot`; the views `dbo.ops_progress`, `dbo.ops_journal`,
`dbo.ops_actions`, `dbo.ops_dead_letters` and `dbo.ops_store`; the roles `emh_runtime`, `emh_loader` and
`emh_reader`. The log events: `worker.done`, `worker.no_readmodel`, `worker.configuration` (with the configuration's
`digest`), `timer.done`, `sweeper.done`.

1. **Preflight, by the DBA** (EM20-01, EM20-02). Record in the change record the subscription, the tenant, the
   server's FQDN from the deployment's outputs, the database, and the name and object ID of the Entra admin group.
   Activate the approved membership of that group. From the approved workstation or jump host, get a firewall rule
   for its one address ([Who may change what](#who-may-change-what)) or the approved private route, and wait for it
   to take effect. Use the approved build of the Go `sqlcmd`, checked with `sqlcmd --version`, and sign in in the
   browser as yourself:

   ```powershell
   $connect = @('-S', 'tcp:<server>,1433', '-d', '<database>', '-N', 'true', '-l', '120',
                '--authentication-method', 'ActiveDirectoryInteractive', '-U', '<your sign-in>')
   sqlcmd @connect -Q "SELECT DB_NAME() AS database_name, ORIGINAL_LOGIN() AS login_name, USER_NAME() AS database_user"
   ```

   `-N true` encrypts and checks the server's certificate; never add a trust override. Check the three values against
   the change record before you go on. Remove the workstation's rule when the task ends, and list the rules again.
2. **Verify the target is empty** (EM20-03): `SELECT COUNT(*) FROM sys.objects WHERE is_ms_shipped = 0` answers 0 and
   `SELECT DATABASE_PRINCIPAL_ID('emh_runtime')` answers NULL. Anything else: stop. Note the time as the recovery
   point of the change.
3. **The schema, once:** compare the SHA-256 of `azure-sql.v1.sql` with the release's `SHA256SUMS`, then
   `sqlcmd @connect -b -i azure-sql.v1.sql` and record the exit code. Afterwards:

   ```sql
   SELECT type, COUNT(*) AS objects FROM sys.objects WHERE is_ms_shipped = 0 AND type IN ('U', 'V', 'TR') GROUP BY type;
   SELECT name FROM sys.database_principals WHERE type = 'R' AND name LIKE 'emh[_]%';
   SELECT pr.name AS grantee, p.state_desc, p.permission_name, OBJECT_NAME(p.major_id) AS object_name,
          COL_NAME(p.major_id, p.minor_id) AS column_name
   FROM sys.database_permissions AS p JOIN sys.database_principals AS pr ON pr.principal_id = p.grantee_principal_id
   WHERE pr.name LIKE 'emh[_]%' ORDER BY grantee, object_name, permission_name, column_name;
   ```

   Expected: 16 tables (`U`), 5 views (`V`) and 1 trigger (`TR`); the three roles; the grants of
   `docs/permissions.md`, with UPDATE only by column. On a nonzero exit code keep the app off, keep the error and an
   inventory of the objects, and do not run the script again: an unused test database is replaced by a new one; a
   database with V2 data goes to the DBA for a reviewed forward repair or a restore.
4. **Database users** (EM20-04, EM20-05). The runtime: read the identity from the deployment,
   `az identity show --ids <identity resource ID> --query "{name:name, clientId:clientId, principalId:principalId}"`,
   and check that its display name is unique in the tenant (`az ad sp list --display-name <name> --query "length(@)"`
   answers 1; otherwise use the name with a suffix as the user's name). Then

   ```powershell
   sqlcmd @connect -b -v RUNTIME_IDENTITY=<name> -v RUNTIME_OBJECT_ID=<principalId> -v RUNTIME_CLIENT_ID=<clientId> -i azure-sql.v1.runtime-user.sql
   ```

   Check first, with `sqlcmd -?` of the approved build, that it takes several `-v` this way.

   The script changes nothing when the role is missing, the name is taken or an ID is no GUID, binds the user to the
   object ID, and removes it again unless Azure SQL keeps the identity's client ID as its SID. Its last result goes
   into the change record: the name, `EXTERNAL_USER`, the client ID, and the role `emh_runtime` alone. The export
   operators' and on-call's Entra groups join `emh_loader` and `emh_reader` the same way with
   `azure-sql.v1.role-member.sql` (`GROUP_NAME`, `GROUP_OBJECT_ID`, `ROLE`). Check the runtime's effective rights:
   `EXECUTE AS USER = '<name>'; SELECT * FROM fn_my_permissions('dbo.journal', 'OBJECT'); REVERT;` lists SELECT,
   INSERT and UPDATE of the column `finished` only, and no DELETE. The Function's own sign-in is shown by the first
   `worker.done` in step 9.
5. **Network** (EM20-06, EM20-07). Two clients need a path: the Function app and the DBA. C5 has no virtual network
   integration (O29): the app reaches the server over its public endpoint, so the server firewall must admit the app's
   outbound addresses, and Flex Consumption does not promise fixed ones across scale-out and redeployments. For the
   test environment, Kinward Freight IT decides the rule. For real mail, O29 comes first (VNet integration of the app, a private
   endpoint of the server, private DNS for its ordinary name), or Security approves a written, time-limited exception
   with the tested route ([Before the pilot](#before-the-pilot), line 11). A rule `0.0.0.0` lets any Azure address
   try to sign in; Entra still authenticates, but it is Security's decision. A connection that fails before a SQL
   session, for the firewall (40615), the sign-in (18456) or the token, raises `store.unavailable` through Application
   Insights, which needs no database, and the database metrics raise `sql.login_failed` or `sql.connection_failed`.
6. **The first read model** (EM20-10). The export operator, a member of `emh_loader`, works from a checkout of the
   release's tag (`uv sync --locked --all-extras`) and signs in as themselves:

   ```powershell
   $db = @('--server', '<server>', '--database', '<database>', '--authentication', 'ActiveDirectoryInteractive')
   uv run --locked emh readmodel load @db --export <export.json> --control <control.json> --check
   uv run --locked emh readmodel load @db --export <export.json> --control <control.json>
   uv run --locked emh readmodel show @db --verify
   ```

   The first run checks everything and writes nothing; the second brings the export into force and reads it back
   (`in_force_now: true`); the third checks the stored export as a restart does. A refused export prints its reason
   (the table of [readmodel.*](#alarm-readmodel)) and leaves the snapshot in force as it was. On-call sees it with
   `SELECT snapshot_exported_at, snapshot_sha256 FROM dbo.ops_store`. Without an accepted export the worker reads
   nothing (`worker.no_readmodel`); leave it off.
7. **The receiving configuration** (EM20-09). Its owner runs `emh receiving check <folder>` on the seven files, signs
   the printed `digest`, and the files go into `receiving/` of the commit the release is tagged from. The release
   checks them again, copies them into the app package and keeps the output as `receiving.check` beside it. Set
   `receivingDir = 'receiving'` in the parameter file. After the deployment the worker logs `worker.configuration` with
   the same digest: compare it with the signed one. Since C6 v1 the charter and the catalog lie beside them, with a
   digest of their own (`emh scorecard check`, `scorecard.check`, log `scorecard.configuration`; see
   [Monday Scorecard](#monday-scorecard)).
8. **Switch on, in the test environment first** (EM20-08): `pageWorker = true`, `mode = 'report'`, `receivingDir`, and
   only MODEL test mailboxes in `mailboxes`; release and deploy, and check in the what-if that the five settings of
   `pageWorker` change and nothing else of the worker. For real mail the same, after
   [Before the pilot](#before-the-pilot), line 11, for the first approved mailbox.
9. **Check** (EM20-11, EM20-12). Record a baseline, send one MODEL message to one test mailbox and follow it:

   ```sql
   SELECT * FROM dbo.ops_store;                                    -- one more work item afterwards
   SELECT * FROM dbo.ops_journal WHERE mailbox = '<code>';        -- one more finished item
   SELECT * FROM dbo.ops_progress WHERE mailbox = '<code>';       -- a round completed after the message
   SELECT * FROM dbo.ops_actions WHERE status <> 'shadow' OR mode <> 'report' OR calls <> 0;  -- no row
   ```

   In Application Insights: `worker.done` for that wake-up and a fresh `emh.capture.lag_s` for that mailbox; nothing
   for the control mailbox. `worker.no_readmodel` fails the check. If anything was written that should not be, stop
   both functions ([Stop](#stop)), keep the evidence and escalate under incident authority.
10. **When something fails** (EM20-14 to EM20-16). No Graph read runs inside an item's transaction (C5 v4), so a
    transaction holds its locks for milliseconds.

    | Failure | What V2 does | What on-call does |
    |---|---|---|
    | a deadlock victim (1205) | the transaction is rolled back; the page stays and is read again with the next wake-up; it is no crash of the item | nothing for one; `sql.deadlock` and repeats go to the DBA for blocking diagnostics |
    | a lock wait past 30 seconds (1222) | the session's `XACT_ABORT` ends the transaction; then as for 1205 | as for 1205 |
    | a lost connection, or a lost reply to `COMMIT` | the cursor stays; on the next wake-up the journal skips an item that did commit and handles one that did not, once | nothing; it is not a gap |
    | no connection, a refused sign-in (40615, 18456), no token | `store.unavailable`; capture stalls with its cursor; `capture.no_delta` follows after the window; nothing is dead-lettered for it | [store.unavailable](#alarm-store-unavailable) |
    | the pipeline fails on one item | the page is read again; on the second failure the item is dead-lettered and the page goes on | [Replay of dead letters](#replay-of-dead-letters) |

    Never repair a row by hand and never delete one: the runtime cannot, and a fix comes as a release.
11. **Switch off:** [Stop](#stop), first item, at once; lasting with `pageWorker = false`.
12. **Restore** (EM20-30). Point-in-time restore makes a new database on the same server from a UTC time within
    `sqlBackupRetentionDays` (default 35). Backups are kept on zone-redundant storage; a restore in another region
    (geo-restore) needs geo-redundant backups, which this deployment does not request, so a regional outage needs
    Kinward Freight's own decision. Under incident authority, with the DBA:
    1. Stop the worker ([Stop](#stop)) and record the time.
    2. Choose the recovery point before the damage, in UTC.
    3. `az sql db restore --resource-group <group> --server <server> --name <database> --dest-name <database>-restored --time "<UTC time>"`.
    4. On the new database: the checks of step 3, the runtime user (it comes with the database) and its client ID,
       `dbo.ops_store` (the snapshot in force then), `dbo.ops_progress` (the cursors of then).
    5. Reconcile what happened after the recovery point: its rounds will be read again, and their messages, which the
       restored journal does not know, become work items again; the desk compares them with what it did meanwhile.
       Kinward Freight Legal applies holds and approved deletions recorded since (EM20-27 to EM20-29).
    6. Cut over in `master`, keeping the damaged database under the incident plan:
       `ALTER DATABASE [<database>] MODIFY NAME = [<database>-damaged];` then
       `ALTER DATABASE [<database>-restored] MODIFY NAME = [<database>];`. The app's settings need no change.
    7. Resume with the checks of [Stop](#stop) and record the time the restore took.

## Tenant tests

Design 5.10 lists them; `ACCEPTANCE.md` keeps the results. The ones C5 can run, in a test environment:

- **T3, RBAC.** Load the approved data maps and run
  `Test-EmhRbacForApplication -App <identity map> -Mailboxes <pilot map> -Control <control map> -Role 'Application Mail.Read' -FailOnError`.
  The pilot map needs one valid pilot mailbox at least, the control map one mailbox outside the pilot. Exchange's
  test does not see Entra grants, so then make the real call from the runtime identity:
  `GET https://<host>/api/ops/rbac-probe` with the header `x-functions-key`. That key is the host's master key:
  fetch it just in time, keep it out of URLs, shell history and evidence. 200 means every pilot mailbox was readable
  and every control mailbox denied; 409 shows the verdict that failed, and the probe fails without a control mailbox.
  Run it after the propagation time of a permission change.
- **Graph and the webhook.** Both URLs pass Graph's validation within its ten seconds after a cold start; a real basic
  notification is accepted and its `resource` string is recorded; a notification with resource data is refused; a
  subscription for a mailbox outside the pilot is refused; a forced queue failure answers 503 and the alert arrives.
- **T2, sent-item copies.** On the approved test mailbox, record both flags first, preview
  `Set-EmhSharedMailboxStandard -Mailboxes <one-mailbox map> -WhatIf`, apply, and check that `SentAsCopy` and
  `SendOnBehalfCopy` are both true. Then one clerk with Send As and another with Send on Behalf (one clerk with both
  rights only tests Send As) each send a MODEL message; both copies must be in the shared mailbox's Sent Items.
- **The SQL store,** with the worker on in `report`, MODEL mailboxes only, each case with its own MODEL message and
  the checks of [The SQL store](#the-sql-store), step 9 (EM20-13):
  - one message gives one work item and one finished journal entry;
  - the identical message delivered to two test mailboxes at the same time gives one work item with two deliveries;
  - a reply that quotes an earlier MODEL message reads it again and links like the first;
  - after the earlier message became unreadable for the runtime, the next reply goes to the review list with
    `archived_thread_reference`. A delete into Deleted Items keeps the immutable ID and proves nothing: move the
    message to another mailbox, or edit its text in Outlook, and confirm first, with Graph Explorer, that
    `GET .../messages/<immutable ID>/$value` now answers 404 or another text. Disturb no retention policy or hold;
  - the same unchanged message, saved twice as `.eml` an hour apart (Graph Explorer, `$value`), gives the same
    `text_sha256` and `fingerprint` with `emh mime digest <file> <file>` (EM19, uncertain point 1): until this holds,
    every reread may count as changed;
  - stopping the app in the middle of a page leaves each item whole or absent, and after the restart each has one
    outcome;
  - a lock held by the DBA for 40 seconds on the journal, in the test database only
    (`BEGIN TRAN; SELECT TOP (1) 1 FROM dbo.journal WITH (TABLOCKX, HOLDLOCK); WAITFOR DELAY '00:00:40'; ROLLBACK;`)
    while a message arrives makes that item wait 30 seconds and fail with `store_unavailable`, and the next wake-up
    handles it once;
  - a firewall rule removed for ten minutes raises `store.unavailable` on the on-call phone, and capture resumes from
    its cursor when the rule is back;
  - after a test day with unique MODEL markers in the body, subject, sender and Message-ID, the DBA exports every table
    (`bcp ... queryout`) and none of the markers appears in clear or base64 (EM20-26). The SQL audit log is checked the
    same way; who may read it is Security's decision.

## Evaluation, the holdout and the baseline (C6 v2)

The evaluation steward runs these on a workstation from the release's source tree, never in the tenant; they read
files only and write to the folder named by `--out` (Design 6.6).

- **The realism corpus** after any rule change: `emh eval --corpus realism --config <receiving folder> --out <dir>`.
  Exit 0 means no harmful error; the figures must match `tests/eval/test_evaluation.py`, or the change is reviewed.
- **The holdout, once:** only after the project owner's written OK. (1) Put Reviewer B's corpus, seal and read model in a new,
  empty folder. (2) `emh eval --corpus holdout --config <folder> --path <corpus> --seal <seal> --readmodel <model>
  --register <registration.json>`, and file the registration in the change record before anything else. (3) The same
  command with `--registration <registration.json> --out <dir>`. (4) Record the figures of `result.json` and
  `summary.md`. (5) Only then open `divergences.json`. A refusal names what is not as registered: do not change the
  registration to make it pass; a changed rule needs a new holdout.
- **The pre-period baseline:** Kinward Freight's collector exports Message Trace of the pilot mailboxes as CSV, at most ten
  days per query; `emh baseline --from-trace <csv> --config <receiving folder> --mailbox <CODE>=<address> --from
  <first day> --to <last day> --queried-at <time with offset>`. Keep the output, delete the CSV under the
  collector's retention. Days within a day of the query are provisional: query them again.
- **The offline demo** for a newcomer: `emh demo` in the source tree writes `demo/out/` (see `demo/README.md`).

## Monday Scorecard

Since C6 v1 (Design 6.4 and 6.5). Nothing here sends or publishes: the page and its mail wait as `shadow` rows until
the SharePoint and draft writers have passed their tenant tests (O18, O19, O35).

1. **The charter.** `scorecard.yaml` and `metrics.yaml` sit beside the receiving configuration in `receiving/`. Their
   signatories sign the digest that `emh scorecard check receiving` prints; the release checks both and fails
   without them. Until Kinward Freight signs, every value is MODEL and every page says so.
2. **When it runs.** `scorecard_sweeper` runs every ten minutes. A week's report is due at Monday 08:00 in Houston,
   computed in code from UTC, so the time in UTC moves with daylight saving. `emh scorecard weeks receiving --at
   <time>` lists the weeks due at a time, with both clocks. A missed Monday is caught up by the next run, oldest week
   first; no week is recorded twice.
3. **When the data is stale.** No report is recorded; `scorecard.stale` goes out instead, and the next run after the
   cause is fixed records the week ([scorecard.stale](#alarm-scorecard-stale)).
4. **Reading a week.** `emh scorecard show --server <server> --database <db> receiving --week <YYYY-Www> --audience
   <branch_manager|operations|it> --html <file>` prints the row's status, path and digest and writes the page. It
   reads only, but it reads `dbo.action`, which `emh_reader` cannot: a DBA runs it under the change record of the
   week, until the SharePoint writer publishes the page (O35).
5. **The mail.** V2 leaves a draft with the link in the service mailbox once the draft writer exists; a person sends
   it (ENT19, EM07 G-B01). Until then the person who reads the page with step 4 forwards it as Kinward Freight prefers.
6. **What the page may hold.** Team codes, modes, counts and rates; no name, address, subject or person reference.
   A group below the charter's smallest and a cell below its minimum show "not shown". Anything else on a page is a
   privacy incident for data protection ([Who may change what](#who-may-change-what)).

## folder.ensure has no rollback by deletion

Provisioning creates folders and master categories; V2 never deletes them, not even in a rollback. In a later release
the drift report lists what exists that the template no longer wants. Send its mailbox code, template version and
folder or category keys, with the change record, to the provisioning owner; the step is closed when the owner has
recorded a decision for each item, keeping it included.

## Alarms

An alarm of the package is a log record `alarm` with `alarm.code`, `alarm.severity` and a key (a mailbox code or a
hash), never text. Find it with
`AppTraces | where Message == "alarm" | extend code = tostring(Properties["alarm.code"]), key = tostring(Properties["alarm.key"]), mailbox = tostring(Properties["mailbox"]) | order by TimeGenerated desc`.
`outage`, `backlog.over_threshold`, `queue.dead_letter` and `sql.*` come from Azure Monitor rules instead; their
sections name the rule. `emh alarms` lists every code. Each section says what the alarm means, whether C5 raises it
with the worker off or on, what to check, what to do, when to escalate and when it is closed. Escalation goes to the
application owner unless the section names another.

<a id="alarm-effect-outcome-unknown"></a>
### effect.outcome_unknown (2)

- **Means:** a call may or may not have taken effect, and the target could not tell. V2 made no second call.
- **In C5:** not raised: the sweeper runs with the worker but has no target to call (O18, O19).
- **Check:** the release, the key hash, the effect type, and whether the row is still `outcome_unknown`.
- **Do:** look at the target (the message, the draft) with read access and record what you see. Do not retry the
  effect and do not edit SQL.
- **Escalate:** the same working day; at once if effects keep ending this way.
- **Closed when:** an authorized reconciliation records the result, or the owner accepts the open case.

<a id="alarm-effect-superseded"></a>
### effect.superseded (3)

- **Means:** a person acted first, for example moved the message elsewhere; V2 wrote nothing.
- **In C5:** not raised: no effect is dispatched.
- **Check:** the rule behind the key and the count of this notice in the last week.
- **Do:** leave the person's change in place.
- **Escalate:** to the rule's owner when the notice alerts (it repeated within an hour) or the same rule keeps losing.
- **Closed when:** the refusal is confirmed and any pattern has an owner.

<a id="alarm-effect-rejected"></a>
### effect.rejected (2)

- **Means:** the target refused the call; the row is held.
- **In C5:** not raised: no effect is dispatched.
- **Check:** the safe status of the answer and the target the key names: a missing folder or category, or a permission.
- **Do:** keep the row held; never widen a grant to clear the alarm.
- **Escalate:** the same working day; at once if the scope looks wrong.
- **Closed when:** the decision to correct, cancel or reauthorize is recorded and tested.

<a id="alarm-effect-throttled"></a>
### effect.throttled (2)

- **Means:** a row was throttled across eight claim cycles of the sweeper.
- **In C5:** not raised: no effect is dispatched.
- **Check:** the target, the `Retry-After` values and the Graph throttling of the tenant, and the budgets in config.v1.
- **Do:** let the retry policy back off.
- **Escalate:** the same working day when the row stalls.
- **Closed when:** the target answers again and the held row has a recorded outcome.

<a id="alarm-effect-late-result"></a>
### effect.late_result (3)

- **Means:** a sweeper's time to own a row ran out before its result came; only the current owner records the result.
- **In C5:** not raised: no effect is dispatched.
- **Check:** that a current result exists for the key.
- **Do:** nothing for a single case.
- **Escalate:** to engineering when the notice alerts or the current result is unknown: calls may be slow or the
  leases too short (O21).
- **Closed when:** the later outcome is recorded.

<a id="alarm-effect-adapter-bug"></a>
### effect.adapter_bug (1)

- **Means:** a connector failed in a way it should not, after it may have called the target. V2 sent no second request.
- **In C5:** not raised: C5 has no connector that writes.
- **Check:** the release, the key hash, the exception type and the time; whether similar effects are still dispatched.
- **Do:** open an incident; if effects keep failing, use [Emergency stop](#emergency-stop).
- **Escalate:** at once, to engineering.
- **Closed when:** the target's outcome is reconciled and a controlled test passes without a second effect.

<a id="alarm-effect-dispatch-error"></a>
### effect.dispatch_error (1)

- **Means:** one row broke the sweep and stayed where it was; the others went on.
- **In C5:** with the worker on, only after a defect: in `report` and `shadow` no row is due.
- **Check:** the key hash, and whether the next sweep and other rows went on.
- **Do:** open an incident and keep the row and its correlation ID.
- **Escalate:** at once, to engineering.
- **Closed when:** the row is accounted for and the next sweep is healthy.

<a id="alarm-effect-key-collision"></a>
### effect.key_collision (1)

- **Means:** one key hash points to two different actions. This is an incident, never a merge (Design 3.3).
- **In C5:** with the worker on, yes, when a proposal's key meets another action. The item rolls back and is read
  again; on its second failure it is a dead letter.
- **Check:** the key hash and the mailbox it belongs to.
- **Do:** freeze that mailbox ([Freezing a mailbox](#freezing-a-mailbox)); if the scope is unclear, use
  [Emergency stop](#emergency-stop).
- **Escalate:** at once, to engineering.
- **Closed when:** engineering has explained it, the scope is known and resuming is approved.

<a id="alarm-reconcile-several"></a>
### reconcile.several (2)

- **Means:** the target holds more than one match for one key.
- **In C5:** not raised: nothing is reconciled.
- **Check:** read the matches with read access and record them.
- **Do:** keep every match in place; never remove one by hand.
- **Escalate:** the same working day, to the business or records owner, who decides.
- **Closed when:** the owner's decision is carried out, checked, and in the journal.

<a id="alarm-review-fail-open"></a>
### review.fail_open (1)

- **Means:** a mailbox's review list is past its deadline, so V2 stopped categorizing and moving its new mail; the
  normal inbox has taken over (M25).
- **In C5:** not raised. Since C6 v1 the page worker files each delivery (IN8) and its moves pass the gate, but the
  gate acts only in `limited` and `write`, which the app refuses: in `report` and `shadow` it is not raised either.
- **Check:** the mailbox code and the oldest open review item against the deadline in business hours.
- **Do:** call the desk lead of the mailbox at once to work the review list.
- **Escalate:** to the desk lead; to the application owner if the episode does not close.
- **Closed when:** the episode is closed in the store and the desk confirms normal work.

<a id="alarm-deadline-backlog"></a>
### deadline.backlog (2)

- **Means:** more waits were due than one run of the deadline sweeper takes (500), so the newest due waits wait for
  the next run, five minutes later. Each run takes the earliest first; a client wait leaves the sweep once its desk
  lead is proposed, so the backlog shrinks unless the sweeper fails or the due waits keep growing.
- **In C5:** not raised. Since C6 v1, with the worker on, from `deadline_sweeper` every five minutes.
- **Check:** `AppMetrics | where Name == "emh.sweep.due"` over the last hour, `AppTraces | where Message ==
  "deadlines.done"`, and whether `deadline_sweeper` fails (`AppRequests | where Name == "deadline_sweeper"`).
- **Do:** nothing on the rows; if one run in a row raised it, wait for the next. If it repeats for an hour, check the
  database's load and whether a mass import set many deadlines at once, and tell the desk lead.
- **Escalate:** the same working day, to the application owner, when it repeats for more than an hour.
- **Closed when:** a run takes fewer than 500 waits and raises no alarm.

<a id="alarm-scorecard-stale"></a>
### scorecard.stale (2)

- **Means:** a Monday Scorecard is due, but its data does not meet the charter: a pilot mailbox without a recent
  delta round, a read model older than its limit, or a backlog above the charter's. Nothing is recorded; the alarm
  replaces the report (Design 6.4), and every later run tries again until the data is fresh, so the week is caught
  up once and never twice. Without any read model in force the sweeper records nothing either, and the loader's
  `readmodel.*` alarm says why.
- **In C5:** not raised. Since C6 v1, with the worker on, from `scorecard_sweeper` every ten minutes, from the first
  week of the charter on.
- **Check:** `capture.no_delta` and `readmodel.stale` in the same hour; `SELECT * FROM dbo.ops_progress` for the
  rounds; `SELECT snapshot_exported_at FROM dbo.ops_store`; `emh scorecard weeks <folder> --at <time>` for the weeks
  due.
- **Do:** fix the cause through its own alarm. Tell the branch manager that the scorecard comes late, and why.
- **Escalate:** the same working day, to the branch manager and the application owner, when Monday's report is still
  missing at noon in the branch.
- **Closed when:** the run after the fix records the week's scorecards (`emh scorecard show`).

<a id="alarm-config-missing"></a>
### config.missing (2)

- **Means:** the deadline or the scorecard sweeper found no receiving configuration (`EMH_RECEIVING_DIR`), a file of
  it that is missing or breaks its contract, or no database setting (`EMH_SQL_SERVER`, `EMH_SQL_DATABASE`,
  `AZURE_CLIENT_ID`). The run sweeps nothing and says so every five or ten minutes until it is fixed.
- **In C5:** not raised. Since C6 v2, with the worker on, from `deadline_sweeper` and `scorecard_sweeper`.
- **Check:** the app settings of the release; `emh receiving check receiving` on the folder the release carries; the
  log `worker.configuration` with its digest.
- **Do:** release the configuration that was signed ([The SQL store](#the-sql-store), step 7), or set the missing
  setting through Bicep; switch the worker off ([Stop](#stop)) if neither can be done the same day.
- **Escalate:** the same working day, to the configuration's owner and the application owner.
- **Closed when:** the next run logs `deadlines.done` or `scorecard.done` and raises no `config.missing`.

<a id="alarm-charter-invalid"></a>
### charter.invalid (2)

- **Means:** the scorecard sweeper found no measurement charter or catalog (`scorecard.yaml`, `metrics.yaml`), one
  that breaks its rules, or a comparison mailbox that is also a pilot mailbox of `config.yaml`, whose mail would
  fall out of its own team's counts. No scorecard is recorded while it lasts; the weeks are caught up afterwards.
- **In C5:** not raised. Since C6 v2, with the worker on, from `scorecard_sweeper`.
- **Check:** `emh scorecard check receiving`; the charter's `comparison_mailbox` against the mailboxes of `config.yaml`.
- **Do:** release the charter its signatories signed ([Monday Scorecard](#monday-scorecard), step 1); a conflict is
  the charter's to resolve, never the configuration's.
- **Escalate:** the same working day, to the branch manager HOU-01 and the application owner.
- **Closed when:** the next run logs `scorecard.done` and the weeks due are recorded.

<a id="alarm-sweep-silent"></a>
### deadline.silent, scorecard.silent (2, Azure Monitor)

- **Means:** while the worker is on, the deadline sweeper has logged no `deadlines.done` for 15 minutes, or the
  scorecard sweeper no `scorecard.done` for 30. Deadlines then pass without OD or escalation, or no scorecard is
  recorded. A run that stops on `config.missing`, `charter.invalid`, `store.unavailable` or a missing read model
  logs no heartbeat either; that alarm comes first.
- **In C5:** not raised. Since C6 v2, from Azure Monitor (`emh-alarm-deadlines-silent`, `emh-alarm-scorecard-silent`),
  only when `pageWorker` is true.
- **Check:** `AppRequests | where Name in ("deadline_sweeper", "scorecard_sweeper")` for failures; the other alarms of
  the hour; `AzureWebJobs.deadline_sweeper.Disabled` and `AzureWebJobs.scorecard_sweeper.Disabled`.
- **Do:** fix the cause of the alarm that came first; if there is none, restart the app and watch the next two runs.
- **Escalate:** the same working day, to the application owner.
- **Closed when:** both heartbeats are back in the window.

<a id="alarm-readmodel"></a>
### readmodel.* (1 for absent, else 2)

- **Means:** the snapshot of the CargoWise read model in force failed its checks, and nothing links automatically
  until one passes; or none is in force at all (`readmodel.absent`, severity 1). A new export that is refused leaves
  the one in force: `emh readmodel load` prints that refusal instead of raising an alarm.
- **In C5:** with the worker on, yes: each wake-up checks the stored snapshot again as a restart does, and raises
  `readmodel.absent` until the first export is loaded ([The SQL store](#the-sql-store), step 6). With the worker off,
  not raised.
- **Check:** the export run and the reason in the code, and the snapshot in force (`emh readmodel show --verify`):

  | Code | What failed | First check |
  |---|---|---|
  | `readmodel.absent` | no accepted export at all | the export job and the first load, at once |
  | `readmodel.control` | the control file is missing or does not pair with the export | both files of the run |
  | `readmodel.hash` | the export's SHA-256 differs from its control file | the exact delivered file; a repeat goes to Security |
  | `readmodel.json` | the file is not valid JSON, for example cut off | the size and the end of the file |
  | `readmodel.shape` | a section or a type is not the agreed format | the exporter's version |
  | `readmodel.rows` | row counts or row checks disagree with the control file | the job's totals |
  | `readmodel.contract` | the export does not match `readmodel.v1` | the contract version of exporter and loader |
  | `readmodel.mirror` | the file passed the format check, but V2 rejected a value | give the field name and the reason from the log to the export owner |
  | `readmodel.order` | the export is not later than the one in force | export times, time zone, late delivery |
  | `readmodel.duplicate_job` | one job number appears twice | the job in CargoWise |
  | `readmodel.unknown_org` | a job names an organization the export does not hold | the organization in CargoWise |

- **Do:** keep the incoming files for diagnosis; ask the CargoWise export owner for a new, complete export and load it
  with `emh readmodel load`.
- **Escalate:** at once for `readmodel.absent`; otherwise the same working day, or when a second export fails.
- **Closed when:** an export is accepted, in force, and `emh readmodel show --verify` answers `ok`.

<a id="alarm-readmodel-stale"></a>
### readmodel.stale (2)

- **Means:** the read model in force is older than `readmodel.max_age_minutes` (MODEL: 60), so every message goes to
  the review list with `stale_readmodel` until a fresh export is in force.
- **In C5:** with the worker on, yes, from the timer every five minutes. With it off, not raised.
- **Check:** `SELECT snapshot_exported_at FROM dbo.ops_store`, the agreed schedule, and whether the job produced,
  delivered or failed to load; `AppMetrics | where Name == "emh.readmodel.age_s"`.
- **Do:** contact the CargoWise export owner; the agreed rule says whether the desk goes on with review-only work.
- **Escalate:** the same working day; sooner if the desk relies on current data.
- **Closed when:** a fresh export is in force within the limit.

<a id="alarm-capture-denied"></a>
### capture.denied (1)

- **Means:** Graph answered 401 or 403 for a mailbox: the token was refused, or the runtime lost (or never had) its
  right to the mailbox. The cursor stays.
- **In C5:** with the worker on, yes; with it off, T3 shows the same problem.
- **Check:** the mailbox code and the safe Graph error code; run T3 for the pilot and the control mailbox.
- **Do:** nothing on the grants without [Permission change](#permission-change).
- **Escalate:** at once to the identity owner, and at once to Security if a control mailbox is allowed.
- **Closed when:** T3 passes and the failing read works again in test.

<a id="alarm-capture-unknown-source-error"></a>
### capture.unknown_source_error (2)

- **Means:** Graph answered something V2 does not know, a 404 other than `ErrorItemNotFound` included; the cursor
  stayed where it was, and the same page is read again with the next wake-up.
- **In C5:** with the worker on, yes.
- **Check:** the safe status, the mailbox, the operation, the request ID, and Microsoft 365 service health.
- **Do:** never clear the cursor to silence it.
- **Escalate:** the same working day if it repeats or a mailbox misses its freshness window.
- **Closed when:** the next round completes, or the owner records the gap.

<a id="alarm-capture-mailbox-not-registered"></a>
### capture.mailbox_not_registered (2)

- **Means:** a wake-up or a run named a mailbox code that `EMH_MAILBOXES` does not hold.
- **In C5:** with the worker on, yes.
- **Check:** the code, the age of the wake-up and the release against `EMH_MAILBOXES` and the approved pilot list; a
  wake-up older than a change of the list is stale.
- **Do:** never add a mailbox only to clear the alarm.
- **Escalate:** the same working day to the owner of the pilot list; at once if a mailbox outside the pilot appears.
- **Closed when:** the list is corrected by approval, or the wake-up is shown to be stale.

<a id="alarm-capture-resync"></a>
### capture.resync (3)

- **Means:** Graph rejected the delta token; a named full resynchronization of the folder started. The journal skips
  what V2 finished before, so it costs time, not duplicates.
- **In C5:** with the worker on, yes.
- **Check:** the mailbox and folder, and that the resynchronization reaches its last page and saves a new cursor.
- **Do:** start no further reset while it runs.
- **Escalate:** when the notice alerts, when a second rejection follows, or when the resynchronization misses the
  freshness window.
- **Closed when:** the new cursor is saved.

<a id="alarm-capture-dead-letter"></a>
### capture.dead_letter (2)

- **Means:** the pipeline failed twice on a message; V2 set it aside in `dbo.dead_letter` with its mailbox, folder,
  immutable ID and received time, and went on with the page. That message is a gap until a person handles it.
- **In C5:** with the worker on, yes.
- **Check:** `dbo.ops_dead_letters` for the mailbox, the reason recorded and the release; how many in the last hour.
- **Do:** [Replay of dead letters](#replay-of-dead-letters): the desk handles the message by hand. The Service Bus
  dead-letter queue is something else.
- **Escalate:** the same working day; at once if dead letters repeat, which means a defect rather than one message.
- **Closed when:** the desk has handled every dead letter and recorded it.

<a id="alarm-capture-no-delta"></a>
### capture.no_delta (2)

- **Means:** a mailbox had no completed delta round within its window (MODEL: 30 minutes). No completed round means
  freshness is unknown, even when no new mail is expected.
- **In C5:** with the worker on, yes, from the timer; with it off, not raised (`EMH_PAGE_WORKER` is `false`).
- **Check:** in this order: `store.unavailable` and `sql.*`, the worker's invocations, the queue `wake`, `capture.*`
  of that mailbox, Graph.
- **Do:** fix what the check found; never edit the cursor.
- **Escalate:** the same working day; at once if every mailbox is affected.
- **Closed when:** a round completes and saves its cursor (`dbo.ops_progress`).

<a id="alarm-capture-gone"></a>
### capture.gone (3)

- **Means:** a message was deleted or moved out of the mailbox between Graph's delta and V2's read of it (Graph
  `ErrorItemNotFound`). V2 finished the item without a work item. A move to the online archive looks the same.
- **In C5:** with the worker on, yes; it alerts when it repeats within an hour.
- **Check:** the mailbox and the times; whether a person, a rule or a retention policy moves new mail out quickly.
- **Do:** nothing for a single case. If it repeats, ask the desk whether mail is moved or deleted on arrival.
- **Escalate:** when the notice alerts, to the mailbox's owner and the Exchange administrator.
- **Closed when:** the reason is known, or the count is back to its usual level.

<a id="alarm-store-unavailable"></a>
### store.unavailable (1)

- **Means:** the Function app could not reach the database, or the database refused for now: no connection, a refused
  sign-in or token, the firewall, a timeout, a deadlock or a lock wait past its limit. Capture keeps its cursors and
  reads again later; nothing is dead-lettered for it. The alarm goes through Application Insights, which needs no
  database.
- **In C5:** with the worker on, yes, from the timer, the worker and the sweeper.
- **Check:** `sql.*` alerts; the server's firewall rules and the app's outbound path; the runtime user and its role
  ([The SQL store](#the-sql-store), step 4); Azure SQL's service health; the database's state (paused, restoring).
- **Do:** restore the path or the sign-in under [Who may change what](#who-may-change-what); never widen a firewall
  rule beyond the approved range to clear it.
- **Escalate:** at once, to the Azure platform owner and the DBA.
- **Closed when:** `worker.done` follows for every mailbox and `capture.no_delta` has cleared.

<a id="alarm-sql-storage"></a>
### sql.storage (2, Azure Monitor)

- **Means:** the rule `emh-sql-storage` saw the database's data space used past `storageAlertPercent` (MODEL: 80) of
  its maximum size within an hour.
- **In C5:** yes, once the database exists, with the worker on or off.
- **Check:** the database's maximum size and used space in the portal, and which tables grew (the DBA).
- **Do:** the DBA raises the maximum size under an approved change; never delete rows to make room.
- **Escalate:** the same working day, to the DBA; at once past 95 percent.
- **Closed when:** the used space is below the threshold with room for the agreed growth.

<a id="alarm-sql-connections"></a>
### sql.connection_failed, sql.login_failed (2, Azure Monitor)

- **Means:** the rule `emh-sql-connection-failed` (system errors) or `emh-sql-login-failed` (user errors: a refused
  sign-in, a missing user, a firewall) counted more than `connectionFailedThreshold` (MODEL: 5) failed connections in
  fifteen minutes. A scan of the public endpoint can cause the second.
- **In C5:** yes, once the database exists.
- **Check:** whether `store.unavailable` fires too (then the app is affected); the SQL audit log for the failed
  sign-ins' principals and addresses (Security); recent changes of the firewall, the runtime user or Entra.
- **Do:** restore the app's path or sign-in; report sign-in attempts from unknown addresses to Security.
- **Escalate:** the same working day; at once with `store.unavailable`.
- **Closed when:** the counts are back below the threshold and the cause is recorded.

<a id="alarm-sql-deadlock"></a>
### sql.deadlock (3, Azure Monitor)

- **Means:** the rule `emh-sql-deadlock` saw a deadlock in the database within an hour. The victim's item is read
  again; one is no incident.
- **In C5:** yes, once the database exists; with the worker on, the store's own transactions can meet.
- **Check:** whether it repeats, and whether `store.unavailable` comes with it.
- **Do:** nothing for one; the DBA reads the deadlock graph when they repeat.
- **Escalate:** when the notice alerts, to the DBA and engineering.
- **Closed when:** the cause is known or the count is back to zero.

<a id="alarm-webhook-unauthenticated"></a>
### webhook.tenant, webhook.client_state (3)

- **Means:** a notification was refused before V2 knew who sent it: another tenant or no tenant, or a clientState
  that matches no mailbox. Anyone who knows the URL can cause this, so it is a notice: it alerts only when it repeats.
  The webhook answered 202 and woke nothing.
- **In C5:** yes, with the worker off or on.
- **Check:** whether a rotation of the secret is running or just ended, and whether
  `AppMetrics | where Name == "emh.webhook.notifications"` still counts `accepted` notifications for real mail.
- **Do:** nothing for scattered notices from the internet.
- **Escalate:** to Security at once if `webhook.client_state` alerts while no rotation runs, or real notifications
  stop being accepted: the secret may be wrong or known to others.
- **Closed when:** accepted notifications arrive again and the count of notices is back to its usual level.

<a id="alarm-webhook-subscription"></a>
### webhook.subscription (2)

- **Means:** a notification carried a valid clientState but something V2 does not accept: a subscription ID that is no
  GUID, a resource that is not a message of that mailbox, or a lifecycle event at the wrong URL. It woke nothing.
- **In C5:** yes, with the worker off or on.
- **Check:** whether real mail still produces `accepted` notifications; a refusal of every real notification means
  Graph writes the `resource` in a form V2 does not know (record it for `ACCEPTANCE.md`).
- **Do:** nothing in the app; the timer keeps waking the mailbox.
- **Escalate:** the same working day; at once to Security if the resource names a mailbox outside the pilot.
- **Closed when:** the cause is known and real notifications are accepted.

<a id="alarm-webhook-resource-data"></a>
### webhook.resource_data (2)

- **Means:** a notification with a valid clientState carried resource data, which V2 never asks for. The four
  identifying fields of a basic notification (`@odata.type`, `@odata.id`, `@odata.etag`, `id`) are not resource data
  and pass; encrypted content or other fields are refused.
- **In C5:** yes, with the worker off or on.
- **Check:** whether someone created a subscription with resource data under V2's app identity
  ([subscription.outside_allowlist](#alarm-subscription-outside-allowlist) may show it).
- **Do:** never attach the notification to a ticket.
- **Escalate:** the same working day, to Security.
- **Closed when:** the subscription that sent it is found and its owner has decided.

<a id="alarm-webhook-queue"></a>
### webhook.queue (1)

- **Means:** wake-ups could not be queued; the webhook answered 503, so Graph retries for up to four hours and may
  then drop them.
- **In C5:** yes, with the worker off or on.
- **Check:** Service Bus health, the queue `wake`, the role *Azure Service Bus Data Sender* of the runtime on that
  queue, and recent changes of the app settings or the network.
- **Do:** restore the path to the queue.
- **Escalate:** at once, to the Azure platform owner.
- **Closed when:** a test notification is accepted with 202 and its wake-up is on the queue. Duplicates within ten
  minutes are dropped by Service Bus on purpose.

<a id="alarm-subscription-removed"></a>
### subscription.removed (2)

- **Means:** Graph removed a subscription; the keeper creates a new one at its next run.
- **In C5:** yes, with the worker off or on.
- **Check:** that `emh.subscription.lifetime_s` shows the mailbox again with about three days left, and that real mail
  produces accepted notifications.
- **Do:** nothing if the replacement exists.
- **Escalate:** the same working day if no replacement appears within ten minutes, removals repeat, or several
  mailboxes are affected; then check the mailbox's state in Exchange.
- **Closed when:** the replacement delivers notifications. Record the time without notifications; with the worker on,
  the timer's wake-ups still read the mailbox meanwhile.

<a id="alarm-subscription-missed"></a>
### subscription.missed (3)

- **Means:** Graph could not deliver some notifications. With the worker on, the delta round that follows catches up
  from the cursor.
- **In C5:** yes, with the worker off or on; with it off nothing is read in any case.
- **Check:** the mailbox, the time and the current notification health.
- **Do:** record the time; with the worker on, check that the next round completed (`dbo.ops_progress`).
- **Escalate:** when the notice alerts.
- **Closed when:** notifications are accepted again and, with the worker on, the round completed.

<a id="alarm-subscription-renew-failed"></a>
### subscription.renew_failed (1)

- **Means:** listing, creating or renewing a subscription failed. The next timer run tries again.
- **In C5:** yes, with the worker off or on.
- **Check:** the safe Graph status in the logs: 401 or 403 means rights (run T3); a failed create may mean that Graph
  could not validate the URLs; 429 means throttling.
- **Do:** let the timer retry; fix the cause.
- **Escalate:** at once if the subscription of a mailbox ends within a day.
- **Closed when:** the next run creates or renews it and notifications are accepted.

<a id="alarm-subscription-outside-allowlist"></a>
### subscription.outside_allowlist (2)

- **Means:** V2's app identity holds a subscription that is not a registered mailbox's inbox, or one without a
  lifecycle URL. V2 never renews and never removes it; it runs out by itself. If it carries V2's own notification URL,
  the keeper creates no subscription in that run.
- **In C5:** yes, with the worker off or on.
- **Check:** with the app identity's authorized inventory, the subscription's resource, ID and expiry against the
  approved pilot list.
- **Do:** nothing by hand. If it must end before it runs out, Kinward Freight IT removes it under an approved change, with the
  app's identity.
- **Escalate:** the same working day; at once to Security if the resource is outside the pilot.
- **Closed when:** it ran out or was removed, and the pilot mailboxes' subscriptions still deliver.

<a id="alarm-subscription-conflict"></a>
### subscription.conflict (2)

- **Means:** Graph refused a new subscription with 409, and V2 sees no older subscription of its own that explains it:
  another subscription for the same mailbox exists that V2's list does not show, for example from another environment
  that shares the app identity.
- **In C5:** yes, with the worker off or on. During a rotation a 409 is expected and raises nothing.
- **Check:** whether test and production share one app identity, and the inventory of that identity's subscriptions.
- **Do:** give each environment its own identity, or remove the stray subscription under an approved change.
- **Escalate:** the same working day.
- **Closed when:** the keeper creates the subscription.

<a id="alarm-subscription-retire-failed"></a>
### subscription.retire_failed (3)

- **Means:** after a rotation, shortening an old subscription failed; it still runs out at its own time, within three
  days.
- **In C5:** yes, with the worker off or on.
- **Check:** the Graph status in the logs.
- **Do:** keep the previous secret in place until the old subscription has ended.
- **Escalate:** when the notice alerts.
- **Closed when:** no old subscription is left.

<a id="alarm-clock-skew"></a>
### clock.skew (2)

- **Means:** the host's clock is more than two seconds off the database's; the leases assume two seconds (O21). In C5
  nothing depends on a lease yet: there is no effect writer and no deadline sweep.
- **In C5:** with the worker on, yes: the sweeper measures it every 30 seconds and records `emh.clock.skew_s`.
- **Check:** fresh `emh.clock.skew_s` samples against a second measurement: `SELECT SYSUTCDATETIME()` from the DBA's
  workstation with a synchronized clock, minus half the round trip. Record the time, the app instance if shown, the
  database and the round trip.
- **Do:** if a later release's effects depend on the lease and the skew exceeds it, contain them
  ([Emergency stop](#emergency-stop)).
- **Escalate:** sustained offsets above two seconds, the same working day, to the Azure platform owner.
- **Closed when:** repeated readings stay within two seconds and the sweeper is healthy.

<a id="alarm-outage"></a>
### outage (1, Azure Monitor)

- **Means:** the rule `emh-alarm-outage` found no `timer.done` in fifteen minutes (it runs every five minutes). The
  timer stopped, or its telemetry did not arrive.
- **In C5:** yes, with the worker off or on.
- **Check:** whether a stop was planned; the app's state; whether the timer is enabled; host storage; the Key Vault
  reference of the secret; Application Insights ingestion with Entra ID.
- **Do:** restore the app; an unresolved secret stops it on purpose.
- **Escalate:** at once, to the Azure platform owner and the application owner.
- **Closed when:** a fresh `timer.done` arrives and the subscriptions are renewed.

<a id="alarm-backlog"></a>
### backlog.over_threshold (2, Azure Monitor)

- **Means:** the rule `emh-alarm-backlog` saw more held outbox rows (`emh.outbox.held`) within fifteen minutes than
  `backlogThreshold` (MODEL: 50 in dev and test, 25 in prod). This is the SQL outbox, not the queue `wake`.
- **In C5:** with the worker on, the sweeper reports `emh.outbox.held`, and in `report` and `shadow` no row is held, so
  the rule stays quiet. With it off nothing is reported: the backlog is unknown, not zero.
- **Check:** the oldest held row, the frozen mailboxes and the sweeper.
- **Do:** nothing that releases held rows without their owner.
- **Escalate:** the same working day if it grows.
- **Closed when:** fresh samples are below the threshold and the held rows have an owner.

<a id="alarm-queue-dead-letter"></a>
### queue.dead_letter (2, Azure Monitor)

- **Means:** the rule `emh-wake-dead-letters` saw messages in the dead-letter queue of `wake` (Service Bus metric
  `DeadletteredMessages`, more than zero within fifteen minutes). Expired wake-ups do not go there; a message does
  after five failed deliveries. It holds wake-ups, never mail, and is not `dbo.dead_letter`.
- **In C5:** with the worker on, when its invocations failed five times for one wake-up, for example with the
  database out of reach (`store.unavailable` comes first). With it off, only if something received wake-ups, which
  nothing should.
- **Check:** with read-only diagnostics, the dead-letter reasons and times only, never the bodies' use for repair.
- **Do:** leave the messages in place until their disposition is approved; the timer sends new wake-ups anyway.
- **Escalate:** the same working day, to the Azure platform owner; at once if the worker is meant to be off.
- **Closed when:** the cause is known, the messages have an approved disposition and the count stays at zero.

<a id="alarm-unknown"></a>
### alarm.unknown (1)

- **Means:** the package raised a code that is not in its catalog. It is raised anyway, so that nothing is silenced;
  the code is in the field `reason`.
- **In C5:** only after a defect.
- **Check:** the release, the time, the correlation ID and `reason`; compare with `emh alarms` of that release.
- **Do:** keep the record.
- **Escalate:** at once, to engineering.
- **Closed when:** engineering has named the original signal and its catalog entry exists.
