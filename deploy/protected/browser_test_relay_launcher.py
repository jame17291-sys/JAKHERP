"""Data-helper relay lifecycle hook. Imported by the bounded browser controller.

Invoke only after the original two ERP health checks pass. Owner enrollment must
pin a fresh helper identity, approved window, public script hash and four exact
bucket objects. The helper receives its own TLS key/token, never source keys.
"""
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import http.client
from pathlib import Path
import re
import socket
import ssl
import subprocess
import sys
import time

from deploy.protected.browser_test_relay import PROJECT, private_file, window


def validate(config, now):
    seconds=window(datetime.fromisoformat(config['start']),datetime.fromisoformat(config['end']),now)
    if not re.fullmatch(r'jakh-serving-brows-[a-z0-9-]{8,80}',config['helper_name']):
        raise ValueError('Temporary helper name differs')
    if not re.fullmatch(r'[0-9]+',config['helper_id']):
        raise ValueError('Exact helper ID required')
    if not re.fullmatch('[a-f0-9]{64}',config['script_sha256']):
        raise ValueError('Public relay script fingerprint required')
    if set(config['objects'])!={'script','cert','key','token'}:
        raise ValueError('Unexpected relay object inventory')
    if len(set(config['objects'].values()))!=4 or any(not re.fullmatch(
        r'data/browser-relay-[a-zA-Z0-9_.-]+',name) for name in config['objects'].values()):
        raise ValueError('Relay objects must use the dedicated data prefix')
    return seconds


def local_identity():
    c=http.client.HTTPConnection('metadata.google.internal',timeout=5)
    try:
        c.request('GET','/computeMetadata/v1/instance/?recursive=true',headers={'Metadata-Flavor':'Google'})
        r=c.getresponse()
        if r.status!=200:raise ValueError('Helper metadata unavailable')
        import json
        x=json.loads(r.read(256*1024))
        return str(x['id']),x['hostname']
    finally:c.close()


@contextmanager
def running(config, root, blob):
    """No shell, cloud mutation, key permission or request logging."""
    validate(config,datetime.now(timezone.utc))  # Before metadata, downloads or writes.
    instance,hostname=local_identity()
    expected=config['helper_name']+'.us-central1-c.c.'+PROJECT+'.internal'
    if instance!=config['helper_id'] or hostname!=expected:
        raise ValueError('Relay helper identity refused')
    root=Path(root)/'browser-relay'
    root.mkdir(mode=0o700,exist_ok=False)
    files={}
    process=None
    try:
        for label,name in config['objects'].items():
            raw=blob(name)
            if not 1<=len(raw)<=128*1024:raise ValueError('Relay input size refused')
            if label=='script' and hashlib.sha256(raw).hexdigest()!=config['script_sha256']:
                raise ValueError('Public relay script fingerprint differs')
            path=root/label
            path.write_bytes(raw);path.chmod(0o600);files[label]=path
        private_file(files['key']);private_file(files['token'])
        # The existing public author CA is supplied by the parent data setup.
        ca=Path(root).parent/'serving-ca.pem'
        trust=ssl.create_default_context(cafile=str(ca))
        validate(config,datetime.now(timezone.utc))
        process=subprocess.Popen([sys.executable,'-I','-B',str(files['script']),
            '--start',config['start'],'--end',config['end'],'--ca',str(ca),
            '--cert',str(files['cert']),'--key',str(files['key']),'--token',str(files['token'])],
            stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        ready=False
        for _ in range(50):
            if process.poll() is not None:raise RuntimeError('Relay startup refused')
            try:
                with trust.wrap_socket(socket.create_connection(('127.0.0.1',8443),timeout=1),server_hostname=expected) as s:
                    s.sendall(b'HEAD / HTTP/1.1\r\nHost: relay\r\nConnection: close\r\n\r\n')
                    if b' 403 ' not in s.recv(256).split(b'\r\n')[0]:
                        raise ValueError('Relay credential gate differs')
                ready=True;break
            except (ConnectionError,TimeoutError):time.sleep(.1)
        if not ready:raise RuntimeError('Verified relay endpoint unavailable')
        yield process
    finally:
        if process is not None and process.poll() is None:
            process.terminate()
            try:process.wait(timeout=5)
            except subprocess.TimeoutExpired:process.kill();process.wait(timeout=5)
        # Session credential and endpoint private key are disposable local files.
        for label in ('key','token'):
            if label in files:files[label].unlink(missing_ok=True)
