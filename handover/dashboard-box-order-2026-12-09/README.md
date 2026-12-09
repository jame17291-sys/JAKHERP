# Drag the boxes on every dashboard — source, 9 December 2026

Owner: "can we apply the box dragging across all dashboards in the ERP?", then "start the drag-and-drop for all
dashboards". **Status: source and tests only, not released.** The live demo still has dragging on the Project
overview only (`jakh_operations` 20.0.6.29.4, released 9 December 13:15 UTC).

## What changes

| Page | Boxes | Saved in |
| --- | --- | --- |
| Home screen | the app tiles | `res.users.jakh_page_orders["home"]` (new) |
| The 13 area overviews | the section cards | `res.users.jakh_page_orders["area:<menu XML ID>"]` (new) |
| Reports hub | the report topics | `res.users.jakh_page_orders["report_hub"]` (new) |
| Role centres | the sections (key figures, chart, reminders…) | the existing `jakh_role_centre_layout` (hidden sections stay hidden) |
| Project overview | the 13 reports (unchanged behaviour) | the existing `jakh_workspace_order` |

Not changed: the seven construction spreadsheet dashboards (charts placed on spreadsheet cells, not separate boxes)
and My Dashboard (Odoo's own board, which already drags).

One shared helper, `addons/jakh_core/static/src/reorder.js` + `reorder.scss`, now drives every page, the Project
overview included: a grip on each box's top edge (shown on hover, focus, while dragging and always on touch screens),
mouse/pen/touch drag with Escape to cancel and scrolling near the page edges, arrow keys (mirrored in Arabic), Home and
End, a screen-reader announcement after each move, "Reset layout" while the order differs from the standard, and a
warning when a save fails. Orders hold menu XML IDs (ids for menus without one) and report-topic codes; a box the person
cannot see is never shown by a saved order, and new boxes appear after their standard neighbour. The page orders reach
the browser with the session (`ir.http.session_info`), so pages draw in the saved order without an extra request.
`res.users.set_jakh_page_order(page, order)` writes only the caller's own field and refuses unknown page names, keys of
the wrong shape, repeats and more than 200 keys or 40 pages.

Versions: `jakh_core` 20.0.2.35.2 → 20.0.2.36.0 (new field), `jakh_operations` 20.0.6.29.4 → 20.0.6.29.5.

## Checks (this Mac)

- `node tests/test_dashboard_reorder_frontend.mjs` (new): helper (pointer drag, no swing-back, Escape, main button only,
  keyboard incl. right to left), home apps, area cards, report hub topics (only visible topics move), role-centre
  sections (hidden ones skipped and kept hidden), saving, session copy, reset, failed save.
- Every `tests/test_*_frontend.mjs` passes; four existing ones now load the shared helper (`tests/reorder_context.mjs`).
- `tests/test_arabic_catalogs.py` passes (10 new `jakh_core` Arabic entries; the retired operations grip hint removed).
- Native test added, not run here (needs the Odoo test database):
  `addons/jakh_operations/tests/test_role_centre.py::test_dashboard_box_orders_are_each_users_own_and_checked`.
- Full portable Python suite: 1,314 tests, 15 errors, all from this Mac's Python 3.9 and missing libraries
  (`markupsafe`, `dateutil`, `reportlab`, `tarfile` `filter`), none in the changed files.
- `scripts/verify_publish_tree.py`: ok.

## Still to do

A demo release built like `handover/workspace-report-order-2026-12-08/` (upgrade `jakh_core` and `jakh_operations`,
rehearsal, backup, promote, rollback kept), then a browser check on the live demo in English and Arabic.
