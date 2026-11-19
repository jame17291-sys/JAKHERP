#!/usr/bin/env bash
# Owner-operated Cloud Shell only; fixed public fixture, never a JAKH ERP build.
set -euo pipefail
if [ "$(hostname)" = "instance-20261015-185136" ]; then
  echo "STOP: use Cloud Shell, not the live server."
  exit 1
fi
python3 - <<'PY'
import hashlib
from pathlib import Path
import runpy

image = Path.home() / 'jakh-protection-fixture-261119' / 'image'
expected = {
    'launcher.py': 'aea35ce388d2653ee83a6749c615d27041e4e9bcb29b7d18d7af2fdd45a941b1',
    'settings.json': '033fff498e6065d92112fa064966ac9eee794205fe1c51f0a5bb562538e52757',
    'Dockerfile': 'e8c33c09bba927dafc38b8d155c9c250388ada56c35112b90d187b99720dd2c1',
    '.dockerignore': '154b79bd467c66d0d70df5901d973a05e04e8d36519588d5922184194cd56ca4',
}
for name, fingerprint in expected.items():
    path = image / name
    if path.is_symlink() or hashlib.sha256(path.read_bytes()).hexdigest() != fingerprint:
        raise SystemExit('STOP: build file fingerprint mismatch: ' + name)
cipher = image / 'fixture.encrypted'
if cipher.is_symlink():
    raise SystemExit('STOP: unexpected encrypted-file symbolic link.')
code = runpy.run_path(str(image / 'launcher.py'))
spec, ciphertext = code['load_settings'](image)
if b'VALUE = 47' in ciphertext:
    raise SystemExit('STOP: dummy plaintext found in encrypted-file location.')
print('Build inputs verified; only approved files can enter the image.')
PY
docker build --platform=linux/amd64 --network=none --pull=false \
  --tag jakh-protection-fixture:synthetic-v1 \
  "$HOME/jakh-protection-fixture-261119/image"
docker image inspect jakh-protection-fixture:synthetic-v1 \
  --format='Image built: {{.Id}}'
