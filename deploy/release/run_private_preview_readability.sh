#!/usr/bin/env bash
# Owner-run, small source-only patch for the existing private review copy.
set -euo pipefail
umask 077
if [ "$#" -ne 1 ] || [[ ! "$1" =~ ^[a-f0-9]{40}$ ]]; then
  echo 'Expected the full reviewed source commit.' >&2
  exit 2
fi
JAKH_READABILITY_SOURCE="$1"
JAKH_READABILITY_CHECKOUT="${JAKH_SOURCE_CHECKOUT:-$HOME/jakh-publish-dcwaWA/source}"
JAKH_READABILITY_BUNDLE=$(mktemp)
trap 'rm -f -- "$JAKH_READABILITY_BUNDLE"' EXIT
git -C "$JAKH_READABILITY_CHECKOUT" archive "$JAKH_READABILITY_SOURCE" \
  deploy/release/update_private_preview_readability.py \
  deploy/release/preview_review_access.py deploy/release/demo_r19_rehearsal.py \
  addons/jakh_operations/__manifest__.py addons/jakh_operations/i18n/ar.po \
  addons/jakh_operations/static/src/project_workspace.js \
  addons/jakh_operations/static/src/project_workspace.xml \
  addons/jakh_operations/static/src/project_workspace.scss \
  addons/jakh_operations/static/src/construction_overview.scss \
  addons/jakh_operations/views/operations_views.xml \
  addons/jakh_operations/views/certificate_completion_views.xml \
  addons/jakh_branding/__manifest__.py addons/jakh_branding/i18n/ar.po \
  addons/jakh_branding/static/src/readability.scss \
  addons/jakh_branding/static/src/demo_banner.xml scripts/refine_sales_demo.py > "$JAKH_READABILITY_BUNDLE"
gcloud compute ssh jame17291@instance-20261015-185136 \
  --zone us-central1-a --project project-ac4b53c4-ae4e-44ca-a52 \
  --command "set -eu; umask 077; JAKH_READABILITY_DIR=\$(mktemp -d \"\$HOME/.jakh-releases/readability-source-XXXXXX\"); tar -C \"\$JAKH_READABILITY_DIR\" -xf -; sudo python3 -B \"\$JAKH_READABILITY_DIR/deploy/release/update_private_preview_readability.py\" --checkout \"\$JAKH_READABILITY_DIR\" --source '$JAKH_READABILITY_SOURCE'" \
  < "$JAKH_READABILITY_BUNDLE"
