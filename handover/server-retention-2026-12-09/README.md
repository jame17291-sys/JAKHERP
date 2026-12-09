# Server retention rule — 9 December 2026

Owner: "do number 3, make sure to set a rule and delete what makes sense automatically when the time is right"
(number 3 = server tidy-up after the report-order release: 10.8 GB free on the VM, Cloud Shell disk 98% full).

**Status: prepared, not run.** Script `deploy/cleanup/jakh_retention.py` (tests: `tests/test_jakh_retention.py`).

## The rule

Every Sunday at 05:30 UTC a systemd timer on the VM runs the script. It removes release leftovers once they can no
longer be needed, archive-first (stream to `gs://jakh-erp-backups-312916931539/release-recovery/retention-<date>/`,
read back, SHA-256 match, then delete; the bucket keeps archives about 35 days):

| What | Goes when |
| --- | --- |
| Release state folders `/var/lib/jakh-<release>-<date>` | not the live release's, untouched for 14 days |
| Release packages `/opt/jakh-<release>-<date>` | an older attempt of the same release: after 1 day; another release's: not live, 14 days |
| Golden copies `/var/lib/jakh-demo-reset/golden/*` | not golden.json's, not the newest two, 7 days old |
| Stopped demo apps `jakh-demo-*-live` | stopped 14 days, and not the most recently stopped one (rollback) |
| Reset pre-release copy, build cache over 7 days, dangling images, downloaded packages | 14 days / every run |

Always kept: anything a container mounts, and anything named by a file or container that stays (units, timers, cron,
`/usr/local/bin`, `/etc/jakh-*`, `golden.json`, every kept folder in `/opt` and `/var/lib`, `~/.jakh-releases`),
checked until nothing more is kept. That matters today: the live release's controller imports
`/opt/jakh-designer-renderer-20261125` and names the rollback app. Images, volumes and the live database are never
touched. A run changes nothing unless exactly one demo app runs and `golden.json` names it, the reset lock is free
(no reset or release in progress) and it is outside 20:00–22:45 and 02:00–04:00 UTC. Each run leaves a record in
`/var/lib/jakh-retention/runs/`; an email goes to the backups' alert address only on a failed archive, a refusal, or
free space below 5 GB.

## Step A — read-only: what the rule would remove today, and what fills Cloud Shell (changes nothing)

```bash
[ "$(hostname)" != instance-20261015-185136 ] && (
  set -euo pipefail
  echo '== Cloud Shell'; df -h "$HOME" | tail -1
  du -xsh "$HOME"/* "$HOME"/.[!.]* 2>/dev/null | sort -h | tail -15
  REF=8390bec1897e49c6cd592d57d3ee1bdc69fa1c30
  SRC="$HOME/jakh-publish-dcwaWA/source"
  git -C "$SRC" fetch origin main
  git -C "$SRC" merge-base --is-ancestor "$REF" FETCH_HEAD
  git -C "$SRC" show "$REF:deploy/cleanup/jakh_retention.py" > "$HOME/jakh_retention.py"
  gcloud compute scp "$HOME/jakh_retention.py" jame17291@instance-20261015-185136:/tmp/jakh_retention.py \
    --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52
  gcloud compute ssh jame17291@instance-20261015-185136 \
  --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52 --command '
    set -e
    echo "abd7aa717c718a8a5c0788fd0b83d38a79f95b00f0fea2d328376943b49102e1  /tmp/jakh_retention.py" | sha256sum -c
    echo "== VM"; df -h / | tail -1
    sudo python3 -B /tmp/jakh_retention.py plan
    sudo docker system df; date -u
  '
)
```

Good: `/tmp/jakh_retention.py: OK`, then one line per candidate (`GO` or `KEEP`, size, reason) and
`live app jakh-demo-r47-workspace-order-live, golden workspace-order-…`. `STOPPED before any change: …` or a
`Traceback`: paste it. Paste everything either way; nothing is removed until Step B.

## Step B — run it once now and switch on the weekly timer

Written after Step A's list has been checked.
