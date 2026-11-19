"""Fixed dummy-image build inputs; no network calls or source packaging."""
import base64
import hashlib
import json
from pathlib import Path
import runpy

LAUNCHER_SHA256 = 'aea35ce388d2653ee83a6749c615d27041e4e9bcb29b7d18d7af2fdd45a941b1'
BASE = 'python:3.12.14-slim-bookworm@sha256:392307d22300de8b5986851a12d9176dfc0fc073e65bf6523ebd7dcbeb23564e'
DOCKERFILE = f'''FROM {BASE}
WORKDIR /opt/protection
COPY --chmod=0444 launcher.py settings.json fixture.encrypted /opt/protection/
USER 65532:65532
ENTRYPOINT ["/usr/local/bin/python3", "-I", "-B", "/opt/protection/launcher.py"]
CMD []
LABEL tee.launch_policy.allow_cmd_override="false"
LABEL tee.launch_policy.allow_capabilities="false"
LABEL tee.launch_policy.allow_env_override=""
LABEL tee.launch_policy.allow_mount_destinations=""
LABEL tee.launch_policy.monitoring_memory_allow="never"
LABEL tee.launch_policy.nonroot_container="nonrootonly"
LABEL tee.launch_policy.log_redirect="always"
'''
IGNORE = '*\n!Dockerfile\n!.dockerignore\n!launcher.py\n!settings.json\n!fixture.encrypted\n'


def prepare(image):
    image = Path(image)
    launcher = image / 'launcher.py'
    if launcher.is_symlink() or hashlib.sha256(launcher.read_bytes()).hexdigest() != LAUNCHER_SHA256:
        raise SystemExit('STOP: launcher fingerprint mismatch.')
    # Fixed reviewed public file only; __main__ does not execute on run_path.
    code = runpy.run_path(str(launcher))
    settings = {'schema': 1, 'purpose': code['PURPOSE'], 'key': code['KEY'],
                'provider': code['PROVIDER'], 'payload_sha256': code['FIXTURE_SHA256'],
                'aad': base64.b64encode(b'jakh-public-fixture-v1:973623904233').decode(),
                'expected_result': 47}
    files = {'settings.json': json.dumps(settings, indent=2) + '\n',
             'Dockerfile': DOCKERFILE, '.dockerignore': IGNORE}
    for name, content in files.items():
        target = image / name
        if target.is_symlink():
            raise SystemExit('STOP: unexpected symbolic link.')
        if target.exists():
            if target.read_text() != content:
                raise SystemExit('STOP: existing build file differs; nothing overwritten.')
        else:
            with target.open('x') as stream:
                stream.write(content)
    print('Image instructions prepared; launcher fingerprint verified.')
    print('Encryption and the protected-server test are still pending.')


if __name__ == '__main__':
    prepare(Path.home() / 'jakh-protection-fixture-261119' / 'image')
