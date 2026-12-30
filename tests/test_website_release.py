"""Website release controller safety gates, with Docker simulated (no containers are touched)."""
import gzip
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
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

    def test_header_checks_need_each_header_once_with_its_value(self):
        # R10 (inspection of 24 October 2026): nosniff and the referrer policy were sent twice.
        wanted = release.security_headers(release.PAGE_POLICY)
        manifest = {'expect_headers': {'/en/': wanted}}
        website = sorted(wanted.items())
        gateway = [('strict-transport-security', 'max-age=31536000'), ('x-content-type-options', 'nosniff'),
                   ('referrer-policy', 'strict-origin-when-cross-origin')]
        self.assertEqual(release.header_checks(lambda path: website, manifest, gateway=False), [])
        self.assertEqual(release.header_checks(lambda path: website + gateway, manifest, gateway=True), [])
        twice = website + gateway + [('x-content-type-options', 'nosniff')]
        self.assertEqual(release.header_checks(lambda path: twice, manifest, gateway=True), ['/en/ x-content-type-options sent 2 times'])
        self.assertEqual(release.header_checks(lambda path: website, manifest, gateway=True),
                         ['/en/ %s sent 0 times' % name for name in release.GATEWAY_HEADERS])
        other = [(k, 'SAMEORIGIN' if k == 'x-frame-options' else v) for k, v in website if k != 'permissions-policy']
        self.assertEqual(release.header_checks(lambda path: other, manifest, gateway=False),
                         ['/en/ x-frame-options: SAMEORIGIN', '/en/ permissions-policy: missing'])
        self.assertEqual(release.header_checks(lambda path: [], {}, gateway=True), [], 'no expectations, nothing asked')

    def test_requests_through_the_gateway_keep_repeated_headers(self):
        import http.server
        import threading

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(404 if self.path == '/missing' else 200)
                self.send_header('X-Content-Type-Options', 'nosniff')
                self.send_header('X-Content-Type-Options', 'nosniff')
                self.send_header('X-Host', self.headers.get('Host'))
                self.end_headers()
                self.wfile.write(b'body')

            def log_message(self, *args):
                pass
        server = http.server.HTTPServer(('127.0.0.1', 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        for path, status in (('/en/', 200), ('/missing', 404)):
            got, headers, body = release.http_full(server.server_address[1], path)
            self.assertEqual((got, body), (status, 'body'))
            self.assertEqual([v for k, v in headers if k == 'x-content-type-options'], ['nosniff', 'nosniff'])
            self.assertIn(('x-host', 'jakh.net'), headers)
        self.assertEqual(release.http(server.server_address[1], '/en/'), (200, 'body'))

    @unittest.skipUnless(shutil.which('node'), 'Node reads the policies from website/server/index.mjs')
    def test_the_expected_headers_are_the_ones_the_website_sends(self):
        source = (ROOT / 'website/server/index.mjs').read_text()
        result = subprocess.run(['node', '--input-type=module', '-e',
                                 'const m = await import(process.argv[1]); console.log(JSON.stringify([m.PAGE_POLICY, m.DOWNLOAD_POLICY]))',
                                 (ROOT / 'website/server/index.mjs').as_uri()], capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), [release.PAGE_POLICY, release.DOWNLOAD_POLICY])
        for name, value in release.security_headers('').items():
            if name != 'content-security-policy':
                header = '-'.join(part.capitalize() for part in name.split('-'))
                self.assertIn("'%s': '%s'" % (header, value), source)
        manifest = json.loads((ROOT / release.MANIFEST).read_text())
        self.assertEqual(manifest['expect_headers']['/en/'], release.security_headers(release.PAGE_POLICY))
        self.assertEqual(manifest['expect_headers']['/downloads/jakh-cost-report-en.html'],
                         release.security_headers(release.DOWNLOAD_POLICY))

    @unittest.skipUnless(shutil.which('node'), 'Node runs the rehearsal script inside the website image')
    def test_the_rehearsal_fetches_every_path_the_site_checks_read(self):
        assets = ['/assets/index-old.css', '/assets/index-old.js']
        for name in ('website-r13.json', 'website-r14.json', 'website-r15.json'):
            with self.subTest(manifest=name):
                manifest = json.loads((ROOT / 'deploy/release' / name).read_text())
                fetched = release.checked_paths(manifest, assets)
                self.assertEqual(len(fetched), len(set(fetched)))
                read = []

                def get(path):
                    read.append(path)
                    return 200, ''
                release.site_checks(get, manifest, assets)
                self.assertEqual(sorted(set(read) - set(fetched)), [], 'read but never fetched')
        r14 = json.loads((ROOT / 'deploy/release/website-r14.json').read_text())
        self.assertIn('/ar/?r14=ai', release.checked_paths(r14, assets))

    def test_the_rehearsal_script_returns_pages_and_header_pairs(self):
        import http.server
        import threading

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(200 if self.path == '/en/' else 404)
                self.send_header('Content-Security-Policy', release.PAGE_POLICY)
                self.end_headers()
                self.wfile.write(b'page ' + self.path.encode())

            def log_message(self, *args):
                pass
        server = http.server.HTTPServer(('127.0.0.1', 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        script = release.rehearsal_script(['/en/', '/x'], ['/en/']).replace('127.0.0.1:4173', '127.0.0.1:%d' % server.server_address[1])
        result = subprocess.run(['node', '--input-type=module', '-'], input=script.encode(), capture_output=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr.decode())
        fetched = json.loads(result.stdout)
        self.assertEqual(fetched['pages'], {'/en/': [200, 'page /en/'], '/x': [404, 'page /x']})
        self.assertIn(['content-security-policy', release.PAGE_POLICY], fetched['headers']['/en/'])

    def test_reviewed_manifest_matches_the_route_registry(self):
        # The newest reviewed manifest (website R40) must match the current route registry;
        # the R12/R13 manifests stay as historical records of 58 pages, R14 to R16's of 68, R17's of 72, R18's and R19's of 74,
        # R20 to R22's of 72, R34's and R35's of 80, R36's to R40's of 72.
        manifest = json.loads((ROOT / 'deploy/release/website-r40.json').read_text())
        routes = json.loads((ROOT / 'website/scripts/content/route-data.json').read_text())
        self.assertEqual(manifest['release'], 'jakh-website-20261230-r40')
        self.assertEqual(sorted(manifest['pages']), sorted(route['path'] for route in routes))
        # R14/R15 check some pages twice through a query-string variant of the same document.
        # R23 also checks the assistant's status answer, which is an endpoint, not a page.
        for path in manifest['expect_text']:
            self.assertIn(path.split('?')[0], manifest['pages'] + ['/api/chat', '/api/steps', '/sitemap.xml'])


if __name__ == '__main__':
    unittest.main()
