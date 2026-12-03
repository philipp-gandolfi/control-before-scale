# PORTING · moving this code to another language without losing quality

**Every Message Has a Home, V2** · written with increment C2 v1, updated for C2 v4 (`0.2.0.dev4`) and since by increment · November 30, 2026 · synthetic
data only (MODEL, RFC 2606)

The reference implementation is Python 3.13 (ADR-010), and it stays Python: Gandolfi Insight's decision of November 28, 2026
(Logbuch v20). This guide is for the day an operator needs another runtime. The worked example is C# on .NET, because
Microsoft 365, Exchange and Azure are .NET's home; the method is the same for Java or TypeScript.

The short version: **port the behavior, not the lines.** The Python package stays the oracle. Golden vectors taken from
it, the contracts, the rejecting cases and the release gates decide when a port is done. A port done this way also finds
defects in the reference, so the result can be better than the original (section 6).

## 1. Why not a translator

- A transpiler translates syntax. The behavior of this code lives in its libraries (pydantic, jsonschema, `email`,
  `zoneinfo`, `unicodedata`, `re`), and none of them has an exact counterpart. The differences are small, and they are
  exactly where behavior drifts (section 5).
- Running Python inside .NET (IronPython, Python.NET) translates nothing, and IronPython does not run Python 3.13.
- An AI coding assistant may draft each module. Nothing is accepted on its word: only the vectors and the gates of
  section 3 decide.

## 2. What stays the same in every language

These files are the specification of record. A port reads them and never edits them. A change to any of them is a new
revision with its own review, as it is in Python.

| What | Where | Rule for the port |
|---|---|---|
| contracts, revision 6 | `src/emh/contracts/schemas/*.json` | the same files, validated as JSON Schema 2020-12 with format assertion on for `date` and `date-time` (ADR-015) |
| rejecting cases and examples | Appendix D, revision 6, built by `tools/build_contracts.py` | every case rejected by the same layer for the same reason; every example valid |
| realism data | `corpus/realism/EM03_corpus_v1.jsonl`, `corpus/realism/EM03_readmodel_v1.json` | 200 of 200 messages valid |
| configuration and rules | `config/examples/`, `config/rules/intent-model.v1.yaml` | data, loaded as they are |
| Unicode data | `data/unicode/18.0.0/confusables.txt` | the same bytes, refused unless the SHA-256 pin matches |
| release gates | the 17 names in `GATES`, `tests/release/test_release_gates.py` | each gate keeps its name and its meaning, and the completeness check stays |
| acceptance | `acceptance.csv`, `ACCEPTANCE.md` | each row keeps its ID; its test column names the port's test |
| the project's rules | ADR-005, ADR-006, ADR-014, ADR-015; Design v2 | Graph read only; `ClassifierNone` only; mail content is data; effects only as shadow `action.v1` rows; synthetic MODEL data and RFC 2606 domains only |

## 3. The procedure

### Step 0 · Freeze the oracle

The last accepted Python ZIP stays unchanged as the reference: its SHA-256 in the logbook, Python 3.13 and the exact
versions of `pyproject.toml`. During a port nobody changes the reference, except to fix a finding (step 4).

### Step 1 · Take golden vectors from the oracle

A tool in the Python package, proposed as `tools/golden_vectors.py` (not built yet), runs the reference over named
inputs and writes one JSON Lines file per area to `conformance/`. Each line holds the input, the expected output or the
expected error code, and the name of the Python test the input comes from. At least:

| Area | Inputs |
|---|---|
| keys | every business-ID builder of `domain/keys.py`; the tuple as base64, its SHA-256 and the UUIDv5 label; inputs in NFC and in NFD |
| windows and calendar | ISO weeks with week 53, both DST changes in America/Chicago, `add_business_days`, `business_seconds`, `add_business_seconds`, `close_of_business_day`, the refused cases with their codes |
| normalization | NFKC, format characters, unassigned code points, the recognition profile (ASCII untouched, C-02) and the case-folded TR39 skeleton (U6) |
| references | ISO 6346 check digits, AWB modulo 7, the MODEL job grammar, labeled references |
| facts and states | event sequences and the states they lead to, drawn from the strategies in `tests/property/` with the `ci` profile |
| quotes | `reminder_dates` for ENT27 and ENT28, in the branch calendar |
| receiving | every MODEL mail of `tests/support/mails.py` through `Receiver.receive`, with its outcome: work item, review reasons, shadow `action.v1` rows |
| contracts | every rejecting case with its layer and reason, every example |

The files are canonical JSON: UTF-8 without a byte order mark, sorted keys, no insignificant whitespace, `\n` line ends,
every character outside ASCII as a `\uXXXX` escape, times exactly as the reference writes them. Their SHA-256 sums go
into `SHA256SUMS`.

### Step 2 · Choose the target's libraries and pin them

Section 4 lists candidates. Pin exact versions, as `pyproject.toml` does; on .NET with a NuGet lock file in locked mode.

### Step 3 · Port bottom-up, module by module

The order of the layers, as C1 and C2 were built: domain, contracts, receiving end, adapters. In the domain: `errors`,
`enums`, `keys`, `window`, `branch_calendar`, `normalize`, `refs`, `readmodel`, `linking`, `facts`, `states`,
`client_tier`, `quotes`, `rules`, `validators`, `model`. A module counts as ported when:

1. all its golden vectors pass, byte for byte;
2. its tests are ported by meaning, each named after its Python test, so that `acceptance.csv` and `TESTS_RUN.md` still
   map one to one;
3. its property tests run with a fixed seed and at least 200 examples, with the same explicit examples (the DST and
   week-53 minutes, refused steps, a path into each state);
4. branch coverage is at least 95 percent (the reference: 100.0 percent);
5. the mutation score of the domain is at least 80 percent, with every survivor killed or explained in `MUTANTS.md`, as
   in the reference;
6. the layer, network and «never delete» checks hold (section 4).

### Step 4 · Run both side by side

Feed the same inputs to both implementations and compare the canonical output: first the golden vectors, then the
realism corpus, then generated inputs, where a property test writes random cases as JSON and both implementations
answer. Every difference is one of two things:

- a defect of the port: fixed in the port, with a test;
- a defect of the reference: a finding in the logbook (like C-03), fixed in both with a test that proves it, and a new
  rejecting case in Appendix D where a contract is concerned.

No difference stays unexplained.

### Step 5 · Review, then switch

An independent review of the port against this guide, as the EM reviews did for each increment. The port replaces the
reference only when every gate is green, the side-by-side run has no unexplained difference and the increment's
acceptance holds. Until then the Python package is the reference and the one that runs. The evaluation tools of C6 can
stay in Python after a port, since they read the outputs as JSON. The effort is about that of building C1 and C2, but
against a proven reference.

## 4. Library map, C# on .NET

Candidates to verify and pin when a port starts; versions are left out on purpose.

| Python today | Role | .NET candidate | Watch |
|---|---|---|---|
| pydantic v2, strict JSON mode | models that mirror the schemas | `record` types with System.Text.Json, strict options | no coercion, no unknown members, required members, explicit `null` refused where the reference refuses it |
| jsonschema, Draft 2020-12 | the contract check | JsonSchema.Net | format assertion on; how `pattern` is evaluated (section 5) |
| PyYAML `safe_load` | configuration and rules | YamlDotNet | PyYAML reads YAML 1.1: `yes`, `no`, `on`, `off` are booleans, `010` is octal; compare the loaded data as JSON |
| `email` with `policy.default`, `html.parser` | MIME, HTML to text | MimeKit; an HTML parser such as AngleSharp | encoded words (RFC 2047), broken parts, charsets, the hard formats and caps |
| `zoneinfo`, `datetime` | branch zone, windows | NodaTime | the resolution of skipped and repeated local times must match the reference's `fold=0` |
| `hashlib`, `uuid` | keys | `System.Security.Cryptography.SHA256`; UUIDv5 written by hand | byte order (section 5) |
| `re` | patterns | `System.Text.RegularExpressions` | anchors, `\d`, case-insensitive matching (section 5); a match timeout for patterns that run on mail text |
| httpx with `MockTransport` | the Graph read adapter and its fake | `HttpClient` with a fake `HttpMessageHandler` | GET only, `Prefer: IdType="ImmutableId"`, Graph's host only, no retries: the same tests |
| hypothesis, profile `ci` | property tests | FsCheck or CsCheck | fixed seed, at least 200 examples, explicit examples kept |
| coverage.py, branches | coverage gate | coverlet | branch coverage, fail under 95 |
| mutmut | mutation gate | Stryker.NET | break threshold 80; a survivor is explained in `MUTANTS.md`, never just switched off |
| mypy --strict | types | the compiler | nullable reference types on, warnings as errors |
| ruff | lint and format | Roslyn analyzers, `dotnet format` | warnings as errors |
| import-linter | layers | one project per layer, references in one direction only; ArchUnitNET or NetArchTest for the rest | the compiler enforces the direction |
| static tests: no network, never delete | adapters and core | BannedApiAnalyzers with a list of banned symbols per project | the build fails, not only a test |
| `sys.addaudithook` | release gate: no file written | no counterpart: ban file and socket APIs in the core projects, and run the gate in a sandbox without network and with a read-only file system | |

Other targets, same method:

| Role | Java | TypeScript |
|---|---|---|
| JSON Schema 2020-12 | networknt json-schema-validator | Ajv |
| MIME | Jakarta Mail (Angus) or Apache James Mime4j | postal-mime or mailparser |
| time zones | `java.time` | Temporal or Luxon |
| property tests | jqwik | fast-check |
| mutation tests | PIT | StrykerJS |
| layers | ArchUnit, Java modules | dependency-cruiser |

## 5. Where ports usually lose behavior

Each item names what the reference does, and each belongs in the golden vectors.

1. **The UUIDv5 label.** The label is `uuid5(KEY_NAMESPACE, tuple.hex())`: the name is the lowercase hex text of the
   canonical tuple, as ASCII, not the tuple's bytes. .NET's `Guid` keeps its first three fields little-endian: write the
   namespace in RFC 9562 byte order before hashing.
2. **The canonical tuple.** Every field in NFC and UTF-8, with a 4-byte big-endian length before it; empty fields and
   fields over 1,024 bytes are refused. `BitConverter` is little-endian on common hardware.
3. **Case folding.** Python's `str.casefold()` folds fully: `\u00df` becomes `ss`. .NET, Java and JavaScript have no
   full case folding, and `ToLowerInvariant()` keeps `\u00df`. Build the folding from the Unicode `CaseFolding.txt` of
   the pinned Unicode version (statuses C and F). Python's `lower()` also uses full mappings (U+0130 becomes two code
   points), where .NET maps one to one.
4. **The Unicode version.** Python 3.13 brings Unicode 15.1.0 (`EXPECTED_UCD` in `domain/normalize.py`), which decides
   NFKC, the general categories and which code points are unassigned; the confusables table is Unicode 18.0.0. The
   target runtime brings its own version, on .NET partly from the operating system's ICU. Pin it or ship the data files,
   and keep the two profiles of `normalize.py`.
5. **String order.** Python sorts strings by code point. .NET's default comparison depends on the culture: use ordinal
   comparison throughout and ban the culture overloads (analyzer rules CA1307, CA1309, CA1310). Ordinal in .NET and
   Java compares UTF-16 code units, which differs from code points when a string mixes characters from U+E000 to U+FFFF
   with characters above U+FFFF. Where a sorted list is hashed, as in the fingerprint of `inbound/identity.py`, sort by
   code point.
6. **Regular expressions.** In Python, `$` also matches before a final line break, `\d` matches every Unicode decimal
   digit, and `\Z` is the very end. .NET and Java treat `$` like Python, and their `\Z` means «end or before a final line
   break». JSON Schema prescribes ECMA-262, where `$` is the very end and `\d` is ASCII only. Write the intent
   explicitly: `[0-9]`, and a full match. Since C2 v2 the package translates every schema pattern to the ECMA-262
   meaning before Python runs it and refuses engine-dependent constructs (`emh.contracts.python_pattern`); a port
   does the same for its own engine. Without the `m` flag, ECMA-262 `$` does not match before a final `\n`, `\r`, U+2028 or
   U+2029; Node gives `/^a$/.test("a\n") === false`, and `python_pattern` turns `$` into `\Z` for exactly that
   reason (EM13 G-F14, checked; the golden vectors hold all three line terminators).
7. **Dates and times.** C2 v1 checked the `date` and `date-time` formats with `fromisoformat`, which since Python 3.11
   accepts more than RFC 3339 (section 6). Since C2 v2 both layers use one RFC 3339 profile, `domain/timestamps.py`: `T`,
   seconds, one to six fraction digits, `Z` or an offset with a colon, ASCII digits, no leap second. A port uses the
   same profile.
8. **Time zones.** Branch hours are local time in America/Chicago, and the deadline sweep counts business seconds
   across both DST changes. Python resolves a skipped or repeated local time with `fold=0`: choose the target's resolver
   to match, and prove it with the DST cases of `tests/clock/` and `tests/property/`.
9. **Numbers.** Python's integers have no limit; C# `int` and `long` do. Refuse an out-of-range value at the contract,
   with the reference's error code; never let it overflow.
10. **JSON.** Strict parsing without coercion, duplicate keys, explicit `null` (the reference refuses it where the schema
    leaves a field out), and the way a number with a fraction is written.
11. **Files.** UTF-8 without a byte order mark (in .NET `new UTF8Encoding(false)`, because `Encoding.UTF8` writes one),
    `\n` line ends, and no `\u00df` written as a character in any file: test data use the escape.
12. **MIME.** Two parsers disagree most on broken mail: missing boundaries, bad encoded words, unknown charsets, oversized
    parts. The hard formats and caps of `inbound/mime.py` decide, and every MODEL mail is a vector.
13. **Clock and randomness.** `src/emh` never reads the clock or a random source; the clock is passed in, and since
    C2 v2 `tests/static/test_clock_and_randomness.py` checks it (O13). A port bans `DateTime.Now`, `DateTime.UtcNow`,
    `Guid.NewGuid()` and `Random` in the core projects.
14. **HTML.** The reference reads HTML with `html.parser`: a line break in the text is a line, elements hidden by an
    attribute or an inline style are kept apart, a stylesheet that can hide content stops an automatic link, and a
    plain body must agree with its HTML alternative (EM12). Another parser builds another tree from broken HTML: the
    HTML shapes of `tests/inbound/test_em12.py` and the release gates are vectors.

## 6. Where a port gains quality

- **Stricter by construction.** On .NET the compiler enforces types, nullability, exhaustive switches over the closed
  vocabularies and the direction of the layers. Banned-API analyzers turn «no network», «never delete» and «no clock in
  the core» into build errors instead of test results.
- **A second reading of every rule.** A port forces each rule to be read once more against the Design. Every ambiguity
  becomes a question or a decision in the logbook instead of a silent choice.
- **The side-by-side run tests the reference.** Every difference is examined, so defects of the reference come to light
  that its own tests cannot see, because the tests share its assumptions.
- **An example, found while this guide was written (finding C-04, Logbuch v20) and fixed in C2 v2.** In four places
  C2 v1 followed Python's own rules for patterns and dates where the contract means the portable ones:
  - the business-ID builders of `domain/keys.py` accepted a value with a final line break:
    `quote_reminder_id("Q-1\n", 7)` gave `quote:Q-1\n|reminder:7`, because `re.match` with `$` allows one;
  - `window.parse` accepted a final line break and non-ASCII digits: `\u0662\u0660\u0662\u0666-W49@America/Chicago`
    was read as week 49 of 2026;
  - the contract check used Python's `re.search`, so a final line break passed the 88 schema patterns that end in `$`;
    pydantic's default regex engine (Rust) refuses the same value against the same pattern, so the two layers of
    ADR-015 could disagree on such an input;
  - the `date` format accepted `20261130` and `2026-W49-1`, and the `date-time` format accepted `20261130T090000+0000`,
    forms that RFC 3339 does not allow.

  None of the 526 tests of C2 v1 showed an effect, because generated IDs never carry a line break. A port to C# would have copied
  the first two quietly, since .NET reads `$` and `\d` as Python does. A port to TypeScript would have refused them,
  and the side-by-side run would have flagged each one. That is the point of section 5: write the intent, not the
  engine's habit. C2 v2 fixed it in the reference first, with tests that prove it (`tests/unit/test_c04.py`) and eight
  new rejecting cases in Appendix D, revision 6.

## 7. Before a port starts

- A decision in the logbook: who asks for the port, which runtime, which increment is the reference.
- This guide checked against the package as it is then.
- `tools/golden_vectors.py` built and its files accepted, in Python, before the first line of the port.

## Increment C3 v1: what a port must keep

- **The database decides the winner.** Every change of an action row is one conditional update on status and
  generation (`claim`, `take_over`, `count_call`, `finish`, `promote`); a port that reads first and writes second
  loses the property the two-process tests prove. A port must run those tests against its own database.
- **Times are passed in** and stored as UTC text of one fixed width (`2026-12-07T15:00:00.000000+00:00`), so a text
  comparison orders them; a port with a native time type may use it if the comparison stays exact to the microsecond.
- **Targets are called positionally** (`call(action, payload)`, `read(action, payload)`); a read never mutates, and a
  failed read counts as unreadable, never as absent.
- **The fakes are part of the contract:** a port of a target ports its lost-response fake too, with the same read
  semantics (by property, by token, by `ActionKey`, by path and digest), and nothing is ever removed from a fake world.
  The effect writers of C7 (`emh.adapters.graph.writers`) are the Graph form of the same semantics; their MODEL tenant
  is `tests/support/graph_write_fake.py`.
- **The read-model mirror** parses the fixture superset and refuses fixture fields in production; the loader rejects
  the whole export on the first mismatch and keeps the previous snapshot.

## Increment C3 v2: what a port must keep (review EM14)

- **The last check before a call** reads the row and refuses to call unless it is still `calling` with this
  generation's fence and its lease outlasts the call, timeout and clock skew included. Without room, the row goes
  back to `intended` with no counted call. A port keeps the check right before the request, not earlier.
- **The lease inequality** includes three call timeouts and the skew; a port's HTTP client aborts at the timeout the
  adapter declares.
- **A decisive absence** is a property of the target, not of the dispatcher's mood: a port declares
  `absence_is_decisive` per target from a tenant test, and never for the send.
- **A 429 is no mutation:** a port maps it to `CallThrottledError` with `Retry-After`, never to a refusal or a timeout.
  A row given back carries `not_before`, a store column.
- **Admission at the claim:** `due` filters by the effects the current admission allows and by frozen mailboxes; a port
  that filters only after loading the rows lets held rows crowd out the queue.
- **Prerequisites by label:** a folder, a rename and a send wait while the row named in their payload (`parent`,
  `folder_label`, `draft_label`) is `intended` or `calling`; the store finds rows by key label.
- **Content keys** are compared without case and without underscores, at any depth; `to` and `from` stay allowed for
  states.
- **For C5 (Graph and SharePoint):**
  - every Graph request carries `Prefer: IdType="ImmutableId"`; a message that is not found reads as unreadable
  - the folder writer resolves a parent by its extended property; a parent it cannot find yet is a refusal
  - writers live in their own modules, and only the dispatcher's wiring imports them (O19)
  - Azure SQL runs READ COMMITTED (read-committed snapshot by default), never SNAPSHOT isolation: a conflict must update
    no row, not raise error 3960

## Increment C3 v3: what a port must keep (re-check EM15)

- **After a decisive absence nothing has happened:** a second call that cannot be made, or is throttled beyond the
  lease, gives the row back (`release` with one or two counted calls). Only a request whose answer was not a 429 can
  end a row with a person.
- **Backoff from the generation**, spread by the key hash: no random source, and a person after eight generations.
- **`_judge` keeps an absence** for a safe effect even when the target cannot vouch for it; for a send never.
- **Waits:** a port's sweep does not count waiting rows toward its limit, and never waits for a row it may not claim.
- **The read is bounded too:** an adapter aborts `read` at `call_timeout_seconds`, like `call`; the lease inequality
  relies on both.
- **`CallThrottledError` only for a request the target did not process.** A 429 that might follow an applied change is
  a `CallUncertainError`.

## Increment C4 v1: what a port must keep (filing)

- **A move's two ends:** the adapter reads where the message is, moves only from `source` to `folder_label`, and
  succeeds without a write when the message is already there; a reversal from `folder_label` to `back_to`. Anywhere
  else is `CallSupersededError`, never a move. A port that "just moves" overrules people.
- **Keys:** a record's key is the job and the document's own hash, the message's identity hash for the message; a
  duplicate copy's move takes the next filing number. Never key a record by attachment name.
- **The journal is append-only** in the database itself (trigger or grant), not only in code; a correction names what
  it supersedes, once.
- **Files are opened read-only**, `rb`, with no link followed and no path outside its root; the hash scan stops when a
  file changes while it is read. A port must keep the budget per run, not hash a file in part.
- **Message-IDs are normalized like the receiving end before they are hashed**, so a PST item and a work item compare
  equal; no Message-ID is kept in clear.
- **The CSV of the import service** quotes a field with a comma, a quote or a line break, and doubles a quote; the
  control file ID is the SHA-256 of exactly the bytes written.

## Increment C4 v2: what a port must keep (review EM16)

- **A move's absence is not decisive.** A port must not "retry the move" after a lost response because the message
  is back at its start: a person may have put it there.
- **Fail-open lives in the database:** one open episode per mailbox, opened by the call that alarms, closed by any
  process, never before it opened, never removed.
- **A PST's identity never includes the mount:** the root's stable name and the file ID, where IT vouched for it;
  else the path. Compare size, modification time and the change stamp to the nanosecond, and hash the file again right
  before an import.
- **Unidentified PST items are reported, never counted as new.**
- **The journal is append-only in the database** on every engine: checks, a trigger and grants, not a comment.
- **Every value that enters a Graph path or query is checked against its pattern first**, a value Graph returned
  included.

## Increment C5 v1: what a port must keep (operations)

- **The webhook answers before it works:** the validation token back as plain text, then a check of every
  notification and a wake-up on the queue; never a database read in the request. A port on .NET keeps the isolated
  worker's answer within Graph's three seconds and the 503 when the queue refuses.
- **clientState is compared in constant time** (`CryptographicOperations.FixedTimeEquals` on .NET) against every
  registered mailbox, and computed as HMAC-SHA256 over `tenant|mailbox` in UTF-8, written as lowercase hex.
- **A wake-up's message ID is the SHA-256 of its cause**, with the same inputs and the same lowercase resource; a port
  that changes one byte turns duplicate detection off without a test failing elsewhere. Golden vectors from
  `tests/app/test_app_wake.py` pin it.
- **Redaction is an allowlist before the exporter**, never a blocklist after it: an unknown field is dropped, a value of
  the wrong kind is `[redacted]`, a URL keeps its template, an exception its type and frames. On .NET that is a
  processor in the OpenTelemetry pipeline ahead of the Azure Monitor exporter, and the same tests through the export.
- **The subscription writer stays alone:** GET, POST and PATCH on `/subscriptions` only, in one project that only the
  app references; nothing calls `DELETE`.
- **Switched-off functions say so:** a function that lacks its store raises, it does not return quietly.

## Increment C5 v2: what a port must keep (reviews EM17 and EM18)

- **The resource forms of a notification** are matched as one pattern with the user ID captured, never by splitting
  on `/`: `users/{id}`, `users/{id}@{tenant}`, `Users('{id}')`, an optional mail folder, and the message as a path
  segment or an OData key.
- **Reauthorization is a PATCH of the expiry.** A port must not add the `/reauthorize` action next to it.
- **A rotation accepts two secrets** in the webhook and shortens old subscriptions in the keeper; a 409 on create is
  waiting while an old one lives.
- **Severity is data:** the catalog decides whether a refusal pages; the code raises the code, never a severity.


## Increment C5 v3: what a port must keep (the store, O16 and O28)

- **One store logic, named statements.** The port keeps the statements as data per dialect and the logic once; a
  second copy of the logic per database is how the two drift apart.
- **The read that decides a write locks on SQL Server** (`WITH (UPDLOCK, HOLDLOCK)`): under read-committed snapshot a
  plain read returns the last committed row at once, and two processes decide on the same absence. A port to another
  database must find its own way to make the second writer wait, or prove that only one writer exists.
- **The state only grows.** A table refuses a removal and a replaced entry or delivery; the runtime holds no DELETE.
- **No text in the store** (ADR-019): a thread entry keeps where its message lies, the line numbers of the counted text
  and its SHA-256, and the text is read again and checked. Line numbers count the lines of the parsed text as Python's
  `str.splitlines` cuts them (it also cuts at `\v`, `\f`, `\x1c` to `\x1e`, `\x85`, ` ` and ` `); a port must cut
  the same way, or the hashes fail and every reply goes to review.
- **One item, one transaction,** with the journal entry inside it: a crash must not leave the identity registered, or
  the retry sees the message as its own second delivery.
- **The head of an oversized message is kept** (`max_bytes + 1` bytes), so the parser sees the cap passed and the
  message reaches review; returning nothing loses it.

## Increment C6 v3: what a port must keep (review EM23)

- **A fresh subject needs a plain body and no References header in any form,** bracketed or not.
- **An account noun is a trigger only beside a word of change in one sentence;** a port that matches the noun alone
  makes a standing signature high risk for every message after it.
- **The replay writes a delivery report as `multipart/report`;** a port of the harness that sends `text/plain` never
  sees a failed recipient.
- **Harm is read from the state, not from the label,** and a draft to a non-party is harmful.

## Increment C6 v2: what a port must keep (review EM22 and the dress rehearsal)

- **A save keeps the time a sweep set.** Store the sweep key (state, deadline in UTC, how often the item entered the
  state) beside `sweep_at` and leave `sweep_at` alone while the key is unchanged. A port that writes `sweep_at` from
  the document on every save brings every rescheduled wait back to the next run.
- **Promote what was recorded; never rebuild a week.** A `shadow` page goes out with the document it recorded, its mail
  only after it, and every due week stays due until it is recorded, however long the outage.
- **The subject of a thread's first message is the sender's own.** E2 there and nowhere else in a subject: a message
  with In-Reply-To, References, or a reply or forward prefix keeps E3. Compare the subject after the prefixes are
  removed with the subject as received; a port that strips prefixes and then calls every subject fresh links replies
  by their old subjects.
- **A sender domain is a trigger for a stranger only**, and a status draft goes only to the job's parties or a
  colleague. A port that keeps the C6 v1 rule sends almost all real mail to the security review; a port that drops
  the draft guard tells strangers to a job its status.
- **The evaluation is part of the oracle.** `emh eval` on the realism corpus must give the pinned figures of
  `tests/eval/test_evaluation.py` with the port's pipeline in place of Python's: the same 57 automatic links, the same
  zeros, the same confusion matrix. Run it before step 5 (switch); a difference names the message by its ID.
- **Bounds are exact.** The one-sided 95% Clopper-Pearson bound, `1 − 0.05^(1/n)` for zero events, and "no case" for
  n = 0. A port that prints the rule of three or a zero for no case overstates what the corpus shows.

## Increment C6 v1: what a port must keep (the sweeps and the Monday Scorecard)

- **Compute Monday 08:00 in the branch from UTC, in code.** The host runs timers in UTC (F45). A port that schedules
  the report with a time zone setting of the host, or that adds a fixed offset, sends it an hour off for half the
  year. Take the branch zone's Monday of the next ISO week at 08:00 and convert it; test both changes of daylight
  saving and the year of 53 weeks (`tests/measure/test_weeks_and_charter.py` has the vectors).
- **At most one report per week and audience comes from the key, not from the schedule.** A run that comes late
  catches every due week up, oldest first; a run that comes twice finds the key and records nothing. A stale run
  records nothing at all, so a later fresh run can still report the week.
- **Compare with what was published, never with a count made again.** The read model and the states of work items
  change; a port that recounts last week today shows numbers nobody saw last Monday. Read the earlier week's document
  back from its row.
- **Bound every numerator but a declared ratio's.** Status inquiries per shipment may exceed one; a port that bounds
  every numerator by its denominator refuses the week of a disruption, and one that spares anything not declared a
  share lets a misspelt unit through.
- **Withhold small groups and cells with null counts and no comparison,** and never show a team the charter does
  not list. A port that shows zeros instead of nulls tells the reader that a small cell was counted.
- **Move the "latest" pointer forward only.** A week caught up late gets its own file; the pointer stays on the
  newest week. The SharePoint writer of a port must compare weeks before it moves the pointer.
- **Take a client wait off the sweep once its desk lead is proposed.** A passed client wait keeps its state; a port
  that sweeps by the deadline alone fills every batch with the same old waits and starves the new ones.
- **File the delivery just read, in its transaction, with the first free filing number.** The work item keeps only
  hashes of the other deliveries' IDs; a port that tries to file every copy at once has no ID to move them by.

## Increment C5 v5: what a port must keep (re-check EM21)

- **Count an item's failures per message, not per version.** Graph gives a message a new change key whenever it
  changes. A port that counts failures by immutable ID and change key lets a poison message that people keep
  flagging or categorizing start over at every attempt and hold its folder for good. Count by the immutable ID; a
  later version that fails again goes straight to its dead letter.

## Increment C5 v4: what a port must keep (reviews EM19 and EM20)

- **No network call inside a database transaction.** Read the item and the earlier texts of its thread first, then
  open the transaction for the decision and its rows. A port that calls Graph from inside the transaction holds row
  and range locks for as long as Graph takes, and two mailboxes can then wait on each other.
- **Tell the database's failures from the data's.** A deadlock, a lock timeout, a lost connection or a refused sign-in
  is not the message's fault: it leaves the cursor and is never counted as a crash. Only a failure of the pipeline on
  the message itself counts, and only twice. Mapping by error class, as here, is robust; mapping by message text is not.
- **A dead letter is one item, finished in the same transaction as its record,** and the cursor moves only when every
  item of the page is finished or dead-lettered. A port that dead-letters a page loses the items after the bad one.
- **Graph's identifiers have no published length:** key on their hash, keep the value where a person needs it.
- **Row counts must be on.** The upsert decides by the UPDATE's row count; a driver or a session setting that hides it
  (T-SQL `SET NOCOUNT ON`, which stays for the session when set in a plain batch) turns every upsert into a lost row.
  A port checks the count and stops when it is missing.
- **An unreadable earlier message gives nothing:** neither its text nor its job, work item or owner. A port that keeps
  using the row's metadata links replies on evidence nobody can see any more.
- **A thread entry is written once,** like the identity's first entry; the second message with the same Message-ID is
  a collision, not a replacement.
- **The fingerprint of a message past the cap uses a fixed body,** never the bytes read: transport headers differ from
  one delivery to the next.
