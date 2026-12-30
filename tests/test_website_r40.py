"""Verify R40's server size checks, retained assets, the parent gate read from R39's receipts and the saved counts."""
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'deploy/release'))
SPEC = importlib.util.spec_from_file_location('website_r40_test', ROOT / 'deploy/release/website_release_r40.py')
R40 = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(R40)
R39_MAIN = ('assets/index-BPcGno_g.js', 'assets/index-D3Z4NTys.css', 'assets/vendor-Ht-W5HVT.js')
IMAGE = 'sha256:' + 'a' * 64
OTHER = 'sha256:' + 'b' * 64
CLEAN = {
    'build': {'release': R40.PARENT_RELEASE, 'stage': 'build', 'image': IMAGE},
    'cutover': {'release': R40.PARENT_RELEASE, 'stage': 'cutover', 'image': IMAGE, 'results': {'failures': []}},
}


class WebsiteR40(unittest.TestCase):
    def engine_with(self, receipts):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        engine = R40.configure()
        engine.RELEASES = Path(folder.name)
        parent = engine.RELEASES / R40.PARENT_FOLDER
        parent.mkdir()
        for stage, data in receipts.items():
            (parent / ('%s.receipt.json' % stage)).write_text(json.dumps(data))
        return engine

    def test_new_identity(self):
        engine = R40.configure()
        self.assertEqual(engine.RELEASE, 'jakh-website-20261230-r40')
        self.assertEqual(engine.MANIFEST, 'deploy/release/website-r40.json')
        self.assertTrue(str(engine.SOURCE).endswith('website-20261230-r40/source'))
        self.assertEqual(engine.REHEARSAL, 'jakh-website-20261230-r40-rehearsal')
        script = (ROOT / 'deploy/release/run_website_r40.sh').read_text()
        self.assertEqual(script.count('website_release_r40.py'), 2)
        self.assertNotRegex(script, r'(?i)(?<!live )r3[0-9]')
        self.assertIn('server.env', script)
        self.assertNotRegex(script, r'instance-\d|project-[0-9a-f]{8}|us-central', 'the public script never names the server')

    def test_the_parent_comes_from_clean_r39_receipts(self):
        self.assertEqual(R40.accepted_parent(self.engine_with(CLEAN)), IMAGE)

    def test_missing_foreign_failed_or_disagreeing_receipts_stop(self):
        def changed(name, **values):
            return {**CLEAN, name: {**CLEAN[name], **values}}
        for name, receipts in {
            'no receipts': {}, 'no cut-over': {'build': CLEAN['build']}, 'no build': {'cutover': CLEAN['cutover']},
            'another release': changed('cutover', release='jakh-website-20261229-r38'),
            'another stage': changed('cutover', stage='rollback'),
            'failed checks': changed('cutover', results={'failures': ['/en/ answered 500']}),
            'no results': changed('cutover', results={}),
            'different images': changed('build', image=OTHER),
            'no image': {'build': {**CLEAN['build'], 'image': None}, 'cutover': {**CLEAN['cutover'], 'image': None}},
        }.items():
            with self.subTest(name):
                engine = self.engine_with(receipts)
                with self.assertRaisesRegex(engine.Stop, 'Nothing was changed'):
                    engine.VM_STAGES['facts'](None)

    def test_facts_refuse_a_live_image_other_than_the_accepted_r39(self):
        engine, gated = self.engine_with(CLEAN), R40.configure(IMAGE)
        with patch.object(R40, 'configure', return_value=gated) as configure, \
                patch.object(gated, 'inspect', return_value={'Image': OTHER}), patch.object(gated, 'receipt') as receipt:
            with self.assertRaisesRegex(gated.Stop, 'R40 requires the accepted R39 website image'):
                engine.VM_STAGES['facts'](None)
        configure.assert_called_once_with(IMAGE)
        receipt.assert_not_called()

    def test_reviewed_manifest_changes_only_the_pricing_text_and_keeps_every_r39_file(self):
        manifest = json.loads((ROOT / 'deploy/release/website-r40.json').read_text())
        parent = json.loads((ROOT / 'deploy/release/website-r39.json').read_text())
        self.assertEqual(manifest['release'], 'jakh-website-20261230-r40')
        self.assertEqual((manifest['pages'], manifest['redirects']), (parent['pages'], parent['redirects']))
        self.assertEqual(set(parent['files']) - set(manifest['files']), set())
        added = sorted(set(manifest['files']) - set(parent['files']))
        self.assertRegex(' '.join(added), r'^assets/index-[\w-]{8}\.js$', 'only a new main script')
        for name in R39_MAIN:
            self.assertEqual(manifest['files'][name], parent['files'][name], name)
        for key in ('runtime_lock_sha256', 'runtime_files', 'server_files', 'server_index_sha256', 'expect_headers'):
            self.assertEqual(manifest[key], parent[key], key)
        self.assertNotEqual(manifest['chat_knowledge_sha256'], parent['chat_knowledge_sha256'], 'Ask JAKH reads the Pricing page too')
        self.assertNotEqual(manifest['gateway_map_sha256'], parent['gateway_map_sha256'], 'the route map names every file, so a new script needs a new map')
        for key, checks, new in (('expect_text', R40.EXPECT_TEXT, R40.EXPECT_TEXT_NEW), ('expect_absent', R40.EXPECT_ABSENT, R40.EXPECT_ABSENT_NEW)):
            for path, text in checks.items():
                self.assertEqual(manifest[key][path], text)
            self.assertEqual(manifest[key], {**parent[key], **new}, 'every earlier check still runs')

    def test_the_customer_server_runbook_creates_the_published_size(self):
        runbook = (ROOT / 'deploy/CUSTOMER-SERVER-RUNBOOK.md').read_text()
        self.assertIn('--machine-type e2-standard-4 ', runbook)
        self.assertIn('--boot-disk-size 100GB ', runbook)
        self.assertIn('4 vCPU / 16 GB', runbook)
        self.assertNotRegex(runbook, r'e2-standard-2|2 vCPU|\b50 ?GB')

    def test_the_new_route_map_keeps_every_live_address(self):
        candidate = ROOT / 'gateway/marketing-routes.candidate.conf'
        if not candidate.exists():
            self.skipTest('Build the route map first')
        routes = candidate.read_text()
        parent = json.loads((ROOT / 'deploy/release/website-r39.json').read_text())
        public = [path for page in parent['pages'] for path in (page, page[:-1], page + 'index.html')]
        public += ['/' + name for name in parent['files'] if name.startswith(('assets/', 'licenses/'))]
        for path in public:
            self.assertIn('"%s" jakh_landing;' % path, routes)
        self.assertIn('"/api/steps" jakh_landing;', routes)

    def test_counted_steps_are_saved_before_the_switch_and_never_stop_it(self):
        order = []
        stage = R40.keeping_steps(lambda args: order.append(('stage', args)) or 'done', lambda: order.append('saved'))
        self.assertEqual((stage('args'), order), ('done', ['saved', ('stage', 'args')]))

        def broken():
            raise OSError('no docker here')
        with patch('builtins.print') as printed:
            self.assertEqual(R40.keeping_steps(lambda args: 'done', broken)(None), 'done')
        self.assertIn('were not saved (OSError)', printed.call_args.args[0])
        stages = R40.configure().VM_STAGES
        self.assertEqual({name: stages[name].__qualname__ for name in ('cutover', 'rollback')}, dict.fromkeys(('cutover', 'rollback'), 'keeping_steps.<locals>.run'))

    def test_retained_r39_files_are_the_reviewed_bytes(self):
        parent = json.loads((ROOT / 'deploy/release/website-r39.json').read_text())
        retained = {item['path']: item['sha256'] for item in json.loads((ROOT / 'website/deploy/retained-assets.json').read_text())['files']}
        for name in R39_MAIN:
            data = (ROOT / 'website/public' / name).read_bytes()
            self.assertEqual(hashlib.sha256(data).hexdigest(), parent['files'][name], name)
            self.assertEqual(retained[name], parent['files'][name], name)
