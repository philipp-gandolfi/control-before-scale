# ADR-017 · A writing adapter is imported by the app only (proposed in C5)

- **Status:** proposed in increment C5 (O19); for review in EM17 (Reviewer B)
- **Context:**
  - Up to C4 every adapter only read, and static tests forbade any write in `emh.adapters`.
  - C5 needs the first writer: subscriptions (`POST /subscriptions` and `PATCH /subscriptions/{id}`; since C5 v2 no
    `POST /subscriptions/{id}/reauthorize`, because one PATCH renews and reauthorizes, EM17 G-F66).
    The effect writers (categories, drafts, moves) follow after the tenant tests (O18).
- **Decision:**
  - A writer lives in its own module; the import contract `writers-only-from-the-app` lets only `emh.app` import it.
  - The never-delete and no-write scans keep scanning every other adapter. The writer is listed by name as an exception,
    and a test of its own holds it to `GET`, `POST` and `PATCH`, on paths under `/subscriptions`; no module of the
    package names `DELETE`.
  - The writer makes no retry: a create whose answer is lost may have succeeded, and the keeper's next list shows it.
- **Consequences:** every later writer repeats the pattern: a module, an entry in the import contract and in the scans'
  exception list, and its own static test.
- **Rejected:** a general writing client in `emh.adapters.graph.client`, which would end the read-only rule for the
  adapter the whole receiving end depends on.

## Addendum, C5 v2 (review EM17, G-F70)

The import-linter contract `writers-only-from-the-app` is of the type `protected`: `emh.adapters.graph.subscriptions`
may be imported only by `emh.app` and its modules. A list of forbidden importers missed the package
`emh.adapters.graph` itself and any module added later; `tests/static/test_layers.py` shows that the type reports such
an import.

