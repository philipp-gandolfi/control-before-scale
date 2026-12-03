# Every Message Has a Home — Technical Design v3

**Deliverable 02 · Design v3, after Gate B and the code of increments C1 and C2 · November 29, 2026**

- **For:** Kinward Freight: IT, developers, CargoWise administration, records management, finance
- **Lead:** Reviewer C
- **Decisions:** Gandolfi Insight
- **Gate B:** Gandolfi Insight approved Design v2 on November 28, 2026, with the six decisions in section 0.2. This version keeps that design and brings it to the state of the code.
- **Reviews answered:**
  - EM07 (Reviewer B, red team of Design v1, 18 findings) and EM08 (Reviewer A, fact check of Design v1, 108 findings and 22 questions)
  - EM09 and EM11 (Reviewer B, reviews of the core C1 v1 and v2, 13 and 7 findings)
  - EM10 (Reviewer A, fact check of Paper v1, 69 findings and 21 questions), for the facts, the gates and the questions it changed
  - EM12 and EM13 (Reviewer B, review and re-check of the receiving end C2 v1 and v2, 6 and 11 findings)
  - Reviewer C's own findings C-01 to C-04 and the correction of section 6.2

  Every finding is answered in Appendix H.
- **What changed from v2:** the client tiers A to E (ENT26), the quote validity from the quote and the reminder before its end (ENT27, ENT28), the client wait closed by phone (ENT25), the security verdict at the door (O10), the parsing rules that EM12 and EM13 forced (section 2A.5), the scan of quoted lines the thread does not hold (section 2A.9), the portable reading of the contracts (C-04, U16), the gates with their signatories (section 6.3) and facts F52 and F53. Appendix H.8 lists every change by section.
- **Built so far:** the package `CargoWise-M365-V2` 0.2.0.dev4 holds the core (C1) and the receiving end (C2), with 665 tests. Section 0.8 says what exists and what is still design.
- **Data:** synthetic only. Every organization, person, job and address in this document is marked MODEL or uses an RFC 2606 domain. Kinward Freight appears only as Kinward Freight (MODEL) at `kinward-model.example.org`. John Doe is a fictional placeholder.

**How to read this document**

- **Status labels:**
  - `DOCUMENTED`: a public primary source, cited by fact ID F1 to F53 (Appendix G)
  - `TENANT-CONFIRMED`: confirmed in Kinward Freight's tenant or CargoWise instance; none yet
  - `OPEN`: an assumption, with the question that settles it
  - `SIMULATION`: a contract stub that stands in for a vendor interface nobody has confirmed
  - `PROPOSAL`: a project requirement that a vendor or Kinward Freight still has to accept
- **Guarantees:** Where the text says something "happens at most once," that is a property V2 must show in tests, not a promise of the platforms (EM08-74). Every such property names its test.
- **Identifiers:**
  - Decisions: ENT1 to ENT30 (project brief v3) and ADR-001 to ADR-015 (Appendix C)
  - Project rules: R1 to R13 (project brief v3, section 5), for example R10, "foreign content is data"
  - Questions: W (WiseTech, CargoWise administration), T (tenant and IT), EM05-Q, EM08-Q and EM10-Q (follow-up questions), all listed in Appendix E
  - Open points of the code reviews: U1 to U16 (Appendix E.3). Reviewer B's open points on Design v1 are EM07-U1 to EM07-U10 (Appendix H.1), a separate series
  - Open items of the package: O1 to O14 (Appendix E.4); Reviewer C's own findings: C-01 to C-04 (Appendix H.8)
  - Review findings: G-B, G-M, G-N (EM07), G-C (EM09), G-E (EM11), G-F (EM12, EM13)
  - Patterns: M1 to M30 (patterns v3)
  - Contracts: `*.v1`, in the separate Appendix D, revision 6

## Summary

- **Generate less mail.** In the pilot, CargoWise is the only sender of notices, configured through one notification matrix (a PROPOSAL until the CargoWise administrator confirms it). V2 counts notices; it never sends them. That is Track 1.
- **Read once.** Every mail that still arrives becomes exactly one work item, however many mailboxes it lands in. The work item has one owner and a deadline. Its status comes from ordered facts, not from the read flag, an out-of-office reply or a one-line acknowledgment. That is Track 2.
- **File once.** The record of a shipment is the CargoWise job. The clerk sees mail through a default inbox chosen by role. Old mail moves to the Exchange Online archive after two years; twelve months comes only after eDocs holds the record. Nothing is deleted by V2, and no new PST files are created. That is Track 3.
- **Effects are tested, not assumed.**
  - Every external effect has an action key, a row written with the decision, a fencing token and a check of the target before any retry.
  - Only the process that made the call may retry it. A successor never repeats a call that is not safe to repeat.
  - What the target cannot show reliably stays in `shadow`.
- **Link narrowly.** A mail is linked to a job automatically only when a job number in the sender's own new text names exactly one job and nothing contradicts it. Everything else goes to the review list, which has an owner and a deadline. What the parser cannot cut safely, such as a quote that starts inside a line or a plain part that disagrees with its HTML part, also goes there.
- **Close by the right fact.** A wait closes only by the requested document in CargoWise, by a person, or, for a client waiting on us, by a person who answered on the phone; those phone closures are counted separately (ENT25).
- **Earn trust gradually.**
  - The pilot in Houston (HOU-01) runs `report`, then `shadow`, then `limited`.
  - The first visible effect is an added category. CargoWise is only read, and there is no language model.
  - A high-risk scan runs on every message before anything else can act on it.
- **Measure honestly.** Message Trace gives transport counts only. Business measures start in the `report` and `shadow` weeks and compare like with like. The Monday Scorecard describes what changed; it does not claim a cause.
- **Built, not assumed.** The core and the receiving end exist as code, reviewed four times by Reviewer B, with every review finding a test that failed before its fix (section 0.8). Effects, filing, operations and measurement are still design.

---

## 0. Overview

### 0.1 Scope

The design covers the six sections of the brief, plus section 2A for the receiving end (ENT8) and section 2B for the default inbox (ENT24). It is written so that Kinward Freight's own developers can build, test and run V2 without us (ENT4: no V1 code exists; V2 is new).

**Guiding sentence:** The best email is the one nobody has to write. Every email that still comes is read once and has exactly one home: the CargoWise job.

### 0.2 Decisions in force

| ID | Decision (short) |
|---|---|
| ENT1 | Pilot: shipment status and missing documents, Houston HOU-01; the invoice mailbox comes later |
| ENT2 | V2 does not write to CargoWise in the pilot; eDocs writes only after WiseTech confirms the interface, behind a switch |
| ENT3 | Native CargoWise and Microsoft 365 features first; own code only where they fall short |
| ENT8 | The receiving end is a track of equal rank |
| ENT9 | Track 1 native; Track 2 own code for IN2 to IN9; Track 3 filing proposals in the pilot. Retention and holds through Purview; moves to the archive through Exchange retention tags (EM08-47) |
| ENT10 | Python 3.13, Azure Functions Flex Consumption with managed package deployment, Service Bus Standard with sessions, Azure SQL, Bicep |
| ENT11 | The pilot work list is a Microsoft List with a unique `ActionKey` column; SQL holds the truth |
| ENT12 | No language model in the pilot; the build contains no model client |
| ENT13 | Zero false noise, zero false job links, zero duplicate effects, zero high-risk mails without a person, zero message bodies in logs, all before `limited` |
| ENT14 | Languages: EN, ES and FR active; DE and PT prepared, switched off |
| ENT15, ENT23 | Pre-period: Message Trace V2 aggregates for transport volume only; business measures from the `report` and `shadow` weeks |
| ENT16 | `limited` starts at pilot week 3 at the earliest, with categories only |
| ENT17 | Track 3 in the pilot: filing proposals, a PST inventory and import plan without import, an EWS inventory |
| ENT18 | All examples are fictional (John Doe, MODEL) |
| ENT19 | Monday Scorecard as a SharePoint file per week plus a mail with the link; Teams only as a pinned tab |
| ENT20 | Kinward Freight signs a measurement charter before `limited` |
| ENT21 | SARA is tested first for outbound requests; V2 follows up only on what SARA does not |
| ENT22 | Sent-item copies are kept in the shared mailbox for Send As and Send on Behalf |
| ENT24 | A default inbox per role, defined as code; in the pilot only on registered shared mailboxes |
| ENT25 | A client wait (`waiting_on_us`) may close when the owner answered on the phone, with the closure `person_answered_by_phone`; never for high risk; the scorecard counts these closures separately per desk and week |
| ENT26 | Client tiers A to E by a Pareto analysis of the desk's volume over twelve months; recomputed quarterly; the desk lead may override with a reason (section 2B.8) |
| ENT27 | The validity of a quote comes from the date on the quote; there is no default; a quote without a readable date goes to the review list (`quote_validity_missing`) |
| ENT28 | One more reminder to the owner two business days before a quote's validity date, in the branch calendar; never to the customer |

**Gate B** (Gandolfi Insight, November 28, 2026) approved Design v2 with six decisions, all kept here:

1. In the pilot only CargoWise sends notices; V2 counts them (sections 1.3, 1.4).
2. Automatic links only under the strict rule; the party profile runs in shadow (section 2A.7).
3. The archive after 730 days until eDocs, then twelve months; no new PST files (section 2B.6).
4. The default inbox in the pilot only on team mailboxes, one folder per client (section 2B).
5. A quote counts as accepted in the pilot only when a person or CargoWise says so (section 2B.5).
6. A person sends the weekly mail until the lost-response test passes (section 6.4).

**Further decisions by Gandolfi Insight:** the reference stays Python 3.13 (ADR-010, November 28, 2026); a time written with `-00:00` takes the zone of its environment (U16, section 3.2); the project decisions ENT29 and ENT30 on reviews and gates are in section 0.8.

### 0.3 Context

```mermaid
flowchart LR
  ext["Customers, carriers, agents,<br/>brokers, authorities (MODEL)"] -->|"mail"| exo["Exchange Online<br/>(pilot shared mailboxes)"]
  staff["Kinward Freight (MODEL) clerks<br/>e.g. John Doe"] -->|"Outlook"| exo
  cw["CargoWise<br/>(jobs, milestones, eDocs, SARA)"] -->|"notices"| ext
  cw -->|"supported export<br/>with control file"| v2["V2 service<br/>(Azure, Kinward Freight tenant)"]
  exo -->|"Graph change notifications<br/>and delta"| v2
  v2 -->|"categories, drafts, list items<br/>(by mode)"| exo
  v2 -->|"work list"| lists["Microsoft List<br/>(pilot work list)"]
  v2 -->|"scorecard file"| sp["SharePoint<br/>(pilot site)"]
  v2 -->|"link mail"| mgr["Branch manager, ops lead, IT"]
  purview["Purview and Exchange<br/>retention, archive, eDiscovery"] --- exo
  defender["Defender for Office 365<br/>and EOP"] --- exo
```

### 0.4 Containers

```mermaid
flowchart TB
  subgraph Azure["Azure (Kinward Freight tenant)"]
    wh["Function: webhook<br/>validates, wakes, no SQL<br/>one always-ready instance"]
    tm["Function: delta_timer<br/>wakes mailboxes without notification"]
    dw["Function: delta_page_worker<br/>one session per mailbox"]
    ob["Function: outbox_sweeper<br/>fenced dispatcher"]
    sla["Function: sla_sweep<br/>deadlines in branch calendar"]
    sc["Function: scorecard<br/>UTC sweep, Monday 08:00<br/>America/Chicago computed in code"]
    tp["Function: template_provisioner<br/>just-in-time identity<br/>plan, apply, drift (ENT24)"]
    rm["Function: readmodel_loader<br/>control file checked, all or nothing"]
    sb[("Service Bus Standard<br/>sessions per mailbox<br/>(a lock, not a fence)")]
    sql[("Azure SQL<br/>work items, actions, outbox,<br/>journal, leases, cursors")]
    blob[("Blob Storage<br/>report artifacts")]
    kv["Key Vault<br/>Secrets User per identity"]
    mon["Azure Monitor<br/>OpenTelemetry, redacted by V2<br/>before export"]
  end
  msgraph["Microsoft Graph"] -->|"notification"| wh
  wh -->|"wake-up"| sb
  tm -->|"wake-up"| sb
  sb --> dw
  dw -->|"delta pages"| msgraph
  dw -->|"decide + action rows<br/>one transaction"| sql
  ob -->|"conditional claim"| sql
  ob -->|"one call, then reconcile"| msgraph
  sla --> sql
  sc --> sql
  sc --> blob
  tp -->|"folders, categories<br/>(registered mailboxes)"| msgraph
  rm --> sql
```

- **One mailbox, one consumer.** The webhook and the timer feed the same Service Bus session, so one mailbox is never processed twice at the same time (EM08-51).
- **Order is not a fence.** The session lock orders the work; SQL leases and fencing guard the effects (F46).
- **Redaction is V2's job.** OpenTelemetry carries what V2 hands it. V2 removes bodies, subjects and addresses before export, and tests that it does (section 5.7, EM08-88).

### 0.5 Modes and switches

| Mode | What V2 does | What people see |
|---|---|---|
| `report` | captures, identifies, references, classifies; writes work items and the journal | nothing; the scorecard runs |
| `shadow` | additionally decides every effect and records it as an action row with status `shadow` | nothing; the would-be effects are measured against a sample of the review list |
| `limited` | performs, in stages, the effects the configuration allows (below) | categories, then drafts a person sends, then moves |
| `write` | effects outside Microsoft 365, such as eDocs (ENT2) | only after WiseTech's confirmation; a tenant setting, never a merge |

**Stages of `limited`:**

- **L1:** added categories.
- **L2:** drafts, only if the correlation token can be written in the creating call (EM08-69, EM05-Q03). Otherwise a lost response means `outcome_unknown` and no second draft.
- **L3:** folders and moves, only after a clean shadow run (ADR-007).

**Switches and safeguards:**

- In `report` and `shadow` every stage is off. The configuration contract rejects anything else (Appendix D).
- Each IN step has its own switch, and each mailbox can be frozen without a deployment (M26).
- **Fail-open:** if the review list is older than its deadline, `limited` stops categorizing and moving new mail, and the normal inbox takes over. Capture continues (M25).

### 0.6 Permissions

The details are in Appendix B. In short:

| Identity | Permission | Scope |
|---|---|---|
| runtime | Graph `Mail.Read` (application) | pilot mailboxes only, through RBAC for Applications, without tenant-wide consent. RBAC for Applications adds to Entra grants, so a broad Entra `Mail.Read` grant is removed first; a test must then show that a mailbox outside the pilot is denied after propagation (F8, T3, EM08-Q01) |
| runtime, for `limited` | Graph `Mail.ReadWrite` (application): categories, flags, drafts, moves | same scope |
| provisioning, separate and just-in-time | `Mail.ReadWrite` for folders and `MailboxSettings.ReadWrite` for master categories (F38, F39) | registered template mailboxes only |
| report | `Mail.Send` and `Mail.ReadWrite`; `Sites.Selected` with an explicit write grant on the pilot site | the service mailbox; the pilot site |
| all | Azure data-plane roles scoped to the resource (Service Bus, Storage, SQL database user, Key Vault Secrets User) | resource |

### 0.7 Decision records

| ADR | Decision |
|---|---|
| 001 | Azure SQL is the system of record; the outbox and the decision share one transaction |
| 002 | Action key: effect, namespaced business ID with fact identity, target instance, window. The primary key is the SHA-256 of the canonical tuple, with the tuple stored and compared |
| 003 | Flex Consumption, one delta page per unit of work; the webhook returns at once and keeps one always-ready instance |
| 004 | Service Bus sessions per mailbox; a session lock is not a fence; duplicate detection is auxiliary |
| 005 | Own `httpx` Graph client; immutable IDs mandatory on Outlook requests; no POST retry |
| 006 | No classifier model in the pilot build |
| 007 | First visible effect: added categories; drafts only with a token in the creating call; moves only after a clean shadow run |
| 008 | Two contracts: `event.v1` for CargoWise facts, `workitem.v1` for mail |
| 009 | The scorecard describes; causal claims only against the pre-registered charter |
| 010 | Python 3.13, with a documented mixed Unicode profile; confirmed as the reference by Gandolfi Insight, with `PORTING.md` for a later port (revised) |
| 011 | Default inbox per role as versioned code: folder identity in an extended property, one folder per client, never deleting (revised) |
| 012 | Archive after two years while eDocs writes are off; shorter only as a counted migration; no new PST files (revised) |
| 013 | Categories and List items are projections of a desired state, written as revisions (new) |
| 014 | Bytes of attachments are read only to compute a hash, bounded and in memory; every attachment is hashed on receipt, so a later forward can link (revised, U13) |
| 015 | The hand-written JSON Schemas stay the contract; pydantic models mirror them, and tests send every example and rejecting case through both (new, accepted in EM09) |

### 0.8 What exists today

The developer package `CargoWise-M365-V2` is built in increments (section 6.7). Two exist:

| Increment | Version | Content | Reviews |
|---|---|---|---|
| C1 core | 0.1.0.dev4 (C1 v4) | action key, window, normalization with the pinned TR39 table, recognizers, read-model index, link rule, ordered fact function, client tiers, quote dates, rules as data, pydantic mirrors of `action.v1`, `workitem.v1`, `event.v1` | EM09, EM11 |
| C2 receiving | 0.2.0.dev4 (C2 v4) | IN1 to IN7 for one delivered message: security verdict, capture per delta page with a Graph fake and a read-only Graph adapter, MIME and HTML parsing, identity, separation, references, high-risk scan, trust, intent, owner and deadlines, follow-up facts, quote cycle, draft proposals; every effect as an `action.v1` row in `shadow` | EM12, EM13 |

**Gates of the last runs** (`TESTS_RUN.md`, `MUTANTS.md` in the package):

| Gate | Result | Threshold |
|---|---|---|
| tests | 665 passed | all |
| branch coverage (coverage.py) | 100.0% of 1,052 branches, 100.0% in total | 95% |
| mutation score (mutmut on `src/emh/domain`) | C2 v3: 3,456 mutants, 3,178 killed, 278 equivalent, 100.0%; 93.1% if the free-text mutants counted; not run for C2 v4 (ENT30) | 80% |
| mypy `--strict`, ruff, ruff format | clean | clean |
| import-linter | 2 layer contracts kept | all kept |
| contracts, Appendix D revision 6 | 114 rejecting cases rejected, 65 also by the pydantic mirror; 14 examples valid | all |
| receiving release gates | 17 named tests and a completeness check (section 5.7) | all |

**What these numbers do not say:**

- Nothing has touched a tenant. Graph is a fake built from Microsoft's public examples; the read adapter is GET only.
- Nothing is sent, moved or deleted. Effects are complete `action.v1` rows in mode `shadow`; the outbox, dispatcher and reconcile come in C3.
- The tests run on synthetic MODEL mail. The rates on real mail are measured in C6, on the corpora and in the pilot.
- `domain/timestamps.py` and `domain/model.py` changed in C2 v4 (U16) after the last mutation run. Their branches are fully covered, but no mutant has tested the new tests (ENT30).
- Reviewer B re-checked C2 v2 in EM13; C2 v3 and v4 were not reviewed again (ENT29). Every EM13 finding was reproduced on Python 3.13 before it was fixed; G-F14 did not reproduce.

**Project decisions on reviews** (Gandolfi Insight): the C2 review carried no re-check of C1 (November 28, 2026); Reviewer B re-checked C2 v2 (EM13); no further review of C2 v3 (ENT29); no mutation run for C2 v4 (ENT30).

---

## 1. Reducing email at the source (Track 1)

### 1.1 Why people write

Most inbound mail in a forwarding branch answers a gap, roughly one of three kinds:

- **A status nobody pushed.** "Where is my container?"
- **A document nobody asked for clearly, or nobody confirmed.** "Did you get the commercial invoice?"
- **An owner nobody can see.** "Who handles this now?"

Every status inquiry that arrives after a proactive notice shows a notice that did not land. V2 counts these by CargoWise organization code and class (IN9, section 2A.13). Track 1 removes the reasons; Track 2 handles what still comes.

### 1.2 Native first in CargoWise

| Capability | Use | Status |
|---|---|---|
| Workflow tasks, milestones, events, exceptions, escalations | the source of every proactive notice and every deadline | `DOCUMENTED` that it exists; Houston configuration `OPEN` (W8, W16) |
| Recipient rules and templates | who gets which notice in which language | `OPEN` (W8) |
| Neo, Customer Ticket Portal, eDocs, eConversations | answer status questions without mail; the portal uses eDocs and eConversations (F5) | `DOCUMENTED` (F5); license `OPEN` (W16) |
| Smart Auto Request Agent (SARA) | outbound requests for missing information, with follow-up, matched back to the job | `DOCUMENTED` (F21); Houston availability, human approval of every reminder and data terms `OPEN` (W13, EM05-Q05) |
| eAdaptor Next | later, read-only access to job facts | `DOCUMENTED` (F2, F3); access for Kinward Freight `OPEN` (W2, W10) |

**Rule:** V2 never sends what CargoWise sends. Each notice type has exactly one emitter in the matrix.

### 1.3 The notification matrix

Each row is a notice type. The matrix is data (`config/examples/matrix.yaml`), versioned and reviewed like code.

**Status: PROPOSAL.** The public CargoWise material confirms the workflow capabilities (EM08-55), but not every field below. Each critical scenario is verified with the CargoWise administrator before it is relied on (EM08-56, EM08-Q11).

| Field | Meaning | Example (MODEL) |
|---|---|---|
| `event` | the CargoWise fact that triggers the notice | `eta_changed` |
| `audience` | a role, never a person | `consignee_ops` |
| `channel` | mail, portal, EDI | `mail` |
| `timing` | `immediate` or `digest` with window | `digest` daily 07:00 America/Chicago |
| `quiet_hours` | when nothing non-critical goes out | 19:00 to 06:00 local |
| `fallback` | the channel when the first fails | `portal` |
| `fact_identity` | business ID with fact identity, and window; V2 counts the notice once under it | `job:S900000010\|eta:2026-11-20T14:00`, `2026-11-19@America/Chicago` |
| `emitter` | who sends; in the pilot always CargoWise | `cargowise` |

- **Profiles per customer:**
  - which events a customer wants
  - digest or immediate
  - the language
  - the portal instead of mail
- **Critical events:**
  - a customs hold, a demurrage risk and a missed cut-off have `window_id = none`, so a digest can never swallow them
  - the exception sits in the matrix, not in code (M9)
- **Validation:** a matrix with two emitters for one event, or with V2 as an emitter in the pilot, fails.
- **The 20 notification scenarios** of the realism corpus (EM03, N01 to N20) are the acceptance tests of the matrix. Each is a test with an expected count of notices, counted from the read model.

### 1.4 One notice per fact

- **In the pilot, CargoWise is the only emitter.** V2 creates no `notice.send` rows; it counts notices afterwards from the read model.
- **The matrix is a PROPOSAL** (EM08-56). Each critical scenario is verified with the CargoWise administrator before it is relied on.
- **Repeats:** whether CargoWise itself suppresses a repeated notice for the same fact is W8. It is not a property V2 can prove.
- **V2's own part:**
  - A matrix with two emitters for one event fails validation.
  - A repeated read-model row with the same fact identity increments the sent count by zero.
  - A new ETA is a new fact and counts as a new notice.

### 1.5 No duplicates across CargoWise, Outlook and Teams

- **One emitter per notice type** (matrix column `emitter`).
- **Outlook:** V2 creates drafts only for replies to inbound mail (IN7), never notices.
- **Teams:**
  - no posts in the pilot (ENT19)
  - the channel create contract has no caller-supplied deduplication key, and channel listing supports neither filter nor search (F17, EM08-17)
  - a marker plus a complete enumeration may find a post, but absence proves nothing
  - posts stay in `shadow` until EM05-Q01 shows a reconcilable adapter

### 1.6 The feedback loop

The scorecard shows "status inquiries per shipment after a proactive notice," by mode (air, ocean, road) and by sender organization, with the minimum group and cell sizes of section 6.4. The largest senders become candidates for a sender program (section 2A.13). This is how Track 2 feeds Track 1.

---

## 2. Complementing Microsoft 365

### 2.1 Mail flow rules

Exchange mail flow rules handle only the edge (IN1): marking bulk, auto-replies and delivery reports.

- **Test mode first.**
  - In test mode a rule evaluates its conditions without its normal actions (F14).
  - Incident reports and policy tips can still be visible, so test-mode rules are configured without them.
  - V2 never takes a would-be mark from test mode as live input (EM08-14). The effect is read from the rule reports.
- Every rule has an owner, an IT approval, a test-mode period and monitoring.
- No rule deletes or redirects mail outside the tenant.
- Native protection may still quarantine malware. That is a security disposition, counted separately (section 2A.2).

### 2.2 Shared mailboxes

- The pilot works in shared mailboxes, registered by a stable business code. GUID and SMTP address are attributes, not the key.
- **Prerequisite (ENT22, F15):** sent-item copies are kept in the shared mailbox for Send As and Send on Behalf.
  - IT sets `MessageCopyForSentAsEnabled` and `MessageCopyForSendOnBehalfEnabled` and reads both back (EM08-15).
  - Without them, a reply sent by a clerk sits only in the clerk's own Sent Items, and the follow-up logic cannot see the answer.
  - An acceptance test covers both send routes (T2). A missing sent copy is never evidence that nobody replied.

### 2.3 Lists, Power Automate, Teams, SharePoint

- **Microsoft List** as the visible work list (ENT11):
  - a single-line `ActionKey` column, required, indexed and unique (F18); uniqueness is case-insensitive, and the key is stored in canonical lowercase
  - no Graph error code for a duplicate is documented (EM08-49): an ambiguous create is answered by a query on the exact `ActionKey`, never by reading the status code
  - SQL holds the truth; the list is a projection: one item per work item, created once, then numbered revisions (section 3.3, ADR-013)
  - acceptance depends on EM05-Q02 and EM08-Q08: simultaneous creates with the same key leave one item, and both callers reconcile to it
- **Power Automate:** personal tier only (section 2.5). No production flow on a pilot path without IT approval (T9, EM08-Q04).
- **Teams:** the scorecard as a pinned SharePoint tab that the team owner configures; no posts (section 1.5, EM08-93).
- **SharePoint:**
  - `Sites.Selected` with an explicit write grant on the pilot site; consent alone grants no site access (EM08-77)
  - one scorecard file per ISO week and audience, at its own path; a "latest" pointer moves forward only, never to an older week
  - a write creates or replaces the file (EM08-76), so publication is checked by the file's digest at its week's path, not by the path alone; library versioning and retention are confirmed at EM08-Q19

### 2.4 Invoices (second stage)

- The CargoWise Invoice Processing Portal comes first (F4; scope `OPEN`, EM08-Q12). Its material also allows configurable straight-through posting, so V2 assumes no mandatory human approval inside it (EM08-04). A SharePoint register is built only if it does a job the portal does not.
- **Invoice key** across entities, suppliers, credit notes and corrections: entity code, supplier organization code, normalized invoice number and document type (invoice, credit note, correction).
  - The amount is not part of the key, because a correction changes it.
  - A correction cites the document it corrects.

### 2.5 Governance in three tiers

| Tier | Who owns it | What is allowed | Guardrails |
|---|---|---|---|
| Personal | the clerk | own Outlook rules and folders under `99 Personal`, own templates | no automatic forwarding outside the tenant, set by an outbound policy (T9); no rule bypasses the review list; Power Platform data policies limit connectors. These are two separate controls, and neither enforces the rest of this model (EM08-94, EM08-Q04) |
| Team | the desk lead | the default inbox per role (ENT24, section 2B), team categories, deadlines per desk | the template is versioned; changes are tested on a test mailbox first; a drift report runs weekly |
| Central | IT | the V2 service, mail flow rules, retention, archive policy | change control, monitoring, on-call, runbook; `write` is a tenant setting |

Without the team tier, 300 personal solutions become 300 shadow processes. With it, what works in one inbox becomes the next version of the template (M28).

---

## 2A. The receiving end (Track 2)

Kinward Freight does not control who writes to it. This section covers every mail that still comes.

### 2A.1 Principles

1. **Foreign content is data.** Nothing in a mail triggers an effect that is not configured as a rule. No instruction in a body, signature or attachment name is followed (R10).
2. **Nothing happens silently.** What is not unambiguous goes to the review list with a reason code, an owner, a deadline and an age.
3. **One read, one owner, one home.**
4. **Fail open:** when the review list is overdue, the system steps back to the normal inbox (M25).
5. **Each mailbox can be stopped on its own** (M26).

### 2A.2 The pipeline

| Step | Input | Output | Native part | Own code | On failure |
|---|---|---|---|---|---|
| IN1 Edge | message at Exchange | marks for spam, phish, bulk, auto-reply, delivery report | EOP, Defender, mail flow rules in test mode | the security verdict from the topmost `X-Forefront-Antispam-Report`, read with spaces and in any case; spam and phishing classes come only from here (O10) | V2's own rules never delete. Native protection may quarantine malware and stop delivery (EM08-60): capture coverage is measured over delivered items, and security dispositions are counted separately, as aggregates. |
| IN2 Capture | change notification, delta page | metadata of each new or changed item, read once | Graph change notifications and delta | wake-up, delta per folder and page, cursor, resynchronization | cursor stays; alarm |
| IN3 Identity | metadata, MIME headers | one work item, many deliveries | – | message identity, fingerprint, forward linking | collision → review list |
| IN4 Reference | new part, subject, thread | references with location and evidence level | CargoWise matching if EM01 shows it | recognizers, normalization, read model match | no or several matches → review list |
| IN5 Intent | parsed parts, headers | one of 20 classes | – | rules as data | `unclear` |
| IN6 Owner and follow-up | work item | owner, state, deadline | CargoWise task (target), Microsoft List (pilot) | assignment, deadlines in branch calendar, status from facts | escalation |
| IN7 Draft | status inquiry with a resolved job | a draft a person sends | Outlook or CargoWise templates | draft from read model, correlation token | no draft; review list |
| IN8 Filing | work item with a resolved job | proposal: message → job and → template folder | CargoWise filing if shown | proposal, later move behind a switch | proposal only |
| IN9 Learning | journal | who writes why; inquiries after notices; review decisions as labels | – | report by organization code | – |

### 2A.3 Capture (IN2)

- **Webhook** (ADR-003):
  - Validation answers 200 with the decoded token as plain text within 10 seconds; a notification gets 202 within 3 seconds, and only after its wake-up is queued (F26).
  - A notification checks `clientState` in constant time, drops one wake-up per mailbox into Service Bus and answers 202. If the drop fails, the notification is not acknowledged.
  - SQL is never on this path: a paused serverless database needs about a minute to resume (F25).
  - The webhook function keeps one always-ready instance, because Flex Consumption scales to zero and a cold host can miss the deadline (EM07 G-M07, F45). The cost is part of the pilot estimate.
  - `includeResourceData` stays off.
- **Subscriptions:**
  - created only from the allowlist; a live subscription outside the allowlist is an alarm
  - lifetime at most 10,080 minutes; time to expiry is a metric; a failed renewal is an alarm (F11)
  - each subscription is created with a lifecycle notification URL: `reauthorizationRequired` renews it, `subscriptionRemoved` recreates it from the allowlist, and `missed` starts a delta run (F11)
- **Delta:**
  - runs per folder and per page
  - the timer that runs delta without a wake-up sends its wake-up through the same mailbox session, so the timer and the webhook never process one mailbox in parallel (EM08-51)
  - the delta page is the unit of work; the cursor advances only after every item of the page is journaled or dead-lettered with a reason
  - a page that crashes twice is dead-lettered with its reason, and the cursor moves past it (EM07 G-M07)
  - a rejected delta token (`syncStateNotFound`, 410) starts a named full resynchronization with deduplication (F13)
  - any other unknown error is an alarm, and the cursor stays where it is
- **Immutable IDs:**
  - every Outlook item request and every subscription carries `Prefer: IdType="ImmutableId"`; the client refuses such a call without it (ADR-005)
  - IDs are compared case-sensitively (EM08-12)
  - the header concerns Outlook items only, not List or SharePoint IDs (EM08-73)
  - immutable IDs stay stable across moves within one mailbox, not across mailboxes (F12), and change when an item moves to the archive (EM05-03d); identity never rests on them alone
- **Mailbox registry:**
  - by stable business code
  - a missing mailbox, or a sudden flood of new IDs, means alarm and reconciliation, not success
  - a mailbox without a successful delta run within its window is an alarm, never a zero
- **Built in C2:** delta per folder and page, the cursor, the append-only journal, the named resynchronization and dead letters, against a Graph fake, with a GET-only read adapter on `httpx` that sends `Prefer: IdType="ImmutableId"` on every call and never follows a link off Graph's host. The webhook, the subscriptions and the lifecycle notifications come with the app functions in C5.

### 2A.4 Identity (IN3)

- **Message identity:**
  - the Internet-Message-ID, normalized (angle brackets, case of the domain part, whitespace); no NFKC
  - stored twice: as a hash for joins, and normalized in a protected column so a person can find an archived copy through Purview or Outlook (EM07 G-B06)
  - the protected column never reaches telemetry, logs or reports (R3)
- **Fallback fingerprint:**
  - if the Message-ID is missing: a fingerprint over normalized sender, recipients, date, subject, body bytes and attachment hashes (ADR-014)
  - Message-IDs support threading and identity, but they are not a security guarantee for received mail (EM08-68)
- **Collisions:**
  - the same Message-ID with a different fingerprint gives two rows linked by one collision ID, both on the review list (EM07 G-N03)
  - the hash alone has no unique index, so a true collision never loses a delivery and a bug never merges two messages quietly
- **Deliveries:** the same message in five mailboxes is one work item with five deliveries. Effects target deliveries; decisions belong to the work item.
- **Forwards:**
  - the forwarded body is the text after the forward separator and its header block
  - linked to the original only if the hash of the normalized forwarded text and the attachment hashes match a known delivery, and the forwarded text is longer than the configured minimum (`forward_min_quote_chars`)
  - every attachment is hashed on receipt, in memory and within the cap, because a later forward can link only to an original whose hashes are known (ADR-014, U13)
  - otherwise the forward goes to the review list as `unsplittable`; the closed list has no reason of its own for it (U11, Appendix E.3)
  - a forward never gets its own draft
  - the release gate checks the linked work item itself (`Outcome.forward_of`), in plain text and in HTML (EM12 G-F06, EM13 G-F17)

### 2A.5 Parsing

- **Parsing:** MIME with Python's `email` package and an explicit `policy.default`. HTML to text through own handlers on the standard library's `html.parser`, which fetches nothing (EM08-62). A test asserts that a message with an external image opens zero connections. A parser defect is a review signal, not an error to swallow.
- **HTML as a reader sees it** (EM12 G-F01, G-F05; EM13 G-F12, G-F13):
  - a line break in the text stays a line, and block elements (`p`, `div`, `br`, `li`, `tr`, `table`, headings, `hr`) end one, so a reply header inside a paragraph is found
  - `blockquote` becomes `>` lines, so the quote separation sees it; scripts, styles, templates and the head are dropped
  - elements a reader does not see are kept apart: the attributes `hidden` and `aria-hidden="true"`, and inline styles with `display: none`, `visibility: hidden` or `collapse`, `mso-hide: all`, a zero opacity, font size, maximum height or maximum width, or a zero height or width with the overflow hidden or clipped
  - CSS is read as a browser reads it, with comments removed and escapes decoded, so `d\isplay` is `display`
  - hidden text, and the text of `alt`, `title` and `aria-label`, is never read for references; it is scanned for high risk (section 2A.9)
  - a stylesheet that can hide content by selector is not evaluated, so such a body never links on its own. Selectors, white on white and text outside the visible area are not judged (U14)
- **A plain body and its HTML alternative** (EM12 G-F02, EM13 G-F08):
  - the plain part is the text V2 reads; when an HTML alternative exists, both are separated
  - their new parts must name the same references and give the same intent; otherwise the message is `unsplittable`, never linked and never drafted
  - an HTML alternative that only a mid-line marker made unsplittable is compared up to that marker, so a clean plain reply still links when its HTML part glues the quote onto the last line; an alternative that is unsplittable for any other reason is a mismatch
  - the high-risk scan reads both
- **Separating the new part from quote, signature and disclaimer**, in this order:
  1. **Structural markers per language, as data** (`quote-markers.yaml`).
     - Reply headers: «On … wrote:», «El … escribió:», «Le … a écrit :»
     - Forward and original-message separators
     - Outlook header blocks: a From line and at least two more header labels within the next four lines
     - EN, ES and FR are active; DE and PT are prepared and switched off. A marker, closing or disclaimer of a prepared language, or a separator of a kind no active profile knows, makes the message unsplittable.
     - A reply header wrapped over two or three lines is a reply header and cuts the quote, because clients wrap long attribution lines (EM13 G-F07). A header that a later line holds on its own is left to that line, so the line before it is never swallowed.
     - A structural marker that starts inside a line of the new part, in HTML or in plain text and also across a line break, makes the message unsplittable: what cannot be cut safely goes to a person (EM12 G-F01, EM13 G-F07).
     - Inside a line, a reply header counts only with a four-digit year or a clock time in it, as every client writes one, so prose such as «the shipper wrote:» stays prose (EM13 G-F08). Separators and a run of three header labels count anywhere.
  2. **Quote prefixes** such as `>`.
  3. **Provenance:**
     - any token that fits a reference grammar is compared with the earlier messages of the same thread, whatever its length; if it appears there, its location is `quoted`
     - a prose span counts as quoted from 64 characters up; that is longer than every reference grammar in this design: container 11, AWB 12, MODEL job number 10 (EM07 G-B04)
     - the 64 is confirmed only on the realism corpus, never on the holdout
     - an earlier message that exists only in the archive is out of Graph's reach (F1); a message that may quote it goes to the review list and never links automatically
  4. **Signature and disclaimer blocks:** after a closing line or a `--` separator, plus per-language disclaimer patterns. Numbers in a signature block are never references.
     - A closing still counts with punctuation or symbols after it, `Best regards.` or `Thanks!` (EM12 G-F03), and with a name on the same line, `Best regards, Nella Vesper (MODEL)` (EM13 G-F09).
     - A name is one to six tokens of letters, apostrophes, dots and hyphens, each capitalized or a particle such as `van` or `de`, at most 80 characters. `Thanks, I will send the BL tomorrow.` therefore stays new text.
     - The prepared German profile knows the ordinary sign-offs, from «Mit freundlichen Grüssen» to «Viele Grüsse», «Mit freundlichem Gruss», «Gruss» and «MfG», in both spellings of the sharp s. Each makes a message unsplittable while German is switched off (EM13 G-F10).
- **Subject prefixes:** removed repeatedly, from a table per language that includes `Re:`, `RE[2]:`, `Fwd:`, `FW:`, `AW:`, `WG:`, `RV:`, `TR:` and `R:`, tested with the same fixtures as the quote markers (EM07 G-N01).
- **Unsplittable messages** go to the review list with the reason `unsplittable`. The reason covers a marker inside a line, disagreeing alternatives, a hiding stylesheet, a prepared language and a forward without a known original. Whether some of them need a reason of their own is U15 (Appendix E.3).
- **Unicode profile** (ADR-010, ADR-014):
  - Python 3.13's normalization and category data is Unicode 15.1.0 (F49); the confusable table is TR39 for Unicode 18.0.0 (F27), pinned in the package by its SHA-256 (O5)
  - the design uses this mixed profile deliberately, records both versions and tests their seam: 53 targets of the table are still unassigned in Python's Unicode 15.1.0 and are dropped like every unassigned character, so a second pass changes nothing
  - recognition maps only characters outside ASCII through the table. ASCII stays as written, because the real table maps `0` to `O` and `1` to `l` and would fold every job number (C-02, U6)
  - a code point that Unicode 15.1.0 leaves unassigned counts as unusual and sends its reference to the review list

### 2A.6 Hard formats and caps

- **Formats** that go to the review list with a reason code; nothing is unpacked or executed:
  - TNEF, calendar invitations, S/MIME
  - encrypted or password-protected attachments
  - image-only scans, broken character sets
- **Attachments:**
  - V2.0 never interprets attachment contents
  - it reads name, size and declared type from metadata
  - it reads bytes only to compute a hash, under ADR-014: every attachment on receipt, because a missing Message-ID and a later forward both need the hashes; in memory, within the byte cap, never parsed and never stored (U13)
  - Graph's attachment metadata has no hash field (EM08-61)
- **Caps** (each a configuration value; exceeding one means review list plus alarm, never "malformed" and never noise):

| Cap | Default | Basis |
|---|---|---|
| bytes per message, counted on the stream, not as declared | 157,286,400 (150 MB) | a V2 processing budget at Exchange Online's configurable ceiling (F34, EM08-34) |
| MIME parts per message | 100 | stricter than Exchange Online's 250 parts, which also bound the number of attachments, and its 30 nested messages (F41); a valid message with more parts goes to the review list |
| messages per mailbox per minute; Graph calls per mailbox and per tenant | from the budget | Graph: 10,000 calls in 10 minutes and four concurrent calls per app and mailbox (F10); a tenant-wide budget sits on top (EM07 G-M07) |

No cap was set from the holdout corpus; its structure is sealed for design purposes.

### 2A.7 References (IN4)

- **Recognizers** (stage 1, deterministic):

| Reference | Rule |
|---|---|
| CargoWise job | format per W6; MODEL format `S9` plus eight digits |
| Container | ISO 6346; the edition is pinned, and the algorithm is tested against authority vectors (EM08-64, EM08-Q21) |
| AWB | three-digit prefix plus eight digits; the seven-digit serial mod 7 is the check digit (EM08-65) |
| HBL and MBL | no grammar until W6 documents one; compared without their label on both sides, so `HBL HOU-26-5401` and `HBL-HOU-26-5401` meet the same bill (EM11 G-E06); they only corroborate |
| Purchase order, invoice number | normalized; they only corroborate |

- **References without a grammar:** a PO, invoice number, HBL or MBL counts only when the read model knows the exact value or a label in the text names it. A label must end a word, so a short label never eats the start of a longer word (EM09 G-C04). Corroborating references match open jobs only; job numbers match every job, because a container is reused over time.
- **Normalization:** NFKC and removal of invisible characters (`Cf`), only before recognition, never on a Message-ID or a hash. Then the confusable check (section 2A.5). A reference that needed folding, contains an invisible character or a confusable, or uses an unassigned code point goes to the review list. Folding never repairs a reference into a match and never suggests a job (EM09 G-C06).
  - The second pass always runs in capital letters, so a job number written in lower case is found and flagged (EM09 G-C08).
  - Only the token that needed folding goes to the review list; a folded character elsewhere in the message does not block a clean token (U2).
- **A check digit is a filter, not a decision:**
  - a random eight-digit candidate passes the AWB check with probability 1/10
  - a check digit drawn from 0 to 6 passes with probability 1/7
  - these are mathematical bounds, not measured false-link rates (EM08-65)
- **Matching:** exact match against the read model.
  - A job number with one match resolves only to itself (EM11 G-E02). Every job number at level E2 needs exactly one match; a job number without a match stops the link (EM09 G-C01, U8).
  - A container, PO or bill without a match is stored and shown, but does not block: absence is not a contradiction (U8).
  - A token with several matches agrees with a named job only if its matches include that job, so a container on several open LCL house jobs does not block a clean job number. The work item lists every matched job in `matched_jobs`, and the contract checks that a linked job is among them (EM09 G-C01, EM11 G-E01).
  - No match, or several matches without a named job, goes to the review list (`no_match`, `several_matches`).

**Evidence levels**

| Level | Evidence | Role |
|---|---|---|
| E1 | Thread: `In-Reply-To` or `References` points to a message we sent, linked to job J | corroborates only; a reply in the same thread can be about another job |
| E2 | A token in the new part: outside quotes, signatures and disclaimers, absent from earlier messages of the thread; exact, checked, unfolded | a job number at this level is the only primary evidence |
| E3 | A token in the subject, after prefix removal | corroborates only; an old subject can still carry last week's job |
| – | Quote, attachment name or text, signature, disclaimer, sender domain | none for linking; the domain decides at most the team |

**Automatic link rule.** V2 links a message to a job automatically, and only then may a draft depend on it, when all of the following hold (EM07 G-B04):

1. A CargoWise job number at level E2 names exactly one job.
2. Every other resolved token, of any kind and at any level, names the same job. A job number and a container that point to different jobs give `ambiguous`. Quoted tokens count: a quoted token of another job sends the message to the review list, and the quoted job itself is never linked or suggested (U12, measured on the realism corpus in C6).
3. E1 is absent or agrees.
4. Trust passed, and the high-risk scan found nothing (section 2A.9).

E1 alone, E3 alone, a container alone, an AWB alone, a PO alone and any HBL or MBL never link and never draft. They corroborate.

**A suggestion is not a link.** Whatever goes to a person, for any review reason, is not linked automatically; a clean job is shown as a suggestion (`job_suggested`). A high-risk item may suggest a job only on the strict path, where a clean job number names it, to help the callback; never on the corroborating path (U5).

**Second profile, shadow only.** Customers rarely know Kinward Freight's job numbers; they write with container, PO or BL numbers. A second profile therefore runs only in `shadow` and is measured:

- a container, AWB or PO at level E2 names exactly one open job
- the sender's organization is a party of that job
- the other conditions above hold: trust passed, no high risk, and a thread that agrees; with failed trust there is no suggestion either (EM09 G-C05)

It is switched on only if its measured false-link bound meets the measurement charter. Until then, these mails go to the review list with a suggested job.

### 2A.8 Intent (IN5)

- **Classes:** the 20 classes of the corpus contract, from `status_inquiry` to `unclear`.
- **Rules as data (stage 2):**
  - versioned
  - a change needs a pull request, a second person and a regression run on the realism corpus in shadow
  - review-list decisions produce labels for IN9, never rules
- **Sender rules:** a rule "this sender is noise" is not allowed; the closed rule vocabulary cannot express it. Phrases match whole words only (EM09 G-C10).
- **Spam and phishing** come only from the security verdict at the door (IN1), never from a rule (EM09 G-C03). Such mail stays in the inbox and goes to the review list with the reason `security_verdict`, unless high risk outranks it. It never becomes noise, a wait or a link (O10).
- **Automation signals:** these mark automation, not irrelevance (EM08-66):
  - `List-*` headers (RFC 2369)
  - `Auto-Submitted` other than `no` (RFC 3834)
  - report content types only: `multipart/report`, `message/delivery-status` (RFC 3464) and `message/disposition-notification`; any other content type is no signal (EM09 G-C02)
  - read receipts
  - the bulk verdict

  They lead to the noise route only after the high-risk scan and the exception checks have passed. A delivery report about a failed recipient goes to the review list. An automated message can carry a needed document. None of these signals ever closes a wait.
- **No language model in the pilot** (ENT12, ADR-006). The classifier port exists; the build contains `classifier_none`. A later model, if ever, follows the guardrails in Engineering Standard v2, section 4.

### 2A.9 Trust and high risk

**High-risk scan, first and always** (EM07 G-M01)

- **Before anything can act:** one scanner, not switchable from the rule file, runs on every message before IN5 and IN7, independent of the class. A `status_inquiry` that also announces a new account is high risk.
- **What it reads** (EM12 G-F04, EM13 G-F11, G-F13):
  - the new part, the signature and the disclaimer, and the same three parts of an HTML alternative
  - hidden HTML and the text of `alt`, `title` and `aria-label`
  - every quoted line that no earlier message of the thread holds. A sender can type a quote marker of their own and put a bank change under it, so a quoted line the thread memory does not hold is read as the sender's text. What the thread already holds was scanned when it arrived, so a real quoted notice does not flag the reply. A real quote whose parent V2 never saw is scanned too; that sends a quoted bank notice to a person, which is the safe direction (O14).
  - phrases as whole words, on the folded text and on the text with confusable characters mapped, so a Cyrillic letter in «bank» does not hide it
- **Triggers:**
  - a change of bank details or payment route
  - an urgent release or approval
  - a change of delivery address or consignee
  - a `Reply-To` or sender domain that is not the organization on the job
  - a domain that resembles a known partner's domain
- **Consequence:** high-risk messages always go to the review list. They are never linked, categorized as noise or drafted automatically, and the draft builder has a deny-list for payment fields.
- **Closing a high-risk item:**
  - only with a logged callback to the verified number of the CargoWise organization (W20), never a number from the mail
  - if the organization has no verified number, only the desk lead closes it, with a logged alternative verification; it never closes automatically
  - the reason `no_verified_phone` marks that case, and also a high-risk item that names no job; the triggers stay in the item's risk reasons
- **Lookalike detection:**
  - compares the registrable domain only, never a subdomain of the same domain: `mail.partner.example` is the partner, not a lookalike
  - uses the TR39 skeleton of the label as written, case-folded, for labels of five characters and more, when the labels differ (U6)
  - uses edit distance and the standard permutation families (omission, insertion, replacement, transposition, repetition, hyphenation, embedding, top-level swap) only for labels of eight characters and more
  - ignores labels under five characters
  - these defaults are measured for false alarms on the realism corpus

**Trust**

- SPF, DKIM and DMARC are read from `Authentication-Results` only inside a boundary Kinward Freight's tenant controls. A matching `authserv-id` string alone is not proof (RFC 8601, EM08-67).
- Whether inbound copies of the header survive, and which header Exchange Online adds, is tested in the tenant (T28, EM08-Q15). Until then, trust uses the header selected by that test plus the Defender verdict.
- **As built** (EM12, section 4): V2 reads the topmost `Authentication-Results` with the tenant's own `authserv-id`. It removes RFC 5322 comments first, so a `dmarc=pass` inside a comment never counts, and takes the worst of several DMARC results in that header. `bestguesspass`, `none` and a missing result are not a pass. T28 decides which copy is topmost in the stored MIME, also for journal and connector mail.
- A failed or missing result means no link and no draft.
- A passed result is necessary, not sufficient: a compromised partner mailbox passes DMARC, so the content rules above always apply.

### 2A.10 Owner and follow-up (IN6)

- **Owner:**
  - the team from the mailbox
  - the person from the desk's client assignment in CargoWise (W21) or the desk rotation
  - replies in the same thread go to the same owner
  - a "they wait for us" state belongs to the work item, not to whoever opened Outlook
- **Deadlines:** per class and client tier, counted in the branch calendar: America/Chicago, Monday to Friday, 08:00 to 17:00. Defaults come from the default inbox (sections 2B.4 and 2B.8):
  - W1: one business day
  - W2: two business days
  - W4: four business days
  - A and B clients one step faster (ENT26)
  - reply targets: same business day (A, B), next business day (C), two business days (D, E)
  - a wait cannot open without its deadline (EM09 G-C09)
- **Holidays** are not in the calendar contract yet. Until Kinward Freight names Houston's holidays, a holiday counts as a business day, for deadlines and for the reminder of ENT28 (O12).
- **Deadline sweep:** over `due_at <= now`, in stages. No Durable Functions (ADR-003).

**One ordered fact function** (EM07 G-B05)

Facts are applied in one function, in this order. A never-close fact outranks every closing fact in the same message.

| Rank | Fact | Effect |
|---|---|---|
| 1 | out-of-office, delivery report, read receipt, draft, a reply that only quotes our request, a mail about another job, an automation signal (2A.8) | never closes; never leaves the current state |
| 2 | "not yet" | resets the deadline at the same tier, at most three times; the fourth "not yet" escalates |
| 3 | an attachment whose name or type matches the requested document | moves to `answer_to_review`, never to `done`; V2.0 does not interpret attachments |
| 4 | the read model clears exactly the requested document type, or a person confirms | closes the wait (`done`), also from `answer_to_review` when CargoWise shows exactly the requested document (U4) and from `waiting_on_them` when a person confirms (U3) |
| 5 | our first sent reply in the thread | moves "they wait for us" to `answered`: the `TW` category goes, the time to first answer is measured, and the item stays open |
| 6 | a person marks the request answered | closes `answered` (`done`) |
| 7 | a person marks a client wait answered by phone (ENT25) | closes `waiting_on_us` (`done`) with the closure `person_answered_by_phone`; the transition and the closure come only together (EM11 G-E05); never for high risk, which never waits on us |

**Escalation**

- The same closing facts apply from `escalated`. Escalation is not a sink.
- A milestone that does not name the requested document closes nothing.
- **A passed reply target is not a state** (U1): the item stays `waiting_on_us`; the `OD` category and the message to the desk lead after twice the deadline follow from `due_at`.

```mermaid
stateDiagram-v2
  [*] --> new
  new --> assigned
  assigned --> waiting_on_us: inbound request
  waiting_on_us --> answered: first sent reply (time to first answer)
  answered --> done: person marks answered
  waiting_on_us --> done: answered by phone (ENT25)
  assigned --> waiting_on_them: our request seen in sent items
  waiting_on_them --> answer_to_review: attachment of the requested type
  answer_to_review --> done: person confirms, or read model clears the requested document (U4)
  answer_to_review --> waiting_on_them: person rejects
  waiting_on_them --> done: read model clears the requested document, or person confirms (U3)
  waiting_on_them --> waiting_on_them: never-close fact, or not yet (max 3)
  waiting_on_them --> escalated: deadline passed, or fourth not yet
  escalated --> answer_to_review: attachment of the requested type
  escalated --> done: read model clears the requested document, or person confirms
  assigned --> review: ambiguous, high risk, security verdict, unsplittable, hard format, folded reference, quote or attachment only, stale read model, quote without validity
  assigned --> noise: automation signal after risk and exception checks
  review --> assigned: person decides
  review --> done: person closes (high risk after a logged callback)
  noise --> [*]
  done --> [*]
```

**SARA boundary (ENT21)**

- V2 opens a wait only on requests it can see in sent items.
- If SARA is enabled for Houston before its request IDs and status feed are confirmed (W13, EM05-Q05, EM08-Q10), V2 opens no wait on requests of the kinds SARA follows.

**Quotes** follow their own cycle (section 2B.5).

### 2A.11 Drafts (IN7)

- **When:** only after an automatic link under the rule in section 2A.7, and only for an item with no review reason. The draft is built from the read-model milestones, in the inquiry's language, with a portal hint. A person sends it; nothing is sent automatically in the pilot (R10).
- **Fixed texts only:** a draft comes from the read model and fixed texts. Nothing from a body, a signature, a subject or an attachment name reaches a draft, a key, a review reason, a rule or an effect; a canary test proves it (release gate, R10).
- **Correlation token** (EM05-03, EM08-69):
  - a named extended property, one fixed namespace and name; the action key's label is the value
  - the token must be written in the call that creates the draft
  - if the chosen create-reply route cannot carry it, a lost response means `outcome_unknown`, no second draft, and a person decides (EM08-Q14)
  - recovery searches the whole mailbox, follows every page and allows for delayed visibility
- **Sent evidence:** the sent copy is found through the immutable draft ID, with possible delay (F19). Whether the property survives every client and send route is EM05-Q03. Drafts start in `limited` stage L2 only after that test passes.
- **Never a draft** for:
  - high risk or failed trust
  - `Auto-Submitted` other than `no`, delivery reports, read receipts
  - `Precedence: bulk`, `list` or `junk`; `List-*` headers
  - forwards

  On top of that, a rate limit per sender and a global stop.

### 2A.12 Filing (IN8)

- **Proposals:**
  - message → job, as the record (eDocs, once ENT2 allows)
  - message → folder of the chosen default inbox, as the working view (section 2B)
- **Moves:** only in `limited` stage L3, after a clean shadow run (ADR-007).
  - Before a move, `parentFolderId` is read; V2 moves only if the item is not already in the destination.
  - Reversal is its own effect with its own key. It reads `parentFolderId` first and refuses, without a write, if the message is no longer where this effect put it (EM07 G-M07).
  - A Graph move copies to the destination and removes the source while keeping the logical message (EM08-71).
- **eDocs:** stays a `SIMULATION` with writes off (ENT2, EM08-58). The public evidence shows eDocs as a feature, not the list, attach, hash, token and reversal interface this design would need (EM08-Q13).

### 2A.13 Learning (IN9) and sender programs

- **Report by CargoWise organization code and class,** with the same minimum cell and group sizes as the scorecard (EM07 G-M06):
  - who writes, and why
  - which inquiries came after a proactive notice
  - which review decisions were taken
- **Sender programs:** the largest senders are offered what saves them the mail:
  - proactive notices, portal access
  - EDI or eAdaptor Next instead of PDF by mail
  - the Invoice Processing Portal
  - a team address instead of personal addresses
- **No feedback to rules:** review decisions become labels that a person may turn into a rule change through the normal review, never automatically.

### 2A.14 The review list

- **Every item:**
  - a reason code from a closed list (`workitem.v1`):
    - high risk: `high_risk_bank_change`, `high_risk_payment_route`, `high_risk_urgent_release`, `high_risk_address_change`, `high_risk_consignee_change`, `reply_to_mismatch`, `sender_domain_mismatch`, `lookalike_domain`, `no_verified_phone`
    - references: `folded_reference`, `unassigned_code_point`, `quote_only_reference`, `attachment_only_reference`, `corroborating_reference_only`, `party_profile_suggestion`, `archived_thread_reference`, `thread_job_conflict`, `no_match`, `several_matches`
    - the message itself: `trust_failed`, `hard_format`, `cap_exceeded`, `parser_defect`, `unsplittable`, `identity_collision`, `delivery_failure_report`
    - the system: `stale_readmodel`
    - the door: `security_verdict`, for spam and phishing from the verdict at the door (O10); high risk outranks it
    - quotes: `quote_validity_missing` (ENT27)
  - an owner, a deadline and an age
  - a suggested job, where the second linking profile or a clean job number found one (section 2A.7); a suggestion is never a link
- **Projection:** the list is shown in the Microsoft List (ENT11). SQL holds the state. The List stores a reference to the verified phone number, never the digits (EM07 G-M06).
- **Fail-open:** when the oldest open item passes its deadline, `limited` stops categorizing and moving new mail in that mailbox and alarms. Capture continues (M25).

### 2A.15 Error costs and targets

| Error | Target before `limited` | Measured by |
|---|---|---|
| false noise: a business mail treated as noise | 0 on the realism and holdout corpora | confusion matrix, upper bound by the rule of three |
| false job link: an automatic link to the wrong job | 0 | same |
| false close: a wait closed by the wrong fact | 0, release gate | tests of the ordered fact function, corpus cases |
| high-risk mail not with a person | 0, release gate | corpus cases, tests |
| duplicate effect: the same action twice at the target | 0, release gate | two-process tests per adapter, journal (section 3.4) |
| privacy: a body or address in a log, telemetry or store | 0, build gate | output scans, schema test |
| missed link, unnecessary review | reported; Kinward Freight sets a target for review-list length and age in the pilot | corpora, pilot; the holdout puts no cost on these, so over-caution is measured on its cases that do not expect review |

**Rule of three:** zero errors in n independent cases bound the true rate, with 95% confidence, at 1 − 0.05^(1/n), about 3/n. With about 100 automatic cases, that is about 3%. The bound is always reported beside the zero, with n and the sampling assumptions. It is a sampling bound, not proof about a tuned synthetic corpus or the live tenant (EM08-90, F53).

---

## 2B. The default inbox per role (ENT24)

The clerk's desk picks a default from a short list, and one apply builds it. The example is John Doe (MODEL), ocean import clerk in HOU-01, with the MODEL template `ocean-import-clerk` version 3 (Blueprint v4 with ENT28). In the pilot, templates apply only to registered shared mailboxes; personal mailboxes come later (EM07 G-M03).

### 2B.1 What it is

A template per role, stored as versioned data (`template.v1`, Appendix D).

**Folders** say whose mail it is and what it is about:

- **Areas** with codes 10 to 99.
- **One folder per client** (EM07 G-B03):
  - There is no collective folder, whatever the number of clients; Exchange Online allows 10,000 subfolders under one folder (F40).
  - The name is the client tier (A to E, section 2B.8) with the client's place in that tier, the CargoWise code and the sanitized name, for example `A1 CUS-KEL Kelmora Vessels`, at most 64 characters.
  - The folder's identity is not its name but its action key, stored in a single-value extended property on the folder (F39).
  - The tier is only a display prefix. A tier change renames the folder through the rename map and moves no mail.
- **Four subfolders per client,** each with a fixed purpose: `1 PO` (`po`), `2 Shipments` (`shipments`), `3 POD` (`pod`), `4 Billing` (`billing`). A subfolder's key names its purpose, never its position, so a rename keeps the key and a new meaning needs a new purpose (EM11 G-E03).
- **Quotes** as their own area `20 Quotes`: `21 Open`, `22 Accepted`, `23 Rejected`, `24 Expired`, keyed by the purposes `open`, `accepted`, `rejected` and `expired`.
- **A personal area `99 Personal`:** unmanaged, never a routing target, never touched by the system; no key reaches it (U10).

**Categories** say who waits until when: `W1`, `W2`, `W4` waiting, `TW` client waiting, `OD` overdue, `HR` high risk.

- A message carries at most one waiting category.
- Time never moves a mail.
- Category colors use Graph's preset values only.
- A new template version may not rename a category, because Graph cannot rename one; the template check refuses such an upgrade (EM11 G-E03).

**The rest of the template:**

- a routing map from class to folder, used by IN8 proposals; high risk and `unclear` never move
- waiting tiers, the quote cycle and the archive rule (sections 2B.4 to 2B.6)
- the client tier block: measure, window, thresholds, review cycle and overrides (section 2B.8)

### 2B.2 Selection and provisioning

```mermaid
sequenceDiagram
  participant L as Desk lead
  participant P as template_provisioner (just-in-time)
  participant R as Read model (desk client list, W21)
  participant G as Graph (registered shared mailbox)
  L->>P: apply ocean-import-clerk v3 to OCEAN-IMPORT-HOU01
  P->>P: reject if the mailbox is unregistered or already bound to a template
  P->>R: clients of the desk
  P->>G: read folders by extended property, read master categories
  P-->>L: dry run: what would be created or renamed
  L->>P: confirm
  P->>G: create missing folders (property in the creating call) and categories
  P-->>L: report; weekly drift check afterwards
```

- **Identity:** each folder and category has an action key (`folder.ensure`, `category.ensure`).
  - **Folders** carry the key in the extended property, written in the creating call. Reconcile reads that property, not the name, so a rename by a person never creates a second folder.
  - **Master categories** have unique names that cannot change after creation; only the color can change (F38). Reconcile by name is therefore decisive, but stays in `shadow` until T25 confirms it in the tenant.
  - **Keys without the template version** (C-01): a key names the template, the client and the purpose, not the version, so a new version re-keys nothing and creates no folder twice; the version stays in the rule of the action.
- **One binding:** one template per mailbox, and a shared mailbox gets the desk's client list, never one clerk's.
- **Names:**
  - built from the organization code plus a sanitized display name
  - an allowlist of characters and a length cap
  - a name that collides with an area name, such as `99 Personal` or `21 Open`, is rejected
- **Permissions:** the provisioning identity is just-in-time, not a standing worker. It holds `Mail.ReadWrite` for folders and `MailboxSettings.ReadWrite` for master categories (F38, F39), scoped through RBAC for Applications to the registered template mailboxes. The report-mode path contains no folder-create call (static test).
- **Never deletes:**
  - renames follow the mapping table
  - empty folders are reported, not removed
  - rollback of provisioning is a drift line, never a delete (EM07 G-N03)
- **Drift:** reported weekly to the desk lead with a deadline. It is never repaired by the system.
- **Not by Graph:** archive and retention policy are set by IT with Exchange Online PowerShell (section 4.2).

### 2B.3 Pilot stages

- **Weeks 0 to 2:**
  - the template exists as data
  - IN8 computes in shadow where each mail would go
  - the scorecard reports the share of correct targets against a sample
- **From week 3:** categories only (L1).
- **Folders and moves:** created and performed only in L3, after a clean shadow run.

### 2B.4 Waiting tiers

| Code | Deadline | When |
|---|---|---|
| W1 | 1 business day | documents for an arrival within three business days, customs hold, delivery window |
| W2 | 2 business days | standard requests to clients, carriers, agents |
| W4 | 4 business days | no date pressure |

- A and B clients move one tier faster; C, D and E keep their tier (ENT26).
- "They wait for us" targets: A and B the same business day, C the next business day, D and E within two business days.
- «Not yet» resets a wait at most three times; the fourth escalates (section 2A.10).
- **Overdue:** the `OD` category replaces the waiting category (a remove and a set, ADR-013). A scorecard line follows, and after twice the deadline the desk lead is told.
- **Flags:** in personal mailboxes later, a follow-up flag shows the due date. Graph needs a start date with every due date (F42). SQL stays authoritative.

### 2B.5 Quote cycle (M29, EM07 G-M02, ENT27, ENT28)

| Day | What happens |
|---|---|
| 0 | quote sent, in `21 Open`; valid to the date on the quote (ENT27). There is no default: a quote without a readable date goes to the review list with `quote_validity_missing`, and V2 never assumes a date |
| 7, 21, 28 | reminders to the owner, never to the customer, and only on days before the validity end; each day has its own action key, `quote:{no}\|reminder:{day}` |
| two business days before the validity date | one more reminder to the owner (ENT28), counted in the branch calendar. If it falls on a reminder day, only one reminder goes; if it does not lie after the sending day, it is dropped. Its key is `quote:{no}\|reminder:end:{validity date}`: a repeated run is the same key, a corrected date a new fact |
| the validity end | no decision: move to `24 Expired`, reversible |

- **Accepted** in the pilot only when a person marks it or the CargoWise quote status shows it (W22). A mail that says "approved" or mentions the quote number stays open until a person decides. An out-of-office reply or a read receipt accepts nothing.
- **Rejected** with a reason code: `PRICE`, `TRANSIT`, `SERVICE`, `COMPETITOR`, `CANCELLED`, `OTHER`.
- **Expired is not rejected.** It counts as lost, but separately, so the win rate and the reasons stay true.
- **Legal hold** is an explicit flag on quotes in the filing matrix (section 4.1).
- **Governance:** the desk lead sets the reminder days per desk (1 to 364) and the business days before the end; every change is a new template version. The validity itself comes only from the quote.
- **Readable dates:** W22 blocks the cycle. Until CargoWise quotes can be read with their status and validity date, every quote goes to the review list. Which local time defines the expiry is EM10-Q15.
- **Built in C2:** the dates, the reminders and the expiry as `quote.remind` and move proposals in `shadow`; a decision only by a person or the CargoWise status.

### 2B.6 Archive rule (M30, ADR-012)

- **Every template mailbox gets the Exchange Online archive.** Moves to the archive come only from Exchange retention tags, a default policy tag or personal tags; Purview retention policies govern retention and deletion, not moves (F43, EM08-47).
- **While eDocs writes are off, no tag shorter than 730 days** goes on a pilot mailbox. The mailbox copy is the only copy of the record, and Graph cannot read the archive (F1, EM07 G-B06). The contract rejects a pilot configuration that breaks this.
- **Twelve months later, as a migration.** Once eDocs holds the record, a 365-day tag can follow. It comes in a new MRM policy assigned per approved mailbox (EM08-48), as a counted migration: the number of items it will move is shown before it is applied.
- **Exceptions** for a custom folder work only through personal tags on that folder. A shorter default tag overrides them (F43).
- **No new PST files** (section 4.3).
- **Capacity** is license-dependent: 1.5 TB, or 3 TB for specified licenses since October 2026 (F44). Auto-expanding archiving cannot be switched off once it is on (EM08-54). Capacity and ingestion stay monitored (EM08-53).
- **Search:** clerks search their archive in Outlook; compliance searches go through Purview eDiscovery (EM08-78).
- **Retention length** is set by Kinward Freight's compliance per record class, legal entity and trigger. The age at which mail moves to the archive is independent of how long it is kept (section 4.1).

### 2B.7 Catalog

- **One code system for all roles:** ocean import, air export, customer service, trucking dispatch, desk lead. Areas 10 to 99 are the same everywhere; only the subfolders change.
- **New roles** are new templates, owned by their desk lead and reviewed quarterly.

### 2B.8 Client tiers A to E (ENT26)

- **Five tiers,** A to E. The tier is the display prefix of a client folder, such as `A1 CUS-KEL Kelmora Vessels`, and it sets the reply targets and the waiting shift (sections 2A.10, 2B.4).
- **Basis:** the volume of the desk's clients over the last twelve months, from CargoWise. The MODEL measure is the number of jobs; whether Kinward Freight prefers TEU or gross profit is part of W21 (EM10-Q10).
- **Pareto analysis:** the clients are ordered by volume. For each client, the share of the total volume held by all larger clients decides the tier:

| Tier | Share held by all larger clients | Reading |
|---|---|---|
| A | under 50% | the clients that together bring the first half of the volume |
| B | 50% to under 80% | up to 80% of the volume |
| C | 80% to under 95% | up to 95% |
| D | 95% to under 99% | up to 99% |
| E | 99% and more, and every client without volume | the rest |

- **Why these thresholds:** the classic ABC analysis cuts at 80% and 95%; five tiers split its A at 50% and its C at 99%. The thresholds are data in the template (`client_tier.thresholds`); each change is a new template version.
- **Properties the tests check:** the largest client is always A; equal volume gives the same tier, and more volume never a worse one; A holds at least 50% of the volume, A to B at least 80%, A to C at least 95%, A to D at least 99%, and all E clients together at most 1%; the order of the input changes nothing; a desk with no volume has only E clients until the desk lead sets tiers.
- **Cycle:** V2 recomputes the tiers once a quarter. The desk lead reviews the changes and may override any tier with a reason; an override holds until the desk lead lifts it and reappears at every quarterly review. A new tier renames the folder through the rename map; no mail moves.
- **Open:** ties, zero volume, override authority, and the floor when a case already sits in the fastest waiting tier (EM10-Q10).

---

## 3. Connecting CargoWise and Microsoft 365

### 3.1 Three variants

| Variant | How V2 learns CargoWise facts | Strengths | Weaknesses | Decision |
|---|---|---|---|---|
| A · Supported export with control file | a scheduled CargoWise export (jobs, references, milestones, missing documents, organizations) lands in a protected location with a control file: row counts, hash, export time | works without a new interface; the CargoVault principle; easy to audit | latency equals the export cadence; the export definition needs the CargoWise administrator (W2, W2a) | **pilot** |
| B · eAdaptor Next, read-only | asynchronous messaging: the flyer names HTTP and XML inbound and REST outbound, with OAuth 2.0 (F2, F3) | fresher facts, events | whether it offers job queries, and access, identity and profile for Kinward Freight, are `OPEN` (W2, W10, EM08-Q11) | later; until then a contract stub marked `SIMULATION` |
| C · EDI or middleware | a second integration product | – | a second product to run, for a pilot that needs reading only | rejected for the pilot |

Service Bus is a broker inside V2, not a second integration product.

### 3.2 The read model

- **Contract `readmodel.v1`:**
  - jobs with mode, status, HBL and MBL, containers, AWBs, purchase orders, supplier invoice references
  - organizations with role, domain and a verified phone reference
  - branch calendar, milestones, missing documents
  - our outbound requests (`REQ-*`) and proactive notices (`NOTICE-*`)
  - export time

  Its fields are a PROPOSAL until the CargoWise administrator delivers an export definition and a sample for the instance (EM08-57, EM08-Q11).
- **Loading:**
  - the loader checks that the control file's row counts and hash match the delivered export before anything changes; the schema checks only the shape (EM08-103)
  - on a mismatch, the whole export is rejected, the previous snapshot stays in force, and an alarm goes out; a partial load is never applied
  - job and organization objects are closed: an unknown property such as a body is rejected
  - production loads reject the fixture-only fields
- **Freshness:**
  - every work item records the snapshot it was decided against
  - the scorecard states the snapshot age
  - when the snapshot is older than the configured limit, matching continues but new automatic links stop; affected items go to the review list with `stale_readmodel`, and an alarm goes out
- **Times** (U16, Gandolfi Insight, November 29, 2026): every time in the export carries its offset. A time written with `-00:00`, which RFC 3339 reads as «offset unknown», is read as the wall time in the branch zone of its record, for HOU-01 the calendar's `America/Chicago`. Without such an environment it is refused (`time.unknown_offset`), never guessed as UTC. In a daylight-saving overlap it is the earlier instant, in a gap the offset before the gap. The contract layer checks only the format, because `-00:00` is valid RFC 3339; the pydantic mirror takes the zone from its caller. Whether CargoWise writes branch time when it writes no offset is asked in Appendix E.
- **Mirror:** the pydantic model of `readmodel.v1` that ADR-015 placed in C2 comes with the read-model loader in C3. Until then the schema and the read-model index check every snapshot (O11).

### 3.3 The action key (ADR-002)

| Field | Content | Example (MODEL) |
|---|---|---|
| `effect` | kind of effect | `category.set`, `category.remove`, `category.ensure`, `folder.ensure`, `folder.rename`, `folder.move`, `folder.move.reverse`, `draft.create`, `list.create`, `list.revise`, `quote.remind`, `scorecard.publish`, `scorecard.mail.draft`, `scorecard.mail.send`, `escalate`, `edocs.attach`, `teams.post` (shadow only) |
| `business_id` | namespaced business ID with the identity of the fact | `workitem:7f3c…\|wait:2\|cat:W1`, `job:S900000010\|eta:2026-11-20T14:00`, `quote:Q-0042\|reminder:21`, `quote:Q-0042\|reminder:end:2026-12-18`, `template:ocean-import-clerk\|client:CUS-KEL\|purpose:po`, `workitem:7f3c…\|post:1` |
| `target_instance` | the concrete target | mailbox business code, list ID, job, SharePoint path with week |
| `window_id` | canonical window from one function | `2026-W49@America/Chicago`, or `none` |

- **Not in the key:**
  - rule version, payload or template hash
  - person, attempt, runner, lease generation
  - Graph ID, confidence, subject, body
  - the template version: a new version re-keys nothing (C-01)
- **Storage** (EM08-75):
  - the canonical tuple is UTF-8 and length-prefixed, so `ab|c` cannot swap with `a|bc`
  - one code path builds it
  - Azure SQL limits a key to 900 bytes (F48), so the primary key is the SHA-256 of the tuple
  - the tuple itself is stored beside it, and every insert compares it; a different tuple with the same hash is an incident, never a merge
  - every field is in NFC before encoding, so one fact in two Unicode forms is one key (EM09 G-C11); a corrupt stored tuple is the domain error `key.encoding`, never a crash (EM09 G-C12)
  - after its namespace, a business ID is printable ASCII without spaces, `[!-~]{1,256}`; every effect has its own pattern, and only scorecard effects carry a window (U7, C-04)
  - every key builder matches whole values and ASCII digits only; a value with a final line break or a Unicode digit is refused (C-04, EM13 G-F15)
- **Label:** a UUIDv5 (RFC 9562) over the lowercase hex of the tuple, in one fixed namespace, is the short label used in Lists and in the draft property. A domain validator checks that the label, the namespace and the tuple agree (EM08-97).
- **Categories, Lists and reminders** (ADR-013, EM07 G-B02, G-M02):
  - a category's business ID names the work item, the wait cycle and the category code
  - W1 to OD is a `category.remove` of W1 plus a `category.set` of OD
  - a List item is created once per work item (`list.create`); later changes are numbered revisions (`list.revise`), written only if the item is unchanged since the last read
  - each quote reminder day has its own key
- **Window function:**
  - one function, the ISO week (01 to 53) or day in the branch zone (`America/Chicago` for HOU-01), closed-open
  - canonical zones only: an alias such as `US/Central` is refused, not resolved, and the list of zones is data checked against `tzdata.zi` (EM09 G-C07)
  - property tests across November 1, 2026 (end of daylight saving time), March 14, 2027 (start) and the year boundary

### 3.4 At most once

**What this section claims.** At most once is a property V2 must show in tests, per adapter. None of it is built yet; the outbox, the dispatcher and reconcile per target are C3. C2 writes every effect as a complete `action.v1` row in `shadow`. It is not a platform guarantee: the external APIs offer no transaction with V2's database and no universally decisive negative read (EM08-74).

**Rules**, where K is the action key:

1. The only way to affect the outside world is a row in `action` with K.
2. The decision and the row with status `intended` commit in the same SQL transaction. A second insert of K fails; the loser stops or reconciles and never invents a new K.
3. A dispatcher moves the row from `intended` to `calling` with a conditional update that records its lease generation. At most one dispatcher wins.
4. The winner makes at most one mutating call. There is no automatic POST retry.
5. On success, the target's native ID is stored and the row becomes `published`.
6. **On a timeout, a 5xx error or an abort, the same generation** waits for the target's visibility window and reads the target:
   - Present: `published`.
   - Decisively absent, and the generation still holds its lease: one more call, once.
   - Anything else: `outcome_unknown`, an alarm, no further call; a person decides.
7. **A successor**, whose predecessor's lease expired while the row was `calling`, never repeats a call that is not safe to repeat. It reads the target and sets `published` only on a decisive positive read; anything else becomes `outcome_unknown`. It may call again only where a second identical call is safe by nature: setting or removing one category on a message, and writing the scorecard file at its own week's path (EM07 G-B01).
8. Targets whose outcome cannot be read decisively stay in `shadow`.

**Fencing:**

- a lease carries a monotonic generation
- a late predecessor may not start a new call
- its `published` is accepted only if the row is still unpublished and the target read agrees

**Reconcile before retry, per target:**

| Target | Second call safe? | Reconcile | Pilot stance |
|---|---|---|---|
| category on a message | yes, as a state | read the categories; write only V2's own share and keep every other label (EM08-72) | `limited` L1 |
| master category (`category.ensure`) | no | names are unique and fixed after creation (F38); read the list by name | `shadow` until T25 |
| folder (`folder.ensure`, `folder.rename`) | no | read child folders by the extended property that holds K (F39); never by name | `shadow` until the property write test passes; L3 |
| move | no | read `parentFolderId`; move only if not yet at the destination | L3 |
| draft | no | token written in the creating call; search the whole mailbox; the sent copy via the immutable draft ID (F19) | L2 after EM05-Q03 and EM08-Q14 |
| List item | create no; revision yes, if unchanged | query by `ActionKey` (F18); no Graph duplicate code is documented (EM08-49) | after EM05-Q02 |
| scorecard file | yes, at its own week's path | read the file at that path and compare its digest | in force |
| scorecard mail | draft no; send no | two rows. The draft carries the token. Sending a draft returns 202 with no body (F47), so a sent copy is evidence of submission, not delivery. An unclear send is never repeated | send only after the lost-response test on the service mailbox (P1); until then a person sends the draft |
| Teams post | no | marker in text, complete enumeration; inconclusive by design (F17) | `shadow` |
| eDocs attach | no | list documents on the job, match hash and token; a failed list is not a miss | `SIMULATION` (ENT2) |

More than one match in any reconcile is an incident, never a repair.

**Tests that prove these rules** (EM07 G-B01):

- two operating-system processes against one database, with a fake that applies the effect and then drops the response: the successor issues zero mutating calls, and the target holds one effect
- publishing week 50, then reconciling week 49, leaves week 50 unchanged
- renaming a folder between create and reconcile creates no second folder

### 3.5 The main flow

```mermaid
sequenceDiagram
  participant G as Graph
  participant W as webhook
  participant T as delta_timer
  participant Q as Service Bus (session = mailbox)
  participant D as delta_page_worker
  participant S as Azure SQL
  participant O as outbox_sweeper
  G->>W: change notification
  W->>Q: wake-up(mailbox), then 202 within 3 s
  T->>Q: wake-up(mailbox) when no notification came
  Q->>D: session message (one consumer per mailbox)
  D->>S: acquire lease (generation g)
  D->>G: GET delta page (ImmutableId)
  loop each item
    D->>S: one transaction: work item, delivery, decision, action rows (intended)
  end
  D->>S: advance cursor (only after every item is journaled or dead-lettered)
  O->>S: claim action (intended to calling, fence g)
  O->>G: one call
  alt success
    O->>S: published, target ID
  else timeout, 5xx or abort
    O->>O: wait for the target's visibility window
    O->>G: reconcile read (same generation)
    O->>S: published, or one more call if decisively absent, or outcome_unknown
  end
  Note over O,S: a successor after lease expiry only reads, except for targets safe to call twice
```

### 3.6 Order, load and failure

- **Order:**
  - one session consumer per mailbox; the timer's wake-ups go through the same session
  - a session lock is exclusive and expires unless renewed; it is not a fence for Graph or SQL (F46, EM08-51), so SQL leases and fencing stay
  - events about CargoWise facts are applied by `occurred_at`; a late event never overwrites a newer fact; corrections cite what they correct
- **Clocks**, as one inequality checked at startup (EM07 G-M07):
  - processing one page takes less than the session lock renewal interval
  - the renewal interval is shorter than the lock duration
  - the reconcile visibility wait is shorter than the SQL lease
  - the function timeout is longer than one page
- **Load:**
  - `Retry-After` is honored on 429, with backoff and jitter
  - budgets apply per mailbox and per tenant, with a circuit breaker per target
  - Graph allows 10,000 calls in ten minutes and four concurrent calls per app and mailbox (F10). These are request budgets, not message throughput: they count every V2 identity's calls, and the documented upload limit too (EM08-10)
- **Partial failure:** a page aborted midway is retried from its cursor, and already journaled items deduplicate by identity. A page that crashes twice becomes a dead letter with a reason.
- **Backlog:** backlog age is a metric. Above the threshold, the scorecard is replaced by an alarm (Engineering Standard v2, 1.11).
- **Dead letters:** a dead letter carries a reason. Replay needs a dry run and an approval by a second role.
- **Service Bus:** duplicate detection is on but auxiliary. Its window is 10 minutes by default and 7 days at most (F24). The action key decides.
- **SQL resume:** a serverless pause typically costs about a minute, which is not a guarantee, and the first access can fail with error 40613 (F25). Workers retry the connection, not the effect. The webhook never touches SQL. The alternative is the smallest provisioned tier; the pilot decides on cost at P1.

### 3.7 Two contracts (ADR-008)

- **`event.v1`** is for CargoWise facts only:
  - aligned with Annex D's event contract, marked PROPOSAL
  - deduplication on `event_id`, order by `occurred_at`
  - default payload without parties, amounts or free text
- **`workitem.v1`** is for mail. It never leaves the tenant.
- A mail is never mapped onto a step event.
- The schema checks structure only. Deduplication, ordering, correction semantics and the absence of addresses in free fields such as `evidence_ref` are enforced in the loader and the domain layer (EM08-102).

---

## 4. Storage, archives and PSTs (Track 3)

### 4.1 Filing matrix

Nine fields per data type.

**Retention** is set by Kinward Freight's compliance per record class, legal entity, regulated role and trigger (EM08-35, EM08-36, EM08-81, EM08-Q17):

- **CBP:** entry and activity records generally five years, with exceptions; broker records under 19 CFR 111.23, including location duties (F35).
- **FMC:** records of licensed ocean transportation intermediaries under 46 CFR 515.33 (F36).
- **Export control:**
  - OFAC-covered transaction records generally ten years
  - EAR records five years from the latest event (F51)

No single age clock is applied to all mail. The move-to-archive age is independent of retention.

| Data type | Home | Key | Owner | Retention | Label | Legal hold | Access | Evidence |
|---|---|---|---|---|---|---|---|---|
| shipment correspondence | CargoWise job (eDocs) once ENT2 allows; until then the mailbox, with the folder from the default inbox | job number | desk | per record class | `Shipment record` | yes, through Purview on the mailbox | desk, branch | filing journal |
| shipment documents (BL, commercial invoice, POD) | eDocs at the job | job number plus document type | desk | per record class | `Shipment record` | eDocs retention and hold are WiseTech's contract to confirm (EM08-59, EM08-Q13) | desk, branch | eDocs plus hash |
| customs records | eDocs at the job; broker system | entry number, job number | customs desk | per CBP class (F35) | `Customs record` | per compliance | customs | – |
| quotes | mailbox `20 Quotes`; CargoWise quote if W22 | quote number | desk | per compliance | `Commercial` | explicit flag (EM07 G-B06) | desk, sales | quote cycle journal |
| supplier invoices (second stage) | Invoice Processing Portal (F4) | invoice key (section 2.4) | finance | per finance policy | `Financial record` | per compliance | finance | portal |
| internal mail | mailbox, `80 Internal` | – | person | per compliance | – | through Purview on the mailbox | person | – |
| newsletters and noise | mailbox, `90 Read later` | – | person | shortest permitted | – | – | person | – |
| V2 data (work items, actions, journal) | Azure SQL | action key hash, work item ID | IT | pilot period plus audit need | – | on request | IT, auditors | append-only journal |
| scorecards | SharePoint, one file per week | ISO week and audience | branch manager | 3 years (proposal); library versioning confirmed at EM08-Q19 | `Management report` | – | pilot owners | file version and digest |

The ten filing cases of the realism corpus (EM03, F01 to F10) are the acceptance tests of this matrix.

### 4.2 Archives

**Moving to the archive** (ADR-012, F31, F43)

- Only Exchange retention tags move mail to the archive: a default policy tag for the mailbox, or personal tags per folder.
- Tags for default folders can only delete. Purview retention policies govern retention and deletion, not moves (EM08-47).
- Exchange normally assigns the Default MRM Policy, with its 730-day move, to new mailboxes. Each pilot mailbox's actual policy, overrides and processing state are inspected, not assumed (EM08-31, EM08-Q05).

**The pilot rule** (EM07 G-B06)

- No tag shorter than 730 days on a pilot mailbox while eDocs writes are off. A tag already older than that is left as it is.
- **The reason:** the mailbox copy is the only copy of the record. Graph cannot read archives in production; the archive mail API is beta only (F1, F9).
- A shorter tag comes later as a migration, in a new MRM policy assigned per approved mailbox (EM08-48). The count of items it will move is shown first. Items already older than the new age move on the first run, so this is announced to the desk.

**Capacity** (F44, EM08-53, EM08-54)

- 1.5 TB with auto-expanding archiving, or 3 TB for specified licenses since October 2026. Provisioning takes time.
- Auto-expanding archiving is enabled per mailbox with Exchange Online PowerShell and cannot be switched off. It is an exception to the rollback promise and is recorded as a change.
- Capacity and ingestion are monitored, with an owner for escalation.

**Search**

- Clerks search their online archive in Outlook. The online archive, unlike the ordinary Archive folder in the primary mailbox, is not cached locally (F37).
- Compliance and case searches go through Purview eDiscovery, with its own permissions (EM08-78).

**Deletion**

- V2 never deletes.
- Native Exchange policies may: the Default MRM Policy also holds delete tags. Approved native retention is Kinward Freight's policy and separate from V2's promise (EM08-71).

### 4.3 PSTs

**No new PST files** (ADR-012)

- Exchange retention does not reach PST contents. PSTs over LAN or WAN are not supported, apart from a narrow exception for remote desktop session hosts (F33, EM08-33).
- **Classic Outlook:**
  - `DisablePST` and `PSTDisableGrow` stop new PST files and new writes to existing ones
  - the ADMX controls switch off manual archiving and AutoArchive
  - disabling a schedule alone is not enough (F50, EM08-44, EM08-45, EM08-Q06)
- **New Outlook:**
  - the mailbox policy setting `OutlookDataFile` controls it (`Deny` blocks open, import, export and copy)
  - the classic registry keys do not apply (F50, EM08-46, EM08-Q07)

**Inventory in the pilot** (ENT17)

- path, size, last modified and owner, read-only
- a hash requires reading the file's bytes (EM08-80), so the inventory is two steps:
  1. file metadata only
  2. a bounded, read-only byte scan to hash each file, with no message parsing and nothing retained

**Import plan, executed later** (EM07 G-M04, EM08-29, EM08-79)

- **Purview import service:** a trial import first, then a reconciliation of item counts per target folder.
- **Throughput:** roughly 24 GB per day per target mailbox, not guaranteed. Files for one mailbox run one after another.
- **Retention hold:** the import turns it on without end. It suspends Exchange retention processing; it is not a legal hold. The plan's last step is a dated review where a named person clears the hold or sets an end date.
- **Action key:** a stable volume ID, not the file hash, so a grown file is the same volume.
- **Duplicates:** native import deduplicates only within the same target folder. Overlapping PSTs and other folders are reconciled by Internet-Message-ID before import.

### 4.4 EWS inventory

- **Timeline in Exchange Online, not Exchange Server** (F7, EM08-07):
  - EWS has been disabled by default since October 1, 2026, under a phased plan administrators can control
  - temporary enablement is possible until the final shutdown starts on April 1, 2027
- **Inventory:** every app registration and script that still uses EWS, with owner and a migration path to Graph.
- **Value:** a quick win independent of the pilot.

---

## 5. The V2 package

### 5.1 Starting point

- No V1 code exists: neither `V1/m365-betrieb/` nor `VORPRUEFUNG.md` was available (ENT4). V2 is built new, with the V1 offer as a reference.
- The V1 risks from the brief (§5) become V2 tests:

| V1 risk | V2 test (at least one each) |
|---|---|
| MIME equality | the same message delivered twice with different transport headers is one work item |
| technical and business duplicates | five mailboxes, one work item; one fact, one counted notice |
| content re-probe after a transient Graph error | a 503 mid-page, then the same page: no duplicate journal entry, no lost item |
| cancellation and correction | a corrected event cites the original; a late event never overwrites a newer fact |
| delta cursor | the cursor advances only after the page is journaled or dead-lettered; 410 starts a named resync; a page that crashes twice becomes a dead letter |
| file versions | one scorecard file per week and audience at its own path; publishing week 50, then reconciling week 49, leaves week 50 unchanged |
| parallel runs | two operating-system processes, one database, a stalled lease and a fake that applies the effect and drops the response: one effect, one row, zero mutating calls by the successor |
| restart after partial failure | kill during a page; resume from the cursor with deduplication |
| traceability of moves | every move has a key, a journal entry and a reversal effect that reads `parentFolderId` first |

### 5.2 Repository

```
CargoWise-M365-V2/
  START_HERE.md  README.md  ACCEPTANCE.md  acceptance.csv  CHANGELOG.md  SECURITY.md  LICENSE.txt
  FILES_REVIEWED_AND_CHANGED.md  TESTS_RUN.md  SBOM.cdx.json  SHA256SUMS  pyproject.toml  uv.lock
  src/emh/
    domain/     model, refs (iso6346, awb, cw_job, bl, invoice), keys, window, rules, matrix, states, facts, validators, errors
    inbound/    edge, capture, identity, quote, provenance, signature, extract, intent, risk, trust, owner, followup, sla, draft, report
    effects/    outbox, dispatch, fence, reconcile (one adapter per target, with its lost-response fake)
    templates/  load, plan, apply, drift, routing                        (ENT24)
    notify/     count, digest, quiet_hours                               (CargoWise sends; V2 counts)
    filing/     propose, matrix, retention, review_folder, pst (inventory, manifest, import_plan, reconcile), ews_inventory
    measure/    catalog, collect, compute, compare, freshness, scorecard, deliver, eval (realism, holdout)
    ports/      mail, cargowise, docs, store, queue, classifier, clock, notifier, lists
    adapters/   graph (client, delta, subscriptions, throttle, drafts, folders, categories), cargowise (export_reader, eadaptor_next SIMULATION, mock),
                sql (Azure SQL; SQLite for the demo), servicebus, sharepoint, lists, teams (shadow only), classifier_none
    app/        functions (webhook, delta_timer, delta_page_worker, outbox_sweeper, sla_sweep, scorecard, template_provisioner, readmodel_loader), cli
    obs/        logging, telemetry, redact
  config/
    schemas/    config.v1, event.v1, action.v1, workitem.v1, readmodel.v1, template.v1, corpus-message.v1, metrics.v1, scorecard.v1
    examples/   pilot-hou01.yaml (MODEL), rules/*.yaml, matrix.yaml, filing-matrix.yaml, metrics.yaml, quote-markers.yaml, subject-prefixes.yaml,
                templates/ocean-import-clerk.v1.yaml (MODEL)
    vendor/     unicode-18.0.0/confusables.txt with SHA-256; unicode-profile.md (Python's Unicode 15.1.0 plus TR39 for 18.0.0)
  native/       cargowise/ (documented settings: workflow, milestones, templates, SARA), m365/ (mail flow rules in test mode, shared mailbox standard, archive tags, PST controls)
  exchange/     PowerShell 7.6 as the project pin: RBAC for Applications with real allow and deny calls, rules in test mode, mailbox inventory,
                trace collector with aggregates only, EWS inventory, MRM policy, OWA mailbox policy; tests/*.Tests.ps1
  infra/        main.bicep, modules/ (functions-flex, servicebus, sql, storage, keyvault, monitor), params/ (dev, test, prod)
  tests/        unit, property, contract, domain, integration (fakes), fault, concurrency (two processes per adapter), ordering, clock, static, eval
  tools/        build_contracts (today's reference build of the schemas and domain checks)
  corpus/       realism/ (EM03), holdout/ (EM06, sealed by SHA-256), generated/ (generator with fixed seed), README
  demo/         offline demo: uv run emh demo produces a scorecard and an evaluation in demo/out/
  docs/         adr/ (001 to 014), c4/, runbook, threat-model, data-protection, permissions, governance, measurement-charter
  .github/workflows/  ci.yml, nightly-mutation.yml, release.yml
```

The ExchangeOnlineManagement module still supports Windows PowerShell 5.1; the project pins PowerShell 7.6 and validates the operating-system matrix in CI (F28, EM08-28).

**Built so far** (C2 v4). The tree above is the target; names may still move while C3 to C6 are built.

- `src/emh/domain/`: enums, errors, keys, window, normalize, timestamps, refs (iso6346, awb, cw_job, labeled, recognize), readmodel, linking, facts, states, client_tier, quotes, branch_calendar, rules, model, validators
- `src/emh/contracts/`: the nine schemas of Appendix D, revision 6, and the two-layer check; the schemas live here, not under `config/`
- `src/emh/inbound/`: edge, capture, ports, mime, identity, separate, references, threads, trust, risk, intent, deadlines, followup, quote_cycle, draft, proposals, pipeline, settings
- `src/emh/adapters/`: `graph/client.py` (read only) and `memory.py` (the append-only journal and the cursor store until SQL in C3)
- `config/examples/`: `pilot-hou01.yaml`, `receiving-hou01.yaml`, `quote-markers.yaml`, `metrics.yaml`, `templates/ocean-import-clerk.v3.yaml`; `config/rules/intent-model.v1.yaml`
- `data/unicode/18.0.0/confusables.txt`, pinned by its SHA-256; `corpus/realism/` (EM03); the holdout is not in the package
- `tests/`: unit, property, contract, inbound, release, fault, clock, static, v1risks; `tools/`: `tests_run.py`, `mutation_gate.py`, `build_contracts.py`, `lint_layers.py`
- `README.md`, `ACCEPTANCE.md` with `acceptance.csv`, `CHANGELOG.md`, `FILES_REVIEWED_AND_CHANGED.md`, `TESTS_RUN.md`, `MUTANTS.md`, `PORTING.md`, `docs/adr/ADR-015`, `SHA256SUMS`

### 5.3 Commands

| Command | What it does |
|---|---|
| `emh demo` | runs the offline demo: corpus in, scorecard and evaluation out |
| `emh config validate` | validates every configuration file against its schema and runs the domain validators |
| `emh contracts check` | checks the schemas, the examples and every rejecting example of Appendix D |
| `emh baseline --from-trace` | computes transport volume from Message Trace aggregates |
| `emh run --mode report\|shadow\|limited\|write` | runs the pipeline in the given mode |
| `emh freeze --mailbox <code>` | stops one mailbox |
| `emh replay --dry-run` | replays dead letters, dry run first |
| `emh reconcile` | reconciles open actions against their targets |
| `emh followup report` | lists open waits in both directions |
| `emh quotes report` | lists quotes by stage and age |
| `emh notices count --week 2026-W49` | counts CargoWise notices per fact from the read model |
| `emh template plan\|apply\|drift --mailbox <code> --template <id>@<version>` | plans, applies or checks a default inbox |
| `emh scorecard --week 2026-W49 [--draft\|--send]` | builds the weekly scorecard; `--send` only after the lost-response test |
| `emh eval --corpus realism\|holdout` | evaluates a corpus; the holdout checks its seal and the registered policy hash first |
| `emh pst inventory\|plan\|reconcile` | inventories PST files, plans and reconciles the import |
| `emh ews inventory` | lists apps and scripts that still use EWS |

### 5.4 Configuration

`config.v1` holds:

- modes and a switch per step and per `limited` stage (L1 to L3)
- the tenant acceptance results each stage needs (section 5.10); the contract refuses a stage whose test has not passed
- mailboxes by business code; shared mailboxes only in the pilot
- rules, the notification matrix, the filing matrix
- deadlines and the branch calendar
- budgets per mailbox and per tenant, caps, freeze flags
- template assignments
- the read-model freshness limit and the review-list deadline
- switches for the List projection, the scorecard send, Teams posts (always off) and eDocs writes (only in `write`)

Every file is validated in CI with `check-jsonschema`, and the domain validators run on top (section 5.5).

### 5.5 Contracts

- **Nine contracts** in JSON Schema 2020-12: `action.v1`, `workitem.v1`, `template.v1`, `event.v1`, `readmodel.v1`, `corpus-message.v1`, `metrics.v1`, `scorecard.v1`, `config.v1`. They keep the `.v1` names because nothing has been released; Appendix D holds revision 6.
- **Today** (ADR-015):
  - the schemas are written by hand in the build script, published beside Appendix D with its validation report, so every result can be reproduced; the package carries the same schemas in `src/emh/contracts/schemas/`
  - pydantic models mirror `action.v1`, `workitem.v1` and `event.v1`; tests compare fields, required fields and enums, and send every example and every rejecting case through both layers
  - pydantic cannot export the schemas' conditionals (`if`, `then`), so the hand-written schemas stay the contract; the plan of v2 to generate them from the models is dropped
  - no CI exists yet; `tools/tests_run.py` runs every gate and writes `TESTS_RUN.md`
- **Three layers** (Appendix D):
  - the schema checks shape and conditionals
  - domain validators check what a schema cannot: cross-field equality, catalog joins, calendar and zone semantics, state transitions, and that a work item's history is a chain
  - the runtime enforces uniqueness, fencing, dispatcher gates and loader integrity
- **Portable reading** (C-04): every `pattern` means what ECMA-262 says. `$` is the very end, so a final line break fails, and `.` stops at every line terminator. The package translates each pattern before Python runs it and refuses `\d`, `\s`, `\w`, `\b` and named groups, whose meaning differs between engines; key builders and window IDs use whole matches and ASCII digits.
- **Times** (C-04, U16): `date` and `date-time` follow one RFC 3339 profile in both layers: `T`, seconds, one to six fraction digits, `Z` or an offset with a colon, ASCII digits, no leap second. `-00:00` passes the format and needs the zone of its environment to become a time (section 3.2).
- **Formats:** format assertion is switched on explicitly; `contentEncoding` is only an annotation, so base64 is checked by pattern and by the domain validator (EM08-98).

### 5.6 Fakes and simulation

- **eAdaptor Next:** a contract stub marked `SIMULATION`; a test fails if the mark is missing.
- **Read model:** from the supported export with control file.
- **Graph, SharePoint, Lists, Teams:**
  - high-fidelity fakes in CI, built from Microsoft's public examples, no recordings
  - real adapters are read-only, plus categories, and are accepted with one pilot mailbox
- **Lost-response fakes:** for every effect adapter, a fake that applies the effect and then drops the response. The two-process tests use them (section 3.4).
- **Fault injection:**
  - 429 with `Retry-After`, 503, timeouts, an abort mid-page
  - a rejected delta token, denied permissions
  - partial success, a lost response after success
  - a session lock lost mid-page, a clock jump across a daylight-saving change

### 5.7 Quality gates

CI fails when a gate is missing or red. These are the gates from Engineering Standard v2, section 3:

| Gate | Threshold |
|---|---|
| ruff, mypy `--strict` | clean; every exception justified in code |
| domain core branch coverage | 95% |
| mutation score (mutmut) on the core | at least 80%, nightly and as a release gate; every surviving mutant killed by a test or listed as equivalent with its reason in `MUTANTS.md` |
| property tests | action key and tuple encoding, window (ISO weeks, daylight saving), ISO 6346, AWB (1/10 and 1/7), normalization with the mixed Unicode profile, quote separation, the ordered fact function, scorecard, event sequences |
| contract and domain tests | every event, action, work item, configuration, template, read model and corpus message against its schema and its domain validator; every rejecting example of Appendix D stays rejected |
| at most once | per effect adapter: two OS processes against a real database, a lost response, a stalled lease; rows and calls checked, not only the end state |
| receiving release gates | 17 named tests and a check that every gate has its test: five mailboxes give one work item; a forward links only above the minimum quote; a reference only in the quote never links; a reference only in an attachment never links; a homoglyph or invisible character goes to review; quote markers for EN, ES and FR; hard formats go to review; no file is written outside the process; a passed cap goes to review; prompt injection has no effect and no canary leaves; a DMARC failure gives no link and no draft; bank change, lookalike and urgent release reach a person without payment fields; auto-reply, delivery and read reports never answer; no automatic link except by the strict rule; high risk is always with a person; no draft without its token; spam and phishing stay in the inbox on the review list. The gates send the HTML forms too (EM12 G-F06, EM13 G-F17) |
| layers | import-linter: the adapters over the receiving end over the contracts over the domain; no network import outside the Graph adapter |
| clock and randomness | a static test: `src/emh` reads neither the clock nor a random source, also not through a dynamic import or a name given as text (O13, EM13 G-F16) |
| clock | daylight-saving, delayed-run and catch-up tests for the scorecard sweep and the deadline sweep |
| never delete | a static scan of adapters for delete calls |
| no body, no address | forced Graph errors, exception text, dependency URLs, the OpenTelemetry exporter payload and the database schema are checked; a `body` column may not exist; redaction is V2's own job, not a property of OpenTelemetry (EM08-88) |
| permissions | declared Graph, Exchange and Azure permissions are compared with `docs/permissions.md`; a wider scope is red |
| supply chain | SBOM, SHA256SUMS, gitleaks, pip-audit, bandit or semgrep; a domain scan of all corpora and fixtures against RFC 2606, separate from schema validation (EM08-89) |
| evaluation | false noise, false job links and false closes separately, with exact zero-event bounds; confusion matrix per class; corpus hashes in the release notes |

### 5.8 Deployment and rollback

- **Infrastructure:** Bicep with linter and `what-if` as an artifact; `what-if` predicts changes and still needs deployment rights. One parameter file per environment (dev, test, prod).
- **Functions:**
  - Flex Consumption with managed package deployment; no `WEBSITE_RUN_FROM_PACKAGE` and no settings copied from a Premium plan (F45, EM08-52)
  - the webhook keeps one always-ready instance
  - the dependency build and the rollback package are verified in the chosen region (EM08-Q09)
- **Pipelines:** OIDC to Azure with a federated trust and a scoped role; actions pinned by commit SHA; no secrets for fork pull requests. The production deployment is a separate, deliberate workflow.
- **Rollback:**
  1. set the mode back to `report` and freeze the affected mailboxes
  2. redeploy the previous package
  3. reverse effects through their own reversal keys; a reversal reads `parentFolderId` first and refuses, without a write, if the message has moved since
- **What rollback does not undo** (EM07 G-N03, EM08-54):
  - folders and master categories that provisioning created; provisioning is never rolled back by deleting, and the drift report lists them
  - auto-expanding archiving, which cannot be switched off
  - a draft a person sent, and a sent scorecard mail
- **Schema changes** are forward-only, in expand and contract steps.
- **`write` mode** is a tenant setting, never a merge.

### 5.9 Operations

- **Logs:** structured JSON with a correlation ID per work item; no body, subject or address, removed by V2 before the exporter.
- **Metrics:**
  - lag, backlog, dead letters, actions per rule, reversals, `outcome_unknown`
  - review-list length and age, subscription lifetime, age of the last delta run per mailbox
  - read-model age, template drift, session lock losses, budget use per mailbox and tenant
- **Alarms:**
  - outage, backlog over threshold, new dead letters, `outcome_unknown`
  - rejected cursor, permission failure, failed subscription renewal, a mailbox without delta, a subscription outside the allowlist
  - stale read model, overdue review list (fail-open), a key-hash collision
- **Runbook:**
  - start, stop, mode change, freezing a mailbox
  - reversal, replay, cursor reset, permission change, emergency stop
  - `folder.ensure` has no rollback by deletion
  - its first page names who may change the storage firewall

### 5.10 Acceptance

- `ACCEPTANCE.md` and `acceptance.csv` record, for every function:
  - source path, configuration key
  - test IDs and the result of the last run
  - required tenant or CargoWise data
  - Kinward Freight's acceptance status and known limits
- **Tenant acceptance, in stages.** The configuration contract refuses a stage whose test has not passed:

| Before | Test | Question |
|---|---|---|
| any access to a real mailbox (`report`) | allowed and denied Graph calls per identity after propagation, with broad Entra grants removed first, because RBAC for Applications adds to them (F8) | T3, EM08-Q01, EM10-Q19 |
| `shadow` | sent-item copies for both send routes, set and read back | T2 |
| L1 categories | master categories reconcile by name; concurrent edits keep other labels | T25, EM08-Q02 |
| the List projection | simultaneous creates leave one item | EM05-Q02, EM08-Q08 |
| L2 drafts | the token is written in the creating call and survives every client and send route | EM05-Q03, EM08-Q14 |
| L3 moves | a clean shadow run; the folder property is written in the creating call | ADR-007, T26 |
| a scorecard mail sent by V2 | the lost-response test on the service mailbox | P1, EM08-Q14 |
| baseline sign-off | trace coverage; read state documented as a non-signal | EM05-Q06, EM08-Q16, EM05-Q04, EM08-Q22 |
| trust-based routing | the `Authentication-Results` boundary; which copy is topmost in the stored MIME, also for journal and connector mail; whether Exchange writes a space after `CAT:` or a second `dmarc=` in a comment | T28, EM08-Q15, EM10-Q05 |
| a read model with times without an offset | CargoWise writes branch time when it writes no offset (U16) | W2, EM10-Q02 |

---

## 6. Pilot and acceptance

### 6.1 Preconditions

The questions that block the pilot are listed in Appendix E.

- **The critical path:**
  - read access to CargoWise (W2, W2a, EM08-Q11); the fallback is the supported export with a control file
  - the RBAC test with real allowed and denied calls, after broad Entra grants are removed (T3, EM08-Q01, F8)

  Without a read model, there is no job link. Without the RBAC test, there are no real mailboxes.
- **Start immediately:**
  - W2, W2a, W6, W16, EM08-Q11 and W13 with EM05-Q05 and EM08-Q10 (SARA), to the CargoWise administrator and WiseTech
  - T1, T2, T3, T21, T22 and T24 with EM08-Q05, to Kinward Freight IT
  - T5 with EM08-Q17, to records and compliance

### 6.2 The pre-period

A collector controlled by Kinward Freight computes up to 90 days of aggregate counts from Message Trace V2 (procedure EM05-06, Gate A decision 15).

- **What it can say:** transport volume only, as messages and recipient legs per day, mailbox and team.
  - Message Trace shows the received time, the sender, the recipient, the first 256 characters of the subject and the delivery status, but no body and no handling history (F16). The pre-period therefore cannot count status inquiries, owners or touches (EM07 G-M05, EM08-91), and the collector discards subjects and addresses before anything is stored. Design v2 said the trace had no subject; that was wrong (Logbuch v12).
  - Those measures are `unknown` for the pre-period. They are measured in the `report` and `shadow` weeks (section 6.5).
- **Service limits** (F16):
  - 90 days back, at most 10 days per query
  - 1,000 rows by default, 5,000 when requested explicitly
  - the documented continuation procedure, or smaller intervals, until coverage is proven complete
  - at most 100 queries in five minutes per tenant
  - output in UTC
- **Privacy:** the collector processes addresses only in memory and writes only aggregates. Per day, mailbox code, team code and category it stores:
  - message count, recipient-leg count
  - outcome counts, unknown count
  - coverage, lag, versions

  It never stores a subject, address, domain, IP, raw message ID or body. Transcripts and raw exports are off.
- **Counting:**
  - recipient legs are not emails
  - group expansion rows are not added to member deliveries
  - mixed-audience messages are labeled, and the totals are nonadditive
- **Coverage:** missing coverage is reported as missing, never as zero. Recent days are provisional and are queried again after the ingestion lag.
- **Validation:** synthetic routes cover multi-recipient, group, alias, Send As, Send on Behalf, auto-forward, manual forward, failed, null sender and daylight-saving cases (EM05-Q06, EM08-Q16).

### 6.3 The pilot

| Week | Mode | What happens | Gate |
|---|---|---|---|
| 0 | – | the CargoWise export checked against its control file; broad Entra mail grants removed, then permissions tested with real allowed and denied calls; sent-item copies on; pre-period computed; measurement charter signed | P1 access and privacy |
| 1–2 | `report`, `shadow` | capture, identify, link, follow up, compute template targets, without visible effect; the business baseline is measured here, and the comparison mailbox runs in `report`; first Monday Scorecards | P2 baseline complete |
| 2 | `shadow` | evaluation against the error targets (2A.15), a sample of the review list, and the second linking profile | P3 shadow result |
| 3–6 | `limited` | L1 categories; L2 drafts a person sends, after EM05-Q03 and EM08-Q14; L3 moves only after a clean shadow run | P4 visible stage |
| 7 | – | evaluation under the charter | P5 expansion |

If the visible stage starts late, the decision on expansion waits until the four-week minimum run of the charter is complete.

**Five gates, and who signs them.** The owners are a proposal, derived from this section, section 6.5 and Appendix E; Kinward Freight confirms them when it signs the charter (EM10-54, EM10-57). The same table stands in Paper v2, chapter 10.

| Gate | When | What must be true | Who signs |
|---|---|---|---|
| P1 access and privacy | end of week 0 | the export works with its control file (W2, W2a); broad Entra mail grants are removed, and real allowed and denied calls after propagation show that each identity reaches only its approved mailboxes (T3, F8); sent-item copies are set and read back (T2); the charter is signed; every answer marked P1 in Appendix E is in | IT lead, data protection |
| P2 baseline complete | end of week 2 | two baseline weeks with the coverage and freshness the charter requires; the comparison mailbox captured the same way | IT lead, data protection |
| P3 shadow result | end of week 2 | the six error targets of section 2A.15 at zero, each with its case count and bound; a sample of the review list checked; the second linking profile measured | operations lead, IT lead |
| P4 visible stage | before week 3 | P1 to P3 passed; L1 cleared by T25; L2 waits for EM05-Q03 and EM08-Q14, L3 for T26 and a clean shadow run; the high-risk owners known (T20) | branch manager, IT lead |
| P5 expansion | week 7, or once the minimum run is complete | the charter's bar met in both comparisons; no stop rule tripped; no work moved to another mailbox of the desk | branch manager |

**Roles and their tasks:**

- **Branch manager HOU-01:** owns the pilot and the decision to expand.
- **Operations lead:** keeps the review list and the manual queue moving and assigns high-risk cases.
- **IT, with the Microsoft 365 administrator:** permissions and mailbox settings, the tenant tests, and the freeze of the affected mailboxes when a stop rule trips.
- **CargoWise administrator:** the export, the reference formats and the notification matrix.
- **Records and compliance:** retention and holds.
- **Data protection:** what may be measured; leads the review of any privacy incident.

Finance joins only with the invoice stage.

**When the pilot stops.** A stop rule of the charter (section 6.5) ends the visible stage at once. IT freezes the affected mailboxes, sets the mode back to `report` and reverses what can be reversed (section 5.8); staff return to their regular Outlook workflow. The branch manager and IT review the cause and decide whether the pilot resumes. A single overdue review list is not a stop: that mailbox fails open until its list is current again (section 2A.14). Who may stop and restart the visible stage, who owns each manual queue after a freeze, and which evidence must be reviewed before resuming is EM10-Q13.

### 6.4 Monday Scorecard

- **Delivery** (ENT19):
  - a timer sweeps in UTC and computes Monday 08:00 America/Chicago in code, because Flex on Linux does not support `WEBSITE_TIME_ZONE` (F45, EM08-82); daylight-saving, delayed-run and catch-up tests cover it
  - one file per ISO week and audience, at its own SharePoint path; a "latest" pointer moves forward only
  - a mail with the link from a service mailbox. V2 writes a draft with its token. Until the lost-response test passes on the service mailbox, a person sends it (EM07 G-B01). Sending returns 202 with no body, so a sent copy shows submission, not delivery (F47)
  - Teams only as a pinned tab, configured by the team owner
  - at most one report per week and audience; if the run fails, an alarm goes out; the report is caught up, never sent twice
- **Content:**
  - per shipment, with the CargoWise denominator, stratified by mode
  - against the `report` and `shadow` weeks, the previous weeks and one comparison mailbox in `report`; the Message Trace pre-period appears only as transport volume
  - numerator and denominator always shown
  - from the default inbox: open quotes by age, expired quotes, overdue waits per tier, template drift, the shadow share of correct targets
- **Quality:**
  - coverage, gaps, backlog, read-model freshness, capture lag
  - when data is stale, every rate is suppressed, no causal claim is allowed, and an alarm replaces the report (`scorecard.v1` enforces this)
- **Privacy:**
  - team and class only, never a person
  - groups under five people and cells under the minimum shipment count are suppressed, with null counts (`scorecard.v1` enforces this; the domain validator joins the metric catalog)
- **Claims:**
  - descriptive only
  - "reduced" only when the charter's pre-registered bar is met and the pre-trends were parallel (ADR-009)
  - the counter-metric (work moving from mail to chat or phone) stays in the report as "not measured" when it cannot be measured

### 6.5 Measurement charter (draft for Kinward Freight to sign before `limited`)

| Item | Proposal | Kinward Freight sets |
|---|---|---|
| Primary metric | status inquiries per shipment, by mode, counted under the rule version registered in the charter | the target change and its direction |
| Secondary metrics | handling actions per work item (sent replies and forwards, from sent items; opens are not measured); time to owner; time to first answer; review-list length and age; share of mail with a job link | which ones count for expansion |
| Comparison | one definition on both sides: later `limited` weeks against the `shadow` weeks, and against a comparison mailbox with the same capture in `report`; parallel pre-trends checked; Message Trace only for transport volume (EM08-91) | the comparison mailbox |
| Displacement | if the volume reappears in a mailbox of the same desk outside the pilot, expansion fails | the desk's other mailboxes |
| Human handling | touches and work moved to chat or phone are not measured automatically; a privacy-approved, team-level sample may estimate them (EM08-92, EM08-Q18) | whether to sample |
| Minimum duration | four weeks in `limited` | the number of weeks |
| Expansion rule | the primary metric moves by at least the agreed amount against both comparisons, with no stop event and no displacement | the amount |
| Stop rules | any duplicate external effect; any high-risk mail not with a person; any false close; any privacy breach; the review list overdue twice in one week | additions |
| Data quality | capture coverage at least the agreed share; read model fresh within the limit | the share and the limit |
| Sign-off | branch manager HOU-01, IT lead, data protection | names and date |

### 6.6 Evaluating against the corpora

- **Two independent corpora:**

| Corpus | Author | Size | Use |
|---|---|---|---|
| realism (EM03) | Reviewer A | 200 messages | regression and tuning |
| holdout (EM06) | Reviewer B | 100 messages | sealed by SHA-256; measured once for acceptance |

  The rules come from Reviewer C.
- **Harness:**
  1. verify the seal
  2. register the hash of the policy function before the run; a mismatch aborts the run without a result
  3. replay in time order as a stream, with state, against the read-model snapshot
  4. derive the expected action from the corpus truth and the registered policy; the corpus's own expected action is a second opinion
  5. list divergences by ID; for the holdout, read them only after the first measurement
- **Results per trap or class:**
  - harmful errors by cost, with exact zero-event bounds; the target before `limited` is zero (ENT13)
  - action accuracy
  - over-caution on cases that do not expect the review list; the holdout puts no cost on missed links or unnecessary review, so this is where a system that sends everything to review fails
  - a confusion matrix
- **After the first measurement** (EM07 G-M05):
  - The first measurement is the only acceptance figure EM06 ever gives.
  - Afterwards EM06 may serve as a regression set, and no acceptance figure is reported from it again.
  - The next gate gets a new holdout (EM06b) with a cost for a wrongly closed wait, signature and disclaimer locations, HTML bodies, classic quote blocks in ES and FR, real many-part MIME, and sizes within the Exchange ceiling.
- **Integrity:** whoever changes rules after seeing a holdout needs a new one. The steward of EM06 knows only aggregate structure, and no rule or threshold was set from it.

### 6.7 Order of work for the developer team

| Step | Content | Review | Status |
|---|---|---|---|
| C1 core | domain model, reference recognizers with check digits, action key with hash and tuple, window, rules as data, the ordered fact function, client tiers, quote dates, contracts with pydantic mirrors and domain validators, property tests | Reviewer B (EM09, EM11) | done: C1 v4 |
| C2 receiving | capture (Graph fake and read adapter), identity, forwards, quote, provenance and signature separation in EN, ES and FR, intent, high-risk scan, trust, owner, deadlines, follow-up, quote cycle, draft proposals | Reviewer B (EM12, EM13) | done: C2 v4 |
| C3 effects and templates | outbox, dispatcher, reconcile per target with lost-response fakes; SQL storage; notice counting; template plan, apply and drift; the read-model loader with the pydantic mirror of `readmodel.v1` (O11) | Reviewer B | next |
| C4 filing | filing proposals, SharePoint adapter, eDocs port (mock), retention mapping, review folder, PST inventory and plan, EWS inventory | Reviewer B | open |
| C5 operations | Bicep, CI/CD, the webhook, subscriptions and lifecycle notifications, telemetry with redaction tests, alarms, Exchange scripts with Pester, runbook; `uv.lock`, SBOM, pip-audit, gitleaks, bandit (O4) | Reviewer B; Reviewer A reads the runbook | open |
| C6 measurement and demo | baseline, scorecard with UTC sweep, evaluation against both corpora, the regression run that measures U12, U14 and how often `unsplittable` occurs, offline demo, acceptance | Reviewer B | open |

---

## Appendix A. Threat model (STRIDE)

The appendix builds on EM02, section 8, and adds what EM07 and EM08 found.

| Component | Threat | Control | Evidence |
|---|---|---|---|
| App registration | **S** stolen credential | managed identity only; admin-consent workflow; no long-lived secret on a laptop | `docs/permissions.md`, Key Vault RBAC |
| App registration | **I** `Mail.Read` without scope reads the tenant | RBAC for Applications on pilot mailboxes; broad Entra grants removed; no deployment until T3 | real allowed and denied calls after propagation (F8, EM08-Q01) |
| App registration | **E** a wider permission slips in | CI compares declared permissions with `docs/permissions.md` | red build |
| App registration | **T** a developer with the runtime identity changes code | runtime, deploy, provisioning, loader and report identities are separate | role assignments |
| Webhook | **S** forged notification | validation handshake; `clientState` compared in constant time; no resource data | unit and fake tests |
| Webhook | **T** replay | the wake-up is idempotent; a replay starts at most one delta, itself deduplicated | test |
| Webhook | **D** storm or cold start | coalescing per mailbox; no Graph or SQL on the request path; one always-ready instance | load test with fakes, cold-start test |
| Webhook | **E** subscriptions on any visible mailbox | subscriptions only from the allowlist; alarm on a foreign subscription | alarm test |
| Delta and timer | **T** two runners on one mailbox | the timer wakes through the same session; SQL leases and fencing guard effects; a session lock is not a fence (F46) | two-runner test |
| Read-model export | **T** a tampered or partial export | control file with row counts and hash, checked before anything changes; reject the whole load on mismatch | loader tests |
| Read-model export | **I** export location readable by others | private container; the loader identity reads only | storage policy |
| Storage (SQL, Blob) | **I** bodies stored | no `body` column; metadata only; the normalized Message-ID only in a protected column | static and schema tests |
| Storage (SQL, Blob) | **T** journal rewritten | append-only for the runtime identity; replay is a separate role with dry run | role test |
| Storage (SQL, Blob) | **D** a firewall change stops the pipeline | runbook page 1: who may change it | runbook |
| Storage (SQL) | **T** a key collision merges two effects | the primary key is the SHA-256 of the tuple; the stored tuple is compared on every insert; a mismatch is an incident (F48) | unit test with a forced collision |
| Dispatcher | **T** a successor repeats a call that already worked | only the calling generation retries, once, after a decisive absent read; a successor only reads, except for targets safe to call twice | two-process tests with lost-response fakes |
| Dispatcher | **T** a stale projection overwrites a newer one | categories and List items are revisions of a desired state; a revision writes only if the item is unchanged; V2 keeps other labels | projection tests |
| Receiving pipeline | **T** prompt injection in body, signature, attachment name | no model in the pilot; content is data; rules decide; canary tests | release gate |
| Receiving pipeline | **S** business email compromise, including a compromised partner mailbox that passes DMARC | the high-risk scan runs first on every message, whatever its class; callback via the verified number of the CargoWise organization (W20); with no number, the desk lead verifies another way | release gate, corpus cases |
| Receiving pipeline | **S** a forged `Authentication-Results` header | trust reads only the header inside a boundary Kinward Freight's tenant controls (T28, EM08-Q15) | tenant test |
| Receiving pipeline | **T** homoglyph, folding or an unassigned code point makes a reference hit another job | such references go to the review list; folding never repairs | property tests on the mixed Unicode profile |
| Receiving pipeline | **T** a quote, subject or signature links the wrong job | the strict link rule: only a job number in the new part, with every other token agreeing | release gate, EM07 cases |
| Receiving pipeline | **T** a quote that starts inside a line, a reply header wrapped over a break, or an HTML part that says something other than the plain part makes a quoted job look new | a marker inside a line or across a break makes the message unsplittable; a wrapped header cuts the quote; both alternatives must agree (EM12 G-F01, G-F02; EM13 G-F07, G-F08) | release gates, `test_em12.py`, `test_em13.py` |
| Receiving pipeline | **T** text a reader cannot see carries a job number | hidden HTML is never read for references; CSS is decoded before it is judged; a hiding stylesheet stops any automatic link (EM12 G-F05, EM13 G-F12; U14) | tests |
| Receiving pipeline | **S** a bank change hidden from the scan: under a quote marker the sender typed, in hidden HTML, or in `alt` text | the scan reads every quoted line the thread does not hold, hidden HTML and `alt`, `title` and `aria-label` (EM13 G-F11, G-F13) | tests |
| Receiving pipeline | **T** a closing with a name, or a German sign-off, keeps the job below it in the new part | closings with a name on the same line start the signature; the prepared German sign-offs make the message unsplittable (EM13 G-F09, G-F10) | tests |
| Receiving pipeline | **S** a spaced or lower-case `CAT:`, or a `dmarc=pass` inside a comment | `CAT:` read with spaces and in any case; comments removed before `dmarc=` is read; the worst result counts (EM12, section 4) | tests; T28 |
| Receiving pipeline | **D** mail bomb: size, parts | caps at or below platform limits, counted on the stream; review list plus alarm | fault tests |
| Receiving pipeline | **I** attachment content leaks | bytes are read only to compute a hash, in memory, within the cap, never parsed or stored (ADR-014) | static test, telemetry scan |
| Template provisioner | **E** creates folders in mailboxes outside the template | just-in-time identity scoped to registered template mailboxes; dry run first; action key per folder in an extended property | denial test, dry-run report |
| Template provisioner | **T** a drift "fix" moves or deletes user content | drift is reported, never corrected; no delete path; `99 Personal` excluded | static test, drift test |
| Template provisioner | **T** a renamed folder is created again | reconcile by the extended property, never by name | rename test |
| Draft builder | **I** payment data copied into a reply | deny-list for payment fields; no draft for high risk | unit tests |
| Draft builder | **R** "the system sent it" | no automatic send; a person sends; token and immutable ID trace the draft | journal |
| Archive | **D** the only copy moves out of Graph's reach | no tag under 730 days while eDocs writes are off; the Message-ID is kept so a person can find the archived copy | configuration test, T27 |
| Scorecard sender | **I** personal data in the report | team and class only; suppression enforced by the contract; catalog-only metrics | contract and property tests |
| Scorecard sender | **T** a second report in one week, or an old week over a new one | one key per week and audience; own path per week; forward-only "latest" pointer; a person sends until the lost-response test passes | tests |
| Telemetry | **I** addresses or text in exception messages, URLs or exporter payloads | V2 redacts before export; tests scan exception text, dependency URLs and payloads | build gate (EM08-88) |
| Trace collector | **I** addresses or subjects persisted | in-memory only; aggregates written; transcripts off | synthetic route tests (EM05-Q06) |
| PowerShell | **E** high-privilege admin scripts | separate account, just-in-time, `-WhatIf`, parameters bound as data, module pinned by version and hash (F28) | Pester, PSScriptAnalyzer |
| CI/CD | **E** fork pull requests | no OIDC or secrets for forks; actions pinned by SHA; protected environments | workflow config |
| CI/CD | **I** real data in fixtures | domain scan against RFC 2606 with allowlist, separate from schema validation | CI gate |
| Corpora | **T** the holdout is altered or tuned against | seal checked before each run; policy hash registered; one acceptance measurement; a new holdout after rule changes | harness check |

---

## Appendix B. Permissions

| Component | Identity | Permission | Scope | Mode | Evidence |
|---|---|---|---|---|---|
| `delta_page_worker`, subscriptions | runtime managed identity | Graph `Mail.Read` (application) through RBAC for Applications | pilot mailboxes only | `report` and up | real allowed and denied calls (T3, EM08-Q01) |
| `outbox_sweeper` (categories, drafts, moves; flags after the pilot) | runtime managed identity | Graph `Mail.ReadWrite` (application) through RBAC for Applications (F42) | pilot mailboxes only | `limited` | T3; stage switches |
| `template_provisioner` | provisioning managed identity, separate, just-in-time | Graph `Mail.ReadWrite` for folders (F39); `MailboxSettings.ReadWrite` for master categories (F38); no inbox rules in the pilot | registered template mailboxes only, through RBAC for Applications | `limited` L1 and L3 | denial test; dry run |
| Lists projection | runtime managed identity | `Sites.Selected` with an explicit write grant | pilot site | after EM05-Q02 | EM08-Q08 |
| `scorecard` | report managed identity | Graph `Mail.ReadWrite` for the draft and `Mail.Send` for the send, through RBAC for Applications; `Sites.Selected` with an explicit write grant | service mailbox; pilot site | all; send after the lost-response test | delivery test |
| `readmodel_loader` | loader managed identity | Storage Blob Data Reader | export container | all | control-file test |
| Service Bus | webhook and timer identities; worker identity | Azure Service Bus Data Sender; Azure Service Bus Data Receiver | the namespace or queue | all | role test |
| Functions host | each function app identity | host storage and deployment access through identity-based connections | its own storage account | all | deployment test |
| Report artifacts | report managed identity | Storage Blob Data Contributor | report container | all | role test |
| Azure SQL | each identity | a contained database user with explicit grants: the runtime reads and writes, the journal is append-only, replay is a separate role; a management-plane role alone is not database access | pilot database | all | role test |
| Secrets | identities that need a secret | Key Vault Secrets User (RBAC); Reader alone reads no values; vault administration is a separate control-plane role | one vault | all | policy (EM08-83) |
| Trace collector | Exchange role assignment | the role entries that hold `Get-MessageTraceV2`, resolved in the tenant | tenant trace, aggregates only | pre-period | EM05-Q06, EM08-Q16 |
| Deployment | OIDC federated identity | deploy rights on the resource group only | resource group | deploy | pipeline |
| Archive, MRM and PST policy | Exchange IT administrator, just-in-time | Exchange Online PowerShell, with the Mail Recipients role where applicable | template mailboxes; OWA mailbox policy | – | change record (EM08-54) |

---

## Appendix C. Architecture decision records

Format: short MADR. ADR-001 to ADR-010 were proposed by Reviewer B in EM02 and accepted at Gate A. ADR-011 and ADR-012 came with Design v1 and were revised in v2 after EM07 and EM08. ADR-013 and ADR-014 came with v2. In v3, ADR-010 is confirmed, ADR-014 is revised and ADR-015 is added.

**ADR-001 · System of record: Azure SQL.**

- **Context:** the outbox, the journal and the lease must commit with the decision, and the action key needs a real uniqueness constraint.
- **Decision:**
  - Azure SQL, serverless or the smallest provisioned tier, in Kinward Freight's region (T23)
  - SQLite behind the same port for the offline demo
  - concurrency tests in CI also against SQL Server in a container
- **Consequences:** one transaction for decision and action rows. The webhook stays off SQL because of resume latency (F25).
- **Rejected:** Table Storage (no cross-partition transaction); Cosmos DB (a scale the pilot does not have).

**ADR-002 · Shape of the action key (revised).**

- **Context:** the key decides whether a customer is mailed twice.
- **Decision:**
  - effect, namespaced business ID with fact identity, target instance, window ID
  - a canonical tuple in UTF-8 with length-prefixed fields, built by one code path
  - the primary key is the SHA-256 of the tuple, because Azure SQL caps a key at 900 bytes (F48); the tuple is stored and compared on every insert
  - a UUIDv5 only as a label
  - `window_id = none` for critical effects
  - category effects name work item, wait cycle and code; List revisions and quote reminder days have their own keys (ADR-013)
- **Consequences:** a wording fix resends nothing; a new fact acts once; a failover is not a second effect; a hash collision is an incident, never a merge.
- **Rejected:** a tuple with rule version or payload hash; a timestamp as window; the raw tuple as primary key.

**ADR-003 · Where a run lives (revised).**

- **Context:** delta and the sweeps must survive being killed.
- **Decision:**
  - Flex Consumption with managed package deployment (F45)
  - one delta page per unit of work, checkpointed
  - the webhook returns at once and keeps one always-ready instance
  - a timer wakes mailboxes through the same session
  - the scorecard timer sweeps in UTC and computes local time in code
  - no Durable Functions
- **Consequences:** resumable at page granularity; the always-ready instance is a fixed pilot cost. Container Apps Jobs are considered only for long PST inventory runs.
- **Rejected:** one long function per mailbox; Durable Functions as a second state machine; `WEBSITE_RUN_FROM_PACKAGE` or `WEBSITE_TIME_ZONE` on Flex.

**ADR-004 · Queue (revised).**

- **Context:** order per mailbox is required, and two consumers on one folder must not happen.
- **Decision:** Service Bus Standard, sessions keyed by a pseudonymous mailbox code, peek-lock, duplicate detection on.
  - A session lock orders work but fences nothing (F46); SQL leases and fencing stay.
  - The action key stays authoritative.
  - Service Bus Premium only if private endpoints are mandatory (T21, F24).
- **Rejected:** Storage Queues plus a lease, which cannot express a session.

**ADR-005 · How we call Graph (revised).**

- **Decision:**
  - an own thin client on `httpx`
  - `Prefer: IdType="ImmutableId"` is mandatory on Outlook item requests and subscriptions; it does not apply to List or SharePoint IDs (EM08-73)
  - IDs are compared case-sensitively
  - no POST retry; throttling with `Retry-After`; redaction built in
  - a spike may overturn this in favor of the SDK
- **Consequences:** full control over retries and logs; the client is ours to maintain.

**ADR-006 · Classifier in the pilot.**

- **Decision:** the port and `classifier_none`; no model client in the pilot build.
- **Consequences:** the residue after rules is `unclear`, which a person sees anyway. A model is revisited only with a privacy approval (T4) and a measured residue.

**ADR-007 · First visible effect (revised).**

- **Decision:**
  - added categories (L1)
  - drafts (L2) only if the token is written in the creating call and survives the send routes (EM05-Q03, EM08-Q14); otherwise a lost response means `outcome_unknown` and no second draft
  - moves (L3) only after a clean shadow run, with a reversal that reads `parentFolderId` first
- **Rejected:** moving noise in week one, which fails while read state is a non-signal (F20); report only, which shows people nothing (M22).

**ADR-008 · Two contracts.**

- **Decision:** `event.v1` for CargoWise step facts, aligned with Annex D and marked PROPOSAL; `workitem.v1` for mail, which never leaves the tenant. A mail is never mapped to a step event. Both schemas check structure; semantics live in the loader and the domain layer.

**ADR-009 · What the scorecard may say (revised).**

- **Decision:** counts, rates, freshness and a pre-registered rule. Comparisons use one definition on both sides: the `shadow` weeks and a comparison mailbox in `report`. Message Trace serves only for transport volume.
- **Consequences:** "reduced" only when the charter's bar is met and the pre-trends were parallel; no causal claim on stale data, which the contract enforces.

**ADR-010 · Language and Unicode profile (revised).**

- **Decision:**
  - Python 3.13, with expected end of support on Functions in October 2029 (F23); versions pinned and the build verified in the region
  - normalization and categories from Python's Unicode 15.1.0 (F49), confusables from TR39 for Unicode 18.0.0 (F27): a mixed profile, recorded and tested at the seam
- **Confirmed** (Gandolfi Insight, November 28, 2026): the reference stays Python 3.13. A later port, for example to C# on .NET, ports the behavior, not the lines, with the Python package as the oracle. `PORTING.md` in the package says how; the contracts, Appendix D, the release gates and this design stay valid for any port.
- **Consequences:** revisit if a required library lacks 3.13 wheels, or when Python's Unicode data catches up.

**ADR-011 · Default inbox per role as code (revised).**

- **Context:**
  - clerks build private structures that nobody else can use during absence and that no system can learn (ENT24)
  - IN8 needs fixed targets to be measured in shadow
- **Decision:**
  - templates per role as versioned data (`template.v1`)
  - in the pilot only on registered shared mailboxes, one template per mailbox, with the desk's client list
  - one folder per client, without a collective folder (F40)
  - a folder's identity is its action key in an extended property, written in the creating call (F39); rank is only a display prefix, renamed through a mapping
  - master categories are reconciled by their unique, fixed names, in shadow until T25 (F38)
  - a just-in-time provisioning identity; dry run, then apply
  - never delete; a weekly drift report that never corrects
  - folders and moves only in L3; categories in L1
  - `99 Personal` is outside the system
- **Consequences:** one map per role; the share of correct targets is measurable before any move; needs the client assignment from CargoWise (W21).
- **Rejected:** personal structures only; per-user Power Automate flows; a collective folder for small clients; folder identity by name.

**ADR-012 · Archive by age; no new PST files (revised).**

- **Context:**
  - PST data sits outside Exchange retention and eDiscovery (F33)
  - while eDocs writes are off, the mailbox copy is the only copy of the record, and Graph cannot read archives (F1)
  - only Exchange retention tags move mail to the archive (F43)
- **Decision:**
  - the Exchange Online archive for every template mailbox
  - no tag shorter than 730 days on pilot mailboxes while eDocs writes are off; that is the default policy (F31)
  - 365 days only after eDocs holds the record, in a new MRM policy assigned per approved mailbox, as a counted migration
  - folder exceptions only through personal tags
  - no new PST files: `DisablePST` and `PSTDisableGrow` plus the ADMX controls in classic Outlook, `OutlookDataFile` in new Outlook (F50)
  - existing PSTs inventoried now and imported later through Purview (F29), with a dated hold release
- **Consequences:** archived mail is searchable online only (F37); auto-expanding archiving cannot be undone (F44); license and policy state per mailbox are checked at T24 and EM08-Q05.
- **Rejected:** PSTs triggered by size, as in 1 GB or 2.5 GB; keeping everything in the primary mailbox; a 12-month tag before eDocs.

**ADR-013 · Projections as revisions (new).**

- **Context:** categories and the List show a state that changes. One key per item would freeze it (EM07 G-B02).
- **Decision:**
  - a category effect is keyed by work item, wait cycle and code; a change is a remove plus a set
  - V2 writes only its own share of a message's categories and keeps every other label (EM08-72)
  - a List item is created once per work item; later changes are numbered revisions, written only if the item is unchanged since the last read
- **Consequences:** a living projection without duplicate effects; at most one waiting category per message.
- **Rejected:** one upsert key per item; overwriting the whole categories collection.

**ADR-014 · Byte access for identity (revised).**

- **Context:** identity sometimes needs a hash of attachments, Graph's attachment metadata has none (EM08-61), and V2.0 never interprets attachment contents. A later forward can link only to an original whose attachment hashes are known (U13).
- **Decision:**
  - bytes are read only to compute a hash; every attachment is hashed on receipt, for a missing Message-ID and for a forward that may come later (revised in v3)
  - they are read in memory within the byte cap, hashed, never parsed and never stored
  - the normalized Internet-Message-ID is stored in a protected column, so a person can find an archived copy
- **Consequences:** a small, bounded read path that tests can see; no content in logs or storage; a hash per attachment of every captured message.
- **Rejected:** downloading attachments for later; trusting declared sizes; hashing only when identity needs it, which leaves a later forward without an original to match (Design v2).

**ADR-015 · The schemas stay the contract; pydantic mirrors them (new, accepted in EM09).**

- **Context:** Design v2 planned to generate the schemas from pydantic models. Pydantic cannot export the conditionals (`if`, `then`) that the contracts rely on, and the published schemas are what another language reads.
- **Decision:**
  - the hand-written JSON Schemas of Appendix D stay the contract
  - pydantic models implement the same rules as validators, plus the domain checks
  - tests fail if field names, required fields or enum values drift; every example passes both paths, and every rejecting case of Appendix D is rejected by both, by the intended layer and for the intended reason
  - both layers read patterns as ECMA-262 and dates by one RFC 3339 profile (C-04)
- **Consequences:** two implementations of each rule, kept equal by tests; a port reads the schemas, not the Python models.
- **Rejected:** schemas generated from code; the models as the only contract.

---

---

## Appendix D. Contracts

The nine schemas are in the separate file `L02_Technical_Design_v3_Appendix_D_Contracts_r6.md`, revision 6 of the `*.v1` contracts, built by `build_contracts_v6.py`, which is published beside it with its validation report.

- **The validation record** was made by the published script and repeated by the package:
  - every schema is valid and carries `x-revision: 6`
  - 14 MODEL examples pass both the schema and the domain checks
  - 114 rejecting cases are rejected, each by the intended layer and for the intended reason; 65 of them also by the pydantic mirror (ADR-015)
  - the realism read model and corpus fit their contracts (EM03, 200 of 200 messages); the holdout is checked by script for format only
- **Revisions since Design v2:**

| Revision | Main changes | Source |
|---|---|---|
| 3 | phone closure; client tiers A to E; no validity default and the reason `quote_validity_missing`; a linked item needs clean evidence; a wait needs its deadline; keys without the template version; a business ID per effect; canonical zones; keys in NFC | ENT25 to ENT27, EM09, C-01 |
| 4 | `matched_jobs`; a job number resolves only to itself; phone transition and closure only together; child folders keyed by purpose; Teams posts per work item; reminder days 1 to 364 | EM11 |
| 5 | the reminder before the validity end; the reason `security_verdict`; the revision stamp corrected | ENT28, O10, C-03 |
| 6 | patterns read as ECMA-262; business IDs as printable ASCII; one RFC 3339 profile in both layers | C-04 |

- **Guarantees:** for each contract, the file says what the schema guarantees and what it leaves to domain validators and the runtime.
- **U16 changed no schema.** `-00:00` was always valid RFC 3339; the zone comes from the caller (section 3.2).

---

## Appendix E. Open questions

The column «Needed for» names the gate or step each answer clears, as proposed in section 6.3 and Paper v2, Appendix A. Until an answer is in, the step it clears stays off. The EM10 questions sharpen the questions they stand beside; EM10-Q13 and EM10-Q14 are new.

### E.1 Blocking the pilot

| ID | To | Question | Needed for |
|---|---|---|---|
| W2, W2a, EM08-Q11, EM10-Q02 | CargoWise administrator, WiseTech | read access to milestones, document status, missing documents and the proposed read-model fields; the export definition with control file, and who supplies and reconciles it; whether times without an offset are branch time (U16); a test environment | P1; critical path |
| W6 | CargoWise administrator | job numbers and reference fields in Houston, including the HBL and MBL grammars (EM07-U7, O7) | P1 |
| W8, EM10-Q01 | CargoWise administrator | which notices go to whom today, shown in the licensed build, and whether CargoWise suppresses a repeated notice for the same fact | the notification matrix |
| W10, EM10-Q03 | WiseTech | identity and authentication for eAdaptor Next; which message types give fresh job facts without write access | open: the owners decide which gate it belongs to |
| W16, EM08-Q20, EM10-Q04 | WiseTech, IT | licensed and active features, Microsoft and CargoWise, including the visibility platform today; whether a vendor can show an auditable owner, follow-up and closure workflow for a shared mailbox | P1 |
| T1, EM08-Q05, EM10-Q11 | IT | licenses; archive and auto-expanding state, MRM policy and holds per mailbox | P1 |
| T2, EM10-Q09 | IT | pilot mailboxes; sent-item copies for Send As and Send on Behalf, set and read back, without a duplicate from legacy client settings | P1 |
| T3, EM08-Q01, EM10-Q19 | IT | the RBAC test: broad Entra grants removed, then real allowed and denied calls per identity after propagation; the comparison mailbox scoped for read-only capture | P1; critical path |
| T5, EM08-Q17, EM10-Q12 | IT, compliance | retention per record class, legal entity, regulated role and trigger; holds; any applicability of the published broker amendment, which this design did not check | P1 |
| T7 | IT, operations | languages, subject conventions, business hours | P1 |
| T8 | IT | the visibility platform today | P1 |
| T9, EM08-Q04 | IT | existing rules, flows, connector policies and forwarding exceptions on the pilot paths | P1 |
| T10 | IT | monitoring and on-call | P1 |
| T11, EM10-Q18 | branch manager | scorecard recipients, the comparison mailbox, the minimum group and cell sizes; the charter's threshold, duration and coverage | P1, in the charter |
| T12 | IT | synthetic acceptance messages for capture and IDs | P1 |
| T16, EM08-Q18 | data protection | permitted measurement data; whether to sample human handling | P1 |
| T20, EM10-Q05 | operations | owners and phone directory for high-risk cases; who receives urgent cases when a mailbox returns to manual work | P4 |
| EM08-Q09, EM10-Q21 | Azure platform owner | the pinned Python 3.13 Flex package with session-enabled Service Bus under scale-out, lock loss, retry and restart; region, Functions extension version and scale settings | P1 |
| EM10-Q13 | branch manager, operations lead, IT, data protection | who stops and restarts the visible stage, who owns each manual queue after a freeze, which effects IT pauses or reverses, and which evidence is reviewed before resuming | P4 |
| O12 | Kinward Freight HOU-01 | Houston's holidays for the branch calendar; until then a holiday counts as a business day | P1 |

### E.2 Not blocking, with the step each one gates

| ID | To | Question | Gates |
|---|---|---|---|
| W3, EM08-Q13, EM10-Q07 | WiseTech | the supported eDocs interface: list, attach, hash and token correlation, retention, hold, reversal | any eDocs write |
| W4 | CargoWise administrator | the CargoWise task at the job as the target for the work list | – |
| W13, EM05-Q05, EM08-Q10, EM10-Q06 | WiseTech | SARA for Houston Forwarding: approval of every request and reminder, matching, stable IDs visible in sent items (EM07-U6), status export, terms | delegating outbound follow-up |
| W20 | CargoWise administrator | verified phone numbers per organization, including every possible sender of a high-risk mail (EM07-U5) | high-risk closure |
| W21, EM10-Q10 | CargoWise administrator, desk lead | which desk and person serve which clients; whether the tier is a CargoWise field; how fresh the assignment is (EM07-U8); the volume measure for the tiers: jobs, TEU or gross profit (ENT26); ties, zero volume, override authority and the floor in the fastest waiting tier | template apply |
| W22, EM10-Q15 | WiseTech | quotes with status and validity, readable; how missing or amended values look; which local time defines the expiry | the quote cycle; until then every quote goes to the review list (ENT27) |
| T4 | data protection | approval for any later classification by a model | – |
| T21 | IT | private endpoints mandatory? | – |
| T22 | IT | GitHub or Azure DevOps | – |
| T23 | IT | region for Azure SQL | – |
| T24, EM08-Q06, EM08-Q07, EM10-Q11 | IT, compliance | archive licensed and active; whether compliance accepts no tag under 730 days until eDocs (EM07-U9); PST controls in classic and new Outlook; who approves an irreversible archive expansion | archive and PST changes |
| T25, EM08-Q02 | IT, tenant test | master categories reconcile uniquely; they display alike across clients; concurrent edits keep other labels (EM07-U1) | L1 |
| T26 | IT, tenant test | a second child folder with the same display name: rejected, and with which answer (EM07-U2) | L3 |
| T27 | IT, compliance | Purview retention and an MRM move tag on the same mailbox (EM07-U10) | any tag change |
| T28, EM08-Q15, EM10-Q05 | IT, Exchange security | the `Authentication-Results` boundary; which copy of it and of `X-Forefront-Antispam-Report` is topmost in the stored MIME, also for journal and connector mail; whether Exchange writes a space after `CAT:`; whether the tenant's own top header can carry a second `dmarc=` in a comment; which quarantine dispositions are excluded from capture | trust-based routing |
| EM05-Q01 | Teams owner | a reconcilable adapter for posts | Teams posts |
| EM05-Q02, EM08-Q08, EM10-Q17 | SharePoint owner | the unique List column under simultaneous creates (EM07-U3); the redacted error responses; `Sites.Selected` denies outside the grant | the List projection |
| EM05-Q03, EM08-Q14, EM10-Q09 | Exchange owner | the draft token on creation and its survival across clients, send routes and the service mailbox (EM07-U4); where a clerk finds the draft | L2, scorecard send |
| EM05-Q04, EM08-Q22 | Exchange owner | read-state propagation, documented as a non-signal | client acceptance |
| EM05-Q06, EM08-Q16, EM10-Q16 | Exchange, reporting, privacy | trace coverage and continuation for both populations; local-day boundaries; subjects and addresses discarded before any durable output | baseline sign-off |
| EM08-Q03 | Exchange owner | flags with start and due date on the deployed clients | flags after the pilot |
| EM08-Q12, EM10-Q08, EM10-Q20 | WiseTech, finance | Invoice Processing Portal duplicate handling across channels, entities, credit notes and corrections; Document Management Portal mail intake in the licensed build | the invoice stage |
| EM08-Q19, EM10-Q17 | SharePoint, Teams and Azure owners | the per-week scorecard path, library versioning, tab rendering, the UTC sweep and catch-up | production scorecard |
| EM08-Q21 | CargoWise reference data, standards | the ISO 6346 edition and authoritative test vectors (O6) | recognizer acceptance |
| EM10-Q14 | Exchange owner, EWS application owners | the tenant's EWS phase and allow list now; apps and scripts still on EWS; a shown replacement for each critical workflow before final disablement | the EWS inventory (section 4.4) |
| O14 | Kinward Freight | whether Kinward Freight's own signature or disclaimer contains a high-risk phrase; Gandolfi Insight's assessment: no; the realism corpus in C6 confirms it | the scan of unseen quoted lines |

### E.3 Open points of the code reviews (U1 to U16)

| ID | Question | Answer in v3 | Where |
|---|---|---|---|
| U1 | Does a passed client reply target change the state? | no; the item stays `waiting_on_us`; `OD` and the desk lead follow from `due_at` | 2A.10 |
| U2 | Does a folded character outside the token block the link? | no; only the token that needed folding goes to review | 2A.7 |
| U3 | May a person confirm directly from `waiting_on_them`? | yes; the fact table rules, and the state diagram has the edge | 2A.10 |
| U4 | May the read model close a pending review of an attachment? | yes, when CargoWise shows exactly the requested document | 2A.10 |
| U5 | May a high-risk item suggest a job? | only on the strict path | 2A.7 |
| U6 | NFKC for linking, or the TR39 skeleton? | recognition maps only characters outside ASCII; the case-folded skeleton compares domains | 2A.5, 2A.9 |
| U7 | Business IDs and windows for the other effects | each effect has a pattern; only scorecard effects carry a window | 3.3 |
| U8 | Does a reference without a match block the link? | only a job number without a match | 2A.7 |
| U9 | Teams posts per work item | yes, `workitem:{uuid}\|post:{n}` | 3.3 |
| U10 | Keys into area 99? | none; area 99 has no managed subfolders | 2B.1 |
| U11 | A review reason for a forward without a known original | `unsplittable` in the pilot; a reason of its own needs a contract revision and is decided after the C6 measurement | 2A.4 |
| U12 | Do quoted tokens count for «every other resolved token»? | yes; a quoted other job sends the message to review, and the quoted job never links; measured in C6 | 2A.7 |
| U13 | Hash every attachment on receipt? | yes, in memory and within the cap; ADR-014 revised | 2A.6, ADR-014 |
| U14 | Hiding that V2 does not evaluate: selectors, white on white, text outside the visible area | a hiding stylesheet stops automatic links; the rest is measured on the realism corpus in C6 | 2A.5 |
| U15 | Reasons of their own for disagreeing alternatives and hiding stylesheets | `unsplittable` in the pilot; decided with U11 after C6 | 2A.5 |
| U16 | A time written with `-00:00` | read in the branch zone of its record, refused without one (Gandolfi Insight) | 3.2, 5.5 |

### E.4 Open items of the package (O1 to O14)

| ID | Item | Status |
|---|---|---|
| O1 to O3, O5, O8 | hypothesis, branch coverage, mutation score, the pinned Unicode file, type stubs | closed in C1 v3 and v4; gates since then |
| O4 | `uv.lock` with hashes, SBOM, pip-audit, gitleaks, bandit | open; C5 |
| O6 | the ISO 6346 edition and authority test vectors | open; EM08-Q21 |
| O7 | Houston's job number grammar | open; W6 |
| O9 | reminders for short and long quotes | closed by ENT28 |
| O10 | a review reason for the security verdict at the door | closed in C2: `security_verdict` |
| O11 | the pydantic mirror of `readmodel.v1` | open; C3 |
| O12 | branch holidays | open; Kinward Freight HOU-01 (E.1) |
| O13 | a test that the package reads neither the clock nor a random source | closed in C2 v2, widened in C2 v3 (EM13 G-F16) |
| O14 | high-risk phrases in Kinward Freight's own signature or disclaimer | Gandolfi Insight: none, his assessment; C6 confirms |

---

## Appendix F. Glossary

| Term | Meaning |
|---|---|
| Work item | the single record for one message, however many mailboxes it reached |
| Delivery | one copy of a message in one mailbox; effects target deliveries |
| Action key | the identity of an external effect: effect, business ID with fact identity, target instance, window; stored as a tuple and keyed by its SHA-256 |
| Fence, generation | the monotonic lease counter that stops a stale runner from acting |
| Successor | a dispatcher that takes over a row after its predecessor's lease expired; it only reads, except for targets safe to call twice |
| Decisive read | a read of the target that proves an effect present or absent; anything else is inconclusive |
| `outcome_unknown` | an effect whose result could not be established; blocks further attempts until a person decides |
| Projection | a visible copy of SQL's state, such as a category or a List item, written as revisions |
| Review list | the list of items a person must decide, each with a reason, owner, deadline and age |
| Fail-open | when the review list is overdue, the system stops visible effects and the normal inbox takes over |
| Freeze | stopping one mailbox without a deployment |
| Read model | the snapshot of CargoWise facts V2 decides against |
| Control file | the row counts, hash and export time that accompany an export |
| Evidence levels E1 to E3 | thread, new part, subject; only a job number at E2 links automatically |
| Strict link rule | the automatic link: a job number in the new part names exactly one job, and every other token agrees |
| Party-corroborated profile | the second linking profile, shadow only: a container, AWB or PO in the new part, and a sender organization that is a party of the job |
| High-risk scan | the first check on every message: bank or payment route, urgent release, address or consignee change, a foreign `Reply-To` or sender domain, a lookalike domain |
| Ordered fact function | the one function that applies facts to a work item; never-close facts outrank closing facts |
| Template | a default inbox per role, as versioned data |
| Drift | the difference between a mailbox and its template, reported weekly |
| MRM tag | an Exchange retention tag: a default policy tag for a mailbox, a retention policy tag for a default folder, or a personal tag; only the first and the last can move mail to the archive |
| Mixed Unicode profile | Python's Unicode 15.1.0 for normalization, plus TR39 confusables for Unicode 18.0.0 |
| Realism corpus, holdout | Reviewer A's 200 messages for regression; Reviewer B's 100 sealed messages, measured once for acceptance |
| Rule of three | zero errors in n independent cases bound the true rate at 1 − 0.05^(1/n), about 3/n, with 95% confidence |
| Client tier | A to E by the Pareto share of the desk's volume; a display prefix of the client folder and the driver of reply targets (ENT26) |
| Security verdict | the spam and phishing verdict read at the door from the topmost `X-Forefront-Antispam-Report`; the only source of `noise_spam_phish` (O10) |
| Unsplittable | a message V2 cannot cut safely into new part and quote: a marker inside a line, disagreeing alternatives, a hiding stylesheet, a prepared language, a forward without a known original; it goes to the review list |
| Hidden HTML | text an HTML part hides from a reader; scanned for high risk, never read for references |
| Thread memory | the earlier messages of a thread that V2 has seen, sent and received; the basis for provenance and for what counts as real quoted history |
| `matched_jobs` | every job a reference matched; a linked job must be among them |
| Portable reading | patterns read as ECMA-262 and dates by one RFC 3339 profile, the same in every layer and every language (C-04) |
| Release gate | a named test that must pass before any release; 17 for the receiving end |
| Mutation score | the share of deliberate code changes (mutants) that the tests detect: MS = (K + T) / (N − E), with equivalent mutants listed and explained |

---

## Appendix G. Fact sheet (F1 to F53)

Every fact was checked against a primary source on November 28, 2026: F1 to F37 in EM08, F38 to F51 in EM08 or by Reviewer C's spot check, and the changes of Fact sheet v2 in the paper's fact check EM10, with Reviewer C's own check of each source. Live documentation changes; the date is the retrieval date, not a release date. «Corrected» and «restated» mark facts a fact check changed; «new» marks one added. Since v2, F8 and F16 are corrected, F7 and F36 restated, and F52 and F53 new. The table is Fact sheet EN v2, in US spelling.

| ID | Fact | Status | Change | Sources | Used in |
|---|---|---|---|---|---|
| F1 | The Outlook mail API in Microsoft Graph cannot read in-place archive mailboxes. The separate mailbox import and export API has a different scope. | `DOCUMENTED` | – | [Outlook mail REST API](https://learn.microsoft.com/en-us/graph/api/resources/mail-api-overview?view=graph-rest-1.0) | 2B.6, 4.2, ADR-012 |
| F2 | eAdaptor Next is WiseTech's REST-based successor to the SOAP eAdaptor; the flyer names HTTP and XML inbound and REST outbound. It does not establish arbitrary job-query endpoints. | `DOCUMENTED` | – | [eAdaptor Next product flyer](https://cdn.intelligencebank.com/au/share/9yK3/34JB/RNw8VR/original/eAdaptor%2BNext) | 1.2, 3.1 |
| F3 | eAdaptor Next supports OAuth 2.0 in both directions and certificate authentication inbound. The JWT profile for Kinward Freight is open. | `DOCUMENTED / OPEN` | – | [eAdaptor Next product flyer](https://cdn.intelligencebank.com/au/share/9yK3/34JB/RNw8VR/original/eAdaptor%2BNext) | 1.2, 3.1, W10 |
| F4 | The Invoice Processing Portal takes invoices by mail, upload and EDI, extracts, matches and approves them, and can post straight through when configured. Cross-channel duplicate handling is open. | `DOCUMENTED / OPEN` | – | [Invoice Processing Portal flyer](https://cdn.intelligencebank.com/au/share/9yK3/34JB/lo3zZG/original/Invoice%2BProcessing%2BPortal%2BFlyer) | 2.4, EM08-Q12 |
| F5 | The Customer Ticket Portal uses eDocs and eConversations; Neo shows conversations per shipment. | `DOCUMENTED` | – | [Customer Ticket Portal](https://www.cargowise.com/solutions/cargowise-enterprise/customer-ticket-portal/); [CargoWise Neo](https://www.cargowise.com/solutions/cargowise-neo/) | 1.2 |
| F6 | A vendor case study of a visibility platform at a forwarder names 40 internal and 90 external users; its testimonial is dated March 27, 2023. Historical only, not used for sizing; today's use is open. | `DOCUMENTED / OPEN` | – | vendor case study and video testimonial, references withheld | T8, EM08-Q20 |
| F7 | Microsoft began retiring EWS in Exchange Online on October 1, 2026, in phases: tenants that had not chosen an allow list are switched to `EWSEnabled=False` as the deployment rolls out, tenant by tenant. The tenant-level allow list `EWSAllowedAppIDs` keeps approved apps working temporarily. Full retirement begins April 1, 2027. | `DOCUMENTED` | restated (EM08-07, EM10-40) | [Exchange Online EWS, Your Time is Almost Up](https://techcommunity.microsoft.com/blog/exchange/exchange-online-ews-your-time-is-almost-up/4492361); [Introducing EWSAllowedAppIDs](https://techcommunity.microsoft.com/blog/exchange/introducing-ewsallowedappids-preparing-final-phase-ews-retirement/4529471); [Deprecation of EWS in Exchange Online](https://learn.microsoft.com/en-us/exchange/clients-and-mobile-in-exchange-online/deprecation-of-ews-exchange-online) | 4.4 |
| F8 | RBAC for Applications grants in Exchange Online are additive to Microsoft Entra grants: the effective permission is the union of both, so an unscoped Entra `Mail.Read` grant defeats a scoped Exchange role and must be removed. Changes to app permissions are cached for 30 minutes to two hours. The test cmdlet bypasses that cache and excludes Entra grants, so acceptance uses real Graph calls. | `DOCUMENTED` | corrected (EM10-55) | [RBAC for Applications in Exchange Online](https://learn.microsoft.com/en-us/exchange/permissions-exo/application-rbac) (page updated Aug. 21, 2026) | 0.6, 5.10, Appendix B |
| F9 | The Graph mailbox import and export API has been generally available for primary and shared mailboxes since May 7, 2026. For archives it is beta only, not a production contract. | `DOCUMENTED` | – | [Mailbox import/export GA announcement](https://devblogs.microsoft.com/microsoft365dev/announcing-general-availability-of-the-mailbox-import-and-export-microsoft-graph-apis/); [Mailbox import/export overview](https://learn.microsoft.com/en-us/graph/api/resources/mailbox-import-export-api-overview?view=graph-rest-1.0); [Mailbox import/export overview](https://learn.microsoft.com/en-us/graph/api/resources/mailbox-import-export-api-overview?view=graph-rest-beta) | 4.2 |
| F10 | Graph limits for Outlook resources: 10,000 requests in 10 minutes and four concurrent requests per app and mailbox, plus an upload limit. These are request budgets, not message throughput. | `DOCUMENTED` | – | [Service-specific throttling limits, Outlook section](https://learn.microsoft.com/en-us/graph/throttling-limits) | 2A.6, 3.6, config.v1 |
| F11 | Message subscriptions last at most 10,080 minutes (1,440 with resource data). Lifecycle notifications include `missed`, `subscriptionRemoved` and `reauthorizationRequired`. | `DOCUMENTED` | – | [subscription resource](https://learn.microsoft.com/en-us/graph/api/resources/subscription?view=graph-rest-1.0); [Change notification lifecycle events](https://learn.microsoft.com/en-us/graph/change-notifications-lifecycle-events) | 2A.3 |
| F12 | Immutable IDs stay stable when an item moves within one mailbox, not across mailboxes. IDs are case-sensitive; the preference is set per request, subscriptions included. | `DOCUMENTED` | – | [Immutable Outlook identifiers](https://learn.microsoft.com/en-us/graph/outlook-immutable-id) | 2A.3, ADR-005 |
| F13 | An expired delta token returns `syncStateNotFound` or 410 and requires a full resynchronization. For Outlook, the token lifetime depends on the cache, not on a fixed number of days. | `DOCUMENTED` | – | [Delta query overview](https://learn.microsoft.com/en-us/graph/delta-query-overview) | 2A.3 |
| F14 | Mail flow rules: 300 per tenant, 8 KB per rule. In test mode a rule evaluates its conditions without its normal actions; incident reports and policy tips can still be visible. | `DOCUMENTED` | – | [Exchange Online limits](https://learn.microsoft.com/en-us/office365/servicedescriptions/exchange-online-service-description/exchange-online-limits); [Test mail flow rules](https://learn.microsoft.com/en-us/exchange/security-and-compliance/mail-flow-rules/test-mail-flow-rules) | 2.1 |
| F15 | Send As from a shared mailbox keeps the sent copy only with the sender, unless `MessageCopyForSentAsEnabled` is set; Send on Behalf needs `MessageCopyForSendOnBehalfEnabled`. | `DOCUMENTED` | – | [Shared mailbox sent-item copies](https://learn.microsoft.com/en-us/troubleshoot/exchange/user-and-shared-mailboxes/sent-mail-is-not-saved) | 2.2 |
| F16 | Message trace looks back 90 days, at most 10 days per query. Results show the received time, sender, recipient, the first 256 characters of the subject and the delivery status, not the body. `Get-MessageTraceV2` returns 1,000 rows by default and 5,000 at most, allows 100 queries in five minutes per tenant and gives times in UTC. | `DOCUMENTED` | corrected (EM10-46) | [Get-MessageTraceV2](https://learn.microsoft.com/en-us/powershell/module/exchangepowershell/get-messagetracev2?view=exchange-ps); [New message trace in the Exchange admin center](https://learn.microsoft.com/en-us/exchange/monitoring/trace-an-email-message/new-message-trace) (page updated Sept. 16, 2026); [Message trace in the Exchange admin center](https://learn.microsoft.com/en-us/exchange/monitoring/trace-an-email-message/message-trace-modern-eac) | 6.2 |
| F17 | Teams channel posts: the documented create contract has no caller-supplied deduplication key, and listing channel messages supports `$top` and `$expand`, not `$filter` or `$search`. | `DOCUMENTED` | corrected (EM08-17) | [Send chatMessage](https://learn.microsoft.com/en-us/graph/api/chatmessage-post?view=graph-rest-1.0); [List channel messages](https://learn.microsoft.com/en-us/graph/api/channel-list-messages?view=graph-rest-1.0) | 1.5, 3.4 |
| F18 | Lists: enforcing unique values requires an indexed column and rejects duplicates, case-insensitively. No stable Graph error code for a duplicate is documented. | `DOCUMENTED / OPEN` | – | [columnDefinition](https://learn.microsoft.com/en-us/graph/api/resources/columndefinition?view=graph-rest-1.0); [Create list relationships: Unique columns](https://support.microsoft.com/en-us/sharepoint/lists/data-and-lists/create-list-relationships-by-using-lookup-columns) | 2.3, 3.4 |
| F19 | Single-value extended properties can be created on drafts and filtered; the sent copy can be found through the draft's immutable ID, with possible delay. Whether the property survives every send route is open. | `DOCUMENTED / OPEN` | – | [Outlook extended properties overview](https://learn.microsoft.com/en-us/graph/api/resources/extended-properties-overview?view=graph-rest-1.0); [Get singleValueLegacyExtendedProperty](https://learn.microsoft.com/en-us/graph/api/singlevaluelegacyextendedproperty-get?view=graph-rest-1.0); [Create reply draft](https://learn.microsoft.com/en-us/graph/api/message-createreply?view=graph-rest-1.0) | 2A.11, 3.4 |
| F20 | Read state in a shared mailbox is one server-side flag, not a record per clerk; clients may show it late. | `DOCUMENTED` | – | [message resource](https://learn.microsoft.com/en-us/graph/api/resources/message?view=graph-rest-1.0); [Outlook mail REST API](https://learn.microsoft.com/en-us/graph/api/resources/mail-api-overview?view=graph-rest-1.0) | 2A.10, ADR-007 |
| F21 | SARA: requests start as drafts for approval, auto-approval can be configured, and the agent is reported live. Houston Forwarding, approval of every reminder, status IDs and terms are open. | `DOCUMENTED / OPEN` | – | [AI in the supply chain: closing the information gaps](https://cargowise.com/news/ai-in-the-supply-chain-closing-the-information-gaps-that-delay-customs-clearance/); [CargoWise AI, available agents FAQ](https://www.cargowise.com/ai/) | 1.2, 2A.10 |
| F22 | The Document Management Portal flyer labels mail intake and automatic allocation as in development: a roadmap, not an enabled interface. | `DOCUMENTED` | – | [Document Management Portal flyer](https://cdn.intelligencebank.com/au/share/9yK3/34JB/6rEpd0/original/Document%2BManagement%2BPortal%2B(4)) | 2A, EM08-Q12 |
| F23 | Azure Functions lists Python 3.13 with an expected end of support in October 2029. Expected dates, not a build result. | `DOCUMENTED` | – | [Supported languages in Azure Functions](https://learn.microsoft.com/en-us/azure/azure-functions/supported-languages) | ADR-010 |
| F24 | Service Bus sessions and duplicate detection exist in Standard and Premium; private endpoints need Service Bus Premium. The duplicate window is 10 minutes by default and seven days at most. The Functions trigger supports sessions on Flex. | `DOCUMENTED` | – | [Service Bus message sessions](https://learn.microsoft.com/en-us/azure/service-bus-messaging/message-sessions); [Service Bus duplicate detection](https://learn.microsoft.com/en-us/azure/service-bus-messaging/duplicate-detection); [Service Bus private endpoints](https://learn.microsoft.com/en-us/azure/service-bus-messaging/private-link-service); [Service Bus trigger](https://learn.microsoft.com/en-us/azure/azure-functions/functions-bindings-service-bus-trigger); [FunctionApp.service_bus_queue_trigger](https://learn.microsoft.com/en-us/python/api/azure-functions/azure.functions.functionapp?view=azure-python); [Target-based scaling](https://learn.microsoft.com/en-us/azure/azure-functions/functions-target-based-scaling) | 3.6, ADR-004 |
| F25 | Azure SQL serverless typically needs about a minute to resume after an auto-pause, and the first access can fail with error 40613. Typical behavior, not a guarantee. | `DOCUMENTED` | – | [Serverless auto-pause and auto-resume](https://learn.microsoft.com/en-us/azure/azure-sql/database/serverless-tier-auto-pause-resume?view=azuresql) | 2A.3, 3.6 |
| F26 | Graph webhooks: validation returns the decoded token as plain text within 10 seconds; a notification must be answered within 3 seconds. | `DOCUMENTED` | – | [Receive change notifications through webhooks](https://learn.microsoft.com/en-us/graph/change-notifications-delivery-webhooks) | 2A.3 |
| F27 | Unicode 18.0.0 security data: TR39 revision 34 of August 27, 2026, with its confusables file. | `DOCUMENTED` | – | [Unicode Security Mechanisms](https://www.unicode.org/reports/tr39/tr39-34.html); [confusables.txt](https://www.unicode.org/Public/18.0.0/security/confusables.txt) | 2A.5, 2A.7 |
| F28 | ExchangeOnlineManagement 3.11.1 was published November 11, 2026. From 3.10, the PowerShell 7 branch needs 7.6 or later, while Windows PowerShell 5.1 remains supported. `Get-MessageTraceV2` needs at least 3.7.0. | `DOCUMENTED` | corrected (EM08-28) | [ExchangeOnlineManagement 3.11.1](https://www.powershellgallery.com/packages/ExchangeOnlineManagement/3.11.1); [Exchange Online PowerShell compatibility](https://learn.microsoft.com/en-us/powershell/exchange/exchange-online-powershell-v2?view=exchange-ps); [Message trace in the Exchange admin center](https://learn.microsoft.com/en-us/exchange/monitoring/trace-an-email-message/message-trace-modern-eac) | 5.2, Appendix A |
| F29 | Purview PST import: about 24 GB per day per target mailbox, not guaranteed; files for one mailbox run one after another; items over 150 MB are skipped. The import turns on retention hold without an end, which suspends MRM processing and is not a legal hold. | `DOCUMENTED` | corrected (EM08-29) | [Import organization PST files](https://learn.microsoft.com/en-us/purview/pst-import-overview) | 4.3 |
| F30 | No publicly verified native end-to-end replacement for a shared mailbox as a work queue was found: Focused Inbox excludes shared mailboxes, and Copilot works on them interactively. This does not prove that none exists. | `DOCUMENTED / OPEN` | restated (EM08-30) | [Focused Inbox](https://support.microsoft.com/en-us/outlook/mail/focused-inbox-for-outlook); [Shared/delegated mailboxes with Copilot Chat](https://support.microsoft.com/en-us/outlook/sharing/shared-delegated-mailboxes-copilot-chat-outlook) | 2A, ENT3, EM08-Q20 |
| F31 | The Default MRM Policy's default archive tag moves items after 730 days; its personal tags include one-year and five-year moves and never move. Exchange Online normally assigns this policy to new mailboxes; each mailbox's actual policy must be inspected. | `DOCUMENTED` | corrected (EM08-31) | [Default Retention Policy](https://learn.microsoft.com/en-us/exchange/security-and-compliance/messaging-records-management/default-retention-policy); [Enable archive mailboxes](https://learn.microsoft.com/en-us/purview/enable-archive-mailboxes) | 2B.6, 4.2 |
| F32 | An archive mailbox starts at 100 GB for eligible plans, and auto-expanding archiving is enabled with Exchange Online PowerShell. Capacity is license-dependent (F44). | `DOCUMENTED` | corrected (EM08-32) | [Auto-expanding archiving](https://learn.microsoft.com/en-us/purview/autoexpanding-archiving); [Enable auto-expanding archiving](https://learn.microsoft.com/en-us/purview/enable-autoexpanding-archiving); [About shared mailboxes](https://learn.microsoft.com/en-us/microsoft-365/admin/email/about-shared-mailboxes?view=o365-worldwide) | 2B.6, 4.2 |
| F33 | Exchange retention does not reach PST files. PSTs over LAN or WAN are not supported, apart from a narrow exception for remote desktop session hosts. | `DOCUMENTED` | corrected (EM08-33) | [Deep Sixing PST Files](https://techcommunity.microsoft.com/blog/exchange/deep-sixing-pst-files/603832); [Limits to using PST over LAN/WAN](https://learn.microsoft.com/en-us/troubleshoot/outlook/data-files/limits-using-pst-files-over-lan-wan) | 4.3 |
| F34 | Exchange Online's message size limit is a configurable ceiling of up to 150 MB, not a universal accepted size; client and encoding limits differ. | `DOCUMENTED` | corrected (EM08-34) | [Exchange Online limits](https://learn.microsoft.com/en-us/office365/servicedescriptions/exchange-online-service-description/exchange-online-limits); [Get message and MIME $value](https://learn.microsoft.com/en-us/graph/api/message-get?view=graph-rest-1.0) | 2A.6 |
| F35 | 19 CFR 163.4 generally keeps entry and activity records five years from the entry or activity date, with exceptions. 19 CFR 111.23 sets the broker's record rules, including separate rules and a duty to keep records in U.S. customs territory. | `DOCUMENTED` | corrected (EM08-35) | [19 CFR 163.4](https://www.ecfr.gov/current/title-19/chapter-I/part-163/section-163.4); [19 CFR 111.23](https://www.ecfr.gov/current/title-19/chapter-I/part-111/subpart-C/section-111.23) | 4.1 |
| F36 | 46 CFR 515.33 requires the licensed or registered NVOCC and each licensed ocean freight forwarder to keep orderly, accessible records; its five-year list applies to licensed freight forwarders. | `DOCUMENTED` | restated (EM08-36, EM10-37) | [46 CFR 515.33](https://www.ecfr.gov/current/title-46/chapter-IV/subchapter-B/part-515/subpart-D/section-515.33) | 4.1 |
| F37 | The online archive is not cached on the client, even in Cached Exchange Mode. The ordinary Archive folder in the primary mailbox is a different object. | `DOCUMENTED` | – | [Explore archive mailboxes](https://learn.microsoft.com/en-us/training/modules/explore-archiving-records-management/2-explore-archive-mailboxes-microsoft-365) | 4.2 |
| F38 | Master categories are created with `POST /users/{id}/outlook/masterCategories` and the application permission `MailboxSettings.ReadWrite`. Names are unique in the mailbox and cannot change after creation; only the color can, and colors are the presets `none` and `preset0` to `preset24`. | `DOCUMENTED` | new | [Create Outlook category](https://learn.microsoft.com/en-us/graph/api/outlookuser-post-mastercategories?view=graph-rest-1.0); [outlookCategory resource type](https://learn.microsoft.com/en-us/graph/api/resources/outlookcategory?view=graph-rest-1.0); [RBAC for Applications in Exchange Online](https://learn.microsoft.com/en-us/exchange/permissions-exo/application-rbac) | 2B.2, 3.4, Appendix B |
| F39 | Folders are created with `POST /users/{id}/mailFolders` or `.../childFolders` and the application permission `Mail.ReadWrite`. A `mailFolder` carries single-value extended properties, which can be set in the creating request. | `DOCUMENTED` | new | [Create MailFolder](https://learn.microsoft.com/en-us/graph/api/user-post-mailfolders?view=graph-rest-1.0); [Create child folder](https://learn.microsoft.com/en-us/graph/api/mailfolder-post-childfolders?view=graph-rest-1.0); [Outlook extended properties overview](https://learn.microsoft.com/en-us/graph/api/resources/extended-properties-overview?view=graph-rest-1.0) | 2B.1, 2B.2, 3.4 |
| F40 | Exchange Online allows 10,000 subfolders under one mailbox folder and a folder hierarchy 300 levels deep. | `DOCUMENTED` | new | [Exchange Online limits](https://learn.microsoft.com/en-us/office365/servicedescriptions/exchange-online-service-description/exchange-online-limits) | 2B.1 |
| F41 | Exchange Online allows 250 MIME body parts per message, which also limits the number of attachments, and 30 nested messages. | `DOCUMENTED` | new | [Exchange Online limits](https://learn.microsoft.com/en-us/office365/servicedescriptions/exchange-online-service-description/exchange-online-limits) | 2A.6 |
| F42 | Follow-up flags are set by updating the message, with `Mail.ReadWrite`; a due date requires a start date. | `DOCUMENTED` | new | [Update message](https://learn.microsoft.com/en-us/graph/api/message-update?view=graph-rest-1.0); [followupFlag](https://learn.microsoft.com/en-us/graph/api/resources/followupflag?view=graph-rest-1.0) | 2B.4 |
| F43 | Moves to the archive come from Exchange MRM retention tags: default policy tags and personal tags can move, tags for default folders can only delete, and a shorter default tag overrides folder exceptions. Purview retention policies and labels govern retention and deletion, not moves. | `DOCUMENTED` | new | [Customize an archive/deletion policy](https://learn.microsoft.com/en-us/purview/set-up-an-archive-and-deletion-policy-for-mailboxes); [Default Retention Policy](https://learn.microsoft.com/en-us/exchange/security-and-compliance/messaging-records-management/default-retention-policy); [New-RetentionPolicyTag](https://learn.microsoft.com/en-us/powershell/module/exchangepowershell/new-retentionpolicytag?view=exchange-ps) | 2B.6, 4.2, ADR-012 |
| F44 | Archive capacity depends on the license: since October 2026, specified E5 and Purview licenses get up to 3 TB with auto-expanding archiving, other eligible licenses 1.5 TB. Auto-expanding archiving cannot be switched off once enabled. | `DOCUMENTED` | new | [Auto-expanding archiving](https://learn.microsoft.com/en-us/purview/autoexpanding-archiving); [Enable auto-expanding archiving](https://learn.microsoft.com/en-us/purview/enable-autoexpanding-archiving) | 2B.6, 4.2, 5.8 |
| F45 | Flex Consumption scales to zero unless always-ready instances are configured. It deploys with managed package deployment, not `WEBSITE_RUN_FROM_PACKAGE`, and on Linux it does not support `WEBSITE_TIME_ZONE`. | `DOCUMENTED` | new | [Flex Consumption hosting](https://learn.microsoft.com/en-us/azure/azure-functions/flex-consumption-plan); [Package-based Functions deployment](https://learn.microsoft.com/en-us/azure/azure-functions/deployment-zip-push); [Azure Functions timer trigger](https://learn.microsoft.com/en-us/azure/azure-functions/functions-bindings-timer) | 2A.3, 5.8, 6.4, ADR-003 |
| F46 | A Service Bus session lock belongs to one receiver at a time and expires unless renewed. It fences nothing outside Service Bus. | `DOCUMENTED` | new | [Service Bus message sessions](https://learn.microsoft.com/en-us/azure/service-bus-messaging/message-sessions) | 0.4, 3.6, ADR-004 |
| F47 | Sending a saved draft needs `Mail.Send` and returns 202 Accepted with no body; a sent copy shows submission, not delivery. | `DOCUMENTED` | new | [Send existing draft](https://learn.microsoft.com/en-us/graph/api/message-send?view=graph-rest-1.0) | 3.4, 6.4 |
| F48 | SQL Server and Azure SQL limit a primary key to 900 bytes. | `DOCUMENTED` | new | [Primary and foreign key constraints](https://learn.microsoft.com/en-us/sql/relational-databases/tables/primary-and-foreign-key-constraints?view=sql-server-ver17) | 3.3, ADR-002 |
| F49 | Python 3.13's `unicodedata` module uses Unicode 15.1.0; checked locally with Python 3.13.18. | `DOCUMENTED` | new | [unicodedata](https://docs.python.org/3.13/library/unicodedata.html) | 2A.5, ADR-010 |
| F50 | PST controls: classic Outlook uses the policy values `DisablePST` and `PSTDisableGrow`, plus ADMX settings that switch off manual archiving and AutoArchive. New Outlook uses the mailbox policy setting `OutlookDataFile`, where `Deny` blocks open, import, export and copy. | `DOCUMENTED` | new | [Use a policy to control PST files](https://learn.microsoft.com/en-us/microsoft-365-apps/outlook/configuration/control-pst-use); [Set-OwaMailboxPolicy: OutlookDataFile](https://learn.microsoft.com/en-us/powershell/module/exchangepowershell/set-owamailboxpolicy?view=exchange-ps) | 4.3, ADR-012 |
| F51 | Export control records: OFAC-covered transaction records generally ten years (31 CFR 501.601); EAR records five years from the latest event (15 CFR 762.6). | `DOCUMENTED` | new | [31 CFR 501.601](https://www.ecfr.gov/current/title-31/subtitle-B/chapter-V/part-501/subpart-C/section-501.601); [15 CFR 762.6](https://www.ecfr.gov/current/title-15/subtitle-B/chapter-VII/subchapter-C/part-762/section-762.6) | 4.1 |
| F52 | CargoWise workflow automates tasks, escalations and notifications; workflow schedules and alerts can notify staff and customers when shipment milestones are reached or missed. Houston's configuration and licensing are open. | `DOCUMENTED / OPEN` | new (EM10-03, EM10-64) | [Workflow and productivity](https://www.cargowise.com/solutions/cargowise-enterprise/workflow-and-productivity/); [CargoWise for freight forwarding](https://cargowise.com/solutions/cargowise-forwarding/freight-forwarding) | 1.2, W8 |
| F53 | Rule of three: if no event occurs in n independent trials, the upper limit of the 95% confidence interval for the event rate is about 3/n. For n = 100 the exact one-sided bound is 2.95%, from 1 − 0.05^(1/100), checked by calculation. The bound assumes cases drawn like the population; tuned synthetic messages do not stand in for live mail. | `DOCUMENTED` | new (EM10-52) | [Hanley and Lippman-Hand, If Nothing Goes Wrong, Is Everything All Right?, JAMA 1983;249(13):1743–1745](https://doi.org/10.1001/jama.1983.03330370053031); [Eypasch et al., BMJ 1995;311:619](https://pmc.ncbi.nlm.nih.gov/articles/PMC2550668) | 2A.15 |

---

## Appendix H. Review responses

Every finding of EM07 and EM08 is answered here, with the place in this document where the answer stands.

### H.1 EM07 · Reviewer B, red team of Design v1

All 18 findings accepted; five refined. EM07-U1 to EM07-U10 were Reviewer B's open points; each became a question. They are a different series from U1 to U16 of the code reviews (Appendix E.3).

| ID | Severity | Where | Response |
|---|---|---|---|
| G-B01 | BLOCKER | 3.3, 3.4, 6.4 | Accepted, refined. Only the calling generation retries, once, after a decisive absent read. A successor only reads, except for targets safe to call twice: a category on a message and the scorecard file at its week's path. The scorecard mail is split into draft and send, and V2 sends only after the lost-response test. Folders reconcile by extended property; master categories stay in shadow until T25. |
| G-B02 | BLOCKER | 3.3, 3.4, ADR-013 | Accepted. Category keys name work item, wait cycle and code; W1 to OD is a remove plus a set. List items are created once and then revised only if unchanged. V2 keeps other labels. |
| G-B03 | BLOCKER | 2B.1, 2B.2, ADR-011, template.v1 | Accepted. No collective folder; one folder per client; identity by extended property; rank only a display prefix. Name collisions, a second template and one clerk's list on a team mailbox are rejected. |
| G-B04 | BLOCKER | 2A.5, 2A.7 | Accepted as the default, extended. Strict rule: a job number at E2 names one job, every other token agrees, E1 is absent or agrees, trust passed, no high risk. E1, E3, containers, AWBs, POs, HBLs and MBLs only corroborate. Grammar tokens are compared with the thread at any length, prose from 64 characters. A party-corroborated profile runs in shadow only. |
| G-B05 | BLOCKER | 2A.10, workitem.v1 | Accepted, extended. One ordered fact function; the new state `answered`; `done` only from the requested document in the read model or a person; at most three «not yet» resets; the same closing facts from `escalated`; the SARA boundary. |
| G-B06 | BLOCKER | 2B.6, 4.2, ADR-012 | Accepted. No tag under 730 days while eDocs writes are off; shorter only as a counted migration; the normalized Message-ID in a protected column; a legal-hold flag on quotes; folder exceptions only by personal tags. |
| G-M01 | MAJOR | 2A.9, Appendix A | Accepted, refined. The scan runs first on every message, cannot be switched off and ignores the class. New triggers: address, consignee, `Reply-To`, sender domain. Closure by logged callback; with no verified number, the desk lead verifies another way. `Authentication-Results` only inside the tenant boundary (T28). Lookalikes on the registrable domain, with rules by label length. |
| G-M02 | MAJOR | 2B.5, 3.3, template.v1 | Accepted. Acceptance only by a person or the CargoWise status; a key per reminder day; reminders to the owner only; every reminder before the validity end. |
| G-M03 | MAJOR | 2B.2, Appendix B, template.v1, config.v1 | Accepted. Registered shared mailboxes only in the pilot; a just-in-time identity; sanitized, capped names; area 99 unmanaged. |
| G-M04 | MAJOR | 4.3 | Accepted. A dated hold-release step with a named person; a stable volume ID as the key; overlaps reconciled by Message-ID. |
| G-M05 | MAJOR | 6.2, 6.5, 6.6 | Accepted, holdout sentence refined. Comparisons under one definition: the shadow weeks and a comparison mailbox in `report`. Message Trace only for transport volume; a displacement check; the rule version and the policy hash registered before the run. EM06's first measurement is its only acceptance figure; afterwards it may serve as a regression set. |
| G-M06 | MAJOR | 2A.13, 2A.14, 6.4, scorecard.v1 | Accepted. Suppression, a minimum denominator and no causal claim on stale data are in the contract; IN9 uses the same minimum sizes; the List stores a phone reference, never digits. |
| G-M07 | MAJOR | 2A.3, 2A.6, 2A.12, 3.6, 5.8 | Accepted. One always-ready webhook instance; one clock inequality; a dead letter after two crashes; a tenant budget; the parts cap of 100 below Exchange's 250 (F41); reversal checks `parentFolderId`. |
| G-M08 | MAJOR | 1.3, 1.4, action.v1 | Accepted. CargoWise is the only emitter; `notice.send` is gone; V2 counts notices from the read model; two emitters fail validation; CargoWise's own repeats are W8. |
| G-M09 | MAJOR | Appendix D | Accepted. Conditionals in the schemas, each with a rejecting example; cross-field equality in domain validators. |
| G-N01 | MINOR | 2A.5 | Accepted. Prefixes are removed repeatedly, from a table per language. |
| G-N02 | MINOR | action.v1, scorecard.v1, template.v1 | Accepted. ISO weeks 01 to 53, hours 00 to 23, reminders before the validity end (domain validator). |
| G-N03 | MINOR | 2A.4, 5.8, 5.9 | Accepted. A collision gives two rows with a shared collision ID, both on the review list, and no unique index on the hash alone. The runbook states that `folder.ensure` has no rollback by deletion. |
| EM07-U1 | open point | Appendix E: T25 | Category names are unique and fixed (F38); reconcile by name stays in shadow until T25. |
| EM07-U2 | open point | Appendix E: T26 | Folders reconcile by extended property; the duplicate-name answer still belongs in the test. |
| EM07-U3 | open point | Appendix E: EM05-Q02, EM08-Q08 | Kept as a tenant test before the List projection. |
| EM07-U4 | open point | Appendix E: EM05-Q03, EM08-Q14 | Extended to the scorecard's service mailbox. |
| EM07-U5 | open point | Appendix E: W20 | Extended: every possible sender of a high-risk mail. |
| EM07-U6 | open point | Appendix E: W13, EM05-Q05, EM08-Q10 | Extended: stable IDs visible in sent items. |
| EM07-U7 | open point | 2A.7; Appendix E: W6 | HBL and MBL only corroborate until W6 documents a grammar. |
| EM07-U8 | open point | Appendix E: W21 | Extended with rank and freshness. |
| EM07-U9 | open point | Appendix E: T24 | Extended with compliance's acceptance of the 730-day rule. |
| EM07-U10 | open point | Appendix E: T27 | A new tenant question before any tag change. |

### H.2 EM08 · Reviewer A, fact check of Design v1

108 findings: 49 confirmed, 47 corrected, 12 unconfirmed. None rejected. The 22 follow-up questions EM08-Q01 to EM08-Q22 are in Appendix E.

| ID | Verdict | Where | Response |
|---|---|---|---|
| EM08-01 | confirmed | 4.2, ADR-012, F1 | Retained; names the Outlook mail API. |
| EM08-02 | confirmed | 3.1, F2 | Retained with the flyer's inbound and outbound formats; job queries open (EM08-Q11). |
| EM08-03 | confirmed | 3.1, Appendix E | Retained with the OPEN qualifier; grant, issuer, audience and certificate before any adapter. |
| EM08-04 | confirmed | 2.4, F4 | Retained; no mandatory human approval assumed (EM08-Q12). |
| EM08-05 | confirmed | 1.2 | Retained; Houston entitlement open (W16). |
| EM08-06 | confirmed | Appendix E, F6 | Retained as history; not used for sizing (T8, EM08-Q20). |
| EM08-07 | corrected | 4.4, F7 | Corrected: disabled by default since October 1, 2026, under a phased plan; temporary enablement until April 1, 2027. |
| EM08-08 | confirmed | 0.6, 5.10, Appendix B, F8 | Retained; acceptance by real allowed and denied calls after propagation (EM08-Q01). |
| EM08-09 | confirmed | 4.2, F9 | Retained; the archive beta is no production substitute. |
| EM08-10 | confirmed | 2A.6, 3.6, config.v1 | Retained as request budgets; every identity's calls and the upload limit count; a tenant budget added. |
| EM08-11 | confirmed | 2A.3 | Retained; every subscription with a lifecycle URL; `missed`, `subscriptionRemoved` and `reauthorizationRequired` handled. |
| EM08-12 | confirmed | 2A.3, ADR-005 | Retained; IDs compared case-sensitively; the preference also on subscriptions. |
| EM08-13 | confirmed | 2A.3 | Retained; no fixed token lifetime assumed; deduplication during a full resynchronization. |
| EM08-14 | confirmed | 2.1 | Retained; test-mode rules without incident reports or policy tips; would-be marks never live input. |
| EM08-15 | confirmed | 2.2 | Retained; both settings set and read back; a missing copy is not evidence of no reply. |
| EM08-16 | confirmed | 6.2 | Retained; 5,000 rows requested explicitly; continuation until coverage is proven. |
| EM08-17 | corrected | 1.5, 3.4, F17 | Corrected: no caller-supplied deduplication key; listing supports `$top` and `$expand` only; Teams stays in shadow. |
| EM08-18 | confirmed | 2.3, 3.4 | Retained. |
| EM08-19 | confirmed | 2A.11, 3.4 | Retained; survival across send routes stays open (EM05-Q03, EM08-Q14). |
| EM08-20 | confirmed | 2A.10, ADR-007 | Retained; read state is a non-signal (EM08-Q22). |
| EM08-21 | confirmed | 1.2, 2A.10 | Retained; reminder approval, entitlement and status IDs open (EM08-Q10). |
| EM08-22 | confirmed | 2A, F22 | Retained as a roadmap (EM08-Q12). |
| EM08-23 | confirmed | ADR-010, F23 | Retained as expected end-of-support dates; versions pinned and the build verified. |
| EM08-24 | confirmed | ADR-004, F24 | Retained; Service Bus Premium named as such; duplicate detection is not effect uniqueness. |
| EM08-25 | confirmed | 3.6, F25 | Retained as typical behavior; connections are retried, effects are not. |
| EM08-26 | confirmed | 2A.3, F26 | Retained; validation answers 200 in plain text; 202 only after the wake-up is queued. |
| EM08-27 | confirmed | 2A.5, F27 | Retained; Python's data stays Unicode 15.1.0 (ADR-010). |
| EM08-28 | corrected | 5.2, F28 | Corrected: the 7.6 requirement concerns the PowerShell 7 branch; 7.6 stays the project pin, with the OS matrix validated. |
| EM08-29 | corrected | 4.3, F29 | Corrected: about 24 GB per day per target mailbox, one file after another; retention hold is not a legal hold; a dated hold release. |
| EM08-30 | unconfirmed | F30, Appendix E | Restated: no publicly verified native end-to-end replacement was found; a tenant recheck (EM08-Q20). |
| EM08-31 | corrected | 2B.6, 4.2, F31 | Corrected: a 730-day default tag; personal tags for one year, five years and never; the actual policy inspected per mailbox (EM08-Q05). |
| EM08-32 | corrected | 2B.6, 4.2, F32, F44 | Corrected: capacity depends on the license; 3 TB for specified licenses since October 2026. |
| EM08-33 | corrected | 4.3, F33 | Corrected: the narrow remote-desktop exception named; the project still forbids new PSTs. |
| EM08-34 | corrected | 2A.6, F34 | Corrected: 150 MB is a configurable ceiling; V2's budget is counted on the stream. |
| EM08-35 | corrected | 4.1, F35 | Corrected: scoped by record class and role; no single clock. |
| EM08-36 | corrected | 4.1, F36 | Corrected: bound to the entity, role and record types. |
| EM08-37 | confirmed | 4.2, F37 | Retained; the online archive distinguished from the Archive folder. |
| EM08-38 | confirmed | 2B.2, Appendix B, F39 | Adopted: endpoints and `Mail.ReadWrite`. |
| EM08-39 | confirmed | 2B.2, Appendix B, F38 | Adopted: `MailboxSettings.ReadWrite`; unique, fixed names; color presets. |
| EM08-40 | confirmed | 2B.4, F42 | Adopted: a start date with every due date (EM08-Q03). |
| EM08-41 | confirmed | 2B.2, Appendix B | Noted: no inbox rules in the pilot (EM08-Q04). |
| EM08-42 | corrected | 0.6, Appendix B | Corrected: settings-write for the provisioner only; categories on messages through the runtime's `Mail.ReadWrite`. |
| EM08-43 | confirmed | 2A.6, F41 | Adopted: 250 parts and attachments, depth 30; 100 stays V2's stricter threshold. |
| EM08-44 | confirmed | 4.3, F50 | Adopted: `DisablePST` and `PSTDisableGrow` (EM08-Q06). |
| EM08-45 | corrected | 4.3, F50 | Corrected: the ADMX controls for manual archiving and AutoArchive added. |
| EM08-46 | corrected | 4.3, F50 | Corrected: `OutlookDataFile` for new Outlook (EM08-Q07). |
| EM08-47 | corrected | 0.2 ENT9, 2B.6, 4.2, F43 | Corrected: MRM tags move; Purview keeps and deletes. |
| EM08-48 | confirmed | 2B.6, 4.2 | Adopted: a new default tag in a new MRM policy per approved mailbox, after eDocs. |
| EM08-49 | unconfirmed | 2.3, 3.4 | Adopted: no error code relied on; reconcile by an exact `ActionKey` query (EM08-Q08). |
| EM08-50 | confirmed | ADR-004 | Retained; integration acceptance of the stack (EM08-Q09). |
| EM08-51 | corrected | 0.4, 3.5, 3.6, ADR-004, F46 | Corrected: the lock fences nothing; the timer goes through the same session; leases and fencing stay. |
| EM08-52 | corrected | 5.8, ADR-003, F45 | Corrected: managed package deployment on Flex; no `WEBSITE_RUN_FROM_PACKAGE`. |
| EM08-53 | corrected | 2B.6, 4.2 | Corrected: capacity and ingestion monitored, with an owner for escalation. |
| EM08-54 | corrected | 4.2, 5.8, Appendix B | Corrected: Exchange IT, with Mail Recipients where applicable; auto-expanding archiving listed as a rollback exception. |
| EM08-55 | confirmed | 1.2 | Retained. |
| EM08-56 | unconfirmed | 1.3, 1.4 | Adopted: the matrix is a PROPOSAL, each scenario verified (EM08-Q11); repeats are W8. |
| EM08-57 | unconfirmed | 3.2, readmodel.v1 | Adopted: read-model fields are a PROPOSAL (EM08-Q11). |
| EM08-58 | unconfirmed | 2A.12 | Adopted: the eDocs adapter stays SIMULATION, writes off (EM08-Q13). |
| EM08-59 | unconfirmed | 4.1 | Adopted: eDocs retention and hold are WiseTech's to confirm (EM08-Q13, EM08-Q17). |
| EM08-60 | corrected | Summary, 2A.2 | Corrected: coverage measured over delivered mail; security dispositions counted separately (EM08-Q15). |
| EM08-61 | corrected | 2A.4, 2A.6, ADR-014 | Corrected: bytes read only to hash, when identity needs it, streamed in memory, never parsed or stored. |
| EM08-62 | confirmed | 2A.5 | Adopted: an explicit policy; own HTML handlers; a test that nothing is fetched. |
| EM08-63 | corrected | 2A.5, ADR-010, F49 | Corrected: the mixed Unicode profile, recorded and tested. |
| EM08-64 | unconfirmed | 2A.7 | Adopted: the edition pinned; tests against authority vectors (EM08-Q21). |
| EM08-65 | confirmed | 2A.7 | Retained as mathematical bounds, not measured rates. |
| EM08-66 | corrected | 2A.8, 2A.11 | Corrected: automation signals mark automation, not irrelevance; a report about a failed recipient goes to review. |
| EM08-67 | corrected | 2A.9 | Corrected: trust only inside a tenant-controlled boundary (T28, EM08-Q15). |
| EM08-68 | confirmed | 2A.4 | Retained as identity and threading signals, not as security. |
| EM08-69 | unconfirmed | 2A.11, 3.4 | Adopted: the token in the creating call, or `outcome_unknown` and no second draft (EM08-Q14). |
| EM08-70 | corrected | 3.4, 6.4, F47 | Corrected: sending returns 202; a sent copy shows submission, not delivery. |
| EM08-71 | corrected | Summary, 2A.12, 4.2 | Corrected: V2 never deletes; native policies may; a move keeps the logical message. |
| EM08-72 | corrected | 0.5, 3.4, ADR-013 | Corrected: V2 writes only its own share of the categories. |
| EM08-73 | corrected | 2A.3, ADR-005 | Corrected: the header applies to Outlook items only. |
| EM08-74 | unconfirmed | Header, 3.4 | Adopted: at most once is a property tested per adapter, not a platform guarantee. |
| EM08-75 | corrected | 3.3, action.v1, F48 | Corrected: the SHA-256 of the tuple as primary key; the tuple stored and compared. |
| EM08-76 | corrected | 2.3, 3.4, 5.1, 6.4 | Corrected: a path per week, a digest check, a forward-only pointer; versioning at EM08-Q19. |
| EM08-77 | confirmed | 0.6, 2.3, Appendix B | Adopted: an explicit write grant on the site. |
| EM08-78 | corrected | 2B.6, 4.2 | Corrected: Outlook for clerks; Purview eDiscovery for compliance. |
| EM08-79 | corrected | 4.3 | Corrected: native deduplication only within one target folder; overlaps reconciled by Message-ID first. |
| EM08-80 | corrected | 4.3 | Corrected: a two-step inventory; a bounded, read-only byte scan for hashes. |
| EM08-81 | corrected | 4.1, F51 | Corrected: OFAC ten years, EAR five years from the latest event; the move age is independent of retention. |
| EM08-82 | corrected | 0.4, 6.4, ADR-003, F45 | Corrected: a UTC sweep computes Monday 08:00 in Chicago in code; daylight-saving and catch-up tests. |
| EM08-83 | corrected | Appendix B | Corrected: Key Vault Secrets User per identity; vault administration separate. |
| EM08-84 | corrected | Appendix B | Corrected: Service Bus, Storage, Blob and SQL database roles named; the trace role resolved in the tenant (EM08-Q16). |
| EM08-85 | confirmed | ADR-001 | Retained. |
| EM08-86 | confirmed | ADR-004 | Retained. |
| EM08-87 | confirmed | 5.8 | Retained. |
| EM08-88 | corrected | 0.4, 5.7, 5.9 | Corrected: redaction is V2's own obligation, tested on exceptions, URLs and exporter payloads. |
| EM08-89 | confirmed | 5.7 | Retained; the domain scan is separate from schema validation. |
| EM08-90 | confirmed | 2A.15, Appendix F | Adopted: the exact bound 1 − 0.05^(1/n), reported with n and its assumptions. |
| EM08-91 | corrected | 6.2, 6.4, 6.5 | Corrected: Message Trace for transport only; the business baseline from the `report` and `shadow` weeks. |
| EM08-92 | unconfirmed | 6.5, metrics.v1 | Adopted: touches redefined as sent handling actions; human handling only from an approved sample (EM08-Q18). |
| EM08-93 | confirmed | 2.3, 6.4 | Retained; the tab is configured by the team owner. |
| EM08-94 | confirmed | 2.5 | Retained as two separate controls (EM08-Q04). |
| EM08-95 | confirmed | Appendix D | Retained; the revised schemas re-checked with an explicit format checker. |
| EM08-96 | unconfirmed | 5.5, Appendix D | Adopted: hand-written today; the build script and its report published; pydantic in C1. |
| EM08-97 | corrected | action.v1 | Corrected: tuple, hash and label checked by the domain validator; version 5 by pattern; uniqueness in SQL. |
| EM08-98 | corrected | all contracts | Corrected: format checking explicit; base64 by pattern and domain check; weeks and zones by domain check. |
| EM08-99 | corrected | workitem.v1 | Corrected: high-risk, review and closure conditionals; deliveries and token agreement in domain validators. |
| EM08-100 | confirmed | template.v1 | Retained; class routing stays independent of the runtime high-risk scan. |
| EM08-101 | corrected | template.v1 | Corrected: Graph presets, durations, real clock times. |
| EM08-102 | corrected | event.v1 | Corrected: `evidence_ref` without addresses; semantics in the loader. |
| EM08-103 | corrected | readmodel.v1 | Corrected: closed objects; no fixture field in a production load; integrity in the loader. |
| EM08-104 | unconfirmed | corpus-message.v1 | Adopted: shape only; the checks re-run under the seal with the published script. |
| EM08-105 | corrected | metrics.v1, scorecard.v1 | Corrected: the catalog join and the minimum sizes in the domain validator. |
| EM08-106 | corrected | scorecard.v1 | Corrected: suppression and comparison conditionals; no causal claim on stale data. |
| EM08-107 | confirmed | config.v1 | Retained; whether the runtime obeys is left to integration and release tests. |
| EM08-108 | corrected | config.v1 | Corrected: `report` and `shadow` keep every stage off; only EN, ES and FR active; stage prerequisites in the contract; at most 250 parts. |

### H.3 EM09 · Reviewer B, review of C1 v1

13 findings (two BLOCKER, eight MAJOR, three MINOR) and seven open points, U1 to U7 (Appendix E.3). Reviewer B ran the package on Python 3.13.16: 123 tests passed. No finding came from the holdout.

| ID | Severity | Where | Response |
|---|---|---|---|
| G-C01 | BLOCKER | 2A.7, workitem.v1 | Refined. Every E2 job number needs exactly one match. A token with several matches stops the link only if its matches do not include the named job; otherwise every LCL container on several open house jobs would block a clean job number. Since EM11 the work item lists `matched_jobs`. |
| G-C02 | BLOCKER | 2A.8 | Accepted. Only report content types are automation signals. |
| G-C03 | MAJOR | 2A.8, O10 | Refined. Reviewer B proposed to count the class as noise; that would contradict the template, where spam and phishing stay in the inbox and on the review list. No rule may set the class; only the verdict at the door does. |
| G-C04 | MAJOR | 2A.7 | Accepted: a label must end a word. Reviewer B's extra separators «-» and «/» were not taken: they would have turned `HBL-HOU-26-5401` into the invented reference `HOU265401`. |
| G-C05 | MAJOR | 2A.7 | Accepted: the party profile suggests only with trust passed, no high risk and an agreeing thread. |
| G-C06 | MAJOR | 2A.7 | Accepted: folding never suggests a job. |
| G-C07 | MAJOR | 3.3 | Refined: canonical zones as data instead of resolving links, which depends on the system; aliases are refused; a test compares the list with `tzdata.zi`. |
| G-C08 | MAJOR | 2A.7 | Refined: unassigned code points drop out of the normalized pass; the second pass runs in capitals; both land on the review list as folded. |
| G-C09 | MAJOR | 2A.10, workitem.v1 | Accepted: a wait needs its deadline. |
| G-C10 | MAJOR | 2A.8 | Accepted: phrases as whole words. |
| G-C11 | MINOR | 3.3 | Accepted: NFC in key and tuple. |
| G-C12 | MINOR | 3.3 | Accepted: a corrupt stored tuple is the domain error `key.encoding`. |
| G-C13 | MINOR | 5.7 | Accepted: stronger property tests; O1 described exactly. |

### H.4 EM10 · Reviewer A, fact check of Paper v1

EM10 checked the paper, not this design: 69 findings (18 confirmed, 40 corrected, 7 unconfirmed, 4 style) and 21 follow-up questions, EM10-Q01 to EM10-Q21. All corrections went into Paper v2, seven of them refined. This design takes over what concerns it:

| Item | Where in v3 |
|---|---|
| F7 restated, F8 and F16 corrected, F36 restated; F52 and F53 new (Fact sheet v2) | Appendix G |
| Message Trace shows the subject; the collector discards it (EM10-46) | 6.2 |
| five gates, what must be true and who signs (EM10-54, EM10-57) | 6.3 |
| the gate each question clears (EM10-62) | Appendix E |
| RBAC for Applications adds to Entra grants, so broad grants are removed before P1 (EM10-55) | 0.6, 5.10, 6.1, 6.3 |
| stop and restart authority (EM10-Q13) | 6.3, Appendix E |
| AP style: percent as «%» (EM10-67) | throughout |
| EM10-Q01 to EM10-Q21 | Appendix E |

### H.5 EM11 · Reviewer B, review of C1 v2

Seven findings (five MAJOR, two MINOR), no BLOCKER. G-C01 was closed at run time but not yet in the stored contract; G-C02 to G-C13 closed. Reviewer B ran 179 tests on Python 3.13.16.

| ID | Severity | Where | Response |
|---|---|---|---|
| G-E01 | MAJOR | 2A.7, workitem.v1 | Accepted: `matched_jobs` instead of a flag; a linked item's job must be among them. |
| G-E02 | MAJOR | 2A.7 | Accepted: a job number with one match points only to itself. |
| G-E03 | MAJOR | 2B.1, 3.3, template.v1 | Accepted, extended: subfolders keyed by purpose; a new template version may not rename a category, because Graph cannot. |
| G-E04 | MAJOR | 3.3 | Accepted: Teams posts per work item. |
| G-E05 | MAJOR | 2A.10 | Accepted: the phone transition and the phone closure only together, in both directions. |
| G-E06 | MINOR | 2A.7 | Refined: HBL and MBL compared without their label on both sides, which works whether Houston's numbers carry the label or not (W6). |
| G-E07 | MINOR | 2B.5 | Accepted: reminder days 1 to 364. |

### H.6 EM12 · Reviewer B, review of C2 v1

Six findings (one BLOCKER, five MAJOR) and two parsers that failed open. Reviewer B could not run the package (Python 3.10 and 3.11); Reviewer C reproduced every finding on Python 3.13 before fixing it. All six were real.

| ID | Severity | Where | Response |
|---|---|---|---|
| G-F01 | BLOCKER | 2A.5 | Accepted: a line break in HTML text stays a line; a marker inside a line makes the message unsplittable. |
| G-F02 | MAJOR | 2A.5 | Accepted: plain part and HTML alternative must agree on references and intent. |
| G-F03 | MAJOR | 2A.5 | Accepted: closings with punctuation after them; prepared-language closings and disclaimers make a message unsplittable. |
| G-F04 | MAJOR | 2A.9 | Accepted: the scan reads signature, disclaimer, the HTML alternative and hidden HTML. EM13 G-F11 refined how quoted history is treated. |
| G-F05 | MAJOR | 2A.5 | Accepted: hidden HTML is never read for references and always scanned; a hiding stylesheet stops automatic links. |
| G-F06 | MAJOR | 5.7 | Accepted: the release gates assert exactly their names; the forward gate checks the linked work item. |
| section 4 | uncertain | 2A.9 | Both parsers fixed: `CAT:` with spaces and in lower case; comments removed before `dmarc=` is read, and the worst result counts. |

### H.7 EM13 · Reviewer B, re-check of C2 v2

Reviewer B re-checked the fixes statically (Python 3.10; the package needs 3.13) and reported eleven findings, G-F07 to G-F17. Reviewer C reproduced each on Python 3.13 before changing anything: ten were real, G-F14 was not. C2 v3 fixes the ten; Reviewer B did not re-check C2 v3 (ENT29).

| ID | Severity | Where | Finding | Response |
|---|---|---|---|---|
| G-F07 | MAJOR | 2A.5 | a reply header wrapped over a line break was neither cut nor unsplittable, so the quoted job linked | Fixed differently than proposed: a wrapped header cuts the quote, because clients wrap long headers and unsplittable would send every such reply to a person; a mid-line marker across a break is unsplittable |
| G-F08 | MAJOR | 2A.5 | prose with «wrote:» made mail unsplittable; a clean plain reply beside an HTML part that glued the quote on did not link | Fixed: a mid-line reply header needs a year or a clock time; the HTML part is compared up to its marker. Reviewer B's proposal to ignore the unsplittable alternative when references and intent agree was not taken, because it would have reopened G-F02 |
| G-F09 | MAJOR | 2A.5 | `Best regards, Nella Vesper (MODEL)` was no closing | Fixed: a name on the closing line |
| G-F10 | MAJOR | 2A.5 | ordinary German sign-offs were missing | Fixed, with «Gruss» and «MfG»; «LG» and «VG» left out to avoid false alarms in English mail |
| G-F11 | MAJOR | 2A.9 | a bank change behind a quote marker the sender typed was not scanned, while the job above it linked | Fixed: every quoted line the thread does not hold is scanned |
| G-F12 | MAJOR | 2A.5 | `height:0` and CSS escapes hid a job number | Fixed: a zero height or width with hidden overflow, CSS decoded; a zero height without hidden overflow stays visible, because it still shows |
| G-F13 | MINOR | 2A.5, 2A.9 | `alt` and `title` were not scanned | Fixed, with `aria-label` |
| G-F14 | MAJOR | 5.5 | `\Z` was said to be stricter than ECMA-262 `$`, and the mirror to accept a final line break | Not reproduced: ECMA-262 `$` without the `m` flag is the end of input (checked in Node), and the mirror rejects a final line break (checked); three test vectors added |
| G-F15 | MINOR | 3.3 | `job_fact_id` took Unicode digits and controls | Fixed |
| G-F16 | MAJOR | 5.7 | the O13 test missed dynamic imports and names given as text | Fixed |
| G-F17 | MINOR | 5.7 | two gates were plain text only | Fixed; the new HTML forms fail when the HTML path breaks (checked by removing `div` from the block tags) |
| `-00:00` | uncertain | 3.2 | RFC 3339 reads it as «offset unknown» | Decided by Gandolfi Insight as U16 |

### H.8 Reviewer C's own findings, and the changes from v2

| ID | Where | Finding | Response |
|---|---|---|---|
| C-01 | 2B.2, 3.3 | folder and category keys carried the template version; version 2 would have created every folder twice | keys without the version; the version stays in the rule of the action |
| C-02 | 2A.5 | the real TR39 table maps ASCII (`0` to `O`, `1` to `l`) and would have folded every job number; the synthetic test extract had hidden it | only characters outside ASCII are mapped; a test with the real table |
| C-03 | Appendix D | revision 4 was stamped `x-revision: 3` | fixed in revision 5, with a test |
| C-04 | 3.3, 5.5 | patterns and dates followed Python's rules, not the portable ones the contract means | ECMA-262 patterns and one RFC 3339 profile in both layers, revision 6 |
| 6.2 | 6.2 | Design v2 said Message Trace has no subject; it shows the first 256 characters | corrected; the collector discards subjects before storage |

**Changes from v2 by section:**

| Section | Change |
|---|---|
| Header, Summary, 0.2, 0.7, 0.8 | Gate B and its six decisions; ENT25 to ENT28; ADR-010 confirmed, ADR-014 revised, ADR-015 new; what exists today |
| 2A.2 to 2A.4 | the security verdict at the door; capture as built; forwards with hashes on receipt |
| 2A.5 | HTML as a reader sees it, plain and HTML alternatives, wrapped and mid-line markers, closings with names, German sign-offs, Unicode as built |
| 2A.7 | matching as built, quoted tokens (U12), suggestions (U5) |
| 2A.8, 2A.9 | spam and phishing only from the verdict; what the scan reads; trust parsing as built |
| 2A.10 | tiers A to E, holidays (O12), the phone closure, U1, U3, U4, the state diagram |
| 2A.11, 2A.14 | fixed texts only; the reasons `security_verdict` and `quote_validity_missing` |
| 2B | template version 3, purposes, the quote cycle with ENT27 and ENT28, new 2B.8 on tiers |
| 3.2 to 3.4 | times without an offset (U16) and O11; key rules as built; 3.4 not built yet |
| 5.2, 5.5, 5.7, 5.10 | built so far; contracts as built (ADR-015, C-04); the gates; acceptance rows |
| 6.1 to 6.3, 6.7 | broad Entra grants first; the Message Trace subject; gates with signatories, roles, the stop; status per increment |
| Appendices | threats from EM12 and EM13, ADR-015, revision 6, questions with their gates, U1 to U16, O1 to O14, glossary, F52 and F53, reviews EM09 to EM13 |
| Style | percent as «%»; US spelling such as «license»; EM07's open points renamed EM07-U1 to EM07-U10 |
