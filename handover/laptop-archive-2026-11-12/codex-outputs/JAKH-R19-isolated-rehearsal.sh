#!/usr/bin/env bash
set -euo pipefail
git -C "$HOME/jakh-publish-dcwaWA/source" fetch origin main
git -C "$HOME/jakh-publish-dcwaWA/source" show 92ab7e283933c600ee1798e4390f49e348ee92ee:deploy/release/run_demo_r19_rehearsal.sh | bash -s -- 92ab7e283933c600ee1798e4390f49e348ee92ee
