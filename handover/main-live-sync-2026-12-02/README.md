# Bring `main` up to date with the live ERP — 2 December 2026

Owner, 2 December 2026: "Bring main up to date with live". Branch `work/main-live-sync-2026-12-02` (from `main`).

## Why this is more than one merge

No branch holds the live ERP source (see `handover/training-library-live-2026-11-30/README.md`, "Still open" 2): since
23 November the R47 releases (onboarding, Sandstone baseline, document control, Arabic training, learning library)
were applied as overlays inside the image from laptop folders. The newest source snapshot in Git is
`handover/2026-11-26-laptop-continuity` (26 November; "includes in-progress work as well as deployed changes").

## Done on this branch

1. Merged `handover/2026-11-26-laptop-continuity` (154 commits), `work/native-pdf-live-2026-12-01` (live PDF fix)
   and `work/training-library-live-2026-11-30` (the live Training Library record). Only `START-HERE.md` and
   `deploy/CURRENT-RELEASE.md` conflicted; both sides kept, newest first. `website/`, `crm/` unchanged from `main`.
2. Historical release-transport tests pin the bytes of files the live source has since changed. As the repository
   already does (`tests/historical_transport.py`), the exact historical bytes are frozen under
   `tests/fixtures/r29/` (seven files, each found byte for byte in Git history) and `tests/fixtures/r45/`
   (five module manifests of the last recorded composite). No check was loosened.
3. Portable tests: 1326 run; remaining failures are two real findings in the live source (below) and the
   full-history check, which a shallow local clone fails and CI (`fetch-depth: 0`) passes. 39 frontend suites pass.

## Findings in the live source (fixed below, owner: "Fix them first, then update main")

- `test_data_load_order`: eleven menus are defined twice; `views/construction_navigation_views.xml` (R47 navigation)
  redefines menus first defined in `jakh_assurance`, `jakh_operations` and `jakh_portal` view files; the later file wins.
- `test_arabic_catalogs`: `jakh_portal/models/construction_forms.py:27` "Select controlled revisions from this
  project." has no Arabic catalogue entry.
- Native tests on the live source (845 in `jakh_operations,jakh_portal,jakh_designer` and dependants): 9 failed,
  8 errors, identical without the PDF fix (role-centre menu names, report catalogue, demo pictures, demo-phase helpers).

## Next: compare with the live image (owner-run, read-only)

`expected-jakh-runtime.json` lists the SHA-256 of all 957 files under `addons/jakh_*` in this branch's runtime as built by
`scripts/build_clean_runtime.py` (checked locally: the comparison code reproduces all 957). `compare_live_runtime.py`
hashes the same files in the running demo image (throwaway container, no network) and lists what differs; it keeps the
live versions of the differing files in `/root/jakh-live-diff-20261202.tgz` on the VM for the next step.

## Result of the live comparison (owner run, 2 December 2026, 06:26 UTC)

Live image `sha256:fadc7ded…` (app `jakh-demo-r47-native-pdf-live`): 968 JAKH files; 924 identical to this branch,
32 different, 12 only in live, 1 only in this branch. The owner pushed the 44 live files unchanged (archive
SHA-256 `93fdc070…`, checked) to `work/live-runtime-files-2026-12-02` (`20d21b78`).

## Live code brought into source (this commit)

- The 29 live Python files were turned back into source form (`jakh_erp` → `odoo`, the reverse of
  `scripts/build_framework_fork.transform_python`); each re-transforms to the exact live bytes. Other files are
  copied by the build unchanged and were taken as they are.
- Every code and data difference went one way: live is newer (higher module versions; Training Library, project
  correspondence and transmittals, Excel examples, access-setup wizard, payroll). All 38 non-test files are live's.
- The 6 differing test files are kept from the 26 November snapshot: they are newer than live's (for example the
  live project-company fix's test, and the PDF tests of the live PDF release), and `tests/construction_pdf.py` stays.
- Proof: this branch's runtime, rebuilt with `scripts/build_clean_runtime.py`, is byte-identical to live for all 962
  non-test files; only those 6 test files differ and the one helper is extra.

## Fixes after the live baseline (owner: "Fix them first, then update main") — not live yet

`cf1ea42e` is the live baseline (byte-identical runtime). The commit after it fixes what the repository's own checks
found in the live code. Nothing here is deployed: it reaches the demo with the next ERP release, which must start
from `main` and go through the usual guarded release (backup, rehearsal, owner run, browser check).

What changes for people using the ERP:

- Project correspondence in Arabic: 84 messages, buttons and labels of the live correspondence/transmittal code had
  no Arabic translation and showed in English; they now have Arabic. The "Correspondence" buttons named a former
  icon (`fa-envelope`) the icon font does not draw; they now use `mail`. Status columns are called "Status"/"الحالة".
- Role centres: the "Quality & HSE Actions" and "Document Control & Specifications" shortcuts now read like the
  menus they open ("All quality & HSE actions", "Document Control"; Arabic likewise). Report H03 in the report hub too.
- Payroll periods now keep their history in the chatter (created by, every status change: prepared, approved,
  posted, reversed), like every other JAKH document a person approves. Payroll periods remain HR/Finance only.
- Excel import: the 12 new data types of the live code (correspondence, approvals, transmittal acknowledgements,
  material approval items, inspection checklist items, AI form drafts, payroll, payslips, WPS settings and files,
  workforce localization) are listed as entered on their own screens, not by bulk import, with the reason.
- Payroll "Project timesheets" button label is translated when opened from a payslip.

No visible change:

- Menus: eleven menus were defined twice (first in their module, then redefined by the R47 navigation file). Each is
  now defined once with the values live shows. Proof: all 729 menus (233 JAKH) of a fresh install compared with the
  live-code install: English and Arabic names, parent, order, action, access groups (see verification below).
- Two window actions now name their form view explicitly (`views`), as the repository's contract requires.
- Test-only: nine test helpers found the demo scripts by path and failed inside the built runtime; they now honour
  `JAKH_SOURCE_SCRIPTS` (set by `scripts/native_staging.py`). An older branding test expected Document Control in
  its pre-R47 place; it now expects Contract administration when the portal is installed, as live has it.
- Module versions: assurance 20.0.2.5.1, core 20.0.2.35.2, migration 20.0.1.2.2, operations 20.0.6.29.3, portal
  20.0.3.3.6, resources 20.0.1.36.4. `jakh.payroll` gains the chatter (no new table columns besides the chatter's own
  links; existing payroll rows keep their data). The R44 acceptance list (`deploy/release/r44_checks/history.py`)
  names payroll too, as the R45 release did for its documents.

### Verification of the fixes (2 December 2026, local synthetic databases only)

- Native (database) tests, fresh synthetic cluster, all 166 runtime modules installed, all 13 JAKH modules tested:
  **1212 tests, 0 failed, 0 errors** (`jakh_operations` 520, `jakh_resources` 236, `jakh_branding` 183, `jakh_core` 177,
  `jakh_ai` 106, `jakh_portal` 87, `jakh_designer` 75, `jakh_meeting` 51, `jakh_estimate` 50, `jakh_workflow` 48,
  `jakh_mcp` 16, `jakh_migration` 13, `jakh_assurance` 10). The same run on the live baseline: 1204 tests, 12 failed,
  11 errors (all addressed above).
- Menus: every `ir.ui.menu` with an external ID, fresh install of the baseline vs. the fixes (each after its full test
  run): 729 menus (233 JAKH), identical English and Arabic names, parents, order, actions, access groups and paths.
- Portable tests: 1326 run, all pass except the full-history check (shallow local clone; CI uses `fetch-depth: 0`).
  39 frontend suites pass.
- Not done: no hosted rehearsal, no live change, no browser check of the fixes. Those belong to the next ERP release.
