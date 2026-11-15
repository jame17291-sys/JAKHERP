# R36 read-only Apps page without vendor promotion — prepared 15 November 2026, NOT deployed

Live is **R34**. R35 (recording settings) is prepared on R34 and must run **first**;
R36 is built on R35 and refuses to run on anything else. Release commit:
**`283fb20d96e7ca2abe9f812ac0ea535e9bf03b20`** on branch `work/r36-r37-compact-2026-11-15`.

**Re-targeted 15 November 2026.** The owner's first R35 run (`3ec454b`) stopped at the
image build, before anything live changed: live R34 has 453 image layers and a per-file
build passed the kernel's overlay mount limit. R35 was re-cut as
`b3e8bd03e3bfa35414591414588dafa4b0d7f56b` (branch `work/r35-compact-build-2026-11-15`),
which builds in two layers. R36 is now the same Apps page change on top of that commit:
it accepts only the re-cut R35 and inherits its two-layer build (R35 455 layers, R36 457).
**Do not run the earlier R36 command for `cdb9e2e`**; it accepts only the old R35 and
would also hit the layer limit.

## Why

The owner asked what `https://demo.jakh.net/jakh/apps` is. It is the engine's technical
module manager (already hidden from JAKH navigation, reachable by direct link). It
listed every module the system knows (726): the 13 JAKH addons, the ~145 installed
Odoo Community modules JAKH is built on, uninstalled community modules, and **20 paid
vendor placeholders** whose "Upgrade" opened the vendor's pricing page. "Learn More" and
module descriptions linked to the vendor's store, and Activate / Upgrade / Uninstall
buttons would change modules on the live database outside the guarded release process.

## What changes (jakh_branding 20.0.1.20.0, `views/apps_cleanup_views.xml`)

- Paid vendor placeholders are not listed (Apps action domain `to_buy = False`).
- No Activate, Upgrade or Uninstall buttons in the Apps cards, list or module page.
- No vendor pricing link, "Learn More" store links, website links or vendor marketing
  descriptions. The author line ("By Odoo S.A.") stays for attribution.
- Every card keeps **Module Info** (read-only). Module methods are unchanged, so
  Settings toggles and command-line release updates keep working.

Locally: 35 applications listed (was 54), 20 placeholders hidden, 0 install/upgrade
buttons, 0 vendor links. Browsers that already had the Apps page open may show the old
list until reloaded.

![Local Apps page](local-apps-read-only.jpg) ![Local module info](local-module-info.jpg)

## Release design

R36 accepts only the exact accepted R35: app `jakh-demo-r35-live`, source
`b3e8bd03e3bfa35414591414588dafa4b0d7f56b`, release `jakh-demo-20261115-r35`. Because it
was prepared before R35 ran, R35's image and receipt folder (`public-r35-live-<12 hex>`)
are read from the running container only to compare: the inherited exact check then
requires the private folder, committed R35 state and passed R35 receipt to name the same
image, source and release, plus the recorded facts, startup guard, volumes, gateway,
golden and backup destinations. It overlays 2 runtime files (manifest, new view file)
and reuses the R35 recipe (R34..R31 controller) unchanged, including R35's compact
two-layer image build (`deploy/release/compact_overlay.py`, carried in the transport): idempotent demo replay,
isolated customer probe, preservation, PDFs, timing, backup/reset restores, R32–R35
checks. New acceptance: no placeholders listed; no module-change buttons, vendor links
or marketing copy in kanban/list/form; attribution present. On failure it restores R35.

## Owner rollout (Cloud Shell only), after R35 has completed

Run R35 first with the `b3e8bd0` command in [the R35 handover](../recording-settings-r35-2026-11-15/README.md).
When R35 has finished successfully, run in **Google Cloud Shell** (not on the VM, not in
the Claude app; never concurrently with another release or a storage cleanup):

```bash
[ "$(hostname)" != instance-20261015-185136 ] && (
  set -euo pipefail
  JAKH_FIX_REF=283fb20d96e7ca2abe9f812ac0ea535e9bf03b20
  JAKH_SOURCE="$HOME/jakh-publish-dcwaWA/source"
  git -C "$JAKH_SOURCE" fetch origin work/r36-r37-compact-2026-11-15
  git -C "$JAKH_SOURCE" show "$JAKH_FIX_REF:deploy/release/run_public_apps_cleanup.sh" | bash -s -- "$JAKH_FIX_REF"
)
```

It prints `Apps page update service: jakh-apps-page-<UTC time>`. If Cloud Shell stops
updating, the job continues on the VM; check it read-only with
`systemctl list-units --all "jakh-apps-page-*"` and `sudo journalctl -u "jakh-apps-page-*" -n 20`
over `gcloud compute ssh`. Paste the final lines; then recheck `/jakh/apps` live.

## Verification on 15 November 2026

See [verification.json](verification.json). The re-targeted commit passed the publish
check and 947 portable tests (1 known skip) in its own branch checkout; the R36 test runs
the real R36 image build with Docker stubbed and requires the two-layer Dockerfile with
exactly R36's runtime files. Not run: an actual Docker build (no Docker on the laptop), hosted rehearsal/rollout and live
browser acceptance; native suite on a new synthetic target (the shared local database
has known pre-existing View-as/demo-access test-login failures on unchanged code).
