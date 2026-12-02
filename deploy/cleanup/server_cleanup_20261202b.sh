#!/usr/bin/env bash
# VM only, as root (run through systemd-run by the owner command). 2 December 2026, second round.
# Owner: "remove any extra storage on the cloud ... usually about 17 GB is empty". The first round
# (server_cleanup_20261202.sh, 16:05 UTC) took free space from 6.7 GB to 14 GB and listed ~/.jakh-releases.
#
# Removes, with the same rules as the first round:
#  1. the stopped R43 and R39 demo apps (17 and 16 November; far behind the live R47 schema, so no longer rollback
#     points) and the stopped pre-init R19 PDF copy, each only if still stopped on the image observed today and not
#     named by a unit, timer or cron entry;
#  2. archive-first: the R40-R43 release folders and the website DMS and R19 release folders in ~/.jakh-releases
#     (website R20, R21's rollback, and R21 stay), and the reset's pre-release copy;
#  3. rotated self-logs of the Google Cloud Ops Agent (the current logs stay).
# Every rule of the first round applies: anything a container mounts or a unit, timer, cron, /usr/local/bin,
# /etc/jakh-backup or the reset and backup tools name (path, path prefix or name) is kept; the live demo, its
# native-PDF rollback, CRM/OPS, website, gateway, PDF services and database are untouched; no image is removed.
# It then prints, for a later decision, which file names each golden copy that was kept.
set -uo pipefail
stop() { echo "STOPPED before any change: $1"; exit 1; }
[[ "$(hostname)" == instance-20261015-185136 ]] || stop 'this runs only on the JAKH server.'
[[ $EUID -eq 0 ]] || stop 'it needs sudo.'
V=/var/lib
G=$V/jakh-demo-reset/golden
H=/home/jame17291
D=gs://jakh-erp-backups-312916931539/release-recovery/server-cleanup-20261202
LIVE=jakh-demo-r47-checked-fixes-live
ROLLBACK=jakh-demo-r47-native-pdf-live
m=$(( 10#$(date -u +%H) * 60 + 10#$(date -u +%M) ))
(( (m >= 1200 && m < 1365) || (m >= 120 && m < 240) )) && stop 'not between 20:00-22:45 or 02:00-04:00 UTC (reset, releases, backups).'
[[ "$(docker inspect -f '{{.State.Running}} {{.Image}}' "$LIVE" 2>/dev/null)" == "true sha256:bbaa76df47d7"* ]] \
  || stop "the live demo is not $LIVE on image bbaa76df47d7; return this line."
[[ "$(docker inspect -f '{{.State.Running}} {{.Image}}' "$ROLLBACK" 2>/dev/null)" == "false sha256:fadc7dedd083"* ]] \
  || stop "the rollback app $ROLLBACK is not stopped on image fadc7dedd083; return this line."
exec 9>>"$V/jakh-demo-reset/reset.lock"
flock -n 9 || stop 'the nightly reset or a release holds the lock; try again later.'
echo "first round, for the record:"
journalctl -u jakh-cleanup-20261202 -o cat --no-pager 2>/dev/null | grep -E '^(before:|removed stopped|KEPT container|skip container|archived and removed volume|KEPT volume)' | head -30
echo "before: $(df -h / | tail -1)"

REFS=$( { cat /etc/systemd/system/*.service /etc/systemd/system/*.timer /etc/cron.d/* /etc/crontab /usr/local/bin/* 2>/dev/null;
          crontab -l 2>/dev/null; crontab -u jame17291 -l 2>/dev/null;
          find /etc/jakh-backup /opt/jakh-backup /opt/jakh-demo-reset -type f -size -2M -print0 2>/dev/null | xargs -0 -r cat 2>/dev/null;
          find "$V/jakh-demo-reset" -path "$G" -prune -o -type f -size -2M -print0 2>/dev/null | xargs -0 -r cat 2>/dev/null; } \
        | tr -c 'A-Za-z0-9_.:/-' '\n' | sort -u)

# 1. Stopped old demo apps: name|short image id observed on 2 December 2026.
for item in jakh-demo-r43-live\|28b6ac06c621 jakh-demo-r39-live\|49d260382a4f jakh-pdf-r19-before-init-960430233c3a\|e928ad9f2857; do
  name=${item%%|*}; short=${item##*|}
  state=$(docker inspect -f '{{.State.Running}} {{.Image}}' "$name" 2>/dev/null) || { echo "skip container $name (not there)"; continue; }
  if [[ "$state" != "false sha256:$short"* ]]; then echo "KEPT container $name: running or changed since 2 December"; continue; fi
  if grep -qx -e "$name" <<<"$REFS"; then echo "KEPT container $name: a unit, timer, cron or reset file names it"; continue; fi
  docker rm "$name" >/dev/null && echo "removed stopped container $name"
done

MOUNTS=$(docker ps -aq | xargs -r docker inspect -f '{{range .Mounts}}{{.Source}} {{end}}' | tr ' ' '\n' | grep -v '^$' | sort -u)
LINKED=$(find "$V/jakh-demo-reset" "$V" "$H" -maxdepth 2 -type l -exec readlink -f {} \; 2>/dev/null | sort -u)
used() {  # $1 full path, $2 short name
  grep -q -e "^$1\$" -e "^$1/" <<<"$MOUNTS" && { echo 'a container mounts it'; return 0; }
  grep -q -e "^$1\$" -e "^$1/" <<<"$REFS" && { echo 'a service, timer, cron, backup or reset file names its path'; return 0; }
  grep -qx -e "$2" <<<"$REFS" && { echo 'a service, timer, cron, backup or reset file names it'; return 0; }
  grep -q -e "^$1\$" -e "^$1/" <<<"$LINKED" && { echo 'a link points to it'; return 0; }
  return 1
}
SUM=$(mktemp); ERR=$(mktemp); trap 'rm -f "$SUM" "$ERR"' EXIT
archive() {  # $1 parent dir, $2 name, $3 archive name
  local p="$1/$2" why
  [[ -d "$p" && ! -L "$p" ]] || { echo "skip $3 (not there)"; return; }
  if why=$(used "$p" "$2"); then echo "KEPT $3: $why"; return; fi
  : > "$SUM"
  tar -C "$1" -czf - "$2" 2>"$ERR" | tee >(sha256sum | cut -d' ' -f1 > "$SUM") | gcloud storage cp - "$D/$3.tgz" >/dev/null 2>>"$ERR"
  local s="${PIPESTATUS[*]}"; sleep 2
  local n r; n=$(cat "$SUM"); r=$(gcloud storage cat "$D/$3.tgz" 2>/dev/null | sha256sum | cut -d' ' -f1)
  if [[ "$s" == "0 0 0" && -n "$n" && "$n" == "$r" ]]; then
    rm -rf -- "$p" && echo "archived and removed $3 ($(numfmt --to=iec "$(gcloud storage ls -l "$D/$3.tgz" 2>/dev/null | awk 'NR==1{print $1}')" 2>/dev/null) compressed)"
  else echo "KEPT $3: archive check failed ($s) $(tail -1 "$ERR")"; fi
}

# 2. Superseded release folders and the reset's pre-release copy.
for f in public-r40-live-0fbf4490dff7 public-r41-live-e072c5b93d87 public-r42-live-f378214334b9 public-r43-live-5f788cf5b093 \
         website-20261127-dms website-20261127-r19; do
  archive "$H/.jakh-releases" "$f" "home-releases-$f"
done
archive "$V/jakh-demo-reset" pre-release "reset-pre-release"

# 3. Rotated Ops Agent self-logs only.
find /var/log/google-cloud-ops-agent -type f \( -name '*.gz' -o -name '*.log.[0-9]*' -o -name '*.old' \) -print -delete 2>/dev/null \
  | sed 's/^/removed rotated agent log /' | tail -10

echo "== for a later decision: which files name the golden copies that were kept"
for g in $(ls -1t "$G" | tail -n +3); do
  where=$( { grep -rlsF --exclude-dir=golden "$g" "$V/jakh-demo-reset" /opt/jakh-demo-reset /etc/systemd/system /etc/cron.d /usr/local/bin 2>/dev/null; } | head -3 | tr '\n' ' ')
  echo "$g | $(du -sh "$G/$g" | cut -f1) | ${where:--}"
done
echo "== for a later decision: largest remaining"
du -xh --max-depth=1 /var/lib/containerd /var/log/google-cloud-ops-agent "$V/jakh-demo-reset" 2>/dev/null | sort -h | tail -8
echo "after: $(df -h / | tail -1)"
echo 'Second round finished. Return the result.'
