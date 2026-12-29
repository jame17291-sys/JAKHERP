"""Verify the R36 removal of the country pages, retained assets and the parent gate read from R35's receipts."""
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
SPEC = importlib.util.spec_from_file_location('website_r36_test', ROOT / 'deploy/release/website_release_r36.py')
R36 = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(R36)
DIST = ROOT / 'website/dist/client'
R35_MAIN = ('assets/index-CYwGRaVi.js', 'assets/index-BhbUAH1O.css', 'assets/vendor-C35vrKDC.js')
IMAGE = 'sha256:' + 'a' * 64
OTHER = 'sha256:' + 'b' * 64
CLEAN = {
    'build': {'release': R36.PARENT_RELEASE, 'stage': 'build', 'image': IMAGE},
    'cutover': {'release': R36.PARENT_RELEASE, 'stage': 'cutover', 'image': IMAGE, 'results': {'failures': []}},
}


class WebsiteR36(unittest.TestCase):
    def engine_with(self, receipts):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        engine = R36.configure()
        engine.RELEASES = Path(folder.name)
        parent = engine.RELEASES / R36.PARENT_FOLDER
        parent.mkdir()
        for stage, data in receipts.items():
            (parent / ('%s.receipt.json' % stage)).write_text(json.dumps(data))
        return engine

    def test_new_identity(self):
        engine = R36.configure()
        self.assertEqual(engine.RELEASE, 'jakh-website-20261229-r36')
        self.assertEqual(engine.MANIFEST, 'deploy/release/website-r36.json')
        self.assertTrue(str(engine.SOURCE).endswith('website-20261229-r36/source'))
        self.assertEqual(engine.REHEARSAL, 'jakh-website-20261229-r36-rehearsal')
        script = (ROOT / 'deploy/release/run_website_r36.sh').read_text()
        self.assertEqual(script.count('website_release_r36.py'), 2)
        self.assertNotRegex(script, r'(?i)(?<!live )r3[0-5]')
        self.assertIn('server.env', script)
        self.assertNotRegex(script, r'instance-\d|project-[0-9a-f]{8}|us-central', 'the public script never names the server')

    def test_the_parent_comes_from_clean_r35_receipts(self):
        self.assertEqual(R36.accepted_parent(self.engine_with(CLEAN)), IMAGE)

    def test_missing_foreign_failed_or_disagreeing_receipts_stop(self):
        def changed(name, **values):
            return {**CLEAN, name: {**CLEAN[name], **values}}
        for name, receipts in {
            'no receipts': {}, 'no cut-over': {'build': CLEAN['build']}, 'no build': {'cutover': CLEAN['cutover']},
            'another release': changed('cutover', release='jakh-website-20261228-r34'),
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

    def test_facts_refuse_a_live_image_other_than_the_accepted_r35(self):
        engine, gated = self.engine_with(CLEAN), R36.configure(IMAGE)
        with patch.object(R36, 'configure', return_value=gated) as configure, \
                patch.object(gated, 'inspect', return_value={'Image': OTHER}), patch.object(gated, 'receipt') as receipt:
            with self.assertRaisesRegex(gated.Stop, 'R36 requires the accepted R35 website image'):
                engine.VM_STAGES['facts'](None)
        configure.assert_called_once_with(IMAGE)
        receipt.assert_not_called()

    def test_reviewed_manifest_drops_only_the_country_pages_and_keeps_every_r35_file(self):
        manifest = json.loads((ROOT / 'deploy/release/website-r36.json').read_text())
        parent = json.loads((ROOT / 'deploy/release/website-r35.json').read_text())
        self.assertEqual(manifest['release'], 'jakh-website-20261229-r36')
        self.assertEqual((len(manifest['pages']), manifest['redirects']), (72, 176))
        self.assertEqual(manifest['pages'], [page for page in parent['pages'] if page not in R36.RETIRED_PAGES])
        self.assertEqual(set(parent['files']) - set(manifest['files']), {page.strip('/') + '/index.html' for page in R36.RETIRED_PAGES})
        for name in R35_MAIN:
            self.assertEqual(manifest['files'][name], parent['files'][name], name)
        for key in ('runtime_lock_sha256', 'runtime_files', 'expect_headers'):
            self.assertEqual(manifest[key], parent[key], key)
        for name in ('chat.mjs', 'enquiries.mjs'):
            self.assertEqual(manifest['server_files'][name], parent['server_files'][name], name)
        for path, text in R36.EXPECT_TEXT.items():
            self.assertEqual(manifest['expect_text'][path], text)
        for path, text in R36.EXPECT_ABSENT.items():
            self.assertEqual(manifest['expect_absent'][path], text)
        for path in [*manifest['expect_text'], *manifest['expect_absent']]:
            self.assertNotIn(path.split('?')[0], R36.RETIRED_PAGES, path)
        self.assertNotIn('Countries', ' '.join(manifest['expect_text'].values()))
        self.assertIn('/en/partners/?r23=commission', manifest['expect_text'], 'the partner checks still run')

    def test_retained_r35_scripts_are_the_live_bytes(self):
        parent = json.loads((ROOT / 'deploy/release/website-r35.json').read_text())
        retained = {item['path']: item['sha256'] for item in json.loads((ROOT / 'website/deploy/retained-assets.json').read_text())['files']}
        for name in (R35_MAIN[0], R35_MAIN[2]):
            data = (ROOT / 'website/public' / name).read_bytes()
            self.assertEqual(hashlib.sha256(data).hexdigest(), parent['files'][name], name)
            self.assertEqual(retained[name], parent['files'][name], name)

    def test_current_build_matches_the_reviewed_manifest(self):
        routes = DIST / 'site-routes.json'
        if not routes.exists():
            self.skipTest('Build the reviewed website first')
        engine = R36.configure()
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
            if path in redirects:
                return 308, ''
            if path in pages:
                return 200, (DIST / pages[path]).read_text()
            public = path in ('/robots.txt', '/sitemap.xml', '/favicon.ico') or path.startswith(('/assets/', '/licenses/'))
            file = DIST / path.lstrip('/')
            return (200, file.read_bytes().decode(errors='replace')) if public and file.is_file() else (404, not_found)
        result = engine.site_checks(get, manifest, ['/' + name for name in R35_MAIN])
        self.assertEqual(result['failures'], [])
        self.assertEqual(result['pages_ok'], 72)
        self.assertTrue(set(R36.RETIRED_PAGES) <= set(engine.checked_paths(manifest, [])), 'the rehearsal fetches the old addresses')

        def still_a_page(path):
            return (200, 'old page') if path == R36.RETIRED_PAGES[0] else get(path)
        self.assertEqual(engine.site_checks(still_a_page, manifest, [])['failures'],
                         ['%s answered 200 instead of forwarding' % R36.RETIRED_PAGES[0]])
