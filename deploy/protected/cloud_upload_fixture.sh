#!/usr/bin/env bash
# Upload only the owner-built and layer-reviewed public synthetic fixture image.
# amd64-only push omits the BuildKit index/provenance manifest. It is not a
# production signed-release pipeline; record the resulting platform digest.
set -euo pipefail
if [ "$(hostname)" = "instance-20261015-185136" ]; then
  echo "STOP: use Cloud Shell, not the live server."
  exit 1
fi
jakh_fixture_id="$(docker image inspect jakh-protection-fixture:synthetic-v1 --format='{{.Id}}')"
if [ "$jakh_fixture_id" != "sha256:e7ab88030c5beabcc9e857de565bb462b5fed103cf244bf83aeb29ac2f838a91" ]; then
  echo "STOP: local image changed since the reviewed build."
  exit 1
fi
gcloud auth configure-docker us-central1-docker.pkg.dev --quiet
docker tag jakh-protection-fixture:synthetic-v1 \
  us-central1-docker.pkg.dev/jakh-protection-test-261119/jakh-protection/fixture:synthetic-v1
docker push --platform=linux/amd64 \
  us-central1-docker.pkg.dev/jakh-protection-test-261119/jakh-protection/fixture:synthetic-v1
