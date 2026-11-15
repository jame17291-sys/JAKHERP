# Deploy the OPS review fixes — owner-run

Reviewed source: `6a3ba6b67177ec6af1a027d059413385e4dd35b4` (branch
`work/demo-readiness-2026-11-14`). Expected image tag: **`jakh-crm:c596e3eea912`**.
Schema unchanged (12). Live before this: `jakh-crm:7a651a90cca8` (5 Nov 2026).

## Google Cloud Shell only (`jame17291@cloudshell`)

Not on the VM and not in the Claude app. If a VM session from another release is still
open in this Cloud Shell, type `exit` first. Do not run it while another release or a
cleanup is running.

```bash
[ "$(hostname)" != instance-20261015-185136 ] && (
  set -euo pipefail
  JAKH_OPS_REF=6a3ba6b67177ec6af1a027d059413385e4dd35b4
  JAKH_SOURCE="$HOME/jakh-publish-dcwaWA/source"
  git -C "$JAKH_SOURCE" fetch origin work/demo-readiness-2026-11-14
  git -C "$JAKH_SOURCE" show "$JAKH_OPS_REF:deploy/release/run_ops_update.sh" | bash -s -- "$JAKH_OPS_REF"
)
```

What it does: archives exactly that commit, creates the new folder
`~/.jakh-releases/ops-update-6a3ba6b67177` on the VM (an existing folder stops it),
then runs `crm_release.py` `plan`, `update`, `status`, `backup`, `restore-test` in one
SSH session, each printed as `== crm_release.py <stage>`.

- `update` makes the checked off-VM backup first and starts the new image offline on
  a copy of it; if that fails, live OPS is not stopped. After the swap it checks
  health and the gateway (ops.jakh.net, my.jakh.net, the website's enquiry listener,
  jakh.net, demo.jakh.net) and otherwise puts the previous CRM back.
- Expected: `update` reports `"tag": "jakh-crm:c596e3eea912"` and
  `"previous_kept_stopped": "jakh-crm-previous"`; `status` shows the container
  `healthy`; `restore-test` reports `"integrity": "ok"` and `"foreign_key_problems": 0`
  (it stops with an error instead if anything does not match).

Paste the output (it contains no passwords or keys). If any stage stops, paste it and
do not run it again until it has been read.

## After it passes

Signed-out checks anyone can run: `https://ops.jakh.net/` answers
`cache-control: no-store, no-transform` and loads `app.js?v=aveWrlD1QO`; the browser
console shows no Content-Security-Policy error. Then sign in once and open a quotation
and Settings.
