"""Owner Cloud Shell preview -> IAP -> temporary HTTPS relay -> fixed ERP.

Requires a fresh approved window. Does not start ERP VMs, grant access, upload
secrets, or change cloud configuration. Each localhost port selects one tenant;
browser input cannot choose a destination or supply the relay credential.
"""
import argparse
from datetime import datetime, timezone
import http.client
import json
from pathlib import Path
import re
import socket
import ssl
import subprocess
import threading
import time

from deploy.protected import browser_test_relay as relay


class PreviewHandler(relay.Handler):
    def target(self):
        return self.server.tenant


class Preview(relay.Relay):
    def __init__(self, tenant, host, context, token, expires, local_port, tunnel_port):
        super().__init__(('127.0.0.1', local_port), context, token, expires,
                         upstreams={tenant: host})
        self.RequestHandlerClass = PreviewHandler
        self.tenant, self.tunnel_port = tenant, tunnel_port
        self.extra_headers = {'X-Jakh-Relay-Token': token, 'X-Jakh-Relay-Tenant': tenant}

    def open_connection(self, host, timeout):
        context, port = self.context, self.tunnel_port
        class IAPConnection(http.client.HTTPSConnection):
            def connect(self):
                self.sock = context.wrap_socket(socket.create_connection(
                    ('127.0.0.1', port), timeout=self.timeout), server_hostname=host)
        return IAPConnection(host, 8443, context=context, timeout=timeout)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('tenant', choices=tuple(relay.UPSTREAMS))
    for key in ('start', 'end', 'helper-name', 'helper-id', 'ca', 'token'):
        p.add_argument('--'+key, required=True)
    args=p.parse_args()
    seconds=relay.window(datetime.fromisoformat(args.start),datetime.fromisoformat(args.end),datetime.now(timezone.utc))
    if not re.fullmatch(r'jakh-serving-brows-[a-z0-9-]{8,80}', args.helper_name) or not re.fullmatch(r'[0-9]+', args.helper_id):
        raise ValueError('Exact temporary helper identity required')
    # Read-back pins the observed helper; no name-only trust and no cloud mutation.
    row=json.loads(subprocess.check_output(['gcloud','compute','instances','describe',args.helper_name,
        '--project='+relay.PROJECT,'--zone=us-central1-c','--format=json','--quiet'],text=True,timeout=30))
    account='serving-data-s4721b@'+relay.PROJECT+'.iam.gserviceaccount.com'
    if (str(row['id'])!=args.helper_id or row['status']!='RUNNING'
        or row.get('networkInterfaces',[{}])[0].get('accessConfigs')
        or [x['email'] for x in row.get('serviceAccounts',[])]!=[account]
        or 'jakh-serving-s4721b-webcheck' not in row.get('tags',{}).get('items',[])):
        raise ValueError('Temporary helper identity or access scope differs')
    # Refresh the remaining duration after the read-only cloud call.
    seconds=relay.window(datetime.fromisoformat(args.start),datetime.fromisoformat(args.end),datetime.now(timezone.utc))
    host=args.helper_name+'.us-central1-c.c.'+relay.PROJECT+'.internal'
    token=relay.private_file(Path(args.token)).decode().strip()
    local_port,tunnel_port=(8180,18443) if args.tenant=='pilot' else (8181,18444)
    server=Preview(args.tenant,host,ssl.create_default_context(cafile=args.ca),token,
                   time.monotonic()+seconds,local_port,tunnel_port)
    tunnel=subprocess.Popen(['gcloud','compute','start-iap-tunnel',args.helper_name,'8443',
        '--project='+relay.PROJECT,'--zone=us-central1-c','--account=jame17291@gmail.com',
        '--local-host-port=127.0.0.1:'+str(tunnel_port),'--verbosity=error'],
        stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,start_new_session=True)
    thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    try:
        while time.monotonic()<server.expires:
            if tunnel.poll() is not None:
                raise RuntimeError('Temporary IAP application tunnel ended')
            time.sleep(min(1,max(0,server.expires-time.monotonic())))
    finally:
        server.shutdown();server.server_close();thread.join(timeout=2)
        tunnel.terminate()
        try:tunnel.wait(timeout=5)
        except subprocess.TimeoutExpired:tunnel.kill();tunnel.wait(timeout=5)


if __name__=='__main__':main()
