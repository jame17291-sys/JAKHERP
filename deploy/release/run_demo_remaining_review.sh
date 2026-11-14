#!/usr/bin/env bash
set -euo pipefail
if [ "$#" -ne 1 ] || [[ ! "$1" =~ ^[a-f0-9]{40}$ ]]; then
  echo "Expected the full reviewed private diagnostic commit." >&2; exit 2
fi
JAKH_REVIEW_REF="$1"
JAKH_REVIEW_CHECKOUT="${JAKH_SOURCE_CHECKOUT:-$HOME/jakh-publish-dcwaWA/source}"
git -C "$JAKH_REVIEW_CHECKOUT" show "$JAKH_REVIEW_REF:deploy/release/rehearse_saved_demo_remaining.py" |
  gcloud compute ssh jame17291@instance-20261015-185136 \
    --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52 \
    --command '
      set -eu
      umask 077
      JAKH_REVIEW_SCRIPT=$(mktemp "$HOME/.jakh-releases/remaining-review-tool-XXXXXX.py")
      cat > "$JAKH_REVIEW_SCRIPT"
      chmod 400 "$JAKH_REVIEW_SCRIPT"
      printf "%s  %s\n" "dfef246c0b1017f9baa8c2cac45d099fd2ae412122a32f81e56a9f9d8891ebd8" "$JAKH_REVIEW_SCRIPT" | sha256sum -c -
      JAKH_REVIEW_UNIT="jakh-r30-remaining-review-$(date -u +%Y%m%dT%H%M%S)"
      echo "Private diagnostic service: $JAKH_REVIEW_UNIT"
      echo "This inspects a disposable rehearsal copy; do not launch another copy if disconnected."
      if sudo systemd-run --unit "$JAKH_REVIEW_UNIT" --collect --wait \
        /usr/bin/python3 -B "$JAKH_REVIEW_SCRIPT" --source '"$JAKH_REVIEW_REF"'; then
        JAKH_REVIEW_STATUS=0
      else
        JAKH_REVIEW_STATUS=1
      fi
      sudo journalctl -u "$JAKH_REVIEW_UNIT" -n 100 --no-pager -o cat
      exit "$JAKH_REVIEW_STATUS"
    '
