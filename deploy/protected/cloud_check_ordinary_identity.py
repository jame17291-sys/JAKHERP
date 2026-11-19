"""Require an actual, specific KMS IAM denial for ordinary test-SA credentials.

Missing tokens, federation failures, disabled APIs and unrelated HTTP 403 errors
are not passing evidence. Never log bearer tokens, ciphertext or error bodies.
"""
import base64
import json
from pathlib import Path
import subprocess
import urllib.error
import urllib.request

KEY = 'projects/jakh-protection-keys-261119/locations/global/keyRings/jakh-protection/cryptoKeys/fixture'
PERMISSION = 'cloudkms.cryptoKeyVersions.useToDecrypt'
ACCOUNT = 'fixture-workload@jakh-protection-test-261119.iam.gserviceaccount.com'


def specific_denial(status, payload):
    error = payload.get('error', {})
    if status != 403 or error.get('status') != 'PERMISSION_DENIED':
        return False
    metadata_match = any(isinstance(detail, dict)
        and detail.get('reason') == 'IAM_PERMISSION_DENIED'
        and detail.get('metadata', {}).get('permission') == PERMISSION
        for detail in error.get('details', []))
    message = error.get('message', '')
    return metadata_match or (PERMISSION in message and KEY in message)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise SystemExit('STOP: unexpected KMS redirect.')


def main():
    root = Path.home() / 'jakh-protection-fixture-261119'
    ciphertext = (root / 'image/fixture.encrypted').read_bytes()
    if not 1 <= len(ciphertext) <= 8192:
        raise SystemExit('STOP: invalid encrypted fixture.')
    token = subprocess.run(['gcloud', 'auth', 'print-access-token',
        '--impersonate-service-account=' + ACCOUNT, '--project=jakh-protection-test-261119'],
        check=True, stdout=subprocess.PIPE, text=True).stdout.strip()
    if not token or len(token) > 16384 or any(c.isspace() for c in token):
        raise SystemExit('STOP: invalid test-account credential response.')
    body = {'ciphertext': base64.b64encode(ciphertext).decode(),
            'additionalAuthenticatedData': base64.b64encode(b'jakh-public-fixture-v1:973623904233').decode()}
    request = urllib.request.Request('https://cloudkms.googleapis.com/v1/' + KEY + ':decrypt',
        data=json.dumps(body).encode(), headers={'Content-Type': 'application/json',
            'Authorization': 'Bearer ' + token}, method='POST')
    try:
        with urllib.request.build_opener(NoRedirect).open(request, timeout=30):
            raise SystemExit('STOP: ordinary server credentials unexpectedly decrypted the fixture.')
    except urllib.error.HTTPError as error:
        raw = error.read(65537)
        if len(raw) > 65536:
            raise SystemExit('STOP: oversized KMS error response.') from None
        response = json.loads(raw)
        if not specific_denial(error.code, response):
            raise SystemExit('STOP: a different KMS error occurred; denial test is not accepted.') from None
    except (urllib.error.URLError, OSError, ValueError):
        raise SystemExit('STOP: KMS connection/response failure; denial test is not accepted.') from None
    result = {'ordinary_service_account': ACCOUNT, 'specific_kms_use_to_decrypt_iam_denial': True,
              'hardware_or_customer_erp_accepted': False}
    target = root / 'author/ordinary-account-denial.json'
    if target.is_symlink():
        raise SystemExit('STOP: unexpected evidence-file symbolic link.')
    target.write_text(json.dumps(result, indent=2) + '\n')
    print('PASS: ordinary test-server credentials were denied KMS decryption permission.')
    print('No token, key or decrypted content was displayed. No server started.')


if __name__ == '__main__':
    main()
