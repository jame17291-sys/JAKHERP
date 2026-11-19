#!/usr/bin/env bash
# Startup guard only: absent attestation token is not hostile-owner extraction proof.
set -euo pipefail
if [ "$(hostname)" = "instance-20261015-185136" ]; then
  echo "STOP: use Cloud Shell, not the live server."
  exit 1
fi
docker run --rm -i \
  --network=none --read-only --cap-drop=ALL \
  --security-opt=no-new-privileges --pids-limit=64 --memory=128m \
  --entrypoint=/usr/local/bin/python3 \
  jakh-protection-fixture:synthetic-v1 -I -B - <<'PY'
import hashlib
import os
from pathlib import Path
import runpy

image = Path('/opt/protection')
if os.getuid() != 65532:
    raise SystemExit('STOP: unexpected container user.')
if {p.name for p in image.iterdir()} != {'launcher.py', 'settings.json', 'fixture.encrypted'}:
    raise SystemExit('STOP: unexpected files in the application directory.')
launcher = image / 'launcher.py'
expected = 'aea35ce388d2653ee83a6749c615d27041e4e9bcb29b7d18d7af2fdd45a941b1'
if hashlib.sha256(launcher.read_bytes()).hexdigest() != expected:
    raise SystemExit('STOP: launcher fingerprint mismatch.')
code = runpy.run_path(str(launcher))
try:
    code['unlock_once']()
except code['Refused'] as error:
    if error.stage != 'launcher_token_unavailable':
        raise SystemExit('STOP: unexpected refusal stage: ' + error.stage)
else:
    raise SystemExit('STOP: unexpectedly unlocked outside the protected runtime.')
print('PASS: nonroot container and expected application files verified.')
print('PASS: launcher refused to unlock without an attestation token.')
print('Hardware and customer-administrator protection remain untested.')
PY
