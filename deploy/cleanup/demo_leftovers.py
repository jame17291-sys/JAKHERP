#!/usr/bin/env python3
"""What earlier demo releases left on the server, and its removal once the owner approves the list.

deploy/release/demo_release.py deletes nothing: every attempt leaves its folder, its stopped
containers and, once the switch-over began, a database and a filestore. The weekly rule
(jakh_retention.py) knows only the older folder names. Run it from Cloud Shell:

  bash deploy/release/run_demo_release.sh leftovers      read-only: every item, GO or KEEP and why, and an approval code
  bash deploy/release/run_demo_release.sh clean CODE     removes exactly that list, nothing when it has changed

Always kept: everything that runs, the live release's folder, database and filestore; the whole
rollback copy of the release before it (stopped app, database, filestore, image, mounted
files); anything shipped or rehearsed after the live release, for the next one; anything this
tool does not recognise, which it lists. Golden copies belong to the nightly reset and the weekly rule.

`clean` needs what a release needs: no other JAKH job, not 00:00-03:00 Dubai, and a scheduled
backup of the new release, intact here and offsite, with a restore check since it went live.
"""
import argparse
import datetime as dt
import fcntl
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import sys

SPEC = importlib.util.spec_from_file_location(
    'demo_release', Path(__file__).resolve().parents[1] / 'release/demo_release.py')
release = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(release)
require = release.require

SOURCES = Path('/opt/jakh-demo-release')
OLD_ATTEMPTS = Path('/var/lib/jakh-erp-cutover')  # the 17 December launcher's attempts
LIVE_APP = re.compile(r'jakh-demo-(%s)-live' % release.RUN_NAME.pattern)
CONTAINER = re.compile(r'jakh-demo-release-(?:pg|upgrade|maintenance)-.+|jakh-demo-.+-(?:live|private)')
DATABASE = re.compile(r'jakh_(?:before|next)_[a-z0-9_]+')
FILESTORE = re.compile(r'jakh_release_[a-z0-9_]+_(?:before|next)')
IMAGE_TAG = re.compile(r'jakh-(?:customer|demo)[a-z0-9-]*:.+')
VERSION_LABEL = 'org.opencontainers.image.version'  # customer_image.py writes the release name there
ERP_RELEASE = re.compile(r'customer-\d{8}-c\d+')
DATABASES = """SELECT d.oid, d.datname, pg_database_size(d.oid),
    (SELECT count(*) FROM pg_stat_activity a WHERE a.datid = d.oid AND a.backend_type = 'client backend')
    + (SELECT count(*) FROM pg_prepared_xacts x WHERE x.database = d.datname)
    FROM pg_database d WHERE NOT d.datistemplate AND d.datname <> 'postgres' ORDER BY 2;"""
ORDER = ('container', 'database', 'filestore', 'folder', 'image')


# ---- the rule (tested without a server) -----------------------------------------------------

def inside(place, folder):
    return place == folder or place.startswith(folder.rstrip('/') + '/')


def decide(found, live):
    """[(item, 'GO' or 'KEEP', reason)]. `live` names what the live release and its rollback copy
    use: containers (IDs), images (IDs), database names, filestores (paths), folders, mounts (paths
    mounted by a container that stays) and since (when the live release was committed)."""
    result = []
    for item in found:
        kind, key, name = item['kind'], item['key'], item['name']
        newer = item.get('time') is not None and item['time'] > live['since']
        if kind == 'container':
            if item['running']:
                verdict = 'KEEP', 'running'
            elif key in live['containers']:
                verdict = 'KEEP', 'the rollback copy'
            elif not CONTAINER.fullmatch(name):
                verdict = 'KEEP', 'not made by a demo release'
            elif newer:
                verdict = 'KEEP', 'made after the live release'
            else:
                verdict = 'GO', 'stopped, an earlier release or attempt'
        elif kind == 'database':
            if name in live['databases']:
                verdict = 'KEEP', 'live, or the rollback copy'
            elif not DATABASE.fullmatch(name):
                verdict = 'KEEP', 'not made by a demo release'
            elif item['sessions']:
                verdict = 'KEEP', 'in use'
            else:
                verdict = 'GO', 'an earlier release or attempt'
        elif kind == 'filestore':
            if key in live['filestores']:
                verdict = 'KEEP', 'live, or the rollback copy'
            elif not FILESTORE.fullmatch(name):
                verdict = 'KEEP', 'not made by a demo release'
            else:
                verdict = 'GO', 'an earlier release or attempt'
        elif kind == 'folder':
            users = [place for place in live['mounts'] if inside(place, key)]
            if key in live['folders']:
                verdict = 'KEEP', 'the live release'
            elif users:
                verdict = 'KEEP', 'used by the live app or the rollback copy'
            elif newer:
                verdict = 'KEEP', 'made after the live release, for the next one'
            else:
                verdict = 'GO', item['why']
        else:
            if key in live['images']:
                verdict = 'KEEP', 'used by a container that stays'
            elif not item['erp'] or not all(map(IMAGE_TAG.fullmatch, item['tags'])):
                verdict = 'KEEP', 'not a demo ERP image'
            elif newer:
                verdict = 'KEEP', 'built after the live release'
            else:
                verdict = 'GO', 'an earlier release or attempt'
        result.append((item, *verdict))
    # An image goes only when every container that uses it goes too.
    going = {item['key'] for item, verdict, _why in result if verdict == 'GO' and item['kind'] == 'container'}
    return [(item, 'KEEP', 'used by a container that stays') if item['kind'] == 'image' and verdict == 'GO'
            and not set(item['used_by']) <= going else (item, verdict, why) for item, verdict, why in result]


def code_of(decisions):
    """The approval code: it stands for exactly these items by identity, not only by name."""
    going = sorted([item['kind'], item['key'], item['name']] for item, verdict, _why in decisions if verdict == 'GO')
    return hashlib.sha256(json.dumps(going).encode()).hexdigest()[:12]


# ---- what is on the server ------------------------------------------------------------------

def moment(value):
    return dt.datetime.fromisoformat(value[:19]).replace(tzinfo=dt.timezone.utc).timestamp()


def size_of(path):
    return int(release.run('du', '-sb', path, timeout=300).split()[0])


def is_app(name):
    """An ERP app of a demo release, not the PostgreSQL copy or maintenance page of an attempt."""
    return CONTAINER.fullmatch(name) is not None and not name.startswith('jakh-demo-release-')


def folders_of(root):
    return [path for path in sorted(root.iterdir()) if path.is_dir() and not path.is_symlink()] if root.is_dir() else []


def look(ctx):
    """Everything the rule judges, and what the live release and its rollback copy use."""
    database, store = ctx['database'], Path(ctx['volume']['Source']) / 'filestore'
    match = LIVE_APP.fullmatch(ctx['live']['Name'].lstrip('/'))
    require(match, 'The live demo was not released by demo_release.py: nothing is judged')
    run = match[1]
    work = release.ROOT / run
    done = release.read_json(work / 'committed')
    require(done['erp']['app'] == ctx['pointer']['erp']['app'], 'The live release and the golden copy disagree')
    kept_app = release.inspect('container', done['kept_app'])
    kept_store = Path(done['kept_filestore'])
    db, administrator = ctx['rc']['db_container'], ctx['administrator']
    require(not kept_app['State']['Running'] and release.session_oid(db, administrator, done['kept_database'])
            and kept_store.is_dir() and kept_store.parent == store, 'The rollback copy is not complete: nothing is judged')

    ids = release.dc('ps', '-aq', '--no-trunc').split()
    containers = json.loads(release.dc('container', 'inspect', *ids))
    staying = [c for c in containers if c['State']['Running'] or c['Id'] == kept_app['Id']]
    live = {'containers': {c['Id'] for c in staying}, 'images': {c['Image'] for c in staying},
            'databases': {database, done['kept_database']}, 'filestores': {str(store / database), str(kept_store)},
            'folders': {str(work), str(SOURCES / done['commit'])},
            'mounts': {m['Source'] for c in containers if not CONTAINER.fullmatch(c['Name'].lstrip('/')) or c in staying
                       for m in c.get('Mounts') or [] if m.get('Source')},
            'since': (work / 'committed').stat().st_mtime}

    found = [{'kind': 'container', 'key': c['Id'], 'name': c['Name'].lstrip('/'), 'running': c['State']['Running'],
              'time': moment(c['Created']), 'bytes': 0} for c in containers]
    rows = release.SQL(db, administrator, 'postgres', DATABASES)
    for oid, name, size, sessions in (row.split('|') for row in rows.splitlines()):
        found.append({'kind': 'database', 'key': oid, 'name': name, 'bytes': int(size), 'sessions': int(sessions)})
    for path in folders_of(store):
        found.append({'kind': 'filestore', 'key': str(path), 'name': path.name, 'bytes': size_of(path)})
    for root, why in ((release.ROOT, 'an earlier release or attempt'), (OLD_ATTEMPTS, 'an attempt of 17-18 December'),
                      (SOURCES, 'the source of an earlier release')):
        for path in folders_of(root):
            if path != work:
                found.append({'kind': 'folder', 'key': str(path), 'name': path.name, 'why': why, 'bytes': size_of(path),
                              'time': path.stat().st_mtime})
    # The rehearsed copy was copied into the golden copies, which observe() has just checked.
    rehearsed = work / 'rehearsal'
    if rehearsed.is_dir() and (release.STATE / 'golden' / done['golden']).is_dir():
        found.append({'kind': 'folder', 'key': str(rehearsed), 'name': run + '/rehearsal', 'bytes': size_of(rehearsed),
                      'why': 'the live release rehearsed; its result is a golden copy'})
    images = sorted(set(release.dc('image', 'ls', '-q', '--no-trunc').split()))
    for image in json.loads(release.dc('image', 'inspect', *images)):
        tags = image.get('RepoTags') or []
        users = [c for c in containers if c['Image'] == image['Id']]
        built = ERP_RELEASE.fullmatch((image['Config'].get('Labels') or {}).get(VERSION_LABEL) or '')
        found.append({'kind': 'image', 'key': image['Id'], 'name': ', '.join(tags) or image['Id'][7:19], 'tags': tags,
                      'bytes': image['Size'], 'time': moment(image['Created']), 'used_by': [c['Id'] for c in users],
                      'erp': bool(built) or any(is_app(c['Name'].lstrip('/')) for c in users)})
    return found, live


# ---- removal ---------------------------------------------------------------------------------

def remove(item, ctx):
    kind, key, name = item['kind'], item['key'], item['name']
    if kind == 'container':
        require(not release.inspect('container', key)['State']['Running'], name + ' is running')
        release.dc('rm', key, timeout=120)
    elif kind == 'database':
        db, administrator = ctx['rc']['db_container'], ctx['administrator']
        require(DATABASE.fullmatch(name) and name != ctx['database'], 'Not a leftover database: ' + name)
        require(release.session_oid(db, administrator, name) == key, name + ' is another database now')
        release.idle_sessions(db, administrator, (name,))
        release.SQL(db, administrator, 'postgres', 'DROP DATABASE %s;' % name, timeout=300)
    elif kind in ('filestore', 'folder'):
        path = Path(key)
        roots = (Path(ctx['volume']['Source']) / 'filestore', release.ROOT, OLD_ATTEMPTS, SOURCES)
        require(path.resolve() == path and any(path != root and path.is_relative_to(root) for root in roots),
                'Not a leftover folder: ' + key)
        shutil.rmtree(path)
    else:
        for reference in item['tags'] or [key]:
            release.dc('image', 'rm', reference, timeout=300)  # never forced: Docker refuses an image in use


def size(value):
    return '%.1f GB' % (value / 1024 ** 3) if value >= 1024 ** 3 else '%d MB' % (value / 1024 ** 2)


def show(decisions, ctx):
    for item, verdict, why in sorted(decisions, key=lambda row: (row[1], ORDER.index(row[0]['kind']), row[0]['name'])):
        release.log('%-4s %-9s %-62s %8s  %s' % (
            verdict, item['kind'], item['name'], size(item['bytes']) if item['bytes'] else '-', why))
    going = [item for item, verdict, _why in decisions if verdict == 'GO']
    release.log('Live %s; %s free. %d to remove: about %s without the images, whose layers are partly shared.' % (
        ctx['live']['Name'].lstrip('/'), size(ctx['space']), len(going),
        size(sum(item['bytes'] for item in going if item['kind'] != 'image'))))


def main(argv=None):
    parser = argparse.ArgumentParser(description='Leftovers of earlier demo releases')
    parser.add_argument('command', choices=('leftovers', 'clean'))
    parser.add_argument('code', nargs='?')
    args = parser.parse_args(argv)
    try:
        require((release.STATE / 'reset.lock').is_file(), 'Run this on the demo server')
        with (release.STATE / 'reset.lock').open('rb') as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise release.Hold('the nightly reset or a release is running') from None
            require(not release.quiet(release.now()), 'Not between 00:00 and 03:00 Dubai time')
            ctx = release.observe()
            found, live = look(ctx)
            decisions = decide(found, live)
            show(decisions, ctx)
            going = sorted((item for item, verdict, _why in decisions if verdict == 'GO'),
                           key=lambda item: ORDER.index(item['kind']))
            code = code_of(decisions)
            if not going:
                release.log('NOTHING TO REMOVE')
                return
            if args.command == 'leftovers':
                release.log('Nothing was changed. To remove the GO lines: clean ' + code)
                return
            require(args.code == code, 'The list is not the one you approved: read it again (its code is %s)' % code)
            backup = release.backup_today(ctx)
            require(dt.datetime.strptime(backup.name, '%Y-%m-%dT%H%M%SZ').replace(tzinfo=dt.timezone.utc).timestamp()
                    > live['since'], 'No scheduled backup of the live release yet: try again tomorrow after 7 AM Dubai')
            os.umask(0o077)
            for item in going:
                remove(item, ctx)
                release.log('REMOVED %s %s' % (item['kind'], item['name']))
            after = release.observe()
            release.log('CLEANED ' + json.dumps({'live': after['live']['Name'].lstrip('/'), 'removed': len(going),
                        'free_before': size(ctx['space']), 'free_after': size(after['space'])}, sort_keys=True))
    except release.Hold as error:
        release.log('HOLD ' + str(error))
        raise SystemExit(1)


if __name__ == '__main__':
    sys.exit(main())
