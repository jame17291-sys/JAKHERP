#!/usr/bin/env bash
# Logging prerequisites only. No VM, log sink, ERP source or customer data.
# Do not treat customer-project LogWriter output as sole attestation proof:
# before another hardware test, enable/verify author-side KMS DATA_READ audit
# evidence and require the expected federated subject's successful Decrypt.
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
gcloud services enable logging.googleapis.com \
  --project=jakh-protection-test-261119
gcloud services enable logging.googleapis.com \
  --project=jakh-protection-keys-261119
gcloud projects add-iam-policy-binding jakh-protection-test-261119 \
  --member="serviceAccount:fixture-workload@jakh-protection-test-261119.iam.gserviceaccount.com" \
  --role=roles/logging.logWriter \
  --condition="expression=request.time < timestamp('2026-11-20T10:30:00Z'),title=jakh-fixture-test-window" \
  --format=none
echo "Persistent logging prerequisites prepared. No server started."
