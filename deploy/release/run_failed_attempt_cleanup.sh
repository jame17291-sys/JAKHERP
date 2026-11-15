#!/usr/bin/env bash
set -euo pipefail
umask 077
if [ "$#" -ne 1 ] || [[ ! "$1" =~ ^[a-f0-9]{40}$ ]]; then
  echo "Expected the full reviewed failed-attempt cleanup commit." >&2; exit 2
fi
JAKH_FORM_REF="$1"
JAKH_FORM_CHECKOUT="${JAKH_SOURCE_CHECKOUT:-$HOME/jakh-publish-dcwaWA/source}"
JAKH_FORM_BUNDLE=$(mktemp)
trap 'rm -f "$JAKH_FORM_BUNDLE"' EXIT
git -C "$JAKH_FORM_CHECKOUT" archive "$JAKH_FORM_REF" \
  deploy/release/cleanup_failed_r38_r39.py \
  deploy/release/cleanup_public_history.py \
  deploy/release/demo_r19_rehearsal.py \
  deploy/release/rehearse_public_r19_recovery.py \
  deploy/release/release.py \
  deploy/release/tenant_records.py > "$JAKH_FORM_BUNDLE"

gcloud compute ssh jame17291@instance-20261015-185136 \
  --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52 \
  --command '
    set -eu
    umask 077
    JAKH_FORM_TOOLS=$(mktemp -d "$HOME/.jakh-releases/attempt-cleanup-tools-XXXXXX")
    tar -C "$JAKH_FORM_TOOLS" -xf -
    printf "%s  %s\n" \
      "d25b8e7a8d2fbf0eb898a9bc5dee96384c15cba0b9eda4c6137667366446122e" "$JAKH_FORM_TOOLS/deploy/release/cleanup_failed_r38_r39.py" \
      "137b42b86a065e074d25653d6c4442802fb7fb25e176e4691b8a058155e249e6" "$JAKH_FORM_TOOLS/deploy/release/cleanup_public_history.py" \
      "da9b10dfb0478832dd651fc4ac9d5e2c9d999cf8887e3b23f2ece261adb48b18" "$JAKH_FORM_TOOLS/deploy/release/demo_r19_rehearsal.py" \
      "fb3bd79ccce57b35be7d610730e3fa81a7e6ee228c0ccb642c5dbea1ebacad05" "$JAKH_FORM_TOOLS/deploy/release/rehearse_public_r19_recovery.py" \
      "73bfe053a83f60afa2b28b8104cc3eb487114a7281110d3424b58bbc9d95519e" "$JAKH_FORM_TOOLS/deploy/release/release.py" \
      "0cad144a363332e1475bcf54595b6a7154b7426794c6a802fba19fd915b79073" "$JAKH_FORM_TOOLS/deploy/release/tenant_records.py" \
      | sha256sum --check -
    echo "Failed-attempt cleanup tools: $JAKH_FORM_TOOLS"
    echo "Free space before:"; df -h /
    JAKH_FORM_UNIT="jakh-attempt-cleanup-$(date -u +%Y%m%dT%H%M%S)"
    echo "Failed-attempt cleanup service: $JAKH_FORM_UNIT"
    echo "Progress is recorded in the VM journal; this job survives a Cloud Shell disconnect."
    sudo systemd-run --wait --collect --unit "$JAKH_FORM_UNIT" \
      --property=StandardOutput=journal --property=StandardError=journal \
      /usr/bin/python3 -B "$JAKH_FORM_TOOLS/deploy/release/cleanup_failed_r38_r39.py" &
    JAKH_FORM_WAIT_PID=$!
    JAKH_FORM_CURSOR=
    while kill -0 "$JAKH_FORM_WAIT_PID" 2>/dev/null; do
      if [ -n "$JAKH_FORM_CURSOR" ]; then
        JAKH_FORM_LOG=$(sudo journalctl -u "$JAKH_FORM_UNIT" --after-cursor "$JAKH_FORM_CURSOR" --show-cursor --no-pager -o cat) || JAKH_FORM_LOG=
      else
        JAKH_FORM_LOG=$(sudo journalctl -u "$JAKH_FORM_UNIT" --show-cursor --no-pager -o cat) || JAKH_FORM_LOG=
      fi
      if [ -n "$JAKH_FORM_LOG" ]; then
        printf "%s\n" "$JAKH_FORM_LOG" | sed "/^-- cursor: /d"
        JAKH_FORM_CURSOR=$(printf "%s\n" "$JAKH_FORM_LOG" | sed -n "s/^-- cursor: //p" | tail -n 1)
      fi
      sleep 10
    done
    if wait "$JAKH_FORM_WAIT_PID"; then
      JAKH_FORM_STATUS=0
    else
      JAKH_FORM_STATUS=$?
    fi
    sudo journalctl -u "$JAKH_FORM_UNIT" -n 60 --no-pager -o cat
    echo "Free space after:"; df -h /
    exit "$JAKH_FORM_STATUS"
  ' < "$JAKH_FORM_BUNDLE"
