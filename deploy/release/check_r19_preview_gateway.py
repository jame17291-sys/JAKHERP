#!/usr/bin/env python3
"""Linux CI: exercise the private review proxy against synthetic HTTP workers.

Uses a disposable internal network and unprivileged/read-only containers, never
the hosted VM, a real database, credentials or customer records.
"""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
import uuid

from demo_r19_preview import NGINX, PREVIEW_SUBNET, address, gateway_config, require_preview_subnet


class Commands:
    @staticmethod
    def command(*args):
        return subprocess.check_output(args, text=True, timeout=120).strip()


def check(image, exhausted_pool=False):
    base = Commands()
    token = uuid.uuid4().hex[:12]
    network, app, gateway = ('jakh-preview-ci-' + key + '-' + token for key in ('net', 'app', 'gateway'))
    holder, control = ('jakh-preview-ci-' + key + '-' + token for key in ('holder', 'control'))
    try:
        if exhausted_pool:
            # The dedicated workflow gives this disposable daemon exactly one
            # automatic pool. Consume it, then reproduce the VM's exact error.
            base.command('docker', 'network', 'create', '--internal', holder)
            failure = subprocess.run(['docker', 'network', 'create', '--internal', control],
                                     capture_output=True, text=True, timeout=30)
            assert failure.returncode != 0 and 'all predefined address pools have been fully subnetted' in failure.stderr
        subnet = require_preview_subnet(base)
        base.command('docker', 'network', 'create', '--internal', '--subnet', subnet, network)
        with tempfile.TemporaryDirectory(prefix='jakh-preview-ci-') as temp:
            folder = Path(temp)
            source = folder / 'fake.py'
            source.write_text('''from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import threading
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def do_GET(self):
        if self.path=="/web/login":
            body=("proxy="+self.headers.get("X-Forwarded-Proto","")+";host="+self.headers.get("X-Forwarded-Host","")+";"+"synthetic "*150).encode()
            self.send_response(200);self.end_headers();self.wfile.write(body)
        elif self.path=="/websocket" and self.server.server_port==8072:
            assert self.headers.get("Upgrade")=="websocket"
            self.send_response(101);self.send_header("Upgrade","websocket");self.send_header("Connection","Upgrade");self.end_headers()
        else:self.send_response(404);self.end_headers()
threading.Thread(target=ThreadingHTTPServer(("0.0.0.0",8072),Handler).serve_forever,daemon=True).start()
ThreadingHTTPServer(("0.0.0.0",8069),Handler).serve_forever()
''')
            source.chmod(0o444)
            hardening = ['--network', network, '--user', '101:101', '--read-only', '--cap-drop', 'ALL',
                         '--security-opt', 'no-new-privileges', '--tmpfs', '/tmp:rw,noexec,nosuid,mode=1777,size=64m']
            base.command('docker', 'run', '-d', '--name', app, *hardening,
                '--mount', 'type=bind,src=%s,dst=/fake.py,readonly' % source,
                '--entrypoint', 'python', image, '/fake.py')
            config = folder / 'nginx.conf'
            config.write_text(gateway_config(address(base, app, network)))
            config.chmod(0o444)
            base.command('docker', 'run', '-d', '--name', gateway, *hardening,
                '--mount', 'type=bind,src=%s,dst=/review.conf,readonly' % config,
                '--entrypoint', 'nginx', NGINX, '-c', '/review.conf', '-g', 'daemon off;')
            ip = address(base, gateway, network)
            opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
            for _ in range(30):
                try:
                    with opener.open('http://' + ip + ':8080/web/login', timeout=5) as response:
                        assert response.status == 200 and b'proxy=https;host=' in response.read()
                        break
                except OSError:
                    time.sleep(1)
            else:
                raise RuntimeError('Synthetic private gateway did not start')
            for path in ('/web/database/manager', '/web/database/backup'):
                try:
                    opener.open('http://' + ip + ':8080' + path, timeout=5)
                except urllib.error.HTTPError as error:
                    assert error.code == 403
                else:
                    raise RuntimeError('Database management was not blocked')
            import socket
            with socket.create_connection((ip, 8080), timeout=10) as connection:
                connection.sendall(b'GET /websocket HTTP/1.1\r\nHost: synthetic.test\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n\r\n')
                assert connection.recv(4096).startswith(b'HTTP/1.1 101'), 'Evented worker route failed'
            info = json.loads(base.command('docker', 'network', 'inspect', network))[0]
            assert info['Internal'] and len(info['Containers']) == 2
            assert [row['Subnet'] for row in info['IPAM']['Config']] == [PREVIEW_SUBNET]
            print(json.dumps({'stage': 'r19-private-gateway-regression', 'passed': True,
                'automatic_pool_exhaustion_reproduced': exhausted_pool, 'explicit_subnet': subnet,
                'network_internal': True, 'published_ports': [], 'uid': 101, 'read_only': True,
                'login_http': 200, 'database_management_http': 403, 'websocket_http': 101}))
    finally:
        for name in (gateway, app):
            subprocess.run(['docker', 'rm', '-f', name], capture_output=True, timeout=30)
        for name in (network, control, holder):
            subprocess.run(['docker', 'network', 'rm', name], capture_output=True, timeout=30)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--image', required=True)
    parser.add_argument('--exhausted-pool', action='store_true')
    args = parser.parse_args()
    check(args.image, args.exhausted_pool)
