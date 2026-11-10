#!/usr/bin/env bash
set -euo pipefail
umask 077
if [ "$#" -ne 2 ] || [[ ! "$1" =~ ^[a-f0-9]{40}$ ]] || [[ ! "$2" =~ ^[a-f0-9]{12}$ ]]; then
  echo 'Expected reviewed full Git commit and retained recovery token.' >&2
  exit 2
fi
JAKH_REVIEW_REF="$1"
JAKH_REVIEW_TOKEN="$2"
JAKH_REVIEW_CHECKOUT="${JAKH_SOURCE_CHECKOUT:-$HOME/jakh-publish-dcwaWA/source}"
JAKH_REVIEW_BUNDLE=$(mktemp)
trap 'rm -f "$JAKH_REVIEW_BUNDLE"' EXIT
git -C "$JAKH_REVIEW_CHECKOUT" archive "$JAKH_REVIEW_REF" \
  deploy/release/verify_public_r19_candidate.py deploy/release/public_r19_launcher.py deploy/pdf/chromium-seccomp.json \
  deploy/release/inspect_public_r19_records.py deploy/release/rehearse_public_r19_recovery.py \
  deploy/release/release.py deploy/release/demo_r19_rehearsal.py > "$JAKH_REVIEW_BUNDLE"
gcloud compute ssh jame17291@instance-20261015-185136 \
  --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52 \
  --command "JAKH_REVIEW_TOKEN=$JAKH_REVIEW_TOKEN"'
    set -eu
    umask 077
    JAKH_REVIEW_TOOLS=$(mktemp -d "$HOME/.jakh-releases/r19-candidate-tools-XXXXXX")
    tar -C "$JAKH_REVIEW_TOOLS" -xf -
    printf "%s  %s\n" \
      "5946a9ad3a063a72ad25d222dad22b0322aa41decf39b44e562eaffe81fac944" "$JAKH_REVIEW_TOOLS/deploy/release/verify_public_r19_candidate.py" \
      "78398c5f30bfdd8374e4060ac3e775dd33e8217519fe93a82c0b280c5e7ccc32" "$JAKH_REVIEW_TOOLS/deploy/release/public_r19_launcher.py" \
      "85d99e2a2453edf68706123b0f53632fbfaa2c5ac4e63ac2e4b7b667686b9cd2" "$JAKH_REVIEW_TOOLS/deploy/release/inspect_public_r19_records.py" \
      "fb3bd79ccce57b35be7d610730e3fa81a7e6ee228c0ccb642c5dbea1ebacad05" "$JAKH_REVIEW_TOOLS/deploy/release/rehearse_public_r19_recovery.py" \
      "4389feca8d4f903f75ed69a3c433ee70648e87fd7175a0caa1eadda874327ca5" "$JAKH_REVIEW_TOOLS/deploy/release/release.py" \
      "da9b10dfb0478832dd651fc4ac9d5e2c9d999cf8887e3b23f2ece261adb48b18" "$JAKH_REVIEW_TOOLS/deploy/release/demo_r19_rehearsal.py" \
      "fb22d1de5983a1404396fc412f99d007542428c35b05b5b640b0d21c29452e76" "$JAKH_REVIEW_TOOLS/deploy/pdf/chromium-seccomp.json" | sha256sum --check -
    sudo systemd-run --wait --pipe --collect --unit "jakh-r19-candidate-check-$(date -u +%Y%m%dT%H%M%S)" \
      /usr/bin/python3 -B "$JAKH_REVIEW_TOOLS/deploy/release/verify_public_r19_candidate.py" --token "$JAKH_REVIEW_TOKEN"
  ' < "$JAKH_REVIEW_BUNDLE"
