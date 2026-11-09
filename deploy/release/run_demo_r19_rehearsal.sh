#!/usr/bin/env bash
# Owner-run Cloud Shell transport for the checked, copy-only R19 rehearsal.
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
  deploy/release/demo_r19_rehearsal.py deploy/release/demo_restore_check.py > "$JAKH_REHEARSAL_BUNDLE"

gcloud compute ssh jame17291@instance-20261015-185136 \
  --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52 \
  --command '
    set -eu
    umask 077
    JAKH_R19_TOOLS=$(mktemp -d "$HOME/.jakh-releases/r19-rehearsal-tools-XXXXXX")
    tar -C "$JAKH_R19_TOOLS" -xf -
    printf "%s  %s\n" \
      "1ffedab7b856873a9734f1bc48f73dea3268710c6ce3d75fd455d8ef689e2fcf" \
      "$JAKH_R19_TOOLS/deploy/release/demo_r19_rehearsal.py" \
      "7378593a2b052f353354fcb8d1a6e9d3c04a3d33d3edfc1ceccc33e38d3687d2" \
      "$JAKH_R19_TOOLS/deploy/release/demo_restore_check.py" | sha256sum --check -
    sudo python3 -B "$JAKH_R19_TOOLS/deploy/release/demo_r19_rehearsal.py"
  ' < "$JAKH_REHEARSAL_BUNDLE"
