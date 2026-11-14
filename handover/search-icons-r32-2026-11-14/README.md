# R32 menu search icons — prepared 14 November 2026, NOT deployed

Live remains **R31**. R32 is source-tested only; it is not live until its owner-run
receipt arrives and the live search panel is rechecked.

## What changes for users

The Ctrl+K / Search panel (`/` menus and documents) showed the same placeholder
app image beside every JAKH area. Each app row now shows the same Material Symbols
icon the home screen and sidebar already use, in the home screen's soft teal tile:
My Work, Sales & tenders, Projects, Commercial, Contract administration, Procurement,
Subcontracts, Stores & Inventory, Plant & Equipment, Site/Quality/HSE, Finance &
Accounting (bank icon, as on the home screen), People & HR, Productivity, Reports,
Studio and Settings & Administration. Menu entry rows, links, the native offline
state and document search are unchanged. Two apps sharing one label would keep
their native images. Arabic RTL places the tiles on the right.

![Local English menu search](local-menu-search-en.png)

## Source

- Feature commit `8d65d92`: `addons/jakh_core/static/src/{home.js,home.scss,navigation.js}`.
- Release commit **`e3eb49c41696c723445b196ea2a4fc66345f1498`**: jakh_core
  `20.0.2.30.1` (manifest only), `deploy/release/update_public_search_icons.py`,
  `deploy/release/run_public_search_icons.sh` and `tests/test_public_search_icons.py`.
- Historical transport tests read frozen R29–R31 bytes (`tests/fixtures/r29/`) or
  the reviewed R31 commit, never today's source.

## Release design

R32 accepts only the exact live R31: app `jakh-demo-r31-live`, receipt directory
`public-r31-live-ac172f816a9a`, source `e3c4cbba0c82590fe5ca55d1d5be676aa75cc938`,
release `jakh-demo-20261114-r31`. The owner's R31 journal tail did not include the
full image ID. The VM adopts the running image only if it begins with
`sha256:6f5921dc204c` (the prefix the owner-run R31 cleanup verified against the
running container and receipt). The inherited exact check then requires the same
full ID in the container, the committed R31 state and the passed R31 receipt, plus
matching facts, startup guard, volumes, gateway, golden and backup destinations.

It overlays four runtime files and reuses the R31 controller unchanged:

- R30/R31 demo replays must find every example **already present** (no reseeding,
  re-approval, grants or menu changes); read-only replays must create zero rows.
- Isolated fresh-customer initialization/restore inside the network-isolated rehearsal.
- Original business values, custom fields, Studio, audit, menu scope for all internal
  users, bilingual forms, browser bindings, Settings, timesheet WBS and RTL checks.
- Governed PDFs, response-time guard, nightly golden restore rehearsal, daily
  backup/verify, timers, website/OPS/gateway protection, R31 rollback retained.
- New: the real `web.assets_web` bundle is compiled in LTR and RTL and must contain
  the icon styles (`.jakh-command-app`) and script (`withAppIcons`); generated
  attachments are rolled back.

On any failure the controller restores R31 itself (inherited `P.rollback`). The demo
pauses briefly for the matched rehearsal copy and again during cutover. A successful
run deletes its sandbox and preflight copies and keeps the matched rollback pair;
like every release it writes recovery archives under
`release-recovery/public-r32-live-*/`. Under the standing minimal-storage
instruction, superseded rehearsal material is retired later only by a separate
reviewed cleanup.

## Owner rollout (Cloud Shell only)

Run in **Google Cloud Shell** (`jame17291@cloudshell`), not on the VM and not in
the Claude app. If a VM session is open in that tab, `exit` it first. Do not run
while the prepared offsite retirement or any other deployment/backup job is running;
the controller's reset lock also refuses overlap.

```bash
[ "$(hostname)" != instance-20261015-185136 ] && (
  set -euo pipefail
  JAKH_FIX_REF=e3eb49c41696c723445b196ea2a4fc66345f1498
  JAKH_SOURCE="$HOME/jakh-publish-dcwaWA/source"
  git -C "$JAKH_SOURCE" fetch origin work/demo-readiness-2026-11-14
  git -C "$JAKH_SOURCE" show "$JAKH_FIX_REF:deploy/release/run_public_search_icons.sh" | bash -s -- "$JAKH_FIX_REF"
)
```

It prints `Menu search icon update service: jakh-search-icons-<UTC time>` and
streams that unit's journal. The job survives a Cloud Shell disconnect: do not start
it again; inspect that unit's journal and the `public-r32-live-*` receipt instead.
Paste the final journal lines (the JSON ending in `"passed": true` or the stop
report). Then recheck the live search panel in English and Arabic.

## Verification run on 14 November 2026

See [verification.json](verification.json). Not run: the native Odoo business test
suite (no Python, data or schema changes), hosted rehearsal/rollout and live browser
acceptance. Exhaustive business-state acceptance remains incomplete as before.
