"""In-process fixture-only key broker, not an Internet service.

No raw key response: wrap to a workload-generated ephemeral RSA key, whose
fingerprint is bound into the signed attestation nonce. SQL deletion atomically
consumes the challenge across local processes. Production KMS, distributed
replay/rate controls, endpoint/TLS and operator authorization are NOT provided.
"""
from dataclasses import dataclass, field
import secrets
import sqlite3
import time

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa

from .attestation import GoogleOIDCVerifier, WorkloadPolicy
from .bundle import FIXTURE, PURPOSE, Refused, canonical, decode, digest, encode

CHALLENGE_TTL = 60


def request_binding(challenge, customer, release, manifest, recipient_der):
    """The attested program must generate the recipient key INSIDE its TEE."""
    return digest(canonical({'protocol': 'jakh-fixture-unlock-v1', 'challenge': challenge,
        'customer': customer, 'release': release, 'manifest_sha256': digest(canonical(manifest)),
        'recipient_sha256': digest(recipient_der)}))


class ChallengeStore:
    def __init__(self, path=':memory:'):
        self.db = sqlite3.connect(path, timeout=5)
        self.db.execute('CREATE TABLE IF NOT EXISTS challenges '
                        '(id TEXT PRIMARY KEY, binding TEXT NOT NULL, expires INTEGER NOT NULL)')
        self.db.commit()

    def issue(self, binding):
        now = int(time.time())
        value = secrets.token_urlsafe(32)
        with self.db:
            self.db.execute('DELETE FROM challenges WHERE expires <= ?', (now,))
            if self.db.execute('SELECT count(*) FROM challenges').fetchone()[0] >= 128:
                raise Refused('challenge_capacity')
            self.db.execute('INSERT INTO challenges VALUES (?, ?, ?)', (value, binding, now + CHALLENGE_TTL))
        return value

    def consume(self, value, binding):
        with self.db:
            result = self.db.execute('DELETE FROM challenges WHERE id = ? AND binding = ? AND expires > ?',
                                     (value, binding, int(time.time())))
        if result.rowcount != 1:
            raise Refused('unknown_expired_or_replayed_challenge')

    def close(self):
        self.db.close()


@dataclass(frozen=True)
class FixtureGrant:
    policy: WorkloadPolicy
    manifest: dict
    key: bytes = field(repr=False)
    active: bool = True

    def __post_init__(self):
        if (self.manifest.get('purpose') != PURPOSE or self.manifest.get('payload_sha256') != digest(FIXTURE)
                or self.manifest.get('customer') != self.policy.customer
                or self.manifest.get('release') != self.policy.release
                or self.manifest.get('bootstrap_digest') != self.policy.bootstrap_digest
                or not isinstance(self.key, bytes) or len(self.key) != 32):
            raise Refused('only_synthetic_fixture_grants_supported')


class FixtureBroker:
    def __init__(self, verifier, store, grants):
        if not isinstance(verifier, GoogleOIDCVerifier):
            raise Refused('google_signature_verifier_required')
        self.verifier, self.store = verifier, store
        self.grants = {(g.policy.customer, g.policy.release): g for g in grants}
        if len(self.grants) != len(grants):
            raise Refused('duplicate_grant')

    def _grant(self, customer, release):
        grant = self.grants.get((customer, release))
        if not grant or grant.active is not True:
            raise Refused('release_not_assigned_or_inactive')
        return grant

    def challenge(self, customer, release, recipient_public_der):
        grant = self._grant(customer, release)
        recipient = self._recipient(recipient_public_der)
        binding = digest(canonical({'customer': customer, 'release': release,
            'manifest': grant.manifest, 'recipient': digest(recipient_public_der)}))
        del recipient
        return self.store.issue(binding)

    @staticmethod
    def _recipient(der):
        if not isinstance(der, bytes) or len(der) > 1024:
            raise Refused('invalid_recipient_key')
        try:
            key = serialization.load_der_public_key(der)
        except (ValueError, TypeError):
            raise Refused('invalid_recipient_key') from None
        if not isinstance(key, rsa.RSAPublicKey) or key.key_size not in (3072, 4096) or key.public_numbers().e != 65537:
            raise Refused('invalid_recipient_key')
        return key

    def unlock(self, customer, release, recipient_public_der, challenge, token):
        grant = self._grant(customer, release)
        recipient = self._recipient(recipient_public_der)
        if not isinstance(challenge, str) or len(challenge) != 43:
            raise Refused('invalid_challenge')
        nonce = request_binding(challenge, customer, release, grant.manifest, recipient_public_der)
        self.verifier.verify(token, grant.policy, nonce)
        binding = digest(canonical({'customer': customer, 'release': release,
            'manifest': grant.manifest, 'recipient': digest(recipient_public_der)}))
        wrapped = recipient.encrypt(grant.key, padding.OAEP(mgf=padding.MGF1(hashes.SHA256()),
                                    algorithm=hashes.SHA256(), label=nonce.encode()))
        self.store.consume(challenge, binding)
        return {'schema': 1, 'purpose': PURPOSE, 'wrapped_key': encode(wrapped)}


def unwrap_fixture_key(response, private_key, nonce):
    if not isinstance(response, dict) or set(response) != {'schema', 'purpose', 'wrapped_key'}:
        raise Refused('invalid_wrapped_response')
    if response['schema'] != 1 or response['purpose'] != PURPOSE:
        raise Refused('invalid_wrapped_response')
    try:
        result = private_key.decrypt(decode(response['wrapped_key'], maximum=512),
            padding.OAEP(mgf=padding.MGF1(hashes.SHA256()), algorithm=hashes.SHA256(), label=nonce.encode()))
    except (ValueError, TypeError):
        raise Refused('wrapped_key_authentication_failed') from None
    if len(result) != 32:
        raise Refused('invalid_key_length')
    return result
