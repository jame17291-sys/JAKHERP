#!/usr/bin/env bash
# Owner-run public publication; the remote systemd job survives SSH disconnects.
set -euo pipefail
umask 077
if [ "$#" -ne 1 ] || [[ ! "$1" =~ ^[a-f0-9]{40}$ ]]; then
  echo 'Expected one full reviewed publication source commit.' >&2
  exit 2
fi
JAKH_PUBLIC_REF="$1"
JAKH_PUBLIC_CHECKOUT="${JAKH_SOURCE_CHECKOUT:-$HOME/jakh-publish-dcwaWA/source}"
JAKH_PUBLIC_BUNDLE=$(mktemp)
trap 'rm -f "$JAKH_PUBLIC_BUNDLE"' EXIT
git -C "$JAKH_PUBLIC_CHECKOUT" archive "$JAKH_PUBLIC_REF" \
  deploy/release/publish_public_r19.py deploy/release/cleanup_public_history.py \
  deploy/release/verify_public_r19_candidate.py deploy/release/inspect_public_r19_records.py \
  deploy/release/rehearse_public_r19_recovery.py deploy/release/public_r19_launcher.py \
  deploy/release/release.py deploy/release/demo_r19_rehearsal.py deploy/release/demo_reset.py \
  deploy/offsite/jakh_backup.py deploy/pdf/chromium-seccomp.json > "$JAKH_PUBLIC_BUNDLE"
gcloud compute ssh jame17291@instance-20261015-185136 \
  --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52 \
  --command '
    set -eu
    umask 077
    JAKH_PUBLIC_TOOLS=$(mktemp -d "$HOME/.jakh-releases/r19-public-tools-XXXXXX")
    tar -C "$JAKH_PUBLIC_TOOLS" -xf -
    printf "%s  %s\n" \
      "27e9a01e64203bd47f8c23a46b3d0953be159167e410915f7ab7f3c704b8de9d" "$JAKH_PUBLIC_TOOLS/deploy/release/publish_public_r19.py" \
      "137b42b86a065e074d25653d6c4442802fb7fb25e176e4691b8a058155e249e6" "$JAKH_PUBLIC_TOOLS/deploy/release/cleanup_public_history.py" \
      "12257130c76bbe64555bb0ae483c6863a2c44c1c063c9d20ae54612e1b7dc451" "$JAKH_PUBLIC_TOOLS/deploy/release/verify_public_r19_candidate.py" \
      "85d99e2a2453edf68706123b0f53632fbfaa2c5ac4e63ac2e4b7b667686b9cd2" "$JAKH_PUBLIC_TOOLS/deploy/release/inspect_public_r19_records.py" \
      "fb3bd79ccce57b35be7d610730e3fa81a7e6ee228c0ccb642c5dbea1ebacad05" "$JAKH_PUBLIC_TOOLS/deploy/release/rehearse_public_r19_recovery.py" \
      "78398c5f30bfdd8374e4060ac3e775dd33e8217519fe93a82c0b280c5e7ccc32" "$JAKH_PUBLIC_TOOLS/deploy/release/public_r19_launcher.py" \
      "4389feca8d4f903f75ed69a3c433ee70648e87fd7175a0caa1eadda874327ca5" "$JAKH_PUBLIC_TOOLS/deploy/release/release.py" \
      "da9b10dfb0478832dd651fc4ac9d5e2c9d999cf8887e3b23f2ece261adb48b18" "$JAKH_PUBLIC_TOOLS/deploy/release/demo_r19_rehearsal.py" \
      "0cc793758b3895f2f91bcedd670a28845892da9a9290dd4e70bab38840a749bc" "$JAKH_PUBLIC_TOOLS/deploy/release/demo_reset.py" \
      "665a9ff9c8c7d5a5f0b0813c7cd1c9ec0f4a3c143a5d066a85137dd4b8b6fbf6" "$JAKH_PUBLIC_TOOLS/deploy/offsite/jakh_backup.py" \
      "fb22d1de5983a1404396fc412f99d007542428c35b05b5b640b0d21c29452e76" "$JAKH_PUBLIC_TOOLS/deploy/pdf/chromium-seccomp.json" | sha256sum --check -
    echo "Publication tools: $JAKH_PUBLIC_TOOLS"
    JAKH_PUBLIC_UNIT="jakh-public-r19-$(date -u +%Y%m%dT%H%M%S)"
    echo "Publication service: $JAKH_PUBLIC_UNIT"
    sudo systemd-run --wait --pipe --collect --unit "$JAKH_PUBLIC_UNIT" \
      /usr/bin/python3 -B "$JAKH_PUBLIC_TOOLS/deploy/release/publish_public_r19.py" publish
  ' < "$JAKH_PUBLIC_BUNDLE"
