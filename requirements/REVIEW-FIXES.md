# Source-review corrections — reconciled 20 October 2026

Commit `4bb0fe6` (16 October 2026, review of baseline `437b1ea`) was found in a
separate bundle after later financial-control, access-preset and connected-workflow
work had already changed the maintained tree. On 20 October each hunk was
reviewed against current behaviour and merged by hand where it overlapped. The
whole patch was not applied. Nothing here has been deployed to JAKH.net or
installed into a customer database.

| Finding | Change in the maintained tree | Regression evidence |
|---|---|---|
| Server-owned values accepted through context defaults | Shared presence-based `jakh_core.workflow.has_server_defaults` (false/zero/empty defaults are input too). `execution_controls._has_server_defaults` is now an alias of it, so later modules that import that name keep the same check. Applied to estimates/lines, BOQ intake, purchase requests/orders/lines, budget revisions, forecasts, variations, cash-flow policy, subcontract amendments/reversals/lines, service bills, BOQ revisions/lines/reports, quantity snapshots, report outputs, project closure flag, WBS and allocation rows, material requests/returns, assurance cases and document revisions | `test_review_controls.py`, `test_context_integrity.py`, `test_estimate.py`, `test_assurance.py` |
| Controlled attachments could be relinked without checking the destination | One registry of controlled models/editable states. Native defaults resolved during upload; current and proposed parents both checked under a fixed lock order; write access and existence required; linked files forced private. Material-return evidence now uses the same implementation (draft only) instead of its separate copy | `test_assurance.py`, `test_material_completion.py`, `test_review_controls.py` |
| Future permit could start early | Full start/end window checked after the transition row lock, including both boundaries | `test_assurance.py`, `test_review_controls.py` |
| Estimate approval card queried a nonexistent state | Dashboard counts `review` estimates with the same drill-down domain | `test_estimate.py` |
| Pending reviews diluted turnaround averages | Average restricted to timestamped completions (zero-day completions kept); separate pending review age field | `test_assurance.py`, `test_review_controls.py` |
| Unbounded dashboard project detail and Python ledger totals | Server-validated pages of 1–50 projects (client uses 20) per company; card totals use native grouped queries over the full permitted active portfolio; alert count uses a domain, not an ID list | `test_construction_reporting.py`, `test_dashboard_frontend.mjs` |
| Older acceptance matrix appeared to contradict later engineering work | `engineeringReconciliation` links each SOW scenario to implementation steps and tests; human acceptance fields stay unsigned | `test_addon_static.py` |

## Reconciliation decisions

- Later role widening (`REPORT_READ_ROLES`, commercial/planner/storekeeper roles)
  was kept; the old patch's role lists were not reintroduced.
- Later construction-report fields (forecast explanation, unallocated rows,
  `action_open_for_project`) were kept; only the portfolio paging/aggregation
  and context-default checks were merged in.
- The later dashboard behaviour (mount-time loading, module toggle, server-side
  report opening) was kept; paging was added on top.
- The old CI step is unnecessary: CI already discovers every `tests/test_*.py`.
- The old `deploy/review-verification.json` receipt was not carried over; it
  described the old branch, not this merge.
- Module versions are bumped above the 20 October release so an authorised
  upgrade loads the new field and views: `jakh_core`, `jakh_assurance`,
  `jakh_estimate` 20.0.2.0.2, `jakh_operations` 20.0.5.0.3,
  `jakh_workflow` 20.0.2.0.1.

## Before deployment

Take an authorised, matched database-plus-filestore backup, then upgrade the
five modules above through the reviewed offline procedure and rebuild assets.
Check on the real host: attachment uploads and relinks, future/expired permits,
role/company limits, review averages, and first/next/last dashboard pages with
identical card totals. Paging and grouped queries are not a measured
performance SLA. This document does not authorise that production operation.
