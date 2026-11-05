#!/usr/bin/env bash
# Run in the owner's Google Cloud Shell after reviewing the acceptance result.
# No real customer or ERP database is provisioned by this OPS-only update.
# Updates OPS CRM only, keeps the preceding image/container and requires its
# existing off-VM backup configuration. No ERP demo cutover is performed.
set -euo pipefail
JAKH_SOURCE_COMMIT=df529dca63b3e3b1b05640058bbf0f5ec7c42881
JAKH_CHECKOUT="$HOME/jakh-publish-dcwaWA/source"
JAKH_REMOTE_RELEASE=/home/jame17291/.jakh-releases/customer-readiness-20261105-df529dc
JAKH_PROJECT=project-ac4b53c4-ae4e-44ca-a52
JAKH_VM=jame17291@instance-20261015-185136
JAKH_ZONE=us-central1-a
umask 077

git -C "$JAKH_CHECKOUT" fetch origin main
test "$(git -C "$JAKH_CHECKOUT" cat-file -t "$JAKH_SOURCE_COMMIT")" = commit
JAKH_SHIPMENT=$(mktemp -d "$HOME/jakh-ops-readiness-XXXXXX")
git -C "$JAKH_CHECKOUT" archive --format=tar --output="$JAKH_SHIPMENT/source.tar" "$JAKH_SOURCE_COMMIT"
sha256sum "$JAKH_SHIPMENT/source.tar"

# A pre-existing release folder stops the command; nothing is overwritten.
gcloud compute ssh "$JAKH_VM" --zone "$JAKH_ZONE" --project "$JAKH_PROJECT"   --command "set -eu; umask 077; mkdir '$JAKH_REMOTE_RELEASE'; mkdir '$JAKH_REMOTE_RELEASE/source'; tar -C '$JAKH_REMOTE_RELEASE/source' -xf -"   < "$JAKH_SHIPMENT/source.tar"

gcloud compute ssh "$JAKH_VM" --zone "$JAKH_ZONE" --project "$JAKH_PROJECT"   --command "sudo python3 -B '$JAKH_REMOTE_RELEASE/source/deploy/release/crm_release.py' plan"
gcloud compute ssh "$JAKH_VM" --zone "$JAKH_ZONE" --project "$JAKH_PROJECT"   --command "sudo python3 -B '$JAKH_REMOTE_RELEASE/source/deploy/release/crm_release.py' update"
gcloud compute ssh "$JAKH_VM" --zone "$JAKH_ZONE" --project "$JAKH_PROJECT"   --command "sudo python3 -B '$JAKH_REMOTE_RELEASE/source/deploy/release/crm_release.py' status"
gcloud compute ssh "$JAKH_VM" --zone "$JAKH_ZONE" --project "$JAKH_PROJECT"   --command "sudo python3 -B '$JAKH_REMOTE_RELEASE/source/deploy/release/crm_release.py' backup"
gcloud compute ssh "$JAKH_VM" --zone "$JAKH_ZONE" --project "$JAKH_PROJECT"   --command "sudo python3 -B '$JAKH_REMOTE_RELEASE/source/deploy/release/crm_release.py' restore-test"
