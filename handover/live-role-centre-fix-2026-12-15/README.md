# Live ERP role-centre fix: bring it into Git — started 15 December 2026

**Why:** the owner's read-only VM check (15 December, 08:09 UTC, see `START-HERE.md`) found the live ERP app is
`jakh-demo-r47-role-centre-fix-live` (release `jakh-demo-20261210-role-centre-fix`), made after the dashboard
follow-ups release, and that neither release was recorded in Git. `main` is behind live, so no ERP release may be
built from `main` until the fix's source is in Git.

**Status:** done. The live fix's source is in Git and merged into `main`. Nothing on the VM was changed.

## Step A — inventory (read-only)

[inspect.py](inspect.py) runs on the VM as root, sent from Cloud Shell. It reads the running apps and the source
receipt inside each running ERP app, the `/opt/jakh-role-centre-fix-*` and `/opt/jakh-dashboard-followups-*`
folders (file names, sizes, SHA-256, `payload.json`, the controller's description) and the names of the files in
their `/var/lib` state folders plus their small JSON receipts. It never reads database copies, starts or stops
nothing, and prints only `CHECK <name> <json>` lines. Tested on a stand-in folder layout, not on the VM.

Next, from its output: compare each payload file's SHA-256 with Git at the recorded source commit. If all match,
the source is already in Git and only the record is missing; otherwise fetch only the files that differ.

## Result of Step A (owner ran it, 15 December 2026, about 08:45 UTC)

| What | Found |
| --- | --- |
| Running ERP app | `jakh-demo-r47-role-centre-fix-live`, image `sha256:cf809bac2e1e…`, created 10 December 18:05 UTC, up 10 hours |
| Stopped, kept | `dashboard-followups-live` (`c5ceba77e17a`), `dashboard-order-live`, `workspace-order-live`, `checked-fixes-live`, `native-pdf-live` |
| Image receipt (live) | release `jakh-demo-20261210-role-centre-fix`; parent image `c5ceba77…` (dashboard follow-ups); `source_commit` `46751a14…` = SHA-256 of its `payload.json`; 166 modules; `jakh_core` 20.0.2.36.2, `jakh_operations` 20.0.6.29.6, `jakh_branding` 20.0.1.22.3 |
| Dashboard follow-ups folder | every file equals Git's `a99567f9` release controls (payload `c44d0385…`, source `32be5ddc`). It went live on 10 December: off-VM backup `daily/2026-12-10T130736Z` restore-verified, golden `dashboard-followups-2026-12-10T131323Z` |
| Role-centre fix folder | `payload.json` `46751a14…`: parent release dashboard follow-ups, `parent_commit` `32be5ddc`, `source_commit` `229cdaa4…` (not on GitHub: "No commit found"), 6 files replaced, tests not shipped: `jakh_designer/tests/test_automation.py`, `jakh_operations/tests/test_role_centre.py`. Off-VM backup `daily/2026-12-10T175113Z` restore-verified, golden `role-centre-fix-2026-12-10T175711Z`. Rehearsal and live: unchanged counts (78 users, 166 modules, 729 menus…), 28 designations none failing, PDF service ok |

## Checks made from it (cloud session, 15 December)

- The release controls another session copied into this branch (`handover/live-role-centre-fix-2026-12-10/release-controls/`,
  commit `a6bb193`) match the VM's SHA-256 for all 12 files, and each payload file's content matches its name.
- For each of the six files: `main`'s file, through the build's import rewrite (`scripts/make_release_package.py`
  `runtime()`), equals the payload's recorded `parent_sha256`; the source written here (payload, with `jakh_erp`
  turned back into `odoo` in the one Python file that has it), through the same rewrite, equals the live payload.
  So `main` plus these six files is the live runtime for every shipped file. `main` differed from `32be5ddc` only in
  `jakh_designer/tests/test_automation.py` (the deadline test fix).
- All 41 frontend test files pass.
- The no-database Python suite (`unittest discover -s tests`), set up as GitHub's `native-regression` job does it:
  a full clone, the pinned Odoo archive (SHA-256 verified) unpacked with `scripts/prepare_source.py` as
  `JAKH_NATIVE_SOURCE`, the offline RTL compiler from `scripts/install_rtlcss.py` as `JAKH_RTLCSS`, libsass, and
  Odoo's `requirements.txt` (with `psycopg2-binary` for `psycopg2`; `python-ldap` left out, it needs build headers):
  **1,346 tests, OK, 9 skipped**, identical with the fix (`f72fad4`) and without it (`6c26ce0`). The skips are the
  website build (4) and five historical website-release records. A first run in a shallow clone without those
  libraries showed 14 failures and 58 errors, the same with and without the fix; this run showed every one of them
  came from the missing history and libraries (the earlier note said so before it was proved).
- Not run: native Odoo tests (they need the Cloud Shell or GitHub run), browser checks.

## Still open

- The fix's own tests were not shipped and `229cdaa` was never pushed: add native tests for the Site engineering role
  centre (approved requests counted by `required_date`) and a frontend test for the dashboard fallback.
- GitHub Actions still refuses every job (account billing), so native tests need Cloud Shell until that is fixed.
