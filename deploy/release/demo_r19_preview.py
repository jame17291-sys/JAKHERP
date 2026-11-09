#!/usr/bin/env python3
"""Owner-run, private R19 browser review on a newly restored backup copy.

No live volumes, live routes, published ports, password resets or outbound
network. The explicitly retained review copy is disposable, not the live ERP.
"""
import argparse
import hashlib
import importlib.util
import ipaddress
import json
import os
from pathlib import Path
import pwd
import re
import secrets
import shlex
import socket
import subprocess
import time
import urllib.error
import urllib.request

REHEARSAL_SHA = 'da9b10dfb0478832dd651fc4ac9d5e2c9d999cf8887e3b23f2ece261adb48b18'
# Verified official registry Linux/amd64 manifest and its configuration digest.
# The old hash in gateway unit fixtures is synthetic, not observed VM identity.
NGINX_PULL = 'docker.io/library/nginx@sha256:bb8f722b4be005fcd7827816a136ab779fd40185d85b5171be915cc7fc0575c7'
NGINX_CONFIG = 'sha256:1390db6b01a8b0c865b157c7f036b0772534418b1701f598737de546d208b6e4'
NGINX = NGINX_PULL  # Run/inspect the immutable repository reference on either Docker store.
NGINX_REFS = {name + '@' + NGINX_PULL.split('@')[1]
              for name in ('nginx', 'library/nginx', 'docker.io/library/nginx')}
SECCOMP_SHA = 'fb22d1de5983a1404396fc412f99d007542428c35b05b5b640b0d21c29452e76'
APPARMOR_SHA = '0d87c02ef87f861b5912d10449ca31ab08f334d6450e5d65688f92a0aeeb2157'
PREVIEW_LABEL = 'jakh.r19-preview'
PREVIEW_SUBNET = '10.81.19.0/28'
DIAGNOSTIC_SHA = 'bfb23bf1b0127d8b49ea7c007a22e8e4f68e916acd4698740579fb107ef84d5f'

EVENTED_PROBE = r'''
import json,socket
try:
    with socket.create_connection(('127.0.0.1',8072),timeout=2):pass
except OSError as error:
    print(json.dumps({'ready':False,'errno':error.errno}))
else:print(json.dumps({'ready':True}))
'''


def load_diagnostic():
    path = Path(__file__).with_name('inspect_demo_rehearsal.py')
    if path.is_symlink() or hashlib.sha256(path.read_bytes()).hexdigest() != DIAGNOSTIC_SHA:
        raise RuntimeError('Worker diagnostic differs from reviewed companion')
    spec = importlib.util.spec_from_file_location('r19_worker_diagnostic', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def preserve_worker_diagnostic(base, app, token, root):
    """Keep only this token's worker log private; return allowlisted diagnostics."""
    names(token)
    state = json.loads(base.command('docker', 'inspect', '--format',
        '{"owner":{{json (index .Config.Labels "jakh.restore-check")}},"status":{{json .State.Status}},'
        '"exit_code":{{json .State.ExitCode}},"oom_killed":{{json .State.OOMKilled}}}', app))
    if state.pop('owner') != token:
        raise RuntimeError('Worker diagnostic container ownership differs; refusing to read logs')
    log = root / ('worker-startup-' + token + '.private.log')
    result = subprocess.run(['docker', 'logs', '--tail', '400', app], capture_output=True, timeout=30)
    raw = (result.stdout + result.stderr)[-2 * 1024**2:]
    with log.open('xb') as stream:
        stream.write(raw)
    log.chmod(0o600)
    summary = {'stage': 'r19-worker-startup-diagnostic', 'token': token,
               'container': state, 'diagnostic': load_diagnostic().summarize(raw.decode(errors='replace'))}
    safe = root / ('worker-startup-' + token + '.private.json')
    with safe.open('x') as stream:
        json.dump(summary, stream, indent=2)
    safe.chmod(0o600)
    return safe


def wait_for_evented(base, app, token, root, timeout=90, interval=2):
    """HTTP readiness does not imply the separately spawned evented worker is ready."""
    started = time.monotonic()
    deadline = started + timeout
    attempts = 0
    try:
        while True:
            attempts += 1
            value = json.loads(base.command('docker', 'exec', app, 'python', '-c', EVENTED_PROBE, timeout=10))
            if value == {'ready': True}:
                return {'ready': True, 'attempts': attempts, 'waited_seconds': round(time.monotonic() - started, 2)}
            if (set(value) != {'ready', 'errno'} or value['ready'] is not False
                    or value['errno'] not in (None, 111, 61, 110, 60)):
                raise RuntimeError('Unexpected evented readiness response')
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise RuntimeError('Native evented listener did not start within the readiness deadline')
            if attempts % 10 == 0:
                print('R19 preview: waiting for native notification listener', flush=True)
            time.sleep(min(interval, remaining))
    except Exception:
        safe = preserve_worker_diagnostic(base, app, token, root)
        raise RuntimeError('Native notification listener readiness failed; filtered diagnostic retained at ' + str(safe)) from None


def validate_preview_subnet(docker_subnets, routes):
    """Reject overlaps, including broader private host/VPC/VPN routes."""
    target = ipaddress.ip_network(PREVIEW_SUBNET)
    for value in [*docker_subnets, *(row.get('dst', 'default') for row in routes)]:
        if value in ('default', '0.0.0.0/0'):
            continue
        network = ipaddress.ip_network(value, strict=False)
        if network.version == 4 and network.overlaps(target):
            raise RuntimeError('Reserved preview subnet overlaps an existing Docker subnet or host route; no network created')
    return str(target)


def require_preview_subnet(base):
    ids = base.command('docker', 'network', 'ls', '-q').splitlines()
    if not ids or any(not re.fullmatch('[a-f0-9]{12,64}', value) for value in ids):
        raise RuntimeError('Cannot verify Docker network inventory; no preview network created')
    networks = json.loads(base.command('docker', 'network', 'inspect', *ids))
    routes = json.loads(base.command('ip', '-j', '-4', 'route', 'show', 'table', 'all'))
    if not isinstance(networks, list) or len(networks) != len(ids) or not isinstance(routes, list):
        raise RuntimeError('Incomplete Docker/host route inventory; no preview network created')
    subnets = [item['Subnet'] for network in networks
               for item in (network.get('IPAM', {}).get('Config') or []) if item.get('Subnet')]
    return validate_preview_subnet(subnets, routes)


def ensure_gateway_image(base):
    # A separate preview image; this never retags/recreates the live gateway.
    refs = base.command('docker', 'image', 'ls', '--digests', '--no-trunc',
                        '--format', '{{.Repository}}@{{.Digest}}').splitlines()
    if not NGINX_REFS.intersection(refs):
        base.command('docker', 'pull', '--platform', 'linux/amd64', NGINX_PULL)
    info = json.loads(base.command('docker', 'image', 'inspect', NGINX_PULL))[0]
    # Classic Docker reports config ID; containerd reports the manifest ID.
    # Both must resolve through the SAME pinned official repository digest.
    if (info['Id'] not in {NGINX_CONFIG, NGINX_PULL.split('@')[1]}
            or not NGINX_REFS.intersection(info.get('RepoDigests') or [])
            or info.get('Architecture') != 'amd64' or info.get('Os') != 'linux'):
        raise RuntimeError('Official immutable preview gateway image differs')
    return {'reference': NGINX_PULL, 'image_id': info['Id'], 'platform': 'linux/amd64'}


def load_rehearsal():
    path = Path(__file__).with_name('demo_r19_rehearsal.py')
    if path.is_symlink() or hashlib.sha256(path.read_bytes()).hexdigest() != REHEARSAL_SHA:
        raise RuntimeError('Rehearsal differs from reviewed preview companion')
    spec = importlib.util.spec_from_file_location('r19_preview_rehearsal', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def names(token):
    if not isinstance(token, str) or not re.fullmatch('[a-f0-9]{32}', token):
        raise RuntimeError('Expected one full preview token')
    return {'network': 'jakh-r19-review-' + token[:12],
            'gateway': 'jakh-r19-review-gateway-' + token[:12],
            'pdf': 'jakh-r19-review-pdf-' + token[:12]}


def address(base, container, network):
    info = json.loads(base.command('docker', 'inspect', container))[0]
    if info['HostConfig'].get('PortBindings'):
        raise RuntimeError('Private preview must not publish any host port')
    networks = info['NetworkSettings']['Networks']
    if set(networks) != {network}:
        raise RuntimeError('Preview container connected to an unexpected network')
    value = ipaddress.ip_address(networks[network]['IPAddress'])
    if value.version != 4 or not value.is_private:
        raise RuntimeError('Expected a private preview IPv4 address')
    return str(value)


def gateway_config(app_ip):
    value = ipaddress.ip_address(app_ip)
    if value.version != 4 or not value.is_private:
        raise RuntimeError('Expected a private application IPv4 address')
    return '''pid /tmp/nginx.pid;
error_log /dev/stderr warn;
events { worker_connections 128; }
http {
  access_log off;
  client_body_temp_path /tmp/client;
  proxy_temp_path /tmp/proxy;
  fastcgi_temp_path /tmp/fastcgi;
  uwsgi_temp_path /tmp/uwsgi;
  scgi_temp_path /tmp/scgi;
  map $http_upgrade $connection_upgrade { default upgrade; '' close; }
  server {
    listen 8080;
    client_max_body_size 32m;
    proxy_read_timeout 240s;
    proxy_set_header Host $http_host;
    proxy_set_header X-Forwarded-Host $http_host;
    proxy_set_header X-Forwarded-Proto https;
    proxy_set_header X-Forwarded-For $remote_addr;
    location ~* ^/web/database { return 403; }
    location /websocket {
      proxy_http_version 1.1;
      proxy_set_header Host $http_host;
      proxy_set_header X-Forwarded-Host $http_host;
      proxy_set_header X-Forwarded-Proto https;
      proxy_set_header X-Forwarded-For $remote_addr;
      proxy_set_header Upgrade $http_upgrade;
      proxy_set_header Connection $connection_upgrade;
      proxy_pass http://APP_IP:8072;
    }
    location / { proxy_pass http://APP_IP:8069; }
  }
}
'''.replace('APP_IP', str(value))


PDF_CHECK = r'''
import json
import jakh_erp
from jakh_erp import api,SUPERUSER_ID
from jakh_erp.modules.registry import Registry
jakh_erp.tools.config.parse_config(['-c','/tmp/rehearsal.conf'])
registry=Registry('jakh_prod')
with registry.cursor() as cr:
    root=api.Environment(cr,SUPERUSER_ID,{})
    owner=root.ref('base.user_admin')
    env=api.Environment(cr,owner.id,{'allowed_company_ids':owner.company_ids.ids})
    project=env['project.project'].search([],limit=1)
    if not project:raise RuntimeError('Retained project required for PDF review')
    report=env['jakh.construction.report'].create({'project_id':project.id})
    results={}
    for lang in ('en_US','ar_001'):
        if not env['res.lang'].search_count([('code','=',lang),('active','=',True)]):
            raise RuntimeError('Required review language is not active')
        data,kind=env['ir.actions.report'].with_context(lang=lang,force_report_rendering=True)._render_qweb_pdf('jakh_operations.report_construction_control',report.ids)
        if kind!='pdf' or not data.startswith(b'%PDF-') or len(data)<1000:
            raise RuntimeError('Governed report did not return a PDF')
        results[lang]={'pdf':True,'bytes':len(data)}
    cr.rollback()
print('R19_PDF_JSON:'+json.dumps(results))
'''


class Preview:
    def __init__(self, rehearsal):
        self.rehearsal = rehearsal
        self.resources = None
        self.seccomp = Path(__file__).parent.parent / 'pdf/chromium-seccomp.json'

    def preflight(self, base):
        if self.seccomp.is_symlink() or hashlib.sha256(self.seccomp.read_bytes()).hexdigest() != SECCOMP_SHA:
            raise RuntimeError('Reviewed PDF seccomp profile required')
        profile = Path('/etc/apparmor.d/jakh-pdf')
        if profile.is_symlink() or hashlib.sha256(profile.read_bytes()).hexdigest() != APPARMOR_SHA:
            raise RuntimeError('Existing reviewed PDF AppArmor profile required; nothing installed')
        if 'jakh-pdf (enforce)' not in Path('/sys/kernel/security/apparmor/profiles').read_text().splitlines():
            raise RuntimeError('Existing PDF AppArmor profile must be enforced')
        if Path('/proc/sys/kernel/apparmor_restrict_unprivileged_userns').read_text().strip() != '1':
            raise RuntimeError('Expected the existing host namespace restriction to remain enabled')
        if base.command('docker', 'ps', '-a', '--filter', 'label=' + PREVIEW_LABEL + '=true', '--format', '{{.Names}}'):
            raise RuntimeError('An earlier private preview exists; retain or explicitly stop it first')
        self.gateway_image = ensure_gateway_image(base)
        require_preview_subnet(base)  # Fail before restoring/upgrading another copy.

    def prepare(self, base, token, work, control):
        self.resources = names(token)
        network = self.resources['network']
        subnet = require_preview_subnet(base)  # Recheck after upgrade; Docker also rejects racing overlaps.
        base.command('docker', 'network', 'create', '--internal', '--subnet', subnet,
                     '--label', self.rehearsal.LABEL + '=' + token, network)
        info = json.loads(base.command('docker', 'network', 'inspect', network))[0]
        if (info.get('Internal') is not True or info.get('Containers')
                or [row.get('Subnet') for row in info.get('IPAM', {}).get('Config', [])] != [subnet]):
            raise RuntimeError('Expected a new, empty, internal preview network')
        secret = work / 'control/pdf-token'
        secret.write_text(secrets.token_urlsafe(48))
        os.chown(secret, 101, 101)
        secret.chmod(0o400)
        state = json.loads(control.read_text())
        state['private_preview'] = True
        control.write_text(json.dumps(state))
        base.command('docker', 'run', '-d', '--name', self.resources['pdf'],
            '--label', self.rehearsal.LABEL + '=' + token, '--label', PREVIEW_LABEL + '=true',
            '--pull', 'never', '--network', network, '--network-alias', 'pdf',
            '--user', '101:101', '--read-only', '--cap-drop', 'ALL',
            '--security-opt', 'no-new-privileges', '--security-opt', 'apparmor=jakh-pdf',
            '--security-opt', 'seccomp=' + str(self.seccomp),
            '--tmpfs', '/tmp:rw,noexec,nosuid,mode=1777,size=256m',
            '--memory', '1g', '--pids-limit', '256', '--shm-size', '256m',
            '--log-opt', 'max-size=5m', '--log-opt', 'max-file=2',
            '--mount', 'type=bind,src=%s,dst=/run/pdf-token,readonly' % secret,
            '-e', 'HOME=/tmp', '-e', 'XDG_CACHE_HOME=/tmp',
            '-e', 'JAKH_PDF_SERVICE_PORT=8070', '-e', 'JAKH_PDF_SERVICE_TOKEN_FILE=/run/pdf-token',
            '--entrypoint', 'python', self.rehearsal.IMAGE, '-B',
            '/opt/jakh-runtime/addons/jakh_operations/pdf_service.py')

    def application_args(self, args):
        args = list(args)
        args[args.index('--network') + 1] = self.resources['network']
        pos = args.index('--entrypoint')
        args[pos:pos] = ['--network-alias', 'app', '--label', PREVIEW_LABEL + '=true',
            '--log-opt', 'max-size=5m', '--log-opt', 'max-file=2',
            '-e', 'JAKH_PDF_SERVICE_URL=http://pdf:8070/render',
            '-e', 'JAKH_PDF_SERVICE_TOKEN_FILE=/rehearsal/pdf-token']
        return args

    def start_gateway(self, base, app, token, work):
        network = self.resources['network']
        app_ip = address(base, app, network)
        config = work / 'nginx.conf'
        config.write_text(gateway_config(app_ip))
        os.chown(config, 101, 101)
        config.chmod(0o400)
        base.command('docker', 'run', '-d', '--name', self.resources['gateway'],
            '--label', self.rehearsal.LABEL + '=' + token, '--label', PREVIEW_LABEL + '=true',
            '--pull', 'never', '--network', network, '--user', '101:101', '--read-only',
            '--cap-drop', 'ALL', '--security-opt', 'no-new-privileges',
            '--tmpfs', '/tmp:rw,noexec,nosuid,mode=1777,size=64m',
            '--memory', '128m', '--pids-limit', '64', '--log-opt', 'max-size=5m', '--log-opt', 'max-file=2',
            '--mount', 'type=bind,src=%s,dst=/etc/nginx/review.conf,readonly' % config,
            '--entrypoint', 'nginx', NGINX, '-c', '/etc/nginx/review.conf', '-g', 'daemon off;')
        ip = address(base, self.resources['gateway'], network)
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        for _ in range(30):
            try:
                with opener.open('http://' + ip + ':8080/web/login', timeout=10) as response:
                    if response.status == 200 and len(response.read()) > 1000:
                        break
            except (OSError, urllib.error.URLError):
                pass
            time.sleep(2)
        else:
            raise RuntimeError('Private gateway login page did not become ready')
        # Check the real evented listener rather than just the primary HTTP worker.
        self.rehearsal.phase('wait for the separately spawned native notification listener')
        evented = wait_for_evented(base, app, token, work.parent)
        base.command('docker', 'exec', app, 'python', '-c', '''import urllib.request,urllib.error
try:
    urllib.request.urlopen(urllib.request.Request('http://pdf:8070/render',data=b'{}',headers={'Content-Type':'application/json'}),timeout=10)
except urllib.error.HTTPError as error:
    assert error.code==403
else:raise RuntimeError('PDF service accepted an unauthenticated render')
''')
        log = work.parent / ('preview-pdf-' + token + '.private.log')
        self.rehearsal.phase('render governed English and Arabic PDF reports on the private copy')
        self.rehearsal.logged(['docker', 'exec', app, 'python', '-c', PDF_CHECK], log, timeout=600)
        lines = [line for line in log.read_text().splitlines() if line.startswith('R19_PDF_JSON:')]
        if len(lines) != 1:
            raise RuntimeError('PDF check did not return a single receipt; private log retained')
        pdf = json.loads(lines[0].split(':', 1)[1])
        tunnel = ['gcloud', 'compute', 'ssh', 'jame17291@instance-20261015-185136',
            '--zone', 'us-central1-a', '--project', 'project-ac4b53c4-ae4e-44ca-a52', '--',
            '-4', '-f', '-N', '-L', '127.0.0.1:8819:' + ip + ':8080',
            '-o', 'ExitOnForwardFailure=yes', '-o', 'ServerAliveInterval=30', '-o', 'ServerAliveCountMax=3']
        return {'token': token, **self.resources, 'gateway_private_ip': ip,
                'subnet': PREVIEW_SUBNET,
                'gateway_image': self.gateway_image,
                'published_ports': [], 'gateway_login_http': 200, 'evented_listener': True,
                'evented_readiness': evented,
                'unauthenticated_pdf_http': 403,
                'governed_pdf_render': pdf, 'browser_pdf_visual_review_accepted': False,
                'cloud_shell_tunnel': shlex.join(tunnel),
                'stop_command': shlex.join(['sudo', 'python3', '-B', str(Path(__file__).resolve()), 'stop', '--token', token]),
                'note': 'Disposable backup copy; review edits are not carried into live ERP.'}

    def remove_containers(self, base, token):
        if self.resources is not None:
            for key in ('gateway', 'pdf'):
                self.rehearsal.remove_owned(base, self.resources[key], token)

    def remove_network(self, base, token):
        if self.resources is None:
            return
        name = self.resources['network']
        networks = base.command('docker', 'network', 'ls', '--format', '{{.Name}}').splitlines()
        if name not in networks:
            return
        info = json.loads(base.command('docker', 'network', 'inspect', name))[0]
        if info.get('Labels', {}).get(self.rehearsal.LABEL) != token or info.get('Containers'):
            raise RuntimeError('Preview network identity differs or is still in use; retained')
        base.command('docker', 'network', 'rm', name)


def stop(rehearsal, token):
    resources = names(token)
    if os.getuid() != 0 or socket.gethostname().split('.')[0] != 'instance-20261015-185136':
        raise RuntimeError('Run with sudo only on the recorded VM')
    root = Path(pwd.getpwnam('jame17291').pw_dir) / '.jakh-releases/demo-20261109-r19-preparation'
    receipt = root / ('private-preview-' + token + '.private.json')
    info = receipt.lstat()
    if receipt.is_symlink() or info.st_uid != 0 or info.st_mode & 0o077:
        raise RuntimeError('Private root-owned preview receipt required')
    state = json.loads(receipt.read_text())
    preview = state['private_preview']
    work = Path(preview['work'])
    if (preview['token'] != token or any(preview.get(k) != v for k, v in resources.items())
            or work.parent != root or work.is_symlink() or not work.name.startswith('r19-rehearsal-')
            or state['image'] != rehearsal.IMAGE or state.get('cutover_performed') is not False):
        raise RuntimeError('Preview cleanup receipt identity differs')
    review = Preview(rehearsal)
    review.resources = resources
    base = rehearsal.load_base()
    review.remove_containers(base, token)
    for kind in ('app', 'op'):
        rehearsal.remove_owned(base, 'jakh-r19-rehearsal-' + kind + '-' + token[:12], token)
    base.cleanup('jakh-r19-rehearsal-db-' + token[:12], token, work)
    review.remove_network(base, token)
    state['sandbox_removed'] = True
    receipt.write_text(json.dumps(state, indent=2) + '\n')
    print(json.dumps({'stage': 'private-preview-removed', 'token': token, 'live_services_changed': False}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('start', 'stop'))
    parser.add_argument('--token')
    args = parser.parse_args()
    try:
        rehearsal = load_rehearsal()
        if args.action == 'start':
            if args.token:
                raise RuntimeError('Do not supply a token when creating a new preview')
            rehearsal.run(preview=Preview(rehearsal))
        else:
            stop(rehearsal, args.token)
    except Exception as error:
        raise SystemExit('R19 PRIVATE PREVIEW STOPPED: ' + str(error))
