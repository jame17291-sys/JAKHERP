#!/usr/bin/env bash
# Owner-run: matched checkpoints, isolated rehearsal and guarded R26 update.
# Do not start another copy after a Cloud Shell disconnect.
(
  set -euo pipefail
  JAKH_FIX_REF=a1a76219e11dbf47fba43cb00698c4c3f9b772a8
  JAKH_SOURCE="$HOME/jakh-publish-dcwaWA/source"
  git -C "$JAKH_SOURCE" fetch origin main
  git -C "$JAKH_SOURCE" show "$JAKH_FIX_REF:deploy/release/run_public_table_visibility.sh" | bash -s -- "$JAKH_FIX_REF"
)
