# Dashboard follow-ups — release prepared 9 December 2026

Owner, after the dashboard box-order release went live: "any suggestions to improve JAKH ERP?", then "let's just do all
of them". **Status (observed 15 December): it went live about 10 December, run from outside Git, then a further
unrecorded release, `jakh-demo-20261210-role-centre-fix`, replaced it; its source is in `main` since 15 December (see `../live-role-centre-fix-2026-12-10/README.md`). Do not run it again.** Release `jakh-demo-20261209-dashboard-followups` (app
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

**Passed, 15 December 2026, 07:26–07:51 UTC, in Claude's cloud session** (no 40-minute limit, Chrome available): the
same steps as `native-tests.sh` on exactly the release-files commit `a99567f99a0b7468564303d322249e7d68cdfa1b`:
Odoo archive checked against `vendor.lock.json` (`53b2b33a58b9`), clean runtime, a new synthetic PostgreSQL 16
cluster, the 166 reviewed modules installed, then every test of the 13 JAKH addons. Result line:
`JAKH_NATIVE_PASSED {"tests": 1215, "failures": 0, "errors": 0, "skip_notices": 0}`; the new
`test_administrators_may_view_any_role_centre_and_nobody_else_may` ran; the three construction PDF tests ran with Chrome
and passed (nothing was excused). Per addon: operations 523, resources 236, branding 183, core 177, AI 106, portal 87,
designer 75, meeting 51, estimate 50, workflow 48, MCP 16, migration 13, assurance 10. Run before 19:00 UTC, so the
automation test's evening failure (fixed later in `dfcc5165`, a test-only change) did not apply. This stands in for the
GitHub checks that "Before Step 1" asks for while GitHub Actions is refused for billing.

Step 1 copies the pinned Training Library list from `/var/lib/jakh-workspace-order-20261208/`. The weekly clean-up
(`handover/server-retention-2026-12-09/README.md`) removes release folders untouched for 14 days that no container
mounts, so run Step 1 soon (before about 22 December); if the file is gone, Step 1 stops at its checksum check and
nothing changes.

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
