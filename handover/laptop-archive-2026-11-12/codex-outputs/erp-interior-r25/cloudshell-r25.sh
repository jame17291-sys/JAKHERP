(
  set -euo pipefail
  JAKH_UI_REF=907265e1b1f37f6ab0d7122ccca6fd403b498ffb
  JAKH_SOURCE="$HOME/jakh-publish-dcwaWA/source"
  git -C "$JAKH_SOURCE" fetch origin main
  git -C "$JAKH_SOURCE" show "$JAKH_UI_REF:deploy/release/run_public_interior.sh" | bash -s -- "$JAKH_UI_REF"
)
