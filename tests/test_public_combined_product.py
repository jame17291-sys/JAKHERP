"""Combined transport completeness, additive scope and archive-before-delete gates."""
import hashlib
from historical_transport import source_bytes
import io
import json
from pathlib import Path
import re
import subprocess
import sys
import tarfile
import tempfile
import contextlib
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'deploy/release'))
import combined_product_candidate as C
import update_public_combined_product as release
import update_public_form_navigation as base
import cleanup_combined_rehearsals as clean


class CombinedProductRelease(unittest.TestCase):
    def test_conditional_heading_needs_new_child_and_preserves_existing_heading(self):
        heading, children = next(iter(C.CONDITIONAL_LANDINGS.items()))
        self.assertEqual(set(C.CONDITIONAL_LANDINGS), {(
            'jakh_portal.menu_area_contract_administration', 'ir.actions.client',
            'jakh_portal.action_area_contract_administration')})
        self.assertEqual(set(children), {
            ('jakh_portal.supplier_submission_menu', 'ir.actions.act_window', 'jakh_portal.supplier_submission_action'),
            ('jakh_portal.supplier_remittance_menu', 'ir.actions.act_window', 'jakh_portal.supplier_remittance_action')})
        old = {'7': [['old.menu', 'ir.actions.client', 'old.action']], '8': [list(heading)]}
        probe = {'policy_unchanged': True, 'rollback_verified': True, 'invalid_paths_before': 0}
        def compare(new):
            return release.compare_combined_scopes(base.compare_menu_scopes, old, old, new, probe)
        good = {'7': old['7'] + [list(heading), list(children[0])], '8': old['8']}
        self.assertEqual(compare(good), 0)
        for bad in (
            {'7': old['7'] + [list(heading)], '8': old['8']},
            {**good, '8': []},
            {**good, '8': [list(children[0])]},
            {'7': good['7'] + [['another.heading', 'ir.actions.client', 'unknown.action']], '8': old['8']},
        ):
            with self.assertRaises(RuntimeError):
                compare(bad)

    def test_numeric_native_menu_snapshot_becomes_exact_named_identity(self):
        class Rows:
            def __init__(self, model, ids):
                self.model, self.ids = model, ids
            def get_external_id(self):
                mapping = {'ir.ui.menu': {101: 'jakh_core.menu_data_centre'},
                    'ir.actions.client': {202: 'jakh_core.action_data_centre'}}
                return {key: mapping.get(self.model, {}).get(key, '') for key in self.ids}
        class Model:
            def __init__(self, name):
                self.name = name
            def browse(self, ids):
                return Rows(self.name, ids)
        class Environment:
            def __getitem__(self, name):
                return Model(name)
        marker = "print('MENU_SCOPE_JSON:'+json.dumps(result,sort_keys=True))"
        source = 'result={"7":[[101,"ir.actions.client",202],[303,"ir.actions.server",404]]}\n' + marker
        namespace = {'env': Environment(), 'json': json}
        with contextlib.redirect_stdout(io.StringIO()):
            exec(release.named_menu_snapshot(source), namespace)
        self.assertEqual(namespace['result'], {'7': [
            ['jakh_core.menu_data_centre', 'ir.actions.client', 'jakh_core.action_data_centre'],
            ['native-menu:303', 'ir.actions.server', 'native-action:ir.actions.server:404']]})
        with self.assertRaises(RuntimeError):
            release.named_menu_snapshot('different snapshot')

    def test_controller_starts_from_actual_extracted_transport_without_checkout(self):
        script = (ROOT / 'deploy/release/run_public_combined_product.sh').read_text()
        paths = re.findall(r'^  ((?:addons|deploy|scripts)/[^\s]+)', script, re.M)
        archive = subprocess.check_output(['git', 'archive', 'HEAD', *paths], cwd=ROOT)
        with tempfile.TemporaryDirectory() as directory:
            extracted = Path(directory).resolve()
            with tarfile.open(fileobj=io.BytesIO(archive)) as source:
                source.extractall(extracted, filter='data')
            # --help configures the complete controller before argparse exits;
            # it must work without files outside the transported directory.
            run = subprocess.run([sys.executable, '-B', str(extracted /
                'deploy/release/update_public_combined_product.py'), '--help'],
                cwd=extracted, capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertIn('--source', run.stdout)

    def test_failed_parent_never_runs_cleanup(self):
        with patch.object(release.retired, 'cleanup') as cleanup:
            def refused(home):
                raise RuntimeError('Wrong parent')
            with self.assertRaises(RuntimeError):
                release.prepare_parent(refused, Path('/synthetic'))
            cleanup.assert_not_called()

    def test_all_operational_differences_from_exact_r25_are_shipped(self):
        output = subprocess.check_output(['git', 'diff', '--name-status',
            '907265e1b1f37f6ab0d7122ccca6fd403b498ffb', '36e156ac9feb4495b92d63942079be89209be8a5', '--', 'addons'], cwd=ROOT, text=True)
        rows = [line.split('\t') for line in output.splitlines() if '/tests/' not in line]
        self.assertEqual(set(C.FILES), {r[1] for r in rows})
        self.assertEqual(set(C.NEW_FILES), {r[1] for r in rows if r[0] == 'A'})

    def test_configure_keeps_exact_parent_recovery_and_no_reseed(self):
        program = """
import sys
sys.path.insert(0,'deploy/release')
import update_public_combined_product as r
r.configure();m=r.T.I.M;u=m.U
assert m.PARENT_SOURCE=='907265e1b1f37f6ab0d7122ccca6fd403b498ffb'
assert m.PARENT_APP=='jakh-demo-r25-live'
assert u.ROLLBACK_PARENTS==('jakh-demo-r25-live',)
assert u.APP=='jakh-demo-r28-live' and u.ENRICH_DEMO is False
assert set(u.FILES)==set(r.C.FILES) and set(u.ADDED_FILES)==set(r.C.NEW_FILES)
assert all(m.VERSIONS[k]==v for k,v in r.C.VERSION_CHANGES.items())
assert 'jakh_project_party_member' in u.R.TABLES
assert 'menu_names' in u.MENU_SNAPSHOT and 'native-menu:' in u.MENU_SNAPSHOT
compile(u.canonical_menu_snapshot_code(),'<canonical-r28>','exec')
assert 'material_result' in u.AFTER_UPGRADE_CHECK and 'combined_result' in u.AFTER_UPGRADE_CHECK
compile(u.AFTER_UPGRADE_CHECK,'<r28>','exec')
"""
        done = subprocess.run([sys.executable, '-B', '-c', program], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stderr)

    def test_only_exact_additive_actions_can_change(self):
        before = {'7': [['old.menu', 'ir.actions.client', 'old.action']]}
        probe = {'policy_unchanged': True, 'rollback_verified': True, 'invalid_paths_before': 0}
        added = {'7': before['7'] + [list(row) for row in C.NEW_MENU_ACTIONS]}
        compare = lambda after: release.compare_combined_scopes(base.compare_menu_scopes,
            before, before, after, probe)
        self.assertEqual(compare(added), 0)
        for bad in ({'7': added['7'][1:]}, {**added, '8': []},
                    {'7': added['7'] + [added['7'][-1]]},
                    {'7': before['7'] + [['jakh_core.any_new_menu', 'ir.actions.client', 'unknown']]}):
            with self.assertRaises(RuntimeError):
                compare(bad)

    def test_transport_pins_every_archived_file(self):
        script = (ROOT / 'deploy/release/run_public_combined_product.sh').read_text()
        paths = re.findall(r'^  ((?:addons|deploy|scripts)/[^\s]+)', script, re.M)
        pairs = re.findall(r'"([a-f0-9]{64})" "\$JAKH_FORM_TOOLS/([^\"]+)"', script)
        self.assertEqual(set(paths), {path for _, path in pairs})
        self.assertEqual(len(paths), len(pairs))
        for sha, path in pairs:
            self.assertEqual(hashlib.sha256(source_bytes(path)).hexdigest(), sha, path)
        self.assertIn('update_public_combined_product.py"', script)
        self.assertEqual(subprocess.run(['bash', '-n'], input=script, text=True).returncode, 0)


class RetiredCleanup(unittest.TestCase):
    def fixture(self, home):
        for name, source in clean.ATTEMPTS.items():
            root = home / name
            root.mkdir(mode=0o700)
            state = {'source': source, 'committed': False, 'database_changed': False,
                'original_stopped': False, 'rolled_back': True,
                'parent_app': 'jakh-demo-r25-live' if name == 'public-r28-live-ac386edac69f' else 'jakh-demo-r19-live',
                'parent_image': clean.LIVE_IMAGE if name == 'public-r28-live-ac386edac69f' else clean.OLD_IMAGE,
                'bucket': clean.BUCKET}
            (root / 'state.private.json').write_text(json.dumps(state))
            (root / 'sandbox').mkdir()
            (root / 'sandbox/synthetic.txt').write_text('Synthetic disposable fixture')
        return [home / name / 'sandbox' for name in clean.ATTEMPTS]

    def test_cloud_failure_keeps_every_copy_and_live_state(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory).resolve()
            copies = self.fixture(home)
            with patch.object(clean.R, 'inspect', return_value={'Image': clean.LIVE_IMAGE, 'State': {'Running': True}}), \
                    patch.object(clean, 'references', return_value=([], '[]')), \
                    patch.object(clean.R, 'WORK', home), \
                    patch.object(clean.H, 'archived_tree', side_effect=[{'cloud_readback_verified': True}, RuntimeError('readback failed')]):
                with self.assertRaises(RuntimeError):
                    clean.cleanup(home)
            self.assertTrue(all(path.exists() for path in copies))

    def test_referenced_copy_is_never_archived_or_deleted(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory).resolve()
            copies = self.fixture(home)
            with patch.object(clean.R, 'inspect', return_value={'Image': clean.LIVE_IMAGE, 'State': {'Running': True}}), \
                    patch.object(clean, 'references', return_value=([copies[0]], '[]')), \
                    patch.object(clean.H, 'archived_tree') as archive:
                with self.assertRaises(RuntimeError):
                    clean.cleanup(home)
                archive.assert_not_called()
            self.assertTrue(all(path.exists() for path in copies))

    def test_mutated_state_refuses_removal(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory).resolve()
            self.fixture(home)
            root = home / next(iter(clean.ATTEMPTS))
            state = json.loads((root / 'state.private.json').read_text())
            state['database_changed'] = True
            (root / 'state.private.json').write_text(json.dumps(state))
            with self.assertRaises(RuntimeError):
                clean.verify_state(root, clean.ATTEMPTS[root.name])

    def test_success_archives_all_before_removing_only_disposable_copies(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory).resolve()
            copies = self.fixture(home)
            latest = home / 'public-r28-live-09a6c4d3c6d5' / 'sandbox'
            latest.mkdir(parents=True)
            (latest / 'keep-synthetic-evidence').write_text('Retain the latest diagnostic copy')
            archived = []
            def archive(path, work, bucket):
                self.assertTrue(all(copy.exists() for copy in copies))
                archived.append(path)
                return {'cloud_readback_verified': True}
            with patch.object(clean.R, 'inspect', return_value={'Image': clean.LIVE_IMAGE, 'State': {'Running': True}}), \
                    patch.object(clean, 'references', return_value=([], '[]')), \
                    patch.object(clean.R, 'WORK', home), \
                    patch.object(clean.H, 'archived_tree', side_effect=archive):
                result = clean.cleanup(home)
            self.assertEqual(archived, copies)
            self.assertEqual(len(result['removed_copies']), len(clean.ATTEMPTS))
            self.assertTrue(all(not path.exists() for path in copies))
            self.assertTrue((latest / 'keep-synthetic-evidence').exists())
            self.assertTrue(all((home / folder / 'state.private.json').exists() for folder in clean.ATTEMPTS))
            self.assertFalse(result['live_volumes_or_images_removed'])

    def test_latest_failure_is_not_eligible_for_retirement(self):
        self.assertNotIn('public-r28-live-09a6c4d3c6d5', clean.ATTEMPTS)
        self.assertEqual(clean.ATTEMPTS['public-r28-live-ac386edac69f'],
            'c7da55e1ea6955965ba98b15cc40cd520a54ca34')

    def test_new_reference_after_cloud_verification_retains_all_copies(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory).resolve()
            copies = self.fixture(home)
            with patch.object(clean.R, 'inspect', return_value={'Image': clean.LIVE_IMAGE, 'State': {'Running': True}}), \
                    patch.object(clean, 'references', side_effect=[([], '[]'), ([copies[-1]], '[]')]), \
                    patch.object(clean.R, 'WORK', home), \
                    patch.object(clean.H, 'archived_tree', return_value={'cloud_readback_verified': True}):
                with self.assertRaises(RuntimeError):
                    clean.cleanup(home)
            self.assertTrue(all(path.exists() for path in copies))
