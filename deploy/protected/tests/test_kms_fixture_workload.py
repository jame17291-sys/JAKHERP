"""Native bootstrap contract tests; no Google connection or hardware evidence."""
import base64
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from deploy.protected import bundle
from deploy.protected import kms_fixture_workload as workload


class NativeFixtureTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name)
        self.spec = {'schema': 1, 'purpose': workload.PURPOSE, 'key': workload.KEY,
                     'provider': workload.PROVIDER, 'payload_sha256': workload.FIXTURE_SHA256,
                     'aad': base64.b64encode(b'jakh-public-fixture-v1:973623904233').decode(),
                     'expected_result': 47}
        self.save()
        (self.path / 'fixture.encrypted').write_bytes(b'synthetic-ciphertext')
        self.token = self.path / 'launcher-token'
        self.token.write_text('synthetic.launcher.token')

    def save(self):
        (self.path / 'settings.json').write_text(json.dumps(self.spec))

    def invoke(self):
        return workload.unlock_once(self.path, self.token)

    def test_only_public_fixture_hash_is_allowed(self):
        self.assertEqual(workload.FIXTURE_SHA256, hashlib.sha256(bundle.FIXTURE).hexdigest())
        self.spec['payload_sha256'] = hashlib.sha256(b'VALUE = 99').hexdigest()
        self.save()
        with self.assertRaisesRegex(workload.Refused, 'invalid_settings'):
            self.invoke()

    def test_fixed_endpoints_reject_redirect_target_before_network(self):
        with patch('urllib.request.build_opener') as network:
            with self.assertRaisesRegex(workload.Refused, 'unapproved_endpoint'):
                workload.request_json('https://example.invalid', {}, stage='test')
            network.assert_not_called()

    def test_success_uses_launcher_federation_and_bound_key(self):
        responses = [{'access_token': 'synthetic-access', 'token_type': 'Bearer'},
                     {'plaintext': base64.b64encode(bundle.FIXTURE).decode()}]
        with patch.object(workload, 'request_json', side_effect=responses) as request:
            result = self.invoke()
        self.assertEqual(result['result'], 47)
        self.assertFalse(result['customer_erp_accepted'])
        first, second = request.call_args_list
        self.assertEqual(first.args[0], workload.STS_URL)
        self.assertEqual(first.args[1]['subject_token'], 'synthetic.launcher.token')
        self.assertEqual(first.args[1]['audience'], workload.PROVIDER)
        self.assertEqual(second.args[0], workload.KMS_URL)
        self.assertEqual(second.args[1]['additionalAuthenticatedData'], self.spec['aad'])

    def test_no_launcher_token_never_falls_back_to_vm_credentials(self):
        self.token.unlink()
        with patch.object(workload, 'request_json') as request:
            with self.assertRaisesRegex(workload.Refused, 'launcher_token_unavailable'):
                self.invoke()
            request.assert_not_called()

    def test_federation_denial_never_attempts_decryption(self):
        with patch.object(workload, 'request_json', side_effect=workload.Refused('federation_refused', 403)) as request:
            with self.assertRaisesRegex(workload.Refused, 'federation_refused'):
                self.invoke()
            self.assertEqual(request.call_count, 1)

    def test_modified_plaintext_never_executes(self):
        responses = [{'access_token': 'synthetic-access', 'token_type': 'Bearer'},
                     {'plaintext': base64.b64encode(b'VALUE = 99').decode()}]
        with patch.object(workload, 'request_json', side_effect=responses):
            with self.assertRaisesRegex(workload.Refused, 'payload_hash_mismatch'):
                self.invoke()

    def test_unapproved_key_and_aad_are_refused(self):
        for field, value in [('key', workload.KEY + '-other'), ('aad', 'b3RoZXI=')]:
            with self.subTest(field=field):
                original = self.spec[field]
                self.spec[field] = value
                self.save()
                with patch.object(workload, 'request_json') as request:
                    with self.assertRaises(workload.Refused):
                        self.invoke()
                    request.assert_not_called()
                self.spec[field] = original


if __name__ == '__main__':
    unittest.main()
