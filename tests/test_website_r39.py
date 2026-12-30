"""Verify R39's page, Help and step checks, retained assets, the parent gate read from R39's receipts and the saved counts."""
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
SPEC = importlib.util.spec_from_file_location('website_r39_test', ROOT / 'deploy/release/website_release_r39.py')
R39 = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(R39)
DIST = ROOT / 'website/dist/client'
R38_MAIN = ('assets/index-DGQ6qHuk.js', 'assets/index-DrJ3LQkV.css', 'assets/vendor-Y1CFmdPF.js')
IMAGE = 'sha256:' + 'a' * 64
OTHER = 'sha256:' + 'b' * 64
CLEAN = {
    'build': {'release': R39.PARENT_RELEASE, 'stage': 'build', 'image': IMAGE},
    'cutover': {'release': R39.PARENT_RELEASE, 'stage': 'cutover', 'image': IMAGE, 'results': {'failures': []}},
}


class WebsiteR39(unittest.TestCase):
    def engine_with(self, receipts):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        engine = R39.configure()
        engine.RELEASES = Path(folder.name)
        parent = engine.RELEASES / R39.PARENT_FOLDER
        parent.mkdir()
        for stage, data in receipts.items():
            (parent / ('%s.receipt.json' % stage)).write_text(json.dumps(data))
        return engine

    def test_new_identity(self):
        engine = R39.configure()
        self.assertEqual(engine.RELEASE, 'jakh-website-20261230-r39')
        self.assertEqual(engine.MANIFEST, 'deploy/release/website-r39.json')
        self.assertTrue(str(engine.SOURCE).endswith('website-20261230-r39/source'))
        self.assertEqual(engine.REHEARSAL, 'jakh-website-20261230-r39-rehearsal')
        script = (ROOT / 'deploy/release/run_website_r39.sh').read_text()
        self.assertEqual(script.count('website_release_r39.py'), 2)
        self.assertNotRegex(script, r'(?i)(?<!live )r3[0-8]')
        self.assertIn('server.env', script)
        self.assertNotRegex(script, r'instance-\d|project-[0-9a-f]{8}|us-central', 'the public script never names the server')

    def test_the_parent_comes_from_clean_r38_receipts(self):
        self.assertEqual(R39.accepted_parent(self.engine_with(CLEAN)), IMAGE)

    def test_missing_foreign_failed_or_disagreeing_receipts_stop(self):
        def changed(name, **values):
            return {**CLEAN, name: {**CLEAN[name], **values}}
        for name, receipts in {
            'no receipts': {}, 'no cut-over': {'build': CLEAN['build']}, 'no build': {'cutover': CLEAN['cutover']},
            'another release': changed('cutover', release='jakh-website-20261229-r37'),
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

    def test_facts_refuse_a_live_image_other_than_the_accepted_r38(self):
        engine, gated = self.engine_with(CLEAN), R39.configure(IMAGE)
        with patch.object(R39, 'configure', return_value=gated) as configure, \
                patch.object(gated, 'inspect', return_value={'Image': OTHER}), patch.object(gated, 'receipt') as receipt:
            with self.assertRaisesRegex(gated.Stop, 'R39 requires the accepted R38 website image'):
                engine.VM_STAGES['facts'](None)
        configure.assert_called_once_with(IMAGE)
        receipt.assert_not_called()

    def test_reviewed_manifest_swaps_solutions_for_help_and_keeps_every_other_r38_file(self):
        manifest = json.loads((ROOT / 'deploy/release/website-r39.json').read_text())
        parent = json.loads((ROOT / 'deploy/release/website-r38.json').read_text())
        self.assertEqual(manifest['release'], 'jakh-website-20261230-r39')
        self.assertEqual(set(parent['pages']) - set(manifest['pages']), set(R39.RETIRED_SOLUTIONS))
        self.assertEqual(set(manifest['pages']) - set(parent['pages']), {'/en/help/', '/ar/help/'})
        self.assertEqual((len(manifest['pages']), manifest['redirects']), (72, 182))
        self.assertEqual(set(parent['files']) - set(manifest['files']), {'en/solutions/index.html', 'ar/solutions/index.html'})
        added = sorted(set(manifest['files']) - set(parent['files']))
        self.assertEqual(sum(name.startswith('assets/') for name in added), 3, 'a new main script, stylesheet and vendor chunk')
        self.assertEqual(len(added), 5)
        for name in R38_MAIN:
            self.assertEqual(manifest['files'][name], parent['files'][name], name)
        for key in ('runtime_lock_sha256', 'runtime_files', 'expect_headers'):
            self.assertEqual(manifest[key], parent[key], key)
        changed = {name for name, digest in manifest['server_files'].items() if digest != parent['server_files'][name]}
        self.assertEqual(changed, {'index.mjs'}, 'only the page server changes: enquiries and the assistant stay as they were')
        for key, checks in (('expect_text', R39.EXPECT_TEXT), ('expect_absent', R39.EXPECT_ABSENT)):
            for path, text in checks.items():
                self.assertEqual(manifest[key][path], text)
        dropped = {path for key in ('expect_text', 'expect_absent') for path in set(parent[key]) - set(manifest[key])}
        self.assertEqual(dropped, set(R39.CHANGED), 'no other earlier check is dropped')
        self.assertIn('/en/partners/?r23=commission', manifest['expect_text'], 'the partner checks still run')

    def test_the_new_route_map_keeps_every_live_address(self):
        candidate = ROOT / 'gateway/marketing-routes.candidate.conf'
        if not candidate.exists():
            self.skipTest('Build the route map first')
        routes = candidate.read_text()
        parent = json.loads((ROOT / 'deploy/release/website-r38.json').read_text())
        public = [path for page in parent['pages'] for path in (page, page[:-1], page + 'index.html')]
        public += ['/' + name for name in parent['files'] if name.startswith(('assets/', 'licenses/'))]
        for path in public:
            self.assertIn('"%s" jakh_landing;' % path, routes)
        self.assertIn('"/api/steps" jakh_landing;', routes)

    def test_counted_steps_are_saved_before_the_switch_and_never_stop_it(self):
        order = []
        stage = R39.keeping_steps(lambda args: order.append(('stage', args)) or 'done', lambda: order.append('saved'))
        self.assertEqual((stage('args'), order), ('done', ['saved', ('stage', 'args')]))

        def broken():
            raise OSError('no docker here')
        with patch('builtins.print') as printed:
            self.assertEqual(R39.keeping_steps(lambda args: 'done', broken)(None), 'done')
        self.assertIn('were not saved (OSError)', printed.call_args.args[0])
        stages = R39.configure().VM_STAGES
        self.assertEqual({name: stages[name].__qualname__ for name in ('cutover', 'rollback')}, dict.fromkeys(('cutover', 'rollback'), 'keeping_steps.<locals>.run'))

    def test_retained_r38_files_are_the_reviewed_bytes(self):
        parent = json.loads((ROOT / 'deploy/release/website-r38.json').read_text())
        retained = {item['path']: item['sha256'] for item in json.loads((ROOT / 'website/deploy/retained-assets.json').read_text())['files']}
        for name in R38_MAIN:
            data = (ROOT / 'website/public' / name).read_bytes()
            self.assertEqual(hashlib.sha256(data).hexdigest(), parent['files'][name], name)
            self.assertEqual(retained[name], parent['files'][name], name)

    def test_current_build_matches_the_reviewed_manifest(self):
        routes = DIST / 'site-routes.json'
        if not routes.exists():
            self.skipTest('Build the reviewed website first')
        engine = R39.configure()
        manifest = json.loads((ROOT / engine.MANIFEST).read_text())
        self.assertEqual(engine.make_manifest(ROOT), manifest)
        engine.verify_build(ROOT, manifest)
        registry = json.loads(routes.read_text())
        pages = {page['path']: page['file'] for page in registry['pages']}
        redirects = {item['from'] for item in registry['redirects']}
        not_found = (DIST / '404.html').read_text()

        def get(path):   # as website/server/index.mjs answers
            path = path.split('?')[0]
            if path == '/api/chat':
                return 200, '{"available":false}'
            if path == '/api/steps':
                return 200, '{"steps":["tour_opened","video_played","form_started","form_sent"]}'
            if path in redirects:
                return 308, ''
            if path in pages:
                return 200, (DIST / pages[path]).read_text()
            public = path in ('/robots.txt', '/sitemap.xml', '/favicon.ico') or path.startswith(('/assets/', '/licenses/'))
            file = DIST / path.lstrip('/')
            return (200, file.read_bytes().decode(errors='replace')) if public and file.is_file() else (404, not_found)
        result = engine.site_checks(get, manifest, ['/' + name for name in R38_MAIN])
        self.assertEqual(result['failures'], [])
        self.assertEqual(result['pages_ok'], 72)
        self.assertTrue(set(R39.RETIRED_PAGES) <= set(engine.checked_paths(manifest, [])), 'the rehearsal fetches the old addresses')

        def old_menu(path):
            status, body = get(path)
            return (status, body + R39.SOLUTIONS_MENU) if path == '/en/help/' else (status, body)
        self.assertEqual(engine.site_checks(old_menu, manifest, [])['failures'], ['/en/help/: still has the Solutions menu'])

        def still_a_page(path):
            return (200, 'old page') if path == R39.RETIRED_PAGES[0] else get(path)
        self.assertEqual(engine.site_checks(still_a_page, manifest, [])['failures'],
                         ['%s answered 200 instead of forwarding' % R39.RETIRED_PAGES[0]])
