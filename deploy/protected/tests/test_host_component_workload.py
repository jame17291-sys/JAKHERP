"""Local STS/KMS substitutes only: these are NOT Google hardware evidence."""
import base64
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

from cryptography.hazmat.primitives import hashes,serialization
from cryptography.hazmat.primitives.asymmetric import padding,rsa
from deploy.protected import host_component_workload as workload,host_key_wrap as wrap,host_proof
from deploy.protected.prepare_host_eval import prepare as prepare_bundle
from deploy.protected.prepare_host_image import prepare as prepare_image

ROOT=Path(__file__).resolve().parents[3]


class HostComponentWorkloadTests(unittest.TestCase):
    ring='jakh-erp-host-eval-local-new-ring'

    @classmethod
    def setUpClass(cls):
        (ROOT/'work').mkdir(mode=0o700,exist_ok=True)
        cls.temporary=tempfile.TemporaryDirectory(dir=ROOT/'work')
        cls.root=Path(cls.temporary.name)/'fresh'
        prepare_bundle(ROOT,cls.root)
        cls.private=rsa.generate_private_key(public_exponent=65537,key_size=3072)
        cls.key_version,cls.provider=wrap.authority_for(cls.ring)
        public={'name':cls.key_version,'algorithm':'RSA_DECRYPT_OAEP_3072_SHA256','protectionLevel':'SOFTWARE',
                'pem':cls.private.public_key().public_bytes(serialization.Encoding.PEM,
                    serialization.PublicFormat.SubjectPublicKeyInfo).decode()}
        response=cls.root/'local-test-public-key.json';response.write_text(json.dumps(public))
        wrap.wrap_files(cls.root,response,ring=cls.ring)
        prepare_image(cls.root,ring=cls.ring)
        cls.package=cls.root/'operator-package'
        claims=base64.urlsafe_b64encode(json.dumps({'submods':{'gce':{
            'project_number':'973623904233','instance_id':'123456789'}}}).encode()).decode().rstrip('=')
        cls.token=cls.root/'synthetic-launcher-token';cls.token.write_text('local.'+claims+'.test-signature')

    @classmethod
    def tearDownClass(cls):cls.temporary.cleanup()

    def fake_google(self,url,body,token=None,form=False):
        if url==workload.STS:
            self.assertTrue(form)
            self.assertEqual(body['audience'],self.provider)
            return {'access_token':'local-only-test-access','token_type':'Bearer'}
        self.assertEqual(url,workload.KMS_PREFIX+self.key_version+':asymmetricDecrypt')
        self.assertEqual(token,'local-only-test-access')
        plain=self.private.decrypt(base64.b64decode(body['ciphertext']),padding.OAEP(
            mgf=padding.MGF1(hashes.SHA256()),algorithm=hashes.SHA256(),label=None))
        return {'plaintext':base64.b64encode(plain).decode()}

    def test_real_component_executes_after_mocked_federation_and_wrapped_key_decryption(self):
        with patch.object(workload,'request',side_effect=self.fake_google):
            result=workload.unlock_once(self.package,self.token)
        self.assertEqual(result['event'],'actual_erp_component_unlocked')
        self.assertFalse(result['full_erp_runtime_tested'])
        self.assertFalse(result['customer_erp_accepted'])
        expected=json.loads((self.package/'spec.json').read_text())
        self.assertEqual(result['result_sha256'],expected['expected_result_sha256'])
        proof=result['result_proof']
        scope=host_proof.fields(instance_id='123456789',run_nonce=expected['run_nonce'],
            bundle_sha256=expected['bundle_sha256'],source_commit=result['source_commit'],
            result_sha256=result['result_sha256'],encrypted_python_files=result['encrypted_python_files'])
        self.assertTrue(host_proof.verify((self.root/'author-private/bundle-key.bin').read_bytes(),scope,proof['hmac_sha256']))

    def test_missing_launcher_token_never_uses_metadata_or_network_fallback(self):
        with patch.object(workload,'request') as request:
            with self.assertRaises(workload.Refused) as error:
                workload.unlock_once(self.package,self.root/'missing-token')
            request.assert_not_called()
        self.assertEqual(error.exception.stage,'launcher_token_unavailable')

    def test_changed_image_bundle_is_refused_before_credentials_are_requested(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'work') as directory:
            copy=Path(directory)/'operator'
            shutil.copytree(self.package,copy)
            with (copy/'erp.bundle.json').open('ab') as stream:stream.write(b' ')
            with patch.object(workload,'request') as request,self.assertRaises(workload.Refused):
                workload.unlock_once(copy,self.token)
            request.assert_not_called()

    def test_metadata_or_alternate_endpoint_is_refused(self):
        with self.assertRaises(workload.Refused) as error:
            workload.request('http://metadata.google.internal/computeMetadata/v1/instance/service-accounts/default/token',{})
        self.assertEqual(error.exception.stage,'unapproved_endpoint')

    def test_another_ring_or_key_version_cannot_replace_the_image_authority(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'work') as directory:
            copy=Path(directory)/'operator'
            shutil.copytree(self.package,copy)
            envelope_file=copy/'wrapped-key.json'
            envelope=json.loads(envelope_file.read_text())
            _,other_provider=wrap.authority_for('jakh-erp-host-eval-local-other-ring')
            for field,value in (('key_version',self.key_version[:-1]+'2'),('provider',other_provider)):
                envelope_file.write_text(json.dumps({**envelope,field:value}))
                with self.subTest(field=field),patch.object(workload,'request') as request,self.assertRaises(workload.Refused):
                    workload.unlock_once(copy,self.token)
                request.assert_not_called()

    def test_public_build_context_has_neither_raw_author_key_nor_private_costing_source(self):
        aes=(self.root/'author-private/bundle-key.bin').read_bytes()
        signer=(self.root/'author-private/signer.bin').read_bytes()
        for path in self.package.rglob('*'):
            if path.is_file():
                raw=path.read_bytes()
                self.assertNotIn(aes,raw)
                self.assertNotIn(signer,raw)
                self.assertNotIn(b'def calculate_estimate(',raw)
