import base64
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from deploy.protected import attested_release, host_key_wrap


class AttestedReleaseTests(unittest.TestCase):
    def test_missing_or_foreign_attestation_never_calls_kms(self):
        ring = 'jakh-erp-host-eval-testabc'
        version, provider = host_key_wrap.authority_for(ring)
        envelope = {'schema':1,'purpose':host_key_wrap.PURPOSE,'key_version':version,
                    'provider':provider,'ciphertext':base64.b64encode(b'x' * 384).decode()}
        with TemporaryDirectory() as path, patch.object(attested_release,'request') as request:
            token = Path(path)/'attestation'
            with self.assertRaisesRegex(attested_release.Refused, 'launcher_token_unavailable'):
                attested_release.open_release_key(b'sealed',envelope,ring,instance_name='jakh-erp-eval-testabc',
                                                  token_path=token)
            request.assert_not_called()
            token.write_text('header.payload.signature')
            request.side_effect = attested_release.Refused('federation_refused',403)
            with self.assertRaisesRegex(attested_release.Refused, 'federation_refused'):
                attested_release.open_release_key(b'sealed',envelope,ring,instance_name='jakh-erp-eval-testabc',
                                                  token_path=token)
            self.assertEqual(request.call_count,1)
            self.assertEqual(request.call_args.args[0],attested_release.STS)

    def test_uses_federated_credential_and_checks_proof_instance(self):
        ring = 'jakh-erp-host-eval-testabc'
        instance = 'jakh-erp-eval-testabc'
        version, provider = host_key_wrap.authority_for(ring)
        envelope = {'schema':1,'purpose':host_key_wrap.PURPOSE,'key_version':version,
                    'provider':provider,'ciphertext':base64.b64encode(b'y' * 384).decode()}
        claims = {'submods':{'gce':{'instance_id':'999','project_number':'973623904233','instance_name':instance}}}
        with TemporaryDirectory() as path, patch.object(attested_release,'request') as request, \
                patch.object(attested_release,'recover_response',return_value=b'z'*32):
            token = Path(path)/'attestation'
            payload = base64.urlsafe_b64encode(json.dumps(claims).encode()).decode().rstrip('=')
            token.write_text('header.'+payload+'.signature')
            response = [{'token_type':'Bearer','access_token':'mock-federated'},{'plaintext':'simulated'}]
            request.side_effect = response
            key, identifier = attested_release.open_release_key(b'sealed',envelope,ring,
                instance_name=instance,token_path=token)
            self.assertEqual((key,identifier),(b'z'*32,'999'))
            self.assertEqual(request.call_args.kwargs,{'token':'mock-federated'})
            self.assertEqual(request.call_args.args[0],attested_release.KMS_PREFIX + version + ':asymmetricDecrypt')
            request.side_effect = response
            with self.assertRaisesRegex(attested_release.Refused,'erp_release_instance_mismatch'):
                attested_release.open_release_key(b'sealed',envelope,ring,
                    instance_name=instance+'-other',token_path=token)
