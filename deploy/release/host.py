#!/usr/bin/env python3
"""Prepare a customer's own server for its JAKH systems (deploy/CUSTOMER-SETUP-PLAN.md,
step 4; deploy/CUSTOMER-SERVER-RUNBOOK.md).

A customer server runs no jakh.net: only that customer's systems (records in
deploy/tenants/ whose "host" is the server), each created by tenant.py, behind one
gateway reached through the server's own Cloudflare Tunnel. Run as root from the
reviewed checkout:
    sudo python3 deploy/release/host.py survey
    sudo python3 deploy/release/host.py --host-of NAME <stage>
NAME is any system on the server (demo on jakh.net's server).

Stages (receipts in ~/.jakh-host/; nothing secret is printed):
  survey       read-only, on any server (jakh.net's too): operating system, Docker,
               AppArmor and user namespaces, the jakh-pdf profile, disk and memory,
               listening ports, a Cloudflare Tunnel, containers and Docker networks
  ship-export  on jakh.net's server, read-only for Docker: the running release's
               image-level facts and the exact image identities to
               ~/jakh-ship/<release folder>.json. The image itself is streamed from Cloud
               Shell straight into the customer server's Docker (see the runbook)
  ship-import  on the customer server: the streamed image is the shipped release, the
               gateway image (jakh.net's, by digest) and the pinned PostgreSQL image are
               pulled and identical, and the release's image-level facts are written
               where tenant.py reads them
  pdf-sandbox  on the customer server: where AppArmor restricts user namespaces (Ubuntu
               24.04), the reviewed jakh-pdf profile, as release.py pdf-apparmor
  gateway      on the customer server: its private network and the hardened gateway
               container on 127.0.0.1:8911, answering no address yet (tenant.py route
               adds each system's entry)
Then, per system: tenant.py plan, create, init, facts, serve, route; backups with
deploy/offsite/jakh_backup.py --tenant NAME install. A later release: its shipment
from jakh.net once jakh.net runs it (ship-export, the image streamed, ship-import, from
that release's checkout), then tenant.py release-plan, release-rehearse, release-cutover.
"""
import argparse
import importlib.util
import ipaddress
import json
import os
from pathlib import Path
import re
import shutil
import sys

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parents[1]          # the reviewed checkout this tool runs from
# The gateway network on a customer server: the gateway and each system's ERP (which
# also sends mail through it). Fixed so the gateway's trusted tunnel address is known
# (gateway/customer-host.nginx.conf: set_real_ip_from).
PRIVATE_SUBNET, PRIVATE_GATEWAY, GATEWAY_IP = '10.80.0.0/24', '10.80.0.1', '10.80.0.10'
GATEWAY_PORT = 8911               # loopback only, as on jakh.net; the tunnel's origin
GATEWAY_CONF = Path('/etc/jakh-gateway/nginx.conf')
GATEWAY_HARDENING = ['--user', '101:101', '--read-only', '--tmpfs', '/tmp:rw,nosuid,noexec,size=64m',
                     '--cap-drop', 'ALL', '--security-opt', 'no-new-privileges:true', '--init',
                     '--restart', 'unless-stopped', '--log-driver', 'json-file']
IMAGE_ID = re.compile(r'sha256:[0-9a-f]{64}')
BY_DIGEST = re.compile(r'[a-z0-9][a-z0-9._/-]*@sha256:[0-9a-f]{64}')
SHIPMENT_KEYS = {'schema', 'release', 'image_id', 'image_bytes', 'facts', 'gateway_image', 'gateway_image_id'}


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


tenant = load('jakh_tenant_for_host', HERE / 'tenant.py')
release, records, gateway_config = tenant.release, tenant.records, tenant.gateway_config
Stop, require, run, out = release.Stop, release.require, release.run, release.out
HOST_ROOT = release.RELEASES.parent / '.jakh-host'
SHIP_ROOT = release.RELEASES.parent / 'jakh-ship'
RECORD = None
HERE_RECORDS = []


def select(name):
    """The server of the named system: all its records, validated together."""
    global RECORD, HERE_RECORDS
    try:
        records.load_all()
        RECORD = records.load(name)
        HERE_RECORDS = [record for record in records.load_all() if record['host'] == RECORD['host']]
    except records.RecordError as error:
        raise Stop('Tenant records: %s' % error)
    release.apply_tenant(RECORD)
    release.SOURCE = SOURCE   # the reviewed PDF sandbox profiles (hash-checked)
    use_host_root()


def use_host_root():
    release.RELEASE_ROOT = HOST_ROOT


def receipt(name, data):
    return release.receipt(name, {'host': RECORD['host'] if RECORD else None, **data})


def customer_server():
    require(not any(record['adopted'] for record in HERE_RECORDS),
            "This is jakh.net's server; host.py prepares a customer's own server only")
    return HERE_RECORDS


def shipment_path():
    return SHIP_ROOT / ('%s.json' % release.RELEASE_FOLDER)


def image_inspect(reference):
    result = run('docker', 'image', 'inspect', reference, check=False)
    return json.loads(result.stdout)[0] if result.returncode == 0 else None


def operator_owned(path):
    """The operator account (sudo's caller) can read it, so Cloud Shell can copy it."""
    os.chown(path, int(os.environ['SUDO_UID']), int(os.environ['SUDO_GID']))


# ---------------------------------------------------------------- stages

def probe(*args):
    result = run(*args, check=False, timeout=60)
    return (result.stdout or b'').decode(errors='replace').strip() if result.returncode == 0 else None


def pairs(path, separator):
    try:
        lines = Path(path).read_text().splitlines()
    except OSError:
        return {}
    return dict(line.split(separator, 1) for line in lines if separator in line)


def gigabytes(meminfo, key):
    return round(int(meminfo[key].split()[0]) / 1e6, 2) if key in meminfo else None


def stage_survey(_args):
    os_release, meminfo = pairs('/etc/os-release', '='), pairs('/proc/meminfo', ':')
    usage = shutil.disk_usage('/')
    values = release.user_namespaces()
    containers = [line.split('\t') for line in (probe('docker', 'ps', '-a', '--format', '{{.Names}}\t{{.Image}}\t{{.State}}') or '').splitlines()]
    listening = sorted({line.split()[3] for line in (probe('ss', '-ltnH') or '').splitlines() if len(line.split()) > 3})
    survey = {
        'os': os_release.get('PRETTY_NAME', '').strip('"'), 'kernel': os.uname().release, 'cpus': os.cpu_count(),
        'memory_gb': gigabytes(meminfo, 'MemTotal'), 'memory_available_gb': gigabytes(meminfo, 'MemAvailable'),
        'disk_free_gb': round(usage.free / 1e9, 2), 'disk_total_gb': round(usage.total / 1e9, 2),
        'docker': probe('docker', 'version', '--format', '{{.Server.Version}}'),
        # Image identities are compared exactly between servers: the same storage driver is needed.
        'docker_storage_driver': probe('docker', 'info', '--format', '{{.Driver}}'),
        'docker_packages': probe('dpkg-query', '-W', '-f', '${Package} ${Version}\\n', 'docker-ce', 'docker.io', 'containerd.io'),
        'user_namespaces': values, 'apparmor_restricts_user_namespaces': release.apparmor_restricted(values),
        'jakh_pdf_profile_ready': release.pdf_apparmor_ready(),
        'cloudflared_service': probe('systemctl', 'is-active', 'cloudflared'),
        'cloudflared_containers': [c[0] for c in containers if len(c) > 1 and 'cloudflare' in c[1]],
        'listening_tcp': listening,
        'containers': [{'name': c[0], 'image': c[1], 'state': c[2]} for c in containers if len(c) == 3],
        'docker_subnets': release.docker_subnets() if probe('docker', 'version') is not None else None,
        'jakh_releases': sorted(path.parent.name for path in release.RELEASES.glob('*/launcher-facts.private.json')),
    }
    release.report(receipt('survey', survey))


def stage_ship_export(_args):
    require(RECORD['adopted'], "ship-export runs on jakh.net's server (--host-of demo)")
    facts = json.loads((release.RELEASES / release.RELEASE_FOLDER / 'launcher-facts.private.json').read_text())
    image = facts['candidate_image_id']
    require(facts['release'] == release.RELEASE and release.running(release.NEW_APP)
            and release.inspect(release.NEW_APP)['Image'] == image, 'The release %s is not the one running here' % release.RELEASE)
    missing = [key for key in tenant.IMAGE_FACTS if key not in facts]
    require(not missing, 'The release facts lack %s' % ', '.join(missing))
    gateway_id = release.inspect(release.GATEWAY)['Image']
    digests = [d for d in (image_inspect(gateway_id) or {}).get('RepoDigests') or [] if BY_DIGEST.fullmatch(d)]
    require(digests, "The gateway's image has no registry digest; it cannot be pulled by digest elsewhere")
    shipment = {'schema': 1, 'release': release.RELEASE, 'image_id': image, 'image_bytes': image_inspect(image)['Size'],
                'facts': {key: facts[key] for key in tenant.IMAGE_FACTS},
                'gateway_image': digests[0], 'gateway_image_id': gateway_id}
    SHIP_ROOT.mkdir(mode=0o700, exist_ok=True)
    operator_owned(SHIP_ROOT)
    path = shipment_path()
    path.write_text(json.dumps(shipment, indent=1, sort_keys=True) + '\n')
    os.chmod(path, 0o600)
    operator_owned(path)
    release.report(receipt('ship-export', {'path': str(path), 'sha256': release.file_sha(path), 'image_id': image,
                                           'image_gb': round(shipment['image_bytes'] / 1e9, 2), 'gateway_image': digests[0]}))


def read_shipment(path):
    try:
        shipment = json.loads(path.read_text())
    except (OSError, ValueError) as error:
        raise Stop('No readable shipment at %s (%s); copy it from jakh.net first' % (path, error))
    require(isinstance(shipment, dict) and set(shipment) == SHIPMENT_KEYS and shipment['schema'] == 1, 'Unexpected shipment')
    require(shipment['release'] == release.RELEASE,
            'The shipment is %s; this checkout is for %s' % (shipment['release'], release.RELEASE))
    facts = shipment['facts']
    require(isinstance(facts, dict) and set(facts) == set(tenant.IMAGE_FACTS) and facts['release'] == release.RELEASE
            and facts['candidate_image_id'] == shipment['image_id'], 'The shipped facts do not belong to the shipped image')
    require(IMAGE_ID.fullmatch(shipment['image_id']) and IMAGE_ID.fullmatch(shipment['gateway_image_id'])
            and BY_DIGEST.fullmatch(shipment['gateway_image']), 'The shipment names an image without its exact identity')
    return shipment


def stage_ship_import(args):
    customer_server()
    shipment = read_shipment(Path(args.shipment) if args.shipment else shipment_path())
    require(image_inspect(shipment['image_id']) is not None,
            'The release image is not on this server; stream it from Cloud Shell first (deploy/CUSTOMER-SERVER-RUNBOOK.md)')
    for reference, wanted in ((shipment['gateway_image'], shipment['gateway_image_id']), (tenant.PG_IMAGE, None)):
        run('docker', 'pull', '--quiet', reference, timeout=1800)
        found = image_inspect(reference)
        require(found is not None and (wanted is None or found['Id'] == wanted), '%s is not the expected image' % reference)
    folder = release.RELEASES / release.RELEASE_FOLDER
    target = folder / 'launcher-facts.private.json'
    text = json.dumps(shipment['facts'], indent=1, sort_keys=True) + '\n'
    if target.exists():
        require(target.read_text() == text, 'Different release facts are already at %s; inspect them first' % target)
    else:
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        target.write_text(text)
        os.chmod(target, 0o600)
    release.report(receipt('ship-import', {'release': shipment['release'], 'image_id': shipment['image_id'],
                                           'gateway_image': shipment['gateway_image'], 'pg_image': tenant.PG_IMAGE,
                                           'facts_sha256': release.file_sha(target)}))


def stage_pdf_sandbox(_args):
    customer_server()
    values = release.user_namespaces()
    if release.apparmor_restricted(values) and not release.pdf_apparmor_ready():
        release.stage_pdf_apparmor(None)
    require(release.user_namespaces_allowed(values, apparmor_profile=release.pdf_apparmor_ready()),
            'This server does not allow the PDF sandbox its user namespaces; see the survey')
    release.report(receipt('pdf-sandbox', {'apparmor_profile_needed': release.apparmor_restricted(values),
                                           'apparmor_profile_ready': release.pdf_apparmor_ready(), 'user_namespaces': values}))


def overlaps(subnet, other):
    a, b = ipaddress.ip_network(subnet), ipaddress.ip_network(other)
    return a.version == b.version and a.overlaps(b)


def network_subnets(name):
    return [config.get('Subnet') for config in (release.inspect_network(name).get('IPAM') or {}).get('Config') or []]


def stage_gateway(_args):
    here = customer_server()
    shipped = release.read_receipt('ship-import')
    names = {(record['gateway_container'], record['app_network']) for record in here}
    require(len(names) == 1, 'The systems on this server name different gateways or gateway networks')
    gateway, network = names.pop()
    for record in here:
        for key, subnet in records.subnets(record).items():
            require(not overlaps(subnet, PRIVATE_SUBNET),
                    '%s %s of %s overlaps the gateway network %s' % (key, subnet, record['name'], PRIVATE_SUBNET))
    require(not release.exists(gateway), '%s already exists; inspect it first' % gateway)
    if release.exists_network(network):
        require(not release.inspect_network(network).get('Internal') and network_subnets(network) == [PRIVATE_SUBNET],
                '%s exists but is not the reviewed gateway network' % network)
    else:
        taken = release.docker_subnets()
        require(not any(overlaps(subnet, PRIVATE_SUBNET) for subnet in taken),
                '%s overlaps an existing Docker network' % PRIVATE_SUBNET)
        run('docker', 'network', 'create', '--driver', 'bridge', '--subnet', PRIVATE_SUBNET, '--gateway', PRIVATE_GATEWAY, network)
    text = (SOURCE / 'gateway' / gateway_config.CUSTOMER_BASE).read_text()
    require(gateway_config.reviewed([], SOURCE) == text, 'The customer gateway base is not a plain base configuration')
    if GATEWAY_CONF.exists():
        require(GATEWAY_CONF.read_text() == text, 'A different %s exists; inspect it first' % GATEWAY_CONF)
    else:
        GATEWAY_CONF.parent.mkdir(mode=0o755, parents=True, exist_ok=True)
        GATEWAY_CONF.write_text(text)
    os.chmod(GATEWAY_CONF, 0o644)   # read by nginx as UID 101; it holds no secret
    run('docker', 'run', '-d', '--name', gateway, *GATEWAY_HARDENING, '--network', network, '--ip', GATEWAY_IP,
        '-p', '127.0.0.1:%d:8080' % GATEWAY_PORT, '-v', '%s:/etc/nginx/nginx.conf:ro' % GATEWAY_CONF,
        '--entrypoint', 'nginx', shipped['gateway_image'], '-g', 'daemon off;')
    require(run('docker', 'exec', gateway, 'nginx', '-t', check=False).returncode == 0, 'nginx -t refused the gateway configuration')
    require(release.running(gateway) and release.gateway_conf_path() == GATEWAY_CONF and release.gateway_port() == GATEWAY_PORT,
            'The gateway is not running as reviewed; see: docker logs %s' % gateway)
    release.report(receipt('gateway', {'container': gateway, 'network': network, 'subnet': PRIVATE_SUBNET,
                                       'port': '127.0.0.1:%d' % GATEWAY_PORT, 'image': shipped['gateway_image'],
                                       'config_sha256': release.file_sha(GATEWAY_CONF)}))


STAGES = {'survey': stage_survey, 'ship-export': stage_ship_export, 'ship-import': stage_ship_import,
          'pdf-sandbox': stage_pdf_sandbox, 'gateway': stage_gateway}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('stage', choices=sorted(STAGES))
    parser.add_argument('--host-of', help='a system on this server, deploy/tenants/<name>.json (not needed for survey)')
    parser.add_argument('--shipment', help='ship-import: the shipment file (default ~/jakh-ship/<release folder>.json)')
    args = parser.parse_args()
    if os.geteuid() != 0 or not os.environ.get('SUDO_USER'):
        sys.exit('Run with sudo from the operator account')
    try:
        if args.host_of:
            select(args.host_of)
        else:
            require(args.stage == 'survey', '--host-of is needed for %s' % args.stage)
            use_host_root()
        STAGES[args.stage](args)
    except Stop as error:
        print('STOPPED: ' + str(error), file=sys.stderr)
        sys.exit(2)


if __name__ == '__main__':
    main()
