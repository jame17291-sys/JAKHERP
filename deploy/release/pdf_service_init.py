#!/usr/bin/env python3
"""Owner-run on the demo VM: recreate the live PDF service container with --init.

15 November 2026: the live jakh-pdf-r19 ran pdf_service.py as PID 1, which never reaps the
processes Chromium leaves behind. After 40 hours it held 161 zombies (105 chromium, 56
chrome_crashpad), 164 of its 256 tasks, and every governed PDF failed with HTTP 422. The R35+
releases overlay the ERP image but never recreate this container, so it still runs R19 code.

This recreates it, same name, from the image of the running jakh-demo-r<N>-live app, with
release.pdf_run_args: exactly the settings release.py start_pdf gives, which now include
--init, so docker-init is PID 1 and reaps them. The running container's json-file rotation
(--log-opt; publish_public_r19.py added max-size=10m, max-file=3) is kept as it is. Runs as root, only through
run_pdf_service_init.sh (systemd-run unit jakh-pdf-init-<UTC time>).

Before changing anything it refuses (exit 2) while another jakh-* service unit is active,
in the nightly reset window (21:50-22:40 UTC), unless exactly one live app answers as "app",
or unless the running container is the reviewed one (release.py recipe, reviewed seccomp,
the app's own token). A stopped probe container made with the new arguments must show the
same settings as the running one, --init apart; the probe is then removed.

Idempotent: a container already on --init and on the app's image is only checked. Otherwise
the running container is stopped and kept, renamed jakh-pdf-r19-before-init-<id>, with
restart "no". The new one must show identical settings plus --init, report healthy, run
docker-init as PID 1, be what "pdf" resolves to in the app, refuse a request without the
token, render English and Arabic synthetic pages for the app through the service three times,
leave no zombie, and the demo sign-in page must still answer. On any failure (exit 1) the new
container is removed and the previous one is renamed back and started.

Prints PDF_INIT_JSON:{...} and keeps it as result.json in a new private
.jakh-releases/pdf-init-<UTC time>. Never prints the token or document content. Changes no
app, database, gateway, network, token, image or timer.
"""
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import signal
import stat
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import release as R  # noqa: E402  (the reviewed recipe: PDF_INIT, PDF_HARDENING, pdf_run_args)

PDF = 'jakh-pdf-r19'
PDF_NET = R.PDF_NET
LIVE_APP = re.compile(r'jakh-demo-r([0-9]+)-live')
APP_NETWORK, APP_ALIAS = R.PRIVATE_NET, R.APP_ALIAS
TOKEN_IN_CONTAINER = R.CONTROL + '/pdf-token'
TOKEN_UID = 101  # release.pdf_token: the ERP user owns it, mode 0400
SECCOMP = HERE.parent / 'pdf' / 'chromium-seccomp.json'
DEMO_HOST = 'demo.jakh.net'
# jakh-demo-reset.timer stops and starts the demo app at 22:00 UTC (02:00 UAE).
RESET_WINDOW = (datetime.time(21, 50), datetime.time(22, 40))
KEPT = PDF + '-before-init-'
PROBE = 'jakh-pdf-init-probe'
# publish_public_r19.py started jakh-pdf-r19 with release.PDF_HARDENING plus --log-opt max-size=10m
# --log-opt max-file=3. Only json-file rotation options are kept; anything else is refused.
LOG_ROTATION = frozenset({'max-size', 'max-file', 'compress'})
# Filled in by the daemon, or (Init) the one intended change; every other HostConfig key must match.
NOT_SETTINGS = frozenset({'Init', 'ConsoleSize', 'MaskedPaths', 'ReadonlyPaths'})
ROUNDS = 3
MARKER = 'PDF_INIT_JSON:'
# A new private folder for each run's result.json: the operator's .jakh-releases, beside these tools.
RESULTS = HERE.parents[1].parent

# In the PDF container: who is PID 1 and what is left behind (names only, never arguments).
PROCESS_SCAN = r'''
import json, os
rows = []
for name in os.listdir('/proc'):
    if name.isdigit():
        try:
            raw = open('/proc/%s/stat' % name, 'rb').read()
        except OSError:
            continue
        rows.append((raw[raw.rindex(b')') + 2:].split()[0], raw[raw.index(b'(') + 1:raw.rindex(b')')].decode(errors='replace')))
try:
    tasks = int(open('/sys/fs/cgroup/pids.current').read())
except (OSError, ValueError):
    tasks = None
zombies = [name for state, name in rows if state == b'Z']
print(json.dumps({'pid1': open('/proc/1/cmdline', 'rb').read().split(b'\0')[0].decode(errors='replace'),
                  'processes': len(rows), 'zombies': len(zombies), 'zombie_names': sorted(set(zombies)), 'tasks': tasks}))
'''
# In the app: where "pdf" resolves, and the service's health through that address.
RESOLVE = ("import json, socket; print(json.dumps(sorted({a[4][0] for a in socket.getaddrinfo('pdf', %d, "
           "proto=socket.IPPROTO_TCP)})))" % R.PDF_PORT)
HEALTH_VIA_APP = ("import urllib.request; print(urllib.request.build_opener(urllib.request.ProxyHandler({}))"
                  ".open('http://pdf:%d/health', timeout=10).read().decode())" % R.PDF_PORT)
SERVICE_FILES = ("import hashlib, json, os; d = %r; r = {n: open(os.path.join(d, n), 'rb').read() for n in ('pdf_service.py', 'pdf_browser.py')}; "
                 "print(json.dumps({**{n: hashlib.sha256(v).hexdigest() for n, v in r.items()}, "
                 "'reaps_as_pid1': b'def reap_orphans' in r['pdf_service.py']}))" % os.path.dirname(R.PDF_SERVICE))
# In the app, as the ERP does: its own service address and token, synthetic pages only.
RENDER = r'''
import base64, json, os, sys, time, urllib.request
url = os.environ.get('JAKH_PDF_SERVICE_URL') or 'http://pdf:8070/render'
with open(os.environ.get('JAKH_PDF_SERVICE_TOKEN_FILE') or '/run/control/pdf-token') as stream:
    token = stream.read().strip()
paper = json.dumps({'width': 210, 'height': 297, 'top': 20, 'right': 10, 'bottom': 15, 'left': 10})
pages = {
    'en': "<html lang='en' dir='ltr' data-jakh-paper='%s'><body><div class='article'><h2>JAKH PDF service check</h2>"
          "<p>Synthetic page, no business data. 275.00 AED</p></div><div class='footer'>JAKH ERP</div></body></html>" % paper,
    'ar': "<html lang='ar' dir='rtl' data-jakh-paper='%s'><body><div class='article'><h2>فحص خدمة PDF</h2>"
          "<p>صفحة تجريبية بلا بيانات"
          " 275.00 درهم</p></div><div class='footer'>JAKH ERP</div></body></html>" % paper}
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
result = {'rounds': int(sys.argv[1]), 'en': [], 'ar': [], 'seconds': []}
for _ in range(result['rounds']):
    for language, html in pages.items():
        started = time.monotonic()
        body = json.dumps({'documents': [base64.b64encode(html.encode('utf-8')).decode()]}).encode()
        request = urllib.request.Request(url, data=body, method='POST',
                                         headers={'X-JAKH-PDF-Token': token, 'Content-Type': 'application/json'})
        pdf = base64.b64decode(json.loads(opener.open(request, timeout=90).read())['pdfs'][0])
        if not pdf.startswith(b'%PDF-') or len(pdf) < 1000:
            raise SystemExit('The service returned no valid PDF for ' + language)
        result[language].append(len(pdf))
        result['seconds'].append(round(time.monotonic() - started, 2))
print('PDF_INIT_RENDER ' + json.dumps(result))
'''


class Refused(R.Stop):
    """Stopped before anything was changed."""


class Interrupted(Exception):
    """SIGTERM or SIGINT: handled like any failure, so the previous container goes back."""


def interrupted(signum, _frame):
    raise Interrupted('stopped by signal %d' % signum)


def phase(text):
    print('phase: ' + text, flush=True)


def now():
    return datetime.datetime.now(datetime.timezone.utc)


def inspect(name):
    """docker inspect of a container, or None when there is none of that name."""
    result = R.run('docker', 'inspect', '--type', 'container', name, check=False)
    return json.loads(result.stdout)[0] if result.returncode == 0 else None


def image_config(image):
    return json.loads(R.out('docker', 'image', 'inspect', image))[0].get('Config') or {}


def own_unit():
    try:
        lines = Path('/proc/self/cgroup').read_text().splitlines()
    except OSError:
        return None
    for line in lines:
        match = re.search(r'/([^/]+\.service)$', line)
        if match:
            return match.group(1)
    return None


def busy_units(own):
    """Every other jakh-* service that is running: a release, rehearsal, backup or reset."""
    listing = R.out('systemctl', 'list-units', '--type=service', '--state=active,activating,deactivating,reloading',
                    '--no-legend', '--plain', 'jakh-*')
    return sorted(line.split()[0] for line in listing.splitlines() if line.split() and line.split()[0] != own)


def in_reset_window(moment):
    return RESET_WINDOW[0] <= moment.time() <= RESET_WINDOW[1]


def live_app():
    names = R.out('docker', 'ps', '--format', '{{.Names}}').split()
    apps = sorted(name for name in names if LIVE_APP.fullmatch(name))
    if len(apps) != 1:
        raise Refused('Expected exactly one running jakh-demo-r<N>-live app, found: %s' % (', '.join(apps) or 'none'))
    info = inspect(apps[0])
    networks = (info.get('NetworkSettings') or {}).get('Networks') or {}
    if APP_ALIAS not in ((networks.get(APP_NETWORK) or {}).get('Aliases') or []):
        raise Refused('%s is not the app behind the gateway (%s on %s)' % (apps[0], APP_ALIAS, APP_NETWORK))
    if PDF_NET not in networks:
        raise Refused('%s is not connected to %s' % (apps[0], PDF_NET))
    if not re.fullmatch(r'sha256:[0-9a-f]{64}', info.get('Image') or ''):
        raise Refused('No image ID for ' + apps[0])
    return info


def token_source(info):
    sources = [m.get('Source') for m in info.get('Mounts') or []
               if m.get('Destination') == TOKEN_IN_CONTAINER and m.get('Type') == 'bind' and m.get('RW') is False]
    if len(sources) != 1:
        raise Refused('%s does not mount exactly one read-only PDF token' % info['Name'].lstrip('/'))
    return Path(sources[0])


def token_bind(info):
    """The token's host path exactly as the container's -v gave it (kept for the new one)."""
    suffix = ':%s:ro' % TOKEN_IN_CONTAINER
    binds = [bind[:-len(suffix)] for bind in (info.get('HostConfig') or {}).get('Binds') or [] if bind.endswith(suffix)]
    if len(binds) != 1:
        raise Refused('%s does not bind exactly one read-only PDF token' % info['Name'].lstrip('/'))
    return binds[0]


def token_digest(path):
    """SHA-256 of a private token file: compared, never printed."""
    try:
        mode = os.lstat(path)
    except OSError:
        raise Refused('A PDF token file is missing') from None
    if not stat.S_ISREG(mode.st_mode) or mode.st_uid != TOKEN_UID or mode.st_mode & 0o077:
        raise Refused('A PDF token is not a private file of UID 101')
    return hashlib.sha256(path.read_bytes()).hexdigest()


def canonical_digest(text):
    return hashlib.sha256(json.dumps(json.loads(text), sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def security_options(options):
    """SecurityOpt with the seccomp profile (docker run inlines its JSON) as a canonical digest."""
    found = []
    for option in options or []:
        if option.startswith('seccomp=') and option[8:].lstrip().startswith('{'):
            option = 'seccomp=sha256:' + canonical_digest(option[8:])
        elif option in ('no-new-privileges:true', 'no-new-privileges=true'):
            option = 'no-new-privileges'
        found.append(option)
    return sorted(found)


def compact(value):
    """Missing, null, empty, false and zero are the same setting."""
    if isinstance(value, dict):
        value = {key: compact(item) for key, item in value.items()}
        return {key: item for key, item in value.items() if item not in (None, '', [], {}, 0, False)}
    if isinstance(value, list):
        return [compact(item) for item in value]
    return value


def settings(info, image):
    """What docker run decided for this container, normalised: HostConfig (but NOT_SETTINGS),
    command, user, the environment and labels added to the image's, and network endpoints."""
    host = {key: value for key, value in (info.get('HostConfig') or {}).items() if key not in NOT_SETTINGS}
    host['SecurityOpt'] = security_options(host.get('SecurityOpt'))
    config = info.get('Config') or {}
    own = {info['Id'], info['Id'][:12], info['Name'].lstrip('/')}
    networks = {name: {'aliases': sorted(alias for alias in endpoint.get('Aliases') or [] if alias not in own),
                       'ipam': endpoint.get('IPAMConfig'), 'links': endpoint.get('Links'), 'options': endpoint.get('DriverOpts')}
                for name, endpoint in ((info.get('NetworkSettings') or {}).get('Networks') or {}).items()}
    labels = image.get('Labels') or {}
    return compact({'host': host, 'user': config.get('User'), 'entrypoint': config.get('Entrypoint'), 'cmd': config.get('Cmd'),
                    'env': sorted(set(config.get('Env') or []) - set(image.get('Env') or [])),
                    'labels': {key: value for key, value in (config.get('Labels') or {}).items() if labels.get(key) != value},
                    'tty': config.get('Tty'), 'stdin': config.get('OpenStdin'), 'networks': networks})


def differences(left, right, prefix=''):
    """Names of the settings that differ (values are never printed: they hold paths)."""
    found = []
    for key in sorted(set(left) | set(right)):
        a, b = left.get(key), right.get(key)
        if isinstance(a, dict) and isinstance(b, dict):
            found += differences(a, b, prefix + key + '.')
        elif a != b:
            found.append(prefix + key)
    return found


def size(value):
    units = {'k': 1 << 10, 'm': 1 << 20, 'g': 1 << 30}
    return int(value[:-1]) * units[value[-1].lower()] if value[-1].lower() in units else int(value)


def log_rotation(old_settings):
    """The running container's json-file rotation options, to be kept (values are sizes and counts)."""
    log = (old_settings.get('host') or {}).get('LogConfig') or {}
    options = log.get('Config') or {}
    unknown = sorted(set(options) - LOG_ROTATION)
    if unknown:
        raise Refused('%s has log options this helper does not keep: %s' % (PDF, ', '.join(unknown)))
    if not all(isinstance(value, str) and re.fullmatch(r'[0-9A-Za-z.]{1,16}', value) for value in options.values()):
        raise Refused('%s has a log option value this helper does not keep' % PDF)
    return dict(options)


def with_log_options(run_args, options):
    """release.pdf_run_args plus --log-opt for each kept option, right after --log-driver."""
    args = list(run_args)
    at = args.index('--log-driver') + 2
    args[at:at] = [item for key in sorted(options) for item in ('--log-opt', '%s=%s' % (key, options[key]))]
    return args


def recipe(token, apparmor, seccomp_digest, log_options=None):
    """What release.pdf_run_args sets (but --init), plus the kept log rotation, in the settings() form."""
    host = {'NetworkMode': PDF_NET, 'Binds': ['%s:%s:ro' % (token, TOKEN_IN_CONTAINER)], 'RestartPolicy': {'Name': 'unless-stopped'},
            'SecurityOpt': ['seccomp=sha256:' + seccomp_digest] + list(apparmor)}
    user, flags = None, iter(R.PDF_HARDENING)
    for flag in flags:
        if flag == '--read-only':
            host['ReadonlyRootfs'] = True
            continue
        value = next(flags)
        if flag == '--user':
            user = value
        elif flag == '--tmpfs':
            path, options = value.split(':', 1)
            host.setdefault('Tmpfs', {})[path] = options
        elif flag == '--cap-drop':
            host.setdefault('CapDrop', []).append(value)
        elif flag == '--security-opt':
            host['SecurityOpt'].append(value)
        elif flag == '--memory':
            host['Memory'] = size(value)
        elif flag == '--pids-limit':
            host['PidsLimit'] = int(value)
        elif flag == '--shm-size':
            host['ShmSize'] = size(value)
        elif flag == '--log-driver':
            host['LogConfig'] = {'Type': value, **({'Config': dict(log_options)} if log_options else {})}
        else:
            raise Refused('release.PDF_HARDENING has a flag this helper does not know: ' + flag)
    host['SecurityOpt'] = sorted(host['SecurityOpt'])
    env = ['HOME=/tmp', 'XDG_CACHE_HOME=/tmp', 'JAKH_PDF_SERVICE_PORT=%d' % R.PDF_PORT, 'JAKH_PDF_SERVICE_TOKEN_FILE=' + TOKEN_IN_CONTAINER]
    return {'host': host, 'user': user, 'entrypoint': ['/usr/local/bin/python'], 'cmd': ['-B', R.PDF_SERVICE],
            'env': sorted(env), 'networks': {PDF_NET: {'aliases': ['pdf']}}}


def recipe_gaps(actual, expected):
    """The recipe's settings the running container lacks."""
    gaps = ['HostConfig.' + key for key, value in expected['host'].items() if actual.get('host', {}).get(key) != value]
    gaps += ['Env ' + item.split('=')[0] for item in expected['env'] if item not in actual.get('env', [])]
    gaps += [key for key in ('user', 'entrypoint', 'cmd', 'networks') if actual.get(key) != expected[key]]
    return gaps


def exec_python(container, code, *args, check=True):
    return R.run('docker', 'exec', container, '/usr/local/bin/python', '-c', code, *args, check=check, timeout=600)


def exec_json(container, code, *args):
    return json.loads((exec_python(container, code, *args).stdout or b'').decode().strip().splitlines()[-1])


def sign_in_answers():
    """The demo's own sign-in page through the gateway (as the nightly reset checks it)."""
    try:
        status, _headers, body = R.http_full(R.gateway_port(), '/web/login', headers={'Host': DEMO_HOST})
    except (OSError, R.Stop):
        return False
    return status == 200 and 'jakh-login-shell' in body


def wait_healthy(name, attempts=30):
    for _ in range(attempts):
        if R.pdf_health(name):
            return True
        time.sleep(2)
    return False


def wait_without_zombies(name, attempts=15):
    scan = exec_json(name, PROCESS_SCAN)
    for _ in range(attempts):
        if scan['zombies'] == 0:
            break
        time.sleep(1)
        scan = exec_json(name, PROCESS_SCAN)
    return scan


def create_args(run_args, name):
    """The same arguments for a stopped probe: docker create, another name."""
    args = list(run_args)
    assert args[:3] == ['docker', 'run', '-d'] and args[3:5] == ['--name', PDF]
    return ['docker', 'create', '--name', name] + args[5:]


def verify(app, old_settings, image):
    """Every acceptance check on the new container; returns the evidence or raises."""
    require = R.require
    require(wait_healthy(PDF), 'The new PDF service did not report healthy')
    info = inspect(PDF)
    require(info['State']['Running'] and info['HostConfig'].get('Init') is True and info['Image'] == app['Image'],
            'The new PDF container is not running with --init on the app image')
    changed = differences(settings(info, image), old_settings)
    require(not changed, 'The new PDF container differs from the previous one in: ' + ', '.join(changed))
    scan = exec_json(PDF, PROCESS_SCAN)
    require(scan['pid1'].endswith(('docker-init', 'tini')), 'PID 1 in the new PDF container is not docker-init')
    address = (info['NetworkSettings']['Networks'][PDF_NET] or {}).get('IPAddress')
    app_name = app['Name'].lstrip('/')
    require(exec_json(app_name, RESOLVE) == [address], '"pdf" does not resolve to the new container in ' + app_name)
    health = exec_json(app_name, HEALTH_VIA_APP)
    require(health.get('ok') is True and health.get('browser') is True, 'The app does not reach a healthy PDF service')
    require(R.pdf_refuses_without_token(app_name), 'The PDF service did not refuse a request without the token')
    rendered = exec_python(app_name, RENDER, str(ROUNDS)).stdout.decode()
    renders = json.loads(rendered.split('PDF_INIT_RENDER ', 1)[1].splitlines()[0])
    require(len(renders['en']) == len(renders['ar']) == ROUNDS, 'Not every English and Arabic render came back')
    after = wait_without_zombies(PDF)
    require(after['zombies'] == 0, 'The new PDF container still has %d zombies after the renders' % after['zombies'])
    require(sign_in_answers(), 'The demo sign-in page does not answer through the gateway')
    return {'pid1': scan['pid1'], 'renders': renders, 'after_renders': after, 'pdf_address_in_app': True, 'refuses_without_token': True,
            'sign_in_200': True, 'settings_identical_except_init': True}


def restore(old, kept):
    """Put the previous container back under its name, as it was."""
    phase('restore the previous PDF container')
    current = inspect(PDF)
    if current and current['Id'] != old['Id']:
        R.run('docker', 'rm', '-f', PDF)
    if inspect(kept):
        R.run('docker', 'rename', kept, PDF)
    R.run('docker', 'update', '--restart', old['HostConfig']['RestartPolicy']['Name'], PDF)
    R.run('docker', 'start', PDF)
    restored = inspect(PDF)
    return bool(restored and restored['Id'] == old['Id'] and wait_healthy(PDF))


def save(folder, value):
    folder.mkdir(mode=0o700, exist_ok=True)
    path = folder / 'result.json'
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + '\n')
    path.chmod(0o600)


def preflight(args, result):
    """Every check before anything changes; raises Refused (or anything else) with nothing changed."""
    phase('guards: root, no other jakh-* job, outside the nightly reset')
    if os.geteuid() != 0:
        raise Refused('Run as root (run_pdf_service_init.sh starts it with sudo systemd-run)')
    result['unit'] = own_unit()
    busy = busy_units(result['unit'])
    if busy:
        raise Refused('Another JAKH job is running; try again when it has finished: ' + ', '.join(busy))
    if in_reset_window(now()):
        raise Refused('The nightly demo reset runs at 22:00 UTC; run this outside 21:50-22:40 UTC')

    phase('read the live app and the running PDF container')
    app = live_app()
    app_name = app['Name'].lstrip('/')
    result.update(app=app_name, app_release=int(LIVE_APP.fullmatch(app_name).group(1)), app_image=app['Image'])
    old = inspect(PDF)
    if not old or not old['State']['Running']:
        raise Refused(PDF + ' is not running')
    old_image = image_config(old['Image'])
    old_settings = settings(old, old_image)
    token = token_bind(old)
    if token_digest(Path(token)) != token_digest(token_source(app)):
        raise Refused('The PDF container and %s do not share the same token' % app_name)
    if not SECCOMP.is_file() or R.file_sha(SECCOMP) != R.PDF_SECCOMP_SHA256:
        raise Refused('The reviewed Chromium seccomp profile is missing or changed')
    security = R.pdf_security(R.user_namespaces())
    apparmor = [value for flag, value in zip(security[::2], security[1::2]) if flag == '--security-opt']
    log_options = log_rotation(old_settings)
    result['log_options'] = log_options
    gaps = recipe_gaps(old_settings, recipe(token, apparmor, canonical_digest(SECCOMP.read_text()), log_options))
    if gaps:
        raise Refused('%s is not the reviewed PDF container (release.py start_pdf): %s' % (PDF, ', '.join(gaps)))
    try:
        before = exec_json(PDF, PROCESS_SCAN)
    except (R.Stop, ValueError, IndexError):
        before = {}  # docker exec can fail at the pids limit itself; the evidence is optional
    result['previous'] = {'id': old['Id'][:12], 'image': old['Image'], 'init': old['HostConfig'].get('Init') is True,
                          'healthy': bool(R.pdf_health(PDF)), **before}
    result['service_files_in_app_image'] = exec_json(app_name, SERVICE_FILES)
    if not sign_in_answers():
        raise Refused('The demo sign-in page does not answer through the gateway; fix that first')
    return app, old, old_image, old_settings, token, security, log_options


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    parser.add_argument('--source', required=True, help='the reviewed commit these tools came from (40 hex)')
    parser.add_argument('--plan', action='store_true',
                        help='every check and the stopped probe only: the running PDF service is not touched')
    args = parser.parse_args(argv)
    if not re.fullmatch(r'[0-9a-f]{40}', args.source):
        parser.error('--source must be the full 40-character commit')
    started = now()
    folder = RESULTS / ('pdf-init-' + started.strftime('%Y%m%dT%H%M%SZ'))
    result = {'stage': 'pdf-service-init', 'source': args.source, 'started_utc': started.isoformat(), 'plan': args.plan,
              'pdf': PDF, 'passed': False, 'changed': False}
    try:
        try:
            app, old, old_image, old_settings, token, security, log_options = preflight(args, result)
            if old['HostConfig'].get('Init') is True and old['Image'] == app['Image']:
                result['already_in_place'] = True
            else:
                kept = KEPT + old['Id'][:12]
                if inspect(kept) or inspect(PROBE):
                    raise Refused('%s or %s already exists; look at it before running this again' % (kept, PROBE))
                image = image_config(app['Image'])
                run_args = with_log_options(R.pdf_run_args(PDF, app['Image'], PDF_NET, token, security, SECCOMP,
                                                           old['HostConfig']['RestartPolicy']['Name']), log_options)
                phase('probe: create (never start) a container with the new arguments and compare its settings')
                try:
                    R.run(*create_args(run_args, PROBE))
                    probe = inspect(PROBE)
                    changed = differences(settings(probe, image), old_settings)
                    probe_init = probe['HostConfig'].get('Init')
                finally:
                    if inspect(PROBE):
                        R.run('docker', 'rm', PROBE)
                if changed or probe_init is not True:
                    raise Refused('The new arguments would change more than --init: ' + ', '.join(changed or ['Init']))
                result['probe'] = 'identical settings except --init'
        except Exception as error:  # noqa: BLE001 - nothing has been changed yet
            result['refused'] = str(error)[:300] if isinstance(error, R.Stop) else '%s: %s' % (type(error).__name__, str(error)[:280])
            return 2

        if result.get('already_in_place'):
            phase('already on --init and on the app image: checks only')
            if not args.plan:
                try:
                    result['checks'] = verify(app, old_settings, old_image)
                except Exception as error:  # noqa: BLE001 - reported; nothing was changed
                    result['failure'] = str(error)[:300]
                    return 1
            result['passed'] = True
            return 0
        if args.plan:
            phase('plan only: the PDF service was not touched')
            result.update(passed=True, would_keep=kept)
            return 0

        phase('replace: keep %s, start %s with --init from %s' % (kept, PDF, result['app']))
        result.update(changed=True, kept=kept)
        try:
            R.run('docker', 'update', '--restart', 'no', PDF)
            R.run('docker', 'stop', '--time', '15', PDF)
            R.run('docker', 'rename', PDF, kept)
            R.run(*run_args)
            phase('verify: health, settings, PID 1, app connection, token refusal, %d English and Arabic renders, zombies, sign-in'
                  % ROUNDS)
            result['checks'] = verify(app, old_settings, image)
            current = inspect(PDF)
            result['current'] = {'id': current['Id'][:12], 'image': current['Image'], 'init': current['HostConfig'].get('Init') is True}
        except Exception as error:  # noqa: BLE001 - whatever failed, the previous container goes back
            result['failure'] = str(error)[:300]
            try:
                result['restored'] = restore(old, kept)
            except Exception as again:  # noqa: BLE001
                result.update(restored=False, restore_failure=str(again)[:300])
            if not result['restored']:
                result['by_hand'] = ('sudo docker rm -f %s; sudo docker rename %s %s; sudo docker update --restart unless-stopped %s; '
                                     'sudo docker start %s' % (PDF, kept, PDF, PDF, PDF))
            return 1
        result['passed'] = True
        return 0
    finally:
        result['finished_utc'] = now().isoformat()
        try:
            save(folder, result)
            result['result_file'] = str(folder / 'result.json')
        except OSError:
            result['result_file'] = None
        print(MARKER + json.dumps(result, sort_keys=True, separators=(',', ':')), flush=True)


if __name__ == '__main__':
    signal.signal(signal.SIGTERM, interrupted)
    signal.signal(signal.SIGINT, interrupted)
    sys.exit(main())
