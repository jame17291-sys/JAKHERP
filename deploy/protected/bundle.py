"""Authenticated encryption/signatures for one fixed, non-business fixture.

There is deliberately no source-path argument, archive extraction, code
execution or function to package actual JAKH addons. Keys stay in process memory
in this prototype; a production build/key service is a separate acceptance gate.
"""
import base64
import hashlib
import json
import os
import re

from cryptography.exceptions import InvalidSignature, InvalidTag
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

PURPOSE = 'synthetic-protection-fixture-only'
FIXTURE = b'"""Public synthetic fixture; not JAKH ERP code."""\nVALUE = 47\n'
NAME = re.compile(r'[a-z][a-z0-9-]{0,62}\Z')
DIGEST = re.compile(r'sha256:[0-9a-f]{64}\Z')
MAX_BUNDLE = 64 * 1024


class Refused(ValueError):
    """Safe reason code, never token, key, customer data or decrypted content."""


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(value).hexdigest()


def encode(value):
    return base64.b64encode(value).decode('ascii')


def decode(value, *, maximum=MAX_BUNDLE):
    if not isinstance(value, str) or len(value) > maximum * 2:
        raise Refused('invalid_encoding')
    try:
        result = base64.b64decode(value, validate=True)
    except (ValueError, TypeError):
        raise Refused('invalid_encoding') from None
    if len(result) > maximum:
        raise Refused('oversized_value')
    return result


def manifest(customer, release, bootstrap_digest):
    if not all(isinstance(n, str) and NAME.fullmatch(n) for n in (customer, release)):
        raise Refused('invalid_fixture_identity')
    if not isinstance(bootstrap_digest, str) or not DIGEST.fullmatch(bootstrap_digest):
        raise Refused('invalid_bootstrap_digest')
    return {'schema': 1, 'purpose': PURPOSE, 'customer': customer, 'release': release,
            'bootstrap_digest': bootstrap_digest, 'payload_sha256': digest(FIXTURE)}


def seal_fixture(customer, release, bootstrap_digest, signing_key):
    """Seal ONLY the fixed public fixture, with a fresh AES-256-GCM key/nonce."""
    if not isinstance(signing_key, Ed25519PrivateKey):
        raise Refused('invalid_signing_key')
    spec = manifest(customer, release, bootstrap_digest)
    key, nonce = AESGCM.generate_key(bit_length=256), os.urandom(12)
    signed = {'manifest': spec, 'nonce': encode(nonce),
              'ciphertext': encode(AESGCM(key).encrypt(nonce, FIXTURE, canonical(spec)))}
    return {**signed, 'signature': encode(signing_key.sign(canonical(signed)))}, key


def open_fixture(bundle, key, trusted_public_key, expected_manifest):
    """Trust the separately provisioned release signer, never a bundle's own key."""
    if not isinstance(bundle, dict) or set(bundle) != {'manifest', 'nonce', 'ciphertext', 'signature'}:
        raise Refused('invalid_bundle')
    if not isinstance(bundle['manifest'], dict) or not isinstance(expected_manifest, dict):
        raise Refused('invalid_bundle_manifest')
    try:
        size = len(canonical(bundle))
    except (TypeError, ValueError):
        raise Refused('invalid_bundle') from None
    if size > MAX_BUNDLE:
        raise Refused('oversized_bundle')
    signed = {k: bundle[k] for k in ('manifest', 'nonce', 'ciphertext')}
    try:
        trusted_public_key.verify(decode(bundle['signature'], maximum=64), canonical(signed))
    except (InvalidSignature, TypeError, ValueError):
        raise Refused('invalid_release_signature') from None
    spec = bundle['manifest']
    if spec != expected_manifest or spec != manifest(spec.get('customer'), spec.get('release'), spec.get('bootstrap_digest')):
        raise Refused('bundle_target_mismatch')
    nonce = decode(bundle['nonce'], maximum=12)
    if len(nonce) != 12 or not isinstance(key, bytes) or len(key) != 32:
        raise Refused('invalid_decryption_parameters')
    try:
        plain = AESGCM(key).decrypt(nonce, decode(bundle['ciphertext']), canonical(spec))
    except InvalidTag:
        raise Refused('bundle_authentication_failed') from None
    if digest(plain) != spec['payload_sha256'] or plain != FIXTURE:
        raise Refused('not_the_public_fixture')
    return plain
