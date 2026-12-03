#!/usr/bin/env bash
# Owner-run in Google Cloud Shell: the referral partner programme (3 December 2026), in three ordered steps.
#   1. The inbox for website enquiries and OPS notifications (website_inbox.py set; same website image).
#   2. OPS update: partner applications and referrals, keeping the live "ERP Training Library" link
#      (run_ops_update.sh: checked backup, offline candidate, swap, status, backup, restore test).
#   3. Website R23: the partner pages and forms (website_release_r23.py facts, build, cutover).
# Each step stops the whole run on failure, before the next one starts. Never connects to an ERP database.
set -euo pipefail
if [[ "$(hostname)" == instance-20261015-185136 ]] || \
   [[ -z "${CLOUD_SHELL:-}" && -z "${DEVSHELL_PROJECT_ID:-}" && "$(hostname)" != *cloudshell* && "$(hostname)" != cs-* ]]; then
  echo 'Run this in Google Cloud Shell, not on the VM or your Mac.' >&2
  exit 1
fi
stop() { echo "STOPPED before any change: $1" >&2; exit 1; }
JAKH_WEB_REF=${1:?Supply the reviewed full commit SHA}
JAKH_INBOX=${2:?Supply the new inbox address}
[[ "$JAKH_WEB_REF" =~ ^[0-9a-f]{40}$ ]] || stop 'the commit id must be the full 40 characters.'
[[ "$JAKH_INBOX" =~ ^[^@[:space:]\'\"]+@[^@[:space:]\'\"]+\.[A-Za-z]{2,}$ ]] || stop 'the inbox is not an email address.'
JAKH_BRANCH=work/website-partners-2026-12-03
JAKH_SOURCE=${JAKH_SOURCE:-"$HOME/jakh-publish-dcwaWA/source"}
JAKH_VM=jame17291@instance-20261015-185136
JAKH_SSH=(--zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52)
test -d "$JAKH_SOURCE/.git" || stop "the source folder $JAKH_SOURCE is missing."
for JAKH_OLD in "$HOME"/jakh-website-r2[0123]-??????; do
  if [[ -d "$JAKH_OLD" && ! -L "$JAKH_OLD" ]]; then
    echo "Removing an old website build copy: $JAKH_OLD"
    rm -rf -- "$JAKH_OLD" 2>/dev/null || sudo rm -rf -- "$JAKH_OLD" || stop "could not remove $JAKH_OLD. Return this line."
  fi
done
JAKH_FREE_KB=$(df -Pk "$HOME" | awk 'END {print $4}')
[[ "$JAKH_FREE_KB" -gt 512000 ]] || stop "Cloud Shell has only $((JAKH_FREE_KB / 1024)) MB free and 500 MB is needed. Return this line."
git -C "$JAKH_SOURCE" fetch origin "$JAKH_BRANCH"
git -C "$JAKH_SOURCE" merge-base --is-ancestor "$JAKH_WEB_REF" FETCH_HEAD || stop 'that commit id is not on the partner branch.'

# Build and check the website first (nothing on the VM changes if this fails).
JAKH_WEB_RUN=$(mktemp -d "$HOME/jakh-website-r23-XXXXXX")
git clone --quiet --no-checkout "$JAKH_SOURCE" "$JAKH_WEB_RUN/source"
git -C "$JAKH_WEB_RUN/source" checkout --quiet --detach "$JAKH_WEB_REF"
python3 -B "$JAKH_WEB_RUN/source/deploy/release/website_release_r23.py" ship \
  --checkout "$JAKH_WEB_RUN/source" --work "$JAKH_WEB_RUN/shipment"
gcloud compute ssh "$JAKH_VM" "${JAKH_SSH[@]}" \
  --command 'set -eu; umask 077; cd "$HOME/.jakh-releases"; test ! -e website-20261203-r23; mkdir website-20261203-r23; tar -C website-20261203-r23 -xzf -' \
  < "$JAKH_WEB_RUN/shipment/ship.tar.gz"

echo '== 1 of 3: inbox for website enquiries and OPS notifications'
printf '%s\n' "$JAKH_INBOX" | gcloud compute ssh "$JAKH_VM" "${JAKH_SSH[@]}" \
  --command 'set -eu; sudo python3 -B "$HOME/.jakh-releases/website-20261203-r23/source/deploy/release/website_inbox.py" set'

echo '== 2 of 3: OPS update (partner forms; the Training Library link stays)'
JAKH_OPS_BRANCH="$JAKH_BRANCH" JAKH_SOURCE_CHECKOUT="$JAKH_SOURCE" \
  bash "$JAKH_WEB_RUN/source/deploy/release/run_ops_update.sh" "$JAKH_WEB_REF"

echo '== 3 of 3: website R23 (partner programme pages)'
gcloud compute ssh "$JAKH_VM" "${JAKH_SSH[@]}" \
  --command 'set -eu; R="$HOME/.jakh-releases/website-20261203-r23/source/deploy/release/website_release_r23.py"; sudo systemd-run --unit=jakh-website-r23 --setenv=SUDO_USER="$USER" --wait --pipe --collect /bin/sh -c "python3 -B \"\$0\" facts && python3 -B \"\$0\" build && python3 -B \"\$0\" cutover" "$R"'
# As R22 learned: the VM stages run as a service, so a Cloud Shell disconnect cannot stop them halfway
# (read their result with: sudo journalctl -u jakh-website-r23).
echo 'Partner programme command finished. Return the result for outside verification.'
