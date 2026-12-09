# Server retention rule — 9 December 2026

Owner: "do number 3, make sure to set a rule and delete what makes sense automatically when the time is right"
(number 3 = server tidy-up after the report-order release: 10.8 GB free on the VM, Cloud Shell disk 98% full).

**Status: Step A run (read-only) 16:34 UTC; rule fixed; Steps B and C prepared.** Script `deploy/cleanup/jakh_retention.py` (tests: `tests/test_jakh_retention.py`).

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

### Step A result (9 December, 16:34 UTC)

VM: 38 GB, 28 GB used, **10.0 GB free**; live app `jakh-demo-r47-workspace-order-live`, golden
`workspace-order-2026-12-09T124245Z`. Docker: images 9.8 GB (17 MB reclaimable, shared layers), **build cache 5.2 GB**
(205 entries, none in use; the plain prune would reach 0.4 GB), volumes 388 MB. The first version of the rule kept
almost everything: Git source copies of old runbooks and clean-up scripts in `~/.jakh-releases/*/source/` name every
folder, and the stopped native-PDF and checked-fixes apps mount their release folders. Fixed in `e24f88b2`:
documentation, patches, logs, receipts and source copies no longer keep anything; a mount keeps a folder only while the
mounting app stays; the build-cache prune takes every unused entry older than 7 days (`-a`).

Cloud Shell: 4.8 GB, 4.5 GB used, 104 MB free (98%). Largest: `jakh-demo-r19-c95dc714` 500 MB, `odoo_20.0.20261012.tar.gz`
403 MB, website R22–R24 work folders 364–373 MB each (four), R25 work folders 258 MB each (two), `jakh-publish-dcwaWA`
259 MB (the source the releases use), `.gemini` 291 MB, `jakherp-r6` 166 MB, `jakh-hardware-261124b` 215 MB,
`jakh-checked-training-59.tar` 129 MB, `jakh-serving-s4721b` 125 MB, `.cache` 120 MB.

## Step B — run the rule once now and switch on the weekly timer (VM; about 5–15 minutes, the demo keeps running)

Expected today (archive-first): the 25 November QA package and inspection-filenames first attempt, the 25 November
construction-forms package and 23 November existing-demo package (named only by old documentation), the native-PDF
golden copy (7 days, not one of the newest two), and the build cache older than 7 days. From 16 December the timer takes
the 2 December release's folders, the native-PDF app and the 30 November packages.

```bash
[ "$(hostname)" != instance-20261015-185136 ] && (
  set -euo pipefail
  REF=e24f88b2553aa73ac83eb9471a7011e248c82419
  SRC="$HOME/jakh-publish-dcwaWA/source"
  git -C "$SRC" fetch origin main
  git -C "$SRC" merge-base --is-ancestor "$REF" FETCH_HEAD
  git -C "$SRC" show "$REF:deploy/cleanup/jakh_retention.py" > "$HOME/jakh_retention.py"
  gcloud compute scp "$HOME/jakh_retention.py" jame17291@instance-20261015-185136:/tmp/jakh_retention.py \
    --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52
  gcloud compute ssh jame17291@instance-20261015-185136 \
  --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52 --command '
    set -e
    echo "2179868672a2df763ceadb39ac3add727faa1321c48cc88a5791aa27438c72d9  /tmp/jakh_retention.py" | sha256sum -c
    sudo systemd-run --unit=jakh-retention-first --collect --wait /usr/bin/python3 -B /tmp/jakh_retention.py run || true
    sudo journalctl -u jakh-retention-first --no-pager -o cat | grep -v "^KEEP" | tail -40
    sudo python3 -B /tmp/jakh_retention.py install
    systemctl list-timers jakh-retention.timer --no-pager; df -h / | tail -1; date -u
  '
)
```

Good: `/tmp/jakh_retention.py: OK`, `GO …` lines, one `…: archived (sha256 …) and removed` per folder,
`free … -> …`, `JAKH_RETENTION_DONE {"failed": [] …}`, then `JAKH_RETENTION_INSTALLED` and the timer's next run on
Sunday 05:30 UTC. `KEPT: archive check failed` means that item stayed; `STOPPED before any change` means nothing
changed. Paste everything. If Cloud Shell disconnects, the run carries on on the VM (`systemd-run`).

## Step C — Cloud Shell: archive, then remove old work folders (optional, frees about 2.7 GB)

These are your own files, so this runs only when you paste it. Each item is streamed to
`gs://jakh-erp-backups-312916931539/release-recovery/cloud-shell-20261209/`, read back and SHA-256-matched before it is
removed (kept about 35 days, like the 27 November Cloud Shell tidy-up). Kept: `jakh-publish-dcwaWA` (the release source),
the two R25 website work folders (newest; no release record yet), `jakherp-r6`, the hardware and serving folders,
`.gemini`. `.cache` is removed without an archive (rebuildable, as on 27 November).

```bash
[ "$(hostname)" != instance-20261015-185136 ] && (
  set -uo pipefail
  D=gs://jakh-erp-backups-312916931539/release-recovery/cloud-shell-20261209
  cd "$HOME"
  for n in jakh-demo-r19-c95dc714 odoo_20.0.20261012.tar.gz jakh-website-r22-ylw4Sm jakh-website-r23-bO0ELR \
           jakh-website-r23-hoEVkp jakh-website-r24-OPBCC7 jakh-checked-training-59.tar; do
    [ -e "$n" ] || { echo "skip $n (not there)"; continue; }
    sudo tar -czf - "$n" 2>/dev/null | tee >(sha256sum | cut -d" " -f1 > /tmp/jakh-sum) | gcloud storage cp - "$D/$n.tgz" >/dev/null 2>&1
    sleep 3; s=$(cat /tmp/jakh-sum)
    r=$(gcloud storage cat "$D/$n.tgz" 2>/dev/null | sha256sum | cut -d" " -f1)
    if [ -n "$s" ] && [ "$s" = "$r" ]; then sudo rm -rf -- "$n" && echo "archived and removed $n"
    else echo "KEPT $n: archive check failed"; fi
  done
  rm -rf "$HOME/.cache"
  df -h "$HOME" | tail -1
)
```

Good: `archived and removed …` for each of the seven, and `/home` well below 98%. `KEPT …` means that item stayed.

## Step B result (owner, 9 December 2026; first run 16:40 UTC, read back 17:47 UTC)

Done. `JAKH_RETENTION_DONE`, `failed: []`; record `/var/lib/jakh-retention/runs/2026-12-09T164024Z.json`. Archived
(SHA-256 checked) and removed: `/var/lib/jakh-inspection-filenames-20261125-initial`,
`/opt/jakh-construction-forms-20261125`, `/opt/jakh-handover-rule-20261130`, `/opt/jakh-learning-library-20261130`,
`/opt/jakh-live-pdf-qa-20261125`, `/opt/jakh-native-pdf-20261201`, `/opt/jakh-r47-existing-demo-20261123`. Kept: the live
report-order release and package, packages and folders named by scripts in `~/.jakh-releases`, and everything under 14
days old (the two superseded report-order packages go after 1 day). Free 10.0 GB → 10.1 GB (small folders); `/` 74% used,
11 GB free. Timer `jakh-retention.timer` installed: next run Sunday 13 December 2026, 05:30 UTC.

## Step C result (owner, 9 December 2026, checked 17:45 UTC)

Done. The run showed no output while uploading (about an hour, 16:47–17:44 UTC), so it looked stuck; a read-only check
afterwards showed all seven items archived and removed, `.cache` removed, nothing still running. Each item is removed
only after its archive's SHA-256 matched the read-back copy.
The first try archived and removed the first four; the second skipped them and printed `archived and removed` for
`jakh-website-r23-hoEVkp`, `jakh-website-r24-OPBCC7` and `jakh-checked-training-59.tar`, then the 41% line.

| Archive in `gs://jakh-erp-backups-312916931539/release-recovery/cloud-shell-20261209/` | Bytes |
| --- | --- |
| `jakh-demo-r19-c95dc714.tgz` | 485,837,844 |
| `odoo_20.0.20261012.tar.gz.tgz` | 421,279,306 |
| `jakh-website-r22-ylw4Sm.tgz` | 277,578,976 |
| `jakh-website-r23-bO0ELR.tgz` | 283,410,749 |
| `jakh-website-r23-hoEVkp.tgz` | 283,416,803 |
| `jakh-website-r24-OPBCC7.tgz` | 283,575,284 |
| `jakh-checked-training-59.tar.tgz` | 121,843,572 |
| 7 objects | 2,156,942,534 (2.01 GiB) |

Cloud Shell `/home`: 98% used (104 MB free) before, 41% used (2.7 GB free) after.

## Disk headroom review (9 December 2026, after the dashboard box-order release)

About 11 GB free of 38 GB. The Docker images (9.8 GB) are nearly all layers shared by the live app, the rollback app
and the reset copy: only 17 MB was reclaimable, so removing images would not help. Each release adds only its overlay
layer (the changed addon files). The space to win is the **build cache, 5.2 GB, none in use**: the first run took only
entries older than 7 days, so the Sunday runs (from 13 December) take the rest as it ages. No bigger disk now; the rule
emails the alert address if free space falls below 5 GB, and that would be the time to decide on one (it costs money:
the owner's decision).

Read-only check after Sunday's run (changes nothing; paste the output):

```bash
[ "$(hostname)" != instance-20261015-185136 ] && gcloud compute ssh jame17291@instance-20261015-185136 \
  --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52 --command '
    echo "== VM"; df -h / | tail -1
    sudo docker system df
    sudo docker ps -a --format "{{.Names}}  {{.Status}}"
    echo "== last retention runs"; ls /var/lib/jakh-retention/runs | tail -3
    systemctl list-timers jakh-retention.timer --no-pager | head -2; date -u
  '
```

Good: about 15 GB free or more, build cache well under 1 GB, the last run dated Sunday 13 December.
