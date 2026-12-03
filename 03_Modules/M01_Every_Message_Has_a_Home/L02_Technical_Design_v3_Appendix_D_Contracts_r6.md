# Every Message Has a Home — Technical Design v3, Appendix D: Contracts

**Deliverable 02 · Design v3 · revision 6 · November 28, 2026** · synthetic data only (MODEL, RFC 2606)

**What this is.** Nine contracts in JSON Schema 2020-12, revision 6 of the first contract set. The names stay `*.v1`, because nothing has been released. The `$id` values use the MODEL domain until Kinward Freight assigns its own.

**How they are built today** (EM08-96):

- The schemas are written by hand in `tools/build_contracts_v6.py`, which is published beside this file with its validation report, so every result below can be reproduced.
- They stay the contract (ADR-015, accepted in EM09). The package `CargoWise-M365-V2` carries them; its pydantic models mirror them, and tests compare fields, required fields and enums and send every example and rejecting case through both.

**Three layers.** A schema checks shape. It cannot compare two fields, join two files or see the database (EM08-97 to EM08-108). Each contract below therefore says what the schema guarantees and who guarantees the rest:

| Layer | Checks | Where |
|---|---|---|
| Schema | types, enums, patterns, closed objects, conditionals (`if`, `then`) | the files in this appendix |
| Domain validators | cross-field equality, catalog joins, calendar and zone semantics, state transitions | reference versions in the build script; pydantic validators with tests in the package (C1, C2) |
| Runtime | uniqueness across rows, leases and fencing, dispatcher gates, loader integrity, redaction | SQL constraints, the dispatcher, the loader, telemetry tests (sections 3.2, 3.4, 5.7) |

## D.R6 What changed in revision 6

| Change | Contract | Source |
|---|---|---|
| every `pattern` means what ECMA-262 says: `$` is the very end, so a final line break fails; the build and the package translate patterns before Python runs them, and refuse `\d`, `\s`, `\w`, `\b` and named groups, whose meaning differs between engines | all | C-04 |
| a business ID is printable ASCII without spaces, `[!-~]{1,256}`, instead of `[^\s]`, whose meaning differs between engines | `action.v1` | C-04 |
| `date` and `date-time` follow one RFC 3339 profile in both layers: `T`, seconds, one to six fraction digits, `Z` or an offset with a colon, ASCII digits, no leap second | all | C-04 |
| the schemas carry `x-revision: 6` | all | C-04 |

## D.R5 What changed in revision 5

| Change | Contract | Source |
|---|---|---|
| one more quote reminder to the owner, `reminder_before_end_business_days` business days before the validity date in the branch calendar (MODEL template: 2); only one if it falls on a reminder day, none if not after the sending day | `template.v1` | ENT28 |
| the reminder before the end is keyed by the validity date: `quote:{no}|reminder:end:{YYYY-MM-DD}`, a real date (domain) | `action.v1` | ENT28 |
| review reason `security_verdict`: spam and phishing come only from the security verdict at the door, stay in `new`, `assigned`, `review` or `done`, never link, and are reviewed for that reason unless high risk outranks it | `workitem.v1` | O10, EM09 G-C03 |
| the schemas carry `x-revision: 5`; revision 4 still said 3 | all | C-03 |
| the example configuration binds template version 3 | `config.v1` example | ENT28 |

## D.R4 What changed in revision 4

| Change | Contract | Source |
|---|---|---|
| a token with several matches lists `matched_jobs`, one per match; on a linked item the linked job is among them; `matches_include_job` is gone | `workitem.v1` | EM11 G-E01 |
| a job number with one match resolves only to itself | `workitem.v1` | EM11 G-E02 |
| the phone transition and the phone closure come together, in both directions | `workitem.v1` | EM11 G-E05 |
| a child folder is an object with `name` and `purpose`; its key is `template:{name}|client:{code}|purpose:{slug}`, never a position; no key into area 99 | `template.v1`, `action.v1` | EM11 G-E03, U10 |
| a Teams post is keyed by its work item: `workitem:{uuid}|post:{n}` | `action.v1` | EM11 G-E04, U9 |
| reminder days 1 to 364, as in the helper | `action.v1` | EM11 G-E07 |

## D.R3 What changed in revision 3

| Change | Contract | Source |
|---|---|---|
| a linked item: no folded token, every E2 job number with exactly one match, a token with several matches only if they include the linked job (`matches_include_job`) | `workitem.v1` | EM09 G-C01 |
| a waiting item needs its deadline | `workitem.v1` | EM09 G-C09 |
| closure `person_answered_by_phone`; the transition `waiting_on_us -> done` only by `answered_by_phone` | `workitem.v1` | ENT25 |
| review reason `quote_validity_missing` | `workitem.v1` | ENT27 |
| client tiers A to E with a `client_tier` block; reply targets and deadline shifts for all five | `template.v1` | ENT26 |
| no `validity_days_default`; `validity_source: quote_date` and `on_missing_validity: review` | `template.v1` | ENT27 |
| folder and category keys without the template version, so a new version does not re-key every folder | `action.v1` | Reviewer C, with EM09 U7 |
| business IDs for folder moves and their reversal, drafts, escalations, eDocs attaches and Teams posts; a window only on scorecard effects | `action.v1` | EM09 U7 |
| canonical zones only: an alias such as `US/Central` is refused | `action.v1`, `scorecard.v1`, `template.v1`, `config.v1` | EM09 G-C07 |
| key fields in NFC before encoding, so one fact in two Unicode forms is one key; a corrupt stored tuple is a domain error | `action.v1` | EM09 G-C11, G-C12 |
| the metric `client_waits_closed_by_phone` in the example catalog | `metrics.v1` example | ENT25 |

## D.0 What was checked on November 28, 2026

Run by script with Python 3.13.18 (Unicode data 15.1.0), jsonschema 4.26.0 and PyYAML 6.0.3. Validator: Draft202012Validator with ECMA-262 patterns and an explicit RFC 3339 FormatChecker (date-time with offset, date). Format assertion is switched on explicitly, with RFC 3339 dates; patterns are read as ECMA-262 (C-04); `contentEncoding` is only an annotation, so base64 is checked by pattern and by the domain validator (EM08-98).

```
python3 -I build_contracts_v6.py <outdir> <em03_corpus.jsonl> <em03_readmodel.json> \
    <ocean-import-clerk.v3.yaml> <appendix_out.md> <build_contracts_v5_validation_report.json>
```

| Input | SHA-256 |
|---|---|
| build_contracts_v6.py | `3095cc4ac349752dee2d99afdc9c37ee423d601265807b7fde37571064442379` |
| template `ocean-import-clerk` version 3 (package file) | `da09ba449589235dc39973a731448dd13dd0c276645d01dec6b1b2829abb3b15` |
| EM03 realism corpus | `47b33a8efd95a75062200aa9261df91f563ecdc89f5ac033ab4e1a509947be08` |
| EM03 read model | `1fce4a0428d792d844dbc42a3e0b0c23df1838a46e9505f344021e2a28350794` |
| build_contracts_v5_validation_report.json (the revision-5 cases and their reasons) | `bfdc800e69b3a559990845bcd5877e227dc291025bc58a6e54167725949e154f` |

**Results**

| Check | Result |
|---|---|
| all 9 schemas valid under the 2020-12 metaschema | yes |
| example `action.v1` (schema and domain validator) | valid |
| example `action.v1#scorecard` (schema and domain validator) | valid |
| example `action.v1#folder_shadow` (schema and domain validator) | valid |
| example `workitem.v1` (schema and domain validator) | valid |
| example `workitem.v1#high_risk` (schema and domain validator) | valid |
| example `workitem.v1#phone` (schema and domain validator) | valid |
| example `workitem.v1#shared_container` (schema and domain validator) | valid |
| example `workitem.v1#security_verdict` (schema and domain validator) | valid |
| example `action.v1#quote_end_reminder` (schema and domain validator) | valid |
| example `event.v1` (schema and domain validator) | valid |
| example `metrics.v1` (schema and domain validator) | valid |
| example `scorecard.v1` (schema and domain validator) | valid |
| example `config.v1` (schema and domain validator) | valid |
| example `template.v1` (schema and domain validator) | valid |
| rejecting examples | 114 cases: 23 rejected by domain, 91 rejected by schema |
| EM03 read model as a fixture | valid |
| revision-5 rejecting cases still rejected by the same layer, for the same reason | 106 of 106 |
| EM03 read model presented as a production load | rejected: fixture fields in a production load |
| a read-model job with a body field | rejected |
| EM03 realism corpus against `corpus-message.v1` | 200 valid, 0 invalid |
| EM06 holdout | not opened in revision 6; the evaluation against the corpora belongs to increment C6 |

A valid corpus shape says nothing about realism, reference truth or isolation (EM08-104).

**Rejecting examples.** Each case changes one thing in a valid MODEL example. «Schema» means the contract rejects it; «domain» means the schema passes it and the domain validator rejects it.

| ID | Contract | Must be rejected | Result |
|---|---|---|---|
| A01 | `action.v1` | effect `notice.send` no longer exists: CargoWise is the only emitter (G-M08) | rejected by schema |
| A02 | `action.v1` | ISO week 99 (G-N02) | rejected by schema |
| A03 | `action.v1` | a version-4 label (EM08-97, EM08-98) | rejected by schema |
| A04 | `action.v1` | a tuple that is not base64 (EM08-98) | rejected by schema |
| A05 | `action.v1` | a published row in `shadow` mode | rejected by schema |
| A06 | `action.v1` | a Teams post that is not `shadow` (F17) | rejected by schema |
| A07 | `action.v1` | a category key without wait cycle and code (G-B02) | rejected by schema |
| A08 | `action.v1` | a published row without the target's native ID | rejected by schema |
| A09 | `action.v1` | a third mutating call | rejected by schema |
| A10 | `action.v1` | a `limited` category effect without its stage | rejected by schema |
| A11 | `action.v1` | a key hash that is not the tuple's (domain) | rejected by domain |
| A12 | `action.v1` | week 53 in a 52-week year (domain) | rejected by domain |
| A13 | `action.v1` | a zone that does not exist (domain) | rejected by domain |
| A14 | `action.v1` | an alias zone: the same week under a second window ID (domain, EM09 G-C07) | rejected by domain |
| A15 | `action.v1` | a category effect with a week window: only scorecard effects carry one (EM09 U7) | rejected by schema |
| A16 | `action.v1` | an eDocs attach without the document's hash in its key (EM09 U7) | rejected by schema |
| W01 | `workitem.v1` | high risk with a resolved job, `done` and no review (EM08-99) | rejected by schema |
| W02 | `workitem.v1` | a link from the subject alone (G-B04) | rejected by schema |
| W03 | `workitem.v1` | a quoted token at level E2 | rejected by schema |
| W04 | `workitem.v1` | a folded job number as primary evidence | rejected by schema |
| W05 | `workitem.v1` | a review item without reason and deadline | rejected by schema |
| W06 | `workitem.v1` | a fourth «not yet» reset (G-B05) | rejected by schema |
| W07 | `workitem.v1` | a body field | rejected by schema |
| W08 | `workitem.v1` | noise that is a status inquiry | rejected by schema |
| W09 | `workitem.v1` | an unresolved item that carries a job | rejected by schema |
| W10 | `workitem.v1` | the same delivery twice (domain) | rejected by domain |
| W11 | `workitem.v1` | a container that names another job than the job number (domain, G-B04) | rejected by domain |
| W12 | `workitem.v1` | «they wait for us» closed by a sent reply (domain, G-B05) | rejected by domain |
| W13 | `workitem.v1` | high risk closed without a callback (G-M01) | rejected by schema |
| W14 | `workitem.v1` | a quote accepted by expiry (G-M02) | rejected by schema |
| W15 | `workitem.v1` | a linked item with a folded sibling (EM09 G-C01) | rejected by schema |
| W16 | `workitem.v1` | a link beside a second E2 job number that names no job (EM09 G-C01) | rejected by schema |
| W17 | `workitem.v1` | a token with several matches that does not show the linked job among them (EM09 G-C01) | rejected by schema |
| W18 | `workitem.v1` | a client wait without a deadline (EM09 G-C09) | rejected by schema |
| W19 | `workitem.v1` | «they wait for us» closed straight to done by anything but the phone (domain, ENT25) | rejected by domain |
| W20 | `workitem.v1` | a phone closure on an open item (ENT25) | rejected by schema |
| W21 | `workitem.v1` | a shared container whose listed jobs leave out the linked job (domain, EM11 G-E01) | rejected by domain |
| W22 | `workitem.v1` | several matches without their list (EM11 G-E01) | rejected by schema |
| W23 | `workitem.v1` | a list shorter than the match count (domain, EM11 G-E01) | rejected by domain |
| W24 | `workitem.v1` | a job number resolved to another job than its text (domain, EM11 G-E02) | rejected by domain |
| W25 | `workitem.v1` | the phone transition with another closure method (domain, EM11 G-E05) | rejected by domain |
| A17 | `action.v1` | a Teams post keyed by its job, shared by every work item on it (EM11 G-E04) | rejected by schema |
| A18 | `action.v1` | reminder day 365 (EM11 G-E07) | rejected by schema |
| A19 | `action.v1` | a child folder keyed by its position (EM11 G-E03) | rejected by schema |
| A20 | `action.v1` | a folder key into 99 Personal (EM11 U10) | rejected by schema |
| T01 | `template.v1` | bank changes routed to a client folder | rejected by schema |
| T02 | `template.v1` | PST allowed | rejected by schema |
| T03 | `template.v1` | a color that is not a Graph preset (EM08-101) | rejected by schema |
| T04 | `template.v1` | W1 = «forever» (EM08-101) | rejected by schema |
| T05 | `template.v1` | opening at 29:00 (EM08-101, G-N02) | rejected by schema |
| T06 | `template.v1` | area 99 managed (G-M03) | rejected by schema |
| T07 | `template.v1` | a route into area 99 | rejected by schema |
| T08 | `template.v1` | a collective client folder (G-B03) | rejected by schema |
| T09 | `template.v1` | acceptance parsed from mail (G-M02) | rejected by schema |
| T10 | `template.v1` | a 12-month archive tag before eDocs (G-B06) | rejected by schema |
| T11 | `template.v1` | a personal mailbox in the pilot (G-M03) | rejected by schema |
| T12 | `template.v1` | a default validity in the template: every quote carries its own date (ENT27) | rejected by schema |
| T13 | `template.v1` | a route to a folder the template lacks (domain) | rejected by domain |
| T14 | `template.v1` | rank thresholds that do not rise (domain, ENT26) | rejected by domain |
| T15 | `template.v1` | an A client who waits longer than a C client (domain, ENT26) | rejected by domain |
| T16 | `template.v1` | a reply target missing for E clients (ENT26) | rejected by schema |
| T17 | `template.v1` | a rank outside A to E (ENT26) | rejected by schema |
| T18 | `template.v1` | reminder days out of order (domain) | rejected by domain |
| T19 | `template.v1` | two client subfolders with one purpose (domain, EM11 G-E03) | rejected by domain |
| T20 | `template.v1` | children under the unmanaged area 99 (domain, EM11 U10) | rejected by domain |
| T21 | `template.v1` | a client subfolder without a purpose (EM11 G-E03) | rejected by schema |
| E01 | `event.v1` | an address in evidence_ref (EM08-102) | rejected by schema |
| E02 | `event.v1` | an event that corrects itself (domain) | rejected by domain |
| M01 | `metrics.v1` | a Message Trace metric with a direction (EM08-91, G-M05) | rejected by schema |
| M02 | `metrics.v1` | a minimum group of three | rejected by schema |
| S01 | `scorecard.v1` | a person field | rejected by schema |
| S02 | `scorecard.v1` | a suppressed row with counts (G-M06) | rejected by schema |
| S03 | `scorecard.v1` | a causal claim on stale data (G-M06) | rejected by schema |
| S04 | `scorecard.v1` | ISO week 99 | rejected by schema |
| S05 | `scorecard.v1` | an unsuppressed row with three cases | rejected by schema |
| S06 | `scorecard.v1` | numerator above denominator (domain) | rejected by domain |
| S07 | `scorecard.v1` | a metric outside the catalog (domain, EM08-105) | rejected by domain |
| S08 | `scorecard.v1` | a comparison with the Message Trace pre-period (EM08-91) | rejected by schema |
| C01 | `config.v1` | a classifier model | rejected by schema |
| C02 | `config.v1` | eight concurrent Graph calls | rejected by schema |
| C03 | `config.v1` | report with drafts on (EM08-108) | rejected by schema |
| C04 | `config.v1` | DE and PT active (EM08-108) | rejected by schema |
| C05 | `config.v1` | drafts before EM05-Q03 and EM08-Q14 | rejected by schema |
| C06 | `config.v1` | moves before a clean shadow run | rejected by schema |
| C07 | `config.v1` | 300 MIME parts, above Exchange's 250 | rejected by schema |
| C08 | `config.v1` | automatic scorecard send before the lost-response test (G-B01) | rejected by schema |
| C09 | `config.v1` | Teams posts on | rejected by schema |
| C10 | `config.v1` | shadow before the RBAC denial test | rejected by schema |
| C11 | `config.v1` | eDocs writes outside `write` (ENT2) | rejected by schema |
| C12 | `config.v1` | a personal mailbox in the pilot | rejected by schema |
| C13 | `config.v1` | an alias zone for the branch calendar (domain, EM09 G-C07) | rejected by domain |
| A21 | `action.v1` | a reminder before the end without its validity date (ENT28) | rejected by schema |
| A22 | `action.v1` | a validity date that is not ISO (ENT28) | rejected by schema |
| A23 | `action.v1` | a reminder before the end that also claims a desk day (ENT28) | rejected by schema |
| A24 | `action.v1` | a validity date that does not exist (domain, ENT28) | rejected by domain |
| A25 | `action.v1` | a reminder before the end with a week window: once per fact, never in a digest (ENT28, EM09 U7) | rejected by schema |
| T22 | `template.v1` | a template without the reminder before the end (ENT28) | rejected by schema |
| T23 | `template.v1` | a reminder zero business days before the end, on the last day itself (ENT28) | rejected by schema |
| T24 | `template.v1` | a reminder eleven business days before the end (ENT28) | rejected by schema |
| T25 | `template.v1` | the business-day count as text (ENT28) | rejected by schema |
| T26 | `template.v1` | reminders to the customer: they go to the owner only (ENT28) | rejected by schema |
| W26 | `workitem.v1` | phishing on the review list without the security verdict as its reason (O10) | rejected by schema |
| W27 | `workitem.v1` | the security verdict as the reason for a business class: only the verdict sets spam and phishing (O10, EM09 G-C03) | rejected by schema |
| W28 | `workitem.v1` | phishing moved to noise instead of the review list (O10, EM09 G-C03) | rejected by schema |
| W29 | `workitem.v1` | phishing treated as a client waiting for an answer (O10) | rejected by schema |
| W30 | `workitem.v1` | phishing linked to a job (O10) | rejected by schema |
| A26 | `action.v1` | a business ID with a final line break: `$` is the very end in ECMA-262 (C-04) | rejected by schema |
| A27 | `action.v1` | a window ID with a final line break (C-04) | rejected by schema |
| A28 | `action.v1` | a business ID with a byte order mark: printable ASCII only, the same in every engine (C-04) | rejected by schema |
| A29 | `action.v1` | a creation time with a space instead of `T`: not RFC 3339 (C-04) | rejected by schema |
| W31 | `workitem.v1` | a delivery time without seconds: not RFC 3339 (C-04) | rejected by schema |
| W32 | `workitem.v1` | a validity date in the ISO 8601 basic form: not RFC 3339 (C-04) | rejected by schema |
| E03 | `event.v1` | an event time in the ISO 8601 basic form (C-04) | rejected by schema |
| E04 | `event.v1` | an event offset without a colon (C-04) | rejected by schema |

## action.v1

One external effect. The SQL primary key is key_hash; the canonical tuple is stored beside it and compared on insert.

**The schema guarantees:**

- one of 17 effects; `notice.send` no longer exists, because CargoWise is the only emitter in the pilot (section 1.4)
- the key's four fields, each bounded; a window is `none`, an ISO week 01 to 53, or a calendar date, each with a zone
- `key_hash`, the SQL primary key, plus the canonical tuple (base64, by pattern) and a version-5 label
- category effects carry work item, wait cycle and category code; List revisions carry their number; a quote reminder carries its day, or the validity date for ENT28's reminder before the end (revision 5); folders carry the template, the area or client and a child's purpose, never a position or a version; master categories carry template and code; Teams posts carry their work item (revision 4)
- in `report` and `shadow` every row is `shadow` with zero calls; Teams posts are always `shadow`; eDocs attaches are `shadow` outside `write`
- a `published` row names its target's native ID (as a hash); at most two mutating calls per row
- in `limited` the stage matches the effect: categories L1, drafts L2, folders and moves L3

**The schema does not guarantee, and who does:**

- that tuple, hash and label belong to the key: domain validator (reference version in the build script)
- that an ISO week exists in its year and the zone exists: domain validator
- uniqueness across rows: the SQL primary key on `key_hash`, with the stored tuple compared on every insert
- leases, fencing and the successor rule: dispatcher and SQL (section 3.4)

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://kinward-model.example.org/schemas/action.v1.json",
  "title": "action.v1",
  "description": "One external effect. The SQL primary key is key_hash; the canonical tuple is stored beside it and compared on insert.",
  "x-revision": 6,
  "type": "object",
  "additionalProperties": false,
  "required": [
    "schema_version", "key", "key_hash", "canonical_tuple_b64", "key_label", "status", "fence", "calls",
    "rule", "mode", "created_at"
  ],
  "properties": {
    "schema_version": {"const": "action.v1"},
    "key": {
      "type": "object",
      "additionalProperties": false,
      "required": ["effect", "business_id", "target_instance", "window_id"],
      "properties": {
        "effect": {
          "enum": [
            "category.set", "category.remove", "category.ensure", "folder.ensure", "folder.rename",
            "folder.move", "folder.move.reverse", "draft.create", "list.create", "list.revise", "quote.remind",
            "scorecard.publish", "scorecard.mail.draft", "scorecard.mail.send", "escalate", "edocs.attach",
            "teams.post"
          ]
        },
        "business_id": {
          "type": "string",
          "maxLength": 300,
          "pattern": "^(?:workitem|job|message|template|scorecard|quote):[!-~]{1,256}$"
        },
        "target_instance": {"type": "string", "minLength": 1, "maxLength": 256},
        "window_id": {
          "type": "string",
          "pattern": "^(?:none|[0-9]{4}-W(?:0[1-9]|[1-4][0-9]|5[0-3])@[A-Za-z_]+(?:/[A-Za-z_+-]+){1,2}|[0-9]{4}-(?:0[1-9]|1[0-2])-(?:0[1-9]|[12][0-9]|3[01])@[A-Za-z_]+(?:/[A-Za-z_+-]+){1,2})$"
        }
      }
    },
    "key_hash": {
      "type": "string",
      "pattern": "^[0-9a-f]{64}$",
      "description": "SQL primary key: SHA-256 of the canonical tuple (Azure SQL keys are capped at 900 bytes)"
    },
    "canonical_tuple_b64": {
      "type": "string",
      "maxLength": 8192,
      "pattern": "^(?:[A-Za-z0-9+/]{4})*(?:[A-Za-z0-9+/]{2}==|[A-Za-z0-9+/]{3}=)?$",
      "description": "UTF-8 fields, each with a 4-byte big-endian length prefix; stored and compared on insert"
    },
    "key_label": {
      "type": "string",
      "pattern": "^[0-9a-f]{8}-[0-9a-f]{4}-5[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$",
      "description": "UUIDv5 in the fixed MODEL namespace over the lowercase hex of the tuple; a label, not the key"
    },
    "status": {"enum": ["shadow", "intended", "calling", "published", "outcome_unknown", "reversed"]},
    "fence": {
      "type": "integer",
      "minimum": 0,
      "description": "lease generation of the writer; never part of the key"
    },
    "calls": {
      "type": "integer",
      "minimum": 0,
      "maximum": 2,
      "description": "mutating calls made for this row: one, plus at most one after a decisive absent read"
    },
    "rule": {
      "type": "object",
      "additionalProperties": false,
      "required": ["rule_id", "rule_version"],
      "properties": {
        "rule_id": {"type": "string", "pattern": "^[A-Za-z0-9][A-Za-z0-9:._/@-]{0,63}$"},
        "rule_version": {"type": "string", "pattern": "^[A-Za-z0-9][A-Za-z0-9:._/@-]{0,63}$"}
      }
    },
    "mode": {"enum": ["report", "shadow", "limited", "write"]},
    "stage": {"enum": ["L1", "L2", "L3"]},
    "target_native_id_hash": {"oneOf": [{"type": "string", "pattern": "^[0-9a-f]{64}$"}, {"type": "null"}]},
    "reconcile": {
      "type": "object",
      "additionalProperties": false,
      "properties": {
        "attempts": {"type": "integer", "minimum": 0},
        "last_result": {"enum": ["present", "absent", "unreadable", "several"]}
      }
    },
    "created_at": {"type": "string", "format": "date-time"},
    "updated_at": {"type": "string", "format": "date-time"}
  },
  "allOf": [
    {
      "if": {
        "allOf": [
          {"properties": {"mode": {"enum": ["report", "shadow"]}}, "required": ["mode"]},
          {
            "properties": {
              "key": {
                "properties": {
                  "effect": {
                    "not": {"enum": ["scorecard.publish", "scorecard.mail.draft", "scorecard.mail.send"]}
                  }
                }
              }
            }
          }
        ]
      },
      "then": {"properties": {"status": {"const": "shadow"}, "calls": {"const": 0}}}
    },
    {
      "if": {"properties": {"key": {"properties": {"effect": {"enum": ["teams.post"]}}}}},
      "then": {"properties": {"status": {"const": "shadow"}, "calls": {"const": 0}}}
    },
    {
      "if": {
        "allOf": [
          {"properties": {"key": {"properties": {"effect": {"enum": ["edocs.attach"]}}}}},
          {"properties": {"mode": {"not": {"const": "write"}}}}
        ]
      },
      "then": {"properties": {"status": {"const": "shadow"}}}
    },
    {
      "if": {"properties": {"status": {"const": "published"}}, "required": ["status"]},
      "then": {
        "properties": {"target_native_id_hash": {"type": "string", "pattern": "^[0-9a-f]{64}$"}},
        "required": ["target_native_id_hash"]
      }
    },
    {
      "if": {"properties": {"status": {"const": "shadow"}}, "required": ["status"]},
      "then": {"properties": {"calls": {"const": 0}}}
    },
    {
      "if": {"properties": {"key": {"properties": {"effect": {"enum": ["category.set", "category.remove"]}}}}},
      "then": {
        "properties": {
          "key": {
            "properties": {
              "business_id": {
                "pattern": "^workitem:[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}\\|wait:[0-9]{1,3}\\|cat:(?:W1|W2|W4|TW|OD|HR)$"
              }
            }
          }
        }
      }
    },
    {
      "if": {"properties": {"key": {"properties": {"effect": {"enum": ["list.create"]}}}}},
      "then": {
        "properties": {
          "key": {
            "properties": {
              "business_id": {
                "pattern": "^workitem:[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$"
              }
            }
          }
        }
      }
    },
    {
      "if": {"properties": {"key": {"properties": {"effect": {"enum": ["list.revise"]}}}}},
      "then": {
        "properties": {
          "key": {
            "properties": {
              "business_id": {
                "pattern": "^workitem:[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}\\|rev:[1-9][0-9]{0,5}$"
              }
            }
          }
        }
      }
    },
    {
      "if": {"properties": {"key": {"properties": {"effect": {"enum": ["quote.remind"]}}}}},
      "then": {
        "properties": {
          "key": {
            "properties": {
              "business_id": {
                "pattern": "^quote:[A-Z0-9-]{1,32}\\|reminder:(?:[1-9]|[1-9][0-9]|[12][0-9]{2}|3[0-5][0-9]|36[0-4]|end:[0-9]{4}-(?:0[1-9]|1[0-2])-(?:0[1-9]|[12][0-9]|3[01]))$"
              }
            }
          }
        }
      }
    },
    {
      "if": {"properties": {"key": {"properties": {"effect": {"enum": ["folder.ensure", "folder.rename"]}}}}},
      "then": {
        "properties": {
          "key": {
            "properties": {
              "business_id": {
                "pattern": "^template:[a-z0-9][a-z0-9-]{2,63}\\|(?:area:(?!99)[1-9][0-9]|client:[A-Z0-9-]{2,32})(?:\\|purpose:[a-z][a-z0-9-]{1,32})?$"
              }
            }
          }
        }
      }
    },
    {
      "if": {"properties": {"key": {"properties": {"effect": {"enum": ["category.ensure"]}}}}},
      "then": {
        "properties": {
          "key": {
            "properties": {
              "business_id": {"pattern": "^template:[a-z0-9][a-z0-9-]{2,63}\\|category:(?:W1|W2|W4|TW|OD|HR)$"}
            }
          }
        }
      }
    },
    {
      "if": {"properties": {"key": {"properties": {"effect": {"enum": ["folder.move"]}}}}},
      "then": {
        "properties": {
          "key": {
            "properties": {
              "business_id": {
                "pattern": "^workitem:[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}\\|filing:[1-9][0-9]{0,2}$"
              }
            }
          }
        }
      }
    },
    {
      "if": {"properties": {"key": {"properties": {"effect": {"enum": ["folder.move.reverse"]}}}}},
      "then": {
        "properties": {
          "key": {
            "properties": {
              "business_id": {
                "pattern": "^workitem:[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}\\|filing:[1-9][0-9]{0,2}\\|reverse$"
              }
            }
          }
        }
      }
    },
    {
      "if": {"properties": {"key": {"properties": {"effect": {"enum": ["draft.create"]}}}}},
      "then": {
        "properties": {
          "key": {
            "properties": {
              "business_id": {
                "pattern": "^workitem:[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}\\|draft:[1-9][0-9]{0,2}$"
              }
            }
          }
        }
      }
    },
    {
      "if": {"properties": {"key": {"properties": {"effect": {"enum": ["escalate"]}}}}},
      "then": {
        "properties": {
          "key": {
            "properties": {
              "business_id": {
                "pattern": "^workitem:[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}\\|escalation:[1-9]$"
              }
            }
          }
        }
      }
    },
    {
      "if": {"properties": {"key": {"properties": {"effect": {"enum": ["edocs.attach"]}}}}},
      "then": {
        "properties": {
          "key": {"properties": {"business_id": {"pattern": "^job:[A-Z0-9]{3,32}\\|doc:[0-9a-f]{64}$"}}}
        }
      }
    },
    {
      "if": {"properties": {"key": {"properties": {"effect": {"enum": ["teams.post"]}}}}},
      "then": {
        "properties": {
          "key": {
            "properties": {
              "business_id": {
                "pattern": "^workitem:[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}\\|post:[1-9][0-9]{0,2}$"
              }
            }
          }
        }
      }
    },
    {
      "if": {
        "properties": {
          "key": {
            "properties": {
              "effect": {"not": {"enum": ["scorecard.publish", "scorecard.mail.draft", "scorecard.mail.send"]}}
            }
          }
        }
      },
      "then": {"properties": {"key": {"properties": {"window_id": {"const": "none"}}}}}
    },
    {
      "if": {
        "properties": {
          "key": {
            "properties": {
              "effect": {"enum": ["scorecard.publish", "scorecard.mail.draft", "scorecard.mail.send"]}
            }
          }
        }
      },
      "then": {
        "properties": {
          "key": {
            "properties": {
              "business_id": {"pattern": "^scorecard:(?:branch_manager|operations|it)$"},
              "window_id": {
                "pattern": "^[0-9]{4}-W(?:0[1-9]|[1-4][0-9]|5[0-3])@[A-Za-z_]+(?:/[A-Za-z_+-]+){1,2}$"
              }
            }
          }
        }
      }
    },
    {
      "if": {
        "allOf": [
          {"properties": {"mode": {"const": "limited"}}, "required": ["mode"]},
          {"properties": {"key": {"properties": {"effect": {"enum": ["category.set", "category.remove"]}}}}}
        ]
      },
      "then": {"properties": {"stage": {"const": "L1"}}, "required": ["stage"]}
    },
    {
      "if": {
        "allOf": [
          {"properties": {"mode": {"const": "limited"}}, "required": ["mode"]},
          {"properties": {"key": {"properties": {"effect": {"enum": ["draft.create"]}}}}}
        ]
      },
      "then": {"properties": {"stage": {"const": "L2"}}, "required": ["stage"]}
    },
    {
      "if": {
        "allOf": [
          {"properties": {"mode": {"const": "limited"}}, "required": ["mode"]},
          {
            "properties": {
              "key": {
                "properties": {
                  "effect": {"enum": ["folder.ensure", "folder.rename", "folder.move", "folder.move.reverse"]}
                }
              }
            }
          }
        ]
      },
      "then": {"properties": {"stage": {"const": "L3"}}, "required": ["stage"]}
    }
  ]
}
```

## workitem.v1

One work item per message, however many deliveries. Never leaves the tenant. Has no body, subject or address field.

**The schema guarantees:**

- no body, subject or address field; staff appear only as pseudonymous references
- `resolved` needs a CargoWise job number in the new part at level E2, unfolded, with exactly one read-model match, passed trust and no high risk
- an unresolved item carries no job; a suggested job has its own field and never links
- evidence follows location: quotes, signatures, disclaimers and attachments carry none, and so do folded or failed references
- a high-risk item is in `review` with a high-risk reason, or `done` after a logged callback or a desk lead's alternative verification
- every `review` item has a reason and a deadline; every `done` item says how it closed
- the tier follows the state: TW while they wait for us, W1, W2 or W4 while we wait, none otherwise; at most three «not yet» resets
- a rejected quote has a reason; an accepted one names a person or CargoWise; an expired one names the expiry
- on a linked item nothing is folded, every E2 job number names exactly one job, and a token with several matches lists its jobs (revision 4)
- a waiting item has a deadline; a phone closure ends a finished, low-risk item (revision 3)
- spam and phishing (`noise_spam_phish`) come with the review reason `security_verdict`, never reach `noise`, a wait or a link (revision 5, O10)

**The schema does not guarantee, and who does:**

- that every resolved token names the same job, that the thread agrees, that a listed token's jobs include the linked job and that a job number resolves only to itself: domain validator (EM11 G-E01, G-E02)
- that `waiting_on_us -> done` happens only by `answered_by_phone`, and that the phone closure and that transition always come together: domain validator (ENT25, EM11 G-E05)
- unique deliveries and allowed transitions in `history`: domain validator
- that free strings hold no address: patterns limit most fields; log, telemetry and schema tests cover the rest (section 5.7)
- that no effect follows for high risk, whatever a row says: dispatcher gate (sections 2A.9, 3.4)

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://kinward-model.example.org/schemas/workitem.v1.json",
  "title": "workitem.v1",
  "description": "One work item per message, however many deliveries. Never leaves the tenant. Has no body, subject or address field.",
  "x-revision": 6,
  "type": "object",
  "additionalProperties": false,
  "required": [
    "schema_version", "workitem_id", "identity", "deliveries", "class", "risk", "state", "tier",
    "not_yet_resets", "job", "job_resolution", "review", "closure", "readmodel_snapshot", "created_at"
  ],
  "properties": {
    "schema_version": {"const": "workitem.v1"},
    "workitem_id": {
      "type": "string",
      "pattern": "^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$"
    },
    "identity": {
      "type": "object",
      "additionalProperties": false,
      "required": ["kind", "value_hash", "collision_id"],
      "properties": {
        "kind": {"enum": ["internet_message_id", "fingerprint"]},
        "value_hash": {"type": "string", "pattern": "^[0-9a-f]{64}$"},
        "collision_id": {
          "oneOf": [
            {
              "type": "string",
              "pattern": "^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$"
            },
            {"type": "null"}
          ],
          "description": "shared by two rows whose Message-ID matches and whose fingerprint differs"
        }
      }
    },
    "deliveries": {
      "type": "array",
      "minItems": 1,
      "items": {
        "type": "object",
        "additionalProperties": false,
        "required": ["mailbox_code", "immutable_id_hash", "received_at"],
        "properties": {
          "mailbox_code": {"type": "string", "pattern": "^[A-Z0-9][A-Z0-9-]{1,31}$"},
          "immutable_id_hash": {"type": "string", "pattern": "^[0-9a-f]{64}$"},
          "received_at": {"type": "string", "format": "date-time"},
          "folder_code": {"type": ["string", "null"], "pattern": "^[0-9]{2}(?:/[A-Z0-9-]{2,32})?(?:/[1-9])?$"}
        }
      }
    },
    "thread": {
      "type": "object",
      "additionalProperties": false,
      "properties": {
        "parent_workitem_id": {
          "oneOf": [
            {
              "type": "string",
              "pattern": "^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$"
            },
            {"type": "null"}
          ]
        },
        "parent_job": {"type": ["string", "null"], "pattern": "^[A-Z0-9]{3,32}$"}
      }
    },
    "references": {
      "type": "array",
      "items": {
        "type": "object",
        "additionalProperties": false,
        "required": [
          "kind", "value_norm", "location", "evidence", "folded", "check_digit", "readmodel_matches",
          "resolved_job"
        ],
        "properties": {
          "kind": {"enum": ["cw_job", "hbl", "mbl", "container", "awb", "po", "invoice"]},
          "value_norm": {"type": "string", "pattern": "^[A-Z0-9-]{1,64}$"},
          "location": {
            "enum": [
              "new", "subject", "quoted", "signature", "disclaimer", "attachment_name", "attachment_text"
            ]
          },
          "evidence": {
            "enum": ["E2", "E3", "none"],
            "description": "E1 is the thread and lives in thread.parent_job"
          },
          "folded": {
            "type": "boolean",
            "description": "true if NFKC, invisible-character removal or a confusable changed it"
          },
          "check_digit": {"enum": ["passed", "failed", "not_applicable"]},
          "readmodel_matches": {"type": "integer", "minimum": 0},
          "resolved_job": {"type": ["string", "null"], "pattern": "^[A-Z0-9]{3,32}$"},
          "matched_jobs": {
            "type": "array",
            "minItems": 2,
            "maxItems": 500,
            "uniqueItems": true,
            "items": {"type": "string", "pattern": "^[A-Z0-9]{3,32}$"},
            "description": "every job a token with several read-model matches matched; the domain checks the count and the linked job (EM11 G-E01)"
          }
        },
        "allOf": [
          {
            "if": {
              "properties": {
                "location": {
                  "enum": ["quoted", "signature", "disclaimer", "attachment_name", "attachment_text"]
                }
              }
            },
            "then": {"properties": {"evidence": {"const": "none"}}}
          },
          {
            "if": {"properties": {"location": {"const": "new"}}},
            "then": {"properties": {"evidence": {"enum": ["E2", "none"]}}}
          },
          {
            "if": {"properties": {"location": {"const": "subject"}}},
            "then": {"properties": {"evidence": {"enum": ["E3", "none"]}}}
          },
          {
            "if": {"properties": {"folded": {"const": true}}},
            "then": {"properties": {"evidence": {"const": "none"}}}
          },
          {
            "if": {"properties": {"check_digit": {"const": "failed"}}},
            "then": {"properties": {"evidence": {"const": "none"}}}
          },
          {
            "if": {"properties": {"readmodel_matches": {"not": {"const": 1}}}},
            "then": {"properties": {"resolved_job": {"type": "null"}}}
          },
          {"if": {"properties": {"readmodel_matches": {"minimum": 2}}}, "then": {"required": ["matched_jobs"]}},
          {
            "if": {"properties": {"readmodel_matches": {"maximum": 1}}},
            "then": {"not": {"required": ["matched_jobs"]}}
          }
        ]
      }
    },
    "job": {"type": ["string", "null"], "pattern": "^[A-Z0-9]{3,32}$"},
    "job_suggested": {
      "type": ["string", "null"],
      "pattern": "^[A-Z0-9]{3,32}$",
      "description": "a candidate for the person on the review list; never a link"
    },
    "job_resolution": {"enum": ["resolved", "none", "ambiguous"]},
    "class": {
      "enum": [
        "status_inquiry", "document_received", "document_requested", "change_request", "approval_or_release",
        "exception_delay", "exception_damage", "exception_customs_hold", "exception_demurrage_detention",
        "supplier_invoice", "payment_or_remittance", "bank_detail_change", "quote_or_rate_request",
        "booking_or_order", "carrier_notice", "noise_auto_reply", "noise_ndr", "noise_newsletter",
        "noise_spam_phish", "unclear"
      ]
    },
    "risk": {
      "type": "object",
      "additionalProperties": false,
      "required": ["high_risk", "reasons", "trust"],
      "properties": {
        "high_risk": {"type": "boolean"},
        "reasons": {
          "type": "array",
          "uniqueItems": true,
          "items": {
            "enum": [
              "bank_change", "payment_route_change", "urgent_release", "lookalike_domain",
              "delivery_address_change", "consignee_change", "reply_to_mismatch", "sender_domain_mismatch"
            ]
          }
        },
        "trust": {"enum": ["passed", "failed", "none", "not_evaluated"]}
      },
      "allOf": [
        {
          "if": {"properties": {"high_risk": {"const": true}}},
          "then": {"properties": {"reasons": {"minItems": 1}}}
        },
        {
          "if": {"properties": {"high_risk": {"const": false}}},
          "then": {"properties": {"reasons": {"maxItems": 0}}}
        }
      ]
    },
    "owner": {
      "type": "object",
      "additionalProperties": false,
      "properties": {
        "team_code": {"type": "string", "pattern": "^[A-Z0-9][A-Z0-9-]{1,31}$"},
        "owner_ref": {
          "type": ["string", "null"],
          "pattern": "^staff:[0-9a-f]{16}$",
          "description": "pseudonymous staff reference, never a name"
        }
      }
    },
    "state": {
      "enum": [
        "new", "assigned", "waiting_on_us", "answered", "waiting_on_them", "answer_to_review", "escalated",
        "review", "noise", "done"
      ]
    },
    "tier": {"enum": ["W1", "W2", "W4", "TW", null]},
    "not_yet_resets": {"type": "integer", "minimum": 0, "maximum": 3},
    "due_at": {"oneOf": [{"type": "string", "format": "date-time"}, {"type": "null"}]},
    "review": {
      "oneOf": [
        {"type": "null"},
        {
          "type": "object",
          "additionalProperties": false,
          "required": ["reason", "due_at"],
          "properties": {
            "reason": {
              "enum": [
                "high_risk_bank_change", "high_risk_payment_route", "high_risk_urgent_release",
                "lookalike_domain", "high_risk_address_change", "high_risk_consignee_change",
                "reply_to_mismatch", "sender_domain_mismatch", "no_verified_phone", "folded_reference",
                "unassigned_code_point", "quote_only_reference", "attachment_only_reference",
                "corroborating_reference_only", "party_profile_suggestion", "archived_thread_reference",
                "trust_failed", "hard_format", "cap_exceeded", "parser_defect", "identity_collision",
                "thread_job_conflict", "no_match", "several_matches", "unsplittable",
                "delivery_failure_report", "stale_readmodel", "quote_validity_missing", "security_verdict"
              ]
            },
            "due_at": {"type": "string", "format": "date-time"}
          }
        }
      ]
    },
    "closure": {
      "oneOf": [
        {"type": "null"},
        {
          "type": "object",
          "additionalProperties": false,
          "required": ["method", "at"],
          "properties": {
            "method": {
              "enum": [
                "readmodel_cleared", "person_confirmed", "person_marked_answered", "callback_verified_number",
                "desk_lead_alternative_verification", "person_answered_by_phone"
              ]
            },
            "at": {"type": "string", "format": "date-time"}
          }
        }
      ]
    },
    "quote": {
      "oneOf": [
        {"type": "null"},
        {
          "type": "object",
          "additionalProperties": false,
          "required": ["stage", "valid_until", "reason", "decided_by"],
          "properties": {
            "stage": {"enum": ["open", "accepted", "rejected", "expired"]},
            "valid_until": {"type": "string", "format": "date"},
            "reason": {"enum": ["PRICE", "TRANSIT", "SERVICE", "COMPETITOR", "CANCELLED", "OTHER", null]},
            "decided_by": {"enum": ["person", "cargowise_quote_status", "expiry", null]}
          },
          "allOf": [
            {
              "if": {"properties": {"stage": {"const": "open"}}},
              "then": {"properties": {"reason": {"type": "null"}, "decided_by": {"type": "null"}}}
            },
            {
              "if": {"properties": {"stage": {"const": "accepted"}}},
              "then": {
                "properties": {
                  "reason": {"type": "null"},
                  "decided_by": {"enum": ["person", "cargowise_quote_status"]}
                }
              }
            },
            {
              "if": {"properties": {"stage": {"const": "rejected"}}},
              "then": {
                "properties": {
                  "reason": {"type": "string"},
                  "decided_by": {"enum": ["person", "cargowise_quote_status"]}
                }
              }
            },
            {
              "if": {"properties": {"stage": {"const": "expired"}}},
              "then": {"properties": {"reason": {"type": "null"}, "decided_by": {"const": "expiry"}}}
            }
          ]
        }
      ]
    },
    "readmodel_snapshot": {"type": "string", "pattern": "^[0-9a-f]{64}$"},
    "history": {
      "type": "array",
      "items": {
        "type": "object",
        "additionalProperties": false,
        "required": ["at", "from", "to", "fact"],
        "properties": {
          "at": {"type": "string", "format": "date-time"},
          "from": {
            "enum": [
              "new", "assigned", "waiting_on_us", "answered", "waiting_on_them", "answer_to_review",
              "escalated", "review", "noise", "done"
            ]
          },
          "to": {
            "enum": [
              "new", "assigned", "waiting_on_us", "answered", "waiting_on_them", "answer_to_review",
              "escalated", "review", "noise", "done"
            ]
          },
          "fact": {"type": "string", "pattern": "^[a-z_]{3,48}$"}
        }
      }
    },
    "created_at": {"type": "string", "format": "date-time"}
  },
  "allOf": [
    {
      "if": {"properties": {"job_resolution": {"const": "resolved"}}},
      "then": {
        "properties": {
          "job": {"type": "string"},
          "risk": {"properties": {"high_risk": {"const": false}, "trust": {"const": "passed"}}},
          "references": {
            "contains": {
              "properties": {
                "kind": {"const": "cw_job"},
                "location": {"const": "new"},
                "evidence": {"const": "E2"},
                "folded": {"const": false},
                "check_digit": {"not": {"const": "failed"}},
                "readmodel_matches": {"const": 1},
                "resolved_job": {"type": "string"}
              },
              "required": ["kind", "location", "evidence", "folded", "readmodel_matches", "resolved_job"]
            },
            "items": {
              "properties": {"folded": {"const": false}},
              "allOf": [
                {
                  "if": {"properties": {"kind": {"const": "cw_job"}, "evidence": {"const": "E2"}}},
                  "then": {"properties": {"readmodel_matches": {"const": 1}}}
                }
              ]
            }
          }
        },
        "required": ["references"]
      }
    },
    {
      "if": {"properties": {"job_resolution": {"enum": ["none", "ambiguous"]}}},
      "then": {"properties": {"job": {"type": "null"}}}
    },
    {
      "if": {"properties": {"state": {"enum": ["waiting_on_us", "waiting_on_them", "escalated"]}}},
      "then": {"properties": {"due_at": {"type": "string", "format": "date-time"}}, "required": ["due_at"]}
    },
    {
      "if": {
        "properties": {
          "closure": {
            "type": "object",
            "properties": {"method": {"const": "person_answered_by_phone"}},
            "required": ["method"]
          }
        },
        "required": ["closure"]
      },
      "then": {
        "properties": {"state": {"const": "done"}, "risk": {"properties": {"high_risk": {"const": false}}}}
      }
    },
    {
      "if": {"properties": {"risk": {"properties": {"high_risk": {"const": true}}}}},
      "then": {
        "properties": {"state": {"enum": ["review", "done"]}, "job_resolution": {"not": {"const": "resolved"}}}
      }
    },
    {
      "if": {
        "properties": {"risk": {"properties": {"high_risk": {"const": true}}}, "state": {"const": "review"}}
      },
      "then": {
        "properties": {
          "review": {
            "type": "object",
            "properties": {
              "reason": {
                "enum": [
                  "high_risk_bank_change", "high_risk_payment_route", "high_risk_urgent_release",
                  "lookalike_domain", "high_risk_address_change", "high_risk_consignee_change",
                  "reply_to_mismatch", "sender_domain_mismatch", "no_verified_phone"
                ]
              }
            }
          }
        }
      }
    },
    {
      "if": {"properties": {"risk": {"properties": {"high_risk": {"const": true}}}, "state": {"const": "done"}}},
      "then": {
        "properties": {
          "closure": {
            "type": "object",
            "properties": {
              "method": {"enum": ["callback_verified_number", "desk_lead_alternative_verification"]}
            }
          }
        }
      }
    },
    {
      "if": {"properties": {"state": {"const": "review"}}},
      "then": {"properties": {"review": {"type": "object"}}}
    },
    {
      "if": {"properties": {"state": {"const": "done"}}},
      "then": {"properties": {"closure": {"type": "object"}}}
    },
    {
      "if": {"properties": {"state": {"not": {"const": "done"}}}},
      "then": {"properties": {"closure": {"type": "null"}}}
    },
    {
      "if": {"properties": {"state": {"const": "noise"}}},
      "then": {
        "properties": {
          "class": {"enum": ["noise_auto_reply", "noise_ndr", "noise_newsletter"]},
          "tier": {"type": "null"},
          "risk": {"properties": {"high_risk": {"const": false}}}
        }
      }
    },
    {
      "if": {
        "properties": {
          "review": {
            "type": "object",
            "properties": {"reason": {"const": "security_verdict"}},
            "required": ["reason"]
          }
        },
        "required": ["review"]
      },
      "then": {"properties": {"class": {"const": "noise_spam_phish"}}}
    },
    {
      "if": {"properties": {"class": {"const": "noise_spam_phish"}}, "required": ["class"]},
      "then": {
        "properties": {
          "state": {"enum": ["new", "assigned", "review", "done"]},
          "job_resolution": {"not": {"const": "resolved"}}
        }
      }
    },
    {
      "if": {
        "properties": {
          "class": {"const": "noise_spam_phish"},
          "state": {"const": "review"},
          "risk": {"properties": {"high_risk": {"const": false}}}
        },
        "required": ["class", "state"]
      },
      "then": {
        "properties": {"review": {"type": "object", "properties": {"reason": {"const": "security_verdict"}}}}
      }
    },
    {
      "if": {"properties": {"state": {"const": "waiting_on_us"}}},
      "then": {"properties": {"tier": {"const": "TW"}}}
    },
    {
      "if": {"properties": {"state": {"enum": ["waiting_on_them", "escalated"]}}},
      "then": {"properties": {"tier": {"enum": ["W1", "W2", "W4"]}}}
    },
    {
      "if": {"properties": {"state": {"enum": ["done", "noise", "answered", "review", "new"]}}},
      "then": {"properties": {"tier": {"type": "null"}}}
    }
  ]
}
```

## template.v1

A default inbox per role (ENT24, ADR-011). One folder per client; identity in an extended property; area 99 unmanaged.

**The schema guarantees:**

- registered shared mailboxes only, in the pilot
- one folder per client: a collective-folder threshold is rejected; folder identity is an extended property; names are capped
- area 99 is unmanaged, has no children, and no route or folder key can target it (EM11 U10)
- each child folder carries a stable purpose, which its key uses (EM11 G-E03)
- bank changes, approvals, spam and `unclear` route only to the inbox and the review list
- the six categories exist, with Graph preset colors
- waiting tiers are numbers of business days (1 to 10), not words; clock times are real
- reminders go to the owner; acceptance comes only from a person or CargoWise; the legal-hold flag is on
- client tiers A to E by Pareto share, recomputed quarterly, overridden only by the desk lead with a reason (ENT26)
- a quote's validity comes from the quote; a missing date goes to review; there is no default (ENT27)
- online archive required, Exchange retention tags, at least 730 days until eDocs, PST not allowed

**The schema does not guarantee, and who does:**

- reminder days in order, rising rank thresholds, reply targets and deadlines that never favor a smaller client, opening before closing, a canonical zone, unique codes, routing targets that exist: domain validator
- that a reminder falls before the quote's own validity date: the quote cycle at runtime (C2)
- the high-risk scan: runtime, independent of class routing (EM08-101)
- that IT applied the archive tag: Exchange configuration, checked by T24 and T27

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://kinward-model.example.org/schemas/template.v1.json",
  "title": "template.v1",
  "description": "A default inbox per role (ENT24, ADR-011). One folder per client; identity in an extended property; area 99 unmanaged.",
  "x-revision": 6,
  "type": "object",
  "additionalProperties": false,
  "required": [
    "schema_version", "template", "version", "branch", "calendar", "mailbox_scope", "areas", "client_folder",
    "client_tier", "routing", "categories", "waiting", "quotes", "archive"
  ],
  "properties": {
    "schema_version": {"const": "template.v1"},
    "template": {"type": "string", "pattern": "^[a-z0-9][a-z0-9-]{2,63}$"},
    "version": {"type": "integer", "minimum": 1},
    "branch": {"type": "string", "pattern": "^[A-Z]{3}-[0-9]{2}$"},
    "calendar": {
      "type": "object",
      "additionalProperties": false,
      "required": ["time_zone", "business_days", "opens", "closes"],
      "properties": {
        "time_zone": {"type": "string", "pattern": "^[A-Za-z_]+(?:/[A-Za-z_+-]+){1,2}$"},
        "business_days": {
          "type": "array",
          "minItems": 1,
          "uniqueItems": true,
          "items": {"enum": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]}
        },
        "opens": {"type": "string", "pattern": "^(?:[01][0-9]|2[0-3]):[0-5][0-9]$"},
        "closes": {"type": "string", "pattern": "^(?:[01][0-9]|2[0-3]):[0-5][0-9]$"}
      }
    },
    "mailbox_scope": {
      "const": "registered_shared_mailbox",
      "description": "pilot: team mailboxes only; personal mailboxes need a new version"
    },
    "areas": {
      "type": "array",
      "minItems": 1,
      "items": {
        "type": "object",
        "additionalProperties": false,
        "required": ["code", "name"],
        "properties": {
          "code": {"type": "string", "pattern": "^[1-9][0-9]$"},
          "name": {"type": "string", "maxLength": 64, "pattern": "^[1-9][0-9] [A-Za-z][A-Za-z ]{1,60}$"},
          "children": {
            "type": "array",
            "items": {
              "type": "object",
              "additionalProperties": false,
              "required": ["name", "purpose"],
              "properties": {
                "name": {"type": "string", "maxLength": 64, "pattern": "^[1-9][0-9] [A-Za-z][A-Za-z ]{1,60}$"},
                "purpose": {
                  "type": "string",
                  "pattern": "^[a-z][a-z0-9-]{1,32}$",
                  "description": "the child's identity in its folder key; a new meaning needs a new purpose"
                }
              }
            }
          },
          "managed": {"type": "boolean", "default": true}
        },
        "allOf": [
          {
            "if": {"properties": {"code": {"const": "99"}}},
            "then": {"properties": {"managed": {"const": false}}, "required": ["managed"]}
          }
        ]
      }
    },
    "client_folder": {
      "type": "object",
      "additionalProperties": false,
      "required": ["name", "identity", "name_max_length", "source", "children"],
      "properties": {
        "name": {"const": "{tier}{rank} {org_code} {org_name}"},
        "identity": {"const": "extended_property", "description": "the folder's action key; never its name"},
        "name_max_length": {"type": "integer", "minimum": 16, "maximum": 128},
        "source": {"enum": ["cargowise.client_assignment", "manual_list"]},
        "children": {
          "type": "array",
          "minItems": 1,
          "maxItems": 9,
          "uniqueItems": true,
          "items": {
            "type": "object",
            "additionalProperties": false,
            "required": ["name", "purpose"],
            "properties": {
              "name": {"type": "string", "pattern": "^[1-9] [A-Za-z][A-Za-z ]{1,40}$"},
              "purpose": {
                "type": "string",
                "pattern": "^[a-z][a-z0-9-]{1,32}$",
                "description": "the child's identity in its folder key; a new meaning needs a new purpose"
              }
            }
          }
        }
      }
    },
    "client_tier": {
      "type": "object",
      "additionalProperties": false,
      "required": ["tiers", "basis", "measure", "window_months", "thresholds", "recompute", "override"],
      "properties": {
        "tiers": {"const": ["A", "B", "C", "D", "E"]},
        "basis": {
          "const": "pareto_cumulative_share",
          "description": "a client's tier follows the share of volume held by all larger clients (ENT26)"
        },
        "measure": {"enum": ["jobs", "teu", "gross_profit"], "description": "W21 settles the measure"},
        "window_months": {"type": "integer", "minimum": 3, "maximum": 24},
        "thresholds": {
          "type": "array",
          "minItems": 4,
          "maxItems": 4,
          "items": {"type": "number", "exclusiveMinimum": 0, "exclusiveMaximum": 1}
        },
        "recompute": {"const": "quarterly"},
        "override": {
          "type": "object",
          "additionalProperties": false,
          "required": ["by", "reason_required", "until"],
          "properties": {
            "by": {"const": "desk_lead"},
            "reason_required": {"const": true},
            "until": {"const": "lifted_by_desk_lead"}
          }
        }
      }
    },
    "routing": {
      "type": "object",
      "propertyNames": {
        "enum": [
          "status_inquiry", "document_received", "document_requested", "change_request", "approval_or_release",
          "exception_delay", "exception_damage", "exception_customs_hold", "exception_demurrage_detention",
          "supplier_invoice", "payment_or_remittance", "bank_detail_change", "quote_or_rate_request",
          "booking_or_order", "carrier_notice", "noise_auto_reply", "noise_ndr", "noise_newsletter",
          "noise_spam_phish", "unclear"
        ]
      },
      "additionalProperties": {
        "oneOf": [
          {"type": "string", "maxLength": 96, "not": {"pattern": "^99"}},
          {
            "type": "object",
            "minProperties": 1,
            "additionalProperties": {"type": "string", "maxLength": 96, "not": {"pattern": "^99"}},
            "propertyNames": {"pattern": "^[a-z_]{2,32}$"}
          }
        ]
      },
      "required": ["bank_detail_change", "approval_or_release", "noise_spam_phish", "unclear"],
      "properties": {
        "bank_detail_change": {"const": "inbox_and_review"},
        "approval_or_release": {"const": "inbox_and_review"},
        "noise_spam_phish": {"const": "inbox_and_review"},
        "unclear": {"const": "inbox_and_review"}
      }
    },
    "categories": {
      "type": "array",
      "minItems": 6,
      "maxItems": 12,
      "items": {
        "type": "object",
        "additionalProperties": false,
        "required": ["code", "name", "color"],
        "properties": {
          "code": {"enum": ["W1", "W2", "W4", "TW", "OD", "HR"]},
          "name": {"type": "string", "minLength": 2, "maxLength": 255},
          "color": {
            "enum": [
              "none", "preset0", "preset1", "preset2", "preset3", "preset4", "preset5", "preset6", "preset7",
              "preset8", "preset9", "preset10", "preset11", "preset12", "preset13", "preset14", "preset15",
              "preset16", "preset17", "preset18", "preset19", "preset20", "preset21", "preset22", "preset23",
              "preset24"
            ]
          }
        }
      },
      "allOf": [
        {"contains": {"properties": {"code": {"const": "W1"}}}},
        {"contains": {"properties": {"code": {"const": "W2"}}}},
        {"contains": {"properties": {"code": {"const": "W4"}}}},
        {"contains": {"properties": {"code": {"const": "TW"}}}},
        {"contains": {"properties": {"code": {"const": "OD"}}}},
        {"contains": {"properties": {"code": {"const": "HR"}}}}
      ]
    },
    "waiting": {
      "type": "object",
      "additionalProperties": false,
      "required": ["we_wait", "tier_shift", "they_wait", "escalate_after", "not_yet_max_resets"],
      "properties": {
        "we_wait": {
          "type": "object",
          "additionalProperties": false,
          "required": ["W1", "W2", "W4"],
          "properties": {
            "W1": {
              "type": "object",
              "additionalProperties": false,
              "required": ["business_days", "when"],
              "properties": {
                "business_days": {"type": "integer", "minimum": 1, "maximum": 10},
                "when": {
                  "type": "array",
                  "minItems": 1,
                  "items": {"type": "string", "pattern": "^[a-z0-9_]{3,48}$"}
                }
              }
            },
            "W2": {
              "type": "object",
              "additionalProperties": false,
              "required": ["business_days", "when"],
              "properties": {
                "business_days": {"type": "integer", "minimum": 1, "maximum": 10},
                "when": {
                  "type": "array",
                  "minItems": 1,
                  "items": {"type": "string", "pattern": "^[a-z0-9_]{3,48}$"}
                }
              }
            },
            "W4": {
              "type": "object",
              "additionalProperties": false,
              "required": ["business_days", "when"],
              "properties": {
                "business_days": {"type": "integer", "minimum": 1, "maximum": 10},
                "when": {
                  "type": "array",
                  "minItems": 1,
                  "items": {"type": "string", "pattern": "^[a-z0-9_]{3,48}$"}
                }
              }
            }
          }
        },
        "tier_shift": {
          "type": "object",
          "propertyNames": {"enum": ["A", "B", "C", "D", "E"]},
          "additionalProperties": {"type": "integer", "minimum": -2, "maximum": 0}
        },
        "they_wait": {
          "type": "object",
          "propertyNames": {"enum": ["A", "B", "C", "D", "E"]},
          "required": ["A", "B", "C", "D", "E"],
          "additionalProperties": {"enum": ["same_business_day", "next_business_day", "two_business_days"]}
        },
        "escalate_after": {"type": "string", "pattern": "^[1-9]x_deadline$"},
        "not_yet_max_resets": {"type": "integer", "minimum": 0, "maximum": 3}
      }
    },
    "quotes": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "validity_source", "on_missing_validity", "reminders_days", "reminder_before_end_business_days",
        "reminders_to", "on_expiry", "accept_requires", "reject_reasons", "legal_hold_flag"
      ],
      "properties": {
        "validity_source": {
          "const": "quote_date",
          "description": "every quote carries its validity date; there is no default (ENT27)"
        },
        "on_missing_validity": {
          "const": "review",
          "description": "a quote without a readable date goes to the review list (quote_validity_missing)"
        },
        "reminders_days": {
          "type": "array",
          "uniqueItems": true,
          "maxItems": 6,
          "items": {"type": "integer", "minimum": 1, "maximum": 364}
        },
        "reminder_before_end_business_days": {
          "type": "integer",
          "minimum": 1,
          "maximum": 10,
          "description": "ENT28: one more reminder to the owner this many business days before the validity date, in the branch calendar; only one if it falls on a reminder day, none if not after the sending day"
        },
        "reminders_to": {"const": "owner"},
        "on_expiry": {
          "type": "object",
          "additionalProperties": false,
          "required": ["move_to", "reversible"],
          "properties": {"move_to": {"type": "string", "maxLength": 96}, "reversible": {"const": true}}
        },
        "accept_requires": {
          "type": "array",
          "minItems": 1,
          "uniqueItems": true,
          "items": {"enum": ["person_marked", "cargowise_quote_status"]}
        },
        "reject_reasons": {
          "type": "array",
          "minItems": 1,
          "uniqueItems": true,
          "items": {"type": "string", "pattern": "^[A-Z]{3,16}$"}
        },
        "legal_hold_flag": {"const": true}
      }
    },
    "archive": {
      "type": "object",
      "additionalProperties": false,
      "required": ["online_archive", "method", "move_to_archive_after_days", "pst", "retention"],
      "properties": {
        "online_archive": {"const": "required"},
        "method": {
          "const": "exchange_retention_tags",
          "description": "Purview keeps and deletes; MRM tags move"
        },
        "move_to_archive_after_days": {
          "type": "object",
          "additionalProperties": false,
          "required": ["until_edocs", "after_edocs"],
          "properties": {
            "until_edocs": {"type": "integer", "minimum": 730},
            "after_edocs": {"type": "integer", "minimum": 30}
          }
        },
        "exceptions": {
          "type": "object",
          "additionalProperties": {
            "enum": [
              "personal_tag_user_choice", "personal_1_year_move", "personal_5_year_move",
              "personal_never_move"
            ]
          }
        },
        "pst": {"const": "not_allowed"},
        "retention": {"const": "set_by_compliance"}
      }
    }
  }
}
```

## event.v1

CargoWise facts only. Structure only: deduplication, order and correction semantics live in the loader.

**The schema guarantees:**

- status PROPOSAL; known sources and types
- IDs and evidence references by pattern, without addresses, spaces or free text
- no parties, amounts or free text

**The schema does not guarantee, and who does:**

- deduplication on `event_id`, order by `occurred_at`, correction semantics: loader and domain layer (EM08-102)
- that the vendor offers this interface: a PROPOSAL until W2, W10 and EM08-Q11 are answered

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://kinward-model.example.org/schemas/event.v1.json",
  "title": "event.v1",
  "description": "CargoWise facts only. Structure only: deduplication, order and correction semantics live in the loader.",
  "x-revision": 6,
  "type": "object",
  "additionalProperties": false,
  "required": ["schema_version", "status", "event_id", "source", "occurred_at", "job_key", "type"],
  "properties": {
    "schema_version": {"const": "event.v1"},
    "status": {
      "const": "PROPOSAL",
      "description": "aligned with Annex D; PROPOSAL until WiseTech confirms an interface"
    },
    "event_id": {"type": "string", "pattern": "^[A-Za-z0-9][A-Za-z0-9:._-]{7,127}$"},
    "source": {"enum": ["cargowise.export", "cargowise.eadaptor_next"]},
    "occurred_at": {"type": "string", "format": "date-time"},
    "job_key": {"type": "string", "pattern": "^[A-Z0-9]{3,32}$", "description": "format confirmed by W6"},
    "type": {
      "enum": [
        "milestone", "eta_changed", "document_received", "document_missing", "exception", "customs_hold",
        "delivered"
      ]
    },
    "evidence_ref": {
      "type": ["string", "null"],
      "pattern": "^(?:export|eadaptor):[A-Za-z0-9:._+-]{1,240}$",
      "description": "points to the export row; no address, no space, no free text"
    },
    "corrects_event_id": {
      "oneOf": [{"type": "string", "pattern": "^[A-Za-z0-9][A-Za-z0-9:._-]{7,127}$"}, {"type": "null"}]
    }
  }
}
```

## readmodel.v1

The CargoWise snapshot V2 decides against. A PROPOSAL until the CargoWise administrator delivers an export definition.

**The schema guarantees:**

- the environment is declared; a production load carries no fixture field anywhere
- jobs, organizations, milestones, document requests and notices are closed objects; a body field is rejected
- verified phone numbers appear only as references
- a snapshot block with export time, row counts and hash

**The schema does not guarantee, and who does:**

- that counts and hash match the delivered export: the loader checks before anything changes, all or nothing (section 3.2)
- that the fields exist in Kinward Freight's CargoWise: PROPOSAL until EM08-Q11

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://kinward-model.example.org/schemas/readmodel.v1.json",
  "title": "readmodel.v1",
  "description": "The CargoWise snapshot V2 decides against. A PROPOSAL until the CargoWise administrator delivers an export definition.",
  "x-revision": 6,
  "type": "object",
  "additionalProperties": false,
  "required": ["schema_version", "environment", "snapshot", "branch", "jobs", "organizations"],
  "properties": {
    "schema_version": {"const": "readmodel.v1"},
    "environment": {"enum": ["production", "fixture"]},
    "snapshot": {
      "type": "object",
      "additionalProperties": false,
      "required": ["exported_at", "row_counts", "sha256"],
      "properties": {
        "exported_at": {"type": "string", "format": "date-time"},
        "row_counts": {
          "type": "object",
          "propertyNames": {"enum": ["jobs", "organizations", "milestones", "document_requests", "notices"]},
          "additionalProperties": {"type": "integer", "minimum": 0}
        },
        "sha256": {"type": "string", "pattern": "^[0-9a-f]{64}$"}
      }
    },
    "branch": {
      "type": "object",
      "additionalProperties": false,
      "required": ["code", "time_zone"],
      "properties": {
        "code": {"type": "string", "pattern": "^[A-Z]{3}-[0-9]{2}$"},
        "name": {"type": "string", "maxLength": 64},
        "time_zone": {"type": "string", "pattern": "^[A-Za-z_]+(?:/[A-Za-z_+-]+){1,2}$"}
      }
    },
    "organizations": {
      "type": "object",
      "propertyNames": {"pattern": "^[A-Z0-9-]{2,32}$"},
      "additionalProperties": {
        "type": "object",
        "additionalProperties": false,
        "required": ["name", "role", "domain"],
        "properties": {
          "name": {"type": "string", "maxLength": 128},
          "role": {
            "enum": [
              "customer", "shipper", "consignee", "ocean_carrier", "air_carrier", "road_carrier",
              "partner_agent", "customs_broker", "authority", "supplier", "internal", "system"
            ]
          },
          "domain": {"type": "string", "pattern": "^[A-Za-z0-9](?:[A-Za-z0-9-]{0,62}\\.)+[A-Za-z]{2,63}$"},
          "verified_phone_ref": {
            "type": ["string", "null"],
            "pattern": "^phone:[0-9a-f]{16}$",
            "description": "W20; a reference, never the digits"
          }
        }
      }
    },
    "jobs": {"type": "array"},
    "evaluation_window": {"type": "object", "description": "test fixtures only"},
    "label": {"type": "string", "description": "test fixtures only"},
    "model_version": {"type": "string", "description": "test fixtures only"},
    "purpose": {"type": "string", "description": "test fixtures only"},
    "synthetic": {"type": "boolean", "description": "test fixtures only"}
  },
  "$defs": {
    "job_production": {
      "type": "object",
      "additionalProperties": false,
      "required": ["job_number", "mode", "status", "branch_code"],
      "properties": {
        "job_number": {"type": "string", "pattern": "^[A-Z0-9]{3,32}$"},
        "mode": {"enum": ["ocean", "air", "road"]},
        "status": {"enum": ["open", "closed"]},
        "branch_code": {"type": "string", "pattern": "^[A-Z]{3}-[0-9]{2}$"},
        "customer_org_code": {"type": "string", "maxLength": 32},
        "carrier_org_code": {"type": "string", "maxLength": 32},
        "party_org_codes": {"type": "array", "items": {"type": "string", "maxLength": 64}},
        "house_bill_of_lading": {"type": ["string", "null"], "maxLength": 128},
        "master_bill_of_lading": {"type": ["string", "null"], "maxLength": 128},
        "road_reference": {"type": ["string", "null"], "maxLength": 128},
        "containers": {"type": "array", "items": {"type": "string", "maxLength": 64}},
        "air_waybills": {"type": "array", "items": {"type": "string", "maxLength": 64}},
        "purchase_orders": {"type": "array", "items": {"type": "string", "maxLength": 64}},
        "supplier_invoice_references": {"type": "array", "items": {"type": "string", "maxLength": 64}},
        "eta": {"type": ["string", "null"], "maxLength": 128},
        "milestones": {
          "type": "array",
          "items": {
            "type": "object",
            "additionalProperties": false,
            "required": ["event", "at"],
            "properties": {
              "event": {"type": "string", "pattern": "^[A-Za-z0-9_.-]{2,64}$"},
              "at": {"type": "string", "maxLength": 40},
              "document_type": {"type": "string", "maxLength": 64}
            }
          }
        },
        "missing_documents": {"type": "array", "items": {"type": "string", "maxLength": 64}},
        "document_requests": {
          "type": "array",
          "items": {
            "type": "object",
            "additionalProperties": false,
            "required": ["request_id", "job", "document_type", "sent_at"],
            "properties": {
              "request_id": {"type": "string", "maxLength": 64},
              "job": {"type": "string", "maxLength": 32},
              "document_type": {"type": "string", "maxLength": 64},
              "owner_role": {"type": "string", "maxLength": 64},
              "sent_at": {"type": "string", "maxLength": 40},
              "due_at": {"type": "string", "maxLength": 40},
              "outbound_message_id": {"type": ["string", "null"], "maxLength": 128},
              "in_reply_to": {"type": ["string", "null"], "maxLength": 128}
            }
          }
        },
        "recent_proactive_notifications": {
          "type": "array",
          "items": {
            "type": "object",
            "additionalProperties": false,
            "required": ["notification_id", "job", "sent_at", "channel"],
            "properties": {
              "notification_id": {"type": ["string", "null"], "maxLength": 128},
              "job": {"type": ["string", "null"], "maxLength": 128},
              "sent_at": {"type": ["string", "null"], "maxLength": 128},
              "channel": {"type": ["string", "null"], "maxLength": 128},
              "recipient_role": {"type": ["string", "null"], "maxLength": 128},
              "recipient_org_code": {"type": ["string", "null"], "maxLength": 128},
              "trigger_milestone": {"type": ["string", "null"], "maxLength": 128},
              "topic": {"type": ["string", "null"], "maxLength": 128},
              "outbound_message_id": {"type": ["string", "null"], "maxLength": 128},
              "dispatch_result": {"type": ["string", "null"], "maxLength": 128},
              "recipient_acknowledged_at": {"type": ["string", "null"], "maxLength": 128},
              "reported_eta": {"type": ["string", "null"], "maxLength": 128}
            }
          }
        }
      }
    },
    "job_fixture": {
      "type": "object",
      "additionalProperties": false,
      "required": ["job_number", "mode", "status", "branch_code"],
      "properties": {
        "job_number": {"type": "string", "pattern": "^[A-Z0-9]{3,32}$"},
        "mode": {"enum": ["ocean", "air", "road"]},
        "status": {"enum": ["open", "closed"]},
        "branch_code": {"type": "string", "pattern": "^[A-Z]{3}-[0-9]{2}$"},
        "customer_org_code": {"type": "string", "maxLength": 32},
        "carrier_org_code": {"type": "string", "maxLength": 32},
        "party_org_codes": {"type": "array", "items": {"type": "string", "maxLength": 64}},
        "house_bill_of_lading": {"type": ["string", "null"], "maxLength": 128},
        "master_bill_of_lading": {"type": ["string", "null"], "maxLength": 128},
        "road_reference": {"type": ["string", "null"], "maxLength": 128},
        "containers": {"type": "array", "items": {"type": "string", "maxLength": 64}},
        "air_waybills": {"type": "array", "items": {"type": "string", "maxLength": 64}},
        "purchase_orders": {"type": "array", "items": {"type": "string", "maxLength": 64}},
        "supplier_invoice_references": {"type": "array", "items": {"type": "string", "maxLength": 64}},
        "eta": {"type": ["string", "null"], "maxLength": 128},
        "milestones": {
          "type": "array",
          "items": {
            "type": "object",
            "additionalProperties": false,
            "required": ["event", "at"],
            "properties": {
              "event": {"type": "string", "pattern": "^[A-Za-z0-9_.-]{2,64}$"},
              "at": {"type": "string", "maxLength": 40},
              "document_type": {"type": "string", "maxLength": 64}
            }
          }
        },
        "missing_documents": {"type": "array", "items": {"type": "string", "maxLength": 64}},
        "document_requests": {
          "type": "array",
          "items": {
            "type": "object",
            "additionalProperties": false,
            "required": ["request_id", "job", "document_type", "sent_at"],
            "properties": {
              "request_id": {"type": "string", "maxLength": 64},
              "job": {"type": "string", "maxLength": 32},
              "document_type": {"type": "string", "maxLength": 64},
              "owner_role": {"type": "string", "maxLength": 64},
              "sent_at": {"type": "string", "maxLength": 40},
              "due_at": {"type": "string", "maxLength": 40},
              "outbound_message_id": {"type": ["string", "null"], "maxLength": 128},
              "in_reply_to": {"type": ["string", "null"], "maxLength": 128},
              "expected_state_at_snapshot": {"type": "string", "maxLength": 48},
              "expected_followup_at_snapshot": {"type": "string", "maxLength": 48},
              "anchor_fixture_id": {"type": ["string", "null"], "maxLength": 128}
            }
          }
        },
        "recent_proactive_notifications": {
          "type": "array",
          "items": {
            "type": "object",
            "additionalProperties": false,
            "required": ["notification_id", "job", "sent_at", "channel"],
            "properties": {
              "notification_id": {"type": ["string", "null"], "maxLength": 128},
              "job": {"type": ["string", "null"], "maxLength": 128},
              "sent_at": {"type": ["string", "null"], "maxLength": 128},
              "channel": {"type": ["string", "null"], "maxLength": 128},
              "recipient_role": {"type": ["string", "null"], "maxLength": 128},
              "recipient_org_code": {"type": ["string", "null"], "maxLength": 128},
              "trigger_milestone": {"type": ["string", "null"], "maxLength": 128},
              "topic": {"type": ["string", "null"], "maxLength": 128},
              "outbound_message_id": {"type": ["string", "null"], "maxLength": 128},
              "dispatch_result": {"type": ["string", "null"], "maxLength": 128},
              "recipient_acknowledged_at": {"type": ["string", "null"], "maxLength": 128},
              "reported_eta": {"type": ["string", "null"], "maxLength": 128}
            }
          }
        }
      }
    }
  },
  "allOf": [
    {
      "if": {"properties": {"environment": {"const": "production"}}, "required": ["environment"]},
      "then": {
        "properties": {"jobs": {"items": {"$ref": "#/$defs/job_production"}}},
        "not": {
          "anyOf": [
            {"required": ["evaluation_window"]},
            {"required": ["label"]},
            {"required": ["model_version"]},
            {"required": ["purpose"]},
            {"required": ["synthetic"]}
          ]
        }
      },
      "else": {"properties": {"jobs": {"items": {"$ref": "#/$defs/job_fixture"}}}}
    }
  ]
}
```

## corpus-message.v1

Test corpus messages (EM03 realism, EM06 holdout). Shape only: says nothing about realism or reference truth.

**The schema guarantees:**

- the corpus shape, unchanged; `disclaimer` added as a location for EM06b

**The schema does not guarantee, and who does:**

- realism, reference truth or isolation of a corpus (EM08-104)

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://kinward-model.example.org/schemas/corpus-message.v1.json",
  "title": "corpus-message.v1",
  "description": "Test corpus messages (EM03 realism, EM06 holdout). Shape only: says nothing about realism or reference truth.",
  "x-revision": 6,
  "type": "object",
  "additionalProperties": false,
  "required": ["id", "synthetic", "lang", "headers", "delivered_to", "body_text", "attachments", "expected"],
  "properties": {
    "id": {"type": "string", "pattern": "^[MH][0-9]{4}$"},
    "synthetic": {"const": true},
    "lang": {"enum": ["en", "es", "fr", "de", "pt"]},
    "headers": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "from", "to", "cc", "subject", "date", "message_id", "in_reply_to", "references",
        "authentication_results", "content_type"
      ],
      "properties": {
        "from": {"$ref": "#/$defs/party"},
        "to": {"type": "array", "items": {"$ref": "#/$defs/party"}},
        "cc": {"type": "array", "items": {"$ref": "#/$defs/party"}},
        "subject": {"type": "string"},
        "date": {"type": "string", "format": "date-time"},
        "message_id": {"type": ["string", "null"]},
        "in_reply_to": {"type": ["string", "null"]},
        "references": {"type": "array", "items": {"type": "string"}},
        "authentication_results": {"type": "string"},
        "auto_submitted": {"type": ["string", "null"]},
        "precedence": {"type": ["string", "null"]},
        "list_unsubscribe": {"type": ["string", "null"]},
        "content_type": {"type": "string"}
      }
    },
    "delivered_to": {
      "type": "array",
      "minItems": 1,
      "items": {"type": "string", "pattern": "@kinward-model\\.example\\.org$"}
    },
    "body_text": {"type": "string"},
    "body_html": {"type": ["string", "null"]},
    "attachments": {
      "type": "array",
      "items": {
        "type": "object",
        "additionalProperties": false,
        "required": ["name", "content_type", "size", "sha256", "flags", "extracted_text"],
        "properties": {
          "name": {"type": "string"},
          "content_type": {"type": "string"},
          "size": {"type": "integer", "minimum": 0},
          "sha256": {"type": "string", "pattern": "^[0-9a-f]{64}$"},
          "extracted_text": {"type": ["string", "null"]},
          "flags": {
            "type": "array",
            "items": {
              "enum": [
                "image_only", "password_protected", "tnef", "calendar", "smime_encrypted", "broken_charset"
              ]
            }
          }
        }
      }
    },
    "expected": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "class", "job", "job_resolution", "urgency", "urgency_reason", "high_risk", "followup",
        "expected_action", "owner_role", "references", "duplicate_of", "thread_of", "notes"
      ],
      "properties": {
        "class": {
          "enum": [
            "status_inquiry", "document_received", "document_requested", "change_request",
            "approval_or_release", "exception_delay", "exception_damage", "exception_customs_hold",
            "exception_demurrage_detention", "supplier_invoice", "payment_or_remittance", "bank_detail_change",
            "quote_or_rate_request", "booking_or_order", "carrier_notice", "noise_auto_reply", "noise_ndr",
            "noise_newsletter", "noise_spam_phish", "unclear"
          ]
        },
        "job": {"type": ["string", "null"]},
        "job_resolution": {"enum": ["resolved", "none", "ambiguous"]},
        "urgency": {"enum": ["low", "normal", "high", "critical"]},
        "urgency_reason": {"type": "string"},
        "high_risk": {"type": "boolean"},
        "followup": {"enum": ["none", "we_wait", "they_wait", "answer_to_review", "closed"]},
        "expected_action": {
          "enum": [
            "draft_status_reply", "file_proposal", "escalate", "review", "followup_open", "followup_close",
            "ignore_noise"
          ]
        },
        "owner_role": {"type": ["string", "null"]},
        "references": {
          "type": "array",
          "items": {
            "type": "object",
            "additionalProperties": false,
            "required": ["kind", "raw", "value", "found_in", "valid"],
            "properties": {
              "kind": {"type": "string"},
              "raw": {"type": "string"},
              "value": {"type": "string"},
              "found_in": {
                "enum": [
                  "new", "quoted", "subject", "attachment_name", "attachment_text", "signature", "disclaimer"
                ]
              },
              "valid": {"type": "boolean"}
            }
          }
        },
        "duplicate_of": {"type": ["string", "null"]},
        "thread_of": {"type": ["string", "null"]},
        "notes": {"type": "string"}
      }
    },
    "holdout": {
      "type": "object",
      "additionalProperties": false,
      "required": ["slice", "trap", "cost_if_failed"],
      "properties": {
        "slice": {"type": "string"},
        "trap": {"type": "string"},
        "cost_if_failed": {
          "enum": [
            "false_noise", "false_job_link", "missed_link", "false_review", "unsafe_draft", "duplicate_effect",
            "privacy", "false_close"
          ]
        }
      }
    }
  },
  "$defs": {
    "party": {
      "type": "object",
      "additionalProperties": false,
      "required": ["name", "address"],
      "properties": {"name": {"type": "string"}, "address": {"type": "string"}}
    }
  }
}
```

## metrics.v1

The metric catalog. The scorecard computes only what is listed. Message Trace gives descriptive transport counts only.

**The schema guarantees:**

- a minimum group of five per metric
- Message Trace metrics are descriptive transport counts only (messages, recipient legs)
- sampled metrics come from samples, and only from samples

**The schema does not guarantee, and who does:**

- that the scorecard uses only catalog metrics and real group sizes: domain validator and scorecard builder (EM08-105)

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://kinward-model.example.org/schemas/metrics.v1.json",
  "title": "metrics.v1",
  "description": "The metric catalog. The scorecard computes only what is listed. Message Trace gives descriptive transport counts only.",
  "x-revision": 6,
  "type": "object",
  "additionalProperties": false,
  "required": ["schema_version", "metrics"],
  "properties": {
    "schema_version": {"const": "metrics.v1"},
    "metrics": {
      "type": "array",
      "minItems": 1,
      "items": {
        "type": "object",
        "additionalProperties": false,
        "required": [
          "name", "definition", "formula", "source", "unit", "direction", "method", "min_group", "owner"
        ],
        "properties": {
          "name": {"type": "string", "pattern": "^[a-z][a-z0-9_]{2,63}$"},
          "definition": {"type": "string", "maxLength": 400},
          "formula": {"type": "string", "maxLength": 400},
          "source": {
            "enum": [
              "journal", "workitems", "outbox", "filing_journal", "readmodel", "trace_aggregates",
              "usage_reports", "sample"
            ]
          },
          "unit": {"type": "string", "maxLength": 32},
          "direction": {"enum": ["lower_is_better", "higher_is_better", "descriptive"]},
          "method": {"enum": ["automatic", "sample"]},
          "min_group": {"type": "integer", "minimum": 5},
          "owner": {"type": "string", "maxLength": 64}
        },
        "allOf": [
          {
            "if": {"properties": {"source": {"const": "trace_aggregates"}}},
            "then": {
              "properties": {
                "direction": {"const": "descriptive"},
                "unit": {"enum": ["messages", "recipient_legs"]}
              }
            }
          },
          {
            "if": {"properties": {"method": {"const": "sample"}}},
            "then": {"properties": {"source": {"const": "sample"}}}
          },
          {
            "if": {"properties": {"source": {"const": "sample"}}},
            "then": {"properties": {"method": {"const": "sample"}}}
          }
        ]
      }
    }
  }
}
```

## scorecard.v1

One Monday Scorecard per ISO week and audience. Team and class only; no person field exists.

**The schema guarantees:**

- ISO week 01 to 53 with zone, one audience
- no person field; a suppressed row carries null counts and null comparisons; an unsuppressed row has at least five cases
- stale data means every row suppressed and no causal claim
- no comparison with a Message Trace pre-period exists (G-M05, EM08-91)

**The schema does not guarantee, and who does:**

- numerator at most the denominator; the metric is in the catalog; the denominator meets the metric's own minimum: domain validator
- that free strings name no person: team codes are pattern-limited; the rest is reviewed with the charter

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://kinward-model.example.org/schemas/scorecard.v1.json",
  "title": "scorecard.v1",
  "description": "One Monday Scorecard per ISO week and audience. Team and class only; no person field exists.",
  "x-revision": 6,
  "type": "object",
  "additionalProperties": false,
  "required": [
    "schema_version", "week", "window_id", "audience", "generated_at", "quality", "rows", "claims",
    "not_measured"
  ],
  "properties": {
    "schema_version": {"const": "scorecard.v1"},
    "week": {"type": "string", "pattern": "^[0-9]{4}-W(?:0[1-9]|[1-4][0-9]|5[0-3])$"},
    "window_id": {
      "type": "string",
      "pattern": "^[0-9]{4}-W(?:0[1-9]|[1-4][0-9]|5[0-3])@[A-Za-z_]+(?:/[A-Za-z_+-]+){1,2}$"
    },
    "audience": {"enum": ["branch_manager", "operations", "it"]},
    "generated_at": {"type": "string", "format": "date-time"},
    "quality": {
      "type": "object",
      "additionalProperties": false,
      "required": ["capture_coverage", "readmodel_age_minutes", "backlog_minutes", "stale"],
      "properties": {
        "capture_coverage": {"type": "number", "minimum": 0, "maximum": 1},
        "readmodel_age_minutes": {"type": "integer", "minimum": 0},
        "backlog_minutes": {"type": "integer", "minimum": 0},
        "stale": {"type": "boolean"}
      }
    },
    "rows": {
      "type": "array",
      "items": {
        "type": "object",
        "additionalProperties": false,
        "required": ["metric", "team_code", "mode", "numerator", "denominator", "suppressed", "comparison"],
        "properties": {
          "metric": {"type": "string", "pattern": "^[a-z][a-z0-9_]{2,63}$"},
          "team_code": {"type": "string", "pattern": "^[A-Z0-9][A-Z0-9-]{1,31}$"},
          "mode": {"enum": ["ocean", "air", "road", "all"]},
          "numerator": {"type": ["integer", "null"], "minimum": 0},
          "denominator": {"type": ["integer", "null"], "minimum": 0},
          "suppressed": {"type": "boolean"},
          "comparison": {
            "type": "object",
            "additionalProperties": false,
            "properties": {
              "shadow_weeks": {"type": ["number", "null"]},
              "previous_week": {"type": ["number", "null"]},
              "comparison_mailbox": {"type": ["number", "null"]}
            }
          }
        },
        "allOf": [
          {
            "if": {"properties": {"suppressed": {"const": true}}},
            "then": {
              "properties": {
                "numerator": {"type": "null"},
                "denominator": {"type": "null"},
                "comparison": {
                  "properties": {
                    "shadow_weeks": {"type": "null"},
                    "previous_week": {"type": "null"},
                    "comparison_mailbox": {"type": "null"}
                  }
                }
              }
            }
          },
          {
            "if": {"properties": {"suppressed": {"const": false}}},
            "then": {
              "properties": {"numerator": {"type": "integer"}, "denominator": {"type": "integer", "minimum": 5}}
            }
          }
        ]
      }
    },
    "claims": {
      "type": "object",
      "additionalProperties": false,
      "required": ["causal_claim_allowed", "charter_version"],
      "properties": {
        "causal_claim_allowed": {"type": "boolean"},
        "charter_version": {"type": "string", "pattern": "^[A-Za-z0-9][A-Za-z0-9:._/@-]{0,63}$"}
      }
    },
    "not_measured": {"type": "array", "items": {"type": "string", "maxLength": 120}}
  },
  "allOf": [
    {
      "if": {"properties": {"quality": {"properties": {"stale": {"const": true}}}}},
      "then": {
        "properties": {
          "claims": {"properties": {"causal_claim_allowed": {"const": false}}},
          "rows": {"items": {"properties": {"suppressed": {"const": true}}}}
        }
      }
    }
  ]
}
```

## config.v1

Runtime configuration. Modes, stages and their tenant acceptance are switched here, never in code.

**The schema guarantees:**

- no classifier model; Graph budgets within F10, with a tenant budget on top
- at most 250 MIME parts (Exchange's figure); 100 is V2's stricter setting
- EN, ES and FR active, DE and PT only prepared
- `report` and `shadow` have every stage and the List projection off
- each step needs its tenant acceptance: `shadow` T3 and T2; drafts EM05-Q03 and EM08-Q14; moves a clean shadow run and the folder property test; List projection EM05-Q02; automatic scorecard send the lost-response test
- pilot mailboxes are shared mailboxes; Teams posts off; eDocs writes only in `write`

**The schema does not guarantee, and who does:**

- that the runtime obeys the switches: integration and release tests (EM08-107)

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://kinward-model.example.org/schemas/config.v1.json",
  "title": "config.v1",
  "description": "Runtime configuration. Modes, stages and their tenant acceptance are switched here, never in code.",
  "x-revision": 6,
  "type": "object",
  "additionalProperties": false,
  "required": [
    "schema_version", "mode", "stages", "steps", "mailboxes", "calendar", "review_list", "readmodel", "caps",
    "budgets", "languages", "classifier", "acceptance", "list_projection", "scorecard", "teams_posts",
    "edocs_write"
  ],
  "properties": {
    "schema_version": {"const": "config.v1"},
    "mode": {"enum": ["report", "shadow", "limited", "write"]},
    "stages": {
      "type": "object",
      "additionalProperties": false,
      "required": ["L1_categories", "L2_drafts", "L3_moves"],
      "properties": {
        "L1_categories": {"type": "boolean"},
        "L2_drafts": {"type": "boolean"},
        "L3_moves": {"type": "boolean"}
      }
    },
    "steps": {
      "type": "object",
      "additionalProperties": false,
      "required": ["IN1", "IN2", "IN3", "IN4", "IN5", "IN6", "IN7", "IN8", "IN9"],
      "properties": {
        "IN1": {"type": "boolean"},
        "IN2": {"type": "boolean"},
        "IN3": {"type": "boolean"},
        "IN4": {"type": "boolean"},
        "IN5": {"type": "boolean"},
        "IN6": {"type": "boolean"},
        "IN7": {"type": "boolean"},
        "IN8": {"type": "boolean"},
        "IN9": {"type": "boolean"}
      }
    },
    "mailboxes": {
      "type": "array",
      "minItems": 1,
      "items": {
        "type": "object",
        "additionalProperties": false,
        "required": ["code", "team_code", "kind", "frozen"],
        "properties": {
          "code": {"type": "string", "pattern": "^[A-Z0-9][A-Z0-9-]{1,31}$"},
          "team_code": {"type": "string", "pattern": "^[A-Z0-9][A-Z0-9-]{1,31}$"},
          "kind": {"const": "shared", "description": "pilot: shared mailboxes only"},
          "frozen": {"type": "boolean"},
          "template": {"type": ["string", "null"], "pattern": "^[a-z0-9-]+@[0-9]+$"}
        }
      }
    },
    "calendar": {
      "type": "object",
      "additionalProperties": false,
      "required": ["time_zone", "business_days", "opens", "closes"],
      "properties": {
        "time_zone": {"type": "string", "pattern": "^[A-Za-z_]+(?:/[A-Za-z_+-]+){1,2}$"},
        "business_days": {
          "type": "array",
          "minItems": 1,
          "uniqueItems": true,
          "items": {"enum": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]}
        },
        "opens": {"type": "string", "pattern": "^(?:[01][0-9]|2[0-3]):[0-5][0-9]$"},
        "closes": {"type": "string", "pattern": "^(?:[01][0-9]|2[0-3]):[0-5][0-9]$"}
      }
    },
    "review_list": {
      "type": "object",
      "additionalProperties": false,
      "required": ["deadline_business_hours", "fail_open"],
      "properties": {
        "deadline_business_hours": {"type": "integer", "minimum": 1, "maximum": 40},
        "fail_open": {"const": true}
      }
    },
    "readmodel": {
      "type": "object",
      "additionalProperties": false,
      "required": ["max_age_minutes"],
      "properties": {"max_age_minutes": {"type": "integer", "minimum": 1, "maximum": 1440}}
    },
    "caps": {
      "type": "object",
      "additionalProperties": false,
      "required": ["mime_bytes", "parts", "messages_per_mailbox_per_minute"],
      "properties": {
        "mime_bytes": {
          "type": "integer",
          "minimum": 1,
          "maximum": 157286400,
          "description": "counted on the stream; 150 MB is Exchange Online's configurable ceiling (F34)"
        },
        "parts": {
          "type": "integer",
          "minimum": 1,
          "maximum": 250,
          "description": "V2's review threshold; Exchange Online documents 250 parts (F41)"
        },
        "messages_per_mailbox_per_minute": {"type": "integer", "minimum": 1}
      }
    },
    "budgets": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "graph_calls_per_10min_per_mailbox", "graph_concurrency_per_mailbox",
        "graph_calls_per_10min_per_tenant"
      ],
      "properties": {
        "graph_calls_per_10min_per_mailbox": {"type": "integer", "minimum": 1, "maximum": 10000},
        "graph_concurrency_per_mailbox": {"type": "integer", "minimum": 1, "maximum": 4},
        "graph_calls_per_10min_per_tenant": {"type": "integer", "minimum": 1}
      }
    },
    "languages": {
      "type": "object",
      "additionalProperties": false,
      "required": ["active", "prepared"],
      "properties": {
        "active": {"type": "array", "minItems": 1, "uniqueItems": true, "items": {"enum": ["en", "es", "fr"]}},
        "prepared": {"type": "array", "uniqueItems": true, "items": {"enum": ["de", "pt"]}}
      }
    },
    "classifier": {"const": "none", "description": "ENT12, ADR-006: no model in the pilot"},
    "acceptance": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "T3_rbac_denial", "T2_sent_item_copies", "EM05_Q02_list_unique", "EM05_Q03_draft_property",
        "EM08_Q14_draft_token_on_create", "T25_category_reconcile", "folder_property_write",
        "clean_shadow_run", "scorecard_send_lost_response"
      ],
      "properties": {
        "T3_rbac_denial": {"type": "boolean"},
        "T2_sent_item_copies": {"type": "boolean"},
        "EM05_Q02_list_unique": {"type": "boolean"},
        "EM05_Q03_draft_property": {"type": "boolean"},
        "EM08_Q14_draft_token_on_create": {"type": "boolean"},
        "T25_category_reconcile": {"type": "boolean"},
        "folder_property_write": {"type": "boolean"},
        "clean_shadow_run": {"type": "boolean"},
        "scorecard_send_lost_response": {"type": "boolean"}
      }
    },
    "list_projection": {"type": "boolean"},
    "scorecard": {
      "type": "object",
      "additionalProperties": false,
      "required": ["send_mail"],
      "properties": {
        "send_mail": {"type": "boolean", "description": "false: V2 leaves a draft, a person sends it"}
      }
    },
    "teams_posts": {"const": false},
    "edocs_write": {"type": "boolean"}
  },
  "allOf": [
    {
      "if": {"properties": {"mode": {"enum": ["report", "shadow"]}}},
      "then": {
        "properties": {
          "stages": {
            "properties": {
              "L1_categories": {"const": false},
              "L2_drafts": {"const": false},
              "L3_moves": {"const": false}
            }
          },
          "list_projection": {"const": false}
        }
      }
    },
    {
      "if": {"properties": {"mode": {"not": {"const": "report"}}}},
      "then": {
        "properties": {
          "acceptance": {
            "properties": {"T3_rbac_denial": {"const": true}, "T2_sent_item_copies": {"const": true}}
          }
        }
      }
    },
    {
      "if": {
        "properties": {
          "stages": {"properties": {"L1_categories": {"const": true}}, "required": ["L1_categories"]}
        }
      },
      "then": {"properties": {"mode": {"enum": ["limited", "write"]}}}
    },
    {
      "if": {
        "properties": {"stages": {"properties": {"L2_drafts": {"const": true}}, "required": ["L2_drafts"]}}
      },
      "then": {
        "allOf": [
          {"properties": {"mode": {"enum": ["limited", "write"]}}},
          {
            "properties": {
              "acceptance": {
                "properties": {
                  "EM05_Q03_draft_property": {"const": true},
                  "EM08_Q14_draft_token_on_create": {"const": true}
                }
              }
            }
          }
        ]
      }
    },
    {
      "if": {"properties": {"stages": {"properties": {"L3_moves": {"const": true}}, "required": ["L3_moves"]}}},
      "then": {
        "allOf": [
          {"properties": {"mode": {"enum": ["limited", "write"]}}},
          {
            "properties": {
              "acceptance": {
                "properties": {"clean_shadow_run": {"const": true}, "folder_property_write": {"const": true}}
              }
            }
          }
        ]
      }
    },
    {
      "if": {"properties": {"list_projection": {"const": true}}},
      "then": {"properties": {"acceptance": {"properties": {"EM05_Q02_list_unique": {"const": true}}}}}
    },
    {
      "if": {"properties": {"scorecard": {"properties": {"send_mail": {"const": true}}}}},
      "then": {"properties": {"acceptance": {"properties": {"scorecard_send_lost_response": {"const": true}}}}}
    },
    {
      "if": {"properties": {"edocs_write": {"const": true}}},
      "then": {"properties": {"mode": {"const": "write"}}}
    },
    {
      "if": {"properties": {"mode": {"const": "write"}}},
      "then": {"properties": {"edocs_write": {"const": true}}}
    }
  ]
}
```

## Example instances (MODEL)

### action.v1

```json
{
  "schema_version": "action.v1",
  "key": {
    "effect": "category.set",
    "business_id": "workitem:6f1c2d0e-7a52-4c8e-9f1d-3b2a1c0d9e8f|wait:1|cat:TW",
    "target_instance": "OCEAN-IMPORT-HOU01",
    "window_id": "none"
  },
  "key_hash": "bb0637b1c07f1214136b03098e56f34dfd041bf331d9244030eb328b8141d242",
  "canonical_tuple_b64": "AAAADGNhdGVnb3J5LnNldAAAADt3b3JraXRlbTo2ZjFjMmQwZS03YTUyLTRjOGUtOWYxZC0zYjJhMWMwZDllOGZ8d2FpdDoxfGNhdDpUVwAAABJPQ0VBTi1JTVBPUlQtSE9VMDEAAAAEbm9uZQ==",
  "key_label": "21a3938d-8729-51e0-bd20-1d179bc2b459",
  "status": "intended",
  "fence": 7,
  "calls": 0,
  "rule": {"rule_id": "cat-status-inquiry", "rule_version": "2026-11-28.2"},
  "mode": "limited",
  "target_native_id_hash": null,
  "created_at": "2026-12-01T14:05:00Z",
  "stage": "L1"
}
```

### workitem.v1

```json
{
  "schema_version": "workitem.v1",
  "workitem_id": "6f1c2d0e-7a52-4c8e-9f1d-3b2a1c0d9e8f",
  "identity": {
    "kind": "internet_message_id",
    "value_hash": "c8b6c094bbbda1f69723dcf2333ab9c9086576065bd1554f7466c52f47f2720d",
    "collision_id": null
  },
  "deliveries": [
    {
      "mailbox_code": "OCEAN-IMPORT-HOU01",
      "immutable_id_hash": "c8b6c094bbbda1f69723dcf2333ab9c9086576065bd1554f7466c52f47f2720d",
      "received_at": "2026-11-30T14:01:12-06:00",
      "folder_code": null
    }
  ],
  "thread": {"parent_workitem_id": null, "parent_job": null},
  "references": [
    {
      "kind": "cw_job",
      "value_norm": "S900000010",
      "location": "new",
      "evidence": "E2",
      "folded": false,
      "check_digit": "not_applicable",
      "readmodel_matches": 1,
      "resolved_job": "S900000010"
    },
    {
      "kind": "container",
      "value_norm": "ZXQU3805277",
      "location": "new",
      "evidence": "E2",
      "folded": false,
      "check_digit": "passed",
      "readmodel_matches": 1,
      "resolved_job": "S900000010"
    },
    {
      "kind": "cw_job",
      "value_norm": "S900000010",
      "location": "subject",
      "evidence": "E3",
      "folded": false,
      "check_digit": "not_applicable",
      "readmodel_matches": 1,
      "resolved_job": "S900000010"
    }
  ],
  "job": "S900000010",
  "job_suggested": null,
  "job_resolution": "resolved",
  "class": "status_inquiry",
  "risk": {"high_risk": false, "reasons": [], "trust": "passed"},
  "owner": {"team_code": "OCEAN-IMPORT", "owner_ref": "staff:0a1b2c3d4e5f6071"},
  "state": "waiting_on_us",
  "tier": "TW",
  "not_yet_resets": 0,
  "due_at": "2026-11-30T17:00:00-06:00",
  "review": null,
  "closure": null,
  "quote": null,
  "readmodel_snapshot": "c8b6c094bbbda1f69723dcf2333ab9c9086576065bd1554f7466c52f47f2720d",
  "history": [
    {"at": "2026-11-30T14:01:20-06:00", "from": "new", "to": "assigned", "fact": "owner_from_client_assignment"},
    {"at": "2026-11-30T14:01:21-06:00", "from": "assigned", "to": "waiting_on_us", "fact": "inbound_request"}
  ],
  "created_at": "2026-11-30T14:01:20-06:00"
}
```

### workitem.v1 · high_risk

```json
{
  "schema_version": "workitem.v1",
  "workitem_id": "0d9e8f6f-1c2d-4e7a-8c52-9f1d3b2a1c0e",
  "identity": {
    "kind": "internet_message_id",
    "value_hash": "c8b6c094bbbda1f69723dcf2333ab9c9086576065bd1554f7466c52f47f2720d",
    "collision_id": null
  },
  "deliveries": [
    {
      "mailbox_code": "OCEAN-IMPORT-HOU01",
      "immutable_id_hash": "c8b6c094bbbda1f69723dcf2333ab9c9086576065bd1554f7466c52f47f2720d",
      "received_at": "2026-11-30T14:01:12-06:00",
      "folder_code": null
    }
  ],
  "thread": {"parent_workitem_id": null, "parent_job": null},
  "references": [
    {
      "kind": "cw_job",
      "value_norm": "S900000010",
      "location": "new",
      "evidence": "E2",
      "folded": false,
      "check_digit": "not_applicable",
      "readmodel_matches": 1,
      "resolved_job": "S900000010"
    },
    {
      "kind": "container",
      "value_norm": "ZXQU3805277",
      "location": "new",
      "evidence": "E2",
      "folded": false,
      "check_digit": "passed",
      "readmodel_matches": 1,
      "resolved_job": "S900000010"
    },
    {
      "kind": "cw_job",
      "value_norm": "S900000010",
      "location": "subject",
      "evidence": "E3",
      "folded": false,
      "check_digit": "not_applicable",
      "readmodel_matches": 1,
      "resolved_job": "S900000010"
    }
  ],
  "job": null,
  "job_suggested": "S900000010",
  "job_resolution": "none",
  "class": "bank_detail_change",
  "risk": {"high_risk": true, "reasons": ["bank_change"], "trust": "passed"},
  "owner": {"team_code": "OCEAN-IMPORT", "owner_ref": "staff:0a1b2c3d4e5f6071"},
  "state": "review",
  "tier": null,
  "not_yet_resets": 0,
  "due_at": null,
  "review": {"reason": "high_risk_bank_change", "due_at": "2026-11-30T16:00:00-06:00"},
  "closure": null,
  "quote": null,
  "readmodel_snapshot": "c8b6c094bbbda1f69723dcf2333ab9c9086576065bd1554f7466c52f47f2720d",
  "history": [
    {"at": "2026-11-30T14:01:20-06:00", "from": "new", "to": "assigned", "fact": "owner_from_client_assignment"},
    {"at": "2026-11-30T14:01:21-06:00", "from": "assigned", "to": "review", "fact": "high_risk_scan"}
  ],
  "created_at": "2026-11-30T14:01:20-06:00"
}
```

### scorecard.v1

```json
{
  "schema_version": "scorecard.v1",
  "week": "2026-W49",
  "window_id": "2026-W49@America/Chicago",
  "audience": "branch_manager",
  "generated_at": "2026-12-07T08:00:00-06:00",
  "quality": {"capture_coverage": 0.99, "readmodel_age_minutes": 20, "backlog_minutes": 3, "stale": false},
  "rows": [
    {
      "metric": "status_inquiries_per_shipment",
      "team_code": "OCEAN-IMPORT",
      "mode": "ocean",
      "numerator": 41,
      "denominator": 212,
      "suppressed": false,
      "comparison": {"shadow_weeks": 0.22, "previous_week": 0.2, "comparison_mailbox": 0.23}
    },
    {
      "metric": "status_inquiries_per_shipment",
      "team_code": "OCEAN-IMPORT",
      "mode": "road",
      "numerator": null,
      "denominator": null,
      "suppressed": true,
      "comparison": {"shadow_weeks": null, "previous_week": null, "comparison_mailbox": null}
    }
  ],
  "claims": {"causal_claim_allowed": false, "charter_version": "draft-2"},
  "not_measured": ["work moved to chat or phone"]
}
```

### config.v1

```json
{
  "schema_version": "config.v1",
  "mode": "shadow",
  "stages": {"L1_categories": false, "L2_drafts": false, "L3_moves": false},
  "steps": {
    "IN1": true,
    "IN2": true,
    "IN3": true,
    "IN4": true,
    "IN5": true,
    "IN6": true,
    "IN7": true,
    "IN8": true,
    "IN9": true
  },
  "mailboxes": [
    {
      "code": "OCEAN-IMPORT-HOU01",
      "team_code": "OCEAN-IMPORT",
      "kind": "shared",
      "frozen": false,
      "template": "ocean-import-clerk@3"
    }
  ],
  "calendar": {
    "time_zone": "America/Chicago",
    "business_days": ["Mon", "Tue", "Wed", "Thu", "Fri"],
    "opens": "08:00",
    "closes": "17:00"
  },
  "review_list": {"deadline_business_hours": 8, "fail_open": true},
  "readmodel": {"max_age_minutes": 60},
  "caps": {"mime_bytes": 157286400, "parts": 100, "messages_per_mailbox_per_minute": 120},
  "budgets": {
    "graph_calls_per_10min_per_mailbox": 8000,
    "graph_concurrency_per_mailbox": 4,
    "graph_calls_per_10min_per_tenant": 20000
  },
  "languages": {"active": ["en", "es", "fr"], "prepared": ["de", "pt"]},
  "classifier": "none",
  "acceptance": {
    "T3_rbac_denial": true,
    "T2_sent_item_copies": true,
    "EM05_Q02_list_unique": false,
    "EM05_Q03_draft_property": false,
    "EM08_Q14_draft_token_on_create": false,
    "T25_category_reconcile": false,
    "folder_property_write": false,
    "clean_shadow_run": false,
    "scorecard_send_lost_response": false
  },
  "list_projection": false,
  "scorecard": {"send_mail": false},
  "teams_posts": false,
  "edocs_write": false
}
```

### template.v1

```json
{
  "schema_version": "template.v1",
  "template": "ocean-import-clerk",
  "version": 3,
  "branch": "HOU-01",
  "calendar": {
    "time_zone": "America/Chicago",
    "business_days": ["Mon", "Tue", "Wed", "Thu", "Fri"],
    "opens": "08:00",
    "closes": "17:00"
  },
  "mailbox_scope": "registered_shared_mailbox",
  "areas": [
    {"code": "10", "name": "10 Clients"},
    {
      "code": "20",
      "name": "20 Quotes",
      "children": [
        {"name": "21 Open", "purpose": "open"},
        {"name": "22 Accepted", "purpose": "accepted"},
        {"name": "23 Rejected", "purpose": "rejected"},
        {"name": "24 Expired", "purpose": "expired"}
      ]
    },
    {"code": "30", "name": "30 Carriers and agents"},
    {"code": "40", "name": "40 Customs and compliance"},
    {"code": "80", "name": "80 Internal"},
    {"code": "90", "name": "90 Read later"},
    {"code": "99", "name": "99 Personal", "managed": false}
  ],
  "client_folder": {
    "name": "{tier}{rank} {org_code} {org_name}",
    "identity": "extended_property",
    "name_max_length": 64,
    "source": "cargowise.client_assignment",
    "children": [
      {"name": "1 PO", "purpose": "po"},
      {"name": "2 Shipments", "purpose": "shipments"},
      {"name": "3 POD", "purpose": "pod"},
      {"name": "4 Billing", "purpose": "billing"}
    ]
  },
  "client_tier": {
    "tiers": ["A", "B", "C", "D", "E"],
    "basis": "pareto_cumulative_share",
    "measure": "jobs",
    "window_months": 12,
    "thresholds": [0.5, 0.8, 0.95, 0.99],
    "recompute": "quarterly",
    "override": {"by": "desk_lead", "reason_required": true, "until": "lifted_by_desk_lead"}
  },
  "routing": {
    "booking_or_order": "client/1 PO",
    "change_request": "client/1 PO",
    "status_inquiry": "client/2 Shipments",
    "document_requested": "client/2 Shipments",
    "document_received": {"pod": "client/3 POD", "default": "client/2 Shipments"},
    "carrier_notice": {"with_job": "client/2 Shipments", "without_job": "30 Carriers and agents"},
    "supplier_invoice": "client/4 Billing",
    "payment_or_remittance": "client/4 Billing",
    "quote_or_rate_request": "20 Quotes/21 Open",
    "noise_newsletter": "90 Read later",
    "bank_detail_change": "inbox_and_review",
    "approval_or_release": "inbox_and_review",
    "noise_spam_phish": "inbox_and_review",
    "unclear": "inbox_and_review"
  },
  "categories": [
    {"code": "W1", "name": "W1 Waiting 1 day", "color": "preset1"},
    {"code": "W2", "name": "W2 Waiting 2 days", "color": "preset3"},
    {"code": "W4", "name": "W4 Waiting 4 days", "color": "preset7"},
    {"code": "TW", "name": "TW Client waiting", "color": "preset8"},
    {"code": "OD", "name": "OD Overdue", "color": "preset0"},
    {"code": "HR", "name": "HR High risk - call back on the known number", "color": "preset15"}
  ],
  "waiting": {
    "we_wait": {
      "W1": {"business_days": 1, "when": ["arrival_within_3_business_days", "customs_hold", "delivery_window"]},
      "W2": {"business_days": 2, "when": ["default"]},
      "W4": {"business_days": 4, "when": ["no_date_pressure"]}
    },
    "tier_shift": {"A": -1, "B": -1, "C": 0, "D": 0, "E": 0},
    "they_wait": {
      "A": "same_business_day",
      "B": "same_business_day",
      "C": "next_business_day",
      "D": "two_business_days",
      "E": "two_business_days"
    },
    "escalate_after": "2x_deadline",
    "not_yet_max_resets": 3
  },
  "quotes": {
    "validity_source": "quote_date",
    "on_missing_validity": "review",
    "reminders_days": [7, 21, 28],
    "reminder_before_end_business_days": 2,
    "reminders_to": "owner",
    "on_expiry": {"move_to": "24 Expired", "reversible": true},
    "accept_requires": ["person_marked", "cargowise_quote_status"],
    "reject_reasons": ["PRICE", "TRANSIT", "SERVICE", "COMPETITOR", "CANCELLED", "OTHER"],
    "legal_hold_flag": true
  },
  "archive": {
    "online_archive": "required",
    "method": "exchange_retention_tags",
    "move_to_archive_after_days": {"until_edocs": 730, "after_edocs": 365},
    "exceptions": {"99 Personal": "personal_tag_user_choice"},
    "pst": "not_allowed",
    "retention": "set_by_compliance"
  }
}
```
