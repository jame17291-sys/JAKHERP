# Retained walkthrough coverage — 4 November 2026

Added connected examples to 65 previously empty menu screens and cleaned 67
presentation fields. There are 106 saved example groups, including personal
training/expense examples for the actual preview administrator and a current
portfolio delivery. See [verification.json](verification.json) and the
[safe application guide](../../docs/SAMPLE-COVERAGE.md).

The update was rehearsed on separate database/filestore restores before the
retained local preview was changed. Its completed manifest and all saved record
IDs were checked; a repeat invocation did not duplicate examples. No company or
practice-data reset, new credentials or live vendor transport was used.

The 1,019 original project-control entries and 931 original journal lines are
unchanged. Of 393 original journal entries, 207 only received the expected cleaned
supplier display name and write metadata; no original financial facts changed.
All 818 original attachment files retain their hashes. New plant, stock and bank
examples are additional native records, with normal accounting and approval links.

The final portable suite passed 533 tests. All 14 frontend regression entry points
passed, including their pinned-native sections. Native role-controlled sample
workflows, saved-copy persistence and English/Arabic browser views were exercised.
The earlier 862-test native acceptance remains prior evidence; it was not run over
the retained database. No installed addon/runtime code changed in this task.

The browser check found that the active QA preview account differs from the
maintenance administrator. Both now have personal samples. For a later preview
administrator use `expand_sales_demo.refresh_personal_examples`, not a data reset.
CFO, Director and Project Manager reports remain recipient-scoped: use the eye
control to view that designation, then My Work → My scheduled reports.

A previous portfolio delivery retained the prior summary. Its immutable history
was preserved and a fresh native delivery generated from the 4 November summary.
The maintained seed now refreshes the native summary before generating reports.

Twenty-nine menu actions remain empty: service/access/consent/readiness histories,
optional unassigned configuration, feedback not fabricated as customer responses,
and the administrator's recipient-only report inbox. Their names are recorded in
the receipt. They are not missing operational source records.

Git stores source and this handover. Matching database and filestore checkpoints
are private local state outside Git; they must travel separately to another laptop.
Never publish the raw database, filestore, private configuration or login material.
The previous clean-code archive predates this source task; use the latest GitHub
checkpoint for scripts and keep the verified clean runtime policy.
