import ast
import copy
import hashlib
import importlib.util
import inspect
import json
from pathlib import Path
import tempfile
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
