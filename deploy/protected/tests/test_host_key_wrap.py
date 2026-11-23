import base64
import hashlib
import json
import unittest

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding,rsa
from deploy.protected import host_key_wrap as wrap


class HostKeyWrapTests(unittest.TestCase):
    ring='jakh-erp-host-eval-local-wrap-test'

    @classmethod
    def setUpClass(cls):cls.rsa=rsa.generate_private_key(public_exponent=65537,key_size=3072)

    def response(self):
        key=b'K'*32;bundle=b'owned-synthetic-encrypted-bundle'
        value=wrap.make_envelope(key,bundle,self.rsa.public_key(),ring=self.ring)
        plain=self.rsa.decrypt(base64.b64decode(value['ciphertext']),padding.OAEP(
            mgf=padding.MGF1(hashes.SHA256()),algorithm=hashes.SHA256(),label=None))
        return {'plaintext':base64.b64encode(plain).decode()},key,bundle,value

    def test_actual_rsa3072_oaep_roundtrip_recovers_only_matching_bundle_key(self):
        response,key,bundle,envelope=self.response()
        self.assertEqual(wrap.recover_response(response,bundle),key)
        self.assertNotIn(key,wrap.canonical(envelope))
        self.assertEqual(len(base64.b64decode(envelope['ciphertext'])),384)

    def test_key_for_another_bundle_is_refused(self):
        response,_,_,_=self.response()
        with self.assertRaisesRegex(ValueError,'key_envelope_response_refused'):
            wrap.recover_response(response,b'altered-or-other-bundle')

    def test_malformed_wrong_purpose_or_wrong_size_response_is_refused(self):
        response,_,bundle,_=self.response()
        decoded=json.loads(base64.b64decode(response['plaintext']))
        for field,value in [('purpose','other'),('key',base64.b64encode(b'x').decode()),('schema',2)]:
            bad={**decoded,field:value}
            with self.subTest(field=field),self.assertRaises(ValueError):
                wrap.recover_response({'plaintext':base64.b64encode(wrap.canonical(bad)).decode()},bundle)

    def test_wrong_key_type_or_unexpected_strength_is_refused(self):
        with self.assertRaises(ValueError):wrap.make_envelope(b'k'*31,b'bundle',self.rsa.public_key(),ring=self.ring)
        other=rsa.generate_private_key(public_exponent=65537,key_size=2048)
        with self.assertRaises(ValueError):wrap.make_envelope(b'k'*32,b'bundle',other.public_key(),ring=self.ring)

    def test_retired_cloud_key_cannot_be_used_for_a_new_bundle(self):
        with self.assertRaises(ValueError):wrap.authority_for(wrap.RETIRED_RING)
