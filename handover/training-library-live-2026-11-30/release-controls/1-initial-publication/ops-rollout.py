"""Publish the Training Library link using an isolated OPS image and backup."""
import fcntl
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import socket
import sys
from urllib.request import Request, urlopen

PACKAGE = Path(__file__).resolve().parent
WORK = Path('/var/lib/jakh-ops-training-20261130')
LINK = b'https://demo.jakh.net/jakh/help/training'
ROLLBACK = 'jakh-crm-before-arabic-training-20261130'
controller = importlib.util.spec_from_file_location('crm_release', '/opt/jakh-crm/crm_release.py')
crm = importlib.util.module_from_spec(controller)
controller.loader.exec_module(crm)
crm.KEEP_LOCAL = 10**9


def digest(data):
    return hashlib.sha256(data).hexdigest()


def source(image, host_path):
    box = crm.out('docker', 'create', '--network', 'none', image).strip()
    try:
        crm.run('docker', 'cp', box + ':/app/public/app.js', host_path)
    finally:
        crm.run('docker', 'rm', box)


def preflight():
    current = crm.inspect(crm.CONTAINER)
    assert current and current['State']['Running']
    networks = current['NetworkSettings']['Networks']
    assert set(networks) == {crm.NETWORK, crm.PDF_NETWORK}
    assert networks[crm.NETWORK]['IPAddress'] == crm.CRM_IP
    assert crm.ALIAS in networks[crm.NETWORK]['Aliases']
    assert current['HostConfig']['ReadonlyRootfs']
    assert current['HostConfig']['RestartPolicy']['Name'] == 'unless-stopped'
    assert {m['Destination'] for m in current['Mounts']} == {'/data','/run/control/pdf-token'}
    assert any(m.get('Name') == crm.VOLUME and m['Destination'] == '/data' for m in current['Mounts'])
    assert crm.healthy(attempts=2)
    return current


def prepare():
    current = preflight()
    assert current['Image'].startswith('sha256:67e23293d0d1')
    app = WORK/'app.js'
    source(current['Image'], app)
    original = app.read_bytes()
    live = crm.run('docker', 'exec', crm.CONTAINER, 'cat','/app/public/app.js').stdout
    assert original == live
    crm.run('python3', '-B', PACKAGE/'ops-link.py', app)
    result = app.read_bytes()
    assert result.count(LINK) == 1
    tag = 'jakh-crm:' + digest(current['Image'].encode() + result)[:12]
    pin = 'jakh-crm:training-parent-20261130'
    crm.run('docker', 'image', 'tag', current['Image'], pin)
    (WORK/'Dockerfile').write_text(
        f'FROM {pin}\nCOPY --chown=0:0 --chmod=0644 app.js /app/public/app.js\n'
    )
    (WORK/'.dockerignore').write_text('*\n!Dockerfile\n!app.js\n')
    crm.run('docker', 'build', '--pull=false', '--network=none', '-t', tag, WORK)
    image = crm.inspect(tag, 'image')
    old = crm.inspect(current['Image'], 'image')
    for key in ('User','Env','Entrypoint','Cmd','WorkingDir','ExposedPorts','Healthcheck'):
        assert image['Config'].get(key) == old['Config'].get(key), key
    crm.run('docker','run','--rm','-i','--network','none','--entrypoint','node',
            image['Id'],'--input-type=module','--check',input=result)
    readback = WORK/'app-readback.js'
    source(image['Id'], readback)
    assert readback.read_bytes() == result
    backup = crm.backup()
    assert backup['integrity'] == 'ok'
    spec = importlib.util.spec_from_file_location('inspect_ups', PACKAGE/'inspect_crm_update.py')
    inspector = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(inspector)
    stamp = backup['destination'].rstrip('/').rsplit('/', 1)[-1]
    backup_directory = crm.LOCAL_BACKUPS / stamp
    assert backup_directory.is_dir()
    proof = inspector.main(tag, backup_directory=backup_directory)
    assert proof['image'] == image['Id'] and proof['candidate_health']
    assert proof['source_backup_unchanged'] and proof['live_health_after'] and not proof['changed_environment_keys']
    plan = {'image':image['Id'],'parent':current['Image'],'js':digest(result),'backup':backup['destination']}
    (WORK/'prepared.json').write_text(json.dumps(plan))
    print('OPS_TRAINING_REHEARSAL',json.dumps(plan),flush=True)


def gateway_get(path):
    ports = crm.inspect(crm.GATEWAY)['NetworkSettings']['Ports'].get('8080/tcp') or []
    assert ports, 'Missing OPS gateway listener'
    port = int(ports[0]['HostPort'])
    request = Request(f'http://127.0.0.1:{port}{path}', headers={'Host':'ops.jakh.net'})
    with urlopen(request, timeout=10) as response:
        assert response.status == 200, path
        return response.read()


def check_web():
    page = gateway_get('/')
    assert b'<title>JAKH CRM</title>' in page
    match = re.search(rb'<script type="module" src="(/app[.]js(?:[?]v=[a-zA-Z0-9_-]{10})?)"', page)
    assert match, 'Missing app script on the OPS sign-in page'
    path = match[1].decode()
    served = gateway_get(path)
    # The OPS server versions relative imports when it loads static files.
    # Check the gateway response against the response from the exact candidate.
    script = """fetch('http://127.0.0.1:8090' + process.argv[1]).then(async response => {
      if (!response.ok) process.exit(1);
      process.stdout.write(Buffer.from(await response.arrayBuffer()));
    }).catch(() => process.exit(1));"""
    direct = crm.run('docker','exec',crm.CONTAINER,'node','-e',script,path).stdout
    assert LINK in served and served == direct
    return path


def promote():
    current = preflight()
    plan = json.loads((WORK/'prepared.json').read_text())
    assert current['Image'] == plan['parent'] and crm.inspect(plan['image'], 'image')
    assert not crm.inspect(ROLLBACK)
    assert b'<title>JAKH CRM</title>' in gateway_get('/') and LINK not in gateway_get('/app.js')
    value = (Path('/var/lib/jakh-arabic-training-20261130')/'deployment-result.json').read_text()
    assert json.loads(value)['release']['release'] == 'jakh-demo-20261130-arabic-training'
    crm.run('docker','update','--restart','no',crm.CONTAINER)
    stopped = renamed = detached = False
    try:
        crm.run('docker','stop','--time','20',crm.CONTAINER)
        stopped = True
        crm.run('docker','rename',crm.CONTAINER,ROLLBACK)
        renamed = True
        crm.run('docker','network','disconnect',crm.NETWORK,ROLLBACK)
        detached = True
        crm.start(plan['image'])
        assert crm.healthy()
        after = preflight()
        assert after['Image'] == plan['image']
        for key in ('User','Env','Entrypoint','Cmd','WorkingDir'):
            assert after['Config'][key] == current['Config'][key], key
        assert digest(crm.run('docker','exec',crm.CONTAINER,'cat','/app/public/app.js').stdout) == plan['js']
        served_path = check_web()
        release = dict(plan, previous_container=ROLLBACK, served_path=served_path)
        (WORK/'deployment.json').write_text(json.dumps(release))
        print('OPS_TRAINING_LIVE',json.dumps(release),flush=True)
    except BaseException:
        if renamed:
            candidate = crm.inspect(crm.CONTAINER)
            if candidate and candidate['Image'] == plan['image']:
                crm.run('docker','rm','--force',crm.CONTAINER)
            crm.run('docker','rename',ROLLBACK,crm.CONTAINER)
        if detached:
            crm.run('docker','network','connect','--ip',crm.CRM_IP,'--alias',crm.ALIAS,crm.NETWORK,crm.CONTAINER)
        crm.run('docker','update','--restart','unless-stopped',crm.CONTAINER)
        if stopped:
            crm.run('docker','start',crm.CONTAINER)
        assert crm.healthy(), 'OPS rollback health check failed'
        raise


if __name__ == '__main__':
    assert os.getuid() == 0 and socket.gethostname() == 'instance-20261015-185136'
    assert len(sys.argv) == 2 and sys.argv[1] in ('prepare','promote')
    os.umask(0o077)
    WORK.mkdir(mode=0o700,exist_ok=True)
    with (WORK/'release.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        {'prepare':prepare,'promote':promote}[sys.argv[1]]()
