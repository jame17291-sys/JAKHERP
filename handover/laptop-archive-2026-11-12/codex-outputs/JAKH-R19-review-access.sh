#!/usr/bin/env bash
# Owner-operated in interactive Cloud Shell. No passwords are stored in this file.
set -euo pipefail
JAKH_REVIEW_REF=8e3ef446637a424aa674125e38e48cb168e00e9e
git -C "$HOME/jakh-publish-dcwaWA/source" fetch origin main
JAKH_REVIEW_TOOL=$(mktemp)
trap 'rm -f "$JAKH_REVIEW_TOOL"' EXIT
git -C "$HOME/jakh-publish-dcwaWA/source" show "$JAKH_REVIEW_REF:deploy/release/open_preview_review_access.py" > "$JAKH_REVIEW_TOOL"
python3 "$JAKH_REVIEW_TOOL" --source "$JAKH_REVIEW_REF"
