#!/usr/bin/env bash
# Owner-operated in Cloud Shell; opens the already-running private review copy.
set -euo pipefail
gcloud compute ssh jame17291@instance-20261015-185136 \
  --zone us-central1-a \
  --project project-ac4b53c4-ae4e-44ca-a52 \
  -- -4 -f -N -L 127.0.0.1:8819:10.81.19.4:8080 \
  -o ExitOnForwardFailure=yes -o ServerAliveInterval=30 -o ServerAliveCountMax=3
printf '\nOpen this preview URL using your Google account:\nhttps://8819-%s\n' "${WEB_HOST:?Run this in Cloud Shell}"
