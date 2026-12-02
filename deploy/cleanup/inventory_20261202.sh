#!/usr/bin/env bash
# VM only, as root. READ-ONLY inventory before the 2 December 2026 clean-up (owner: "remove any extra storage on the
# cloud, I have 40 GB, usually about 17 GB is empty"). Changes nothing. Prints sizes, ages and what uses each item:
# container mounts, units/timers/cron and the demo-reset files (the same rules as server_cleanup_demo_data_20261128.sh).
# No file contents, settings or passwords are printed.
set -uo pipefail
[[ "$(hostname)" == instance-20261015-185136 && $EUID -eq 0 ]] || { echo 'run on the JAKH server with sudo'; exit 1; }
V=/var/lib
G=$V/jakh-demo-reset/golden
echo "== disk"; df -h / | tail -1
echo "== largest folders (same disk)"
du -xh --max-depth=2 /var /opt /home /root /srv /usr /tmp 2>/dev/null | sort -h | tail -25
echo "== docker"; docker system df 2>/dev/null
MOUNTS=$(docker ps -aq | xargs -r docker inspect -f '{{range .Mounts}}{{.Source}} {{end}}' | tr ' ' '\n' | grep -v '^$' | sort -u)
REFS=$( { cat /etc/systemd/system/*.service /etc/systemd/system/*.timer /etc/cron.d/* /etc/crontab /usr/local/bin/* 2>/dev/null;
          find "$V/jakh-demo-reset" -path "$G" -prune -o -type f -size -2M -print0 2>/dev/null | xargs -0 -r cat 2>/dev/null; } | tr -c 'A-Za-z0-9_.:/-' '\n' | sort -u)
used() {
  grep -q -e "^$1\$" -e "^$1/" <<<"$MOUNTS" && { echo mounted; return; }
  grep -qx -e "$1" -e "$(basename "$1")" <<<"$REFS" && { echo named; return; }
  echo -
}
echo "== containers: name | running | image | created | /var/lib or /srv mounts"
docker ps -a --format '{{.Names}}' | sort | while read -r c; do
  read -r running image id created < <(docker inspect -f '{{.State.Running}} {{.Config.Image}} {{.Image}} {{.Created}}' "$c")
  mounts=$(docker inspect -f '{{range .Mounts}}{{.Source}} {{end}}' "$c" | tr ' ' '\n' | grep -E '^/(var/lib|srv)/' | tr '\n' ' ')
  echo "$c | $running | $image ${id:7:12} | ${created:0:10} | $mounts"
done
echo "== images: repository:tag | id | created | size | containers using it"
docker images --format '{{.Repository}}:{{.Tag}}|{{.ID}}|{{.CreatedSince}}|{{.Size}}' | while IFS='|' read -r n i a s; do
  echo "$n | $i | $a | $s | $(docker ps -a --filter "ancestor=$i" --format '{{.Names}}' | wc -l)"
done
echo "== golden copies (newest first) | size | used"
echo "golden.json points to: $(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["stamp"])' "$V/jakh-demo-reset/golden.json" 2>/dev/null)"
ls -1t "$G" 2>/dev/null | while read -r g; do echo "$g | $(du -sh "$G/$g" | cut -f1) | $(used "$G/$g")"; done
echo "== /var/lib/jakh-* | size | modified | used"
for p in "$V"/jakh-*; do [[ -d "$p" ]] && echo "$(basename "$p") | $(du -sh "$p" | cut -f1) | $(date -r "$p" +%F) | $(used "$p")"; done
echo "== /opt/jakh-* | size | modified | used"
for p in /opt/jakh-*; do [[ -d "$p" ]] && echo "$(basename "$p") | $(du -sh "$p" | cut -f1) | $(date -r "$p" +%F) | $(used "$p")"; done
echo "== other"
journalctl --disk-usage 2>/dev/null | tail -1
du -sh /var/cache/apt /var/log /tmp /var/tmp /root /home/* 2>/dev/null
docker builder du 2>/dev/null | tail -2
echo "== inventory finished $(date -u +%FT%TZ)"
