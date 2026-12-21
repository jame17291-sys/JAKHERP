#!/usr/bin/env python3
"""Preview only. Opens a demo release's private candidate on Cloud Shell port 18069 (from the
18 December 2026 relay). It records no decision and changes nothing on the server.

Run by deploy/release/run_demo_release.sh preview, which passes an already authenticated SSH
control socket. The candidate's address and script pin come from the server's private-ready
receipt, read through demo_release.py private-ready (which re-inspects the container).
"""
import argparse
import datetime as dt
import ipaddress
import json
import os
from pathlib import Path
import re
import shlex
import stat
import subprocess
import threading
import time

import preview_asset_relay as relay
import preview_websocket
from request_bridge import Bridge
from source_transfer import acquire, confirmed_endpoint

NOTE = Path.home() / '.jakh-demo-release' / 'preview.json'


def write_note(blob):
    NOTE.parent.mkdir(mode=0o700, exist_ok=True)
    pending = NOTE.with_name(NOTE.name + '.tmp')
    fd = os.open(pending, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, 'w') as stream:
        json.dump(blob, stream)
    os.replace(pending, NOTE)


def main():
    parser = argparse.ArgumentParser(description='Open the private preview of a demo release.')
    parser.add_argument('--control-socket', type=Path, required=True)
    parser.add_argument('--vm', required=True, help='Name used with the authenticated SSH connection')
    parser.add_argument('--run', required=True)
    parser.add_argument('--tool', required=True, help="demo_release.py's path on the server")
    args = parser.parse_args()
    assert re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9_.@-]*', args.vm)
    assert re.fullmatch(r'[0-9]{6}-[0-9a-f]{7}-r[0-9]{1,2}', args.run)
    assert re.fullmatch(r'/opt/jakh-demo-release/[0-9a-f]{40}/deploy/release/demo_release\.py', args.tool)
    assert stat.S_ISSOCK(args.control_socket.stat().st_mode)
    client = ['ssh', '-S', str(args.control_socket), '-o', 'BatchMode=yes', '-o', 'ExitOnForwardFailure=yes']
    subprocess.run([*client, '-O', 'check', args.vm], check=True, timeout=10)

    def read_endpoint():
        remote = shlex.join(['sudo', '-n', 'python3', '-IB', args.tool, 'private-ready', '--run', args.run])
        return json.loads(subprocess.check_output([*client, '-T', args.vm, remote], timeout=25))

    ready = confirmed_endpoint(read_endpoint)
    if ready is None:
        raise SystemExit('No private preview is open for this run (not ready yet, answered, or ended).')
    address = ipaddress.IPv4Address(ready['address'])
    assert address.is_private and not (address.is_loopback or address.is_link_local
           or address.is_multicast or address.is_unspecified or address.is_reserved)
    assert (ready['remote_port'], ready['local_port']) == (8069, 18069) and ready['run'] == args.run
    expires = dt.datetime.fromisoformat(ready['ends'])
    assert 0 < (expires - dt.datetime.now(dt.timezone.utc)).total_seconds() <= 1560
    relay.pin(ready['asset'], ready['sha256'], ready['bytes'])
    print('Fetching and checking the candidate script bundle...', flush=True)
    verified = acquire(client, args.vm, ready, read_endpoint)
    expiry = expires.timestamp()
    if time.time() >= expiry:
        raise SystemExit('The preview window has ended')
    with Bridge(client, args.vm, ready, expiry) as bridge, relay.make_server(ready['local_port'], 18169) as server:
        server.bundle.value = verified
        server.bridge = bridge
        preview_websocket.configure(server, client, args.vm, ready, expiry)
        origin = server.ws_config[1]
        asset = relay.ASSET + '?preview_gzip=' + server.nonce
        write_note({'run': ready['run'], 'candidate': ready['candidate'], 'ends': ready['ends'], 'origin': origin,
                    'asset': asset, 'bytes': relay.SIZE, 'sha256': relay.SHA})
        worker = threading.Thread(target=server.serve_forever, kwargs={'poll_interval': 0.2}, daemon=True)
        worker.start()
        try:
            print('PREVIEW READY until ' + ready['ends'], flush=True)
            print('Open in a new browser tab: ' + origin + '/web/login', flush=True)
            print('Script to check in DevTools > Network: ' + asset.rsplit('/', 1)[1], flush=True)
            print('Keep this tab open. When done, run accept (or reject) in a second Cloud Shell tab.', flush=True)
            while time.time() < expiry:
                time.sleep(2)
                if bridge.closed.is_set():
                    raise SystemExit('The preview connection dropped. Run preview again while the window is open.')
                current = read_endpoint()
                if current is None:
                    break
                if current != ready:
                    raise RuntimeError('The private preview receipt changed')
        except KeyboardInterrupt:
            pass
        finally:
            server.shutdown()
            worker.join(timeout=3)
    print('Preview closed.', flush=True)


if __name__ == '__main__':
    main()
