# Corpora

| File | Source | SHA-256 |
|---|---|---|
| `realism/EM03_corpus_v1.jsonl` | EM03, Reviewer A, 200 synthetic messages | `47b33a8efd95a75062200aa9261df91f563ecdc89f5ac033ab4e1a509947be08` |
| `realism/EM03_readmodel_v1.json` | EM03, Reviewer A, synthetic read model, 50 jobs | `1fce4a0428d792d844dbc42a3e0b0c23df1838a46e9505f344021e2a28350794` |
| `realism/SHA256SUMS` | the seal of the two files above, as `emh eval` checks it (C6 v2) | – |
| `realism/EM03_notifications_v1.json` | EM03 Track 1, N01 to N20, transcribed as data in C6 v2 (O17) | in `SHA256SUMS` of the package |

The realism corpus is for regression and tuning: `emh eval --corpus realism` replays it and
`tests/eval/test_evaluation.py` pins its figures (C6 v2). The holdout (EM06, Reviewer B, 100 messages) is sealed and is not
part of the package. `emh eval --corpus holdout` checks its seal and the registration made before the run (policy hash,
configuration, code), and its divergences are read only after the one acceptance measurement is recorded. EM06 is
measured only after Gandolfi Insight's OK; until then it stays unread.
