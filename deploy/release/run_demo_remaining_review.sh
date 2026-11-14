#!/usr/bin/env bash
set -euo pipefail
if [ "$#" -ne 1 ] || [[ ! "$1" =~ ^[a-f0-9]{40}$ ]]; then
  echo "Expected the full reviewed private diagnostic commit." >&2; exit 2
fi
JAKH_REVIEW_REF="$1"
JAKH_REVIEW_CHECKOUT="${JAKH_SOURCE_CHECKOUT:-$HOME/jakh-publish-dcwaWA/source}"
git -C "$JAKH_REVIEW_CHECKOUT" archive "$JAKH_REVIEW_REF" \
  deploy/release/rehearse_saved_demo_remaining.py scripts/demo_operational_examples.py |
  gcloud compute ssh jame17291@instance-20261015-185136 \
    --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52 \
    --command '
      set -eu
      umask 077
      JAKH_REVIEW_TOOLS=$(mktemp -d "$HOME/.jakh-releases/remaining-review-tools-XXXXXX")
      tar -C "$JAKH_REVIEW_TOOLS" -xf -
      JAKH_REVIEW_SCRIPT="$JAKH_REVIEW_TOOLS/deploy/release/rehearse_saved_demo_remaining.py"
      printf "%s  %s\n" \
        "61b3f5e9b7f1454623a517d6980050dbc9f86913d9c48a4b21d9ae75ad1276de" "$JAKH_REVIEW_SCRIPT" \
        "dc05a8329efe6e0a72aa159ab30df1c6352af0fbb8c83dbbca2e9da2a65f84d8" "$JAKH_REVIEW_TOOLS/scripts/demo_operational_examples.py" | sha256sum -c -
      chmod 400 "$JAKH_REVIEW_SCRIPT" "$JAKH_REVIEW_TOOLS/scripts/demo_operational_examples.py"
      JAKH_REVIEW_UNIT="jakh-r30-remaining-review-$(date -u +%Y%m%dT%H%M%S)"
      echo "Private diagnostic service: $JAKH_REVIEW_UNIT"
      echo "This tests the reviewed correction on a disposable rehearsal copy; do not launch another copy if disconnected."
      if sudo systemd-run --unit "$JAKH_REVIEW_UNIT" --collect --wait \
        /usr/bin/python3 -B "$JAKH_REVIEW_SCRIPT" --source '"$JAKH_REVIEW_REF"'; then
        JAKH_REVIEW_STATUS=0
      else
        JAKH_REVIEW_STATUS=1
      fi
      sudo journalctl -u "$JAKH_REVIEW_UNIT" -n 100 --no-pager -o cat
      exit "$JAKH_REVIEW_STATUS"
    '
