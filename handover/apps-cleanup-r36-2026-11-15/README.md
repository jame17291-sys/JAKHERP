# R36 read-only Apps page without vendor promotion — prepared 15 November 2026, NOT deployed

Live is **R34**. R35 (recording settings) is prepared on R34 and must run **first**;
R36 is built on R35 and refuses to run on anything else. Release commit:
**`cdb9e2e5981384c7accadc0d1da4eb9523b168c4`**.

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
`3ec454ba934d1cb8889095a22eba11ec0f92fbf4`, release `jakh-demo-20261115-r35`. Because it
was prepared before R35 ran, R35's image and receipt folder (`public-r35-live-<12 hex>`)
are read from the running container only to compare: the inherited exact check then
requires the private folder, committed R35 state and passed R35 receipt to name the same
image, source and release, plus the recorded facts, startup guard, volumes, gateway,
golden and backup destinations. It overlays 2 runtime files (manifest, new view file)
and reuses the R35 recipe (R34..R31 controller) unchanged: idempotent demo replay,
isolated customer probe, preservation, PDFs, timing, backup/reset restores, R32–R35
checks. New acceptance: no placeholders listed; no module-change buttons, vendor links
or marketing copy in kanban/list/form; attribution present. On failure it restores R35.

## Owner rollout (Cloud Shell only), after R35 has completed

Run R35 first with the command in [the R35 handover](../recording-settings-r35-2026-11-15/README.md).
When R35 has finished successfully, run in **Google Cloud Shell** (not on the VM, not in
the Claude app; never concurrently with another release or a storage cleanup):

```bash
[ "$(hostname)" != instance-20261015-185136 ] && (
  set -euo pipefail
  JAKH_FIX_REF=cdb9e2e5981384c7accadc0d1da4eb9523b168c4
  JAKH_SOURCE="$HOME/jakh-publish-dcwaWA/source"
  git -C "$JAKH_SOURCE" fetch origin work/demo-readiness-2026-11-14
  git -C "$JAKH_SOURCE" show "$JAKH_FIX_REF:deploy/release/run_public_apps_cleanup.sh" | bash -s -- "$JAKH_FIX_REF"
)
```

It prints `Apps page update service: jakh-apps-page-<UTC time>`. If Cloud Shell stops
updating, the job continues on the VM; check it read-only with
`systemctl list-units --all "jakh-apps-page-*"` and `sudo journalctl -u "jakh-apps-page-*" -n 20`
over `gcloud compute ssh`. Paste the final lines; then recheck `/jakh/apps` live.

## Verification on 15 November 2026

See [verification.json](verification.json). Not run: hosted rehearsal/rollout and live
browser acceptance; native suite on a new synthetic target (the shared local database
has known pre-existing View-as/demo-access test-login failures on unchanged code).
