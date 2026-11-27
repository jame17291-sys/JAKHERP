#!/usr/bin/env bash
# VM only, as root (run through systemd-run by the owner command). 28 November 2026.
# Owner: "Yes, clean the server", then asked why the disk filled again. The space is old demo data:
# golden copies in /var/lib/jakh-demo-reset/golden (never pruned) and /var/lib folders of replaced R47
# releases. Archive-first: each item is streamed to the backup bucket, read back and hash-matched before
# removal. Kept: the two newest golden copies and any golden copy the reset scripts, units or links name;
# the live document-control and onboarding folders, post-reset, doc-baseline, crm and the small caches;
# anything a container mounts or a service or timer names. Refuses while any reset unit is running.
set -uo pipefail
stop() { echo "STOPPED before any change: $1"; exit 1; }
[[ "$(hostname)" == instance-20261015-185136 ]] || stop 'this runs only on the JAKH server.'
[[ $EUID -eq 0 ]] || stop 'it needs sudo.'
V=${JAKH_VARLIB:-/var/lib}
G=$V/jakh-demo-reset/golden
D=gs://jakh-erp-backups-312916931539/release-recovery/server-cleanup-20261128
[[ "$(docker inspect -f '{{.State.Running}} {{.Image}}' jakh-demo-r47-document-control-live 2>/dev/null)" == "true sha256:e91d4725ef6a"* ]] \
  || stop 'the live demo is not R47 document-control; return this line.'
systemctl list-units --no-legend --type=service --state=active,activating 'jakh*' 2>/dev/null | grep -qi reset \
  && stop 'a demo reset is running now; try again in 30 minutes.'
[[ -d "$G" ]] || stop "no golden folder at $G; return this line."
RELEASES=(jakh-r47-existing-demo-20261123 jakh-r47-live-20261123 jakh-r47-live-20261123-failed-1758
  jakh-mar-filename-20261125 jakh-designer-renderer-20261125 jakh-pdf-audit-20261125 jakh-inspection-filenames-20261125
  jakh-construction-forms-20261125 jakh-language-fast-20261125 jakh-language-recovery-20261125 jakh-localized-menus-20261125
  jakh-pdf-audit-20261125-first-check jakh-mar-filename-20261125-first-attempt jakh-language-navigation-20261125
  jakh-construction-forms-20261125-mar-title-check jakh-language-switch-20261125 jakh-project-company-20261126)
echo "before: $(df -h / | tail -1)"
# What must stay: container mounts, and every path or name in units, timers, cron and the reset's own files.
MOUNTS=$(docker ps -aq | xargs -r docker inspect -f '{{range .Mounts}}{{.Source}} {{end}}' | tr ' ' '\n' | grep -v '^$' | sort -u)
REFS=$( { cat /etc/systemd/system/*.service /etc/systemd/system/*.timer /etc/cron.d/* /etc/crontab /usr/local/bin/* 2>/dev/null;
          find "$V/jakh-demo-reset" -path "$G" -prune -o -type f -size -2M -print0 2>/dev/null | xargs -0 -r cat 2>/dev/null; } | tr -c 'A-Za-z0-9_.:/-' '\n' | sort -u)
LINKED=$(find "$V/jakh-demo-reset" "$V" -maxdepth 2 -type l -exec readlink -f {} \; 2>/dev/null | sort -u)
used() {  # $1 full path, $2 short name
  grep -q -e "^$1\$" -e "^$1/" <<<"$MOUNTS" && { echo 'a container mounts it'; return 0; }
  grep -qx -e "$1" -e "$2" <<<"$REFS" && { echo 'a service, timer or reset file names it'; return 0; }
  grep -q -e "^$1\$" -e "^$1/" <<<"$LINKED" && { echo 'a link points to it'; return 0; }
  return 1
}
H=$(mktemp); E=$(mktemp); trap 'rm -f "$H" "$E"' EXIT
archive() {  # $1 parent dir, $2 name
  local p="$1/$2" why
  [[ -d "$p" && ! -L "$p" ]] || { echo "skip $2 (not there)"; return; }
  if why=$(used "$p" "$2"); then echo "KEPT $2: $why"; return; fi
  : > "$H"
  tar -C "$1" -czf - "$2" 2>"$E" | tee >(sha256sum | cut -d' ' -f1 > "$H") | gcloud storage cp - "$D/$2.tgz" >/dev/null 2>>"$E"
  local s="${PIPESTATUS[*]}"; sleep 2
  local n r; n=$(cat "$H"); r=$(gcloud storage cat "$D/$2.tgz" 2>/dev/null | sha256sum | cut -d' ' -f1)
  if [[ "$s" == "0 0 0" && -n "$n" && "$n" == "$r" ]]; then rm -rf -- "$p" && echo "archived and removed $2 ($(numfmt --to=iec "$(gcloud storage ls -l "$D/$2.tgz" 2>/dev/null | awk 'NR==1{print $1}')" 2>/dev/null) compressed)"
  else echo "KEPT $2: archive check failed ($s) $(tail -1 "$E")"; fi
}
GOLDEN=(); while IFS= read -r g; do GOLDEN+=("$g"); done < <(ls -1t "$G")
echo "golden copies: ${#GOLDEN[@]}; keeping the newest two: ${GOLDEN[0]:-none}, ${GOLDEN[1]:-none}"
for i in "${!GOLDEN[@]}"; do
  [[ $i -lt 2 ]] && continue
  archive "$G" "${GOLDEN[$i]}"
done
for f in "${RELEASES[@]}"; do archive "$V" "$f"; done
echo "after: $(df -h / | tail -1)"
echo 'Clean-up finished. Return the result.'
