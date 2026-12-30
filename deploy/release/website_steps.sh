#!/usr/bin/env bash
# Show how many visitors opened the tour, played a video, started a form and sent it, by week (website R39).
# Read-only. Run from Cloud Shell:  bash website_steps.sh
# The server is named in ~/.jakh-demo-release/server.env, never here. The SSH passphrase is typed once.
set -euo pipefail
checkout=${JAKH_SOURCE_CHECKOUT:-"$HOME/jakh-publish-dcwaWA/source"}
[[ -d "$checkout/.git" ]] || { echo "STOPPED: no JAKHERP checkout at $checkout; set JAKH_SOURCE_CHECKOUT to one."; exit 2; }
state="$HOME/.jakh-demo-release"
[[ -f "$state/server.env" ]] || { echo "STOPPED: $state/server.env is missing."; exit 2; }
# shellcheck disable=SC1091
source "$state/server.env"
: "${JAKH_DEMO_VM:?}" "${JAKH_DEMO_ZONE:?}" "${JAKH_DEMO_PROJECT:?}"
git -C "$checkout" fetch --quiet origin main
ctl="$state/ssh-steps"
if ! ssh -S "$ctl" -O check jakh-demo 2>/dev/null; then
  rm -f "$ctl"
  gcloud compute ssh "$JAKH_DEMO_VM" --zone "$JAKH_DEMO_ZONE" --project "$JAKH_DEMO_PROJECT" \
    -- -fNM -S "$ctl" -o ControlPersist=10m -o ServerAliveInterval=30
fi
ssh -S "$ctl" -O check jakh-demo 2>/dev/null || { echo "STOPPED: could not connect to the server."; exit 2; }
git -C "$checkout" show FETCH_HEAD:deploy/release/website_steps.py \
  | ssh -S "$ctl" -o BatchMode=yes -T jakh-demo 'sudo python3 -B - show'
