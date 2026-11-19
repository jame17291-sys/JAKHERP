#!/usr/bin/env bash
# Author-side verification placeholder: disabled AND impossible instance ID.
# No key access is granted. Approve the complete policy before enabling it.
set -euo pipefail
if [ "$(hostname)" = "instance-20261015-185136" ]; then
  echo "STOP: use Cloud Shell, not the live server."
  exit 1
fi
gcloud iam workload-identity-pools create jakh-protection \
  --location=global \
  --display-name="JAKH fixture verification" \
  --project=jakh-protection-keys-261119
gcloud iam workload-identity-pools providers create-oidc attestation \
  --workload-identity-pool=jakh-protection \
  --location=global \
  --project=jakh-protection-keys-261119 \
  --issuer-uri=https://confidentialcomputing.googleapis.com \
  --allowed-audiences=https://sts.googleapis.com \
  --attribute-mapping="google.subject='fixture::'+assertion.submods.gce.project_number+'::'+assertion.submods.gce.instance_id,attribute.image_digest=assertion.submods.container.image_digest" \
  --attribute-condition="assertion.submods.gce.instance_id == 'NOT-ENROLLED'" \
  --disabled
gcloud iam workload-identity-pools providers describe attestation \
  --workload-identity-pool=jakh-protection \
  --location=global \
  --project=jakh-protection-keys-261119 \
  --format='yaml(name,disabled,attributeCondition)'
