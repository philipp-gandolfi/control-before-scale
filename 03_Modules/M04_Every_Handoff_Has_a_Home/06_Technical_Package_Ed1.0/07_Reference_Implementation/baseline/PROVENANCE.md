# Baseline: the review sketch, unchanged

`ehh_sketch.py` and `test_ehh_sketch.py` were extracted byte for byte from section 5 of the first review (EH01) by a script, not retyped. They are kept unchanged so each gap can be reproduced against them before it is fixed in src/.

- Run: `cd baseline && python -B -m unittest test_ehh_sketch -v` (13 tests).
- tests/test_review_gaps.py imports this module and reproduces GAP-01 to GAP-09. Those tests pass while the gaps exist here.
- Do not edit these two files. Fixes belong in src/.
- For the final package: keep this folder in the technical kit only if the builder wants the before-and-after evidence. Otherwise drop it together with tests/test_review_gaps.py and keep docs/FIX_TO_TEST.md.
