#!/usr/bin/env bash
# Owner, Google Cloud Shell: ship the reviewed server cleanup tool (16 November 2026) to the VM and run one stage.
#   <commit> plan            read-only: what would be archived and removed; ends with PLAN <sha256>
#   <commit> run <sha256>    archive and cloud readback of everything first, then removal; runs as a systemd
#                            unit on the VM, so a Cloud Shell disconnect does not stop it
set -euo pipefail
umask 077
if [ "$#" -lt 2 ] || [[ ! "$1" =~ ^[a-f0-9]{40}$ ]]; then
  echo "Expected: <full reviewed commit> plan | run <PLAN sha256>" >&2; exit 2
fi
JAKH_CLEAN_REF="$1"
JAKH_CLEAN_STAGE="$2"
JAKH_CLEAN_PLAN="${3:-}"
case "$JAKH_CLEAN_STAGE" in
  plan) JAKH_CLEAN_PLAN=none ;;
  run) [[ "$JAKH_CLEAN_PLAN" =~ ^[a-f0-9]{64}$ ]] || { echo "run needs the 64-character PLAN value" >&2; exit 2; } ;;
  *) echo "The stage must be plan or run" >&2; exit 2 ;;
esac
JAKH_CLEAN_SHA=9af8450a2f5da0c62a0a0765869d193addbfbd8d8f5ad711a9ba46c4bf831681
JAKH_CLEAN_CHECKOUT="${JAKH_SOURCE_CHECKOUT:-$HOME/jakh-publish-dcwaWA/source}"
JAKH_CLEAN_FILE=$(mktemp)
trap 'rm -f "$JAKH_CLEAN_FILE"' EXIT
git -C "$JAKH_CLEAN_CHECKOUT" show "$JAKH_CLEAN_REF:deploy/cleanup/server_cleanup_20261116.py" > "$JAKH_CLEAN_FILE"
printf '%s  %s\n' "$JAKH_CLEAN_SHA" "$JAKH_CLEAN_FILE" | sha256sum --check --quiet -

gcloud compute ssh jame17291@instance-20261015-185136 \
  --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52 \
  --command "JAKH_CLEAN_STAGE=$JAKH_CLEAN_STAGE JAKH_CLEAN_PLAN=$JAKH_CLEAN_PLAN JAKH_CLEAN_SHA=$JAKH_CLEAN_SHA; "'
    set -eu
    umask 077
    JAKH_CLEAN_TOOLS=$(mktemp -d "$HOME/.jakh-releases/server-cleanup-tools-XXXXXX")
    JAKH_CLEAN_TOOL="$JAKH_CLEAN_TOOLS/server_cleanup_20261116.py"
    cat > "$JAKH_CLEAN_TOOL"
    printf "%s  %s\n" "$JAKH_CLEAN_SHA" "$JAKH_CLEAN_TOOL" | sha256sum --check --quiet -
    echo "Free space before:"; df -h / | tail -1
    if [ "$JAKH_CLEAN_STAGE" = plan ]; then
      sudo python3 -B "$JAKH_CLEAN_TOOL" plan
      exit
    fi
    JAKH_CLEAN_UNIT="jakh-server-cleanup-$(date -u +%Y%m%dT%H%M%S)"
    echo "Server cleanup service: $JAKH_CLEAN_UNIT"
    echo "Progress is recorded in the VM journal; this job survives a Cloud Shell disconnect."
    sudo systemd-run --wait --collect --unit "$JAKH_CLEAN_UNIT" \
      --property=StandardOutput=journal --property=StandardError=journal \
      --property=Nice=10 --property=IOSchedulingClass=best-effort --property=IOSchedulingPriority=7 \
      /usr/bin/python3 -B "$JAKH_CLEAN_TOOL" run --plan "$JAKH_CLEAN_PLAN" &
    JAKH_CLEAN_WAIT_PID=$!
    JAKH_CLEAN_CURSOR=
    while kill -0 "$JAKH_CLEAN_WAIT_PID" 2>/dev/null; do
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
    if wait "$JAKH_CLEAN_WAIT_PID"; then JAKH_CLEAN_STATUS=0; else JAKH_CLEAN_STATUS=$?; fi
    sudo journalctl -u "$JAKH_CLEAN_UNIT" -n 40 --no-pager -o cat
    echo "Free space after:"; df -h / | tail -1
    exit "$JAKH_CLEAN_STATUS"
  ' < "$JAKH_CLEAN_FILE"
