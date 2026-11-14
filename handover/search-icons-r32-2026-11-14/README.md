# R32 menu search icons — LIVE (owner-confirmed 15 November 2026)

R32 is live from release commit **`e3eb49c41696c723445b196ea2a4fc66345f1498`**:
image `sha256:0b2ca326f227397b77c5ba41e4e48858a0c8af5c88619ebebd37190daa5ec6c4`,
receipt `public-r32-live-838deb5877cd`, release `jakh-demo-20261114-r32`. Backup and
restore gates passed, both timers are active and R31 rollback is retained. See
[the owner-confirmed observation](../server-cleanup-2026-11-14/r32-protected-recovery-observed.json).
**Do not rerun R32.** Live browser acceptance of the change is still pending.

A later candidate commit `bf5b729` briefly added module icons to the R32 recipe; it was
never run. Those icons and the top-bar fit are prepared as
[R33](../module-icons-r33-2026-11-15/README.md). The R32 recipe files in the tree were
restored to the exact deployed `e3eb49c` bytes and `tests/test_public_search_icons.py`
checks that commit.

## What changed for users

The Ctrl+K / Search panel (`/` menus and documents) showed the same purple
placeholder image beside every JAKH area. Each app row now shows the same Material
Symbols icon the home screen and sidebar already use, in the home screen's soft teal
tile: My Work, Sales & tenders, Projects, Commercial, Contract administration,
Procurement, Subcontracts, Stores & Inventory, Plant & Equipment, Site/Quality/HSE,
Finance & Accounting (bank icon, as on the home screen), People & HR, Productivity,
Reports, Studio and Settings & Administration. Menu entry rows, links, the native
offline state and document search are unchanged. Arabic RTL places the tiles on the
right.

![Local English menu search](local-menu-search-en.png)

## Deployed source

- Feature commit `8d65d92`: `addons/jakh_core/static/src/{home.js,home.scss,navigation.js}`.
- Release commit `e3eb49c`: jakh_core `20.0.2.30.1` (manifest),
  `deploy/release/update_public_search_icons.py`, `deploy/release/run_public_search_icons.sh`
  and `tests/test_public_search_icons.py`.

## Release design (as run)

R32 accepted only the exact live R31: app `jakh-demo-r31-live`, receipt directory
`public-r31-live-ac172f816a9a`, source `e3c4cbba0c82590fe5ca55d1d5be676aa75cc938`. The
R31 journal tail lacked the full image ID, so the VM adopted the running image only
with the prefix `sha256:6f5921dc204c` verified by the owner-run R31 cleanup; the
inherited exact check then required container, committed state and passed receipt
to agree. It overlaid four runtime files and reused the R31 controller unchanged
(idempotent demo replay, isolated fresh-customer probe, preservation, PDFs, timing,
backup/reset restores, rollback), adding a compiled LTR/RTL bundle check for the
icon script and styles.

## Verification before rollout

See [verification.json](verification.json) for the local evidence recorded for
`e3eb49c` (portable/frontend suites, synthetic upgrade and bundle check, local
browser checks).
