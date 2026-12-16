#!/usr/bin/env bash
# Website R31 (owner, 15 December 2026): JAKH Enterprises, customer hosting and buyer search titles, on top of the live
# R30 partner release. Run from Cloud Shell with the reviewed full commit SHA, after loading the SSH key into an agent:
#   eval "$(ssh-agent -s)"; ssh-add ~/.ssh/google_compute_engine; bash run_website_r31.sh <sha>
set -euo pipefail
umask 077
revision=${1:?Pass the reviewed full commit SHA}
[[ "$revision" =~ ^[0-9a-f]{40}$ ]] || { echo "STOPPED: pass the full 40-character commit SHA."; exit 2; }
[[ -n "${CLOUD_SHELL:-}${DEVSHELL_PROJECT_ID:-}" || "$(hostname)" == *cloudshell* ]] || { echo "STOPPED: run this in Cloud Shell."; exit 2; }
checkout=${JAKH_SOURCE_CHECKOUT:-"$HOME/jakh-publish-dcwaWA/source"}
branch=work/website-r31-search-hosting-2026-12-15
ssh=(gcloud compute ssh jame17291@instance-20261015-185136 --zone us-central1-a
     --project project-ac4b53c4-ae4e-44ca-a52 --ssh-flag=-oBatchMode=yes)
ssh-add -l >/dev/null 2>&1 || { echo "STOPPED: load the SSH key first: eval \"\$(ssh-agent -s)\"; ssh-add ~/.ssh/google_compute_engine"; exit 2; }

echo "R31 1/4: fetching the reviewed commit ..."
git -C "$checkout" fetch origin "$branch"
git -C "$checkout" merge-base --is-ancestor "$revision" FETCH_HEAD || { echo "STOPPED: $revision is not on $branch."; exit 2; }
run_dir=$(mktemp -d "/tmp/jakh-website-r31-XXXXXX")
git init --quiet "$run_dir/source"
git -C "$run_dir/source" remote add origin "file://$checkout"
git -C "$run_dir/source" fetch --quiet --depth=1 origin "$revision"
git -C "$run_dir/source" checkout --quiet --detach "$revision"

echo "R31 2/4: building and checking the website in Cloud Shell (a few minutes) ..."
python3 -B "$run_dir/source/deploy/release/website_release_r31.py" ship \
  --checkout "$run_dir/source" --work "$run_dir/shipment"

echo "R31 3/4: copying the checked release to the server ..."
"${ssh[@]}" --command 'set -eu; umask 077
  cd "$HOME/.jakh-releases"
  if [ -e website-20261215-r31 ]; then echo "STOPPED: ~/.jakh-releases/website-20261215-r31 already exists on the server. Nothing was changed; return this line."; exit 3; fi
  mkdir website-20261215-r31
  tar -C website-20261215-r31 -xzf -
  echo "Copied."' \
  < "$run_dir/shipment/ship.tar.gz" || { echo "STOPPED at step 3: the copy to the server did not finish. Return this line."; exit 3; }

echo "R31 4/4: checking the live site, building the new image, rehearsing it and switching over (several minutes) ..."
"${ssh[@]}" --command 'set -eu
  R="$HOME/.jakh-releases/website-20261215-r31/source/deploy/release/website_release_r31.py"
  sudo systemd-run --unit=jakh-website-r31 --setenv=SUDO_USER="$USER" --wait --pipe --collect /bin/sh -c "python3 -B \"\$0\" facts && python3 -B \"\$0\" build && python3 -B \"\$0\" cutover" "$R"' \
  || { echo "STOPPED at step 4. Return the lines above. The live site stays as it was unless the cut-over reported otherwise."; exit 4; }
echo "R31 command finished."
