#!/usr/bin/env bash
# VM only, as root (run through systemd-run by the owner command). 2 December 2026, third round.
# Rounds one and two (server_cleanup_20261202.sh, server_cleanup_20261202b.sh) took free space from 6.7 GB to 15 GB.
# They kept six older golden copies, the stopped R43 demo app with its release folder and the reset's pre-release
# copy because a file names them. Round two showed which files: receipts and logs of earlier resets and releases.
# The reset restores only the copy golden.json names (demo_reset.golden_folder); it reads golden.receipt.json only
# for a golden.json without the ERP identity (adopt_identity), and today's golden.json records it.
#
# Here an item goes (archive-first, as before) only when every file naming it is such a record: a *.receipt.json,
# *.log or prepared.json under /var/lib/jakh-demo-reset. A name in golden.json, a unit, timer, cron, /usr/local/bin,
# the reset or backup tools, or anything a container mounts keeps it, with the files printed.
set -uo pipefail
stop() { echo "STOPPED before any change: $1"; exit 1; }
[[ "$(hostname)" == instance-20261015-185136 ]] || stop 'this runs only on the JAKH server.'
[[ $EUID -eq 0 ]] || stop 'it needs sudo.'
V=/var/lib
R=$V/jakh-demo-reset
G=$R/golden
H=/home/jame17291
D=gs://jakh-erp-backups-312916931539/release-recovery/server-cleanup-20261202
m=$(( 10#$(date -u +%H) * 60 + 10#$(date -u +%M) ))
(( (m >= 1200 && m < 1365) || (m >= 120 && m < 240) )) && stop 'not between 20:00-22:45 or 02:00-04:00 UTC (reset, releases, backups).'
[[ "$(docker inspect -f '{{.State.Running}} {{.Image}}' jakh-demo-r47-checked-fixes-live 2>/dev/null)" == "true sha256:bbaa76df47d7"* ]] \
  || stop 'the live demo is not checked-fixes on image bbaa76df47d7; return this line.'
python3 - "$R/golden.json" <<'EOF' || stop 'golden.json is not the checked-fixes copy with its ERP identity; return this line.'
import json, sys
g = json.load(open(sys.argv[1]))
assert g['stamp'].startswith('checked-fixes-') and g['erp']['app'] == 'jakh-demo-r47-checked-fixes-live' and g['erp']['image']
EOF
exec 9>>"$R/reset.lock"
flock -n 9 || stop 'the nightly reset or a release holds the lock; try again later.'
echo "before: $(df -h / | tail -1)"

# Files naming $1, outside the golden copies; succeeds when all of them are records of earlier runs.
history_only() {
  local files bad
  files=$( { grep -rlsF --exclude-dir=golden -- "$1" /etc/systemd/system /etc/cron.d /etc/crontab /usr/local/bin \
              /opt/jakh-demo-reset /opt/jakh-backup /etc/jakh-backup "$R" 2>/dev/null
            { crontab -l 2>/dev/null; crontab -u jame17291 -l 2>/dev/null; } | grep -qF -- "$1" && echo crontab; } | sort -u)
  bad=$(grep -vE "^$R/.*(\.receipt\.json|\.log|/prepared\.json)$" <<<"$files" | grep -v '^$')
  NAMED_BY=$(tr '\n' ' ' <<<"$files")
  [[ -z "$bad" ]]
}
mounted() { docker ps -aq | xargs -r docker inspect -f '{{range .Mounts}}{{.Source}} {{end}}' | tr ' ' '\n' | grep -q -e "^$1\$" -e "^$1/"; }
SUM=$(mktemp); ERR=$(mktemp); trap 'rm -f "$SUM" "$ERR"' EXIT
archive() {  # $1 parent dir, $2 name, $3 archive name
  local p="$1/$2"
  [[ -d "$p" && ! -L "$p" ]] || { echo "skip $3 (not there)"; return; }
  if mounted "$p"; then echo "KEPT $3: a container mounts it"; return; fi
  if ! history_only "$p" || ! history_only "$2"; then echo "KEPT $3: named by $NAMED_BY"; return; fi
  : > "$SUM"
  tar -C "$1" -czf - "$2" 2>"$ERR" | tee >(sha256sum | cut -d' ' -f1 > "$SUM") | gcloud storage cp - "$D/$3.tgz" >/dev/null 2>>"$ERR"
  local s="${PIPESTATUS[*]}"; sleep 2
  local n r; n=$(cat "$SUM"); r=$(gcloud storage cat "$D/$3.tgz" 2>/dev/null | sha256sum | cut -d' ' -f1)
  if [[ "$s" == "0 0 0" && -n "$n" && "$n" == "$r" ]]; then
    rm -rf -- "$p" && echo "archived and removed $3 ($(numfmt --to=iec "$(gcloud storage ls -l "$D/$3.tgz" 2>/dev/null | awk 'NR==1{print $1}')" 2>/dev/null) compressed)"
  else echo "KEPT $3: archive check failed ($s) $(tail -1 "$ERR")"; fi
}

# The stopped R43 demo app (17 November), then its release folder.
c=jakh-demo-r43-live
state=$(docker inspect -f '{{.State.Running}} {{.Image}}' "$c" 2>/dev/null)
if [[ "$state" != "false sha256:28b6ac06c621"* ]]; then echo "KEPT container $c: not there, running or changed"
elif ! history_only "$c"; then echo "KEPT container $c: named by $NAMED_BY"
else docker rm "$c" >/dev/null && echo "removed stopped container $c (named only by $NAMED_BY)"; fi
archive "$H/.jakh-releases" public-r43-live-5f788cf5b093 home-releases-public-r43-live-5f788cf5b093

# Older golden copies (the copy golden.json names and the two newest stay) and the pre-release copy.
POINTER=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["stamp"])' "$R/golden.json")
i=0
for g in $(ls -1t "$G"); do
  i=$((i + 1))
  [[ $i -le 2 || "$g" == "$POINTER" ]] && continue
  archive "$G" "$g" "golden-$g"
done
archive "$R" pre-release reset-pre-release
echo "remaining golden copies: $(ls -1t "$G" | tr '\n' ' ')"
echo "after: $(df -h / | tail -1)"
echo 'Third round finished. Return the result.'
