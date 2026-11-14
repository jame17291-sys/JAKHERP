#!/usr/bin/env bash
set -euo pipefail
if [ "$#" -ne 1 ] || [[ ! "$1" =~ ^[a-f0-9]{40}$ ]]; then
  echo "Expected the full reviewed R31 cleanup commit." >&2; exit 2
fi
JAKH_CLEAN_REF="$1"
JAKH_CLEAN_SOURCE="${JAKH_SOURCE_CHECKOUT:-$HOME/jakh-publish-dcwaWA/source}"
git -C "$JAKH_CLEAN_SOURCE" show "$JAKH_CLEAN_REF:deploy/cleanup/retire_r31_rehearsals.py" |
  gcloud compute ssh jame17291@instance-20261015-185136 \
    --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52 \
    --command '
      set -eu
      umask 077
      JAKH_CLEAN_TOOL=$(mktemp "$HOME/.jakh-releases/r31-retire-tool-XXXXXX.py")
      cat > "$JAKH_CLEAN_TOOL"
      printf "%s  %s\n" "c80a7eab470984461ec1ff51e29013b1794573d6d275d1458f0687d3c6fc9fbc" "$JAKH_CLEAN_TOOL" | sha256sum --check -
      chmod 400 "$JAKH_CLEAN_TOOL"
      JAKH_CLEAN_UNIT="jakh-retired-cleanup-$(date -u +%Y%m%dT%H%M%S)"
      echo "Cleanup service: $JAKH_CLEAN_UNIT"
      echo "Archives are verified before removal; this job survives a Cloud Shell disconnect."
      sudo systemd-run --wait --collect --unit "$JAKH_CLEAN_UNIT" \
        --property=StandardOutput=journal --property=StandardError=journal --property=UMask=0077 \
        /usr/bin/python3 -B "$JAKH_CLEAN_TOOL" &
      JAKH_CLEAN_WAIT=$!
      JAKH_CLEAN_CURSOR=
      while kill -0 "$JAKH_CLEAN_WAIT" 2>/dev/null; do
        if [ -n "$JAKH_CLEAN_CURSOR" ]; then
          JAKH_CLEAN_LOG=$(sudo journalctl -u "$JAKH_CLEAN_UNIT" --after-cursor "$JAKH_CLEAN_CURSOR" --show-cursor --no-pager -o cat) || JAKH_CLEAN_LOG=
        else
          JAKH_CLEAN_LOG=$(sudo journalctl -u "$JAKH_CLEAN_UNIT" --show-cursor --no-pager -o cat) || JAKH_CLEAN_LOG=
        fi
        if [ -n "$JAKH_CLEAN_LOG" ]; then
          printf "%s\n" "$JAKH_CLEAN_LOG" | sed "/^-- cursor: /d"
          JAKH_CLEAN_CURSOR=$(printf "%s\n" "$JAKH_CLEAN_LOG" | sed -n "s/^-- cursor: //p" | tail -n 1)
        fi
        sleep 10
      done
      if wait "$JAKH_CLEAN_WAIT"; then JAKH_CLEAN_STATUS=0; else JAKH_CLEAN_STATUS=1; fi
      sudo journalctl -u "$JAKH_CLEAN_UNIT" -n 100 --no-pager -o cat
      exit "$JAKH_CLEAN_STATUS"
    '
