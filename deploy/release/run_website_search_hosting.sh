#!/usr/bin/env bash
# Owner-run in Google Cloud Shell. Website only; never connects to an ERP database.
set -euo pipefail
if [[ "$(hostname)" == instance-20261015-185136 ]] || \
   [[ -z "${CLOUD_SHELL:-}" && -z "${DEVSHELL_PROJECT_ID:-}" && "$(hostname)" != *cloudshell* && "$(hostname)" != cs-* ]]; then
  echo 'Run this in Google Cloud Shell, not on the VM or your Mac.' >&2
  exit 1
fi
stop() { echo "STOPPED before any change: $1" >&2; exit 1; }
JAKH_WEB_REF=${1:?Supply the reviewed full commit SHA}
[[ "$JAKH_WEB_REF" =~ ^[0-9a-f]{40}$ ]] || stop 'the commit id must be the full 40 characters.'
JAKH_SOURCE=${JAKH_SOURCE:-"$HOME/jakh-publish-dcwaWA/source"}
test -d "$JAKH_SOURCE/.git" || stop "the source folder $JAKH_SOURCE is missing."
# Build copies left by this command or by the finished R17 to R22 runs (all live) are rebuildable.
for JAKH_OLD in "$HOME"/jakh-website-r1[789]-?????? "$HOME"/jakh-website-r2[0123]-??????; do
  if [[ -d "$JAKH_OLD" && ! -L "$JAKH_OLD" ]]; then
    echo "Removing an old website build copy: $JAKH_OLD"
    rm -rf -- "$JAKH_OLD" 2>/dev/null || sudo rm -rf -- "$JAKH_OLD" || stop "could not remove $JAKH_OLD. Return this line."
  fi
done
JAKH_FREE_KB=$(df -Pk "$HOME" | awk 'END {print $4}')
[[ "$JAKH_FREE_KB" -gt 512000 ]] || stop "Cloud Shell has only $((JAKH_FREE_KB / 1024)) MB free and 500 MB is needed. Return this line."
git -C "$JAKH_SOURCE" fetch origin work/website-r23-search-hosting-2026-12-15
git -C "$JAKH_SOURCE" merge-base --is-ancestor "$JAKH_WEB_REF" FETCH_HEAD || stop 'that commit id is not on the R23 branch.'
JAKH_WEB_RUN=$(mktemp -d "$HOME/jakh-website-r23-XXXXXX")
git clone --quiet --no-checkout "$JAKH_SOURCE" "$JAKH_WEB_RUN/source"
git -C "$JAKH_WEB_RUN/source" checkout --quiet --detach "$JAKH_WEB_REF"
python3 -B "$JAKH_WEB_RUN/source/deploy/release/website_release_r23.py" ship \
  --checkout "$JAKH_WEB_RUN/source" --work "$JAKH_WEB_RUN/shipment"
gcloud compute ssh jame17291@instance-20261015-185136 \
  --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52 \
  --command 'set -eu; umask 077; cd "$HOME/.jakh-releases"; test ! -e website-20261215-r23; mkdir website-20261215-r23; tar -C website-20261215-r23 -xzf -' \
  < "$JAKH_WEB_RUN/shipment/ship.tar.gz"
gcloud compute ssh jame17291@instance-20261015-185136 \
  --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52 \
  --command 'set -eu; R="$HOME/.jakh-releases/website-20261215-r23/source/deploy/release/website_release_r23.py"; sudo systemd-run --unit=jakh-website-r23 --wait --pipe --collect --setenv=SUDO_USER="$USER" /bin/sh -c "set -eu; python3 -B $R facts; python3 -B $R build; python3 -B $R cutover"'
echo 'R23 command finished. Return the result for outside verification.'
