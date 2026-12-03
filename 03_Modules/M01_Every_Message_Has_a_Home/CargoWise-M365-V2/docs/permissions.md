# Permissions of V2 (C5 v4)

Design v3, section 0.6 and Appendix B; Engineering Standard 3 ("Rechte") and 5. Every permission V2 asks for is in
this file. A test (`tests/static/test_permissions.py`) compares it with the roles in `infra/`, the roles the Exchange
module can assign, and the Graph calls of the package. A role in the code that is not here, or a wider one, fails CI.

## Identities

| Identity | What it is | Used by |
|---|---|---|
| runtime | the user-assigned managed identity `id-<prefix>-<env>-runtime` | the Function app: webhook, timer, worker, sweeper, RBAC probe |
| deployment | the Entra application that IT registers for GitHub OIDC, with two federated credentials per environment: one for the GitHub environment `<env>` (the what-if job) and one for `<env>-apply` (the apply job), each with the subject `repo:<organization>/<repository>:environment:<name>` | `deploy.yml` only |
| provisioning | a separate identity, just in time, for template mailboxes | template apply (C3); not created in C5 |
| report | a separate identity for the scorecard mail and the pilot site | C6 |
| Exchange admin | a person, with just-in-time Exchange roles | `exchange/EmhExchange` |

## Azure roles

| Role | Role definition ID | Scope | Identity | Why |
|---|---|---|---|---|
| Storage Blob Data Owner | b7e6dc6d-f1e8-4753-8033-0f276bb0955b | the storage account | runtime | the deployment package and the host's leases (Flex Consumption) |
| Storage Queue Data Contributor | 974c5e8b-45b9-4653-ba55-5f855dd0fb88 | the storage account | runtime | the Functions host |
| Storage Table Data Contributor | 0a9a7e1f-b9d0-4cc4-a60d-0319b160aaa3 | the storage account | runtime | the Functions host |
| Azure Service Bus Data Sender | 69a216fc-b8fb-44d8-bc22-1f3c2cd27a39 | the queue `wake` | runtime | the webhook and the timer queue wake-ups |
| Azure Service Bus Data Receiver | 4f6d3b9b-027b-4f4c-9142-0e5a2a2247e0 | the queue `wake` | runtime | the page worker reads them |
| Key Vault Secrets User | 4633458b-17de-408a-b874-0445c86b69e6 | the key vault | runtime | the clientState secret `emh-client-state` and, during a rotation, `emh-client-state-previous`: get and list, nothing else |
| Monitoring Metrics Publisher | 3913510d-42f4-4e42-8a64-420c390055eb | Application Insights | runtime | telemetry with Entra ID; local authentication is off |

The deployment identity holds Contributor on the environment's resource group and Role Based Access Control
Administrator there, with a condition that lets it assign the seven roles above and no other. IT grants both; Bicep
does not.

## People, just in time

These roles are not in Bicep: Kinward Freight IT grants them to named people, for the time of a task (runbook, Who may change
what). Each environment gets its own grants; none is permanent.

| Task | Role | Scope |
|---|---|---|
| on call: read alerts, logs and the app's state | Reader; Log Analytics Reader | the resource group; the workspace |
| stop or start the app, freeze a mailbox, read the host's master key for the RBAC probe | Website Contributor | the Function app only |
| set or rotate the clientState secret | Key Vault Secrets Officer | the key vault only |
| change a SQL firewall rule, read the dead-letter queue's reasons | Contributor; Azure Service Bus Data Receiver for a peek | the resource group; the queue `wake` |
| remove a tenant-wide grant of the app in Entra | Cloud Application Administrator | the tenant, for that change |
| apply the schema, create the database users | membership of the server's Entra admin group (`sqlAdminGroupName`) | the database, for that change |
| restore the database to a point in time | SQL DB Contributor | the SQL server |
| bring a CargoWise export into force | membership of the export operators' group, a member of `emh_loader` | the database |
| read the on-call views of the database | membership of on-call's group, a member of `emh_reader` | the database |

## Microsoft Graph application permissions

| Permission | Identity | Scope | Status |
|---|---|---|---|
| Mail.Read | runtime | the pilot mailboxes only, through RBAC for Applications (`Application Mail.Read`); no tenant-wide consent in Entra | C5: subscriptions, delta, the RBAC probe |
| Mail.ReadWrite | runtime | the same scope (`Application Mail.ReadWrite`) | not granted until a tenant test passes; C7 v1: the effect writers for categories, folders, moves and drafts, granted with the first such effect in `EMH_WRITERS` (`docs/tenant-tests.md`) |
| MailboxSettings.ReadWrite | runtime or provisioning | the pilot scope (`Application MailboxSettings.ReadWrite`), or the registered template mailboxes | not granted until its tenant test passes; C7 v1: `category.ensure`, or Kinward Freight's provisioning script makes the master categories and the effect stays out of `EMH_WRITERS` |
| Mail.Send | report | the service mailbox | not granted in C5 (C6) |
| Sites.Selected | runtime | the pilot site, with an explicit write grant | not granted until its tenant test passes; C7 v1: `scorecard.publish` |

RBAC for Applications adds to Entra grants. A tenant-wide Mail.Read grant in Entra is removed first; the RBAC probe
(`/api/ops/rbac-probe`) and `Test-EmhRbacForApplication` then show a mailbox outside the pilot denied, at least two hours
after the change (T3).

## Exchange Online roles

| Role | Holder | For |
|---|---|---|
| Application Mail.Read | runtime, by RBAC for Applications | read the pilot mailboxes (`Set-EmhRbacForApplication`) |
| Application Mail.ReadWrite | runtime, by RBAC for Applications | not assigned in C5; the module refuses any other role |
| Organization Management (role group) | Exchange admin, just in time | the service principal, the scope and the role assignments |
| Transport Rules | Exchange admin, just in time | the edge rules in test mode (`Set-EmhEdgeRule`) |
| Message Tracking | Exchange admin, just in time | the trace aggregates (`Get-EmhTraceAggregate`) |
| View-Only Recipients | Exchange admin, just in time | the inventories (`Get-EmhMailboxInventory`, `Get-EmhEwsInventory`) |
| Mail Recipients | Exchange admin, just in time | sent-item copies, the OWA policy and the MRM assignment |
| Retention Management | Exchange admin, just in time | the MRM tag and policy (`Set-EmhMrmPolicy`) |

## Database

The schema (`docs/sql/azure-sql.v1.sql`) creates three roles and gives each the rights its holder uses, and no other
(EM20-23). Every database user is a member of one role and holds nothing of its own; Entra principals become users
with `docs/sql/azure-sql.v1.runtime-user.sql` (the runtime) and `docs/sql/azure-sql.v1.role-member.sql` (a group of
people), each bound to its principal's object ID. No role holds DELETE or DDL. A static test derives the runtime's
column list from the statements of the store, so the grants and the code cannot drift apart.

| Grant | Holder | Why |
|---|---|---|
| SELECT and INSERT on every table but `snapshot`; UPDATE only of the columns the store's statements set: `action` (status, mode, stage, payload, updated_at, fence, calls, lease_until, not_before, target_native_id_hash, reconcile_attempts, reconcile_last_result), `workitem` (doc, state, sweep_at; since C6 v1; sweep_key since C6 v2), `journal` (finished), `delta_cursor` (link), `crash` (count), `fail_open_episode` (closed_at), `delta_run` (completed_at), `identity_entry` (collision_id), `known_delivery` (workitem_id), `draft_count` (count), `open_request` (document_type) | the role `emh_runtime` | the store (O16) and the pipeline's state between messages (O28, ADR-019); no key, tuple or locator can change |
| SELECT and INSERT only on `dead_letter`, `identity_delivery` and `thread_entry` | the role `emh_runtime` | a dead letter, a delivery and a thread entry are written once (EM19 G-F74) |
| SELECT on `snapshot` | the role `emh_runtime` | the worker reads the read model in force; it never writes one |
| INSERT and SELECT on `dbo.filing_journal`; DENY UPDATE and DELETE | the role `emh_runtime` | the journal is append-only (EM16 G-F55); its trigger refuses UPDATE and DELETE as a second guard |
| SELECT, INSERT and UPDATE on `snapshot` | the role `emh_loader` | the export operator brings a CargoWise export into force with `emh readmodel load` after the loader's checks (EM20-10) |
| SELECT on the views `ops_progress`, `ops_journal`, `ops_actions`, `ops_dead_letters`, `ops_store` | the role `emh_reader` | on-call: counts, times and codes, never a locator, a link or a hash of a message (EM20-11) |
| membership of `emh_runtime` | the runtime's database user, bound to the identity's object ID; Azure SQL keeps its client ID as the SID | the Function app signs in as its managed identity (`Authentication=ActiveDirectoryMsi`) |
| membership of `emh_loader`, `emh_reader` | the Entra group of the export operators, and of on-call, just in time | people sign in as themselves, with multifactor authentication |
| the server's Entra admin | the Entra group that administers the server (`sqlAdminGroupName`, Bicep) | the schema and the users, applied by a named DBA under a change record, once per environment (runbook, The SQL store) |
| a firewall rule for the Function app | Kinward Freight IT decides (`sqlFirewallRules`); for real mail, O29 or Security's written exception | the app has no virtual network yet (O29); until it has, its outbound addresses must reach the server |
| a firewall rule for a DBA's workstation | the Azure platform owner, one address, just in time | the preflight of the runbook's The SQL store, removed when the task ends |

**Who may delete.** The V2 runtime role has no row-delete rights, and it cannot change a key, a tuple or a locator. The
filing journal also rejects ordinary UPDATE and DELETE through its trigger. Only designated, approved DBAs may carry
out records disposition or schema maintenance, through a reviewed and audited procedure: a member of the admin group
can disable a trigger or truncate a table, and `TRUNCATE TABLE` fires no delete trigger (EM20-24). The runbook's first
page says who approves it.

**Schema changes.** `azure-sql.v1.sql` is a baseline, applied once to a database verified empty, by a named DBA in the
admin group, with the release's checksum and the checks of the runbook in the change record. No workflow runs DDL;
Bicep creates the server and an empty database only. A later change of the schema is a reviewed forward migration of
its own, with its approval row; C5 has none (EM20-25).

The CI job `sql-server` adds principals of its own on a SQL Server container (`tests/sql/runtime_ci.sql`): a login in
`emh_runtime` and `emh_loader` for the conformance suite, and users without a login in `emh_runtime` alone and in
`emh_reader` alone. `tests/sql/schema_test.sql` then checks, as those users, that the runtime can delete nothing, change
no key, tuple, thread entry, dead letter or snapshot, write nothing to the filing journal but rows, and create no
table, each refused for a permission and not by a trigger, and that on-call reads the views and no table. The
database runs with read-committed snapshot on, as Azure SQL Database does (EM19 G-F78).
