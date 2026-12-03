# ADR-020 · The locator: a copy's immutable ID beside its hash, for the writers that act on the copy (proposed in C7 v1)

- **Status:** proposed in C7 v1; review EM25 (Reviewer B).
- **Context:**
  - The work item keeps each copy of a message as `(mailbox_code, immutable_id_hash)` (workitem.v1). The ID itself is
    not in the work item: a hash is enough to recognize a copy again.
  - A category and a reply draft act on one copy in one mailbox (`category.set`, `category.remove`, `draft.create`).
    Graph needs the immutable ID for that. The deadline sweep changes a category days after the message was read, so
    the ID is not at hand when the row is dispatched. A move carries the ID in its payload already (C4).
- **Decision:**
  - Table `locator (mailbox, id_hash, immutable_id)`, primary key `(mailbox, id_hash)`, in both schemas. The page worker
    writes a row when it has read the copy; a second write of the same copy is the same row (insert where absent).
  - The runtime role may `SELECT` and `INSERT`, never `UPDATE` or `DELETE`. An immutable ID does not change.
  - The writers find the ID through the work item: its delivery in the target mailbox, the hash, the locator. Without
    a row the writer refuses the call (`effect.rejected`): V2 acts only on a copy it has read.
- **Consequences:**
  - The store holds immutable IDs in clear in one more table. They name messages, not their content; ADR-019 still
    holds (no text, no address). No on-call view reads the table (`tests/static/test_tsql.py` checks the views).
  - The table only grows, like every table of V2 (O32: retention follows Kinward Freight's schedule, EM20-Q09).
  - A message deleted by a person leaves its row; the writer's call then fails with 404, a refusal.
