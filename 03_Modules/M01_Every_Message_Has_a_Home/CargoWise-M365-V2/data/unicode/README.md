# Unicode data (O5)

`18.0.0/confusables.txt` is the TR39 confusables file of Unicode 18.0.0, unchanged:

- source: https://www.unicode.org/Public/18.0.0/security/confusables.txt
- file header: `Version: 18.0.0`, `Date: 2026-08-06, 01:05:35 GMT`
- size 763,128 bytes, 6,712 mappings
- SHA-256 `6ed3ee967c9dfdf6677d563c9985182fbc50a2efb7d6059cd57b2e2ce18f5b92`, pinned as `CONFUSABLES_SHA256` in
  `src/emh/domain/normalize.py`; `ConfusableTable.pinned` refuses any other bytes

The file is distributed under the Unicode License; its terms are linked in the file header
(https://www.unicode.org/terms_of_use.html). To update it, replace the file, change the pin and the version in
`normalize.py`, and run the tests: `tests/unit/test_em11.py` checks the pin, the ASCII rule (C-02) and idempotence on
every entry.
