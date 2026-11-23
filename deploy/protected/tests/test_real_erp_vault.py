import ast
import copy
import hashlib
import importlib.util
import inspect
import json
from pathlib import Path
import tempfile
from types import CodeType
import unittest

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from deploy.protected import distribution, erp_vault

ROOT = Path(__file__).resolve().parents[3]


class RealErpVaultTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report, cls.contents = distribution.inspect(ROOT)
        cls.signer = Ed25519PrivateKey.generate()
        cls.bundle, cls.key = erp_vault.seal(cls.report, cls.contents, cls.signer, 'internal-customer-a')

    def vault(self):
        return erp_vault.unlock(self.bundle, self.key, self.signer.public_key(),
                                self.bundle['manifest'], '/internal-public-addons')

    def test_all_thirteen_modules_are_accounted_for_without_relicensing(self):
        self.assertEqual(len(self.report['modules']), 13)
        self.assertEqual({m['declared'] for m in self.report['modules'].values()}, {'LGPL-3'})
        self.assertFalse(self.report['customer_distribution_approved'])
        self.assertFalse(self.report['backend_candidate_is_ownership_clearance'])
        self.assertEqual(sum(self.report['lanes'].values()), len(self.report['files']))

    def test_actual_upstream_adaptation_is_separate_from_backend_candidates(self):
        rows = {row['path']:row for row in self.report['files']}
        self.assertEqual(rows['addons/jakh_meeting/controllers/recording.py']['lane'], 'upstream_adapted')
        self.assertEqual(rows['addons/jakh_estimate/services/costing.py']['lane'], 'backend_candidate')
        self.assertEqual(rows['addons/jakh_designer/static/src/designer.js']['lane'], 'browser_assets')

    def test_source_notice_inside_a_string_is_not_an_authorship_finding(self):
        self.assertEqual(distribution.classify('addons/jakh_test/x.py',
            b'value="Copyright Odoo S.A."\n'), 'backend_candidate')

    def test_internal_adapted_encryption_keeps_licence_lane_and_source_private(self):
        path='addons/jakh_meeting/controllers/recording.py'
        name='jakh_meeting.controllers.recording'
        self.assertIsNone(self.vault().find_spec(name))
        bundle,key=erp_vault.seal(self.report,self.contents,self.signer,
                                  'internal-adapted-test',include_adapted=True)
        vault=erp_vault.unlock(bundle,key,self.signer.public_key(),bundle['manifest'],'/internal-public-addons')
        self.assertIsNotNone(vault.find_spec(name))
        self.assertNotIn(self.contents[path],json.dumps(bundle).encode())
        self.assertFalse(bundle['manifest']['customer_distribution_approved'])
        self.assertEqual(next(row for row in self.report['files'] if row['path']==path)['lane'],'upstream_adapted')
        self.assertIn(b'LGPL',self.contents[path])

    def test_real_estimate_arithmetic_runs_from_the_encrypted_importer(self):
        vault = self.vault()
        name = 'jakh_estimate.services.costing'
        spec = vault.find_spec(name)
        module = importlib.util.module_from_spec(spec)
        vault.exec_module(module)
        result = module.calculate_estimate({'unit_count':2, 'lines':[
            {'id':'synthetic-line-a', 'code':'A', 'description':'Synthetic works', 'uom':'m3', 'quantity':3, 'unit_cost':100}]})
        # Compare the actual arithmetic with its committed source, not a reimplementation.
        baseline = {}
        exec(compile(self.contents['addons/jakh_estimate/services/costing.py'], '<baseline>', 'exec'), baseline)
        expected = baseline['calculate_estimate']({'unit_count':2, 'lines':[
            {'id':'synthetic-line-a', 'code':'A', 'description':'Synthetic works', 'uom':'m3', 'quantity':3, 'unit_cost':100}]})
        self.assertEqual(result, expected)
        self.assertIsNone(module.__cached__)
        self.assertTrue(module.calculate_estimate.__code__.co_filename.startswith('<jakh-protected:'))
        with self.assertRaises(OSError):
            inspect.getsource(module.calculate_estimate)
        with self.assertRaises(OSError):
            vault.get_data(module.__file__)

    def test_unlocked_loader_retains_executable_entries_instead_of_source_text(self):
        vault = self.vault()
        entries = vault._Vault__modules
        self.assertEqual(len(entries), self.bundle['manifest']['module_count'])
        self.assertTrue(all(type(package) is bool and isinstance(code, CodeType)
                            for package, code in entries.values()))
        migration = next(name for name in entries if name.startswith('@file:'))
        self.assertEqual(entries[migration][1].co_filename, '<jakh-protected-migration>')
        path = 'addons/jakh_example/migrations/20.0.1.0/post-automation.py'
        source = b'def migrate(cr, version): return cr, version\n'
        report = {'purpose': erp_vault.PURPOSE, 'customer_distribution_approved': False,
                  'source_commit': 'a'*40, 'files': [{'path': path, 'lane': 'backend_candidate',
                  'sha256': hashlib.sha256(source).hexdigest()}]}
        bundle, key = erp_vault.seal(report, {path: source}, self.signer, 'internal-customer-a')
        migration_vault = erp_vault.unlock(bundle, key, self.signer.public_key(), bundle['manifest'], '/public')
        namespace = {}
        migration_vault.exec_migration(path, namespace)
        self.assertEqual(namespace['migrate']('synthetic-cursor', '20.0'), ('synthetic-cursor', '20.0'))

    def test_invalid_signed_python_has_source_free_boot_error(self):
        path = 'addons/jakh_example/invalid.py'
        invalid = b'def original_private_example(\n'
        report = {'purpose': erp_vault.PURPOSE, 'customer_distribution_approved': False,
                  'source_commit': 'a'*40, 'files': [{'path': path, 'lane': 'backend_candidate',
                  'sha256': hashlib.sha256(invalid).hexdigest()}]}
        bundle, key = erp_vault.seal(report, {path: invalid}, self.signer, 'internal-customer-a')
        with self.assertRaisesRegex(erp_vault.Refused, '^protected_source_compile_refused$') as caught:
            erp_vault.unlock(bundle, key, self.signer.public_key(), bundle['manifest'], '/public')
        self.assertIsNone(caught.exception.__context__)

    def test_private_source_bytes_are_not_present_in_the_ciphertext_artifact(self):
        artifact = json.dumps(self.bundle).encode()
        source = self.contents['addons/jakh_estimate/services/costing.py']
        self.assertNotIn(source, artifact)
        self.assertNotIn(b'def calculate_estimate(', artifact)

    def test_ordinary_account_with_wrong_key_cannot_open_actual_backend(self):
        with self.assertRaises(erp_vault.Refused):
            erp_vault.unlock(self.bundle, b'x'*32, self.signer.public_key(),
                             self.bundle['manifest'], '/internal-public-addons')

    def test_changed_ciphertext_or_target_or_signer_is_refused(self):
        for kind in ('ciphertext', 'target', 'signer'):
            bundle = copy.deepcopy(self.bundle)
            key = self.signer.public_key()
            if kind == 'ciphertext': bundle['ciphertext'] = 'AAAA'
            if kind == 'target': bundle['manifest']['target'] = 'another-customer'
            if kind == 'signer': key = Ed25519PrivateKey.generate().public_key()
            with self.subTest(kind=kind), self.assertRaises(erp_vault.Refused):
                erp_vault.unlock(bundle, self.key, key, self.bundle['manifest'], '/internal-public-addons')

    def test_internal_artifact_cannot_claim_customer_distribution_clearance(self):
        report = {**self.report, 'customer_distribution_approved':True}
        with self.assertRaises(erp_vault.Refused):
            erp_vault.seal(report, self.contents, self.signer, 'internal-customer-a')
