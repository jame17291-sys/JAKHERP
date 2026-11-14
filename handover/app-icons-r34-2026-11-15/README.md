# R34 JAKH icons instead of vendor app artwork — LIVE (owner-run 15 November 2026)

R34 is live from release commit **`1f44955818ba21a70afeee5123b52171a2691c46`**:
unit `jakh-app-icons-20261114T214902.service` deactivated successfully; receipt
`public-r34-live-b2878fd6fc45` reports `passed: true`, image
`sha256:fe01e989a59ce0e047201a9e8f9188a42440c9b2ca9b85a650acfa1dd384579c`, release
`jakh-demo-20261115-r34`, verified nightly and daily backup restores, active timers and
retained R33 rollback. **Do not rerun R34.** [Sanitized receipt and live rechecks](live-result-summary.json).
The owner's Cloud Shell stream froze after the rollback-checkpoint line; read-only status
showed the VM job continuing, and the public site returned at 22:19 UTC serving R34 tiles.

Read-only live rechecks with the owner signed in: the Apps list shows 38 icons, all
JAKH, none vendor or broken; the activity menu shows JAKH tiles for Lead (handshake) and
Sales Order (sell) and JAKH module icons for JAKH records; the live backend bundle carries
the Discuss avatar swap (the owner had no record notifications to view). Arabic and
phone width were not rechecked live.

**R35 (recording settings) was prepared on R33 and must not run as is.** It must be
re-targeted to exact R34 (app `jakh-demo-r34-live`, the image above, source `1f44955…`,
receipt `public-r34-live-b2878fd6fc45`, release `jakh-demo-20261115-r34`) before it is offered.

![Live Apps list](live-apps-list.jpg) ![Live activity menu](live-activity-menu.png)

## What changes for users

After R33 the owner saw Odoo's own colourful app artwork (Sales, Invoicing, CRM,
Inventory, Accounting, Knowledge…) in the Apps list. Those vendor icons were never
JAKH's: R33 only replaced the 13 JAKH addons' icons. R34 shows a JAKH icon for
**every** addon wherever Odoo draws app artwork:

- **Apps list and module pages**: all listed addons (726 locally) show a JAKH tile.
- **Activity (clock) menu**: CRM leads, sales orders, contacts etc. show JAKH tiles.
- **Discuss notifications**: record notifications show the JAKH tile as avatar;
  people and channel avatars are unchanged.
- The Settings sidebar already used JAKH glyphs (`frontend_cleanup.js`); unchanged.

JAKH addons keep their own icons. Every other addon gets one of 53 shared tiles in the
same soft teal style, chosen in `jakh_branding/app_icons.py` by exact addon name, then
the name's first word (`sale_stock` → sell, `l10n_ae` → flag), then a neutral puzzle
piece. Glyphs match the sidebar where the app has one (CRM handshake, Sales sell,
Purchase receipt, Inventory package, Accounting bank…).

![Shared JAKH tiles](app-icon-tiles.png)

![Local Apps list](local-apps-list.jpg)
![Local activity menu](local-activity-menu.png) ![Local Discuss notifications](local-discuss-notifications.png)

## Source

- `addons/jakh_branding/app_icons.py`: the single glyph table (pure Python).
- `scripts/build_module_icons.py`: renders JAKH module icons and the 53 shared tiles
  (`jakh_branding/static/img/app_icons/`) from the native backend font, and generates
  the browser copy `jakh_branding/static/src/app_icons.js`. A portable test requires
  the generated file and stored PNGs to match a fresh run.
- `addons/jakh_branding/models/module_icons.py`: `jakh_icon_url` for the Apps list, the
  module page image, and activity-group icons. `views/module_icon_views.xml` puts
  `jakh_icon_url` in the Apps list. `static/src/module_icons.js` swaps Discuss avatars.
- jakh_branding `20.0.1.19.0`; native tests `addons/jakh_branding/tests/test_module_icons.py`.
- Release: `deploy/release/update_public_app_icons.py`, `run_public_app_icons.sh`,
  `tests/test_public_app_icons.py`, `tests/test_app_icons_frontend.mjs`. R33's tests now
  check its deployed commit.

## Release design

R34 accepts only the exact live R33 (app `jakh-demo-r33-live`, source `efc0502…`,
receipt directory `public-r33-live-5b913aafe806`, release `jakh-demo-20261115-r33`).
The owner-pasted R33 tail did not include the full image ID, so R34 reads it from the
running container only to compare: the inherited exact check then requires the
container label, committed R33 state and passed R33 receipt to name the same image,
source and release, plus the recorded facts, startup guard, volumes, gateway, golden
and backup destinations.

It overlays 60 runtime files (2 changed, 58 new: code, view, scripts and 53 tiles) and
reuses the deployed R33 recipe unchanged (R31 controller, idempotent demo replay,
isolated customer probe, preservation, PDFs, timing, backup/reset restores, R33
rollback; R32/R33 search, module icon and top-bar checks still run). New acceptance:
every listed addon resolves to an existing JAKH icon, the Apps list and module page use
it, activity groups use it, and the compiled bundle carries the Discuss swap. On any
failure the controller restores R33 itself.

## Owner rollout as run (Cloud Shell)

Run in **Google Cloud Shell** (`jame17291@cloudshell`), not on the VM and not in the
Claude app. Do not run it while any other release or the storage cleanup prepared in the
cleanup handover is running. **Another prepared candidate, R35 (recording settings,
`update_public_recording_settings.py`), was also built on R33**: only one of R34/R35 can
run on R33; whichever runs second must first be re-targeted to the new parent.
**Owner decision (15 November 2026): R34 runs first.** R35 is re-targeted to R34
afterwards.

```bash
[ "$(hostname)" != instance-20261015-185136 ] && (
  set -euo pipefail
  JAKH_FIX_REF=1f44955818ba21a70afeee5123b52171a2691c46
  JAKH_SOURCE="$HOME/jakh-publish-dcwaWA/source"
  git -C "$JAKH_SOURCE" fetch origin work/demo-readiness-2026-11-14
  git -C "$JAKH_SOURCE" show "$JAKH_FIX_REF:deploy/release/run_public_app_icons.sh" | bash -s -- "$JAKH_FIX_REF"
)
```

It prints `App icon update service: jakh-app-icons-<UTC time>` and streams that unit's
journal. The job survives a Cloud Shell disconnect: do not start it again; inspect the
unit's journal and the `public-r34-live-*` receipt. Paste the final lines; then recheck
the Apps list, activity menu and Discuss notifications.

## Verification before rollout

See [verification.json](verification.json). Native jakh_branding tests: the 5 new tests
pass; 6 View-as/demo-access tests fail on the reused local database with the same
failures on unchanged code (existing test logins), so they are not R34 regressions; a
new synthetic target was not built. Not run: hosted rehearsal/rollout and live browser
acceptance.
