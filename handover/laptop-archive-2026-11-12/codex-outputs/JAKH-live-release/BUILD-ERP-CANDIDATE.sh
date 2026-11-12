#!/usr/bin/env bash
# Run in the owner's Cloud Shell. Builds only; does not connect to the VM.
(
  set -euo pipefail
  set -o noclobber
  cd "$HOME/jakh-publish-dcwaWA/source"
  git fetch origin main

  JAKH_BUILD_REVISION=1b03edaee80aa7db52b863d3e6d37b417333cec5
  JAKH_BUILD_DIR=$(mktemp -d "$HOME/jakh-demo-build-XXXXXX")
  mkdir "$JAKH_BUILD_DIR/source"
  git archive "$JAKH_BUILD_REVISION" | tar -x -C "$JAKH_BUILD_DIR/source"

  docker build --platform linux/amd64 --progress=plain \
    --label "org.opencontainers.image.revision=$JAKH_BUILD_REVISION" \
    -f "$JAKH_BUILD_DIR/source/deploy/Dockerfile" \
    -t jakh-demo-candidate:20261104-r16c \
    "$JAKH_BUILD_DIR/source" 2>&1 | tee "$JAKH_BUILD_DIR/build.log"

  docker run --rm --network none --user 101:101 --entrypoint python \
    jakh-demo-candidate:20261104-r16c -c \
    'import sys; from pathlib import Path; sys.path.insert(0, "/opt/jakh/scripts"); from build_framework_fork import verify_runtime; manifest, _ = verify_runtime(Path("/opt/jakh-runtime")); import jakh_erp; assert len(manifest["includedModules"]) == 160; print("Verified runtime: 160 modules")'

  JAKH_IMAGE_ARCHIVE="$JAKH_BUILD_DIR/jakh-demo-candidate-r16c.tar.gz"
  docker image save jakh-demo-candidate:20261104-r16c | gzip -1 > "$JAKH_IMAGE_ARCHIVE"
  gzip -t "$JAKH_IMAGE_ARCHIVE"
  sha256sum "$JAKH_IMAGE_ARCHIVE"
  ls -lh "$JAKH_IMAGE_ARCHIVE"

  docker image inspect --format '{{.Id}}' jakh-demo-candidate:20261104-r16c
  printf 'Build folder: %s\n' "$JAKH_BUILD_DIR"
)
