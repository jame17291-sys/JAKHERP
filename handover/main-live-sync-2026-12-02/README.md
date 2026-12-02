# Bring `main` up to date with the live ERP — 2 December 2026 (in progress)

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

## Findings in the live source (not fixed here; owner decision)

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
