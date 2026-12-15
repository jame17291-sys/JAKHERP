"""AI review on the demo for administrators too, checks only, for the JAKH public demo: rehearsal, backed-up promotion, rollback.

Made by scripts/make_release_package.py from handover/ai-review-admins-2026-12-15/release.json on top of jakh-demo-20261210-role-centre-fix
(role-centre-fix; the reviewed controller /opt/jakh-designer-renderer-20261125/rollout.py, the same reset
helpers, parent checks, PDF service and media mount as every release since 26 November). The image writes the
4 runtime files of payload.json (4 replaced, 0 added); the upgrade (jakh_ai 20.0.1.4.2 -> 20.0.1.4.3) runs
first on an isolated copy, then on the live database after a checked rollback copy; the read-only snapshot
before and after each upgrade must be identical apart from those versions, and feature.py must pass.

Changes:
- on the demo a system administrator (the owner's own accounts) also sees the AI review button, but only while the AI part cannot run: JAKH's fixed checks, nothing leaves the system;
- the AI review Settings help says what runs today and what Claude adds once the AI part is set up (English and Arabic).

Steps, as root on the VM: inspect (read-only), then rehearse (inspect, off-server backup with a restore
check, rehearsal on an isolated copy), then promote; backup and prepare also run alone. Each prints
timestamped JAKH_AI_REVIEW_ADMINS_STEP lines as it goes.
'rollback' returns to the kept role-centre-fix app and the pre-upgrade database after a promotion.
"""
import fcntl
from datetime import datetime, timezone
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
r.STATE = state = Path('/var/lib/jakh-ai-review-admins-20261215')
r.APP = 'jakh-demo-r47-ai-review-admins-live'
r.CLONE = 'jakh-ai-review-admins-rehearsal-db'
r.CLONE_NET = 'jakh-ai-review-admins-isolated'
parent_app = 'jakh-demo-r47-role-centre-fix-live'
parent_release = 'jakh-demo-20261210-role-centre-fix'
# The role-centre-fix image's receipt names the SHA-256 of its payload.json as its source (its erp-overlay.py).
parent_source = '46751a14205aa3a8aedaa40cbb0bc04f273c003145368af4833749d5f2037464'
release = 'jakh-demo-20261215-ai-review-admins'
tag = 'jakh-demo:ai-review-admins-20261215'
pin = 'jakh-demo:ai-review-admins-parent-20261215'
receipt_path = '/opt/jakh-r47-release/runtime-source-receipt.json'
native_args = ['-c', r.CONFIG, '-d', 'jakh_prod', '--no-http', '--max-cron-threads=0']
PYTHON = '/usr/local/bin/python'
PAYLOAD = json.loads((package/'payload.json').read_text())
VERSIONS = PAYLOAD['module_versions']
UPGRADE = ','.join(sorted(VERSIONS))


def step(text):
    """Progress for the owner, shown live by the runbook's commands, with the UTC time."""
    print(f"JAKH_AI_REVIEW_ADMINS_STEP {datetime.now(timezone.utc):%H:%M:%S} {text}", flush=True)

# The Training Library media stays mounted read-only in the app, exactly as on 30 November.
MEDIA = Path('/srv/jakh-training-media')
# The library was rebuilt on 2-3 December 2026 (owner: intended; 189 lessons). Its list was written on the VM on
# 9 December by a read-only scan (handover/workspace-report-order-2026-12-08/README.md); the runbook copies it into
# this release's folder, so no older release folder is needed, and its digest is pinned here.
MEDIA_LIST = state/'media-manifest-20261209.json'
MEDIA_LIST_SHA256 = 'aa84c515ec5af1f6ff163e57e114e0aafb3e6d98b7ad9cb579af65169d42f6d2'
original_docker = r.docker


def docker_with_media(*args, **kwargs):
    if args and args[0] in ('run', 'create') and (r.APP in args or globals().get('media_image') in args):
        args = (args[0], '--mount', f'type=bind,src={MEDIA},dst=/opt/jakh-training-media,readonly', *args[1:])
    return original_docker(*args, **kwargs)


r.docker = docker_with_media


def verify_media():
    """The library on the media disk is exactly the pinned list: same files, nothing added or removed, same sizes."""
    assert MEDIA.is_mount()
    device_uuid = subprocess.check_output(['findmnt', '-no', 'UUID', '--target', str(MEDIA)], text=True).strip()
    assert device_uuid == '8bc4b636-71da-4f08-9294-895c41adf1d3'
    raw = MEDIA_LIST.read_bytes()
    assert sha256(raw).hexdigest() == MEDIA_LIST_SHA256, 'the pinned Training Library list changed'
    files = json.loads(raw)['files']
    assert len(files) == 756 and sum(entry['bytes'] for entry in files) == 476861999
    assert len({entry['path'].split('/')[0] for entry in files}) == 189
    root = MEDIA/'jakh-training'
    on_disk = {path.relative_to(root).as_posix() for path in root.rglob('*') if path.is_file()}
    listed = {entry['path'] for entry in files}
    assert on_disk == listed, ('Training Library files added or removed', sorted(on_disk ^ listed)[:10])
    for entry in files:
        path = root/entry['path']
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
    assert re.fullmatch(r'http://[a-z0-9][a-z0-9.-]*(:\d{1,5})?/render', url), 'app has no PDF service setting'
    assert env.get('JAKH_PDF_SERVICE_TOKEN_FILE'), 'app has no PDF service token file'
    assert any('pdf' in name for name in info['NetworkSettings']['Networks']), 'app is not on a PDF network'
    probe = ("import json,urllib.request;o=urllib.request.build_opener(urllib.request.ProxyHandler({}));"
             "print(json.dumps(json.load(o.open(%r,timeout=10))))" % (url[:-len('/render')] + '/health'))
    health = json.loads(r.docker('exec', app, PYTHON, '-c', probe).stdout)
    assert health == {'ok': True, 'browser': True}, health
    return health


def launcher_replacements(code, origin, receipt_release, image, parent_image_id, source_commit):
    """Anchors of the kept launcher that name the release, its images, its source and the upgraded module version."""
    replacement = {
        parent_release: receipt_release, parent_image_id: image,
        origin['parent_image_id'].split(':')[1]: parent_image_id.split(':')[1],
        origin['source_commit']: source_commit,
    }
    for module, (old, new) in sorted(VERSIONS.items()):
        for quote in ("'", '"'):
            anchor = f'{quote}{module}{quote}: {quote}{old}{quote}'
            if anchor in code:
                replacement[anchor] = f'{quote}{module}{quote}: {quote}{new}{quote}'
                break
        else:
            raise RuntimeError(f'Module version anchor missing from launcher: {module} {old}')
    for old in replacement:
        assert code.count(old) == 1, ('launcher anchor', old, code.count(old))
    return replacement


HASHES = ("import hashlib, json, os, sys; print(json.dumps({p: hashlib.sha256(open(p, 'rb').read()).hexdigest() "
          "if os.path.isfile(p) else None for p in sys.argv[1:]}))")


def parent_runtime(image):
    """The 4 files this release replaces are exactly the reviewed live parent files."""
    paths = sorted(PAYLOAD['files'])
    found = json.loads(r.docker('run','--rm','--pull','never','--network','none','--entrypoint',PYTHON, image,
                                '-c', HASHES, *['/opt/jakh-runtime/' + path for path in paths]).stdout)
    differing = [path for path in paths if found.get('/opt/jakh-runtime/' + path) != PAYLOAD['files'][path]['parent_sha256']]
    assert not differing, ('live runtime files differ from the reviewed parent', differing)
    return len(paths)


def outside_reset_window():
    """The nightly reset runs at 22:00 UTC: no rehearsal or promotion from 20:30 to 22:45 UTC."""
    now = datetime.now(timezone.utc)
    minutes = now.hour * 60 + now.minute
    assert not (20 * 60 + 30 <= minutes < 22 * 60 + 45), 'Too close to the 22:00 UTC nightly reset; run after 22:45 UTC'


def preflight(changing=False):
    assert os.getuid() == 0 and socket.gethostname() == 'instance-20261015-185136'
    if changing:
        outside_reset_window()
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
    assert origin['source_commit'] == parent_source, ('live image is not the reviewed role-centre-fix build', origin['source_commit'])
    for module, (old, _new) in VERSIONS.items():
        assert origin['module_versions'][module] == old, ('live module version', module, origin['module_versions'][module])
    launcher_replacements(Path(r.mount(parent,r.LAUNCHER)['Source']).read_text(), origin, release,
                          'sha256:' + '0' * 64, current['image'], '0' * 64)
    files = parent_runtime(current['image'])
    db = reset.inspect(cfg['db_container'])
    networks = [key for key, val in db['NetworkSettings']['Networks'].items() if val['IPAddress'] == facts['db_ip']]
    assert len(networks) == 1 and r.mount(parent,r.DATA)['Name'] == cfg['data_volume']
    health = pdf_wiring(parent_app)
    golden = reset.golden_folder()
    checked = reset.checked_copy(golden)
    archives = sum(item['bytes'] for item in checked['files'].values())
    database = int(reset.psql(cfg, 'SELECT pg_database_size(current_database())'))
    filestore = checked['files']['filestore.tar']['bytes']
    free = shutil.disk_usage('/').free
    # The 28 November brief: never release below 5 GB free; also room for the clone, the rollback copy and a golden.
    minimum = max(5*1024**3, 640*1024**2 + int(2.5*database) + filestore + 2*archives)
    scan = {'free_bytes':free,'minimum_bytes':minimum,'database_bytes':database,'backup_bytes':archives,
            'image':current['image'],'pdf_service':health,'parent_files_checked':files,
            'module_versions':{module: origin['module_versions'][module] for module in sorted(VERSIONS)}}
    print('JAKH_AI_REVIEW_ADMINS_PREFLIGHT '+json.dumps(scan),flush=True)
    assert free >= minimum, 'Insufficient free disk for measured rehearsal and backup'
    return cfg,parent,facts,networks[0],pointer,origin,golden,checked


def controls(parent, facts, image, origin):
    global media_image
    media_image = image
    receipt,digest = image_receipt(image)
    assert receipt['release'] == release and receipt['parent_image_id'] == facts['candidate_image_id']
    expected = dict(origin['module_versions'], **{module: new for module, (_old, new) in VERSIONS.items()})
    assert receipt['module_versions'] == expected, 'exactly the jakh_ai versions change'
    launcher = state/'promoted_launcher.py'
    code = Path(r.mount(parent,r.LAUNCHER)['Source']).read_text()
    for old,new in launcher_replacements(code, origin, release, image, facts['candidate_image_id'],
                                         receipt['source_commit']).items():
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


# Read-only: what an upgrade must not change. Rows are keyed by external ID where one exists.
SNAPSHOT = r'''import json
cr = env.cr


def xmlids(model):
    cr.execute("SELECT res_id, min(module || '.' || name) FROM ir_model_data WHERE model = %s GROUP BY res_id", [model])
    return dict(cr.fetchall())


def key(known, rid):
    return known.get(rid) or 'id:%s' % rid


menus, groups, access = xmlids('ir.ui.menu'), xmlids('res.groups'), xmlids('ir.access')
actions = {}
for model in ('ir.actions.act_window', 'ir.actions.server', 'ir.actions.client', 'ir.actions.report', 'ir.actions.act_url'):
    for rid, name in xmlids(model).items():
        actions['%s,%s' % (model, rid)] = name
cr.execute("SELECT id, model FROM ir_model")
models = dict(cr.fetchall())
out = {}
cr.execute("""SELECT m.id, m.name, m.parent_id, m.sequence, m.active, m.action,
                     ARRAY(SELECT gid FROM ir_ui_menu_group_rel r WHERE r.menu_id = m.id) FROM ir_ui_menu m""")
out['menus'] = sorted([key(menus, mid), name, parent and key(menus, parent), sequence, active,
                       action and actions.get(action, action), sorted(key(groups, g) for g in gids)]
                      for mid, name, parent, sequence, active, action, gids in cr.fetchall())
cr.execute("SELECT login, active, share FROM res_users")
out['users'] = sorted(list(row) for row in cr.fetchall())
# This engine keeps access rules (model access and record rules) in ir.access.
for section, table, user, group in (('user_groups', 'res_groups_users_rel', 'uid', 'gid'),
                                    ('user_preset_groups', 'jakh_user_preset_group_rel', 'user_id', 'group_id'),
                                    ('user_extra_groups', 'jakh_user_extra_group_rel', 'user_id', 'group_id')):
    cr.execute('SELECT u.login, r.%s FROM %s r JOIN res_users u ON u.id = r.%s' % (group, table, user))
    out[section] = sorted([login, key(groups, gid)] for login, gid in cr.fetchall())
cr.execute("SELECT gid, hid FROM res_groups_implied_rel")
out['group_implied'] = sorted([key(groups, gid), key(groups, hid)] for gid, hid in cr.fetchall())
cr.execute("SELECT id, model_id, group_id, active, domain, operation FROM ir_access")
out['access_rules'] = sorted([key(access, rid), models.get(model), group and key(groups, group), active, domain, operation]
                             for rid, model, group, active, domain, operation in cr.fetchall())
cr.execute("""SELECT a.id, a.model_id, a.state, md5(coalesce(a.code, '')),
                     ARRAY(SELECT gid FROM ir_act_server_group_rel g WHERE g.act_id = a.id) FROM ir_act_server a""")
out['server_actions'] = sorted([actions.get('ir.actions.server,%s' % rid, 'id:%s' % rid), models.get(model), st, code,
                                sorted(key(groups, g) for g in gids)] for rid, model, st, code, gids in cr.fetchall())
cr.execute("SELECT id, active, interval_number, interval_type, ir_actions_server_id FROM ir_cron")
out['scheduled_actions'] = sorted(list(row) for row in cr.fetchall())
cr.execute("SELECT key, value FROM ir_config_parameter")
out['system_parameters'] = sorted(list(row) for row in cr.fetchall())
cr.execute("""SELECT tablename FROM pg_tables WHERE schemaname = 'public' AND (left(tablename, 5) = 'jakh_' OR tablename IN
              ('res_users', 'res_partner', 'res_company', 'hr_employee', 'project_project', 'project_task', 'sale_order',
               'sale_order_line', 'purchase_order', 'purchase_order_line', 'account_move', 'account_move_line',
               'account_payment', 'stock_picking', 'stock_move', 'crm_lead', 'mail_message'))""")
counts = {}
for (table,) in cr.fetchall():
    cr.execute('SELECT count(*) FROM "%s"' % table)
    counts[table] = cr.fetchone()[0]
out['record_counts'] = sorted(counts.items())
cr.execute("SELECT name, state, latest_version FROM ir_module_module WHERE state IN ('installed', 'to upgrade', 'to install', 'to remove')")
out['modules'] = sorted(list(row) for row in cr.fetchall())
env.cr.rollback()
print('JAKH_AI_REVIEW_ADMINS_SNAPSHOT ' + json.dumps(out, sort_keys=True, default=str))
'''

# Read-only, after the upgrade: administrators get the checks-only AI review on the demo, leads keep it, nobody else
# gains it, the AI part stays leads-only, and the Settings help says what runs, in English and Arabic.
FEATURE = r'''import json
from jakh_erp.addons.jakh_ai import access as A
from jakh_erp.addons.jakh_mcp.access import entitlement
VERSIONS = %(versions)s
cr = env.cr
cr.execute("SELECT name, latest_version FROM ir_module_module WHERE name = ANY(%%s) AND state = 'installed'", [list(VERSIONS)])
assert dict(cr.fetchall()) == VERSIONS, 'module versions'
assert env['res.lang']._lang_get('ar_001'), 'Arabic is installed'
assert callable(getattr(A, 'demo_administrator_checks', None)) and callable(getattr(A, 'ai_part_ready', None)), 'new gate'
admin = env.ref('base.user_admin')
assert admin.has_group('base.group_system'), 'the administrator account'
# The rule itself, with stand-in settings (no writes): checks only for administrators, never the AI part, nobody else.
checks = dict(A.params(env), enabled=True, provider='off')
ready = dict(checks, provider='anthropic')
assert A.demo_administrator_checks(env, checks, admin, 'demo_access_required'), 'administrators: checks only'
assert not A.demo_administrator_checks(env, checks, admin, 'subscription_inactive'), 'only the demo rule'
Users = env['res.users'].sudo()
others = Users.search([('share', '=', False), ('active', '=', True), ('jakh_demo_lead', '=', False)]).filtered(
    lambda user: not user.has_group('base.group_system'))
assert others, 'an internal account that is not an administrator'
assert not any(A.demo_administrator_checks(env, checks, user, 'demo_access_required') for user in others), 'nobody else'
live = A.params(env)
if not A.ai_part_ready(env, ready):
    # No key or SDK on this image (as expected): the AI part cannot run, whatever the provider.
    assert A.demo_administrator_checks(env, ready, admin, 'demo_access_required')
state = A.ai_state(env, admin, admin.company_id)
mcp = entitlement(env, admin)
# The Settings help, as the browser gets it in each language.
view = env.ref('jakh_ai.settings_ai_review')
english = view.with_context(lang='en_US').arch_db
arabic = view.with_context(lang='ar_001').arch_db
assert 'Once the AI part is set up (provider, key and notice), Claude also writes a summary' in english, 'English help'
assert 'run at once, then Claude writes a summary' not in english, 'the old help is gone'
assert 'وبعد إعداد جزء الذكاء الاصطناعي (المزوّد والمفتاح والإشعار)' in arabic, 'Arabic help'
env.cr.rollback()
print('JAKH_AI_REVIEW_ADMINS_FEATURE ' + json.dumps({
    'module_versions': VERSIONS, 'other_internal_accounts_unchanged': len(others),
    'live_switch': live['enabled'], 'live_provider': live['provider'], 'ai_part_ready': A.ai_part_ready(env, live),
    'administrator_state': list(state), 'administrator_ai_connections': list(mcp), 'help': 'en, ar'}))
''' % {'versions': repr({module: new for module, (_old, new) in sorted(VERSIONS.items())})}


def shell(image, network, address, conf, data, label, script, prefix):
    output = r.native(image,network,address,conf,data,['shell',*native_args,'--log-level=error'],
                      label,script=script.encode()).stdout
    marker = prefix.encode() + b' '
    return json.loads(next(line for line in output.splitlines() if line.startswith(marker))[len(marker):])


def snapshot(image, network, address, conf, data, label):
    return shell(image, network, address, conf, data, label, SNAPSHOT, 'JAKH_AI_REVIEW_ADMINS_SNAPSHOT')


def unchanged(before, after, label):
    """Everything but the one module version is identical; differences are kept privately and stop the step."""
    expected = {name: (state_, VERSIONS[name][1] if name in VERSIONS and version == VERSIONS[name][0] else version)
                for name, state_, version in before['modules']}
    found = {name: (state_, version) for name, state_, version in after['modules']}
    differences = {}
    if found != expected:
        differences['modules'] = sorted(set(found.items()) ^ set(expected.items()))[:20]
    for section in sorted(before):
        if section != 'modules' and before[section] != after.get(section):
            old = {json.dumps(row, sort_keys=True) for row in before[section]}
            new = {json.dumps(row, sort_keys=True) for row in after.get(section, [])}
            differences[section] = {'removed': sorted(old - new)[:10], 'added': sorted(new - old)[:10]}
    for name, document in (('before', before), ('after', after)):
        r.write(state/f'{label}-snapshot-{name}.json', document)
    if differences:
        r.write(state/f'{label}-differences.json', differences)
        raise AssertionError(f'{label}: the upgrade changed {sorted(differences)}; see {state}/{label}-differences.json')
    return {section: len(rows) for section, rows in sorted(after.items())}


def upgrade(image, network, address, conf, data, label):
    r.native(image,network,address,conf,data,[*native_args,'--stop-after-init','-u',UPGRADE],label)


def feature_check(image, network, address, conf, data, label):
    return shell(image, network, address, conf, data, label, FEATURE, 'JAKH_AI_REVIEW_ADMINS_FEATURE')


def prepare():
    cfg,parent,facts,_,pointer,origin,golden,checked = preflight(changing=True)
    step('checking the Training Library files')
    verified_files = verify_media()
    assert not (state/'prepared.json').exists()
    (package/'parent.json').write_text(json.dumps({'image':facts['candidate_image_id'],'source':origin['source_commit']}))
    step('building the new image (up to 10 minutes)')
    r.docker('image','tag',facts['candidate_image_id'],pin)
    r.docker('build','--pull=false','--network=none','-t',tag,str(package),timeout=600,label='image-build')
    image = r.docker_id(tag)
    controls(parent,facts,image,origin)
    step('copying the nightly baseline into an isolated database')
    with r.clone(cfg,parent,facts) as (test,address,conf,data):
        reset.put_back(test,golden,checked)
        step('rehearsal: reading everything the upgrade must not change')
        before = snapshot(facts['candidate_image_id'],r.CLONE_NET,address,conf,data,'rehearsal-before')
        step('rehearsal: upgrading ' + UPGRADE + ' on the isolated copy')
        upgrade(image,r.CLONE_NET,address,conf,data,'rehearsal-upgrade')
        step('rehearsal: comparing before and after')
        after = snapshot(image,r.CLONE_NET,address,conf,data,'rehearsal-after')
        kept = unchanged(before, after, 'rehearsal')
        step('rehearsal: checking the new features and the compiled bundles')
        result = feature_check(image,r.CLONE_NET,address,conf,data,'rehearsal-feature')
        step('saving the rehearsed copy as the new nightly baseline')
        baseline = reset.STATE/'golden'/('ai-review-admins-'+reset.stamp())
        reset.take_copy(test,baseline)
        reset.checked_copy(baseline)
        bucket = r.golden_cloud_readback(cfg,baseline)
    shutil.rmtree(state/'clone-data')
    r.write(state/'prepared.json',{'pointer':pointer,'image':image,'new_golden':baseline.name,'bucket':bucket,
                                   'rehearsal':result,'unchanged':kept,'verified_files':verified_files})
    print('JAKH_AI_REVIEW_ADMINS_REHEARSAL '+json.dumps({**result,'unchanged':kept}),flush=True)


def offsite_backup():
    cfg, *_ = preflight()
    step('backing up the database and files off the server')
    tool = runpy.run_path('/opt/jakh-backup/jakh_backup.py')
    config = tool['load_config']()
    for key in ('db_container', 'database', 'data_volume'):
        assert config[key] == cfg[key], key
    tool['backup'].__globals__['KEEP_LOCAL'] = 10**9
    saved = tool['backup'](config)
    step('restoring the backup on the side to check it')
    restored = tool['verify'](config)
    assert restored['restored'] == saved['stamp']
    r.write(state/'offsite-verified.json', {'stamp': saved['stamp'], 'restore': restored, 'destination': saved['destination']})
    print('JAKH_AI_REVIEW_ADMINS_BACKUP_VERIFIED '+json.dumps(restored),flush=True)


def promote():
    assert r.read(state/'offsite-verified.json')['stamp']
    cfg,parent,facts,network,pointer,origin,_,_ = preflight(changing=True)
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
        step('stopping the demo (unavailable from now for about 5-10 minutes)')
        reset.stop_app(parent_app)
        stopped = True
        assert reset.psql(cfg, "SELECT count(*) FROM pg_stat_activity WHERE datname=current_database() AND pid<>pg_backend_pid() AND backend_type='client backend'") == '0'
        step('taking the rollback copy')
        reset.take_copy(cfg,backup)
        reset.checked_copy(backup)
        changed = True
        before = snapshot(facts['candidate_image_id'],network,facts['db_ip'],conf,cfg['data_volume'],'live-before')
        step('upgrading ' + UPGRADE + ' on the live database')
        upgrade(image,network,facts['db_ip'],conf,cfg['data_volume'],'live-upgrade')
        after = snapshot(image,network,facts['db_ip'],conf,cfg['data_volume'],'live-after')
        kept = unchanged(before, after, 'live')
        step('checking the live database')
        result = feature_check(image,network,facts['db_ip'],conf,cfg['data_volume'],'live-feature')
        r.docker('network','disconnect',cfg['app_network'],parent_app)
        disconnected = True
        step('starting the new app')
        r.create_app(cfg,parent,facts,image,network,launcher,fact_path)
        r.reload_gateway(cfg)
        current = {'app':r.APP,'image':image,'release':release}
        assert reset.erp_identity(reset.demo_app(cfg)) == current
        health = pdf_wiring(r.APP)
        r.write(reset.STATE/'golden.json',{'stamp':plan['new_golden'],'bucket':plan['bucket'],'erp':current})
        assert reset.golden_mismatch(reset.golden_pointer(),current) is None
        r.write(state/'deployment-result.json',{'rollback':str(backup),'rollback_app':parent_app,'release':current,
                                                 'features':result,'unchanged':kept,'pdf_service':health})
        print('JAKH_AI_REVIEW_ADMINS_LIVE '+json.dumps({'release':release,'app':r.APP,'pdf_service':health,**result}),flush=True)
    except BaseException:
        step('something failed: putting back the database and the previous app')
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


def rollback():
    """After a promotion: the pre-upgrade database copy and the kept role-centre-fix app come back.
    Anything entered on the demo after the promotion is lost (the nightly reset would replace it anyway)."""
    result = r.read(state/'deployment-result.json')
    plan = r.read(state/'prepared.json')
    cfg = reset.config()
    assert result['rollback_app'] == parent_app and reset.demo_app(cfg) == r.APP
    assert reset.inspect(parent_app), 'the role-centre-fix app is no longer kept'
    backup = Path(result['rollback'])
    checked = reset.checked_copy(backup)
    step('stopping the new app and putting back the pre-upgrade database')
    reset.stop_app(r.APP)
    r.docker('network','disconnect',cfg['app_network'],r.APP)
    reset.put_back(cfg,backup,checked)
    r.docker('network','connect','--alias',cfg['app_alias'],cfg['app_network'],parent_app)
    r.docker('start',parent_app)
    r.reload_gateway(cfg)
    assert reset.demo_app(cfg) == parent_app
    r.write(reset.STATE/'golden.json',plan['pointer'])
    assert reset.golden_mismatch(reset.golden_pointer(),reset.erp_identity(parent_app)) is None
    health = pdf_wiring(parent_app)
    r.write(state/'rolled-back.json',{'app':parent_app,'release':parent_release,'pdf_service':health})
    print('JAKH_AI_REVIEW_ADMINS_ROLLED_BACK '+json.dumps({'app':parent_app,'pdf_service':health}),flush=True)


def rehearse():
    """The read-only check, the off-server backup and the rehearsal in one run; each stops everything after it."""
    outside_reset_window()
    offsite_backup()
    prepare()


if __name__ == '__main__':
    os.umask(0o077)
    assert len(sys.argv) == 2 and sys.argv[1] in ('inspect','backup','prepare','rehearse','promote','rollback')
    with (reset.STATE/'reset.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if sys.argv[1] == 'inspect':
            preflight()
        else:
            state.mkdir(mode=0o700,exist_ok=True)
            {'backup':offsite_backup,'prepare':prepare,'rehearse':rehearse,'promote':promote,'rollback':rollback}[sys.argv[1]]()
