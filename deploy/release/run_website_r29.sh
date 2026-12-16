#!/usr/bin/env bash
# Deploy the reviewed website-only bilingual ERP typo and wording fix from Cloud Shell after R28.
set -euo pipefail
umask 077
revision=${1:?Pass the reviewed full commit SHA}
[[ "$revision" =~ ^[0-9a-f]{40}$ ]]
[[ -n "${CLOUD_SHELL:-}${DEVSHELL_PROJECT_ID:-}" || "$(hostname)" == *cloudshell* ]]
checkout=${JAKH_SOURCE_CHECKOUT:-"$HOME/jakh-publish-dcwaWA/source"}
branch=work/website-partners-2026-12-03
ssh=(gcloud compute ssh jame17291@instance-20261015-185136 --zone us-central1-a
     --project project-ac4b53c4-ae4e-44ca-a52 --ssh-flag=-oBatchMode=yes)

git -C "$checkout" fetch origin "$branch"
git -C "$checkout" merge-base --is-ancestor "$revision" FETCH_HEAD
run_dir=$(mktemp -d "/tmp/jakh-website-r29-XXXXXX")
git init --quiet "$run_dir/source"
git -C "$run_dir/source" remote add origin "file://$checkout"
git -C "$run_dir/source" fetch --quiet --depth=1 origin "$revision"
git -C "$run_dir/source" checkout --quiet --detach "$revision"
python3 -B "$run_dir/source/deploy/release/website_release_r29.py" ship \
  --checkout "$run_dir/source" --work "$run_dir/shipment"
"${ssh[@]}" --command 'set -eu; umask 077
  cd "$HOME/.jakh-releases"
  mkdir website-20261203-r29
  tar -C website-20261203-r29 -xzf -
  R="$HOME/.jakh-releases/website-20261203-r29/source/deploy/release/website_release_r29.py"
  sudo systemd-run --unit=jakh-website-r29 --setenv=SUDO_USER="$USER" --wait --pipe --collect /bin/sh -c "python3 -B \"\$0\" facts && python3 -B \"\$0\" build && python3 -B \"\$0\" cutover" "$R"' \
  < "$run_dir/shipment/ship.tar.gz"
