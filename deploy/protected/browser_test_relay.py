"""Bounded HTTPS relay for two synthetic ERP installations, never production.

No source keys, cloud mutations, request logging, arbitrary targets or TLS bypass.
Caller must supply a newly approved window and owner-only TLS/token files.
"""
import argparse
from datetime import datetime, timezone
import hmac
import http.client
import http.server
from http.cookies import SimpleCookie
from pathlib import Path
import re
import select
import ssl
import threading
import time

PROJECT = 'jakh-protection-test-261119'
UPSTREAMS = {t: f'jakh-erp-eval-s4721b-{t}.us-central1-c.c.{PROJECT}.internal'
             for t in ('pilot', 'second')}
HOP = {'connection', 'keep-alive', 'proxy-authenticate', 'proxy-authorization',
       'te', 'trailer', 'transfer-encoding', 'upgrade'}
MAX_BODY = 16 * 1024 * 1024
MAX_RESPONSE = 64 * 1024 * 1024


def window(start, end, now):
    if any(x.tzinfo is None or x.utcoffset() is None for x in (start, end, now)):
        raise ValueError('Timezone-aware window required')
    if not start <= now < end or not 0 < (end-start).total_seconds() <= 5400:
        raise ValueError('No active approved browser window')
    return (end-now).total_seconds()


def private_file(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_mode & 0o077:
        raise ValueError('Owner-only regular file required')
    return path.read_bytes()


class Relay(http.server.ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, address, context, token, expires, *, upstreams=None, upstream_port=8443, server_tls=None):
        self.context = context
        self.server_tls = server_tls
        if not re.fullmatch(r'[A-Za-z0-9_-]{43,128}', token):
            raise ValueError('Invalid relay credential')
        self.token, self.expires = token, expires
        # Overrides are for isolated loopback tests; CLI always uses fixed targets.
        self.upstreams = dict(UPSTREAMS if upstreams is None else upstreams)
        self.upstream_port = upstream_port
        super().__init__(address, Handler)

    def get_request(self):
        connection, address = super().get_request()
        if self.server_tls is not None:
            # A TCP-only IAP health probe must not block the accept loop while
            # waiting for a TLS ClientHello. Handshake inside the request thread.
            connection = self.server_tls.wrap_socket(
                connection, server_side=True, do_handshake_on_connect=False)
        return connection, address

    def handle_error(self, request, client_address):
        pass  # Failed TLS/HTTP peers must not generate raw diagnostic logs.

    def open_connection(self, host, timeout):
        return http.client.HTTPSConnection(host, self.upstream_port,
                                          context=self.context, timeout=timeout)


class Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def log_message(self, *_):
        pass

    def setup(self):
        super().setup()
        if isinstance(self.connection, ssl.SSLSocket):
            self.connection.settimeout(max(.1, min(5, self.server.expires-time.monotonic())))
            self.connection.do_handshake()
        self.connection.settimeout(max(.1, min(60, self.server.expires-time.monotonic())))

    def reject(self, status):
        self.close_connection = True
        self.send_response(status)
        self.send_header('Content-Length', '0')
        self.send_header('Connection', 'close')
        self.end_headers()

    def do_GET(self):
        # BaseHTTPRequestHandler normalizes // targets before dispatch.
        target = self.requestline.split(' ')[1]
        if not target.startswith('/') or target.startswith('//'):
            return self.reject(400)
        self.forward()

    do_POST = do_HEAD = do_OPTIONS = do_GET

    def target(self):
        tokens = self.headers.get_all('X-Jakh-Relay-Token', [])
        tenants = self.headers.get_all('X-Jakh-Relay-Tenant', [])
        if len(tokens) != 1 or not hmac.compare_digest(tokens[0], self.server.token):
            self.reject(403)
            return None
        if len(tenants) != 1 or tenants[0] not in self.server.upstreams:
            self.reject(400)
            return None
        return tenants[0]

    def forward(self):
        conn, started = None, False
        try:
            remaining = self.server.expires-time.monotonic()
            if remaining <= 0:
                return self.reject(410)
            tenant = self.target()
            if tenant is None:
                return
            if (not self.path.startswith('/') or self.path.startswith('//')
                    or any(ord(c) < 32 for c in self.path)):
                return self.reject(400)
            lengths = self.headers.get_all('Content-Length', [])
            if (len(lengths) > 1 or self.headers.get_all('Transfer-Encoding')
                    or lengths and not re.fullmatch('[0-9]+', lengths[0])):
                return self.reject(400)
            size = int(lengths[0]) if lengths else 0
            if size > MAX_BODY:
                return self.reject(413)
            body = self.rfile.read(size) if size else None
            if body is not None and len(body) != size:
                return self.reject(400)
            host = self.server.upstreams[tenant]
            authority = host+':'+str(self.server.upstream_port)
            origin = 'https://'+authority
            connection_tokens = {x.strip().lower() for x in self.headers.get('Connection', '').split(',')}
            forbidden = HOP | connection_tokens | {'host', 'content-length', 'authorization', 'cookie',
                'x-forwarded-for', 'x-forwarded-host', 'x-forwarded-proto'}
            headers = {k: v for k, v in self.headers.items()
                       if k.lower() not in forbidden and not k.lower().startswith(('x-jakh-relay-', 'x-goog-'))}
            headers.update({'Host': authority, 'X-Forwarded-Host': authority, 'X-Forwarded-Proto': 'https'})
            cookies = SimpleCookie()
            cookies.load(self.headers.get('Cookie', ''))
            allowed = [k+'='+v.coded_value for k, v in cookies.items()
                       if k in {'session_id', 'frontend_lang', 'cids', 'tz'}]
            if allowed:
                headers['Cookie'] = '; '.join(allowed)
            headers.update(getattr(self.server, 'extra_headers', {}))
            if 'Origin' in self.headers:
                headers['Origin'] = origin
            if 'Referer' in self.headers:
                headers['Referer'] = origin+'/'
            websocket = self.headers.get('Upgrade', '').lower() == 'websocket'
            if websocket:
                headers.update({'Connection': 'Upgrade', 'Upgrade': 'websocket'})
            conn = self.server.open_connection(host, max(.1, min(60, remaining)))
            conn.request(self.command, self.path, body, headers)
            response = conn.getresponse()
            if response.status == 101:
                if not websocket or response.getheader('Upgrade', '').lower() != 'websocket':
                    return self.reject(502)
                self.send_response(101)
                for k, v in response.getheaders():
                    if k.lower() not in HOP | {'content-length'}:
                        self.send_header(k, v)
                self.send_header('Upgrade', 'websocket')
                self.send_header('Connection', 'Upgrade')
                self.end_headers(); self.wfile.flush(); started = True
                self.bridge(conn.sock)
                return
            data = response.read(MAX_RESPONSE+1)
            if len(data) > MAX_RESPONSE or response.length not in (None, 0):
                return self.reject(502)
            self.send_response(response.status)
            for k, v in response.getheaders():
                if k.lower() in HOP | {'content-length'}:
                    continue
                if k.lower() == 'location' and v.startswith(origin+'/'):
                    v = v[len(origin):]
                if k.lower() == 'set-cookie':
                    v = re.sub(r';\s*Domain=[^;]+', '', v, flags=re.I)
                self.send_header(k, v)
            self.send_header('Content-Length', str(len(data)) if self.command != 'HEAD' else response.getheader('Content-Length', '0'))
            self.send_header('Connection', 'close')
            self.end_headers(); started = True
            if self.command != 'HEAD':
                self.wfile.write(data)
        except Exception:
            if not started:
                try:
                    self.reject(502)
                except Exception:
                    pass
        finally:
            self.close_connection = True
            if conn:
                conn.close()

    def bridge(self, upstream):
        sockets = [self.connection, upstream]
        while time.monotonic() < self.server.expires:
            ready = [s for s in sockets if isinstance(s, ssl.SSLSocket) and s.pending()]
            if not ready:
                ready, _, _ = select.select(sockets, [], [], min(1, max(0, self.server.expires-time.monotonic())))
            for source in ready:
                data = source.recv(65536)
                if not data:
                    return
                (upstream if source is self.connection else self.connection).sendall(data)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('start', 'end', 'ca', 'cert', 'key', 'token'):
        p.add_argument('--'+name, required=True)
    args = p.parse_args()
    seconds = window(datetime.fromisoformat(args.start), datetime.fromisoformat(args.end), datetime.now(timezone.utc))
    token = private_file(Path(args.token)).decode().strip()
    private_file(Path(args.key))
    upstream = ssl.create_default_context(cafile=args.ca)
    inbound = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    inbound.minimum_version = ssl.TLSVersion.TLSv1_2
    inbound.load_cert_chain(args.cert, args.key)
    seconds = window(datetime.fromisoformat(args.start), datetime.fromisoformat(args.end), datetime.now(timezone.utc))
    server = Relay(('0.0.0.0', 8443), upstream, token, time.monotonic()+seconds, server_tls=inbound)
    timer = threading.Timer(seconds, server.shutdown); timer.daemon = True; timer.start()
    try:
        server.serve_forever(poll_interval=.2)
    finally:
        server.server_close(); timer.cancel()


if __name__ == '__main__':
    main()
