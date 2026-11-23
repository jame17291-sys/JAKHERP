"""Real loopback TLS tests; no ERP, cloud, real credentials or external traffic."""
from datetime import datetime, timedelta, timezone
import http.client
import http.server
import json
from pathlib import Path
import socket
import ssl
import tempfile
import threading
import time
import unittest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID
from deploy.protected import browser_test_relay as relay
from deploy.protected.browser_test_preview import Preview
from deploy.protected.browser_test_relay_launcher import validate


class Upstream(http.server.BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'
    def log_message(self, *_): pass
    def do_GET(self):
        if self.path == '/short-response':
            self.send_response(200);self.send_header('Content-Length','100')
            self.end_headers();self.wfile.write(b'incomplete');self.wfile.flush()
            self.close_connection=True;return
        if self.path == '/websocket':
            self.send_response(101); self.send_header('Upgrade','websocket')
            self.send_header('Connection','Upgrade'); self.end_headers(); self.wfile.flush()
            data = self.connection.recv(4)
            self.connection.sendall(data)
            self.close_connection = True
            return
        size = int(self.headers.get('Content-Length', '0'))
        raw = json.dumps({'path': self.path, 'body':self.rfile.read(size).decode(),
                          'headers':dict(self.headers)}).encode()
        self.send_response(200); self.send_header('Content-Length',str(len(raw)))
        self.send_header('Set-Cookie','session_id=synthetic; Secure; HttpOnly; Path=/')
        self.end_headers(); self.wfile.write(raw)
    do_POST = do_GET


class RelayTLS(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(); cls.root = Path(cls.tmp.name)
        key = rsa.generate_private_key(public_exponent=65537,key_size=2048)
        name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,'localhost')])
        now = datetime.now(timezone.utc)
        cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name)
            .public_key(key.public_key()).serial_number(x509.random_serial_number())
            .not_valid_before(now-timedelta(minutes=1)).not_valid_after(now+timedelta(hours=1))
            .add_extension(x509.SubjectAlternativeName([x509.DNSName('localhost')]),False)
            .sign(key,hashes.SHA256()))
        cls.ca=cls.root/'ca.pem'; cls.key=cls.root/'key.pem'
        cls.ca.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
        cls.key.write_bytes(key.private_bytes(serialization.Encoding.PEM,serialization.PrivateFormat.PKCS8,serialization.NoEncryption()))
        cls.key.chmod(0o600)
        cls.trust = ssl.create_default_context(cafile=str(cls.ca))
        cls.tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); cls.tls.load_cert_chain(cls.ca,cls.key)
        cls.up = http.server.ThreadingHTTPServer(('127.0.0.1',0),Upstream)
        cls.up.daemon_threads=True; cls.up.socket=cls.tls.wrap_socket(cls.up.socket,server_side=True)
        cls.thread=threading.Thread(target=cls.up.serve_forever,daemon=True); cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.up.shutdown(); cls.up.server_close(); cls.thread.join(); cls.tmp.cleanup()

    def setUp(self):
        self.server=relay.Relay(('127.0.0.1',0),self.trust,'t'*43,time.monotonic()+30,
            upstreams={'pilot':'localhost','second':'localhost'},upstream_port=self.up.server_port,
            server_tls=self.tls)
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True); self.thread.start()

    def tearDown(self):
        self.server.shutdown(); self.server.server_close(); self.thread.join()

    def call(self, tenant='pilot', token='t'*43, path='/web/login', body=None, extra=None):
        c=http.client.HTTPSConnection('localhost',self.server.server_port,context=self.trust,timeout=3)
        headers={'X-Jakh-Relay-Token':token,'X-Jakh-Relay-Tenant':tenant, **(extra or {})}
        c.request('POST' if body else 'GET',path,body,headers)
        r=c.getresponse(); result=(r.status,r.read(),r.getheaders()); c.close(); return result

    def test_both_tenants_tls_body_cookie_and_authority(self):
        for tenant in ('pilot','second'):
            status,body,headers=self.call(tenant=tenant,body='synthetic login',extra={
                'Cookie':'session_id=synthetic; GOOGLE_AUTH=must-not-forward','Authorization':'must-not-forward',
                'X-Goog-Iap-Jwt-Assertion':'must-not-forward','X-Forwarded-Host':'evil.invalid'})
            self.assertEqual(status,200); data=json.loads(body)
            self.assertEqual(data['body'],'synthetic login')
            self.assertEqual(data['headers']['Cookie'],'session_id=synthetic')
            self.assertEqual(data['headers']['Host'],f'localhost:{self.up.server_port}')
            self.assertFalse(any(k.lower().startswith(('x-jakh-relay-','x-goog-')) or k.lower()=='authorization' for k in data['headers']))
            self.assertTrue(any(k.lower()=='set-cookie' and 'HttpOnly' in v for k,v in headers))

    def test_full_preview_relay_tls_chain_for_both_fixed_tenants(self):
        for tenant in ('pilot','second'):
            preview=Preview(tenant,'localhost',self.trust,'t'*43,time.monotonic()+30,0,self.server.server_port)
            thread=threading.Thread(target=preview.serve_forever,daemon=True);thread.start()
            try:
                c=http.client.HTTPConnection('127.0.0.1',preview.server_port,timeout=3)
                c.request('POST','/web/login','synthetic login',{'X-Jakh-Relay-Tenant':'live',
                    'X-Jakh-Relay-Token':'attacker','Cookie':'session_id=synthetic; GOOGLE_AUTH=must-not-forward'})
                response=c.getresponse();self.assertEqual(response.status,200)
                data=json.loads(response.read());self.assertEqual(data['body'],'synthetic login')
                self.assertEqual(data['headers']['Cookie'],'session_id=synthetic');c.close()
            finally:
                preview.shutdown();preview.server_close();thread.join()

    def test_unknown_target_and_missing_credential_refused(self):
        self.assertEqual(self.call(tenant='live')[0],400)
        self.assertEqual(self.call(token='wrong')[0],403)
        self.assertEqual(self.call(path='https://evil.invalid/')[0],400)
        self.assertEqual(self.call(path='//evil.invalid/')[0],400)

    def test_premature_upstream_eof_is_not_published_as_success(self):
        self.assertEqual(self.call(path='/short-response')[0],502)

    def test_tcp_probe_without_tls_does_not_stall_other_clients(self):
        with socket.create_connection(('127.0.0.1',self.server.server_port)):
            self.assertEqual(self.call()[0],200)

    def test_untrusted_upstream_cert_refused(self):
        self.server.context=ssl.create_default_context()
        self.assertEqual(self.call()[0],502)

    def test_wrong_upstream_hostname_refused(self):
        self.server.upstreams['pilot']='127.0.0.1'
        self.assertEqual(self.call()[0],502)

    def test_expired_window_refused(self):
        self.server.expires=time.monotonic()-1
        self.assertEqual(self.call()[0],410)

    def test_request_smuggling_refused(self):
        for fields in ('Content-Length: 0\r\nContent-Length: 1',
                       'Content-Length: 0\r\nTransfer-Encoding: chunked',
                       'X-Jakh-Relay-Tenant: second\r\nContent-Length: 0'):
            with self.trust.wrap_socket(socket.create_connection(('127.0.0.1',self.server.server_port)),server_hostname='localhost') as s:
                s.sendall(('POST / HTTP/1.1\r\nHost: localhost\r\nX-Jakh-Relay-Token: '+'t'*43+
                    '\r\nX-Jakh-Relay-Tenant: pilot\r\n'+fields+'\r\n\r\n').encode())
                self.assertIn(b' 400 ',s.recv(1024).split(b'\r\n')[0])

    def test_websocket_upgrade_and_bidirectional_bytes(self):
        with self.trust.wrap_socket(socket.create_connection(('127.0.0.1',self.server.server_port)),server_hostname='localhost') as s:
            s.settimeout(3)
            s.sendall(('GET /websocket HTTP/1.1\r\nHost: localhost\r\nConnection: Upgrade\r\nUpgrade: websocket\r\nX-Jakh-Relay-Token: '+'t'*43+'\r\nX-Jakh-Relay-Tenant: pilot\r\n\r\n').encode())
            header=b''
            while not header.endswith(b'\r\n\r\n'):header+=s.recv(1)
            self.assertIn(b' 101 ',header.split(b'\r\n')[0])
            s.sendall(b'ping'); self.assertEqual(s.recv(4),b'ping')


class WindowGuards(unittest.TestCase):
    def test_expired_future_naive_and_overlong_windows_refused(self):
        now=datetime.now(timezone.utc)
        for start,end in ((now-timedelta(hours=2),now-timedelta(hours=1)),
                          (now+timedelta(minutes=1),now+timedelta(minutes=2)),
                          (now,now+timedelta(minutes=91))):
            with self.assertRaises(ValueError):relay.window(start,end,now)
        with self.assertRaises(ValueError):relay.window(now.replace(tzinfo=None),now,now)
        self.assertEqual(relay.window(now,now+timedelta(minutes=90),now),5400)

    def test_launcher_scope_and_expiry_before_cloud_work(self):
        now=datetime.now(timezone.utc)
        cfg={'start':now.isoformat(),'end':(now+timedelta(minutes=30)).isoformat(),
             'helper_name':'jakh-serving-brows-synthetic-group0-0-example','helper_id':'123',
             'script_sha256':'a'*64,'objects':{x:'data/browser-relay-'+x for x in ('script','cert','key','token')}}
        self.assertEqual(validate(cfg,now),1800)
        for change in ({'helper_name':'instance-live'}, {'helper_id':'not-an-id'},
                       {'script_sha256':'wrong'}, {'end':now.isoformat()},
                       {'objects':{**cfg['objects'],'key':'data/enrollment.private.json'}}):
            with self.assertRaises(ValueError):validate({**cfg,**change},now)

    def test_private_file_permissions_and_symlink_refused(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'token';p.write_text('synthetic');p.chmod(0o644)
            with self.assertRaises(ValueError):relay.private_file(p)
            p.chmod(0o600);self.assertEqual(relay.private_file(p),b'synthetic')
            link=Path(d)/'link';link.symlink_to(p)
            with self.assertRaises(ValueError):relay.private_file(link)


if __name__=='__main__': unittest.main()
