"""Measurement (Design 6.2 to 6.5; increment C6): the Monday Scorecard and the baseline before the pilot.

- `charter`: the scorecard's settings from the measurement charter (MODEL until Kinward Freight signs it, T11).
- `weeks`: ISO weeks in the branch zone, and when each week's report is due: Monday 08:00 in the branch, computed in
  code from UTC, because Flex Consumption on Linux has no `WEBSITE_TIME_ZONE` (F45, EM08-82).
- `scorecard`: one `scorecard.v1` document per ISO week and audience, from the work items, the read model in force and
  the freshness of capture; teams and classes only, never a person; small groups and cells are suppressed.
- `render`: the same document as one self-contained HTML page.
- `publish`: the page as a `scorecard.publish` row and the link as a `scorecard.mail.draft` row, at most once per week
  and audience: the action key is the guarantee.
- `trace`: the pre-period from Message Trace aggregates, transport volume only (Design 6.2).
"""
