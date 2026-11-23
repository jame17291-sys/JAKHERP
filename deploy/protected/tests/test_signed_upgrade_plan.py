import base64
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from deploy.protected import runtime_hooks
from deploy.protected.execution_policy import canonical, Refused
from deploy.protected.upgrade_plan import SIGNING_DOMAIN, UpgradePlan


class SignedUpgradePlanTests(unittest.TestCase):
    def setUp(self):
        self.key = Ed25519PrivateKey.generate()
        self.now = datetime(2026, 11, 21, 6, 0, tzinfo=timezone.utc)
        self.scope = {'release': 'a' * 40, 'bundle_sha256': 'b' * 64, 'policy_sha256': 'c' * 64,
                      'workload': 'synthetic-pilot', 'database': 'synthetic_pilot'}
        self.spec = {'scope': self.scope, 'before': {'base': '20.0.1.0'},
                     'after': {'base': '20.0.1.1', 'stock': '20.0.1.0'},
                     'upgrade': ['base'], 'expires': '2026-11-21T06:30:00+00:00'}

    def verify(self, spec, scope=None, signer=None):
        signer = signer or self.key
        signature = signer.sign(SIGNING_DOMAIN + canonical(spec))
        return UpgradePlan.verified({'plan': spec, 'signature': base64.b64encode(signature).decode()},
                                    self.key.public_key(), scope or self.scope, self.now)

    def test_refuses_other_workload_signer_expired_and_module_removal_plan(self):
        for spec, scope, signer in (
            (self.spec, self.scope | {'workload': 'synthetic-other'}, None),
            (self.spec, self.scope, Ed25519PrivateKey.generate()),
            (self.spec | {'expires': '2026-11-21T05:30:00+00:00'}, self.scope, None),
            (self.spec | {'after': {'stock': '20.0.1.0'}}, self.scope, None),
        ):
            with self.subTest(spec=spec, scope=scope), self.assertRaises(Refused):
                self.verify(spec, scope, signer)

    def test_refuses_unexpected_database_pending_module_and_replay(self):
        plan = self.verify(self.spec)
        actual = Mock(dbname='wrong_name')
        with self.assertRaisesRegex(Refused, 'upgrade_database_mismatch'):
            plan.require_before(actual)
        actual.dbname = self.scope['database']
        actual.fetchall.return_value = [('base', 'installed', '20.0.1.0')]
        plan.require_before(actual)
        actual.fetchall.return_value += [('stock', 'to remove', '20.0.1.0')]
        with self.assertRaisesRegex(Refused, 'unapproved_pending_module_change'):
            plan.require_pending(actual)
        actual.fetchall.return_value = [('base', 'installed', '20.0.1.1'),
                                        ('stock', 'installed', '20.0.1.0')]
        plan.require_after(actual)
        with self.assertRaisesRegex(Refused, 'signed_upgrade_baseline_mismatch'):
            plan.require_before(actual)

    def test_native_writes_are_scoped_and_leave_serving_calls_denied(self):
        plan = self.verify(self.spec)
        cursor = Mock(dbname=self.scope['database'])
        cursor.fetchall.return_value = [('base', 'installed', '20.0.1.0')]
        token = runtime_hooks._registry_plan.set(None)
        try:
            with patch.object(runtime_hooks, '_policy', object()), patch.object(runtime_hooks, '_upgrade_job', plan):
                with self.assertRaises(Refused):
                    runtime_hooks.require_module_change('update_list')
                runtime_hooks.authorize_registry_upgrade(cursor, True, ['stock'], ['base'], (), False)
                with runtime_hooks.registry_module_writes(cursor):
                    runtime_hooks.require_module_change('update_list')
                    with self.assertRaises(Refused):
                        runtime_hooks.require_module_change('module_uninstall')
                with self.assertRaises(Refused):
                    runtime_hooks.require_module_change('update_list')
        finally:
            runtime_hooks._registry_plan.reset(token)

    def test_release_file_origin_does_not_authorize_database_expressions(self):
        plan = self.verify(self.spec)
        cursor = Mock(dbname=self.scope['database'])
        policy = Mock()
        policy.expression.side_effect = Refused('unapproved_database_code')
        with TemporaryDirectory() as root, patch.object(runtime_hooks, '_policy', policy), \
                patch.object(runtime_hooks, '_upgrade_job', plan), \
                patch.object(runtime_hooks, 'addon_paths', return_value=(str(Path(root).resolve()),)):
            mark = runtime_hooks._registry_plan.set((plan, cursor))
            try:
                release_file = Path(root, 'stock', 'data.xml')
                release_file.parent.mkdir()
                release_file.write_text('<odoo/>')
                with release_file.open('rb') as stream:
                    permit = runtime_hooks.registry_xml_origin(cursor, 'stock', stream)
                    runtime_hooks.require_evaluation("ref('base.group_user')", release_xml=permit)
                    with self.assertRaises(Refused):
                        runtime_hooks.registry_xml_origin(cursor, 'base', stream)
                with self.assertRaises(Refused):
                    runtime_hooks.require_evaluation("ref('base.group_user')")
                with self.assertRaises(Refused):
                    runtime_hooks.require_evaluation("ref('base.group_user')", release_xml=True)
            finally:
                runtime_hooks._registry_plan.reset(mark)
