"""Real crypto with a LOCAL test signing authority, never Google hardware proof.

All keys are generated in memory. Only the JWKS fetch is substituted; JWT
signature verification, AES-GCM, Ed25519 and RSA-OAEP run normally. No token,
private key, raw unlock key or fixture plaintext is written by these tests.
"""
from copy import deepcopy
from dataclasses import replace
import json
import tempfile
import time
from pathlib import Path
import unittest
from unittest.mock import patch

import jwt
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ed25519, rsa

from deploy.protected.attestation import GOOGLE_ISSUER, GOOGLE_JWKS, GoogleOIDCVerifier, WorkloadPolicy
from deploy.protected.broker import (ChallengeStore, FixtureBroker, FixtureGrant,
                                    request_binding, unwrap_fixture_key)
from deploy.protected.bundle import (FIXTURE, PURPOSE, Refused, canonical, decode, digest,
                                    encode, manifest, open_fixture, seal_fixture)


class ProtectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.authority = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        cls.recipient = rsa.generate_private_key(public_exponent=65537, key_size=3072)
        cls.attacker = rsa.generate_private_key(public_exponent=65537, key_size=3072)
        cls.signer = ed25519.Ed25519PrivateKey.generate()
        cls.der = cls.recipient.public_key().public_bytes(
            serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
        cls.attacker_der = cls.attacker.public_key().public_bytes(
            serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
        key = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(cls.authority.public_key()))
        cls.jwks = {'keys': [{**key, 'kid': 'local-test-authority', 'use': 'sig', 'alg': 'RS256'}]}

    def setUp(self):
        self.policy = WorkloadPolicy(customer='synthetic-a', release='fixture-r1',
            project_id='synthetic-customer-a', project_number='123456789012', instance_id='1234567890123456789',
            instance_name='synthetic-fixture-a', zone='test-region1-a',
            service_account='fixture@synthetic-customer-a.iam.gserviceaccount.com',
            bootstrap_digest='sha256:' + digest(b'public-synthetic-bootstrap'),
            audience='https://unlock.example.invalid/fixture', os_versions=('synthetic-test-version',),
            argv=('/fixture-bootstrap',), environment_items=(('PYTHONDONTWRITEBYTECODE', '1'),))
        self.bundle, self.key = seal_fixture(self.policy.customer, self.policy.release,
                                             self.policy.bootstrap_digest, self.signer)
        self.store = ChallengeStore()
        self.addCleanup(self.store.close)
        self.fetch = self.enterContext(patch('jwt.PyJWKClient.fetch_data', return_value=self.jwks))
        self.verifier = GoogleOIDCVerifier()
        self.broker = FixtureBroker(self.verifier, self.store,
                                    [FixtureGrant(self.policy, self.bundle['manifest'], self.key)])
        self.challenge = self.broker.challenge(self.policy.customer, self.policy.release, self.der)
        self.nonce = request_binding(self.challenge, self.policy.customer, self.policy.release,
                                     self.bundle['manifest'], self.der)

    def claims(self):
        now = int(time.time())
        p = self.policy
        return {'iss': GOOGLE_ISSUER, 'aud': p.audience, 'iat': now, 'nbf': now, 'exp': now + 600,
            'eat_nonce': [self.nonce], 'dbgstat': 'disabled-since-boot', 'secboot': True,
            'swname': 'CONFIDENTIAL_SPACE', 'swversion': list(p.os_versions), 'hwmodel': 'GCP_INTEL_TDX',
            'sub': ('https://www.googleapis.com/compute/v1/projects/' + p.project_id
                    + '/zones/' + p.zone + '/instances/' + p.instance_id),
            'google_service_accounts': [p.service_account],
            'submods': {'gce': {'project_id': p.project_id, 'project_number': p.project_number,
                'instance_id': p.instance_id, 'instance_name': p.instance_name, 'zone': p.zone},
                'container': {'image_digest': p.bootstrap_digest, 'args': list(p.argv),
                    'env': dict(p.environment_items),
                    'env_override': {}, 'cmd_override': [], 'restart_policy': p.restart_policy},
                'confidential_space': {'support_attributes': ['USABLE', 'STABLE'],
                    'monitoring_enabled': {'memory': False}}}}

    def sign(self, claims=None, *, key=None, headers=None):
        return jwt.encode(claims or self.claims(), key or self.authority, algorithm='RS256',
                          headers={'kid': 'local-test-authority', **(headers or {})})

    def unlock(self, token=None, **overrides):
        arguments = dict(customer=self.policy.customer, release=self.policy.release,
            recipient_public_der=self.der, challenge=self.challenge, token=token or self.sign())
        arguments.update(overrides)
        return self.broker.unlock(**arguments)

    def test_roundtrip_encrypts_and_only_returns_a_wrapped_key(self):
        response = self.unlock()
        key = unwrap_fixture_key(response, self.recipient, self.nonce)
        self.assertEqual(open_fixture(self.bundle, key, self.signer.public_key(), self.bundle['manifest']), FIXTURE)
        self.assertNotIn(FIXTURE, canonical(self.bundle))
        self.assertNotIn(encode(self.key), canonical(response).decode())
        self.assertEqual(set(response), {'schema', 'purpose', 'wrapped_key'})
        self.assertEqual(self.verifier._keys.uri, GOOGLE_JWKS)
        self.assertTrue(self.fetch.called)

    def test_fresh_keys_and_nonces_make_two_bundles_different(self):
        second, key = seal_fixture(self.policy.customer, self.policy.release,
                                  self.policy.bootstrap_digest, self.signer)
        self.assertNotEqual(key, self.key)
        self.assertNotEqual(second['nonce'], self.bundle['nonce'])
        self.assertNotEqual(second['ciphertext'], self.bundle['ciphertext'])

    def test_modified_ciphertext_manifest_nonce_or_signature_is_refused(self):
        for name in ('ciphertext', 'nonce', 'signature'):
            with self.subTest(name=name):
                changed = deepcopy(self.bundle)
                value = decode(changed[name]); changed[name] = encode(bytes([value[0] ^ 1]) + value[1:])
                with self.assertRaises(Refused):
                    open_fixture(changed, self.key, self.signer.public_key(), self.bundle['manifest'])
        changed = deepcopy(self.bundle); changed['manifest']['customer'] = 'synthetic-b'
        with self.assertRaises(Refused):
            open_fixture(changed, self.key, self.signer.public_key(), self.bundle['manifest'])

    def test_bundle_signed_by_another_release_authority_is_refused(self):
        wrong = ed25519.Ed25519PrivateKey.generate().public_key()
        with self.assertRaisesRegex(Refused, 'invalid_release_signature'):
            open_fixture(self.bundle, self.key, wrong, self.bundle['manifest'])

    def test_malformed_bundles_and_key_debug_representation_are_safe(self):
        for spec in (None, [], 'not-a-manifest'):
            malformed = {**self.bundle, 'manifest': spec}
            with self.subTest(spec=spec), self.assertRaises(Refused):
                open_fixture(malformed, self.key, self.signer.public_key(), self.bundle['manifest'])
        grant = FixtureGrant(self.policy, self.bundle['manifest'], self.key)
        self.assertNotIn(repr(self.key), repr(grant))

    def test_wrong_decryption_key_and_customer_are_refused(self):
        with self.assertRaisesRegex(Refused, 'authentication_failed'):
            open_fixture(self.bundle, bytes(32), self.signer.public_key(), self.bundle['manifest'])
        expected = {**self.bundle['manifest'], 'customer': 'synthetic-b'}
        with self.assertRaisesRegex(Refused, 'target_mismatch'):
            open_fixture(self.bundle, self.key, self.signer.public_key(), expected)

    def test_relay_cannot_decrypt_wrapped_key(self):
        response = self.unlock()
        with self.assertRaisesRegex(Refused, 'authentication_failed'):
            unwrap_fixture_key(response, self.attacker, self.nonce)
        with self.assertRaisesRegex(Refused, 'authentication_failed'):
            unwrap_fixture_key(response, self.recipient, digest(b'another-channel'))

    def test_recipient_key_replacement_invalidates_attested_nonce(self):
        with self.assertRaises(Refused):
            self.unlock(recipient_public_der=self.attacker_der)

    def test_a_token_and_challenge_cannot_be_reused(self):
        token = self.sign(); self.unlock(token)
        with self.assertRaisesRegex(Refused, 'replayed_challenge'):
            self.unlock(token)

    def test_consumption_is_persistent_across_broker_process_connections(self):
        with tempfile.TemporaryDirectory() as directory:
            path = str(Path(directory) / 'challenges.sqlite3')
            first, second = ChallengeStore(path), ChallengeStore(path)
            try:
                challenge = first.issue('context')
                second.consume(challenge, 'context')
                with self.assertRaises(Refused): first.consume(challenge, 'context')
            finally:
                first.close(); second.close()

    def test_concurrent_consumption_has_one_winner(self):
        from concurrent.futures import ThreadPoolExecutor
        with tempfile.TemporaryDirectory() as directory:
            path = str(Path(directory) / 'challenges.sqlite3')
            store = ChallengeStore(path)
            challenge = store.issue('context'); store.close()
            def attempt(_):
                store = ChallengeStore(path)
                try:
                    store.consume(challenge, 'context'); return True
                except Refused:
                    return False
                finally:
                    store.close()
            with ThreadPoolExecutor(max_workers=4) as pool:
                self.assertEqual(list(pool.map(attempt, range(4))).count(True), 1)

    def test_expired_or_unknown_challenge_is_refused(self):
        self.store.db.execute('UPDATE challenges SET expires = 0'); self.store.db.commit()
        with self.assertRaises(Refused): self.unlock()

    def test_failed_authorization_does_not_consume_good_challenge(self):
        changed = self.claims(); changed['dbgstat'] = 'enabled'
        with self.assertRaises(Refused): self.unlock(self.sign(changed))
        self.assertEqual(self.unlock()['purpose'], PURPOSE)

    def test_other_customer_unassigned_release_and_disabled_grant_are_refused(self):
        for changes in ({'customer': 'synthetic-b'}, {'release': 'fixture-r2'}):
            with self.subTest(changes=changes), self.assertRaises(Refused): self.unlock(**changes)
        grant = next(iter(self.broker.grants.values()))
        self.broker.grants[(self.policy.customer, self.policy.release)] = replace(grant, active=False)
        with self.assertRaises(Refused): self.unlock()

    def test_real_application_grant_is_not_supported(self):
        altered = {**self.bundle['manifest'], 'purpose': 'customer-application'}
        with self.assertRaisesRegex(Refused, 'only_synthetic_fixture'):
            FixtureGrant(self.policy, altered, self.key)

    def test_plain_claims_unsigned_hmac_and_forged_signature_are_refused(self):
        tokens = [canonical(self.claims()).decode(), jwt.encode(self.claims(), '', algorithm='none'),
                  jwt.encode(self.claims(), digest(b'local-test-key'), algorithm='HS256'),
                  self.sign(key=self.attacker)]
        for token in tokens:
            with self.subTest(kind=token[:10]), self.assertRaises(Refused): self.unlock(token)

    def test_attacker_controlled_key_or_certificate_headers_are_refused(self):
        for field in ('jku', 'jwk', 'x5u', 'x5c', 'crit'):
            with self.subTest(field=field), self.assertRaises(Refused):
                self.unlock(self.sign(headers={field: 'https://keys.example.invalid'}))

    def test_key_fetch_failure_fails_closed(self):
        self.fetch.side_effect = jwt.PyJWKClientError('offline')
        with self.assertRaisesRegex(Refused, 'unverified_attestation'): self.unlock()

    def test_oversized_and_malformed_tokens_are_refused(self):
        for token in ('x' * (33 * 1024), 'a.b.c', [], {'claims': 'unsigned'}):
            with self.subTest(kind=type(token).__name__), self.assertRaises(Refused):
                self.unlock(token=token or 'a.b.c')

    def test_wrong_issuer_audience_expired_future_and_old_tokens_are_refused(self):
        now = int(time.time())
        changes = [{'iss': 'https://issuer.example.invalid'}, {'aud': 'https://other.example.invalid'},
            {'aud': [self.policy.audience]}, {'exp': now - 30}, {'iat': now + 60},
            {'nbf': now + 60}, {'iat': now - 180}, {'exp': now + 5000}, {'iat': True}]
        for change in changes:
            claims = {**self.claims(), **change}
            with self.subTest(change=change), self.assertRaises(Refused): self.unlock(self.sign(claims))

    def test_missing_security_claims_are_refused(self):
        for field in ('iss', 'aud', 'sub', 'iat', 'nbf', 'exp', 'eat_nonce', 'dbgstat', 'secboot', 'submods'):
            claims = self.claims(); del claims[field]
            with self.subTest(field=field), self.assertRaises(Refused): self.unlock(self.sign(claims))

    def test_wrong_nonce_debug_plain_vm_unsupported_os_and_hardware_are_refused(self):
        cases = [{'eat_nonce': [digest(b'wrong')]}, {'eat_nonce': [self.nonce, 'extra']},
                 {'dbgstat': 'enabled'}, {'secboot': 'true'}, {'swname': 'GCE'},
                 {'swversion': ['old-version']}, {'hwmodel': 'GCP_SHIELDED_VM'},
                 {'hwmodel': 'GCP_AMD_SEV'}]
        for change in cases:
            with self.subTest(change=change), self.assertRaises(Refused):
                self.unlock(self.sign({**self.claims(), **change}))

    def test_project_clone_changed_instance_region_or_service_account_is_refused(self):
        for field in ('project_id', 'project_number', 'instance_id', 'instance_name', 'zone'):
            claims = self.claims(); claims['submods']['gce'][field] = 'another-identity'
            with self.subTest(field=field), self.assertRaises(Refused): self.unlock(self.sign(claims))
        claims = self.claims(); claims['google_service_accounts'] = ['other@synthetic.invalid']
        with self.assertRaises(Refused): self.unlock(self.sign(claims))
        claims = self.claims(); claims['sub'] += '-copy'
        with self.assertRaises(Refused): self.unlock(self.sign(claims))

    def test_modified_image_entrypoint_env_command_restart_or_monitoring_is_refused(self):
        cases = [('image_digest', 'sha256:' + digest(b'another-image')), ('args', ['/bin/sh']),
                 ('env_override', {'PYTHONPATH': '/untrusted'}), ('cmd_override', ['sh']),
                 ('env', {'PYTHONINSPECT': '1'}),
                 ('restart_policy', 'Always')]
        for field, value in cases:
            claims = self.claims(); claims['submods']['container'][field] = value
            with self.subTest(field=field), self.assertRaises(Refused): self.unlock(self.sign(claims))
        for field, value in [('support_attributes', ['EXPERIMENTAL', 'USABLE']),
                             ('support_attributes', ['REVOKED']), ('monitoring_enabled', {'memory': True})]:
            claims = self.claims(); claims['submods']['confidential_space'][field] = value
            with self.subTest(field=field), self.assertRaises(Refused): self.unlock(self.sign(claims))

    def test_weak_wrong_type_or_oversized_recipient_keys_are_refused(self):
        weak = self.authority.public_key().public_bytes(serialization.Encoding.DER,
                                                      serialization.PublicFormat.SubjectPublicKeyInfo)
        other = self.signer.public_key().public_bytes(serialization.Encoding.DER,
                                                     serialization.PublicFormat.SubjectPublicKeyInfo)
        for value in (weak, other, b'invalid', b'x' * 1025):
            with self.subTest(size=len(value)), self.assertRaises(Refused):
                self.broker.challenge(self.policy.customer, self.policy.release, value)

    def test_no_unsigned_claims_adapter_can_be_used_as_the_broker_verifier(self):
        with self.assertRaisesRegex(Refused, 'google_signature_verifier_required'):
            FixtureBroker(lambda token: self.claims(), self.store, [])

    def test_challenge_store_is_bounded_and_rejects_context_swap(self):
        with self.assertRaises(Refused): self.store.consume(self.challenge, 'another-context')
        for _ in range(127): self.store.issue('context')
        with self.assertRaisesRegex(Refused, 'capacity'): self.store.issue('context')


if __name__ == '__main__':
    unittest.main()
