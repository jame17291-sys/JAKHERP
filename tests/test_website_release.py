"""Website release controller safety gates, with Docker simulated (no containers are touched)."""
import gzip
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('jakh_website_release', ROOT / 'deploy/release/website_release.py')
release = importlib.util.module_from_spec(spec)
spec.loader.exec_module(release)


class WebsiteRelease(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='jakh-website-release-')
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        patcher = mock.patch.object(release, 'RELEASE_ROOT', self.root / 'release')
        patcher.start()
        self.addCleanup(patcher.stop)

    def checkout(self):
        checkout = self.root / 'checkout'
        dist = checkout / 'website/dist/client'
        (dist / 'en').mkdir(parents=True)
        (checkout / 'website/server').mkdir(parents=True)
        (checkout / 'gateway').mkdir()
        (dist / 'en/index.html').write_text('<h1>Home</h1>')
        (dist / 'en/index.html.gz').write_bytes(gzip.compress(b'<h1>Home</h1>'))
        (dist / 'site-routes.json').write_text(json.dumps({'pages': [{'path': '/en/'}], 'redirects': [{}]}))
        (checkout / 'website/server/index.mjs').write_text('export {};\n')
        (checkout / 'gateway/marketing-routes.candidate.conf').write_text('"/en/" jakh_landing;\n')
        return checkout

    def test_reviewed_build_passes_and_any_change_stops(self):
        checkout = self.checkout()
        manifest = release.make_manifest(checkout)
        release.verify_build(checkout, manifest)
        dist = checkout / 'website/dist/client'
        (dist / 'en/extra.html').write_text('x')
        with self.assertRaisesRegex(release.Stop, 'differs from the reviewed manifest'):
            release.verify_build(checkout, manifest)
        (dist / 'en/extra.html').unlink()
        (dist / 'en/index.html.gz').write_bytes(gzip.compress(b'<h1>Other</h1>'))
        with self.assertRaisesRegex(release.Stop, 'Compressed file differs'):
            release.verify_build(checkout, manifest)
        (dist / 'en/index.html.gz').write_bytes(gzip.compress(b'<h1>Home</h1>'))
        (checkout / 'gateway/marketing-routes.candidate.conf').write_text('"/" jakh_landing;\n')
        with self.assertRaisesRegex(release.Stop, 'route map differs'):
            release.verify_build(checkout, manifest)

    def test_route_map_may_only_add_routes(self):
        removed, added = release.only_additions('"/a" x;\n"/b" x;\n', '"/a" x;\n"/b" x;\n"/c" x;\n')
        self.assertEqual((removed, added), ([], ['"/c" x;']))
        removed, _ = release.only_additions('"/a" x;\n"/b" x;\n', '"/a" x;\n"/c" x;\n')
        self.assertEqual(removed, ['"/b" x;'])

    def test_vm_stages_refuse_to_run_out_of_order(self):
        with mock.patch.multiple(release, inspect=mock.Mock(side_effect=AssertionError('no Docker'))):
            for stage, missing in ((release.stage_build, 'facts'), (release.stage_cutover, 'facts'),
                                   (release.stage_rollback, 'cutover-intent')):
                with self.assertRaisesRegex(release.Stop, 'Stage "%s" has not completed yet' % missing):
                    stage(None)

    def test_copied_compose_folder_may_change_only_the_image(self):
        old = {'image': 'sha256:old', 'env_file': ['/r/old/web/intake.env'], 'environment': {'A': '1'}}
        new = {'image': 'sha256:new', 'env_file': ['/r/new/web/intake.env'], 'environment': {'A': '1'}}
        self.assertTrue(release.same_except_image(old, new, Path('/r/old/web'), Path('/r/new/web')))
        # The VM's build context sits beside the folder (../jakh-landing); up never builds.
        old['build'] = {'context': '/r/old/jakh-landing', 'dockerfile': 'Dockerfile'}
        new['build'] = {'context': '/r/new/jakh-landing', 'dockerfile': 'Dockerfile'}
        self.assertTrue(release.same_except_image(old, new, Path('/r/old/web'), Path('/r/new/web')))
        new['environment'] = {'A': '2'}
        self.assertFalse(release.same_except_image(old, new, Path('/r/old/web'), Path('/r/new/web')))

    def test_the_erp_sign_in_check_accepts_the_website_only_redirect_to_the_demo(self):
        import http.server
        import threading
        answers = {}

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                status, location = answers['now']
                self.send_response(status)
                if location:
                    self.send_header('Location', location)
                self.end_headers()

            def log_message(self, *args):
                pass
        server = http.server.HTTPServer(('127.0.0.1', 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.shutdown)
        port = server.server_address[1]
        for answer, expected in (((200, None), True), ((302, 'https://demo.jakh.net/web/login'), True),
                                 ((302, 'https://elsewhere.example/web/login'), False), ((502, None), False)):
            answers['now'] = answer
            with self.subTest(answer=answer):
                self.assertEqual(release.erp_answers(port), expected)

    def test_site_checks_report_every_failure(self):
        manifest = {'pages': ['/en/', '/en/roles/'], 'expect_text': {'/en/roles/': 'Everyone'}}
        responses = {'/en/': (200, ''), '/en/roles/': (200, 'nothing new'), '/assets/old.js': (404, ''),
                     '/en/roles': (308, ''), '/ar/roles': (200, '')}
        results = release.site_checks(lambda path: responses[path], manifest, ['/assets/old.js'])
        self.assertEqual(results['failures'], ['/assets/old.js 404', '/ar/roles 200', '/en/roles/ lacks its new text'])
        manifest['expect_absent'] = {'/en/': 'release-badge'}
        responses['/en/'] = (200, '<span class="release-badge">Next release</span>')
        results = release.site_checks(lambda path: responses[path], manifest, [])
        self.assertIn('/en/ still shows release-badge', results['failures'])

    def test_reviewed_manifest_matches_the_route_registry(self):
        manifest = json.loads((ROOT / release.MANIFEST).read_text())
        routes = json.loads((ROOT / 'website/scripts/content/route-data.json').read_text())
        self.assertEqual(manifest['release'], release.RELEASE)
        self.assertEqual(sorted(manifest['pages']), sorted(route['path'] for route in routes))
        for path in manifest['expect_text']:
            self.assertIn(path, manifest['pages'])


if __name__ == '__main__':
    unittest.main()
