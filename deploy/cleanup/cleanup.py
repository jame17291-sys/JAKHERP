#!/usr/bin/env python3
"""Reviewed clean-up of the VM's historical Docker objects (16-20 October test stacks).

Run on the VM as root from a copy of this file (`sudo python3 jakh_cleanup.py <stage>`):

  plan     read-only: what would go (every container, volume and image that is
           not protected) and the plan's SHA-256 for the owner to approve
  archive  stops the unprotected containers that still run, then streams each
           planned volume as a .tar.gz into the private backup bucket (kept 35
           days by its lifecycle rule) and checks every upload's size
  remove   --plan SHA256: only when the plan is unchanged and every planned
           volume is archived: removes the containers, then the volumes, then
           the images no protected container uses, and the build cache

Protected, never touched: the live ERP, its database and data volume, the website,
the gateway, the stopped release containers kept for rollback, and every volume
and image those use. Networks are left alone. Nothing secret is printed.
"""
import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

# Live services and rollback points (deploy/CURRENT-RELEASE.md); same list as inventory.py.
PROTECTED_CONTAINERS = {
    'jakh-maintenance-r4-live', 'jakh-maintenance-r3-live', 'jakh-maintenance-r2-live', 'jakh-maintenance-r1-live',
    'jakh-access-presets-r1-a4-working-db', 'jakh-public-website-1', 'jakh-public-gateway-1',
}
PROTECTED_VOLUMES = {'jakh-access-presets-r1-a4-working-data'}
BUCKET = 'gs://jakh-erp-backups-312916931539'
ARCHIVE_PREFIX = BUCKET + '/historical-20261022/'
STATE = Path(os.path.expanduser('~' + os.environ.get('SUDO_USER', ''))) / '.jakh-releases' / 'cleanup-20261022'


class Stop(RuntimeError):
    pass


def require(condition, message):
    if not condition:
        raise Stop(message)


def run(*args, check=True, **kwargs):
    result = subprocess.run([str(arg) for arg in args], capture_output=True, text=True, timeout=3600, **kwargs)
    if check and result.returncode != 0:
        raise Stop('%s failed: %s' % (' '.join(map(str, args[:3])), result.stderr.strip()[-300:]))
    return result.stdout


def inspect(kind, names):
    return json.loads(run('docker', kind, 'inspect', *names)) if names else []


def collect():
    return (inspect('container', run('docker', 'ps', '-aq').split()),
            inspect('volume', run('docker', 'volume', 'ls', '-q').split()),
            inspect('image', run('docker', 'images', '-aq', '--no-trunc').split()))


def classify(containers, volumes, images):
    """The plan: everything not protected. Pure, so it can be reviewed and tested."""
    keep_images, keep_volumes = set(), set(PROTECTED_VOLUMES)
    for container in containers:
        if container['Name'].lstrip('/') in PROTECTED_CONTAINERS:
            keep_images.add(container['Image'])
            keep_volumes.update(m.get('Name') for m in container.get('Mounts') or [] if m.get('Type') == 'volume')
    present = {container['Name'].lstrip('/') for container in containers}
    missing = sorted(PROTECTED_CONTAINERS - present - {'jakh-maintenance-r1-live', 'jakh-maintenance-r2-live'})
    require(not missing, 'Protected containers missing, refusing to plan: %s' % ', '.join(missing))
    plan = {
        'containers': sorted(c['Name'].lstrip('/') for c in containers if c['Name'].lstrip('/') not in PROTECTED_CONTAINERS),
        'volumes': sorted(v['Name'] for v in volumes if v['Name'] not in keep_volumes),
        'images': sorted(i['Id'] for i in images if i['Id'] not in keep_images),
    }
    plan['sha256'] = hashlib.sha256(json.dumps(plan, sort_keys=True).encode()).hexdigest()
    return plan, {v['Name']: v['Mountpoint'] for v in volumes}


def disk():
    usage = shutil.disk_usage('/')
    return {'free_gb': round(usage.free / 1e9, 1), 'used_percent': round(usage.used * 100 / usage.total)}


def save(name, data):
    STATE.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = STATE / (name + '.json')
    path.write_text(json.dumps({'at': datetime.datetime.now(datetime.timezone.utc).isoformat(), **data}, indent=1) + '\n')
    os.chmod(path, 0o600)


def load(name):
    path = STATE / (name + '.json')
    require(path.is_file(), 'Stage "%s" has not completed yet' % name)
    return json.loads(path.read_text())


def stage_plan(_args):
    containers, volumes, images = collect()
    plan, _mounts = classify(containers, volumes, images)
    running = [c['Name'].lstrip('/') for c in containers if c['State']['Running'] and c['Name'].lstrip('/') in plan['containers']]
    save('plan', plan)
    print(json.dumps({'remove_containers': len(plan['containers']), 'of_which_running': running,
                      'remove_volumes': len(plan['volumes']), 'remove_images': len(plan['images']),
                      'keep_containers': sorted(PROTECTED_CONTAINERS), 'disk': disk(), 'plan_sha256': plan['sha256']}, indent=1))


def stream_volume(name, mountpoint):
    """tar.gz of the volume straight into the bucket; returns (bytes, sha256)."""
    target = ARCHIVE_PREFIX + name + '.tar.gz'
    tar = subprocess.Popen(['tar', '-C', mountpoint, '-czf', '-', '.'], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    upload = subprocess.Popen(['gcloud', 'storage', 'cp', '-', target], stdin=subprocess.PIPE,
                              stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    digest, size = hashlib.sha256(), 0
    try:
        while chunk := tar.stdout.read(1 << 20):
            digest.update(chunk)
            size += len(chunk)
            upload.stdin.write(chunk)
        upload.stdin.close()
    except BrokenPipeError:
        tar.kill()  # the upload stopped; do not leave tar blocked on a full pipe
    tar_error, upload_error = tar.wait(), upload.wait()
    require(tar_error == 0 and upload_error == 0 and size > 0,
            'Archiving %s failed (tar %s, upload %s): %s' % (name, tar_error, upload_error,
                                                            (upload.stderr.read() or b'').decode()[-200:]))
    listed = run('gcloud', 'storage', 'ls', '-l', target)
    require(listed.split() and int(listed.split()[0]) == size, 'Uploaded size of %s does not match' % name)
    return size, digest.hexdigest()


def stage_archive(_args):
    reviewed = load('plan')
    containers, volumes, images = collect()
    plan, mounts = classify(containers, volumes, images)
    require(plan['sha256'] == reviewed['sha256'], 'The plan changed since it was reviewed; run plan again')
    for container in containers:
        name = container['Name'].lstrip('/')
        if name in plan['containers'] and container['State']['Running']:
            run('docker', 'stop', '--time', '30', name)
    done = load('archive')['volumes'] if (STATE / 'archive.json').is_file() else {}
    for name in plan['volumes']:
        if name not in done:
            size, digest = stream_volume(name, mounts[name])
            done[name] = {'bytes': size, 'sha256': digest}
            save('archive', {'plan_sha256': plan['sha256'], 'volumes': done})
            print('ARCHIVED', name, size, flush=True)
    save('archive', {'plan_sha256': plan['sha256'], 'volumes': done, 'complete': True})
    print(json.dumps({'archived_volumes': len(done), 'archived_gb': round(sum(v['bytes'] for v in done.values()) / 1e9, 2),
                      'bucket_folder': ARCHIVE_PREFIX}, indent=1))


def stage_remove(args):
    reviewed, archive = load('plan'), load('archive')
    require(args.plan == reviewed['sha256'], 'Pass the reviewed plan SHA-256 with --plan')
    containers, volumes, images = collect()
    plan, _mounts = classify(containers, volumes, images)
    require(plan['sha256'] == reviewed['sha256'], 'The plan changed since it was reviewed; run plan again')
    require(archive.get('complete') and archive['plan_sha256'] == plan['sha256']
            and set(archive['volumes']) == set(plan['volumes']), 'Not every planned volume is archived')
    before = disk()
    for name in plan['containers']:
        run('docker', 'rm', '-f', name)
    for name in plan['volumes']:
        run('docker', 'volume', 'rm', name)
    left = list(plan['images'])
    for _round in range(5):  # children before parents; layers shared with kept images stay
        for image in left:
            run('docker', 'image', 'rm', '-f', image, check=False)
        left = [image for image in left if run('docker', 'image', 'inspect', image, check=False).strip() not in ('', '[]')]
        if not left:
            break
    run('docker', 'builder', 'prune', '-af')
    result = {'removed_containers': len(plan['containers']), 'removed_volumes': len(plan['volumes']),
              'images_still_present': len(left), 'disk_before': before, 'disk_after': disk()}
    save('remove', result)
    print(json.dumps(result, indent=1))


STAGES = {'plan': stage_plan, 'archive': stage_archive, 'remove': stage_remove}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('stage', choices=sorted(STAGES))
    parser.add_argument('--plan', help='remove: the reviewed plan SHA-256')
    args = parser.parse_args()
    if os.geteuid() != 0 or not os.environ.get('SUDO_USER'):
        sys.exit('Run with sudo from the operator account')
    try:
        STAGES[args.stage](args)
    except Stop as error:
        print('STOPPED: ' + str(error), file=sys.stderr)
        sys.exit(2)


if __name__ == '__main__':
    main()
