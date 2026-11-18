#!/usr/bin/env bash
# Owner-run in Google Cloud Shell. Website only; never connects to an ERP database.
set -euo pipefail
if [[ "$(hostname)" == instance-20261015-185136 ]] || \
   [[ -z "${CLOUD_SHELL:-}" && -z "${DEVSHELL_PROJECT_ID:-}" && "$(hostname)" != *cloudshell* && "$(hostname)" != cs-* ]]; then
  echo 'Run this in Google Cloud Shell, not on the VM or your Mac.' >&2
  exit 1
fi
JAKH_WEB_REF=${1:?Supply the reviewed full commit SHA}
[[ "$JAKH_WEB_REF" =~ ^[0-9a-f]{40}$ ]] || exit 1
JAKH_SOURCE=${JAKH_SOURCE:-"$HOME/jakh-publish-dcwaWA/source"}
test -d "$JAKH_SOURCE/.git"
test "$(df -Pk "$HOME" | awk 'END {print $4}')" -gt 512000
git -C "$JAKH_SOURCE" fetch origin work/website-seo-2026-11-18
git -C "$JAKH_SOURCE" merge-base --is-ancestor "$JAKH_WEB_REF" FETCH_HEAD
JAKH_WEB_RUN=$(mktemp -d "$HOME/jakh-website-r16-XXXXXX")
git clone --quiet --no-checkout "$JAKH_SOURCE" "$JAKH_WEB_RUN/source"
git -C "$JAKH_WEB_RUN/source" checkout --quiet --detach "$JAKH_WEB_REF"
python3 -B "$JAKH_WEB_RUN/source/deploy/release/website_release_r16.py" ship \
  --checkout "$JAKH_WEB_RUN/source" --work "$JAKH_WEB_RUN/shipment"
gcloud compute ssh jame17291@instance-20261015-185136 \
  --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52 \
  --command 'set -eu; umask 077; cd "$HOME/.jakh-releases"; test ! -e website-20261118-r16; mkdir website-20261118-r16; tar -C website-20261118-r16 -xzf -' \
  < "$JAKH_WEB_RUN/shipment/ship.tar.gz"
gcloud compute ssh jame17291@instance-20261015-185136 \
  --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52 \
  --command 'set -eu; R="$HOME/.jakh-releases/website-20261118-r16/source/deploy/release/website_release_r16.py"; sudo python3 -B "$R" facts; sudo python3 -B "$R" build; sudo python3 -B "$R" cutover'
echo 'R16 command finished. Return the result for outside verification.'
