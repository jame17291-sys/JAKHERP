"""Scoped overlay rehearsal and backed-up promotion for the JAKH public demo."""
import fcntl
from hashlib import sha256
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import shutil
import socket
import sys

base = importlib.util.spec_from_file_location('reviewed_release_controller',
    '/opt/jakh-designer-renderer-20261125/rollout.py')
r = importlib.util.module_from_spec(base)
base.loader.exec_module(r)
reset = r.reset
package = Path(__file__).resolve().parent
r.STATE = state = Path('/var/lib/jakh-arabic-training-20261130')
r.APP = 'jakh-demo-r47-arabic-training-live'
r.CLONE = 'jakh-arabic-training-rehearsal-db'
r.CLONE_NET = 'jakh-arabic-training-isolated'
parent_app = 'jakh-demo-r47-document-control-live'
parent_release = 'jakh-demo-20261127-document-control'
release = 'jakh-demo-20261130-arabic-training'
tag = 'jakh-demo:arabic-training-20261130'
pin = 'jakh-demo:arabic-training-parent-20261130'
receipt_path = '/opt/jakh-r47-release/runtime-source-receipt.json'
native_args = ['-c', r.CONFIG, '-d', 'jakh_prod', '--no-http', '--max-cron-threads=0']

MEDIA = Path('/srv/jakh-training-media')
original_docker = r.docker


def docker_with_media(*args, **kwargs):
    if args and args[0] in ('run', 'create') and (r.APP in args or globals().get('media_image') in args):
        args = (args[0], '--mount', f'type=bind,src={MEDIA},dst=/opt/jakh-training-media,readonly', *args[1:])
    return original_docker(*args, **kwargs)


r.docker = docker_with_media


def verify_media():
    assert MEDIA.is_mount()
    device_uuid = subprocess.check_output(['findmnt', '-no', 'UUID', '--target', str(MEDIA)], text=True).strip()
    assert device_uuid == '8bc4b636-71da-4f08-9294-895c41adf1d3'
    manifest = json.loads((package/'media-manifest.json').read_text())
    files = manifest['files']
    assert len(files) == 4200 and manifest['runtimeSeconds'] == 43330
    for entry in files:
        path = MEDIA/'jakh-training'/entry['path']
        assert path.is_file() and not path.is_symlink() and path.stat().st_size == entry['bytes'], entry['path']
        assert reset.file_sha(path) == entry['sha256'], entry['path']
    return len(files)


def image_receipt(image):
    raw = r.docker('run','--rm','--pull','never','--network','none','--entrypoint','cat', image, receipt_path).stdout
    return json.loads(raw), sha256(raw).hexdigest()

def preflight():
    assert os.getuid() == 0 and socket.gethostname() == 'instance-20261015-185136'
    cfg = reset.config()
    assert cfg['hostname'] == 'demo.jakh.net' and cfg['database'] == 'jakh_prod'
    assert reset.demo_app(cfg) == parent_app
    current = reset.erp_identity(parent_app)
    assert current['release'] == parent_release and current['image'] == 'sha256:e91d4725ef6a6d29034742a365b3153ffb893e5c3aaa370cdad87c7b829a94f5'
    pointer = reset.golden_pointer()
    assert reset.golden_mismatch(pointer, current) is None
    parent = reset.inspect(parent_app)
    facts = r.read(r.mount(parent,r.FACTS)['Source'])
    assert facts['candidate_image_id'] == current['image'] and facts['release'] == parent_release
    origin, _ = image_receipt(current['image'])
    assert origin['release'] == parent_release and origin['module_versions'] == facts['module_versions']
    db = reset.inspect(cfg['db_container'])
    networks = [key for key, val in db['NetworkSettings']['Networks'].items() if val['IPAddress'] == facts['db_ip']]
    assert len(networks) == 1 and r.mount(parent,r.DATA)['Name'] == cfg['data_volume']
    golden = reset.golden_folder()
    checked = reset.checked_copy(golden)
    archives = sum(item['bytes'] for item in checked['files'].values())
    database = int(reset.psql(cfg, 'SELECT pg_database_size(current_database())'))
    files = checked['files']['filestore.tar']['bytes']
    free = shutil.disk_usage('/').free
    # Allow DB restoration and update, a fresh golden archive, cloud readback and a fail-safe reserve.
    minimum = 640*1024**2 + int(2.5*database) + files + 2*archives
    scan = {'free_bytes':free,'minimum_bytes':minimum,'database_bytes':database,'backup_bytes':archives,
            'image':current['image'],'branding_version':facts['module_versions']['jakh_branding']}
    print('JAKH_TRAINING_PREFLIGHT '+json.dumps(scan),flush=True)
    assert free >= minimum, 'Insufficient free disk for measured rehearsal and backup'
    return cfg,parent,facts,networks[0],pointer,origin,golden,checked

def controls(parent, facts, image, origin):
    global media_image
    media_image = image
    receipt,digest = image_receipt(image)
    assert receipt['release'] == release and receipt['parent_image_id'] == facts['candidate_image_id']
    replacement = {
        parent_release: release, facts['candidate_image_id']:image,
        origin['parent_image_id'].split(':')[1]:facts['candidate_image_id'].split(':')[1],
        origin['source_commit']:receipt['source_commit'],
    }
    launcher = state/'promoted_launcher.py'
    code = Path(r.mount(parent,r.LAUNCHER)['Source']).read_text()
    for quote in ("'", '"'):
        old = f"{quote}jakh_branding{quote}: {quote}{origin['module_versions']['jakh_branding']}{quote}"
        if old in code:
            replacement[old] = f"{quote}jakh_branding{quote}: {quote}{receipt['module_versions']['jakh_branding']}{quote}"
            break
    else:
        raise RuntimeError('Branding module anchor missing from launcher')
    for old,new in replacement.items():
        assert code.count(old) == 1, ('launcher anchor', old, code.count(old))
        code = code.replace(old,new,1)
    compile(code,str(launcher),'exec')
    launcher.write_text(code)
    os.chown(launcher,0,101)
    launcher.chmod(0o440)
    private = state/'launcher-facts.private.json'
    r.write(private,dict(facts,candidate_image_id=image,release=release,module_versions=receipt['module_versions'],
                         launcher_sha256=reset.file_sha(launcher),runtime_manifest_sha256=receipt['runtime_manifest_sha256'],
                         source_manifest_sha256=digest))
    os.chown(private,101,101)
    private.chmod(0o400)
    return launcher,private

def upgrade(image, network, address, conf, data, label):
    r.native(image,network,address,conf,data,[*native_args,'--stop-after-init','-u','jakh_branding'],label)

def feature_check(image, network, address, conf, data, label):
    script = b"""import json
from jakh_erp.addons.jakh_branding.controllers.training import catalog, media_path
module = env['ir.module.module'].search([('name','=','jakh_branding')],limit=1)
assert module.state == 'installed'
assert env.ref('jakh_branding.training_library').type == 'qweb'
groups = catalog(True)
slugs = [lesson['id'] for group in groups for lesson in group['lessons']]
assert slugs[-1] == 'dashboards-course-lessons-01-22'
assert len(slugs) == len(set(slugs)) == 1050
for lesson in (slugs[0], slugs[-1]):
    for asset in ('video.mp4', 'ar.vtt', 'en.vtt', 'poster.jpg'):
        assert media_path(lesson, asset)
print('JAKH_TRAINING_FEATURE '+json.dumps({'branding_version':module.installed_version,
    'videos':len(slugs),'first':slugs[0],'last':slugs[-1]}))
"""
    output = r.native(image,network,address,conf,data,['shell',*native_args,'--log-level=error'],
                     label,script=script).stdout
    prefix = b'JAKH_TRAINING_FEATURE '
    return json.loads(next(line for line in output.splitlines() if line.startswith(prefix))[len(prefix):])

def prepare():
    cfg,parent,facts,_,pointer,origin,golden,checked = preflight()
    verified_files = verify_media()
    assert not (state/'prepared.json').exists()
    (package/'parent.json').write_text(json.dumps({'image':facts['candidate_image_id'],'source':origin['source_commit']}))
    r.docker('image','tag',facts['candidate_image_id'],pin)
    r.docker('build','--pull=false','--network=none','-t',tag,str(package),timeout=600,label='image-build')
    image = r.docker_id(tag)
    controls(parent,facts,image,origin)
    with r.clone(cfg,parent,facts) as (test,address,conf,data):
        reset.put_back(test,golden,checked)
        upgrade(image,r.CLONE_NET,address,conf,data,'rehearsal-upgrade')
        result = feature_check(image,r.CLONE_NET,address,conf,data,'rehearsal-feature')
        baseline = reset.STATE/'golden'/('arabic-training-'+reset.stamp())
        reset.take_copy(test,baseline)
        reset.checked_copy(baseline)
        bucket = r.golden_cloud_readback(cfg,baseline)
    shutil.rmtree(state/'clone-data')
    r.write(state/'prepared.json',{'pointer':pointer,'image':image,'new_golden':baseline.name,'bucket':bucket,'rehearsal':result,'verified_files':verified_files})
    print('JAKH_TRAINING_REHEARSAL '+json.dumps(result),flush=True)

def promote():
    cfg,parent,facts,network,pointer,origin,_,_ = preflight()
    plan = r.read(state/'prepared.json')
    assert plan['verified_files'] == verify_media()
    image = plan['image']
    assert plan['pointer'] == pointer and image == r.docker_id(tag)
    reset.checked_copy(reset.STATE/'golden'/plan['new_golden'])
    launcher,fact_path = controls(parent,facts,image,origin)
    backup = state/'rollback'
    assert not backup.exists()
    conf = r.mount(parent,r.CONFIG)['Source']
    stopped = changed = disconnected = False
    try:
        reset.stop_app(parent_app)
        stopped = True
        assert reset.psql(cfg, "SELECT count(*) FROM pg_stat_activity WHERE datname=current_database() AND pid<>pg_backend_pid() AND backend_type='client backend'") == '0'
        reset.take_copy(cfg,backup)
        reset.checked_copy(backup)
        changed = True
        upgrade(image,network,facts['db_ip'],conf,cfg['data_volume'],'live-upgrade')
        result = feature_check(image,network,facts['db_ip'],conf,cfg['data_volume'],'live-feature')
        r.docker('network','disconnect',cfg['app_network'],parent_app)
        disconnected = True
        r.create_app(cfg,parent,facts,image,network,launcher,fact_path)
        r.reload_gateway(cfg)
        current = {'app':r.APP,'image':image,'release':release}
        assert reset.erp_identity(reset.demo_app(cfg)) == current
        r.write(reset.STATE/'golden.json',{'stamp':plan['new_golden'],'bucket':plan['bucket'],'erp':current})
        assert reset.golden_mismatch(reset.golden_pointer(),current) is None
        r.write(state/'deployment-result.json',{'rollback':str(backup),'release':current,'features':result})
        print('JAKH_TRAINING_LIVE '+json.dumps({'release':release,**result}),flush=True)
    except BaseException:
        if reset.inspect(r.APP):
            r.docker('stop','--time','45',r.APP,check=False)
            r.docker('network','disconnect',cfg['app_network'],r.APP,check=False)
        if changed:
            reset.put_back(cfg,backup,reset.checked_copy(backup))
        if disconnected:
            r.docker('network','connect','--alias',cfg['app_alias'],cfg['app_network'],parent_app)
        if stopped:
            r.docker('start',parent_app)
            r.reload_gateway(cfg)
        r.write(reset.STATE/'golden.json',pointer)
        raise

if __name__ == '__main__':
    os.umask(0o077)
    assert len(sys.argv) == 2 and sys.argv[1] in ('inspect','prepare','promote')
    with (reset.STATE/'reset.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if sys.argv[1] == 'inspect':
            preflight()
        else:
            state.mkdir(mode=0o700,exist_ok=True)
            {'prepare':prepare,'promote':promote}[sys.argv[1]]()
