# Run in Google Cloud Shell, not on the live VM.
(
  set -euo pipefail
  cd "$HOME/jakh-publish-dcwaWA/source"
  git fetch origin main
  JAKH_BUILD_HELPER=$(mktemp)
  git show FETCH_HEAD:deploy/release/build_demo_candidate.py > "$JAKH_BUILD_HELPER"
  printf '%s  %s\n' 'c66200d225feab67045087c9883e9db7448694980159080692b676352f10af61' "$JAKH_BUILD_HELPER" | sha256sum --check -
  docker builder prune --all --force
  python3 -B "$JAKH_BUILD_HELPER" --checkout "$PWD" --work-parent "$HOME"
)
