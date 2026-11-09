#!/usr/bin/env bash
# Owner-run Cloud Shell transport for the checked, private R19 browser preview.
set -euo pipefail
umask 077

if [ "$#" -ne 1 ] || [[ ! "$1" =~ ^[a-f0-9]{40}$ ]]; then
  echo "Expected one full reviewed source commit." >&2
  exit 2
fi
JAKH_REHEARSAL_SOURCE="$1"
JAKH_REHEARSAL_CHECKOUT="${JAKH_SOURCE_CHECKOUT:-$HOME/jakh-publish-dcwaWA/source}"
command -v git >/dev/null
command -v gcloud >/dev/null
JAKH_REHEARSAL_BUNDLE=$(mktemp)
trap 'rm -f -- "$JAKH_REHEARSAL_BUNDLE"' EXIT
git -C "$JAKH_REHEARSAL_CHECKOUT" archive "$JAKH_REHEARSAL_SOURCE" \
  deploy/release/demo_r19_rehearsal.py deploy/release/demo_restore_check.py \
  deploy/release/demo_r19_preview.py deploy/release/inspect_demo_rehearsal.py deploy/pdf/chromium-seccomp.json > "$JAKH_REHEARSAL_BUNDLE"

gcloud compute ssh jame17291@instance-20261015-185136 \
  --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52 \
  --command '
    set -eu
    umask 077
    JAKH_R19_TOOLS=$(mktemp -d "$HOME/.jakh-releases/r19-rehearsal-tools-XXXXXX")
    tar -C "$JAKH_R19_TOOLS" -xf -
    printf "%s  %s\n" \
      "da9b10dfb0478832dd651fc4ac9d5e2c9d999cf8887e3b23f2ece261adb48b18" \
      "$JAKH_R19_TOOLS/deploy/release/demo_r19_rehearsal.py" \
      "7378593a2b052f353354fcb8d1a6e9d3c04a3d33d3edfc1ceccc33e38d3687d2" \
      "$JAKH_R19_TOOLS/deploy/release/demo_restore_check.py" | sha256sum --check -
    printf "%s  %s\n" "5a2e724e18320bc20a6791c75db69193ef4d99c318a78998e91e7e635af391f8" "$JAKH_R19_TOOLS/deploy/release/demo_r19_preview.py" | sha256sum --check -
    printf "%s  %s\n" "fb22d1de5983a1404396fc412f99d007542428c35b05b5b640b0d21c29452e76" "$JAKH_R19_TOOLS/deploy/pdf/chromium-seccomp.json" | sha256sum --check -
    printf "%s  %s\n" "bfb23bf1b0127d8b49ea7c007a22e8e4f68e916acd4698740579fb107ef84d5f" "$JAKH_R19_TOOLS/deploy/release/inspect_demo_rehearsal.py" | sha256sum --check -
    sudo python3 -B "$JAKH_R19_TOOLS/deploy/release/demo_r19_preview.py" start
  ' < "$JAKH_REHEARSAL_BUNDLE"
