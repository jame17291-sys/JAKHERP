# Deploy the OPS review fixes — owner-run

**Done: live since 15 November 2026, 15:09 UTC** (`jakh-crm:5796928e1428`, all five stages passed;
[live-result-summary.json](live-result-summary.json)). **Do not run it again**; a rerun stops at the existing
release folder.

Reviewed source: `d8700541b06225de03e9e3928daaf9e5f0732f72` (branch
`work/demo-readiness-2026-11-14`; it contains the fixes `6a3ba6b`, the recommended
defaults `8b8e539` and the user-pack pricing `d870054`). Expected image tag: **`jakh-crm:5796928e1428`**. If an earlier
pinned commit was already run, run this one too: it updates from there the same way.
**Publish website R14 only after this OPS update is live**, so the website and OPS quote the same packs.
Schema unchanged (12). Live before this: `jakh-crm:7a651a90cca8` (5 Nov 2026).

## Google Cloud Shell only (`jame17291@cloudshell`)

Not on the VM and not in the Claude app. If a VM session from another release is still
open in this Cloud Shell, type `exit` first. Do not run it while another release or a
cleanup is running.

```bash
[ "$(hostname)" != instance-20261015-185136 ] && (
  set -euo pipefail
  JAKH_OPS_REF=d8700541b06225de03e9e3928daaf9e5f0732f72
  JAKH_SOURCE="$HOME/jakh-publish-dcwaWA/source"
  git -C "$JAKH_SOURCE" fetch origin work/demo-readiness-2026-11-14
  git -C "$JAKH_SOURCE" show "$JAKH_OPS_REF:deploy/release/run_ops_update.sh" | bash -s -- "$JAKH_OPS_REF"
)
```

What it does: archives exactly that commit, creates the new folder
`~/.jakh-releases/ops-update-d8700541b062` on the VM (an existing folder stops it),
then runs `crm_release.py` `plan`, `update`, `status`, `backup`, `restore-test` in one
SSH session, each printed as `== crm_release.py <stage>`.

- `update` makes the checked off-VM backup first and starts the new image offline on
  a copy of it; if that fails, live OPS is not stopped. After the swap it checks
  health and the gateway (ops.jakh.net, my.jakh.net, the website's enquiry listener,
  jakh.net, demo.jakh.net) and otherwise puts the previous CRM back.
- Expected: `update` reports `"tag": "jakh-crm:5796928e1428"` and
  `"previous_kept_stopped": "jakh-crm-previous"`; `status` shows the container
  `healthy`; `restore-test` reports `"integrity": "ok"` and `"foreign_key_problems": 0`
  (it stops with an error instead if anything does not match).

Paste the output (it contains no passwords or keys). If any stage stops, paste it and
do not run it again until it has been read.

## After it passes

Signed-out checks anyone can run: `https://ops.jakh.net/` answers
`cache-control: no-store, no-transform` and loads `app.js?v=nUOekDNmER`; the browser
console shows no Content-Security-Policy error. Then sign in once and open a quotation
and Settings.
