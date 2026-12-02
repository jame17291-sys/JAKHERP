"""Native-document PDFs for the JAKH public demo: rehearsal and backed-up promotion.

Adapted from the 30 November learning-library rollout (same reviewed controller,
/opt/jakh-designer-renderer-20261125/rollout.py, and the same reset helpers), with three
differences: the image changes one Python file only (erp-overlay.py), no module is
upgraded (no database change), and the parent's sandboxed PDF service wiring is checked
first, because the fix prints through that service.

Steps, as root on the VM, each run once and in order: inspect, backup, prepare, promote.
'rollback' returns to the kept learning-library app after a promotion.
"""
import fcntl
from hashlib import sha256
import importlib.util
import json
import os
import re
import runpy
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
# A fresh state folder: the first attempt's folder (1 December, build refused) is left as it was.
r.STATE = state = Path('/var/lib/jakh-native-pdf-20261201b')
r.APP = 'jakh-demo-r47-native-pdf-live'
r.CLONE = 'jakh-native-pdf-rehearsal-db'
r.CLONE_NET = 'jakh-native-pdf-isolated'
parent_app = 'jakh-demo-r47-learning-library-live'
parent_release = 'jakh-demo-20261130-learning-library'
release = 'jakh-demo-20261201-native-pdf'
tag = 'jakh-demo:native-pdf-20261201'
pin = 'jakh-demo:native-pdf-parent-20261201'
receipt_path = '/opt/jakh-r47-release/runtime-source-receipt.json'
native_args = ['-c', r.CONFIG, '-d', 'jakh_prod', '--no-http', '--max-cron-threads=0']
PYTHON = '/usr/local/bin/python'

# The Training Library media stays mounted read-only in the app, exactly as on 30 November.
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
    return len(files)


def image_receipt(image):
    raw = r.docker('run','--rm','--pull','never','--network','none','--entrypoint','cat', image, receipt_path).stdout
    return json.loads(raw), sha256(raw).hexdigest()


def pdf_wiring(app):
    """The app reaches the sandboxed PDF service: its settings, network and a health answer."""
    info = reset.inspect(app)
    env = dict(item.split('=', 1) for item in info['Config']['Env'] if '=' in item)
    url = env.get('JAKH_PDF_SERVICE_URL', '')
    # The renderer accepts only plain HTTP on the private network, ending in /render (pdf_renderer._pdf_service).
    assert re.fullmatch(r'http://[a-z0-9][a-z0-9.-]*(:\d{1,5})?/render', url), 'app has no PDF service setting'
    assert env.get('JAKH_PDF_SERVICE_TOKEN_FILE'), 'app has no PDF service token file'
    assert any('pdf' in name for name in info['NetworkSettings']['Networks']), 'app is not on a PDF network'
    probe = ("import json,urllib.request;o=urllib.request.build_opener(urllib.request.ProxyHandler({}));"
             "print(json.dumps(json.load(o.open(%r,timeout=10))))" % (url[:-len('/render')] + '/health'))
    health = json.loads(r.docker('exec', app, PYTHON, '-c', probe).stdout)
    assert health == {'ok': True, 'browser': True}, health
    return health


def preflight():
    assert os.getuid() == 0 and socket.gethostname() == 'instance-20261015-185136'
    cfg = reset.config()
    assert cfg['hostname'] == 'demo.jakh.net' and cfg['database'] == 'jakh_prod'
    assert reset.demo_app(cfg) == parent_app
    current = reset.erp_identity(parent_app)
    assert current['release'] == parent_release, current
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
    health = pdf_wiring(parent_app)
    golden = reset.golden_folder()
    checked = reset.checked_copy(golden)
    archives = sum(item['bytes'] for item in checked['files'].values())
    database = int(reset.psql(cfg, 'SELECT pg_database_size(current_database())'))
    files = checked['files']['filestore.tar']['bytes']
    free = shutil.disk_usage('/').free
    # The 28 November brief: never release below 5 GB free; also room for the clone and a new golden.
    minimum = max(5*1024**3, 640*1024**2 + int(2.5*database) + files + 2*archives)
    scan = {'free_bytes':free,'minimum_bytes':minimum,'database_bytes':database,'backup_bytes':archives,
            'image':current['image'],'pdf_service':health,'operations_version':facts['module_versions'].get('jakh_operations')}
    print('JAKH_NATIVE_PDF_PREFLIGHT '+json.dumps(scan),flush=True)
    assert free >= minimum, 'Insufficient free disk for measured rehearsal and backup'
    return cfg,parent,facts,networks[0],pointer,origin,golden,checked


def controls(parent, facts, image, origin):
    global media_image
    media_image = image
    receipt,digest = image_receipt(image)
    assert receipt['release'] == release and receipt['parent_image_id'] == facts['candidate_image_id']
    assert receipt['module_versions'] == origin['module_versions'], 'no module version changes in this release'
    replacement = {
        parent_release: release, facts['candidate_image_id']:image,
        origin['parent_image_id'].split(':')[1]:facts['candidate_image_id'].split(':')[1],
        origin['source_commit']:receipt['source_commit'],
    }
    launcher = state/'promoted_launcher.py'
    code = Path(r.mount(parent,r.LAUNCHER)['Source']).read_text()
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


def feature_check(image, network, address, conf, data, label):
    """On the isolated clone: a real quotation is laid out for the sandboxed browser (no browser here)."""
    script = """import json
from lxml import html as lxml_html
from jakh_erp.addons.jakh_operations.models import pdf_renderer as P
Report = env['ir.actions.report']
order = env['sale.order'].search([], limit=1, order='id desc')
assert order, 'no quotation in the demo data'
page = Report.with_context(force_report_rendering=True)._render_qweb_html('sale.action_report_saleorder', order.ids, data={'report_type': 'pdf'})[0]
source = page.encode() if isinstance(page, str) else page
root = lxml_html.document_fromstring(source)
css = P._offline_stylesheet('\\n'.join(Report._jakh_bundle_css(name, False, prefix) for name, prefix in Report._jakh_report_bundles(root)))
# Odoo 20.0 (pinned nightly) styles the line table through generic table rules; it has no
# .o_main_table rule, so check the sanitised stylesheet itself (owner run, 2 December 2026).
assert len(css) > 50000, ('report stylesheet too small', len(css))
assert 'url(http' not in css and '@font-face' not in css, 'stylesheet still loads resources'
report = env.ref('sale.action_report_saleorder')
paper = P._paper_spec(report.get_paperformat())
documents, ids = P._offline_documents(source, paper, native={'stylesheet': lambda rtl: css, 'rtl_languages': {'ar_001'}})
assert ids == order.ids and len(documents) == 1, ('document split', ids, order.ids, len(documents))
assert b'o_main_table' in documents[0] and len(documents[0]) > len(css), 'quotation lines missing from the document'
preview = str(Report._render_qweb_html('sale.action_report_saleorder', order.ids)[0])
assert P.PHONE_PREVIEW_CSS in preview, 'phone preview style missing'
env.cr.rollback()
print('JAKH_NATIVE_PDF_FEATURE '+json.dumps({'quotation': order.name, 'document_bytes': len(documents[0]), 'css_bytes': len(css)}))
"""
    output = r.native(image,network,address,conf,data,['shell',*native_args,'--log-level=error'],
                     label,script=script.encode()).stdout
    prefix = b'JAKH_NATIVE_PDF_FEATURE '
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
        result = feature_check(image,r.CLONE_NET,address,conf,data,'rehearsal-feature')
        # No upgrade: the nightly golden is the same data, recorded for the new image.
        baseline = reset.STATE/'golden'/('native-pdf-'+reset.stamp())
        reset.take_copy(test,baseline)
        reset.checked_copy(baseline)
        bucket = r.golden_cloud_readback(cfg,baseline)
    shutil.rmtree(state/'clone-data')
    r.write(state/'prepared.json',{'pointer':pointer,'image':image,'new_golden':baseline.name,'bucket':bucket,'rehearsal':result,'verified_files':verified_files})
    print('JAKH_NATIVE_PDF_REHEARSAL '+json.dumps(result),flush=True)


def offsite_backup():
    cfg, *_ = preflight()
    tool = runpy.run_path('/opt/jakh-backup/jakh_backup.py')
    config = tool['load_config']()
    for key in ('db_container', 'database', 'data_volume'):
        assert config[key] == cfg[key], key
    tool['backup'].__globals__['KEEP_LOCAL'] = 10**9
    saved = tool['backup'](config)
    restored = tool['verify'](config)
    assert restored['restored'] == saved['stamp']
    r.write(state/'offsite-verified.json', {'stamp': saved['stamp'], 'restore': restored, 'destination': saved['destination']})
    print('JAKH_NATIVE_PDF_BACKUP_VERIFIED '+json.dumps(restored),flush=True)


def promote():
    assert r.read(state/'offsite-verified.json')['stamp']
    cfg,parent,facts,network,pointer,origin,_,_ = preflight()
    plan = r.read(state/'prepared.json')
    assert plan['verified_files'] == verify_media()
    image = plan['image']
    assert plan['pointer'] == pointer and image == r.docker_id(tag)
    reset.checked_copy(reset.STATE/'golden'/plan['new_golden'])
    launcher,fact_path = controls(parent,facts,image,origin)
    stopped = disconnected = False
    try:
        # No database change in this release: stop, swap the app, keep the parent for rollback.
        reset.stop_app(parent_app)
        stopped = True
        r.docker('network','disconnect',cfg['app_network'],parent_app)
        disconnected = True
        r.create_app(cfg,parent,facts,image,network,launcher,fact_path)
        r.reload_gateway(cfg)
        current = {'app':r.APP,'image':image,'release':release}
        assert reset.erp_identity(reset.demo_app(cfg)) == current
        health = pdf_wiring(r.APP)
        r.write(reset.STATE/'golden.json',{'stamp':plan['new_golden'],'bucket':plan['bucket'],'erp':current})
        assert reset.golden_mismatch(reset.golden_pointer(),current) is None
        r.write(state/'deployment-result.json',{'rollback_app':parent_app,'release':current,'pdf_service':health,
                                                 'rehearsal':plan['rehearsal']})
        print('JAKH_NATIVE_PDF_LIVE '+json.dumps({'release':release,'app':r.APP,'pdf_service':health}),flush=True)
    except BaseException:
        if reset.inspect(r.APP):
            r.docker('stop','--time','45',r.APP,check=False)
            r.docker('network','disconnect',cfg['app_network'],r.APP,check=False)
        if disconnected:
            r.docker('network','connect','--alias',cfg['app_alias'],cfg['app_network'],parent_app)
        if stopped:
            r.docker('start',parent_app)
            r.reload_gateway(cfg)
        r.write(reset.STATE/'golden.json',pointer)
        raise


def rollback():
    """After a promotion: back to the kept learning-library app (no database change to undo)."""
    result = r.read(state/'deployment-result.json')
    plan = r.read(state/'prepared.json')
    cfg = reset.config()
    assert result['rollback_app'] == parent_app and reset.demo_app(cfg) == r.APP
    assert reset.inspect(parent_app), 'the learning-library app is no longer kept'
    reset.stop_app(r.APP)
    r.docker('network','disconnect',cfg['app_network'],r.APP)
    r.docker('network','connect','--alias',cfg['app_alias'],cfg['app_network'],parent_app)
    r.docker('start',parent_app)
    r.reload_gateway(cfg)
    assert reset.demo_app(cfg) == parent_app
    r.write(reset.STATE/'golden.json',plan['pointer'])
    assert reset.golden_mismatch(reset.golden_pointer(),reset.erp_identity(parent_app)) is None
    r.write(state/'rolled-back.json',{'app':parent_app,'release':parent_release})
    print('JAKH_NATIVE_PDF_ROLLED_BACK '+json.dumps({'app':parent_app}),flush=True)


if __name__ == '__main__':
    os.umask(0o077)
    assert len(sys.argv) == 2 and sys.argv[1] in ('inspect','backup','prepare','promote','rollback')
    with (reset.STATE/'reset.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if sys.argv[1] == 'inspect':
            preflight()
        else:
            state.mkdir(mode=0o700,exist_ok=True)
            {'backup':offsite_backup,'prepare':prepare,'promote':promote,'rollback':rollback}[sys.argv[1]]()
