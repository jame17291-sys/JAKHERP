#!/usr/bin/env python3
"""Weekly retention rule for the JAKH server (owner request, 9 December 2026).

Owner: "set a rule and delete what makes sense automatically when the time is right". The server keeps filling up
because every demo release leaves a release folder, a package folder, golden copies and a stopped app behind
(handover/demo-retention-2026-11-28/README.md). This rule removes them on its own, once they can no longer be needed,
archive-first like the hand-run clean-ups of 14 November to 2 December.

Run on the VM as root:

  plan     read-only (the default): every candidate, whether it goes or stays and why, and the space it would free
  run      the same decisions, then archive each folder to the private backup bucket, read it back, compare
           SHA-256, and only then delete it; stopped apps are removed (their settings are kept in the run record)
  install  copies this file to /opt/jakh-retention and starts a weekly timer (Sundays 05:30 UTC) that does `run`
  remove   stops and removes the timer (nothing else)

What goes, and when ("when the time is right"):
  release state folders   /var/lib/jakh-<release>-<YYYYMMDD…>: not the live release's, and untouched for 14 days
  release package folders /opt/jakh-<release>-<YYYYMMDD…>: an older package of the same release after 1 day (only
                          the newest one is used); other releases' packages once not the live release's and 14 days old
  golden copies           /var/lib/jakh-demo-reset/golden/*: not golden.json's, not one of the newest two, 7 days old
  stopped release apps    jakh-demo-*-live containers stopped for 14 days, except the most recently stopped one
  the reset's pre-release copy, the Docker build cache older than 7 days, dangling images, downloaded packages

Never removed, whatever its age: anything mounted or named by a container that stays; anything named by a file that
stays (systemd units, timers, cron, /usr/local/bin, /etc/jakh-*, golden.json, every kept folder in /opt and /var/lib,
scripts in ~/.jakh-releases; documentation, patches, logs and Git source copies do not count), checked repeatedly
until nothing more is kept (the live release's controller names the rollback app and the older tool folder it
imports); the live app; images; volumes; the live database.

It refuses to change anything unless exactly one demo app is running and golden.json names it, the nightly reset or a
release is not holding the reset lock, and it is not 20:00-22:45 or 02:00-04:00 UTC. Archives live 35 days in the
bucket (its lifecycle rule). Each run leaves a record in /var/lib/jakh-retention/runs/ and emails the backups' alert
address only when something failed, was refused, or free space is below 5 GB.
"""
import argparse
import datetime
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import urllib.request

HOST = 'instance-20261015-185136'
BUCKET = 'gs://jakh-erp-backups-312916931539/release-recovery'
RESET = Path('/var/lib/jakh-demo-reset')
STATE = Path('/var/lib/jakh-retention')
INSTALL_DIR = Path('/opt/jakh-retention')
SYSTEMD = Path('/etc/systemd/system')
BACKUP_CONFIG = Path('/etc/jakh-backup/config.json')
ALERT_KEY = Path('/etc/jakh-backup/brevo.key')
DAY = 86400
AGE = {'release': 14, 'package': 14, 'superseded-package': 1, 'golden': 7, 'app': 14, 'pre-release': 14}
KEEP_GOLDEN = 2
LOW_DISK = 5 * 1024 ** 3
KEEP_RECORDS = 30
DATED = re.compile(r'^jakh-(?P<release>[a-z0-9]+(?:-[a-z0-9]+)*?)-(?P<date>20\d{6})(?P<suffix>[a-z0-9-]*)$')
# Folders with a date in their name that are not release leftovers: served configuration and tools.
NEVER = {'jakh-r47-live-20261123'}
# Where a file naming a candidate keeps it (plus every kept candidate folder and all of /opt).
SCAN = ['/etc/systemd/system', '/etc/cron.d', '/etc/crontab', '/var/spool/cron', '/usr/local/bin', '/etc/jakh-backup',
        '/etc/jakh-demo-reset', '/opt', str(RESET / 'golden.json')]


class Stop(RuntimeError):
    def __init__(self, message, quiet=False):
        super().__init__(message)
        self.quiet = quiet


def run(*args, check=True, timeout=3600, **kwargs):
    result = subprocess.run([str(a) for a in args], capture_output=True, text=True, timeout=timeout, **kwargs)
    if check and result.returncode:
        raise Stop('%s failed: %s' % (' '.join(map(str, args[:3])), result.stderr.strip()[-300:]))
    return result.stdout


# ---- what is on the server -------------------------------------------------------------------

def newest_mtime(path):
    """The newest change time of a folder and its top-level entries (a folder's own mtime misses nested writes)."""
    times = [path.lstat().st_mtime]
    try:
        times += [child.lstat().st_mtime for child in path.iterdir()]
    except OSError:
        pass
    return max(times)


def size_of(path):
    out = run('du', '-sb', path, check=False)
    return int(out.split()[0]) if out else 0


def containers():
    ids = run('docker', 'ps', '-aq').split()
    return json.loads(run('docker', 'inspect', *ids)) if ids else []


def docker_time(value):
    if not value or value.startswith('0001-'):
        return None
    return datetime.datetime.fromisoformat(value[:19]).replace(tzinfo=datetime.timezone.utc).timestamp()


def collect(apps):
    """Every candidate: kind, key (path or container name), group (release name), time (newest change or stop)."""
    found = []
    for root, kind in ((Path('/var/lib'), 'release'), (Path('/opt'), 'package')):
        for path in sorted(root.glob('jakh-*')):
            match = DATED.match(path.name)
            if match and path.is_dir() and not path.is_symlink() and path.name not in NEVER:
                found.append({'kind': kind, 'key': str(path), 'name': path.name, 'group': match['release'],
                              'order': match['date'] + match['suffix'], 'time': newest_mtime(path)})
    golden = RESET / 'golden'
    if golden.is_dir():
        for path in golden.iterdir():
            if path.is_dir() and not path.is_symlink():
                found.append({'kind': 'golden', 'key': str(path), 'name': path.name, 'time': newest_mtime(path)})
    if (RESET / 'pre-release').is_dir():
        path = RESET / 'pre-release'
        found.append({'kind': 'pre-release', 'key': str(path), 'name': 'reset-pre-release', 'time': newest_mtime(path)})
    for app in apps:
        name = app['Name'].lstrip('/')
        if re.match(r'^jakh-demo-.+-live$', name) and not app['State']['Running']:
            found.append({'kind': 'app', 'key': name, 'name': name, 'image': app['Image'],
                          'time': docker_time(app['State'].get('FinishedAt')) or docker_time(app['Created'])})
    return found


DOCS = re.compile(r'(\.md|\.patch|\.log|\.receipt\.json)$|/(source|handover|tests?)/')


def scan_names(candidates, apps):
    """{candidate key: [places naming it]}: files under SCAN, kept-folder files, container settings and mounts.

    Documentation and history name everything and keep nothing: Markdown, patches, logs, receipts and Git source
    copies (…/source/, handover/, tests/). Scripts and settings in ~/.jakh-releases still count (a timer may run one)."""
    names = sorted({c['name'] for c in candidates} | {c['key'] for c in candidates})
    homes = [str(p) for p in Path('/home').glob('*/.jakh-releases')]
    folders = [c['key'] for c in candidates if c['kind'] in ('release', 'golden', 'pre-release')]
    dirs = [d for d in SCAN + homes + folders if os.path.exists(d)]
    hits = {}
    with tempfile.NamedTemporaryFile('w', suffix='.patterns') as pattern:
        pattern.write('\n'.join(names) + '\n')
        pattern.flush()
        out = run('grep', '-rIHoFs', '--exclude-dir=.git', '--exclude-dir=node_modules', '-f', pattern.name, *dirs,
                  check=False, timeout=3600)
    for line in out.splitlines():
        where, _, text = line.rpartition(':')
        if DOCS.search(where):
            continue
        for c in candidates:
            if text in (c['name'], c['key']):
                hits.setdefault(c['key'], set()).add(where)
    for app in apps:
        name = app['Name'].lstrip('/')
        text = json.dumps({k: app.get(k) for k in ('Config', 'HostConfig', 'Mounts', 'Args', 'Path')})
        for c in candidates:
            if any(inside(m.get('Source', ''), c['key']) for m in app.get('Mounts') or []):
                hits.setdefault(c['key'], set()).add('mount:' + name)
            elif c['key'] != name and re.search(r'(?<![A-Za-z0-9-])%s(?![A-Za-z0-9])' % re.escape(c['name']), text):
                hits.setdefault(c['key'], set()).add('container:' + name)
    return {key: sorted(value) for key, value in hits.items()}


# ---- the rule ------------------------------------------------------------------------------

def inside(place, key):
    return place == key or place.startswith(key.rstrip('/') + '/')


def decide(candidates, live_app, pointer, names, now):
    """Returns {key: (verdict, reason)}; verdict 'go' or 'keep'. Pure: everything it needs is passed in."""
    out = {}

    def keep(c, why):
        out[c['key']] = ('keep', why)

    def days(c):
        return (now - c['time']) / DAY
    live = {kind: {c['group'] for c in candidates if c['kind'] == kind and c['group'] in live_app}
            for kind in ('release', 'package')}
    newest_package = {}
    for c in candidates:
        if c['kind'] == 'package':
            best = newest_package.get(c['group'])
            if best is None or (c['order'], c['time']) > (best['order'], best['time']):
                newest_package[c['group']] = c
    goldens = sorted((c for c in candidates if c['kind'] == 'golden'), key=lambda c: c['time'], reverse=True)
    newest_goldens = {c['key'] for c in goldens[:KEEP_GOLDEN]}
    stopped = sorted((c for c in candidates if c['kind'] == 'app'), key=lambda c: c['time'], reverse=True)
    for c in candidates:
        kind, age = c['kind'], days(c)
        if kind in live and not live[kind]:
            keep(c, 'no %s folder matches the live app %s, so none is judged' % (kind, live_app))
        elif kind == 'release' and c['group'] in live['release']:
            keep(c, 'the live release')
        elif kind == 'package' and newest_package[c['group']] is c and c['group'] in live['package']:
            keep(c, 'the live release package (its rollback step)')
        elif kind == 'package' and newest_package[c['group']] is not c:
            limit = AGE['superseded-package']
            if age < limit:
                keep(c, 'superseded by %s; goes after %d day' % (newest_package[c['group']]['name'], limit))
        elif kind == 'golden' and c['name'] == pointer:
            keep(c, 'golden.json names it (the nightly reset restores it)')
        elif kind == 'golden' and c['key'] in newest_goldens:
            keep(c, 'one of the newest %d golden copies' % KEEP_GOLDEN)
        elif kind == 'app' and stopped and stopped[0] is c:
            keep(c, 'the most recently stopped app (rollback)')
        if c['key'] in out:
            continue
        limit = AGE['superseded-package'] if kind == 'package' and newest_package[c['group']] is not c else AGE[kind]
        if age < limit:
            keep(c, 'changed %.1f days ago; goes after %d days' % (age, limit))
        else:
            out[c['key']] = ('go', '%s, %.0f days old' % (kind, age))
    # A place naming a candidate keeps it unless the place is inside a candidate that goes (or the candidate itself).
    changed = True
    while changed:
        changed = False
        going = [k for k, (v, _) in out.items() if v == 'go']
        for c in candidates:
            if out[c['key']][0] != 'go':
                continue
            live = [p for p in names.get(c['key'], [])
                    if not inside(p, c['key']) and not any(inside(p, g) for g in going)
                    and p.partition(':')[2] not in going]
            if live:
                mounts = [p[6:] for p in live if p.startswith('mount:')]
                out[c['key']] = ('keep', 'mounted by %s' % ', '.join(mounts) if mounts
                                 else 'named by %s' % ', '.join(live[:3]))
                changed = True
    return out


# ---- doing it ------------------------------------------------------------------------------

def archive(path, dest):
    """Streams path as .tgz to dest, reads it back and compares SHA-256. Returns (ok, detail)."""
    path = Path(path)
    tar = subprocess.Popen(['tar', '-C', path.parent, '-czf', '-', path.name], stdout=subprocess.PIPE)
    up = subprocess.Popen(['gcloud', 'storage', 'cp', '-', dest], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL,
                          stderr=subprocess.PIPE)
    sent = hashlib.sha256()
    for chunk in iter(lambda: tar.stdout.read(1 << 20), b''):
        sent.update(chunk)
        up.stdin.write(chunk)
    up.stdin.close()
    codes = (tar.wait(), up.wait())
    back = hashlib.sha256()
    cat = subprocess.Popen(['gcloud', 'storage', 'cat', dest], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    for chunk in iter(lambda: cat.stdout.read(1 << 20), b''):
        back.update(chunk)
    cat.wait()
    if codes == (0, 0) and cat.returncode == 0 and sent.hexdigest() == back.hexdigest():
        return True, sent.hexdigest()
    return False, 'archive check failed (tar %s, upload %s, read-back %s)' % (codes[0], codes[1], cat.returncode)


def alert(subject, text):
    try:
        cfg = json.loads(BACKUP_CONFIG.read_text())
        body = json.dumps({'sender': {'email': cfg.get('sender', 'notifications@jakh.net'), 'name': 'JAKH server retention'},
                           'to': [{'email': cfg['alert_to']}], 'subject': subject, 'textContent': text}).encode()
        request = urllib.request.Request('https://api.brevo.com/v3/smtp/email', data=body, method='POST', headers={
            'api-key': ALERT_KEY.read_text().strip(), 'content-type': 'application/json', 'accept': 'application/json'})
        urllib.request.urlopen(request, timeout=20).read()
    except Exception as error:  # noqa: BLE001 - the record and the journal still show the problem
        print('alert email failed: %s' % type(error).__name__, file=sys.stderr)


def free_bytes():
    return shutil.disk_usage('/').free


def gb(value):
    return '%.1f GB' % (value / 1024 ** 3)


def preflight(apps):
    if socket.gethostname() != HOST:
        raise Stop('this runs only on the JAKH server')
    if os.geteuid():
        raise Stop('it needs root')
    running = [a['Name'].lstrip('/') for a in apps
               if a['State']['Running'] and re.match(r'^jakh-demo-.+-live$', a['Name'].lstrip('/'))]
    if len(running) != 1:
        raise Stop('expected exactly one running demo app, found %s' % (running or 'none'))
    pointer = json.loads((RESET / 'golden.json').read_text())
    if (pointer.get('erp') or {}).get('app') != running[0]:
        raise Stop('golden.json names %s, the running demo app is %s' % ((pointer.get('erp') or {}).get('app'), running[0]))
    return running[0], pointer['stamp']


def plan(now=None):
    now = now or datetime.datetime.now(datetime.timezone.utc).timestamp()
    apps = containers()
    live_app, pointer = preflight(apps)
    candidates = collect(apps)
    names = scan_names(candidates, apps)
    verdicts = decide(candidates, live_app, pointer, names, now)
    for c in candidates:
        c['verdict'], c['reason'] = verdicts[c['key']]
        c['bytes'] = size_of(c['key']) if c['kind'] != 'app' else 0
    return {'live_app': live_app, 'golden': pointer, 'free_bytes': free_bytes(), 'candidates': candidates}


def show(result):
    for c in sorted(result['candidates'], key=lambda c: (c['verdict'], c['kind'], c['key'])):
        size = gb(c['bytes']) if c['bytes'] else '-'
        print('%-4s %-11s %-60s %8s  %s' % (c['verdict'].upper(), c['kind'], c['key'], size, c['reason']))
    going = sum(c['bytes'] for c in result['candidates'] if c['verdict'] == 'go')
    print('live app %s, golden %s; free %s, would free about %s' % (
        result['live_app'], result['golden'], gb(result['free_bytes']), gb(going)))


def record(data):
    runs = STATE / 'runs'
    runs.mkdir(parents=True, exist_ok=True, mode=0o700)
    path = runs / ('%s.json' % datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H%M%SZ'))
    path.write_text(json.dumps(data, indent=1, default=str) + '\n')
    for old in sorted(runs.glob('*.json'))[:-KEEP_RECORDS]:
        old.unlink()
    return path


def stage_run():
    hour = datetime.datetime.now(datetime.timezone.utc)
    minute = hour.hour * 60 + hour.minute
    if 1200 <= minute < 1365 or 120 <= minute < 240:
        raise Stop('not between 20:00-22:45 or 02:00-04:00 UTC (reset, releases, backups)')
    with (RESET / 'reset.lock').open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise Stop('the nightly reset or a release holds the reset lock; next week', quiet=True) from None
        result = plan()
        before = result['free_bytes']
        show(result)
        apps = {a['Name'].lstrip('/'): a for a in containers()}
        dest = '%s/retention-%s' % (BUCKET, hour.strftime('%Y%m%d'))
        failed = []
        for c in sorted(result['candidates'], key=lambda c: c['kind'] != 'app'):
            if c['verdict'] != 'go':
                continue
            if c['kind'] == 'app':
                app = apps.get(c['key']) or {}
                c['settings'] = {'image': app.get('Image'), 'cmd': (app.get('Config') or {}).get('Cmd'),
                                 'labels': (app.get('Config') or {}).get('Labels'), 'mounts': app.get('Mounts'),
                                 'networks': list(((app.get('NetworkSettings') or {}).get('Networks') or {}))}
                if run('docker', 'inspect', '-f', '{{.State.Running}}', c['key'], check=False).strip() != 'false':
                    c['done'] = 'kept: no longer stopped'
                    continue
                run('docker', 'rm', c['key'])
                c['done'] = 'removed (settings in this record)'
            else:
                ok, detail = archive(c['key'], '%s/%s-%s.tgz' % (dest, c['kind'], c['name']))
                if ok:
                    shutil.rmtree(c['key'])
                    c['done'] = 'archived (sha256 %s) and removed' % detail
                else:
                    c['done'] = 'kept: ' + detail
                    failed.append(c['key'])
            print('%s: %s' % (c['key'], c['done']))
        extras = {
            'build_cache': run('docker', 'builder', 'prune', '-af', '--filter', 'until=168h', check=False).strip()[-200:],
            # -a: every unused cache entry older than 7 days (5.2 GB on 9 December; the plain prune reached 0.4 GB).
            'dangling_images': run('docker', 'image', 'prune', '-f', check=False).strip()[-200:],
            'apt': run('apt-get', 'clean', check=False).strip(),
        }
        after = free_bytes()
        result.update(free_before=before, free_after=after, extras=extras, failed=failed)
        path = record(result)
        print('free %s -> %s; record %s' % (gb(before), gb(after), path))
        if failed or after < LOW_DISK:
            alert('JAKH server retention: %s' % ('archive failed' if failed else 'free space %s' % gb(after)),
                  'Free %s -> %s. Kept because an archive failed: %s. Record on the VM: %s' % (
                      gb(before), gb(after), ', '.join(failed) or 'none', path))
        print('JAKH_RETENTION_DONE ' + json.dumps({'free_before': before, 'free_after': after, 'failed': failed,
                                                    'removed': [c['key'] for c in result['candidates']
                                                                if str(c.get('done', '')).startswith(('archived', 'removed'))]}))


UNIT = """[Unit]
Description=JAKH server retention rule (deploy/cleanup/jakh_retention.py)
After=docker.service network-online.target

[Service]
Type=oneshot
ExecStart=/usr/bin/python3 -B {path} run
Nice=10
IOSchedulingClass=idle
"""
TIMER = """[Unit]
Description=Weekly JAKH server retention rule

[Timer]
OnCalendar=Sun *-*-* 05:30:00 UTC
Persistent=true

[Install]
WantedBy=timers.target
"""


def stage_install():
    plan()  # refuses on the wrong host, without root, or when the live demo is not as expected
    INSTALL_DIR.mkdir(mode=0o700, exist_ok=True)
    target = INSTALL_DIR / 'jakh_retention.py'
    shutil.copy2(Path(__file__).resolve(), target)
    (SYSTEMD / 'jakh-retention.service').write_text(UNIT.format(path=target))
    (SYSTEMD / 'jakh-retention.timer').write_text(TIMER)
    run('systemctl', 'daemon-reload')
    run('systemctl', 'enable', '--now', 'jakh-retention.timer')
    sha = hashlib.sha256(target.read_bytes()).hexdigest()
    print('JAKH_RETENTION_INSTALLED ' + json.dumps({'sha256': sha, 'next': run(
        'systemctl', 'show', 'jakh-retention.timer', '-p', 'NextElapseUSecRealtime', '--value').strip()}))


def stage_remove():
    run('systemctl', 'disable', '--now', 'jakh-retention.timer', check=False)
    for name in ('jakh-retention.service', 'jakh-retention.timer'):
        (SYSTEMD / name).unlink(missing_ok=True)
    run('systemctl', 'daemon-reload')
    print('JAKH_RETENTION_REMOVED (the run records in %s stay)' % STATE)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('stage', nargs='?', default='plan', choices=('plan', 'run', 'install', 'remove'))
    stage = parser.parse_args().stage
    try:
        if stage == 'plan':
            show(plan())
        elif stage == 'run':
            stage_run()
        elif stage == 'install':
            stage_install()
        else:
            stage_remove()
    except Stop as error:
        print('STOPPED before any change: %s' % error)
        if stage == 'run' and not error.quiet:
            alert('JAKH server retention refused', str(error))
        sys.exit(1)


if __name__ == '__main__':
    main()
