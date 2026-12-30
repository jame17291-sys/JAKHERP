#!/usr/bin/env bash
# Website R39 (owner, 29 December 2026): Solutions merged into Platform, one Help page, plainer main pages and four counted steps, on top of the live R38 release.
# Run from Cloud Shell with the reviewed full commit SHA (on main):  bash run_website_r39.sh <sha>
# The server is named in ~/.jakh-demo-release/server.env (see server.env.example.sh), never here.
# The SSH passphrase is typed into the prompt once, at the start.
set -euo pipefail
umask 077
revision=${1:?Pass the reviewed full commit SHA}
[[ "$revision" =~ ^[0-9a-f]{40}$ ]] || { echo "STOPPED: pass the full 40-character commit SHA."; exit 2; }
[[ -n "${CLOUD_SHELL:-}${DEVSHELL_PROJECT_ID:-}" || "$(hostname)" == *cloudshell* ]] || { echo "STOPPED: run this in Cloud Shell."; exit 2; }
checkout=${JAKH_SOURCE_CHECKOUT:-"$HOME/jakh-publish-dcwaWA/source"}
branch=main
[[ -d "$checkout/.git" ]] || { echo "STOPPED: no JAKHERP checkout at $checkout; set JAKH_SOURCE_CHECKOUT to one."; exit 2; }
state="$HOME/.jakh-demo-release"
[[ -f "$state/server.env" ]] || { echo "STOPPED: $state/server.env is missing; create it from server.env.example.sh."; exit 2; }
# shellcheck disable=SC1091
source "$state/server.env"
: "${JAKH_DEMO_VM:?}" "${JAKH_DEMO_ZONE:?}" "${JAKH_DEMO_PROJECT:?}"
ctl="$state/ssh-r39"
if ! ssh -S "$ctl" -O check jakh-demo 2>/dev/null; then
  rm -f "$ctl"
  gcloud compute ssh "$JAKH_DEMO_VM" --zone "$JAKH_DEMO_ZONE" --project "$JAKH_DEMO_PROJECT" \
    -- -fNM -S "$ctl" -o ControlPersist=1h -o ServerAliveInterval=30
fi
ssh -S "$ctl" -O check jakh-demo 2>/dev/null || { echo "STOPPED: could not connect to the server. Nothing was changed."; exit 2; }
ssh=(ssh -S "$ctl" -o BatchMode=yes -T jakh-demo)

echo "R39 1/4: fetching the reviewed commit ..."
git -C "$checkout" fetch origin "$branch"
git -C "$checkout" merge-base --is-ancestor "$revision" FETCH_HEAD || { echo "STOPPED: $revision is not on $branch."; exit 2; }
run_dir=$(mktemp -d "/tmp/jakh-website-r39-XXXXXX")
git init --quiet "$run_dir/source"
git -C "$run_dir/source" remote add origin "file://$checkout"
git -C "$run_dir/source" fetch --quiet --depth=1 origin "$revision"
git -C "$run_dir/source" checkout --quiet --detach "$revision"

echo "R39 2/4: building and checking the website in Cloud Shell (a few minutes) ..."
python3 -B "$run_dir/source/deploy/release/website_release_r39.py" ship \
  --checkout "$run_dir/source" --work "$run_dir/shipment"

echo "R39 3/4: copying the checked release to the server ..."
"${ssh[@]}" 'set -eu; umask 077
  cd "$HOME/.jakh-releases"
  if [ -e website-20261230-r39 ]; then echo "STOPPED: ~/.jakh-releases/website-20261230-r39 already exists on the server. Nothing was changed; return this line."; exit 3; fi
  mkdir website-20261230-r39
  tar -C website-20261230-r39 -xzf -
  echo "Copied."' \
  < "$run_dir/shipment/ship.tar.gz" || { echo "STOPPED at step 3: the copy to the server did not finish. Return this line."; exit 3; }

echo "R39 4/4: checking the live site, building the new image, rehearsing it and switching over (several minutes) ..."
"${ssh[@]}" 'set -eu
  R="$HOME/.jakh-releases/website-20261230-r39/source/deploy/release/website_release_r39.py"
  sudo systemd-run --unit=jakh-website-r39 --setenv=SUDO_USER="$USER" --wait --pipe --collect /bin/sh -c "python3 -B \"\$0\" facts && python3 -B \"\$0\" build && python3 -B \"\$0\" cutover" "$R"' \
  || { echo "STOPPED at step 4. Return the lines above. The live site stays as it was unless the cut-over reported otherwise."; exit 4; }
echo "R39 command finished."
