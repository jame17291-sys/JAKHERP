"""Serving control must reject foreign, edited and expired work orders."""
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import tempfile
import unittest
import uuid
from unittest.mock import patch

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from deploy.protected.serving_workload import (
    Refused, _NoSigner, configure, open_result, sealed, unseal, validate_order,
)


class ServingControl(unittest.TestCase):
    def setUp(self):
        self.signer = Ed25519PrivateKey.generate()
        self.key = os.urandom(32)
        self.scope = {'instance_id': '123', 'bundle_sha256': 'a' * 64, 'release': 'b' * 40}
        self.order = {'action': 'serve', 'request_id': str(uuid.uuid4()),
                      'expires': (datetime.now(timezone.utc) + timedelta(minutes=10)).isoformat(), 'payload': {}}

    def test_signed_encrypted_control_roundtrip(self):
        envelope = sealed(self.order, self.key, self.signer, self.scope, 'order')
        self.assertEqual(unseal(envelope, self.key, self.signer.public_key(), self.scope, 'order'), self.order)
        self.assertNotIn('serve', json.dumps(envelope))

    def test_foreign_instance_key_signer_and_kind_refused(self):
        envelope = sealed(self.order, self.key, self.signer, self.scope, 'order')
        for key, signer, scope, kind in (
            (os.urandom(32), self.signer.public_key(), self.scope, 'order'),
            (self.key, Ed25519PrivateKey.generate().public_key(), self.scope, 'order'),
            (self.key, self.signer.public_key(), dict(self.scope, instance_id='124'), 'order'),
            (self.key, self.signer.public_key(), self.scope, 'runtime'),
        ):
            with self.assertRaises(Refused):
                unseal(envelope, key, signer, scope, kind)

    def test_ciphertext_or_extra_control_field_refused(self):
        envelope = sealed(self.order, self.key, self.signer, self.scope, 'order')
        for changed in (dict(envelope, ciphertext='YQ=='), dict(envelope, command='arbitrary')):
            with self.assertRaises(Refused):
                unseal(changed, self.key, self.signer.public_key(), self.scope, 'order')

    def test_result_is_authenticated_but_never_a_work_order(self):
        value = {'request_id': self.order['request_id'], 'backend_guarded': True}
        envelope = sealed(value, self.key, _NoSigner(), self.scope, 'result')
        self.assertEqual(open_result(envelope, self.key, self.scope), value)
        with self.assertRaises(Refused):
            unseal(envelope, self.key, self.signer.public_key(), self.scope, 'order')
        with self.assertRaises(Refused):
            open_result(envelope, os.urandom(32), self.scope)

    def test_no_arbitrary_shell_expired_or_extra_arguments(self):
        self.assertEqual(validate_order(self.order), self.order)
        for changed in (
            dict(self.order, action='shell'), dict(self.order, action='exec'),
            dict(self.order, payload={'code': 'print(1)'}),
            dict(self.order, expires='2000-01-01T00:00:00Z'),
            dict(self.order, expires='not-a-date'), dict(self.order, request_id='../../../x'),
            dict(self.order, action='apply_accounts', payload={}),
        ):
            with self.assertRaises(Refused):
                validate_order(changed)

    def test_tls_config_pins_upstream_and_retains_database_tls(self):
        values = {'database': 'jakh_staging_a', 'db_host': '10.47.1.2', 'db_port': 5432,
                  'db_user': 'jakh_application', 'db_password': 'x' * 48, 'db_ca': 'test CA',
                  'tls_certificate': 'test certificate', 'tls_private_key': 'test private certificate',
                  'hostname': 'erp.synthetic.test', 'public_port': 8443, 'module_versions': {}, 'demo_reset_enabled': True}
        with tempfile.TemporaryDirectory() as d, patch.dict(os.environ):
            config, nginx = configure(Path(d) / 'ephemeral', Path('/opt/jakh-serving/release'), values)
            self.assertEqual(config.stat().st_mode & 0o777, 0o600)
            self.assertIn('db_sslmode = verify-full', config.read_text())
            self.assertIn('db_system = jakh_staging_a\n', config.read_text())
            self.assertIn('proxy_set_header X-Forwarded-Proto https;', nginx.read_text())
            self.assertIn('proxy_set_header Host erp.synthetic.test:8443;', nginx.read_text())
            self.assertIn('proxy_pass http://127.0.0.1:8072;', nginx.read_text())
            for service in ('fastcgi', 'uwsgi', 'scgi'):
                self.assertIn(service + '_temp_path ' + str(config.parent / service) + ';', nginx.read_text())
            self.assertNotIn(values['db_password'], nginx.read_text())
        for changed in (dict(values, db_host='host\nadmin_passwd=bad'),
                        dict(values, hostname='example; include /tmp/x;'),
                        dict(values, db_password='abc\nworkers=9')):
            with tempfile.TemporaryDirectory() as d:
                with self.assertRaises(Refused):
                    configure(Path(d) / 'refused', Path('/release'), changed)
