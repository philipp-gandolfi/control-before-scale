"""Filing, Track 3 (Design 2A.12, 2B.6, 4; increment C4): where a message lives once it is handled.

- `matrix`: the nine fields per data type, as data; the ten filing cases of EM03 are its acceptance tests
- `routing`: the template folder a message belongs in, by its class
- `propose`: IN8, record proposals for the job and moves into the default inbox, as rows for the outbox
- `review_folder`: what stays in the inbox for a person, the folder for duplicates and noise, and fail-open
- `retention`: record classes and labels, and the archive rule across configuration and template
- `controlled`: controlled documents for a SharePoint library, proposed to document control
- `pst`: the PST inventory in two steps, the import plan and its reconciliation
- `ews_inventory`: apps and scripts that still use EWS, with a path to Graph

Nothing here writes outside the outbox and the filing journal: no move happens before `limited` L3, nothing reaches
eDocs before ENT2, and nothing is imported or deleted.
"""
