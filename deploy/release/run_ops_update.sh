#!/usr/bin/env bash
# Owner-run Google Cloud Shell handoff for a reviewed JAKH CRM (ops.jakh.net) update.
# Same sequence as the 5 November update_ops_readiness.sh that passed live: ship the exact
# commit into a NEW release folder, then crm_release.py plan, update (checked off-VM backup,
# offline candidate on a copy of that backup, schema-safe fallback), status, a fresh backup
# and the restore test of the newest bucket copy. Touches no ERP, website or gateway file.
set -euo pipefail
umask 077
if [ "$#" -ne 1 ] || [[ ! "$1" =~ ^[a-f0-9]{40}$ ]]; then
  echo "Expected the full reviewed OPS update commit (40 hex characters)." >&2; exit 2
fi
if [ "$(hostname)" = instance-20261015-185136 ]; then
  echo "Run this in Google Cloud Shell, not on the VM." >&2; exit 2
fi
JAKH_OPS_REF="$1"
JAKH_OPS_BRANCH="${JAKH_OPS_BRANCH:-work/demo-readiness-2026-11-14}"
JAKH_CHECKOUT="${JAKH_SOURCE_CHECKOUT:-$HOME/jakh-publish-dcwaWA/source}"
JAKH_REMOTE_RELEASE=".jakh-releases/ops-update-${JAKH_OPS_REF:0:12}"
JAKH_PROJECT=project-ac4b53c4-ae4e-44ca-a52
JAKH_VM=jame17291@instance-20261015-185136
JAKH_ZONE=us-central1-a

git -C "$JAKH_CHECKOUT" fetch origin "$JAKH_OPS_BRANCH"
test "$(git -C "$JAKH_CHECKOUT" cat-file -t "$JAKH_OPS_REF")" = commit
git -C "$JAKH_CHECKOUT" merge-base --is-ancestor "$JAKH_OPS_REF" FETCH_HEAD
JAKH_SHIPMENT=$(mktemp -d "$HOME/jakh-ops-update-XXXXXX")
trap 'rm -rf "$JAKH_SHIPMENT"' EXIT
git -C "$JAKH_CHECKOUT" archive --format=tar --output="$JAKH_SHIPMENT/source.tar" "$JAKH_OPS_REF"
sha256sum "$JAKH_SHIPMENT/source.tar"

# An existing release folder stops here; nothing is overwritten.
gcloud compute ssh "$JAKH_VM" --zone "$JAKH_ZONE" --project "$JAKH_PROJECT" \
  --command "set -eu; umask 077; mkdir '$JAKH_REMOTE_RELEASE'; mkdir '$JAKH_REMOTE_RELEASE/source'; tar -C '$JAKH_REMOTE_RELEASE/source' -xf -" \
  < "$JAKH_SHIPMENT/source.tar"

# One SSH session for the ordered stages. A failed offline preflight stops before live OPS is touched.
gcloud compute ssh "$JAKH_VM" --zone "$JAKH_ZONE" --project "$JAKH_PROJECT" \
  --command "set -eu; for JAKH_STAGE in plan update status backup restore-test; do echo \"== crm_release.py \$JAKH_STAGE\"; sudo python3 -B '$JAKH_REMOTE_RELEASE/source/deploy/release/crm_release.py' \"\$JAKH_STAGE\"; done"
