#!/usr/bin/env bash
# Owner-run in Google Cloud Shell, AFTER website R23 is live: turn on the website assistant "Ask JAKH".
# It asks for the Cloudflare Workers AI token without showing it, sends it to the VM over SSH standard input and runs
# website_chat.py set from the R23 release folder (same website image; one private settings file, chat.env).
# Optional first argument: the most questions answered per day (default 30; the free ready answers are not counted).
# To turn the assistant off again: website_chat.py rollback (see the partner programme handover).
set -euo pipefail
if [[ "$(hostname)" == instance-20261015-185136 ]] || \
   [[ -z "${CLOUD_SHELL:-}" && -z "${DEVSHELL_PROJECT_ID:-}" && "$(hostname)" != *cloudshell* && "$(hostname)" != cs-* ]]; then
  echo 'Run this in Google Cloud Shell, not on the VM or your Mac.' >&2
  exit 1
fi
JAKH_LIMIT=${1:-30}
[[ "$JAKH_LIMIT" =~ ^[0-9]{1,4}$ ]] || { echo 'STOPPED before any change: the daily limit must be a number.' >&2; exit 1; }
JAKH_VM=jame17291@instance-20261015-185136
JAKH_SSH=(--zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52)
read -rp 'Cloudflare Account ID: ' JAKH_CF_ACCOUNT
[[ "$JAKH_CF_ACCOUNT" =~ ^[a-f0-9]{32}$ ]] || { echo 'Invalid account ID.' >&2; exit 1; }
read -rp 'Confirm this is Workers Free, with no paid Workers subscription or prepaid AI Gateway credits. Type FREE: ' JAKH_CF_PLAN
[[ "$JAKH_CF_PLAN" == FREE ]] || { echo 'Stopped: free plan verification is required.' >&2; exit 1; }
read -rsp 'Paste the Cloudflare Workers AI token (it is not shown), then press Enter: ' JAKH_CHAT_KEY
echo
[[ "$JAKH_CHAT_KEY" =~ ^[A-Za-z0-9_-]{20,200}$ ]] || { unset JAKH_CHAT_KEY; echo 'STOPPED before any change: that is not an Cloudflare Workers AI token.' >&2; exit 1; }
printf '%s\n' "$JAKH_CHAT_KEY" | gcloud compute ssh "$JAKH_VM" "${JAKH_SSH[@]}" \
  --command "set -eu; sudo python3 -B \"\$HOME/.jakh-releases/website-20261203-r23/source/deploy/release/website_chat.py\" set --daily-limit $JAKH_LIMIT --account-id $JAKH_CF_ACCOUNT --workers-free-confirmed"
unset JAKH_CHAT_KEY
echo 'Assistant step finished. Return the result for outside verification.'
