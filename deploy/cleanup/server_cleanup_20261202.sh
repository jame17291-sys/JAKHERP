#!/usr/bin/env bash
# VM only, as root (run through systemd-run by the owner command). 2 December 2026.
# Owner: "remove any extra storage on the cloud, I have 40 GB, usually about 17 GB is empty" (6.7 GB free after the
# checked-fixes release; read-only inventory deploy/cleanup/inventory_20261202.sh at 15:44 UTC).
#
# Removes, in this order:
#  1. stopped containers of retired releases (four R47 demo apps before native-PDF, the 23 November trial demo and the
#     27 November fresh-install checks), each only if still stopped on the image observed on 2 December;
#  2. the Docker volumes only those containers used (archive-first);
#  3. their release folders, two 23 November build folders and the unused golden copies (archive-first);
#  4. Docker build cache, disabled snap revisions, downloaded package files, journal above 100 MB.
# Archive-first: each folder or volume is streamed to the backup bucket, read back and hash-matched, then removed;
# a failed check keeps it. Never removed: the live demo (checked-fixes) and its rollback (native-PDF), their folders,
# the golden copy golden.json points to and the two newest, anything a container mounts, anything named in units,
# timers, cron, /usr/local/bin, /etc/jakh-backup or the reset and backup tools (by path, path prefix or name), every
# image, the CRM/OPS, website, gateway, PDF services and the live database. Holds the reset lock; refuses during the
# nightly reset/release window (20:00-22:45 UTC) and the backup window (02:00-04:00 UTC).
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
[[ -d "$G" ]] || stop "no golden folder at $G; return this line."
POINTER=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["stamp"])' "$V/jakh-demo-reset/golden.json" 2>/dev/null)
[[ -n "$POINTER" && -d "$G/$POINTER" ]] || stop 'golden.json does not name an existing golden copy; return this line.'
exec 9>>"$V/jakh-demo-reset/reset.lock"
flock -n 9 || stop 'the nightly reset or a release holds the lock; try again later.'
echo "before: $(df -h / | tail -1)"

# 1. Stopped containers of retired releases: name|short image id observed on 2 December 2026.
RETIRE=(
  jakh-demo-r47-onboarding-live\|285686f952ef  jakh-demo-r47-document-control-live\|e91d4725ef6a
  jakh-demo-r47-arabic-training-live\|2ee26286e389  jakh-demo-r47-learning-library-live\|0d63a2c0e49c
  jakh-r47-existing-20261123-gateway\|970364228b1e  jakh-r47-existing-20261123-r43\|28b6ac06c621
  jakh-r47-existing-20261123-db\|0ea6700a3b4f
  jakh-fresh-1bbd4961110e-app-1\|e91d4725ef6a  jakh-fresh-1bbd4961110e-db-1\|0ea6700a3b4f
  jakh-fresh-b1356e4a3898-app-1\|e91d4725ef6a  jakh-fresh-b1356e4a3898-db-1\|0ea6700a3b4f
  jakh-fresh-e2bae3da4a2b-db-1\|0ea6700a3b4f
  jakh-fresh-fa064ce3963a-app-1\|e91d4725ef6a  jakh-fresh-fa064ce3963a-db-1\|0ea6700a3b4f
)
VOLUMES=()
for item in "${RETIRE[@]}"; do
  name=${item%%|*}; short=${item##*|}
  state=$(docker inspect -f '{{.State.Running}} {{.Image}}' "$name" 2>/dev/null) || { echo "skip container $name (not there)"; continue; }
  if [[ "$state" != "false sha256:$short"* ]]; then echo "KEPT container $name: running or changed since 2 December"; continue; fi
  while read -r v; do [[ -n "$v" ]] && VOLUMES+=("$v"); done < <(docker inspect -f '{{range .Mounts}}{{if eq .Type "volume"}}{{.Name}}{{"\n"}}{{end}}{{end}}' "$name")
  docker rm "$name" >/dev/null && echo "removed stopped container $name"
done

# What must stay, computed after the containers above are gone.
MOUNTS=$(docker ps -aq | xargs -r docker inspect -f '{{range .Mounts}}{{.Source}} {{end}}' | tr ' ' '\n' | grep -v '^$' | sort -u)
REFS=$( { cat /etc/systemd/system/*.service /etc/systemd/system/*.timer /etc/cron.d/* /etc/crontab /usr/local/bin/* 2>/dev/null;
          crontab -l 2>/dev/null; crontab -u jame17291 -l 2>/dev/null;
          find /etc/jakh-backup /opt/jakh-backup /opt/jakh-demo-reset -type f -size -2M -print0 2>/dev/null | xargs -0 -r cat 2>/dev/null;
          find "$V/jakh-demo-reset" -path "$G" -prune -o -type f -size -2M -print0 2>/dev/null | xargs -0 -r cat 2>/dev/null; } \
        | tr -c 'A-Za-z0-9_.:/-' '\n' | sort -u)
LINKED=$(find "$V/jakh-demo-reset" "$V" "$H" -maxdepth 2 -type l -exec readlink -f {} \; 2>/dev/null | sort -u)
used() {  # $1 full path, $2 short name
  grep -q -e "^$1\$" -e "^$1/" <<<"$MOUNTS" && { echo 'a container mounts it'; return 0; }
  grep -q -e "^$1\$" -e "^$1/" <<<"$REFS" && { echo 'a service, timer, cron, backup or reset file names its path'; return 0; }
  grep -qx -e "$2" <<<"$REFS" && { echo 'a service, timer, cron, backup or reset file names it'; return 0; }
  grep -q -e "^$1\$" -e "^$1/" <<<"$LINKED" && { echo 'a link points to it'; return 0; }
  return 1
}
SUM=$(mktemp); ERR=$(mktemp); trap 'rm -f "$SUM" "$ERR"' EXIT
archive() {  # $1 parent dir, $2 name, $3 archive name, $4 how to remove ("dir" or "volume")
  local p="$1/$2" why
  [[ -d "$p" && ! -L "$p" ]] || { echo "skip $3 (not there)"; return; }
  if [[ $4 == dir ]] && why=$(used "$p" "$2"); then echo "KEPT $3: $why"; return; fi
  : > "$SUM"
  tar -C "$1" -czf - "$2" 2>"$ERR" | tee >(sha256sum | cut -d' ' -f1 > "$SUM") | gcloud storage cp - "$D/$3.tgz" >/dev/null 2>>"$ERR"
  local s="${PIPESTATUS[*]}"; sleep 2
  local n r; n=$(cat "$SUM"); r=$(gcloud storage cat "$D/$3.tgz" 2>/dev/null | sha256sum | cut -d' ' -f1)
  if [[ "$s" == "0 0 0" && -n "$n" && "$n" == "$r" ]]; then
    local size; size=$(numfmt --to=iec "$(gcloud storage ls -l "$D/$3.tgz" 2>/dev/null | awk 'NR==1{print $1}')" 2>/dev/null)
    if [[ $4 == volume ]]; then docker volume rm "$2" >/dev/null && echo "archived and removed volume $2 ($size compressed)" || echo "KEPT volume $2: archived, but Docker refused removal"
    else rm -rf -- "$p" && echo "archived and removed $3 ($size compressed)"; fi
  else echo "KEPT $3: archive check failed ($s) $(tail -1 "$ERR")"; fi
}

# 2. Volumes only the retired containers used.
for v in $(printf '%s\n' "${VOLUMES[@]}" | sort -u); do
  case "$v" in jakh-access-presets-r1-a4-working-*|jakh-crm-data) echo "KEPT volume $v: live data"; continue;; esac
  [[ -z "$(docker ps -aq --filter volume="$v")" ]] || { echo "KEPT volume $v: another container uses it"; continue; }
  archive /var/lib/docker/volumes "$v" "volume-$v" volume
done

# 3. Release folders, build folders and golden copies.
for f in jakh-onboarding-20261127 jakh-document-control-20261127 jakh-arabic-training-20261130 \
         jakh-learning-library-20261130 jakh-learning-library-20261130-v2 jakh-handover-rule-20261130 \
         jakh-handover-rule-20261130-v2 jakh-native-pdf-20261201 jakh-r47-existing-demo-20261123 jakh-post-reset-20261127; do
  archive "$V" "$f" "var-lib-$f" dir
done
for f in r47-existing-demo-ea6c41f4 r47-existing-demo-faa5875f; do archive "$H" "$f" "home-$f" dir; done
GOLDEN=(); while IFS= read -r g; do GOLDEN+=("$g"); done < <(ls -1t "$G")
echo "golden copies: ${#GOLDEN[@]}; golden.json: $POINTER; keeping it and the newest two: ${GOLDEN[0]:-none}, ${GOLDEN[1]:-none}"
for i in "${!GOLDEN[@]}"; do
  [[ $i -lt 2 || "${GOLDEN[$i]}" == "$POINTER" ]] && continue
  archive "$G" "${GOLDEN[$i]}" "golden-${GOLDEN[$i]}" dir
done

# 4. Caches: nothing here is a record or a rollback point.
echo "build cache: $(docker builder prune -a -f 2>&1 | tail -1)"
snap list --all 2>/dev/null | awk '$NF ~ /disabled/ {print $1, $3}' | while read -r s rev; do
  snap remove "$s" --revision="$rev" >/dev/null 2>&1 && echo "removed disabled snap revision $s $rev"
done
apt-get clean && echo 'downloaded package files cleared'
journalctl --vacuum-size=100M 2>&1 | tail -1

echo "== for a later decision (nothing removed): ~/.jakh-releases | size | modified | used"
for p in "$H"/.jakh-releases/*; do
  [[ -d "$p" ]] || continue
  why=$(used "$p" "$(basename "$p")") || why=-
  echo "$(basename "$p") | $(du -sh "$p" | cut -f1) | $(date -r "$p" +%F) | $why"
done
echo "== for a later decision: reset folder besides golden copies | size"
du -sh "$V"/jakh-demo-reset/* 2>/dev/null | grep -v "/golden$" | sort -h | tail -8
echo "== for a later decision: local backup folders | size"
python3 -c 'import json,sys; c=json.load(open(sys.argv[1])); print("\n".join(sorted({v for v in c.values() if isinstance(v,str) and v.startswith("/")})))' \
  /etc/jakh-backup/config.json 2>/dev/null | while read -r b; do [[ -d "$b" ]] && du -sh "$b"; done
echo "after: $(df -h / | tail -1)"
echo 'Clean-up finished. Return the result.'
