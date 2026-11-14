# R33 module icons and top-bar fit — LIVE (owner-run 15 November 2026)

R33 is live from release commit **`efc050280f445bc0a6cac204b7aba50c58413d7f`**:
unit `jakh-module-icons-20261114T204907.service` finished with success (29 min 41 s),
receipt `public-r33-live-5b913aafe806`. Backup/reset restores, timers, PDFs, timing,
preservation and the idempotent demo replay passed; R32 rollback is retained. The
pasted journal tail did not include the full image ID. **Do not rerun R33.**
[Sanitized result and live rechecks](live-result-summary.json).

Read-only live rechecks with the owner signed in: all 13 module icon files are served
byte-identical to the tested ones; the search panel shows 16 distinct single-tile
icons; JAKH activity groups show JAKH icons; the Apps list shows all 13 JAKH modules
with their own icons; at 1199/1055/900/768px there is no sideways page overflow and
no hidden top-bar button. Arabic and phone width were not rechecked live.
The owner then saw the vendor artwork that non-JAKH addons still showed in the Apps
list; [R34](../app-icons-r34-2026-11-15/README.md) replaces it everywhere.

![Live Apps list, JAKH modules](live-apps-jakh-modules.jpg) ![Live activity menu](live-activity-menu.jpg)

## What changes for users

**Module icons.** No JAKH addon shipped a module icon, so Odoo showed its generic
cube beside JAKH records in the activity (clock) menu, inbox notifications and the
Apps list. Each of the 13 addons now has its own icon in the home screen's soft teal
tile, rendered by `scripts/build_module_icons.py` from the native Material Symbols
backend font (the method Odoo's own icon-to-PNG route uses).

![JAKH module icons](module-icons.png) ![Local activity menu](local-activity-menu.png)

| Addon | Glyph | Addon | Glyph |
|---|---|---|---|
| jakh_core | home | jakh_resources | badge |
| jakh_estimate | calculate | jakh_workflow | rocket_launch |
| jakh_operations | contract | jakh_designer | design_services |
| jakh_assurance | checklist | jakh_migration | database |
| jakh_portal | forum | jakh_branding | palette |
| jakh_ai | wand_stars | jakh_mcp | link |
| jakh_meeting | videocam | | |

**Top bar on narrower windows.** Natively the top bar is never narrower than its
buttons (805px with Search, AI review, View as, language and company name). Beside
the 256px sidebar, windows narrower than about 1105px therefore widened the page,
which could scroll sideways under the fixed sidebar and hide the start of screens
such as the Apps filter panel. The bar now keeps within the page (menus still open
in the overlay), the company name truncates with an ellipsis, and Search, AI review
and View as drop their text labels in stages below 1200px and 900px (icons and
tooltips stay).

![Apps at 1055px](local-apps-1055px.jpg)

**Top bar on phones.** A later stylesheet reset the bar's padding, so the Search
button slid under the fixed menu button. The bar now keeps a 60px gap (logical, so
Arabic mirrors it).

![Phone English](local-phone-top-bar-en.png) ![Phone Arabic](local-phone-top-bar-ar.png)

The search panel was also audited: each app row renders exactly one tile and glyph,
with no image, background image or pseudo-element underneath, on desktop and mobile.

## Source

- Module icons: commit `bf5b729` (`addons/*/static/description/icon.png`,
  `scripts/build_module_icons.py`). Regenerate with
  `python -B scripts/build_module_icons.py --source <native source>`; a test requires
  the stored PNGs to match a fresh render.
- Top bar: commit `def5472` (`jakh_core/static/src/home.scss`,
  `jakh_ai/static/src/ai_panel.scss`, `jakh_branding/static/src/{readability,sidebar,view_as}.scss`),
  regression-tested by `tests/test_topbar_layout.py` on the compiled stylesheets.
- Release commit `efc0502…`: jakh_core `20.0.2.30.2`,
  `deploy/release/update_public_module_icons.py`, `deploy/release/run_public_module_icons.sh`,
  `tests/test_public_module_icons.py`. The R32 recipe files were restored to the
  deployed `e3eb49c` bytes and their tests now check that commit.

## Release design

R33 accepts only the exact live R32 recorded in
[the owner-confirmed observation](../server-cleanup-2026-11-14/r32-protected-recovery-observed.json):
app `jakh-demo-r32-live`, image
`sha256:0b2ca326f227397b77c5ba41e4e48858a0c8af5c88619ebebd37190daa5ec6c4`, source
`e3eb49c41696c723445b196ea2a4fc66345f1498`, receipt directory
`public-r32-live-838deb5877cd`, release `jakh-demo-20261114-r32`. The inherited exact
check requires the container, committed state and passed receipt to agree, plus the
recorded facts, startup guard, volumes, gateway, golden and backup destinations.

It overlays 19 runtime files (6 changed, 13 new reviewed icons) and reuses the
deployed R32 recipe unchanged, which is the R31 controller:

- R30/R31 demo replays must find every example **already present** (no reseeding,
  re-approval, grants or menu changes); read-only replays must create zero rows.
- Isolated fresh-customer initialization/restore inside the network-isolated rehearsal.
- Original business values, custom fields, Studio, audit, menu scope for all internal
  users, bilingual forms, browser bindings, Settings, timesheet WBS and RTL checks.
- Governed PDFs, response-time guard, nightly golden restore rehearsal, daily
  backup/verify, timers, website/OPS/gateway protection, R32 rollback retained.
- R32's compiled menu-search check (LTR, RTL, script) still runs.
- New acceptance: every installed JAKH addon resolves to its own icon, the upgraded
  module list carries it, and the compiled bundle has the top-bar fit rules.

On any failure the controller restores R32 itself. The demo pauses briefly for the
matched rehearsal copy and again during cutover. A successful run deletes its
sandbox and preflight copies and keeps the matched rollback pair; like every release
it writes recovery archives under `release-recovery/public-r33-live-*/`. Under the
standing minimal-storage instruction, superseded recovery material is retired later
only by a separate reviewed cleanup.

## Owner rollout as run (Cloud Shell)

Run in **Google Cloud Shell** (`jame17291@cloudshell`), not on the VM and not in the
Claude app. If a VM session is open in that tab, `exit` it first. Do not run it while
the prepared failed-export retirement or any other deployment/backup job is running;
the controller's reset lock also refuses overlapping releases.

```bash
[ "$(hostname)" != instance-20261015-185136 ] && (
  set -euo pipefail
  JAKH_FIX_REF=efc050280f445bc0a6cac204b7aba50c58413d7f
  JAKH_SOURCE="$HOME/jakh-publish-dcwaWA/source"
  git -C "$JAKH_SOURCE" fetch origin work/demo-readiness-2026-11-14
  git -C "$JAKH_SOURCE" show "$JAKH_FIX_REF:deploy/release/run_public_module_icons.sh" | bash -s -- "$JAKH_FIX_REF"
)
```

It prints `Module icon update service: jakh-module-icons-<UTC time>` and streams that
unit's journal. The job survives a Cloud Shell disconnect: do not start it again;
inspect that unit's journal and the `public-r33-live-*` receipt instead. Paste the
final journal lines (the JSON ending in `"passed": true` or the stop report). Then
recheck the activity menu, Apps list and top bar at a narrow window and on a phone,
in English and Arabic.

## Verification before rollout

See [verification.json](verification.json). Not run: the native Odoo business test
suite (no Python, data or schema changes), hosted rehearsal/rollout and live browser
acceptance. Exhaustive business-state acceptance remains incomplete as before.
