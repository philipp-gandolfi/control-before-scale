# The offline demo

`uv run emh demo`, in the source tree and the environment of `uv.lock`, runs a pilot week without a
tenant, a database or a clock (Design 5.2, C6 v2):

1. It copies the package's MODEL configuration to `demo/out/config/`: the seven receiving files and the charter with
   its metric catalog, as the page worker and the scorecard sweeper load them.
2. It replays the realism corpus (`corpus/realism/EM03_corpus_v1.jsonl`, 200 synthetic messages of November 16 to
   20, 2026) through the receiving pipeline, one message after another, against its read model.
3. It evaluates what V2 did against the registered policy (`config/rules/eval-policy.v1.yaml`): `result.json` and
   `summary.md` hold aggregates, `divergences.json` the messages where V2 and the policy part, by ID.
4. It builds the Monday Scorecard of the corpus's week, 2026-W47, for the branch manager, operations and IT, from the
   replayed work items, as the sweeper would on Monday, November 23, 08:00 in Houston: `scorecard-2026-W47-*.json` and
   `.html`. Every corpus mailbox counts in the pilot's team, OCEAN-IMPORT.

Every name, address and number in it is MODEL data (RFC 2606). The output is the same on every run; `demo/out/` is
not part of the package.
