#!/usr/bin/env python3
"""Read-only inventory of the VM's Docker objects, for a reviewed clean-up.

Run on the VM as root (Cloud Shell: pipe this file to `sudo python3 - --brief`
for a one-screen summary, or without --brief for every object). It changes
nothing. For every container, volume and image it prints what uses it
and whether it is protected: the live ERP, its database and data volume, the
website and gateway, and the stopped release containers kept for rollback,
together with everything those use. For PostgreSQL containers that are not
protected and still running, it lists database names and sizes only (no
contents, settings or passwords).
"""
import json
import re
import shutil
import subprocess
import sys

# Live services and rollback points (deploy/CURRENT-RELEASE.md). Never removed.
PROTECTED_CONTAINERS = {
    'jakh-maintenance-r4-live', 'jakh-maintenance-r3-live', 'jakh-maintenance-r2-live', 'jakh-maintenance-r1-live',
    'jakh-access-presets-r1-a4-working-db', 'jakh-public-website-1', 'jakh-public-gateway-1',
}
PROTECTED_VOLUMES = {'jakh-access-presets-r1-a4-working-data'}


def docker(*args, check=True):
    result = subprocess.run(['docker', *args], capture_output=True, text=True, timeout=600)
    if check and result.returncode != 0:
        raise SystemExit('docker %s failed: %s' % (args[0], result.stderr.strip()[-300:]))
    return result.stdout


def inspect(kind, names):
    return json.loads(docker(kind, 'inspect', *names)) if names else []


def size_of(path):
    result = subprocess.run(['du', '-sk', path], capture_output=True, text=True)
    return int(result.stdout.split()[0]) * 1024 if result.returncode == 0 and result.stdout else 0


def mb(value):
    return round(value / 1e6, 1)


def databases(name, env):
    user = env.get('POSTGRES_USER', 'postgres')
    query = ("select datname, pg_database_size(datname) from pg_database "
             "where not datistemplate and datname <> 'postgres' order by 1")
    result = subprocess.run(['docker', 'exec', name, 'psql', '-U', user, '-d', 'postgres', '-Atc', query],
                            capture_output=True, text=True, timeout=120)
    if result.returncode != 0:
        return 'not readable'
    return {line.split('|')[0]: mb(int(line.split('|')[1])) for line in result.stdout.splitlines() if '|' in line}


def group(name):
    """Stack name: the Compose-style prefix without the service and index."""
    return re.sub(r'([-_](app|db|web|website|gateway|worker|canary|setup|client|backend|landing)([-_]?\d+)?)+$', '', name)


def brief(rows, volume_rows, image_rows):
    print('PROTECTED', ' '.join(sorted(r['name'] for r in rows if r['protected'])))
    for row in rows:
        if row['running'] and not row['protected']:
            print('RUNNING_UNPROTECTED', row['name'], json.dumps(row.get('databases_mb')), 'volumes', row['volumes'])
    stopped = {}
    for row in rows:
        if not row['running'] and not row['protected']:
            stopped.setdefault(group(row['name']), []).append(row['created'])
    print('STOPPED_UNPROTECTED %d containers in %d stacks' % (sum(map(len, stopped.values())), len(stopped)))
    for name, created in sorted(stopped.items()):
        print('  %-70s %3d  created %s..%s' % (name[:70], len(created), min(created), max(created)))
    loose = [v for v in volume_rows if not v['protected']]
    print('VOLUMES_UNPROTECTED %d, %.2f GB (protected %.2f GB)' % (
        len(loose), sum(v['mb'] for v in loose) / 1e3, sum(v['mb'] for v in volume_rows if v['protected']) / 1e3))
    for volume in sorted(loose, key=lambda v: -v['mb'])[:15]:
        print('  %8.1f MB  %-60s used by %s' % (volume['mb'], volume['name'][:60], ', '.join(volume['used_by'])[:90] or '-'))
    print('IMAGES protected %d, unprotected %d (%d not used by any container)' % (
        sum(i['protected'] for i in image_rows), sum(not i['protected'] for i in image_rows),
        sum(not i['used_by'] for i in image_rows)))


def main():
    short = '--brief' in sys.argv[1:]
    containers = inspect('container', docker('ps', '-aq').split())
    volumes = inspect('volume', docker('volume', 'ls', '-q').split())
    images = inspect('image', docker('images', '-aq', '--no-trunc').split())
    tags = {image['Id']: image.get('RepoTags') or [] for image in images}

    protected_images, protected_volumes = set(), set(PROTECTED_VOLUMES)
    used_by_volume, used_by_image = {}, {}
    rows = []
    for container in containers:
        name = container['Name'].lstrip('/')
        mounts = [m.get('Name') for m in container.get('Mounts') or [] if m.get('Type') == 'volume']
        protected = name in PROTECTED_CONTAINERS
        if protected:
            protected_images.add(container['Image'])
            protected_volumes.update(mounts)
        for volume in mounts:
            used_by_volume.setdefault(volume, []).append(name)
        used_by_image.setdefault(container['Image'], []).append(name)
        labels = container['Config'].get('Labels') or {}
        env = dict(item.split('=', 1) for item in container['Config'].get('Env') or [] if '=' in item)
        row = {'name': name, 'protected': protected, 'running': container['State']['Running'],
               'status': container['State']['Status'], 'finished': container['State'].get('FinishedAt', '')[:10],
               'created': container['Created'][:10], 'image': (tags.get(container['Image']) or [container['Image'][:19]])[0],
               'compose_project': labels.get('com.docker.compose.project'), 'volumes': mounts}
        if not protected and container['State']['Running'] and ('PG_VERSION' in env or 'POSTGRES_USER' in env):
            row['databases_mb'] = databases(name, env)
        rows.append(row)

    volume_rows = [{'name': volume['Name'], 'mb': mb(size_of(volume['Mountpoint'])),
                    'protected': volume['Name'] in protected_volumes, 'used_by': used_by_volume.get(volume['Name'], []),
                    'anonymous': len(volume['Name']) == 64} for volume in sorted(volumes, key=lambda v: v['Name'])]
    image_rows = [{'id': image['Id'][7:19], 'tags': image.get('RepoTags') or [], 'mb': mb(image['Size']),
                   'created': image['Created'][:10], 'protected': image['Id'] in protected_images,
                   'used_by': used_by_image.get(image['Id'], [])} for image in sorted(images, key=lambda i: i['Created'], reverse=True)]
    total = sum(v['mb'] for v in volume_rows) * 1e6
    removable = sum(v['mb'] for v in volume_rows if not v['protected']) * 1e6
    image_total = sum(i['mb'] for i in image_rows) * 1e6
    print('DISK', json.dumps({k: round(v / 1e9, 1) for k, v in shutil.disk_usage('/')._asdict().items()}))
    if short:
        brief(rows, volume_rows, image_rows)
        return
    print('\n# CONTAINERS (protected first)')
    for row in sorted(rows, key=lambda r: (not r['protected'], not r['running'], r['compose_project'] or '', r['name'])):
        print('CONTAINER', json.dumps(row, separators=(',', ':')))
    print('\n# VOLUMES')
    for row in volume_rows:
        print('VOLUME', json.dumps(row, separators=(',', ':')))
    print('\n# IMAGES')
    for row in image_rows:
        print('IMAGE', json.dumps(row, separators=(',', ':')))

    print('\n# SUMMARY')
    print('SUMMARY', json.dumps({
        'containers': len(rows), 'containers_protected': sum(r['protected'] for r in rows),
        'running_unprotected': [r['name'] for r in rows if r['running'] and not r['protected']],
        'volumes_gb': round(total / 1e9, 2), 'volumes_unprotected_gb': round(removable / 1e9, 2),
        'images_listed_gb_before_layer_sharing': round(image_total / 1e9, 2)}, indent=1))


if __name__ == '__main__':
    main()
