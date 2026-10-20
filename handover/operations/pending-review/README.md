# Preserved review fixes requiring integration

Commit `4bb0fe6` (“Fix workflow defaults, controlled evidence, and dashboard
accuracy”, 16 October 2026) was found in the separate local
`JAKHERP-review-fixes.bundle`. It was not fully incorporated into the latest ERP
working tree. Keep it as deliberate pending work, not as the production source.

`review-fixes-4bb0fe6.patch` is the exact binary-capable Git diff from baseline
`437b1ea1bf05251b60baaea2123658681d2c4c5b` to that commit. The original bundle is
retained in the root handover's private recovery/provenance material.
`review-fixes-inventory.json` records the file-by-file comparison with the
consolidated `erp/` tree. It found:

- 21 files where the maintained file still equals the old baseline, so the
  review change is absent.
- Nine files that can merge mechanically but still need semantic review.
- 11 files with overlapping changes needing a manual reconciliation.
- Two identical files and one change already subsumed by later source.

Missing work includes guards against caller-supplied workflow defaults; checking
both ends of controlled attachment relinking with stable locks and privacy;
permit start/end validation; the estimate-approval dashboard state; pending
document-review age; and dashboard pagination/aggregation changes. Some files
overlap later financial-control, access and connected-workflow changes.

Do not apply the entire patch over the latest source or copy old addon files
wholesale. Review each change against current behavior, preserve later fixes,
carry over the relevant tests and Arabic messages, then run the portable suite
and full tagged native regressions on a new isolated synthetic database. The
old review receipt is historical, not acceptance of the merged result.

No part of this patch was applied or deployed during local consolidation. The
240 passing portable/native-source tests recorded in `../../docs/` describe the
maintained tree; they do not validate these pending changes or prove that the
issues addressed by this separate patch have been fixed.

## Reconciliation status — 20 October 2026

Reconciled by hand into `erp/` and recorded in `erp/requirements/REVIEW-FIXES.md`.
Later role widening, construction-report features and dashboard loading were
kept; the review fixes were layered on top. Checks after the merge: portable
suite 246 tests with 0 skips, nine frontend suites, and 285 native tagged tests
with 0 failures/errors on a new synthetic database. The change is local only:
not committed, pushed or deployed. This patch and inventory stay as provenance.
