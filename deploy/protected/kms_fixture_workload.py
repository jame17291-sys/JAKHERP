"""Public fixture-only Confidential Space workload; no JAKH ERP business code.

The image contains ciphertext, this public bootstrap and approved metadata only.
Google STS verifies the launcher JWT against an author-owned WIF policy; Cloud
KMS independently enforces the key's IAM. Never use VM metadata-server OAuth
credentials as a fallback, or print tokens, plaintext, keys or remote errors.
This is experimental code, not an accepted customer deployment.
"""
import base64
import hashlib
import json
from pathlib import Path
import time
import urllib.error
import urllib.parse
import urllib.request

PURPOSE = 'synthetic-native-kms-fixture'
AUTHOR_PROJECT = 'jakh-protection-keys-261119'
AUTHOR_NUMBER = '862604638262'
KEY = f'projects/{AUTHOR_PROJECT}/locations/global/keyRings/jakh-protection/cryptoKeys/fixture'
PROVIDER = (f'//iam.googleapis.com/projects/{AUTHOR_NUMBER}/locations/global/'
            'workloadIdentityPools/jakh-protection/providers/attestation')
TOKEN_FILE = Path('/run/container_launcher/attestation_verifier_claims_token')
STS_URL = 'https://sts.googleapis.com/v1/token'
KMS_URL = f'https://cloudkms.googleapis.com/v1/{KEY}:decrypt'
MAX_RESPONSE = 64 * 1024
FIXTURE_SHA256 = '72a667a22184badb444a779d0919c14f5ab93c12e5ae7b4eb0c9604f6ad5e334'


class Refused(Exception):
    def __init__(self, stage, status=None):
        self.stage, self.status = stage, status
        super().__init__(stage)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise Refused('redirect_refused')


def request_json(url, body, *, stage, token=None, form=False):
    if url not in (STS_URL, KMS_URL):
        raise Refused('unapproved_endpoint')
    encoded = urllib.parse.urlencode(body).encode() if form else json.dumps(body).encode()
    headers = {'Content-Type': 'application/x-www-form-urlencoded' if form else 'application/json'}
    if token is not None:
        headers['Authorization'] = 'Bearer ' + token
    request = urllib.request.Request(url, data=encoded, headers=headers, method='POST')
    try:
        with urllib.request.build_opener(NoRedirect).open(request, timeout=15) as response:
            raw = response.read(MAX_RESPONSE + 1)
            if len(raw) > MAX_RESPONSE:
                raise Refused('oversized_response')
            result = json.loads(raw)
            if not isinstance(result, dict):
                raise Refused('invalid_response')
            return result
    except urllib.error.HTTPError as error:
        # Never echo error bodies, which can contain credentials or input data.
        raise Refused(stage, error.code) from None
    except (urllib.error.URLError, OSError, ValueError):
        raise Refused(stage) from None


def load_settings(directory):
    directory = Path(directory)
    try:
        with (directory / 'settings.json').open('rb') as stream:
            raw = stream.read(8193)
        if len(raw) > 8192:
            raise Refused('invalid_settings')
        spec = json.loads(raw)
        if (not isinstance(spec, dict) or set(spec) != {
                'schema', 'purpose', 'key', 'provider', 'payload_sha256', 'aad', 'expected_result'}
                or type(spec['schema']) is not int or spec['schema'] != 1
                or spec['purpose'] != PURPOSE or spec['key'] != KEY or spec['provider'] != PROVIDER
                or type(spec['expected_result']) is not int or spec['expected_result'] != 47
                or not isinstance(spec['payload_sha256'], str)
                or spec['payload_sha256'] != FIXTURE_SHA256
                or not isinstance(spec['aad'], str) or len(spec['aad']) > 2048):
            raise Refused('invalid_settings')
        aad = base64.b64decode(spec['aad'], validate=True)
        expected_aad = b'jakh-public-fixture-v1:973623904233'
        if aad != expected_aad:
            raise Refused('invalid_aad')
        with (directory / 'fixture.encrypted').open('rb') as stream:
            ciphertext = stream.read(8193)
        if not ciphertext or len(ciphertext) > 8192:
            raise Refused('invalid_ciphertext')
    except Refused:
        raise
    except (OSError, TypeError, ValueError):
        raise Refused('invalid_settings') from None
    return spec, ciphertext


def unlock_once(directory='/opt/protection', token_file=TOKEN_FILE):
    spec, ciphertext = load_settings(directory)
    try:
        with Path(token_file).open('r') as stream:
            attestation = stream.read(32769).strip()
        if len(attestation) > 32768 or attestation.count('.') != 2:
            raise Refused('invalid_launcher_token')
    except OSError:
        raise Refused('launcher_token_unavailable') from None
    sts = request_json(STS_URL, {
        'grant_type': 'urn:ietf:params:oauth:grant-type:token-exchange',
        'audience': spec['provider'], 'scope': 'https://www.googleapis.com/auth/cloud-platform',
        'requested_token_type': 'urn:ietf:params:oauth:token-type:access_token',
        'subject_token_type': 'urn:ietf:params:oauth:token-type:jwt', 'subject_token': attestation,
    }, stage='federation_refused', form=True)
    access = sts.get('access_token')
    if (not isinstance(access, str) or not 1 <= len(access) <= 16384
            or any(c.isspace() or ord(c) < 32 for c in access)
            or sts.get('token_type') != 'Bearer'):
        raise Refused('invalid_federated_token')
    response = request_json(KMS_URL, {
        'ciphertext': base64.b64encode(ciphertext).decode(),
        'additionalAuthenticatedData': spec['aad'],
    }, stage='key_decryption_refused', token=access)
    try:
        encoded = response['plaintext']
        if not isinstance(encoded, str) or len(encoded) > 8192:
            raise Refused('invalid_plaintext_response')
        plaintext = base64.b64decode(encoded, validate=True)
    except (KeyError, TypeError, ValueError):
        raise Refused('invalid_plaintext_response') from None
    if hashlib.sha256(plaintext).hexdigest() != spec['payload_sha256']:
        raise Refused('payload_hash_mismatch')
    # Execution is enabled only for the exact public fixture hash burned into
    # the image settings by the fixture-only build procedure. No source path or
    # program arrives from an HTTP request, environment override or VM metadata.
    try:
        values = {}
        exec(compile(plaintext, '<public-protection-fixture>', 'exec'), {'__builtins__': {}}, values)
    except Exception:
        raise Refused('fixture_execution_refused') from None
    if values != {'__doc__': 'Public synthetic fixture; not JAKH ERP code.',
                  'VALUE': spec['expected_result']}:
        raise Refused('fixture_result_mismatch')
    return {'event': 'public_fixture_unlocked', 'synthetic_only': True, 'result': 47,
            'payload_sha256': spec['payload_sha256'], 'customer_erp_accepted': False}


def main():
    # Bounded IAM-propagation/startup retries. VM lifetime must ALSO be capped
    # by the external launcher; process retries are not a billing safeguard.
    deadline = time.monotonic() + 600
    last = Refused('not_started')
    for attempt in range(60):
        try:
            print(json.dumps(unlock_once(), sort_keys=True), flush=True)
            return 0
        except Refused as error:
            last = error
            if error.stage not in {'federation_refused', 'key_decryption_refused', 'launcher_token_unavailable'}:
                break
            if time.monotonic() + 5 >= deadline:
                break
            time.sleep(5)
        except Exception:
            last = Refused('unexpected_failure')
            break
    print(json.dumps({'event': 'public_fixture_refused', 'stage': last.stage,
        'http_status': last.status, 'synthetic_only': True, 'customer_erp_accepted': False}), flush=True)
    return 1


if __name__ == '__main__':
    raise SystemExit(main())
