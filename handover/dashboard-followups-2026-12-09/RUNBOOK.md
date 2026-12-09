# Owner runbook — Role centre picker for administrators, side menu in the saved order, larger touch grips

Made by `scripts/make_release_package.py` from `handover/dashboard-followups-2026-12-09/release.json`. Release `jakh-demo-20261209-dashboard-followups` (app `jakh-demo-r47-dashboard-followups-live`) on
top of the live `jakh-demo-20261209-dashboard-order` (app `jakh-demo-r47-dashboard-order-live`, kept for rollback). Release files: commit `a99567f99a0b7468564303d322249e7d68cdfa1b`.
Upgrades `jakh_branding` 20.0.1.22.2 → 20.0.1.22.3, `jakh_core` 20.0.2.36.0 → 20.0.2.36.1. 10 files (0 added); not shipped: `addons/jakh_operations/tests/test_role_centre.py`.

**Before Step 1:** the GitHub checks for the release-files commit must be green, the native Odoo tests
(`native-regression`) included: <https://github.com/jame17291-sys/JAKHERP/commit/a99567f99a0b7468564303d322249e7d68cdfa1b/checks>. Claude checks this
and says so; do not run Step 1 on a red or unfinished run.

Run in Cloud Shell, outside 20:30–22:45 UTC (nightly reset) and not on Sunday 05:30–06:30 UTC (weekly clean-up).
Each command shows its progress live (`JAKH_DASHBOARD_FOLLOWUPS_STEP` lines with the UTC time). If Cloud Shell disconnects, the
step carries on on the server: use the status command, never start it again.

**Once per Cloud Shell session (optional):** unlock your SSH key, so the commands below do not ask for its passphrase.

```bash
eval "$(ssh-agent -s)" && ssh-add ~/.ssh/google_compute_engine
```

## Step 1 — send the release, check, back up and rehearse (about 25–45 minutes; the live demo is not changed)

```bash
[ "$(hostname)" != instance-20261015-185136 ] && (
  set -euo pipefail
  REF=a99567f99a0b7468564303d322249e7d68cdfa1b
  SRC="$HOME/jakh-publish-dcwaWA/source"
  git -C "$SRC" fetch origin main
  git -C "$SRC" merge-base --is-ancestor "$REF" FETCH_HEAD
  git -C "$SRC" archive --format=tar.gz "$REF:handover/dashboard-followups-2026-12-09/release-controls" > "$HOME/dashboard-followups-20261209.tgz"
  gcloud compute ssh jame17291@instance-20261015-185136 \
  --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52 --command '
    set -e
    cat > /tmp/dashboard-followups-20261209.tgz
    D=/opt/jakh-dashboard-followups-20261209
    sudo install -d -m 700 $D
    sudo test -e $D/erp-rollout.py || sudo tar xzf /tmp/dashboard-followups-20261209.tgz -C $D
    printf "%s\n" \
      "78ec55ada2a4a3dabb45e24c4937b5a56b1b9f7c24099b8264f2c8de534d694a  .dockerignore" \
      "fa38fa7402b93fe8c4a86ea5f3b219de1618c8bb0543cefd80e0dd3d7d4f69d8  Dockerfile" \
      "7ba8001aa24ada72ff963d826aabb1b5c5f265071f88025075129d9b4d098766  erp-overlay.py" \
      "fc49ce6888feb4719b8ee664db5e1bd481b64d9cff30be73c7aa617538696ee1  erp-rollout.py" \
      "c44d038517a0920c066a089c2c88d206aa615e1abbf136cacc3280413c1e4d35  payload.json" \
      | sudo sh -c "cd $D && sha256sum -c"
    S=/var/lib/jakh-dashboard-followups-20261209
    sudo install -d -m 700 $S
    sudo test -e $S/media-manifest-20261209.json || sudo install -m 600 /var/lib/jakh-workspace-order-20261208/media-manifest-20261209.json $S/
    echo "aa84c515ec5af1f6ff163e57e114e0aafb3e6d98b7ad9cb579af65169d42f6d2  $S/media-manifest-20261209.json" | sudo sha256sum -c
    set +e
    U=jakh-dashboard-followups-rehearse; T=$(date -u "+%F %T"); N=0
    sudo systemd-run --unit=$U --collect --working-directory=/opt/jakh-dashboard-followups-20261209 \
      /usr/bin/python3 -B erp-rollout.py rehearse
    while :; do
      sleep 5; S=$(systemctl is-active $U)
      L=$(sudo journalctl -u $U --since "$T" -o cat --no-pager -q | wc -l)
      [ "$L" -gt "$N" ] && sudo journalctl -u $U --since "$T" -o cat --no-pager -q | tail -n +$((N+1)) | head -n $((L-N))
      N=$L
      case "$S" in active|activating|deactivating|reloading) ;; *) break;; esac
    done; date -u
  ' < "$HOME/dashboard-followups-20261209.tgz"
)
```

Good: six `: OK` lines, then `JAKH_DASHBOARD_FOLLOWUPS_PREFLIGHT`, `JAKH_DASHBOARD_FOLLOWUPS_BACKUP_VERIFIED` and `JAKH_DASHBOARD_FOLLOWUPS_REHEARSAL`
lines, with `"unchanged": {...}`, and no `Traceback`. Anything else: nothing live has changed; paste the output.

## Step 2 — go live (about 10–15 minutes; the demo is unavailable for about 5–10 of them)

```bash
[ "$(hostname)" != instance-20261015-185136 ] && gcloud compute ssh jame17291@instance-20261015-185136 \
  --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52 --command '
    U=jakh-dashboard-followups-promote; T=$(date -u "+%F %T"); N=0
    sudo systemd-run --unit=$U --collect --working-directory=/opt/jakh-dashboard-followups-20261209 \
      /usr/bin/python3 -B erp-rollout.py promote
    while :; do
      sleep 5; S=$(systemctl is-active $U)
      L=$(sudo journalctl -u $U --since "$T" -o cat --no-pager -q | wc -l)
      [ "$L" -gt "$N" ] && sudo journalctl -u $U --since "$T" -o cat --no-pager -q | tail -n +$((N+1)) | head -n $((L-N))
      N=$L
      case "$S" in active|activating|deactivating|reloading) ;; *) break;; esac
    done; date -u
  '
```

Good: `JAKH_DASHBOARD_FOLLOWUPS_LIVE {"release": "jakh-demo-20261209-dashboard-followups", "app": "jakh-demo-r47-dashboard-followups-live", "pdf_service": {"ok": true, "browser": true}, ...}`.
If a check fails it puts back the database and restarts `jakh-demo-r47-dashboard-order-live` by itself; paste the output.

## Only if needed — return to the previous version (about 5 minutes)

```bash
[ "$(hostname)" != instance-20261015-185136 ] && gcloud compute ssh jame17291@instance-20261015-185136 \
  --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52 --command '
    U=jakh-dashboard-followups-rollback; T=$(date -u "+%F %T"); N=0
    sudo systemd-run --unit=$U --collect --working-directory=/opt/jakh-dashboard-followups-20261209 \
      /usr/bin/python3 -B erp-rollout.py rollback
    while :; do
      sleep 5; S=$(systemctl is-active $U)
      L=$(sudo journalctl -u $U --since "$T" -o cat --no-pager -q | wc -l)
      [ "$L" -gt "$N" ] && sudo journalctl -u $U --since "$T" -o cat --no-pager -q | tail -n +$((N+1)) | head -n $((L-N))
      N=$L
      case "$S" in active|activating|deactivating|reloading) ;; *) break;; esac
    done; date -u
  '
```

It puts back the database copy taken just before the upgrade and restarts `jakh-demo-r47-dashboard-order-live`. Anything entered on the
demo after Step 2 is lost (the nightly reset would replace it anyway).

## Status, if Cloud Shell disconnected (read-only)

```bash
[ "$(hostname)" != instance-20261015-185136 ] && gcloud compute ssh jame17291@instance-20261015-185136 \
  --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52 --command '
    systemctl list-units --all --no-legend "jakh-dashboard-followups-*"
    sudo journalctl -u "jakh-dashboard-followups-*" --no-pager -n 30 -o cat; date -u
  '
```
