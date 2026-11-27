#!/usr/bin/env bash
# VM only, as root (run through systemd-run by the owner command). Website-owned clean-up, 27 November 2026.
# Owner: "Yes, clean the server". Archive-first: each old website release folder is streamed to the backup
# bucket, read back and hash-matched before removal. Old website image tags no container uses are removed.
# The system journal is trimmed to 200 MB. ERP images, containers, volumes and release folders are NOT touched.
set -uo pipefail
stop() { echo "STOPPED before any change: $1"; exit 1; }
[[ "$(hostname)" == instance-20261015-185136 ]] || stop 'this runs only on the JAKH server.'
[[ $EUID -eq 0 ]] || stop 'it needs sudo.'
R=${JAKH_RELEASES:-$(getent passwd jame17291 | cut -d: -f6)/.jakh-releases}
D=gs://jakh-erp-backups-312916931539/release-recovery/server-cleanup-20261127
LIVE_WEB=sha256:c6901667e9a154b50e1dced37a646bbdca24369eb7f5999606a528b64cab5fc6   # website R20
FOLDERS=(website-20261115-r14 website-20261115-r15 website-20261118-r16 website-20261122-r17 website-20261127-r18)
IMAGES=(jakh-website:20261115-r15 jakh-website:observed-parent-r16 jakh-website:20261118-r16 jakh-website:observed-parent-r17
        jakh-website:20261122-r17 jakh-website:observed-parent-r18 jakh-website:20261127-r18 jakh-website:observed-parent-r19)
echo "before: $(df -h / | tail -1)"
[[ "$(docker inspect -f '{{.Image}}' jakh-public-website-1 2>/dev/null)" == "$LIVE_WEB" ]] \
  || stop 'the live website is not R20; return this line.'
# Every folder any container (running or stopped) uses: its Compose folder and its mounts.
USED=$(docker ps -aq | xargs -r docker inspect -f '{{index .Config.Labels "com.docker.compose.project.working_dir"}} {{range .Mounts}}{{.Source}} {{end}}' \
       | tr ' ' '\n' | grep -v '^$' | sort -u)
IMAGES_IN_USE=$(docker ps -aq | xargs -r docker inspect -f '{{.Image}}' | sort -u)
H=$(mktemp); E=$(mktemp); trap 'rm -f "$H" "$E"' EXIT
for f in "${FOLDERS[@]}"; do
  p="$R/$f"
  [[ -d "$p" && ! -L "$p" ]] || { echo "skip $f (not there)"; continue; }
  if grep -q -e "^$p\$" -e "^$p/" <<<"$USED"; then echo "KEPT $f: a container uses it"; continue; fi
  if grep -rqsF -- "$p" /etc/systemd/system /etc/cron.d /etc/crontab; then echo "KEPT $f: a service or timer names it"; continue; fi
  : > "$H"
  tar -C "$R" -czf - "$f" | tee >(sha256sum | cut -d' ' -f1 > "$H") | gcloud storage cp - "$D/$f.tgz" >/dev/null 2>"$E"
  s="${PIPESTATUS[*]}"; sleep 2
  n=$(cat "$H"); r=$(gcloud storage cat "$D/$f.tgz" 2>/dev/null | sha256sum | cut -d' ' -f1)
  if [[ "$s" == "0 0 0" && -n "$n" && "$n" == "$r" ]]; then
    rm -rf -- "$p" && echo "archived and removed $f"
  else
    echo "KEPT $f: archive check failed ($s) $(tail -1 "$E")"
  fi
done
for i in "${IMAGES[@]}"; do
  id=$(docker image inspect -f '{{.Id}}' "$i" 2>/dev/null) || { echo "skip image $i (not there)"; continue; }
  if grep -qx -- "$id" <<<"$IMAGES_IN_USE"; then echo "KEPT image $i: a container uses it"; continue; fi
  docker rmi "$i" >/dev/null && echo "removed image tag $i"
done
journalctl --vacuum-size=200M 2>&1 | tail -1
echo "after: $(df -h / | tail -1)"
echo 'Clean-up finished. Return the result.'
