#!/usr/bin/env bash
set -euo pipefail
git -C "$HOME/jakh-publish-dcwaWA/source" fetch origin main
git -C "$HOME/jakh-publish-dcwaWA/source" show 2035dec4f0ef2aa418cd2787f602002325f3c17c:deploy/release/run_private_preview_readability.sh | bash -s -- 2035dec4f0ef2aa418cd2787f602002325f3c17c
