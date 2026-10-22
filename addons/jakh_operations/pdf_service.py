#!/usr/bin/env python3
"""Sandboxed PDF renderer service for the governed JAKH reports.

Runs in its own container: the release image with this file as entrypoint, no
database, no credentials, and only an internal network shared with the ERP
(deploy/pdf/README.md). The ERP keeps every permission check and sends
already-sanitised, self-contained HTML documents; this service renders each
with its own loopback Chromium, sandbox on (pdf_browser.render_parts), and
returns the PDFs for the ERP to validate and merge.

  POST /render  {"documents": [base64 html, ...]} -> {"pdfs": [base64 pdf, ...]}
                requires the shared token in X-JAKH-PDF-Token
  GET  /health  {"ok": true, "browser": true|false}

Environment: JAKH_PDF_SERVICE_TOKEN_FILE (required, at least 32 characters),
JAKH_PDF_SERVICE_PORT (default 8070), JAKH_PDF_CHROMIUM_BINARY (default: the
first chromium found). Document content is never logged.
"""
import base64
import binascii
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import shutil
import sys
import threading

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pdf_browser  # noqa: E402  (same folder, no Odoo dependency)

CONCURRENT = 2
WAIT_SECONDS = 15
# Base64 grows content by 4/3; allow every document at its limit plus JSON framing.
MAX_BODY = pdf_browser.MAX_DOCUMENTS * (pdf_browser.MAX_HTML * 4 // 3 + 16) + 1024


def chromium_binary():
    configured = os.environ.get('JAKH_PDF_CHROMIUM_BINARY', '').strip()
    for candidate in ([configured] if configured else
                      [shutil.which(name) or '' for name in ('chromium', 'chromium-browser', 'google-chrome')]):
        if candidate and Path(candidate).is_absolute() and Path(candidate).is_file() and os.access(candidate, os.X_OK):
            return str(Path(candidate).resolve())
    return None


def load_token():
    path = os.environ.get('JAKH_PDF_SERVICE_TOKEN_FILE', '').strip()
    token = Path(path).read_text().strip() if path else ''
    if len(token) < 32:
        raise SystemExit('JAKH_PDF_SERVICE_TOKEN_FILE must name a file holding a token of at least 32 characters')
    return token


def decode_documents(body):
    """The documents of a /render request, or ValueError for anything malformed."""
    try:
        payload = json.loads(body)
        encoded = payload['documents']
        if not isinstance(encoded, list) or not 1 <= len(encoded) <= pdf_browser.MAX_DOCUMENTS:
            raise ValueError('document-count')
        documents = [base64.b64decode(item, validate=True) for item in encoded]
    except (KeyError, TypeError, binascii.Error, json.JSONDecodeError) as exc:
        raise ValueError('malformed-request') from exc
    if any(not document or len(document) > pdf_browser.MAX_HTML for document in documents):
        raise ValueError('document-size')
    return documents


def make_handler(token, binary, slots, render=pdf_browser.render_parts):
    class Handler(BaseHTTPRequestHandler):
        server_version = 'JAKH-PDF'
        sys_version = ''

        def log_message(self, format, *args):  # status lines only, never content
            sys.stderr.write('%s %s\n' % (self.command, args[1] if len(args) > 1 else ''))

        def reply(self, status, payload):
            data = json.dumps(payload).encode()
            self.send_response(status)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            if self.path != '/health':
                return self.reply(404, {'error': 'not-found'})
            return self.reply(200, {'ok': True, 'browser': bool(binary)})

        def do_POST(self):
            if self.path != '/render':
                return self.reply(404, {'error': 'not-found'})
            if not hmac.compare_digest(self.headers.get('X-JAKH-PDF-Token', ''), token):
                return self.reply(403, {'error': 'forbidden'})
            try:
                length = int(self.headers.get('Content-Length', ''))
            except ValueError:
                return self.reply(411, {'error': 'length-required'})
            if not 0 < length <= MAX_BODY:
                return self.reply(413, {'error': 'too-large'})  # refused before reading the body
            try:
                documents = decode_documents(self.rfile.read(length))
            except ValueError as exc:
                return self.reply(400, {'error': str(exc)})
            if not slots.acquire(timeout=WAIT_SECONDS):
                return self.reply(503, {'error': 'busy'})
            try:
                pdfs = render(documents, binary)
            except (ValueError, OSError) as exc:
                return self.reply(422, {'error': str(exc)[:80]})
            finally:
                slots.release()
            return self.reply(200, {'pdfs': [base64.b64encode(pdf).decode() for pdf in pdfs]})

    return Handler


def main():
    token, binary = load_token(), chromium_binary()
    port = int(os.environ.get('JAKH_PDF_SERVICE_PORT', '8070'))
    server = ThreadingHTTPServer(('0.0.0.0', port), make_handler(token, binary, threading.BoundedSemaphore(CONCURRENT)))
    server.daemon_threads = True
    sys.stderr.write('JAKH PDF service on port %s (browser %s)\n' % (port, 'found' if binary else 'missing'))
    server.serve_forever()


if __name__ == '__main__':
    main()
