# Release tooling for new upstream apps (r4) and the r3/r4 checklist

Prepared 22 October 2026. Nothing here has run on production. r2 is still the
live release and every value in `release.py` and `promoted_launcher.py` is
still r2's. The tests compare the two identity blocks.

## What the tooling can do now

| Piece | New ability |
|---|---|
| `build_overlay.py` | `vendor_new` in `expected-delta.json` lists upstream addons the lean runtime left out. Each must be absent from `/opt/jakh-runtime/vendor/jakh_erp/addons/`. Its files come from the shipped upstream tree (`--upstream`). They are selected with the lean-runtime rules (no caches, Arabic/English catalogs only), must match the reviewed `vendor_tree` digest, get the same `transform_python` rewrite and are written under `overlay/vendor/jakh_erp/addons/<name>/`. The runtime manifest gets their entries. Every live vendor file must match the parent runtime manifest, otherwise the build stops with a `changed`/`missing`/`unlisted` report. It also stops on missing dependencies and on upstream `auto_install` glue that the new apps would trigger but that is not added. A new JAKH addon (e.g. `jakh_resources`) ships when the delta lists its files. Once live, it is always compared. |
| `fetch_upstream.py` | `digests`: run locally to print the `vendor_tree` entries and the checks. `fetch`: run in Cloud Shell to download the pinned archive, verify its size and SHA-256 against `vendor.lock.json`, extract only the needed addon folders (plus every addon manifest, for the glue check), compare them with `vendor_tree`, pack them with the checkout and print the `gcloud compute ssh … < ship.tar.gz` command. |
| `release.py` | One identity block. `NEW_MODULES` are installed with `-i` (and `--without-demo=True`) in the same run as `-u MODULES`, in both rehearsal and cut-over. The `new_modules_installed` check confirms they are installed. The installed modules become guard-required modules. When modules are installed, tables the install creates do not block the count review, and nor does an existing table listed in the reviewed `INSTALL_MAY_CHANGE`. The website step runs only when `WEBSITE_FILES` is non-empty. The optional `demo` stage is described below. |
| `promoted_launcher.py` | One identity block. Parents are a `PARENTS` list (release, receipt folder, manifest SHA-256), checked in order. `ADDED_REQUIRED_MODULES` extends the required module set (e.g. `jakh_resources`). |

### The `demo` stage (optional, after cut-over)

Set `DEMO_SEED = 'seed_sales_demo'` to enable it. The rehearsal then also runs
the seed on the restored copy with `commit=False`, so it is rolled back. The
result is recorded as `demo_seed_rehearsed`, which blocks if it fails.
`sudo python3 deploy/release/release.py demo` then does the following:

1. Requires the cut-over receipt and a clean checkout.
2. Stops the new ERP, takes a matched backup to `demo-backup-<UTC time>/` and
   starts the ERP again.
3. Runs `run(env, commit=True)` inside the new ERP (`jakh_erp shell`). The
   checkout's `scripts/*.py` arrive on stdin and are written read-only to a
   private folder in the container's `/tmp`, which is removed afterwards.
4. Prints only the seed's JSON result. The shell log goes to `demo.log` (0600).
   The receipt records the commit and a SHA-256 for each script.

The stage runs once only. To undo the seed, restore that backup by hand as a
reviewed procedure. The seed needs `l10n_ae` installed and `freezegun` present
in the image; the rehearsal run shows whether both hold.

## r4 step by step

1. **Locally**, prepare `expected-delta.json` for r4. The module list is in
   `deploy/r4-new-modules.json` (26 upstream addons plus `jakh_resources`).
   ```bash
   .venv/bin/python -B deploy/release/fetch_upstream.py digests --source work/upstream-source/odoo-20.0.post20261012
   ```
   Paste its `vendor_tree` into the delta. At the time of writing it reports
   1347 files (10.8 MB). It also reports two country-only glue modules,
   `l10n_fr_hr_holidays` and `l10n_in_hr_holidays`. They install only for
   French or Indian companies, so list them in `vendor_auto_install_skipped`.
   Its checks treat `deploy/runtime-modules.json` as the live runtime. The build
   stage repeats them against the real runtime.
   ```json
   {"release": "jakh-maintenance-2026MMDD-r4", "source_commit": "<reviewed>", "basis": "Live r3 runtime …",
    "changed": [], "new": ["addons/jakh_resources/__manifest__.py", "…"], "removed": [],
    "vendor_new": ["account_fleet", "…"], "vendor_tree": {"account_fleet": {"files": 22, "sha256": "…"}},
    "vendor_auto_install_skipped": ["l10n_fr_hr_holidays", "l10n_in_hr_holidays"]}
   ```
2. **Commit and push** the bumped identity blocks and the delta (see the
   checklist), with the tests green.
3. **In Cloud Shell**, clone the reviewed commit without credentials in the
   remote URL, then run:
   ```bash
   python3 JAKHERP/deploy/release/fetch_upstream.py fetch --checkout JAKHERP --work ~/jakh-r4-upstream
   ```
   Then paste the `gcloud compute ssh …` line it prints. The owner enters the
   SSH passphrase. That line creates a new `~/.jakh-releases/<RELEASE_FOLDER>/`
   holding `source/` (the checkout with `.git`) and `upstream/` (the addons and
   `upstream-receipt.json`). Re-observe the VM identities first.
4. **On the VM**, run `sudo python3 ~/.jakh-releases/<folder>/source/deploy/release/release.py`
   with each stage in turn: `facts`, `build`, `backup`, `rehearse`
   (`accept-rehearsal` only for reviewed known limitations), `cutover`, then
   optionally `demo`. `build` refuses unless `upstream-receipt.json` names the
   pinned archive and the reviewed `vendor_tree`. Inside the build container,
   the builder recomputes every digest.

## Checklist: what changes per release

**r3 (parent: live r2; dashboards, guarantees, site diary, demo seed; no new upstream apps)**

- `release.py` identity block:
  - `RELEASE`, `RELEASE_FOLDER` and `RELEASE_DIR` (e.g. `/opt/jakh-maintenance-r3-release`).
  - `PARENT_IMAGE` becomes r2's `sha256:4d43d9ba…0154` and `PARENT_TAG` becomes `jakh-erp:live-parent-r2`.
  - `PARENT_FOLDER` becomes `maintenance-20261021-r2` and `LIVE_APP` becomes `jakh-maintenance-r2-live`.
  - Set new values for `NEW_APP`, `CANDIDATE_TAG` and `REHEARSAL`.
  - `MODULES` lists the changed addons; `MODULE_VERSIONS` takes the new manifest versions.
  - Set `WEBSITE_FILES = ()` unless website server files change.
  - Set `DEMO_SEED = 'seed_sales_demo'` if r3 seeds.
  - `NEW_MODULES` stays `()`. The seed refuses to run without `l10n_ae` installed, and the rehearsal's demo dry run shows whether it is.
- `promoted_launcher.py` identity block:
  - `EXPECTED_RELEASE`, `RELEASE_DIR` and `EXPECTED_FILE_COUNT` (= changed + new).
  - `EXPECTED_PARENT_IMAGE` (r2 image) and `EXPECTED_PARENT_RUNTIME` (r2 runtime manifest `8a15d666…3ca0`).
  - Append `('jakh-maintenance-20261021-r2', '/opt/jakh-maintenance-r2-release', 'c0df58ae…2eac')` to `PARENTS`.
  - `EXPECTED_MODULE_VERSIONS` equal to `release.MODULE_VERSIONS`.
- `expected-delta.json`: the r3 delta against the live r2 runtime.
- Update `tests/test_release_launcher.py` FACTS (`release`) to the new release.
- Take the r2 values from `deploy/CURRENT-RELEASE.md`. They are recorded, not
  re-observed, so confirm them in the `facts` stage.

**r4 (parent: live r3; new apps)**: everything listed for r3, with r3's values, plus:

- `release.py`:
  - `NEW_MODULES` = the requested apps (`hr`, `hr_holidays`, `hr_attendance`, `hr_timesheet`, `maintenance`, `fleet`, `purchase_requisition`) plus `jakh_resources`. Dependencies and glue come along through `-i`. Listing all of `vendor_new` also works, and makes the guard require each one.
  - Add `jakh_resources` to `MODULE_VERSIONS`.
  - After the first rehearsal, review its count report. Add only reviewed existing tables (e.g. `resource_resource` for the employee records the install creates) to `INSTALL_MAY_CHANGE`, then rerun.
- `promoted_launcher.py`:
  - `ADDED_REQUIRED_MODULES` = `release.NEW_MODULES`. It is cumulative, so later releases keep it.
  - `EXPECTED_FILE_COUNT` = changed + new + the sum of the `vendor_tree` file counts.
  - Append r3 to `PARENTS`.
- `expected-delta.json`: `vendor_new`, `vendor_tree` and `vendor_auto_install_skipped` as above.

**r4 as released (22 October 2026; parent: live r3, which already combined the
planned r3 and r4).** No new apps. It upgrades `jakh_core`, `jakh_operations`,
`jakh_branding` and `jakh_resources` and reloads the demonstration data on the
UAE calendar. The owner chose that on 22 October 2026. Posted records cannot be
redated, so the database goes back to r3's pre-seed backup first.

- `release.py`: r3's values as parent, `NEW_MODULES = ()`, `INSTALL_FROM_RUNTIME = ()`.
  `INSTALL_MAY_CHANGE = ('jakh_access_preset_group_rel',)` covers the self-service
  groups the `jakh_resources` upgrade adds to the designations.
  `RESTORE_PARENT_DEMO_BACKUP = True`.
- `promoted_launcher.py`: r3 appended to `PARENTS`. `EXPECTED_PARENT_RUNTIME`
  is r3's runtime manifest (`ccddc957…6e2b`). `ADDED_REQUIRED_MODULES` stays
  unchanged (cumulative).
- Stage order on the VM: `facts`, `build`, `restore-demo-base`, `backup`,
  `rehearse`, `cutover`, `demo`. `restore-demo-base` does the following:
  - Checks the parent's `demo.receipt.json` and `demo-backup.receipt.json`
    name the same backup, and that its files still have their recorded SHA-256.
  - Stops the ERP and takes a safety backup of everything to `pre-restore-backup/`.
  - Drops the database and restores the pre-seed backup (filestore too).
  - Checks the business table counts against that backup's receipt, then
    starts the ERP again.
  - If it stops part-way, `restore-demo-base-undo` puts the safety backup back.
    The undo is allowed only before `backup`.

**r5 (prepared 22 October 2026; parent: live r4).** Upgrades `jakh_core`,
`jakh_estimate`, `jakh_operations`, `jakh_assurance`, `jakh_workflow`,
`jakh_migration`, `jakh_branding` and `jakh_resources`, installs the new
`jakh_portal`, starts the sandboxed PDF service and reloads the demonstration
data with the r5 records.

- `release.py`: r4's values as parent, `NEW_MODULES = ('jakh_portal',)`,
  `INSTALL_MAY_CHANGE = ('portal_entry',)` (the portal's two home entries),
  `RESTORE_PARENT_DEMO_BACKUP = True` (r4's pre-seed backup), and the PDF
  service values: `PDF_APP`, `PDF_NET`/`PDF_SUBNET` (`<private-subnet>`),
  `REHEARSAL_PDF_SUBNET` (`<private-subnet>`) and `PDF_SECCOMP_SHA256`.
  `KNOWN_LIMITATIONS` is empty: the PDF checks block.
- `promoted_launcher.py`: r4 appended to `PARENTS`, r4's runtime manifest as
  `EXPECTED_PARENT_RUNTIME`, `jakh_portal` added to `ADDED_REQUIRED_MODULES`.
- `expected-delta.json` (23 October 2026): source commit `0ac6060`, which adds the
  review fixes (portal input/photo hardening, translated helper errors). Against
  r4's addons (`dcd48e3`): 58 changed and 36 new files, nothing removed, so
  `EXPECTED_FILE_COUNT = 94`. `build` re-checks this against the real r4 runtime.
- PDF service (`deploy/pdf/README.md`):
  - `facts` reports the host's user-namespace settings and the Docker subnets
    in use.
  - `rehearse` creates the internal network `<rehearsal>-pdf-net`, starts
    `<rehearsal>-pdf` from the candidate image and checks its health, that a
    request without the token is refused, and a governed PDF through it.
  - `cutover` creates `jakh-pdf-net` (refused before the ERP stops if the subnet
    is taken), starts `jakh-pdf-r5`, then the new ERP with
    `JAKH_PDF_SERVICE_URL` and the token mounted read-only.
  - `rollback` removes the PDF container.
  - The token is `pdf-token` in the release folder: 48 random characters,
    UID101, mode 0400. It is never printed.
- Stage order on the VM: `facts`, `build`, `restore-demo-base`, `backup`,
  `pdf-apparmor`, `rehearse`, `cutover`, `demo`.
- `pdf-apparmor` (added 23 October 2026): the VM is Ubuntu 24.04 with
  `apparmor_restrict_unprivileged_userns=1`, so the PDF container runs under the
  reviewed `jakh-pdf` AppArmor profile (`deploy/pdf/README.md`); the host-wide
  restriction stays on.
- First attempt (22 October 2026, from `f2c5282`): `build`, `restore-demo-base`
  and `backup` completed; `rehearse` stopped creating its network because the
  finished r4 rehearsal's networks still held `<private-subnet>` and `<private-subnet>`.
  Nothing live changed after the backup. The owner chose to remove those two
  networks, set that build aside in the release folder (`superseded-f2c5282/`)
  and rebuild from the commit that adds the review fixes and the profile.

**r6 (prepared 23 October 2026; parent: live r5).** Upgrades `jakh_core` and
`jakh_operations` (dashboard speed), runs the ERP with workers and hardens the
gateway. No new modules, no demo stages.

- `release.py`: r5's values as parent (`jakh-maintenance-r5-live`, image
  `3ca0d651…2532`, folder `maintenance-20261022-r5`); `RESTORE_PARENT_DEMO_BACKUP
  = False`, `DEMO_SEED = None`; `WORKERS = 3`; `ENTRY_SCRIPT`/`ENTRY_SHA256` (the
  runtime start script `build` must find in the image); `GATEWAY_PARENT_SHA256`
  (live `nginx.conf`) and `GATEWAY_SHA256` (this repo's); `PDF_APP = 'jakh-pdf-r6'`
  and `PARENT_PDF_APP = 'jakh-pdf-r5'`.
- `promoted_launcher.py`: r5 appended to `PARENTS`, r5's runtime manifest as
  `EXPECTED_PARENT_RUNTIME`, `EXPECTED_FILE_COUNT = 6`; new `--workers`
  (0, 2, 3 or 4) which adds `--gevent-port 8072` and the time/memory limits and
  starts through `vendor/jakh-erp` after checking its exact text.
- `expected-delta.json`: 6 changed files from `0ac6060` (r5's addons) to `8fed592`.
- Stage order on the VM: `facts`, `build`, `backup`, `gateway`, `rehearse`,
  `cutover`. `gateway` can run any time before the cut-over (r5 keeps working
  through the 8069 backup); the cut-over refuses without it.
- Restart safety (after the 22 October incident): `restart_check` runs the live
  container's own launcher in `check` mode (same image, binds, data volume
  read-only, hosts pin) before `backup`, `cutover`, `restore-demo-base` and `demo`
  stop an ERP, and after the demo seed; the launcher's `owner_membership_ok`
  allows extra companies while keeping the retained one.
- Shipping: in Cloud Shell, from a clean clone of the reviewed commit,
  `python3 JAKHERP/deploy/release/fetch_upstream.py fetch --checkout JAKHERP --work ~/jakh-r6-ship`
  packs the source alone (no upstream apps) and prints the `gcloud compute ssh … <`
  command that creates the new release folder.

**From r7: customer records (23 October 2026, `deploy/CUSTOMER-SETUP-PLAN.md`).**
Every `release.py` command names the customer system: `sudo python3
deploy/release/release.py --tenant demo <stage>` (jakh.net is `demo`). The tool
loads `deploy/tenants/<name>.json`, checks every record (formats, ranges, no
collisions on a host) and refuses a release whose identity block (`TENANT`) is for
another system. Hostname, database, containers, volumes, networks, the serving
configuration folder, PDF and rehearsal ranges and the owner login come from the
record; the build writes the owner login into the launcher facts
(`owner_login`), which the launcher's owner check now uses instead of `admin`.
Per-tenant release identities (parent image, folders) still live in the identity
block; step 2 of the plan moves them to receipts.

**r7 (prepared 23 October 2026; parent: live r6).** Demo accounts for leads, Excel
export for every user, JAKH CRM's `/jakh/usage` and a retried PDF render; no version
changes, no new modules, no upstream apps, the live data kept as it is.

- `release.py`: r6's values as parent (image `sha256:90d92f9e…1b9f87`, folder
  `maintenance-20261023-r6`, `jakh-maintenance-r6-live`, `jakh-pdf-r6`).
  `MODULES = ('jakh_core', 'jakh_branding', 'jakh_designer', 'jakh_migration',
  'jakh_operations')`. `jakh_designer` now has its guarded version (`20.0.1.0.0`) in
  `MODULE_VERSIONS`, as the plan check requires for every upgraded JAKH addon.
- New since r6: `GATEWAY_CHANGES = False`. tenant.py and crm_release.py manage the
  gateway now (`gateway_config.py`); the `gateway` stage refuses, and the cut-over
  instead requires the live gateway file to be this checkout's `gateway/nginx.conf`.
- New since r6: jakh.net serves the website only, so `main()` checks the ERP at
  `demo.jakh.net` (`WEBSITE_ONLY`, equal to `gateway_config.WEBSITE_ONLY_TARGET`) and
  the website at jakh.net (`WEBSITE_HOST`).
- `promoted_launcher.py`: r6 appended to `PARENTS` (source manifest
  `d3abb6cb…e569`), `EXPECTED_PARENT_RUNTIME` = r6's runtime manifest
  (`e93aba9e…b6c2`), `EXPECTED_FILE_COUNT = 44` (28 changed + 16 new).
- `expected-delta.json`: every addon file changed since r6's addons (`8fed592`).

**r8 (prepared 24 October 2026; parent: live r7).** AI connections (MCP), read-only: the
new addon `jakh_mcp` (docs/MCP.md) and `jakh_branding`'s demo reset keeping AI connections;
no version changes of existing addons, no upstream apps, the live data kept as it is.

- `release.py`: r7's values as parent (image `sha256:898397928bd4…aef63` from r7's build
  receipt, folder `maintenance-20261023-r7`, `jakh-maintenance-r7-live`, `jakh-pdf-r7`).
  `MODULES = ('jakh_branding',)`, `NEW_MODULES = ('jakh_mcp',)` (the first new JAKH addon
  since `jakh_portal`), `jakh_mcp` guarded at `20.0.1.0.0`. `GATEWAY_CHANGES` stays `False`:
  the checkout's `gateway/nginx.conf` is the live `826012a2…`.
- `promoted_launcher.py`: r7 appended to `PARENTS` (source manifest `c28c1062…7072`),
  `EXPECTED_PARENT_RUNTIME` = r7's runtime manifest (`211f0972…ef3e`),
  `EXPECTED_FILE_COUNT = 21` (1 changed + 20 new), `jakh_mcp` in `ADDED_REQUIRED_MODULES`.
- `expected-delta.json`: every addon file changed since r7's addons (`368b98e`, the same as
  `6cdf7af`); `source_commit` is the merge `f28ac6a`.
- `runtime-modules.json` lists `jakh_mcp`.
- After the cut-over on the demo, retake the golden copy (`demo_reset.py golden`): r8's guard
  requires `jakh_mcp`, which the r7-era golden copy does not have.

**r9 (prepared 25 October 2026; parent: live r8).** Excel templates and imports for
data-entry screens, first slice (`docs/EXCEL.md`); no version changes, no new modules, no
upstream apps, the live data kept as it is.

- `release.py`: r8's values as parent (image `sha256:287af14d…1e57` from r8's build receipt,
  folder `maintenance-20261024-r8`, `jakh-maintenance-r8-live`, `jakh-pdf-r8`).
  `MODULES = ('jakh_core', 'jakh_estimate', 'jakh_operations')`, `NEW_MODULES = ()`.
  `GATEWAY_CHANGES` stays `False` (the checkout's `gateway/nginx.conf` is still the live
  `826012a2…`).
- `promoted_launcher.py`: r8 appended to `PARENTS` (source manifest `7249f394…6413`),
  `EXPECTED_PARENT_RUNTIME` = r8's runtime manifest (`e021047d…16e9`),
  `EXPECTED_FILE_COUNT = 20` (11 changed + 9 new).
- `expected-delta.json`: every addon file changed since r8's addons (`47953e9`, the same as
  `f28ac6a`); `source_commit` is `4d9b31e`.
- Retake the demo's golden copy after the cut-over. The guard would not notice an older copy
  (no version changes), but restoring it would remove r9's new table and screens every night.
- Rule for later releases: any release that upgrades modules on the demo retakes the golden
  copy right after the cut-over.
- First attempt (25 October): the rehearsal passed every check but stopped on the new, empty
  `jakh_excel_transfer` table, because the review excused new tables only for new modules.
  `535c8b7` excuses a table an upgrade creates while it stays empty; the recorded rehearsal
  is then accepted with `accept-rehearsal` from that commit's tools. Live the same evening
  from `535c8b7` (record in `deploy/CURRENT-RELEASE.md`).
- `accept-rehearsal` copied the failed receipt's `"disposable_stack_removed": false`;
  `b11b84e` checks after the clean-up whether any rehearsal object is left.

**r10 (prepared 26 October 2026; parent: live r9).** The AI connection address explains itself in
a browser (`jakh_mcp`, `docs/MCP.md`); code and Arabic catalog only, no version changes, no new
modules, no upstream apps, the live data kept as it is.

- `release.py`: r9's values as parent (image `sha256:11a5b804…a31ea` from r9's build receipt,
  folder `maintenance-20261025-r9`, `jakh-maintenance-r9-live`, `jakh-pdf-r9`).
  `MODULES = ('jakh_mcp',)` (upgraded so the release compiles and checks it; nothing in the
  database depends on it), `NEW_MODULES = ()`. `GATEWAY_CHANGES` stays `False`.
- `promoted_launcher.py`: r9 appended to `PARENTS` (source manifest `7d891074…5f20`),
  `EXPECTED_PARENT_RUNTIME` = r9's runtime manifest (`1a5fb6a4…5e48`),
  `EXPECTED_FILE_COUNT = 3` (3 changed). r9's build ran from `0e4252c` in its first attempt;
  its addons are `4d9b31e`'s.
- `expected-delta.json`: the 3 `jakh_mcp` files changed since r9's addons; `source_commit` is
  `17b9f4c`.
- Retake the demo's golden copy after the cut-over: since `298fbce` the nightly reset refuses a
  golden copy taken from another image (and emails), and every release builds a new one.
- Live 25 October, 22:54 UTC, on the second cut-over: the first passed and was then rolled back
  by running the rollback line as a step. Before cutting over again, remove the stopped new
  container and move `final-backup` aside; since `776d9af` the cut-over refuses an existing
  `final-backup` before it stops anything. Owner steps: keep the rollback line out of the
  numbered steps' code blocks.

**r11 (prepared 26 October 2026; parent: live r10).** AI apps prepare drafts through the Excel
import when the person allows it, and Designer drafts for Settings administrators (`jakh_mcp`,
step 4's two slices, `docs/MCP.md`); a new column
on `jakh_mcp_grant` (`access`, existing rows `read`), no version changes, no new modules, no
upstream apps, the live data kept as it is.

- `release.py`: r10's values as parent (image `sha256:b39bad8f…db70` from r10's build receipt,
  folder `maintenance-20261026-r10`, `jakh-maintenance-r10-live`, `jakh-pdf-r10`).
  `MODULES = ('jakh_mcp',)`, `NEW_MODULES = ()`. `GATEWAY_CHANGES` stays `False`.
- `promoted_launcher.py`: r10 appended to `PARENTS` (source manifest `ba9e512c…1d77`),
  `EXPECTED_PARENT_RUNTIME` = r10's runtime manifest (`b37d27d9…bef3`),
  `EXPECTED_FILE_COUNT = 13` (12 changed + 1 new).
- `expected-delta.json`: the 13 `jakh_mcp` files since r10's addons (`29ca986`, the same as
  `17b9f4c`); `source_commit` was `f97d839` (Excel drafts), then `e3d3242` (Designer drafts
  too, the same 13 files) before anything ran on the VM. Live 26 October, 08:54 UTC, from
  `cd9fd63`; no stage stopped.
- Retake the demo's golden copy after the cut-over (a new image, and the new column).
- Owner steps: every VM line starts with a hostname check, so a line pasted into Cloud Shell
  stops before doing anything; the rollback stays out of the code blocks.

**r12 (live 26 October 2026; parent: live r11).** Studio slices 1 and 2 in the Form Designer
(`jakh_designer`, `ROADMAP.md` step 5): dropdown, link and amount fields, and conditional show
and require; AI Designer drafts get the same rules (`jakh_mcp`). No new tables or columns
(published designs keep their fields and views), no version changes, no new modules, no
upstream apps, the live data kept as it is.

- `release.py`: r11's values as parent (image `sha256:ba7aa9e6…936fc` from r11's build receipt,
  folder `maintenance-20261026-r11`, `jakh-maintenance-r11-live`, `jakh-pdf-r11`).
  `MODULES = ('jakh_designer', 'jakh_mcp')`, `NEW_MODULES = ()`. `GATEWAY_CHANGES` stays `False`.
- `promoted_launcher.py`: r11 appended to `PARENTS` (source manifest `8ef04e88…8dce4`),
  `EXPECTED_PARENT_RUNTIME` = r11's runtime manifest (`e738bcb0…c4ba`),
  `EXPECTED_FILE_COUNT = 8` (8 changed, none new).
- `expected-delta.json`: the 8 files (7 `jakh_designer`, 1 `jakh_mcp`) since r11's addons
  (`cd9fd63`, the same as `e3d3242`); `source_commit` is `34ef76e`. Live 26 October, 10:35 UTC,
  from `66ff89c`; no stage stopped.
- Retake the demo's golden copy after the cut-over (a new image).
- Owner steps: every VM line starts with a hostname check; the rollback stays out of the code
  blocks.

**r13 (live 26 October 2026; parent: live r12).** Studio slice 3: Screen Builder makes custom
screens, each a new record type with its own list, form and menu (`jakh_designer`,
`ROADMAP.md` step 5); AI Designer drafts list a screen's form (`jakh_mcp`). Two new tables
(`jakh_designer_screen` and its history); custom record types appear only when an
administrator publishes a screen. No version changes, no new modules, no upstream apps, the
live data kept as it is.

- `release.py`: r12's values as parent (image `sha256:5162a00f…ab0e` from r12's build receipt,
  folder `maintenance-20261026-r12`, `jakh-maintenance-r12-live`, `jakh-pdf-r12`).
  `MODULES = ('jakh_designer', 'jakh_mcp')`, `NEW_MODULES = ()`. `GATEWAY_CHANGES` stays `False`.
  `jakh_core` ships `excel_registry.py` (two entries its tests read) and is not upgraded.
- `promoted_launcher.py`: r12 appended to `PARENTS` (source manifest `9b33ce53…1c55`),
  `EXPECTED_PARENT_RUNTIME` = r12's runtime manifest (`374cf626…f616`),
  `EXPECTED_FILE_COUNT = 18` (14 changed, 4 new).
- `expected-delta.json`: the 18 files since r12's addons (`66ff89c`, the same as `34ef76e`);
  `source_commit` is `23c9cc3`. Live 26 October, 11:59 UTC, from `2180c94`; no stage stopped.
- Retake the demo's golden copy after the cut-over (a new image).
- Owner steps: every VM line starts with a hostname check; the rollback stays out of the code
  blocks.

**r14 (live 30 October 2026; parent: live r13).** The designation access review, plant
slices 1 to 4 (`docs/PLANT.md`) and Studio slice 4 (custom screens in reports and automations).
`jakh_core` 20.0.2.2.0 (the Financial Controller retired into the CFO, the CFO's lock-dates
screen, the plant group, workspaces), `jakh_operations` (review access, menus),
`jakh_resources` 20.0.1.3.0 (three plant designations; equipment behind bookings, hour meters,
spare parts, fixed assets; six new tables, empty until used), `jakh_designer` 20.0.1.1.0 and
`jakh_mcp`; `jakh_branding` only a test. No new modules, no upstream apps, the live data kept.

- `release.py`: r13's values as parent (image `sha256:f5043a67…1356` from r13's build receipt,
  folder `maintenance-20261026-r13`, `jakh-maintenance-r13-live`, `jakh-pdf-r13`).
  `MODULES = ('jakh_core', 'jakh_operations', 'jakh_resources', 'jakh_branding', 'jakh_designer',
  'jakh_mcp')`, `NEW_MODULES = ()`. `GATEWAY_CHANGES` stays `False`.
  `INSTALL_MAY_CHANGE = ('jakh_access_preset', 'jakh_access_preset_group_rel', 'jakh_audit_event')`:
  the local rehearsal on r13 with its demo seed changed exactly these (27 to 29 designations,
  85 to 92 group links, one audit event for the moved Financial Controller).
- `promoted_launcher.py`: r13 appended to `PARENTS` (source manifest `ddcaff38…138d`),
  `EXPECTED_PARENT_RUNTIME` = r13's runtime manifest (`13d4fe4f…241a`),
  `EXPECTED_FILE_COUNT = 59` (45 changed, 14 new).
- `expected-delta.json`: the 59 files since r13's addons (`2180c94`, the same as `23c9cc3`);
  `source_commit` is `2af6c4a`. Live 30 October, 14:58 UTC, from `f671a4e`; no stage stopped.
- After the cut-over, before the golden copy: `tenant.py --tenant demo demo-access-key` (with a
  new key piped to JAKH CRM too) prepares View as users for the three new designations and the
  Plant & Equipment Manager's new version; the golden step refuses until every designation has
  one. Then retake the golden copy (a new image).
- Owner steps: every VM line starts with a hostname check; the rollback stays out of the code
  blocks.

**r15 (prepared 31 October 2026; parent: live r14).** The product review's phases A to G
(`docs/PRODUCT-REVIEW.md`, "Delivered"): navigation and search, the approval engine, budget lines
by cost type and cost control, change control, the tender journey and reports, stores and cost
distribution, P6 / MS Project / CANDY imports and Excel slices. `jakh_core` 20.0.2.3.0,
`jakh_estimate` 20.0.2.2.0, `jakh_operations` 20.0.6.0.0, `jakh_workflow` 20.0.2.2.0,
`jakh_resources` 20.0.1.4.0, `jakh_branding` 20.0.1.12.0; `jakh_designer`, `jakh_assurance` and
`jakh_portal` change without a version change. No new modules, no upstream apps, the live data
kept.

- `release.py`: r14's values as parent (image `sha256:c27f8cbb…1452` from r14's build receipt,
  folder `maintenance-20261030-r14`, `jakh-maintenance-r14-live`, `jakh-pdf-r14`).
  `MODULES = ('jakh_core', 'jakh_estimate', 'jakh_operations', 'jakh_assurance', 'jakh_workflow',
  'jakh_branding', 'jakh_designer', 'jakh_resources', 'jakh_portal')`; `jakh_mcp` and
  `jakh_migration` have no changes and are not upgraded. `NEW_MODULES = ()`. `GATEWAY_CHANGES`
  stays `False`. `INSTALL_MAY_CHANGE = ('jakh_wbs_budget_line',)`: `jakh_operations`'
  20.0.6.0.0 migration gives each budgeted WBS line one budget line, and `jakh_workflow`'s
  20.0.2.2.0 migration replaces it with the approved estimate's build-up by cost type where that
  still adds up to the WBS budget. `jakh_branding`'s 20.0.1.12.0 migration turns Odoo's onboarding
  tours off for existing users (an update, no new rows).
- `promoted_launcher.py`: r14 appended to `PARENTS` (source manifest `06a60a55…ce60`),
  `EXPECTED_PARENT_RUNTIME` = r14's runtime manifest (`5b0a8eed…cd0f`),
  `EXPECTED_FILE_COUNT = 147` (88 changed, 59 new).
- `expected-delta.json`: the 147 files since r14's addons (`2af6c4a`); `source_commit` is
  `5ce5971`.
- Rehearsed locally along the live demo's lineage: a new database with r13's addons and demo
  seed, upgraded to r14 as its cut-over did, then `-u` `MODULES` from `5ce5971`. The first
  attempt stopped on a data-file load-order error that older test databases hid (fixed in
  `427a8cc`; `tests/test_data_load_order.py` now catches it). Then: exit 0, no ERROR lines, no
  warning r14's upgrade did not have; 823 to 851 tables; 27 new business tables empty and
  `jakh_wbs_budget_line` none to 68 (17 WBS lines by 4 cost types, each adding up to its budget);
  every cost fact typed; versions as guarded. A fresh install passes 480 native tests.
- The cut-over prints many new, empty tables: show every check (not `head -40`), and look at the
  signed-in backend (home, an area, search, View as, Arabic) before retaking the golden copy.
- Designations are unchanged, so View as users stay prepared; retake the golden copy after the
  cut-over (a new image, the budget lines).
- `demo_reset.py` compiles both languages' bundles before the golden copy and after each nightly
  restore (`warm_assets`). The golden copy had none of the right-to-left bundles, so the first
  Arabic visitor of every day waited for rtlcss (10.4 s for the sign-in page's styles, measured
  31 October). The golden and reset receipts show `"assets": {"bundles": …, "errors": []}`.
- Owner steps: every VM line starts with a hostname check; the rollback stays out of the code
  blocks.

## Points to know

- The lean runtime keeps an inert `bootstrap_addons/<name>` descriptor for every
  omitted upstream addon. They are used only for fresh-database init, never for
  serving or `-i`/`-u`, and the overlay leaves them unchanged.
- The runtime manifest's `includedModules`/`omittedModules` inventory is not
  rewritten either. The new addons are recorded in the overlay's file list and
  in `vendor_new`/`upstream` in `source-review-manifest.json`.
- Installing into an existing database loads no upstream demo records: Odoo
  20's default, and `--without-demo=True` says so explicitly. Demo data comes
  only from the reviewed seed.
- The guard reads `source-review-manifest.json` with a 1 MiB limit. With the r4
  list it is about 190 KB.
- Rollback after an r4 cut-over: the existing `rollback` stage restores the
  pre-cut-over backup and starts the r3 ERP. The r3 image has no new addons, and
  the restored database never had them installed, so the two match. New live
  writes need reconciling.
- `mail` and `mail-rollback` are r2's Brevo stages. Do not rerun them.
