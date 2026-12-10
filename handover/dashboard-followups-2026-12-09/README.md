# Dashboard follow-ups — release prepared 9 December 2026

Owner, after the dashboard box-order release went live: "any suggestions to improve JAKH ERP?", then "let's just do all
of them". **Status: release prepared, not run.** Release `jakh-demo-20261209-dashboard-followups` (app
`jakh-demo-r47-dashboard-followups-live`) on top of the live `jakh-demo-20261209-dashboard-order`; source `32be5ddc`,
release files `a99567f9` (first build `b3f14599` from `8d9db56c`, replaced after the native tests failed one rule). The owner's commands: [RUNBOOK.md](RUNBOOK.md) (two steps).

## What changes

| Change | Where |
| --- | --- |
| A system administrator can pick any role centre to view ("Role centre for", next to Refresh); without a pick they keep their own designation's centre, or the shared overview ("Shared overview" in the picker). Kept in the browser; ignored for everyone else (the server checks `base.group_system`). | `jakh_core` dashboard (`get_data`, `get_role_centre`: `role_family`) |
| The side menu lists the apps, and an area's pages, in the person's saved home and area order, and follows a newly saved order at once. | `jakh_branding` side menu, `jakh_core/static/src/reorder.js` |
| Drag grips always shown on touch laptops too, and 52 × 24 px on touch screens (was 44 × 18). | `jakh_core/static/src/reorder.scss` |

Versions: `jakh_core` 20.0.2.36.0 → 20.0.2.36.1, `jakh_branding` 20.0.1.22.2 → 20.0.1.22.3. No database change.

Dropped after a check: the home "Reports" tile opening Saved Dashboards was the existing "continue where you left off"
feature (the tile said "Continue: Saved Dashboards"), not a fault. The grips were already shown on phones.

## How it was made and checked (this Mac)

- Made by `scripts/make_release_package.py` from `release.json` and `feature.py`; `tests/test_release_package.py`
  rebuilds the dashboard-order package that ran on the VM with the same script (payload, overlay and Dockerfile byte
  for byte; the controller differs only by progress lines and the `rehearse` command).
- The overlay on a stand-in of the live runtime files: accepted (all 10 files then equal the payload; receipt names the
  release and both versions); run again: refused.
- The controller, its snapshot and feature scripts compile. The progress loop of the runbook was run with stand-in
  `systemctl` and `journalctl`: every line once, in order, and it ends with the step.
- Frontend tests (41 files, one new: `tests/test_dashboard_followups_frontend.mjs`) and the Arabic catalogue tests pass;
  libsass compiles the changed stylesheets; the touch grip size was previewed on the live demo in a phone view.
- Not run here: the new native test `test_administrators_may_view_any_role_centre_and_nobody_else_may` (needs the Odoo
  test database). Step 1 rehearses the upgrade and every check on an isolated copy before anything live changes.

## Pre-release native tests

GitHub refused every job of the run for `c9123435` on 9 December (account billing: a failed payment or the spending
limit), so the native tests did not run there. [NATIVE-TESTS-CLOUD-SHELL.md](NATIVE-TESTS-CLOUD-SHELL.md) runs the same
`native-regression` steps in Cloud Shell's temporary disk. Step 1 waits for `JAKH_NATIVE_PASSED` there, or green
GitHub checks.
Second Cloud Shell run (10 December, `c9123435`): 1215 tests, 4 failed: three construction PDF tests (no Chrome) and
`TestRoleCentre.test_users_without_a_finance_designation_get_the_shared_overview_only`, because the first build opened
the leadership centre for an administrator without a designation. Fixed in `32be5ddc`; package rebuilt as `a99567f9`.
Third run (9 December 23:15 UTC, `a99567f9`): 1215 tests, 4 failed: the three PDF tests and the R44 automation test
`test_conditions_on_linked_fields_and_assignees_from_the_record`, a test fault, not this release: it compared a
deadline set in the rule owner's zone (Asia/Dubai) with UTC's date, so it fails from 20:00 to 24:00 UTC. The test is
fixed on `main`; the release files are unchanged. The role-centre fix passed. Rerun `a99567f9` between 00:00 and
19:00 UTC.
