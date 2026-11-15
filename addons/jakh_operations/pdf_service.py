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
first chromium found). Document content is never logged; a refused render
logs only its reason code (chromium-start-failed, chromium-timeout, ...).

The container is started with --init, so docker-init is PID 1 and reaps the
processes Chromium leaves behind. Started without it, this service is PID 1
and reaps them itself (reap_orphans), leaving each browser to render_parts.
"""
import base64
import binascii
import errno
import hmac
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import shutil
import sys
import threading
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pdf_browser  # noqa: E402  (same folder, no Odoo dependency)

CONCURRENT = 2
WAIT_SECONDS = 15
# Base64 grows content by 4/3; allow every document at its limit plus JSON framing.
MAX_BODY = pdf_browser.MAX_DOCUMENTS * (pdf_browser.MAX_HTML * 4 // 3 + 16) + 1024
REAP_SECONDS = 1.0
# render_parts refuses with fixed codes; anything else is reported by kind only.
REASON = re.compile(r'[a-z][a-z0-9-]{2,63}')


def refusal_reason(exc):
    """The code of a refused render: never document content, paths or messages."""
    if isinstance(exc, OSError):
        return 'os-error-%s' % errno.errorcode.get(exc.errno, 'unknown').lower()
    text = str(exc)
    return text if REASON.fullmatch(text) else 'render-failed'


def processes():
    """(pid, state, parent pid) of every process in this container's /proc (Linux); None elsewhere."""
    try:
        entries = os.listdir('/proc')
    except OSError:
        return None
    found = []
    for name in entries:
        if not name.isdigit():
            continue
        try:
            with open('/proc/%s/stat' % name, 'rb') as stream:
                stat = stream.read()
        except OSError:
            continue  # it has just gone
        fields = stat[stat.rindex(b')') + 2:].split()  # the name in brackets may hold spaces
        found.append((int(name), fields[0].decode(), int(fields[1])))
    return found


def process_counts():
    """(processes, zombies) in this container; (None, None) without /proc."""
    found = processes()
    if found is None:
        return None, None
    return len(found), sum(state == 'Z' for _pid, state, _parent in found)


def exited_children(parent):
    """The PIDs of the parent's exited children that nobody has reaped yet."""
    return [pid for pid, state, ppid in processes() or () if state == 'Z' and ppid == parent]


def reap_orphans(children=exited_children):
    """Collect every exited child except the browsers render_parts still owns: it stops
    each browser's process group first and then reaps the browser itself. As PID 1 this
    includes every orphan of the container. Returns the PIDs collected."""
    reaped = []
    with pdf_browser.BROWSERS_LOCK:
        owned = set(pdf_browser.BROWSERS)
        for pid in children(os.getpid()):
            if pid in owned:
                continue
            try:
                if os.waitpid(pid, os.WNOHANG)[0] == pid:
                    reaped.append(pid)
            except ChildProcessError:
                pass  # not ours, or already collected
    return reaped


def start_reaper(interval=REAP_SECONDS):
    """As PID 1 (a container started without --init): collect orphans every interval."""
    def loop():
        while True:
            try:
                reap_orphans()
            except Exception as exc:  # noqa: BLE001 - the reaper must outlive any single failure
                sys.stderr.write('reaper: %s\n' % type(exc).__name__)
            time.sleep(interval)
    thread = threading.Thread(target=loop, name='jakh-pdf-reaper', daemon=True)
    thread.start()
    return thread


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
                reason = refusal_reason(exc)
                processes, zombies = process_counts()
                counts = '' if processes is None else ' (processes %d, zombies %d)' % (processes, zombies)
                sys.stderr.write('render refused 422: %s%s\n' % (reason, counts))
                return self.reply(422, {'error': reason})
            finally:
                slots.release()
            return self.reply(200, {'pdfs': [base64.b64encode(pdf).decode() for pdf in pdfs]})

    return Handler


def main():
    token, binary = load_token(), chromium_binary()
    port = int(os.environ.get('JAKH_PDF_SERVICE_PORT', '8070'))
    server = ThreadingHTTPServer(('0.0.0.0', port), make_handler(token, binary, threading.BoundedSemaphore(CONCURRENT)))
    server.daemon_threads = True
    pid1 = os.getpid() == 1
    if pid1:
        start_reaper()
    sys.stderr.write('JAKH PDF service on port %s (browser %s, %s)\n' % (
        port, 'found' if binary else 'missing', 'PID 1, reaping orphans itself' if pid1 else 'orphans reaped by init'))
    server.serve_forever()


if __name__ == '__main__':
    main()
