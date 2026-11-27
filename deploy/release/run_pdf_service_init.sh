#!/usr/bin/env bash
# Owner-run from Google Cloud Shell (never on the VM or the Mac): recreate the live PDF service
# container jakh-pdf-r19 with --init, from the image of the running jakh-demo-r<N>-live app.
# Ships three pinned files from the reviewed commit (SHA-256 checked on the VM) and runs
# deploy/release/pdf_service_init.py in a systemd-run unit, jakh-pdf-init-<UTC time>, streaming
# its journal. Add --plan for every check and the stopped probe only. See
# handover/pdf-service-zombies-2026-11-15/README.md.
set -euo pipefail
umask 077
if [ "$#" -lt 1 ] || [ "$#" -gt 2 ] || [[ ! "$1" =~ ^[a-f0-9]{40}$ ]] || { [ "$#" -eq 2 ] && [ "$2" != --plan ]; }; then
  echo "Expected the full reviewed PDF service init commit (40 hex characters), optionally followed by --plan." >&2; exit 2
fi
if [ "$(hostname)" = instance-20261015-185136 ]; then
  echo "Run this in Google Cloud Shell, not on the VM." >&2; exit 2
fi
JAKH_PDF_REF="$1"
JAKH_PDF_MODE="${2:-}"
JAKH_PDF_CHECKOUT="${JAKH_SOURCE_CHECKOUT:-$HOME/jakh-publish-dcwaWA/source}"
test "$(git -C "$JAKH_PDF_CHECKOUT" cat-file -t "$JAKH_PDF_REF")" = commit
JAKH_PDF_BUNDLE=$(mktemp)
trap 'rm -f "$JAKH_PDF_BUNDLE"' EXIT
git -C "$JAKH_PDF_CHECKOUT" archive "$JAKH_PDF_REF" \
  deploy/pdf/chromium-seccomp.json \
  deploy/release/pdf_service_init.py \
  deploy/release/release.py > "$JAKH_PDF_BUNDLE"

gcloud compute ssh jame17291@instance-20261015-185136 \
  --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52 \
  --command '
    set -eu
    umask 077
    JAKH_PDF_TOOLS=$(mktemp -d "$HOME/.jakh-releases/pdf-init-tools-XXXXXX")
    tar -C "$JAKH_PDF_TOOLS" -xf -
    printf "%s  %s\n" \
      "fb22d1de5983a1404396fc412f99d007542428c35b05b5b640b0d21c29452e76" "$JAKH_PDF_TOOLS/deploy/pdf/chromium-seccomp.json" \
      "ee3753ac127084535691377447c1e5d29a13364e818799274af254955566efcb" "$JAKH_PDF_TOOLS/deploy/release/pdf_service_init.py" \
      "73bfe053a83f60afa2b28b8104cc3eb487114a7281110d3424b58bbc9d95519e" "$JAKH_PDF_TOOLS/deploy/release/release.py" \
      | sha256sum --check -
    echo "PDF service init tools: $JAKH_PDF_TOOLS"
    JAKH_PDF_UNIT="jakh-pdf-init-$(date -u +%Y%m%dT%H%M%S)"
    echo "PDF service init unit: $JAKH_PDF_UNIT"
    echo "Progress is recorded in the VM journal; this job survives a Cloud Shell disconnect."
    sudo systemd-run --wait --collect --unit "$JAKH_PDF_UNIT" \
      --property=StandardOutput=journal --property=StandardError=journal \
      /usr/bin/python3 -B "$JAKH_PDF_TOOLS/deploy/release/pdf_service_init.py" \
      --source "'"$JAKH_PDF_REF"'" '"$JAKH_PDF_MODE"' &
    JAKH_PDF_WAIT_PID=$!
    JAKH_PDF_CURSOR=
    while kill -0 "$JAKH_PDF_WAIT_PID" 2>/dev/null; do
      if [ -n "$JAKH_PDF_CURSOR" ]; then
        JAKH_PDF_LOG=$(sudo journalctl -u "$JAKH_PDF_UNIT" --after-cursor "$JAKH_PDF_CURSOR" --show-cursor --no-pager -o cat) || JAKH_PDF_LOG=
      else
        JAKH_PDF_LOG=$(sudo journalctl -u "$JAKH_PDF_UNIT" --show-cursor --no-pager -o cat) || JAKH_PDF_LOG=
      fi
      if [ -n "$JAKH_PDF_LOG" ]; then
        printf "%s\n" "$JAKH_PDF_LOG" | sed "/^-- cursor: /d"
        JAKH_PDF_CURSOR=$(printf "%s\n" "$JAKH_PDF_LOG" | sed -n "s/^-- cursor: //p" | tail -n 1)
      fi
      sleep 5
    done
    if wait "$JAKH_PDF_WAIT_PID"; then
      JAKH_PDF_STATUS=0
    else
      JAKH_PDF_STATUS=$?
    fi
    sudo journalctl -u "$JAKH_PDF_UNIT" -n 40 --no-pager -o cat
    exit "$JAKH_PDF_STATUS"
  ' < "$JAKH_PDF_BUNDLE"
