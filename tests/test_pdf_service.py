"""The sandboxed PDF service: token, size and concurrency limits, with the browser stubbed."""
import base64
import errno
import http.client
import importlib.util
import io
import json
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest import mock
from http.server import ThreadingHTTPServer

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'addons/jakh_operations'))
spec = importlib.util.spec_from_file_location('jakh_pdf_service', ROOT / 'addons/jakh_operations/pdf_service.py')
service = importlib.util.module_from_spec(spec)
spec.loader.exec_module(service)

TOKEN = 't' * 40


class PdfService(unittest.TestCase):
    def start(self, slots=None, render=None):
        calls = []

        def fake_render(documents, binary):
            calls.append((documents, binary))
            return [b'%PDF-1.4 synthetic ' + document[:8] for document in documents]
        handler = service.make_handler(TOKEN, '/opt/chromium', slots or threading.BoundedSemaphore(2), render or fake_render)
        server = ThreadingHTTPServer(('127.0.0.1', 0), handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        return server.server_address[1], calls

    def request(self, port, method, path, body=None, headers=None):
        connection = http.client.HTTPConnection('127.0.0.1', port, timeout=10)
        connection.request(method, path, body=body, headers=headers or {})
        response = connection.getresponse()
        data = response.read()
        connection.close()
        return response.status, json.loads(data) if data else None

    def body(self, *documents):
        return json.dumps({'documents': [base64.b64encode(document).decode() for document in documents]}).encode()

    def test_renders_with_the_token_and_refuses_without_it(self):
        port, calls = self.start()
        self.assertEqual(self.request(port, 'GET', '/health'), (200, {'ok': True, 'browser': True}))
        for headers in ({}, {'X-JAKH-PDF-Token': 'wrong'}):
            status, _ = self.request(port, 'POST', '/render', self.body(b'<html>a</html>'), headers)
            self.assertEqual(status, 403)
        self.assertFalse(calls)
        status, payload = self.request(port, 'POST', '/render', self.body(b'<html>one</html>', b'<html>two</html>'),
                                       {'X-JAKH-PDF-Token': TOKEN})
        self.assertEqual(status, 200)
        self.assertEqual([base64.b64decode(pdf)[:5] for pdf in payload['pdfs']], [b'%PDF-', b'%PDF-'])
        self.assertEqual(calls[0][0], [b'<html>one</html>', b'<html>two</html>'])

    def test_malformed_and_oversize_requests_are_refused_before_rendering(self):
        port, calls = self.start()
        token = {'X-JAKH-PDF-Token': TOKEN}
        for body in (b'not json', json.dumps({'documents': 'x'}).encode(), json.dumps({'documents': []}).encode(),
                     json.dumps({'documents': ['@@@']}).encode()):
            self.assertEqual(self.request(port, 'POST', '/render', body, token)[0], 400, body)
        connection = http.client.HTTPConnection('127.0.0.1', port, timeout=10)
        connection.putrequest('POST', '/render')
        connection.putheader('X-JAKH-PDF-Token', TOKEN)
        connection.putheader('Content-Length', str(service.MAX_BODY + 1))
        connection.endheaders()
        self.assertEqual(connection.getresponse().status, 413)
        connection.close()
        with mock.patch.object(service.pdf_browser, 'MAX_HTML', 4):
            self.assertEqual(self.request(port, 'POST', '/render', self.body(b'<html>too long</html>'), token)[0], 400)
        self.assertFalse(calls)

    def test_busy_service_answers_503(self):
        slots = threading.BoundedSemaphore(1)
        slots.acquire()
        port, calls = self.start(slots=slots)
        with mock.patch.object(service, 'WAIT_SECONDS', 0.1):
            status, payload = self.request(port, 'POST', '/render', self.body(b'<html>x</html>'), {'X-JAKH-PDF-Token': TOKEN})
        self.assertEqual((status, payload), (503, {'error': 'busy'}))
        self.assertFalse(calls)

    def test_a_refused_render_logs_only_its_reason_code(self):
        # 15 November 2026: the live service answered 422 for every print and logged only "POST 422".
        cases = ((ValueError('chromium-start-failed'), 'chromium-start-failed'),
                 (ValueError('chromium-timeout'), 'chromium-timeout'),
                 (ValueError('<p>Confidential project note</p>'), 'render-failed'),
                 (FileNotFoundError(errno.ENOENT, 'No such file', '/opt/confidential/report.html'), 'os-error-enoent'),
                 (BlockingIOError(errno.EAGAIN, 'Resource temporarily unavailable'), 'os-error-eagain'))
        for error, code in cases:
            def failing(documents, binary, error=error):
                raise error
            port, _calls = self.start(render=failing)
            with self.subTest(code=code), mock.patch('sys.stderr', new_callable=io.StringIO) as log:
                status, payload = self.request(port, 'POST', '/render', self.body(b'<html>Confidential</html>'),
                                               {'X-JAKH-PDF-Token': TOKEN})
                self.assertEqual((status, payload), (422, {'error': code}))
                lines = [line for line in log.getvalue().splitlines() if line.startswith('render refused 422: ')]
                self.assertEqual(len(lines), 1, log.getvalue())
                self.assertTrue(lines[0].startswith('render refused 422: %s' % code), lines[0])
                self.assertNotIn('onfidential', log.getvalue())

    def test_token_file_is_required(self):
        with tempfile.NamedTemporaryFile('w', suffix='.token') as short:
            short.write('short'); short.flush()
            for environment in ({}, {'JAKH_PDF_SERVICE_TOKEN_FILE': short.name}):
                with mock.patch.dict('os.environ', environment, clear=True), self.assertRaises(SystemExit):
                    service.load_token()


if __name__ == '__main__':
    unittest.main()
