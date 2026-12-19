"""customer_image.py: the customer image from one commit of main and its shipment, with Docker and Git simulated."""
from contextlib import redirect_stdout
import importlib.util
import io
import json
from pathlib import Path
import re
import tempfile
from types import SimpleNamespace
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('jakh_customer_image', ROOT / 'deploy/release/customer_image.py')
tool = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tool)
spec = importlib.util.spec_from_file_location('jakh_host_for_image_test', ROOT / 'deploy/release/host.py')
host = importlib.util.module_from_spec(spec)
spec.loader.exec_module(host)
launcher = tool.launcher
IMAGE = 'sha256:' + 'c' * 64
REVISION = 'a' * 40
VERSIONS = {name: '20.0.1.0.0' for name in launcher.JAKH_MODULES}


def seen(**changes):
    """What PROBE prints for a good clean image."""
    value = {'runtime_manifest_sha256': '3' * 64, 'overlays': 0, 'clean_receipt': launcher.CLEAN_RECEIPT,
             'included': sorted(tool.required_modules() + ['l10n_ae', 'l10n_sa']), 'versions': dict(VERSIONS),
             'entry_sha256': tool.hashlib.sha256(launcher.ENTRY_TEXT).hexdigest(), 'aliases_same': True,
             'addons_paths': list(tool.ADDONS_PATHS)}
    value.update(changes)
    return value


def inspected(**changes):
    value = {'Id': IMAGE, 'Size': 2_400_000_000, 'Architecture': 'amd64', 'Os': 'linux',
             'Config': {'Labels': {'org.opencontainers.image.revision': REVISION}}}
    value.update(changes)
    return value


class CustomerImage(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix='jakh-customer-image-')
        self.addCleanup(temporary.cleanup)
        self.home = Path(temporary.name)
        patcher = mock.patch.object(tool.Path, 'home', lambda: self.home)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_only_a_clean_commit_whose_addons_are_the_releases_is_built(self):
        answers = {'status': '', 'rev-parse': REVISION}
        with mock.patch.object(tool, 'out', lambda *args, **kwargs: answers[args[3]]):
            revision, versions = tool.checkout()
        self.assertEqual(revision, REVISION)
        self.assertEqual(set(versions), launcher.JAKH_MODULES, 'the addons of this checkout are the release identity')
        with mock.patch.object(tool, 'out', lambda *args, **kwargs: {**answers, 'status': ' M addons/jakh_core/x.py'}[args[3]]), \
                self.assertRaisesRegex(tool.Stop, 'uncommitted'):
            tool.checkout()
        with mock.patch.object(tool, 'out', lambda *args, **kwargs: answers[args[3]]), \
                mock.patch.object(launcher, 'JAKH_MODULES', launcher.JAKH_MODULES - {'jakh_assistant'}), \
                self.assertRaisesRegex(tool.Stop, 'cut a new customer release'):
            tool.checkout()

    def test_required_modules_are_the_demo_inventory_without_localisations(self):
        required = tool.required_modules()
        inventory = json.loads((ROOT / 'deploy/runtime-modules.json').read_text())['installedModules']
        self.assertEqual(set(required), {name for name in inventory if not name.startswith('l10n_')})
        self.assertTrue(launcher.JAKH_MODULES | launcher.STANDARD_MODULES <= set(required))

    def test_build_is_the_tracked_source_at_the_commit_with_the_product_dockerfile(self):
        commands = []

        def fake_run(*args, **kwargs):
            args = [str(arg) for arg in args]
            commands.append(args)
            if args[:2] == ['docker', 'build']:
                Path(args[args.index('--iidfile') + 1]).write_text(IMAGE + '\n')
            return SimpleNamespace(returncode=0, stdout='', stderr='')
        with mock.patch.object(tool, 'run', side_effect=fake_run):
            self.assertEqual(tool.build(REVISION, str(self.home)), IMAGE)
        archive, extract, docker = commands
        self.assertEqual(archive[:4] + archive[-1:], ['git', '-C', str(tool.SOURCE), 'archive', REVISION])
        source = docker[-1]
        self.assertEqual(extract[:4], ['tar', '-C', source, '-xf'])
        self.assertEqual(docker[docker.index('--platform') + 1], 'linux/amd64')
        self.assertIn('org.opencontainers.image.revision=' + REVISION, docker)
        self.assertIn('org.opencontainers.image.version=' + launcher.EXPECTED_RELEASE, docker)
        self.assertEqual(docker[docker.index('-f') + 1], source + '/deploy/Dockerfile')
        self.assertNotIn('--push', docker)
        self.assertEqual(list(self.home.iterdir()), [], 'the unpacked source is removed')

    def shipped(self, probe=None, image=None):
        with mock.patch.multiple(tool, image_inspect=lambda reference: image or inspected(), onboarding_checks=lambda image: None,
                                 probe=lambda image, versions: probe or seen()):
            return tool.ship(IMAGE, REVISION, dict(VERSIONS))

    def test_ship_writes_the_image_identity_and_facts_that_host_and_the_launcher_accept(self):
        report = self.shipped()
        path = Path(report['shipment'])
        self.assertEqual(path, self.home / 'jakh-ship' / ('%s.json' % launcher.RELEASE_FOLDER))
        self.assertEqual(oct(path.stat().st_mode & 0o777), '0o600')
        shipment = json.loads(path.read_text())
        self.assertEqual(host.read_shipment(path), shipment, 'host.py ship-import reads exactly this')
        self.assertEqual((shipment['image_id'], shipment['source_revision'], shipment['gateway_image']),
                         (IMAGE, REVISION, tool.GATEWAY_IMAGE))
        self.assertEqual(set(shipment['facts']), set(host.tenant.IMAGE_FACTS))
        system = {'marker_sha256': 'e' * 64, 'config_sha256': 'f' * 64, 'database': 'jakh_zero', 'db_role': 'jakh_zero_app',
                  'db_ip': '10.74.0.66', 'owner_uid': 2, 'owner_login': 'owner@customer.example', 'company_id': 1,
                  'company_name': 'Zero Contracting Test', 'currency': 'AED', 'launcher_sha256': '1' * 64}
        launcher.validate_facts({**shipment['facts'], **system})
        self.assertFalse(any(name.startswith('l10n_') for name in shipment['facts']['required_modules']))
        self.assertEqual(self.shipped(), report, 'the same image ships the same file again')
        path.write_text('{}\n')
        with self.assertRaisesRegex(tool.Stop, 'different shipment'):
            self.shipped()

    def test_ship_refuses_another_commit_an_overlay_image_or_anything_the_launcher_would(self):
        cases = ((dict(image=inspected(Config={'Labels': {'org.opencontainers.image.revision': 'b' * 40}})), 'not this checkout'),
                 (dict(image=inspected(Architecture='arm64')), 'linux/amd64'),
                 (dict(probe=seen(overlays=1)), 'not a clean build'),
                 (dict(probe=seen(clean_receipt=None)), 'not a clean build'),
                 (dict(probe=seen(versions={**VERSIONS, 'jakh_core': '20.0.9.0.0'})), 'versions differ'),
                 (dict(probe=seen(included=sorted(launcher.JAKH_MODULES))), 'lacks required modules'),
                 (dict(probe=seen(entry_sha256='0' * 64)), 'start script'),
                 (dict(probe=seen(aliases_same=False)), 'same objects'),
                 (dict(probe=seen(addons_paths=tool.ADDONS_PATHS[1:])), 'addon paths'))
        for kwargs, message in cases:
            with self.subTest(message=message), self.assertRaisesRegex(tool.Stop, message):
                self.shipped(**kwargs)
        self.assertFalse((self.home / 'jakh-ship').exists(), 'nothing is written unless every check passes')

    def test_main_reports_a_refusal_without_a_traceback(self):
        with mock.patch('sys.argv', ['customer_image.py', 'ship', '--image', 'latest']), \
                mock.patch.object(tool, 'checkout', lambda: (REVISION, dict(VERSIONS))), \
                redirect_stdout(io.StringIO()), mock.patch('sys.stderr', new_callable=io.StringIO) as error, \
                self.assertRaises(SystemExit) as stopped:
            tool.main()
        self.assertEqual(stopped.exception.code, 2)
        self.assertIn('STOPPED: ship needs --image', error.getvalue())

    def test_a_failed_command_shows_the_end_of_what_it_said(self):
        failure = tool.subprocess.CalledProcessError(1, ['docker', 'run', '--rm'], output='', stderr='line 1\nModuleNotFoundError: x\n')
        with mock.patch('sys.argv', ['customer_image.py', 'ship', '--image', IMAGE]), \
                mock.patch.object(tool, 'checkout', lambda: (REVISION, dict(VERSIONS))), \
                mock.patch.object(tool, 'ship', side_effect=failure), \
                mock.patch('sys.stderr', new_callable=io.StringIO) as error, self.assertRaises(SystemExit):
            tool.main()
        self.assertIn('STOPPED: docker run --rm failed (exit 1)', error.getvalue())
        self.assertIn('ModuleNotFoundError: x', error.getvalue())

    def test_the_gateway_image_is_the_reviewed_nginx_pin(self):
        text = (ROOT / 'deploy/release/demo_r19_preview.py').read_text()
        self.assertEqual(tool.GATEWAY_IMAGE, re.search(r"^NGINX_PULL = '([^']+)'", text, re.M).group(1))
        self.assertTrue(host.BY_DIGEST.fullmatch(tool.GATEWAY_IMAGE))


if __name__ == '__main__':
    unittest.main()
