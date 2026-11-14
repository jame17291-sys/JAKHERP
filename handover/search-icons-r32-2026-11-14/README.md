# R32 menu search and module icons — prepared 14–15 November 2026, NOT deployed

Live remains **R31**. R32 is source-tested only; it is not live until its owner-run
receipt arrives and the live screens are rechecked.

Use release commit **`bf5b729942782d17a463638bf368b049fae1ce03`**. The earlier
`e3eb49c` candidate is superseded (it lacked the module icons); do not run it.

## What changes for users

**Menu search.** The Ctrl+K / Search panel (`/` menus and documents) showed the same
purple placeholder image beside every JAKH area. Each app row now shows the same
Material Symbols icon the home screen and sidebar already use, in the home screen's
soft teal tile: My Work, Sales & tenders, Projects, Commercial, Contract
administration, Procurement, Subcontracts, Stores & Inventory, Plant & Equipment,
Site/Quality/HSE, Finance & Accounting (bank icon, as on the home screen), People &
HR, Productivity, Reports, Studio and Settings & Administration. Menu entry rows,
links, the native offline state and document search are unchanged. Arabic RTL
places the tiles on the right.

**Module icons.** No JAKH addon shipped a module icon, so Odoo showed its generic
cube beside JAKH records in the activity (clock) menu, inbox notifications and the
Apps list. Each of the 13 addons now has its own icon in the same tile and glyph
style, rendered by `scripts/build_module_icons.py` from the native Material Symbols
backend font (the method Odoo's own icon-to-PNG route uses).

![JAKH module icons](module-icons.png)

| Addon | Glyph | Addon | Glyph |
|---|---|---|---|
| jakh_core | home | jakh_resources | badge |
| jakh_estimate | calculate | jakh_workflow | rocket_launch |
| jakh_operations | contract | jakh_designer | design_services |
| jakh_assurance | checklist | jakh_migration | database |
| jakh_portal | forum | jakh_branding | palette |
| jakh_ai | wand_stars | jakh_mcp | link |
| jakh_meeting | videocam | | |

![Local menu search](local-menu-search-en.png) ![Local activity menu](local-activity-menu.png)

**No old layers.** In the search panel each app row renders exactly one tile and one
glyph: no image, background image or pseudo-element underneath, and the placeholder
URL appears nowhere in the page (desktop and mobile). After the local upgrade no
JAKH screen checked (home, sidebar, mobile menu, search, activity menu, Apps list)
shows the placeholder or the generic cube.

## Source

- Feature commit `8d65d92`: `addons/jakh_core/static/src/{home.js,home.scss,navigation.js}`.
- Release commit `bf5b729…` (on top of `e3eb49c`): jakh_core `20.0.2.30.1` (manifest),
  13 `addons/*/static/description/icon.png`, `scripts/build_module_icons.py`,
  `deploy/release/update_public_search_icons.py`, `deploy/release/run_public_search_icons.sh`
  and `tests/test_public_search_icons.py`.
- Regenerate icons with `python -B scripts/build_module_icons.py --source <native source>`;
  a test requires the stored PNGs to match a fresh render.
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

It overlays 17 runtime files (4 changed, 13 new reviewed icons) and reuses the R31
controller unchanged:

- R30/R31 demo replays must find every example **already present** (no reseeding,
  re-approval, grants or menu changes); read-only replays must create zero rows.
- Isolated fresh-customer initialization/restore inside the network-isolated rehearsal.
- Original business values, custom fields, Studio, audit, menu scope for all internal
  users, bilingual forms, browser bindings, Settings, timesheet WBS and RTL checks.
- Governed PDFs, response-time guard, nightly golden restore rehearsal, daily
  backup/verify, timers, website/OPS/gateway protection, R31 rollback retained.
- New acceptance: the real `web.assets_web` bundle compiled in LTR and RTL must
  contain the icon styles (`.jakh-command-app`) and script (`withAppIcons`), and every
  installed JAKH addon must resolve to its own icon in the refreshed module list.
  Generated bundle attachments are rolled back.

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
  JAKH_FIX_REF=bf5b729942782d17a463638bf368b049fae1ce03
  JAKH_SOURCE="$HOME/jakh-publish-dcwaWA/source"
  git -C "$JAKH_SOURCE" fetch origin work/demo-readiness-2026-11-14
  git -C "$JAKH_SOURCE" show "$JAKH_FIX_REF:deploy/release/run_public_search_icons.sh" | bash -s -- "$JAKH_FIX_REF"
)
```

It prints `Menu search icon update service: jakh-search-icons-<UTC time>` and
streams that unit's journal. The job survives a Cloud Shell disconnect: do not start
it again; inspect that unit's journal and the `public-r32-live-*` receipt instead.
Paste the final journal lines (the JSON ending in `"passed": true` or the stop
report). Then recheck the live search panel, activity menu and Apps list in English
and Arabic.

## Verification run on 14–15 November 2026

See [verification.json](verification.json). Not run: the native Odoo business test
suite (no Python, data or schema changes), hosted rehearsal/rollout and live browser
acceptance. Exhaustive business-state acceptance remains incomplete as before.
