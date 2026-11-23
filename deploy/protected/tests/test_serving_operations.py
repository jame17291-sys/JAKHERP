"""Data recovery cannot target a running service, another DB or modified backup."""
import copy
import json
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest.mock import Mock

from deploy.protected.host_image_settings import LABELS
from deploy.protected.prepare_serving import ARGV
from deploy.protected.serving_operations import Operations, Stop
from deploy.protected.serving_policy import condition

ROOT = Path(__file__).resolve().parents[3]


class ServingRecovery(unittest.TestCase):
    def operations(self, root):
        op = Operations.__new__(Operations)
        op.root = Path(root)
        op.name = 'jakh-erp-eval-servingtest-pilot'
        op.record = {'database_role': 'jakh_application', 'hostname': 'pilot.synthetic.test'}
        op.selected = 'r47'
        op.vm = Mock(return_value={'status': 'TERMINATED'})
        op.database_command = Mock(return_value=b'PGDMP' + b'x' * 100001)
        return op

    def test_running_server_snapshot_and_restore_refused(self):
        with tempfile.TemporaryDirectory() as d:
            op = self.operations(d)
            op.vm.return_value = {'status': 'RUNNING'}
            with self.assertRaises(Stop):
                op.take_copy({'database': 'jakh_staging_a'}, Path(d) / 'unsafe')
            op.database_command.assert_not_called()

    def test_database_attachment_snapshot_descriptor_and_tamper_refusal(self):
        with tempfile.TemporaryDirectory() as d:
            op = self.operations(d)
            folder = Path(d) / 'matched'
            cfg = {'database': 'jakh_staging_a'}
            manifest = op.take_copy(cfg, folder)
            self.assertEqual(manifest['attachment_backend'], 'native-postgresql-db_datas')
            with tarfile.open(folder / 'filestore.tar') as archive:
                self.assertEqual(archive.getnames(), ['storage.json'])
                descriptor = json.load(archive.extractfile('storage.json'))
                self.assertEqual(descriptor['database_sha256'], manifest['files']['database.dump']['sha256'])
            op.database_command.reset_mock()
            changed = copy.deepcopy(manifest)
            changed['database'] = 'another_customer'
            with self.assertRaises(Stop):
                op.put_back(cfg, folder, changed)
            (folder / 'database.dump').write_bytes(b'changed')
            with self.assertRaises(Stop):
                op.put_back(cfg, folder, manifest)
            op.database_command.assert_not_called()

    def test_matched_restore_uses_expected_role_and_database_only(self):
        with tempfile.TemporaryDirectory() as d:
            op = self.operations(d)
            cfg = {'database': 'jakh_staging_a'}
            folder = Path(d) / 'matched'
            manifest = op.take_copy(cfg, folder)
            op.database_command.reset_mock()
            op.put_back(cfg, folder, manifest)
            calls = op.database_command.call_args_list
            self.assertEqual(calls[0].args, ('dropdb', '-U', 'postgres', '--force', 'jakh_staging_a'))
            self.assertEqual(calls[1].args, ('createdb', '-U', 'postgres', '-O', 'jakh_application', 'jakh_staging_a'))
            self.assertIn('--role=jakh_application', calls[2].args)

    def test_real_reset_adapter_never_executes_supplied_python(self):
        with tempfile.TemporaryDirectory() as d:
            op = self.operations(d)
            op.run_order = Mock(return_value={'applied': {'unmatched': [], 'created': 0, 'updated': 1}})
            module, cfg, _ = op.reset_controller(ROOT / 'deploy/release/demo_reset.py')
            state = {'users': [{'id': 77}], 'database': 'jakh_staging_a'}
            program = module.APPLY_SCRIPT % (json.dumps(state),)
            module.erp_shell(cfg, op.name, program, 'JAKH_RESET_APPLY')
            op.run_order.assert_called_once_with('r47', 'apply_accounts', {'state': state})
            op.run_order.reset_mock()
            for changed in (program + '\nprint("unexpected")\n', program.replace('json.loads(', 'eval(')):
                with self.assertRaises(Stop):
                    module.erp_shell(cfg, op.name, changed, 'JAKH_RESET_APPLY')
            op.run_order.assert_not_called()


class ServingImagePolicy(unittest.TestCase):
    def setUp(self):
        self.image = {'User': '65532:65532', 'Entrypoint': ARGV, 'WorkingDir': '/opt/jakh-serving',
                      'ExposedPorts': {'8443/tcp': {}}, 'Labels': LABELS.copy(),
                      'Env': ['PATH=/opt/jakh-rtlcss/node_modules/.bin:/usr/local/bin:/usr/bin',
                              'LANG=C.UTF-8', 'PYTHON_VERSION=3.12.14', 'PYTHON_SHA256=' + 'a' * 64]}
        self.instances = [{'name': 'jakh-erp-eval-servingtest-' + name, 'id': str(i + 100),
                           'account': 'erp-eval-servingtest-' + name + '@jakh-protection-test-261119.iam.gserviceaccount.com'}
                          for i, name in enumerate(('pilot', 'second'))]

    def test_exact_images_independent_ids_accounts_and_no_override(self):
        rule = condition(self.image, ['sha256:' + 'a' * 64, 'sha256:' + 'b' * 64], self.instances)
        self.assertLessEqual(len(rule), 4096)
        for expected in ('GCP_INTEL_TDX', 'disabled-since-boot', 'STABLE', 'instance_id', 'google_service_accounts'):
            self.assertIn(expected, rule)
        self.assertIn('cmd_override == []', rule)
        with self.assertRaises(ValueError):
            condition(self.image, ['sha256:' + 'a' * 64], [self.instances[0], self.instances[0]])

    def test_extra_open_port_environment_or_debug_entry_refused(self):
        for key, value in (('ExposedPorts', {'8443/tcp': {}, '8069/tcp': {}}),
                           ('Env', self.image['Env'] + ['UNLOCK_KEY=unexpected']),
                           ('Entrypoint', ['/bin/sh'])):
            changed = dict(self.image, **{key: value})
            with self.assertRaises(ValueError):
                condition(changed, ['sha256:' + 'a' * 64], self.instances)
