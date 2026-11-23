"""Verify a release authority's maintenance job before opening a protected registry."""
import base64
from dataclasses import dataclass
from datetime import datetime, timezone
import re

from cryptography.exceptions import InvalidSignature

from .execution_policy import canonical, Refused


SIGNING_DOMAIN = b'jakh-protected-upgrade-v1\0'
PENDING = frozenset(('to install', 'to upgrade', 'to remove'))
MODULE = re.compile(r'[a-z][a-z0-9_]{0,127}')


def module_versions(value):
    if not isinstance(value, dict) or not 1 <= len(value) <= 1024:
        raise ValueError('invalid_module_inventory')
    if not all(MODULE.fullmatch(name) and re.fullmatch(r'[0-9]+(?:\.[0-9]+){1,8}', version)
               for name, version in value.items()):
        raise ValueError('invalid_module_version')
    return value.copy()


@dataclass(frozen=True)
class UpgradePlan:
    database: str
    before: dict
    after: dict
    install: frozenset
    upgrade: frozenset

    @classmethod
    def verified(cls, envelope, trusted_key, expected_scope, now=None):
        try:
            if set(envelope) != {'plan', 'signature'}:
                raise ValueError('invalid_envelope')
            spec = envelope['plan']
            data = canonical(spec)
            if len(data) > 256 * 1024:
                raise ValueError('invalid_plan_size')
            trusted_key.verify(base64.b64decode(envelope['signature'], validate=True), SIGNING_DOMAIN + data)
            if (set(spec) != {'scope', 'before', 'after', 'upgrade', 'expires'}
                    or set(expected_scope) != {'release', 'bundle_sha256', 'policy_sha256', 'workload', 'database'}
                    or spec['scope'] != expected_scope or not all(isinstance(v, str) and v for v in expected_scope.values())
                    or not re.fullmatch(r'[0-9a-f]{40}', expected_scope['release'])
                    or any(not re.fullmatch(r'[0-9a-f]{64}', expected_scope[k])
                           for k in ('bundle_sha256', 'policy_sha256'))):
                raise ValueError('invalid_plan_scope')
            expires = datetime.fromisoformat(spec['expires'])
            now = now or datetime.now(timezone.utc)
            if expires <= now or (expires - now).total_seconds() > 3600:
                raise ValueError('invalid_plan_window')
            before, after = module_versions(spec['before']), module_versions(spec['after'])
            upgrades = spec['upgrade']
            if not isinstance(upgrades, list) or len(set(upgrades)) != len(upgrades):
                raise ValueError('invalid_upgrade_inventory')
            install = after.keys() - before.keys()
            upgrade = frozenset(upgrades)
            if (not before.keys() <= after.keys() or not upgrade <= before.keys()
                    or not (install or upgrade) or before == after):
                raise ValueError('invalid_upgrade_inventory')
            return cls(expected_scope['database'], before, after, frozenset(install), upgrade)
        except (InvalidSignature, KeyError, TypeError, ValueError, AttributeError, OverflowError):
            raise Refused('signed_upgrade_plan_refused') from None

    def states(self, cr):
        if cr.dbname != self.database:
            raise Refused('upgrade_database_mismatch')
        cr.execute(
            'SELECT name, state, latest_version FROM ir_module_module WHERE state IN %s',
            (('installed', 'to install', 'to upgrade', 'to remove'),),
        )
        return cr.fetchall()

    def require_before(self, cr):
        inventory = self.states(cr)
        if any(state in PENDING for _, state, _ in inventory) or {
            name: version for name, _, version in inventory
        } != self.before:
            raise Refused('signed_upgrade_baseline_mismatch')

    def require_pending(self, cr):
        for name, state, _ in self.states(cr):
            if (state == 'to remove' or name not in self.after
                    or (state == 'to install' and name not in self.install)
                    or (state == 'to upgrade' and name not in self.before)):
                raise Refused('unapproved_pending_module_change')

    def require_after(self, cr):
        inventory = self.states(cr)
        if any(state in PENDING for _, state, _ in inventory) or {
            name: version for name, _, version in inventory
        } != self.after:
            raise Refused('signed_upgrade_completion_mismatch')
