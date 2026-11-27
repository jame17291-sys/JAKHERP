#!/usr/bin/env bash
# VM only, as root (run through systemd-run by the owner command). ERP part of the 27 November 2026 clean-up.
# Owner: "Yes, clean the server", then "Yes, prepare it" for the ERP images.
# Removes STOPPED, superseded ERP demo containers (earlier R47 attempts of 23-26 November, the failed R47
# first-install attempts, and the R40-R42 demos), then the images no remaining container uses.
# Kept: the live R47 document-control demo and its two newest rollback points (onboarding, project-company),
# the stopped R43 demo (last release before R47) and its image, every running container, the fresh-* test
# runs, the PDF, CRM and access-presets services, every volume and every release folder.
# Each container must still be stopped and still run the image observed on 27 November, otherwise it is kept.
set -uo pipefail
stop() { echo "STOPPED before any change: $1"; exit 1; }
[[ "$(hostname)" == instance-20261015-185136 ]] || stop 'this runs only on the JAKH server.'
[[ $EUID -eq 0 ]] || stop 'it needs sudo.'
LIVE=jakh-demo-r47-document-control-live
[[ "$(docker inspect -f '{{.State.Running}} {{.Image}}' "$LIVE" 2>/dev/null)" == "true sha256:e91d4725ef6a"* ]] \
  || stop "the live demo is no longer $LIVE on image e91d4725ef6a; return this line."
# name|short image id observed on 27 November 2026
REMOVE=(
  jakh-demo-r47-language-fast-live\|44e4da682af4      jakh-demo-r47-language-recovery-live\|1a597308e10e
  jakh-demo-r47-localized-menus-live\|df38e0dce26e    jakh-demo-r47-language-navigation-live\|0092adbdb42f
  jakh-demo-r47-language-switch-live\|ca1de474ec07    jakh-demo-r47-designer-renderer-live\|9012039d12c8
  jakh-demo-r47-pdf-audit-live\|086de5473e20          jakh-demo-r47-inspection-filenames-live\|44669533a737
  jakh-demo-r47-mar-filename-live\|699cb90434f3       jakh-demo-r47-forms-live\|7d46f43cd301
  jakh-demo-r47-live\|9d58b1fff714                    jakh-r47-existing-20261123-app\|9d58b1fff714
  jakh-r47-existing-20261123-app-wps-fields-failed\|9d8ff0615f78
  jakh-r47-existing-20261123-app-private-proxy-failed\|9d8ff0615f78
  jakh-r47-existing-20261123-app-schema-contract-failed\|9d8ff0615f78
  jakh-r47-existing-20261123-app-initial-start-failed\|9d8ff0615f78
  jakh-r47-existing-20261123-gateway-private-proxy-failed\|970364228b1e
  jakh-r47-existing-20261123-gateway-schema-contract-failed\|970364228b1e
  jakh-r47-existing-20261123-gateway-initial-start-failed\|970364228b1e
  jakh-demo-r42-live\|4c56fc8bfeb0  jakh-demo-r41-live\|60e93816ced8  jakh-demo-r40-live\|0b0533b9f3a5
)
echo "before: $(df -h / | tail -1)"
NAMED=$(grep -rhosE 'jakh-[A-Za-z0-9_.-]+' /etc/systemd/system /etc/cron.d /etc/crontab 2>/dev/null | sort -u)
IDS=()
for item in "${REMOVE[@]}"; do
  name=${item%%|*}; short=${item##*|}
  state=$(docker inspect -f '{{.State.Running}} {{.Image}}' "$name" 2>/dev/null) || { echo "skip $name (not there)"; continue; }
  if [[ "$state" != "false sha256:$short"* ]]; then echo "KEPT $name: running or changed since 27 November"; continue; fi
  if grep -qx -- "$name" <<<"$NAMED"; then echo "KEPT $name: a service or timer names it"; continue; fi
  docker rm "$name" >/dev/null && echo "removed stopped container $name"
  IDS+=("$short")
done
IN_USE=$(docker ps -aq | xargs -r docker inspect -f '{{.Image}}' | sort -u)
for short in $(printf '%s\n' "${IDS[@]}" | sort -u); do
  id=$(docker image inspect -f '{{.Id}}' "$short" 2>/dev/null) || { echo "skip image $short (not there)"; continue; }
  if grep -qx -- "$id" <<<"$IN_USE"; then echo "KEPT image $short: a container still uses it"; continue; fi
  tags=$(docker image inspect -f '{{join .RepoTags " "}}' "$id")
  if [[ -n "$tags" ]]; then docker rmi $tags >/dev/null 2>&1; else docker rmi "$id" >/dev/null 2>&1; fi \
    && echo "removed image $short ($tags)" || echo "KEPT image $short: removal refused"
done
echo "after: $(df -h / | tail -1)"
echo 'Clean-up finished. Return the result.'
