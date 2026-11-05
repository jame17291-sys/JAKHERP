#!/usr/bin/env bash
# Owner-run Cloud Shell handoff: checked backup, offline candidate preflight,
# guarded OPS update, then off-VM backup and restore verification.
# Preserves the preceding CRM container. Performs no ERP demo replacement.
set -euo pipefail
JAKH_SOURCE_COMMIT=3ef8ddcac3ae422d3a68e96523f55a4c99f77716
JAKH_CHECKOUT="${JAKH_CHECKOUT:-$HOME/jakh-publish-dcwaWA/source}"
JAKH_REMOTE_RELEASE=.jakh-releases/customer-readiness-20261105-3ef8ddc
JAKH_PROJECT=project-ac4b53c4-ae4e-44ca-a52
JAKH_VM=jame17291@instance-20261015-185136
JAKH_ZONE=us-central1-a
umask 077

git -C "$JAKH_CHECKOUT" fetch origin main
test "$(git -C "$JAKH_CHECKOUT" cat-file -t "$JAKH_SOURCE_COMMIT")" = commit
JAKH_SHIPMENT=$(mktemp -d "$HOME/jakh-ops-readiness-r2-XXXXXX")
git -C "$JAKH_CHECKOUT" archive --format=tar --output="$JAKH_SHIPMENT/source.tar" "$JAKH_SOURCE_COMMIT"
sha256sum "$JAKH_SHIPMENT/source.tar"

# Existing release directories stop the command; no source is overwritten.
gcloud compute ssh "$JAKH_VM" --zone "$JAKH_ZONE" --project "$JAKH_PROJECT" \
  --command "set -eu; umask 077; mkdir '$JAKH_REMOTE_RELEASE'; mkdir '$JAKH_REMOTE_RELEASE/source'; tar -C '$JAKH_REMOTE_RELEASE/source' -xf -" \
  < "$JAKH_SHIPMENT/source.tar"

# One SSH session for the ordered operations. A failed preflight stops here
# while the original live CRM continues to run.
gcloud compute ssh "$JAKH_VM" --zone "$JAKH_ZONE" --project "$JAKH_PROJECT" \
  --command "set -eu; for JAKH_STAGE in plan update status backup restore-test; do sudo python3 -B '$JAKH_REMOTE_RELEASE/source/deploy/release/crm_release.py' \"\$JAKH_STAGE\"; done"
