# Modules contract, diff and intake_eval

All examples and test data are synthetic and marked MODEL. These modules inspect
files and observed decisions. They never write to CargoWise or reproduce its
business logic. Runtime dependencies are `jsonschema` and `pyyaml`; statistics use
the Python standard library. The modules do not require SciPy or network access.

## Where the data comes from

The modules read the Annex D files at their relative paths:

- `contract/step-event.schema.json`, `contract/reason-families.yaml`, and
  `contract/reason-code-mapping.template.csv`;
- every file in `contract/examples/`, including `expected-results.csv`;
- `measurement/measurement-charter.template.yaml`;
- `tests/golden/README.md`, `events.jsonl`, `reason-set.MODEL.csv`,
  `expected-step-classification.csv`, and `expected-rates.csv`.

`guard_payload` accepts `Event.to_dict()` through a structural protocol. The comparison
functions accept the frozen `StepResult` and `ScopeResult` dataclasses of `cw1kit.measure`,
or mappings with the Annex D columns. All runtime I/O is local file I/O.

## Contract

All four public checks return `list[Finding]`. An empty list means no finding.
`severity` is `error` or `warning`; file line numbers start at one. A standalone
payload check uses a JSON pointer in `path` and `line=None`. Event-file validation
relocates that finding to the JSONL path/line and retains the pointer in its message.
Identical event IDs/content produce a redelivery warning; changed content fails.
Strict JSON rejects duplicate member names, non-finite numbers and blank lines.
Invalid schemas, unresolved local references and unreadable files produce errors.
External schema references are refused before validation, so no schema can request
a remote read. UTC syntax and real calendar dates are checked separately.

Payload heuristics inspect nested string values and financial field names. They
recognize currency codes/symbols, decimal amounts, email addresses, phone-like
numbers, IBAN-like strings and probable personal names in the three specified
identity fields. Canonical UUID and timestamp values are exempt from content
heuristics after shape checking. Heuristics can have false positives and false
negatives; an empty result is not a privacy certification. Findings do not quote
rejected values. The allowlist schema remains mandatory.

Reason mappings require the four columns `customer_code`, `customer_label`,
`reason_family`, `reason_set_version`; Annex D's optional template columns remain
allowed. Every (version, code) occurs once. A second label or family under the
same identity is a version error. A change under a new version is allowed.
The input must retain historical versions: one overwritten snapshot cannot
demonstrate historical immutability. Family codes come from the supplied canonical
family file. No customer labels are inferred.

The charter linter reports every whole-word OPEN, including tokens in comments,
and conflicting version declarations in the current charter. It understands the
template's inline `contract version` and `definition version` references. Charter,
contract/schema, measure definition and reason-set versions are separate domains.
Duplicate YAML keys and aliases fail. The linter does not authenticate signatures,
compare external referenced file contents or reconstruct charter history.

## Parallel comparison

Native CSV headers must be exactly `STEP_COLUMNS` or `SCOPE_COLUMNS`, in that
order. Row order is irrelevant. CSV booleans are 0/1 and counts are nonnegative
integers. Percentages use exact Decimal comparisons, including differences beyond
binary floating-point precision; no tolerance or additional rounding is applied.
An empty percentage represents an absent value. Native defects become findings;
invalid/duplicate oracle records raise an input exception.

| Report | Identity tuple |
|---|---|
| Steps | `(company_code, job_key, step_code)` |
| Scopes | `(iso_week, company_code, scope)` |

Absent native rows, extra native rows, duplicate keys and malformed rows all fail.
Each difference records the source path, physical starting line when received,
identity, column, both values and the oracle's case reference. Case descriptions
are read from a README beside the native file, or from the project's golden README
when available. An absent native row has no invented line number.

`parallel_run_verdict(report)` inspects all keys in both inputs. An explicit
`inspected` collection restricts the judgement to those step identities; unknown
identities and global file defects still fail. PASS requires nonempty evidence and
equality in every column, including actor and diagnostics. The agreement numerator
counts equal rows, not equal cells. The 95% Wilson interval is descriptive for an
independent step sample; correlated steps and selected branches limit inference.
An empty sample is FAIL with no interval. A scopes report cannot be passed to the
step verdict function.

Both report writers accept `ComparisonReport` or `ParallelVerdict`. Markdown starts
with the result and observed agreement, then gives all differences. CSV includes
a summary row even for PASS. Potential spreadsheet formula cells receive a leading
apostrophe; the Markdown evidence retains the underlying value.

## Intake input and metrics

UTF-8 RFC-style CSV, with exact headers/order:

```csv
doc_id,field,value,confidence,state
DOC-MODEL-1,MODEL_reference,MODEL-VALUE,0.95,confirmed
```

```csv
doc_id,field,value
DOC-MODEL-1,MODEL_reference,MODEL-VALUE
```

`evaluate(predictions, truth)` accepts either those two `Path` objects or typed
sequences of `Prediction` and `Truth`. Every annotated (doc_id, field) is a unit.
Confidence must be finite in [0,1]; the only states are `confirmed` and
`unconfirmed`. Identities are nonempty and unpadded. Values are compared exactly,
including case and whitespace; the evaluator does not standardize the target.
Each truth identity occurs once. Duplicate or unannotated prediction identities
are input errors. An absent prediction is incorrect and requires review.

For N annotated fields, C confirmed fields, K correct predictions and E confirmed
incorrect predictions, the same definitions apply overall and per field:

| Metric | Definition |
|---|---|
| Accuracy | K/N |
| Confirmation rate | C/N |
| False confirmed, all fields | E/N, the joint risk |
| False confirmed, confirmed fields | E/C, the conditional risk |
| Review load | (N-C)/N |
| Documents without review | Documents with all their annotated fields confirmed / documents |

A zero denominator produces `None`. Per-field document metrics consider that
field's annotated subset; overall document metrics consider every annotated field.
Documents absent from truth are outside the evaluation universe. A document may
avoid review and still contain a false confirmation; both outcomes remain visible.
The exported state is scored as provided, independently of its confidence.

`risk_coverage_curve(scores, correct)` includes zero coverage and every distinct
tie-respecting coverage, with joint and conditional risk shown separately.
All threshold decisions use strict `score > threshold`. Threshold 1 abstains from
all fields; -1 confirms all fields. Ties are never split.

CRC controls expected joint risk with a finite-sample correction; LTT certifies
joint risk with calibration error probability delta. Neither certifies the E/C
metric. Sources and algorithms are specified in the function docstrings:
[Angelopoulos et al., Conformal Risk Control (2022)](https://arxiv.org/abs/2208.02814)
and [Angelopoulos et al., Learn then Test (2021)](https://arxiv.org/abs/2110.01052).
Keep model training and model selection separate from calibration. Use an
independent labelled holdout to report performance. Exchangeability is required
for CRC; LTT's binomial tests require independent identically distributed units.
Do not flatten correlated fields from documents into a claimed i.i.d. sample.
Choose independent document/field units or separately designed strata. The fixed
LTT grid is never learned from its certification sample. `None` means no threshold
was certified; retain unconfirmed states in that case. A certified threshold can
have zero coverage, so publish coverage beside any risk claim.

## Duplicate and party evaluation

`evaluate_duplicates` accepts typed sequences keyed by `pair_id`. `DuplicateTruth`
contains the independent same-job label plus both organization/reference/lane
triples. `DuplicatePrediction` contains the predicted same-job label and the
observed action (`new`, `update`, `flag`, `merge`). Classification precision/recall
use the labels, with undefined denominators reported as None. No generated label
is used as its own truth.

A matching organization/reference on another lane must be flagged, irrespective
of the independent same-job label. Both automatic update and merge fail that
check. A same-lane repeated job must not open a new job. Absent predictions fail
the A-02 check. `a02_ok` checks these action rules and evidence presence, not a
chosen precision/recall target; assess those metrics separately. Empty evidence
does not pass. Duplicate/extra identities are input errors.

`evaluate_party_resolution` accepts `PartyPrediction`, `PartyTruth` and an
independent allowed master-ID snapshot. A prediction includes `usable`, the
observed step-release decision. An expected ID must exist in the snapshot; None
means no match exists. Predicted IDs outside the snapshot count as invented.
Known but wrong IDs are counted separately. A failed match released as usable is
another failure. An unresolved, blocked result is valid. PASS requires nonempty
evidence, zero invented/wrong parties, complete predictions and zero release
violations. The evaluator does not perform entity matching or create a party.

## Synthetic data

`generate_synthetic(directory, seed=1701, n_documents=100)` returns prediction and
truth paths. It uses a local seeded RNG, writes MODEL identifiers, and refuses to
overwrite either file. Three fields per document illustrate accuracy and review
load; they are not a claim about operational document statistics. The repeated
split test uses an explicit synthetic probability model with known population
risk. Simulation is a regression check, not a proof of a finite-sample theorem or
a claim about Kinward Freight or CargoWise performance.
