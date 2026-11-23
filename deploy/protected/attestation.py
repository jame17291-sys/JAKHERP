"""Google-signed OIDC verification plus an exact, customer-specific policy.

Unverified JWT claims, caller-provided certificates/URLs, ordinary GCE and debug
images never authorize release. Real hardware token acceptance remains untested.
Official claim schema: docs.cloud.google.com/confidential-computing/
confidential-space/docs/reference/token-claims
"""
from dataclasses import dataclass
import time

import jwt

from .bundle import DIGEST, Refused

GOOGLE_ISSUER = 'https://confidentialcomputing.googleapis.com'
GOOGLE_JWKS = ('https://www.googleapis.com/service_accounts/v1/metadata/jwk/'
               'signer@confidentialspace-sign.iam.gserviceaccount.com')
MAX_TOKEN = 32 * 1024


@dataclass(frozen=True)
class WorkloadPolicy:
    customer: str
    release: str
    project_id: str
    project_number: str
    instance_id: str
    instance_name: str
    zone: str
    service_account: str
    bootstrap_digest: str
    audience: str
    os_versions: tuple[str, ...]
    argv: tuple[str, ...]
    environment_items: tuple[tuple[str, str], ...]
    hardware: tuple[str, ...] = ('GCP_INTEL_TDX',)
    restart_policy: str = 'Never'
    max_token_age: int = 120

    def __post_init__(self):
        if (not self.audience.startswith('https://') or '?' in self.audience
                or '#' in self.audience or not DIGEST.fullmatch(self.bootstrap_digest)
                or not self.os_versions or not self.argv or self.hardware != ('GCP_INTEL_TDX',)
                or not self.project_number.isdigit() or not self.instance_id.isdigit()
                or len(dict(self.environment_items)) != len(self.environment_items)
                or type(self.max_token_age) is not int or not 1 <= self.max_token_age <= 120):
            raise Refused('invalid_workload_policy')


def authorize_claims(claims, policy, nonce, now):
    """Pure policy stage; callers MUST verify the signature before using this."""
    try:
        gce = claims['submods']['gce']
        container = claims['submods']['container']
        space = claims['submods']['confidential_space']
        subject = ('https://www.googleapis.com/compute/v1/projects/' + policy.project_id
                   + '/zones/' + policy.zone + '/instances/' + policy.instance_id)
        checks = {
            'issuer': claims['iss'] == GOOGLE_ISSUER,
            'audience': claims['aud'] == policy.audience,
            'time_types': all(type(claims[k]) is int for k in ('iat', 'nbf', 'exp')),
            'freshness': now - policy.max_token_age <= claims['iat'] <= now + 5,
            'validity': claims['nbf'] <= now + 5 and claims['exp'] > now,
            'lifetime': 0 < claims['exp'] - claims['iat'] <= 3900,
            'nonce': claims['eat_nonce'] in (nonce, [nonce]),
            'debug': claims['dbgstat'] == 'disabled-since-boot',
            'secure_boot': claims['secboot'] is True,
            'os': claims['swname'] == 'CONFIDENTIAL_SPACE',
            'os_version': claims['swversion'] in [[v] for v in policy.os_versions],
            'hardware': claims['hwmodel'] in policy.hardware,
            'support': 'USABLE' in space['support_attributes'] and 'EXPERIMENTAL' not in space['support_attributes'],
            'monitoring': space['monitoring_enabled'] == {'memory': False},
            'subject': claims['sub'] == subject,
            'project': gce['project_id'] == policy.project_id and gce['project_number'] == policy.project_number,
            'instance': gce['instance_id'] == policy.instance_id and gce['instance_name'] == policy.instance_name,
            'zone': gce['zone'] == policy.zone,
            'service_account': claims['google_service_accounts'] == [policy.service_account],
            'image': container['image_digest'] == policy.bootstrap_digest,
            'argv': container['args'] == list(policy.argv),
            'environment': container['env'] == dict(policy.environment_items),
            'command_override': container.get('cmd_override', []) == [],
            'environment_override': container.get('env_override', {}) == {},
            'restart_policy': container['restart_policy'] == policy.restart_policy,
        }
    except (KeyError, TypeError, ValueError):
        raise Refused('malformed_attestation_claims') from None
    failed = [name for name, passed in checks.items() if not passed]
    if failed:
        # Names only: do not echo customer metadata, token or nonce.
        raise Refused('attestation_policy:' + ','.join(failed))


class GoogleOIDCVerifier:
    """Fixed Google key authority. No API to supply alternate issuers/JWKS URLs."""

    def __init__(self):
        self._keys = jwt.PyJWKClient(GOOGLE_JWKS, timeout=5, lifespan=300)

    def verify(self, token, policy, nonce):
        if not isinstance(token, str) or len(token) > MAX_TOKEN:
            raise Refused('invalid_attestation_token')
        try:
            header = jwt.get_unverified_header(token)
            if (header.get('alg') != 'RS256' or not isinstance(header.get('kid'), str)
                    or any(k in header for k in ('jku', 'jwk', 'x5u', 'x5c', 'crit'))):
                raise Refused('untrusted_token_header')
            signing_key = self._keys.get_signing_key_from_jwt(token)
            claims = jwt.decode(token, signing_key.key, algorithms=['RS256'],
                audience=policy.audience, issuer=GOOGLE_ISSUER, leeway=5,
                options={'strict_aud': True, 'require': ['iss', 'aud', 'sub', 'iat', 'nbf', 'exp']})
        except Refused:
            raise
        except (jwt.PyJWTError, OSError, ValueError, TypeError):
            raise Refused('unverified_attestation') from None
        authorize_claims(claims, policy, nonce, int(time.time()))
        return claims['sub']
