# Role-centre fix — live since 10 December 2026, recorded 15 December 2026

**Status: LIVE** (found by the owner's read-only check on 15 December, 08:09 UTC; it was not recorded at the time).
Release `jakh-demo-20261210-role-centre-fix`, app `jakh-demo-r47-role-centre-fix-live`, image
`sha256:cf809bac2e1e…`, on top of `jakh-demo-20261209-dashboard-followups`. `golden.json` names its reset copy
`role-centre-fix-2026-12-10T175711Z`; the nightly reset of 14 December used it normally (76 users). Rollback app
`jakh-demo-r47-dashboard-followups-live` is kept, stopped; the VM folders are `/var/lib/jakh-role-centre-fix-20261210`
(private: rollback copy, passwords; stays on the server) and `/opt/jakh-role-centre-fix-20261210` (release controls).

**`main` now holds its source**, so `main` again builds exactly what is live (checked below). Build the next ERP
release from `main`.

## What changed

| Change | Where |
| --- | --- |
| The Site role centre failed for anyone who can read material requests (for example an administrator who also manages projects, picking "Site" in "Role centre for"): it counted requests by `approved_at`, a field material requests do not have (only material plans do). It now counts approved and issued requests by the day the site needs them (`required_date`); the KPI, the "fully issued" gauge and the monthly chart use the same set. | `jakh_operations/models/role_centre_supply.py` (`_jakh_role_centre_site`) |
| A chosen role centre that fails no longer takes the dashboard down: it opens the shared overview, forgets the choice and shows "That role centre could not be opened." (Arabic: «تعذّر فتح مركز الدور هذا.»). A failed pick keeps what was shown and is not remembered. Before, the failing choice was kept in the browser, so every later visit failed too. | `jakh_core/static/src/dashboard.js`, `jakh_core/i18n/ar.po` |
| The drag grip on the boxes is centred in Arabic (right to left) too: the RTL compiler turned the `translateX()` round, so the separate right-to-left rule undid it; it is now centred with `inset-inline: 0; margin: 0 auto`. | `jakh_core/static/src/reorder.scss` |

Versions: `jakh_core` 20.0.2.36.1 → 20.0.2.36.2, `jakh_operations` 20.0.6.29.5 → 20.0.6.29.6. No database change.

## How the source was recovered

The release was built from commit `229cdaa4553c872817f4bc00018ff5cc716502ec`, which was never pushed (GitHub: "not our
ref"). Its parent `32be5ddc` (the dashboard follow-ups source) is on GitHub. The owner copied the release controls
unchanged from `/opt/jakh-role-centre-fix-20261210` into [release-controls/](release-controls/) (commit `a6bb193a`):
`payload.json`, `parent.json`, the overlay, controller, Dockerfile and the six shipped files under `payload/`.

1. Every payload file matches its sha256 in `payload.json`.
2. `main` (`d954d738`) built with `scripts/make_release_package.py` `runtime()` gives exactly each file's
   `parent_sha256`, so `main` equals the live parent (dashboard follow-ups; all 10 of its payload files also equal
   `main`'s build).
3. The six files were turned back into source form (the build renames `odoo` to `jakh_erp` in Python; the reverse is
   a token-exact rename) and rebuilt: each rebuild is byte for byte the live payload file.

The lost commit also changed two test files that the release does not ship (`test_files_not_shipped`):
`jakh_designer/tests/test_automation.py`, almost certainly the same time-zone fix `main` already has (`dfcc5165`,
10 December, test only), and `jakh_operations/tests/test_role_centre.py`, whose content is lost. A new regression
test replaces it: `test_site_role_centre_opens_for_a_user_who_reads_material_requests` opens the Site centre as an
administrator who also manages projects (a plain administrator may not read material requests, so the bug never
showed for them), for all four periods, and requires the material-request KPI and gauge.

## Checks (15 December 2026, Claude's cloud session)

- New test, alone, on the database of a full run (Odoo archive checked, clean runtime, new synthetic PostgreSQL 16
  cluster, the 166 reviewed modules): on `main`'s old `role_centre_supply.py` it errors with the live bug,
  `ValueError: Invalid field jakh.material.request.approved_at in condition ('approved_at', '>=', '2026-12-01')`, for
  every period; on the recovered file it passes.
- Full native run 1 (08:18–08:42 UTC): 1,216 tests, 1 failure, the new test itself: its first version used a plain
  administrator, who may not read material requests, so it could not reach the bug. Setup corrected (administrator
  who also manages projects); the other 1,215 tests passed.
- **Full native run 2 with the corrected test (08:44–09:07 UTC, fresh cluster): passed.**
  `JAKH_NATIVE_PASSED {"tests": 1216, "failures": 0, "errors": 0, "skip_notices": 0}`; the new test ran; the three
  construction PDF tests ran with Chrome. Per addon: operations 524, resources 236, branding 183, core 177, AI 106,
  portal 87, designer 75, meeting 51, estimate 50, workflow 48, MCP 16, migration 13, assurance 10.

- Portable suite: 1,346 tests, 0 failures (8 skipped), on a full-history checkout.
- Frontend: all 41 `tests/test_*_frontend.mjs` suites pass.

Not checked here: the live demo in a browser (the owner's demo has been running this release since 10 December).
