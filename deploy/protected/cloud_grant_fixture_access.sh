#!/usr/bin/env bash
# One-key federated access only. Ordinary VM service account receives no KMS
# decrypt permission. Owner-only TokenCreator is temporary and scoped to one SA
# to independently test ordinary credentials outside the TEE; remove at cleanup.
set -euo pipefail
if [ "$(hostname)" = "instance-20261015-185136" ]; then
  echo "STOP: use Cloud Shell, not the live server."
  exit 1
fi
python3 - <<'PY'
from datetime import datetime, timezone
if datetime.now(timezone.utc) >= datetime(2026, 11, 20, 10, 30, tzinfo=timezone.utc):
    raise SystemExit('STOP: test window expired; review cleanup first.')
PY
jakh_owner_account="$(gcloud config get-value account 2>/dev/null)"
if [ "$jakh_owner_account" != "jame17291@gmail.com" ]; then
  echo "STOP: unexpected active account."
  exit 1
fi
gcloud services enable iamcredentials.googleapis.com \
  --project=jakh-protection-test-261119
gcloud iam service-accounts add-iam-policy-binding \
  fixture-workload@jakh-protection-test-261119.iam.gserviceaccount.com \
  --project=jakh-protection-test-261119 \
  --member="user:$jakh_owner_account" \
  --role=roles/iam.serviceAccountTokenCreator \
  --condition="expression=request.time < timestamp('2026-11-20T10:30:00Z'),title=jakh-fixture-test-window" \
  --format=none
gcloud kms keys add-iam-policy-binding fixture \
  --keyring=jakh-protection \
  --location=global \
  --project=jakh-protection-keys-261119 \
  --member="principalSet://iam.googleapis.com/projects/862604638262/locations/global/workloadIdentityPools/jakh-protection/attribute.image_digest/sha256:9b2c07a61cf60ff5097bf8bf1f4024b6477e1aae2464d9fb902b9c23a3ed9686" \
  --role=roles/cloudkms.cryptoKeyDecrypter \
  --condition="expression=request.time < timestamp('2026-11-20T10:30:00Z'),title=jakh-fixture-test-window" \
  --format=none
echo "Temporary test permissions prepared. Verification remains disabled; no server started."
