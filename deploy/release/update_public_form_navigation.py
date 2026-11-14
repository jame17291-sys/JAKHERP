"""Owner-run R23 combined demo/readability update of a verified R19, R20 or R21 parent.

Builds a small immutable overlay without network access, rehearses it on a cold
physical copy, then backs up fresh live data and switches the unchanged gateway.
Existing approvals, posted accounting, credentials and website/OPS are preserved.
The marked demo receives approved reconstructed snapshots, completed activities,
missing closing dates and an explicit installed-feature configuration profile.
"""
import argparse
import ast
import configparser
import fcntl
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import pwd
import re
import shutil
import signal
import socket
import subprocess
import sys
import uuid

import publish_public_r19 as P
R=P.R
reset=P.reset
C=P.C
review=P.review
BASE_R19=P.guard.IMAGE
BASE=BASE_R19
OLD='jakh-demo-r19-live'
APP='jakh-demo-r23-live'
FORM_SOURCE='1a4e120e26fd04bd1b14c04f020cc02cdc295692'
NAV_SOURCE='f7e0dbf776f5e2f7df48d702a063af59554a6e5f'
FORM_VERSIONS={'jakh_operations':'20.0.6.21.0','jakh_estimate':'20.0.2.6.0','jakh_workflow':'20.0.2.11.0'}
PDF='jakh-pdf-r19'
RELEASE='jakh-demo-20261110-r23'
VERSIONS={'jakh_operations':'20.0.6.22.0','jakh_estimate':'20.0.2.7.0','jakh_workflow':'20.0.2.11.0',
          'jakh_core':'20.0.2.27.0','jakh_resources':'20.0.1.19.0'}
SHOWCASE='scripts/complete_demo_showcase.py'
RELEASE_DIR_PREFIX='public-r23-live-'
ROLLBACK_PARENTS=('jakh-demo-r19-live','jakh-demo-r20-live','jakh-demo-r21-live')
ENRICH_DEMO=True
AFTER_UPGRADE_CHECK=''
CONTROL_ARCHIVE='r23-control.tar.gz'
FILES=(
 'addons/jakh_operations/views/forecast_reconciliation_views.xml',
 'addons/jakh_operations/views/project_control_views.xml',
 'addons/jakh_operations/views/report_dataset_views.xml',
 'addons/jakh_operations/views/reporting_workflow_views.xml',
 'addons/jakh_operations/views/construction_reporting_views.xml',
 'addons/jakh_operations/static/src/construction_overview.js',
 'addons/jakh_operations/static/src/construction_overview.xml',
 'addons/jakh_operations/static/src/construction_overview.scss',
 'addons/jakh_operations/__manifest__.py','addons/jakh_operations/i18n/ar.po',
 'addons/jakh_operations/views/operations_views.xml','addons/jakh_operations/views/certificate_completion_views.xml',
 'addons/jakh_operations/static/src/project_workspace.scss',
 'addons/jakh_estimate/__manifest__.py','addons/jakh_estimate/i18n/ar.po','addons/jakh_estimate/models/crm_lead.py',
 'addons/jakh_estimate/views/crm_views.xml','addons/jakh_estimate/views/tender_views.xml',
 'addons/jakh_workflow/__manifest__.py','addons/jakh_workflow/i18n/ar.po','addons/jakh_workflow/views/journey_views.xml',
 'addons/jakh_core/__manifest__.py','addons/jakh_core/models/foundation.py','addons/jakh_core/models/workspace.py',
 'addons/jakh_core/static/src/navigation.js','addons/jakh_core/views/core_views.xml','addons/jakh_core/i18n/ar.po',
 'addons/jakh_core/static/src/home.scss','addons/jakh_core/data/documentation/handbook.json','addons/jakh_resources/__manifest__.py','addons/jakh_resources/models/menus.py',
 'addons/jakh_resources/i18n/ar.po','addons/jakh_resources/views/ecosystem_views.xml','addons/jakh_estimate/views/estimate_views.xml')
FORM_CHECK=r'''
import json
from lxml import etree
from jakh_erp import api
cr=env.cr
cr.execute('SET TRANSACTION READ ONLY')
cr.execute("""SELECT count(*) FROM ir_ui_menu child LEFT JOIN ir_ui_menu parent ON parent.id=child.parent_id
 WHERE child.parent_path IS DISTINCT FROM coalesce(parent.parent_path,'') || child.id::text || '/'""")
assert cr.fetchone()[0]==0, 'Menu subtree paths differ from their actual parents'
owner=env.ref('base.user_admin')
user=api.Environment(cr,owner.id,{'allowed_company_ids':owner.company_ids.ids,'lang':'en_US'})
for lang in ('en_US','ar_001'):
    scoped=user(context=dict(user.context,lang=lang))
    for model in ('crm.lead','project.project','jakh.project.contract','sale.order'):
        form=etree.fromstring(scoped[model].get_view(view_type='form')['arch'])
        if model in ('crm.lead','project.project'):
            nodes=form.xpath("//field[@name='jakh_journey']")
            assert len(nodes)==1 and nodes[0].getparent().get('name')=='jakh_workflow'
        if model=='project.project':
            assert form.xpath('//notebook/page')[0].get('name')!='map'
            if lang=='ar_001':assert form.xpath("//page[@name='map']")[0].get('string')=='الموقع'
        if lang=='ar_001' and model in ('crm.lead','project.project'):
            assert form.xpath("//page[@name='jakh_workflow']")[0].get('string')=='سير العمل'
        if model=='jakh.project.contract':assert form.xpath("//group[@name='certificate_approvals']/div[@colspan='2']")
lead=user['crm.lead'].search([('type','=','opportunity')],limit=1)
assert lead
for method in ('action_jakh_linked_contracts','action_jakh_linked_projects'):
    action=getattr(lead,method)()
    assert action['res_model'] in ('jakh.project.contract','project.project')
menus=user['ir.ui.menu'].load_menus(False)
roots={menus[i]['xmlid'] for i in menus['root']['children']}
assert {'jakh_core.menu_area_sales','jakh_core.menu_area_people','jakh_core.menu_area_productivity'}.issubset(roots)
for xmlid in ('hr.menu_hr_root','hr_holidays.menu_hr_holidays_root','hr_attendance.menu_hr_attendance_root','hr_timesheet.timesheet_menu_root','hr_expense.menu_hr_expense_root','contacts.menu_contacts','mail.menu_root_discuss','calendar.mail_menu_calendar','project_todo.menu_todo_todos','crm.crm_menu_root','sale.sale_menu_root','jakh_estimate.menu_estimates'):
    assert xmlid not in roots
for xmlid,name in {'jakh_core.menu_area_people':'الأفراد والموارد البشرية','jakh_core.menu_area_productivity':'الإنتاجية','jakh_core.menu_area_sales':'المبيعات والمناقصات'}.items():
    assert user.ref(xmlid).with_context(lang='ar_001').name==name
print('FORM_NAV_JSON:'+json.dumps({'compiled_owner_forms':8,'journey_secondary':True,'map_not_first':True,'approval_guidance_full_width':True,'direct_link_actions':True,'grouped_navigation':True,'menu_paths_consistent':True,'languages':['en_US','ar_001']}))
'''

MENU_SNAPSHOT=r'''
import json
from jakh_erp import api
cr=env.cr
cr.execute('SET TRANSACTION READ ONLY')
people=env['res.users'].with_context(active_test=False).search([('share','=',False),('active','=',True),('id','>',1)],limit=101)
if len(people)>100:raise RuntimeError('More than 100 internal users; review the bounded demo migration first')
# Project-time users now gain the Projects landing heading, not extra business screens.
# Compare existing action menus, excluding only these four affected group landings.
result={}
for person in people:
    scoped=api.Environment(cr,person.id,{'allowed_company_ids':person.company_ids.ids,'lang':'en_US'},su=False)
    tree=scoped['ir.ui.menu'].load_menus(False)
    result[str(person.id)]=sorted([key,row['action_model'],row['action_id']] for key,row in tree.items() if isinstance(key,int) and row.get('action_id') and row['xmlid'] not in ('jakh_core.menu_area_sales','jakh_core.menu_area_people','jakh_core.menu_area_productivity','jakh_core.menu_area_projects'))
print('MENU_SCOPE_JSON:'+json.dumps(result,sort_keys=True))
'''



# Compare effective menu policy against a valid derived hierarchy on both sides.
# An old image can carry stale parent_path values. Rebuilding those paths only
# inside a rolled-back probe avoids mistaking their repair for a role grant.
MENU_INDEX_PROBE_SETUP = r'''
import json
cr=env.cr
Menu=env['ir.ui.menu']
Menu.flush_model(['parent_id','parent_path'])
def menu_fingerprint(with_paths=True):
    expression="to_jsonb(m)" if with_paths else "to_jsonb(m)-'parent_path'"
    cr.execute("SELECT md5(coalesce(string_agg(("+expression+")::text, '' ORDER BY id),'')) FROM ir_ui_menu m")
    return cr.fetchone()[0]
def invalid_paths():
    cr.execute("""SELECT count(*) FROM ir_ui_menu child LEFT JOIN ir_ui_menu parent ON parent.id=child.parent_id
        WHERE child.parent_path IS DISTINCT FROM coalesce(parent.parent_path,'') || child.id::text || '/'""")
    return cr.fetchone()[0]
original_all=menu_fingerprint()
original_policy=menu_fingerprint(False)
invalid_before=invalid_paths()
cr.execute('SAVEPOINT jakh_menu_index_probe')
'''
MENU_INDEX_PROBE_REPAIR = r'''
if invalid_before:
    Menu._parent_store_compute()
    env.transaction.invalidate_ormcache()
if invalid_paths() or menu_fingerprint(False)!=original_policy:
    raise RuntimeError('Derived menu probe changed menu policy or could not repair the hierarchy')
'''
MENU_INDEX_PROBE_FINALLY = r'''
cr.execute('ROLLBACK TO SAVEPOINT jakh_menu_index_probe')
cr.execute('RELEASE SAVEPOINT jakh_menu_index_probe')
Menu.invalidate_model(['parent_path'],flush=False)
env.transaction.invalidate_ormcache()
if menu_fingerprint()!=original_all:
    raise RuntimeError('Menu baseline probe did not restore the exact original rows')
print('MENU_INDEX_PROBE_JSON:'+json.dumps({'invalid_paths_before':invalid_before,'policy_unchanged':True,'rollback_verified':True}))
'''


def canonical_menu_snapshot_code():
    readonly="cr.execute('SET TRANSACTION READ ONLY')"
    if MENU_SNAPSHOT.count(readonly)!=1:raise RuntimeError('Exact menu snapshot boundary required')
    tail="print('MENU_SCOPE_JSON:'+json.dumps(result,sort_keys=True))"
    if MENU_SNAPSHOT.count(tail)!=1:raise RuntimeError('Exact menu snapshot output required')
    body=MENU_INDEX_PROBE_REPAIR+'\n'+MENU_SNAPSHOT.replace(readonly,'').replace(tail,'')
    return MENU_INDEX_PROBE_SETUP+'\ntry:\n'+''.join('    '+line+'\n' for line in body.splitlines())+'finally:\n'+''.join('    '+line+'\n' for line in MENU_INDEX_PROBE_FINALLY.splitlines())+"\nprint('MENU_SCOPE_JSON:'+json.dumps(result,sort_keys=True),flush=True)\n"


def compare_menu_scopes(observed,canonical,candidate,probe):
    if not probe.get('policy_unchanged') or not probe.get('rollback_verified'):
        raise RuntimeError('Menu baseline probe was not read back and rolled back')
    for uid in set(observed)|set(canonical):
        old={tuple(row) for row in observed.get(uid,[])}
        permitted={tuple(row) for row in canonical.get(uid,[])}
        if not old.issubset(permitted):
            raise RuntimeError('Canonical hierarchy removes an existing shortcut; review required')
    if observed!=canonical and not probe.get('invalid_paths_before'):
        raise RuntimeError('Menu baseline changed without a stale hierarchy index')
    if canonical!=candidate:
        raise RuntimeError('Existing user menu/action reachability changed beyond the four affected grouping containers')
    return sum(len({tuple(row) for row in canonical[uid]}-{tuple(row) for row in observed.get(uid,[])}) for uid in canonical)



ADDED_FILES = ()  # Exact new addon files admitted only by a reviewed child release.
TOOL_FILES = ()  # Exact reviewed provisioning/acceptance helpers, outside runtime addons.
ENRICHMENT_HOOK = None  # A child may append explicit demo work after all preservation checks.


def build_overlay(source,root,ref):
    context=root/'build';context.mkdir(mode=0o700)
    hashes={}
    for relative in FILES + TOOL_FILES:
        if relative in TOOL_FILES and (not relative.startswith('scripts/') or '..' in Path(relative).parts):
            raise RuntimeError('Reviewed tools must be exact source-script paths')
        path=source/relative
        if path.is_symlink() or not path.is_file():raise RuntimeError('Ordinary reviewed patch file required')
        target=context/relative;target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(path,target)
        hashes[relative]=R.digest(path)
    script=r'''
import hashlib,json,sys
from pathlib import Path
sys.path.insert(0,'/opt/jakh/scripts')
from build_framework_fork import verify_runtime,transform_python,root_module_names
root=Path('/opt/jakh-runtime')
if sys.argv[1]=='check':verify_runtime(root)
else:
    path=root/'runtime-manifest.json';before=path.read_bytes();m=json.loads(before)
    rows={r['path']:r for r in m['files']}
    changed=PATCH_FILES
    added=NEW_ADDON_FILES
    if set(changed)-set(rows)!=set(added):raise RuntimeError('Overlay adds an unreviewed runtime file')
    for name in added:
        if not name.startswith('addons/') or '..' in Path(name).parts or name in rows:
            raise RuntimeError('New addon file is not an exact additive path')
        row={'path':name};rows[name]=row;m['files'].append(row)
    roots=root_module_names(root/'vendor/jakh_erp')
    for name in changed:
        p=root/name
        if name.endswith('.py'):p.write_bytes(transform_python(p.read_bytes(),name,roots)[0])
        content=p.read_bytes();rows[name].update(bytes=len(content),sha256=hashlib.sha256(content).hexdigest())
    m['sourceOverlays']=list(m.get('sourceOverlays',[]))+[{'release':RELEASE_NAME,'source_commit':SOURCE_REF,'parent_image_id':BASE_IMAGE,
      'parent_runtime_manifest_sha256':hashlib.sha256(before).hexdigest(),'files':[rows[n] for n in changed]}]
    m['files'].sort(key=lambda row:row['path'])
    m['runtimePayloadBytes']=sum(row['bytes'] for row in m['files'])
    path.write_text(json.dumps(m,indent=2)+'\n');verify_runtime(root)
'''.replace('PATCH_FILES',repr(FILES)).replace('NEW_ADDON_FILES',repr(ADDED_FILES)).replace('RELEASE_NAME',repr(RELEASE)).replace('SOURCE_REF',repr(ref)).replace('BASE_IMAGE',repr(BASE))
    (context/'overlay.py').write_text(script)
    tag='jakh-form-navigation-base:'+root.name.rsplit('-',1)[-1]
    R.run('docker','tag',BASE,tag)
    dockerfile=['FROM '+tag,'USER root','COPY overlay.py /opt/jakh/scripts/form_navigation_overlay.py',
                'RUN python -B /opt/jakh/scripts/form_navigation_overlay.py check']
    dockerfile+=['COPY --chown=101:101 '+name+' /opt/jakh-runtime/'+name for name in FILES]
    dockerfile+=['RUN python -B /opt/jakh/scripts/form_navigation_overlay.py apply']
    if TOOL_FILES:
        tool_program=r'''
import hashlib,json,sys
from pathlib import Path
sys.path.insert(0,'/opt/jakh/scripts')
from build_framework_fork import transform_python,root_module_names
roots=root_module_names(Path('/opt/jakh-runtime/vendor/jakh_erp'))
files={}
for name in REVIEWED_TOOLS:
    path=Path('/opt/jakh')/name
    if name.endswith('.py'):
        path.write_bytes(transform_python(path.read_bytes(),name,roots)[0])
    raw=path.read_bytes()
    files[name]={'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
Path('/opt/jakh/scripts/tool-overlay-manifest.json').write_text(json.dumps({'schema':1,'source_commit':SOURCE_REF,'files':files},sort_keys=True)+'\n')
'''.replace('REVIEWED_TOOLS',repr(TOOL_FILES)).replace('SOURCE_REF',repr(ref))
        (context/'tools_overlay.py').write_text(tool_program)
        dockerfile+=['COPY --chown=101:101 '+name+' /opt/jakh/'+name for name in TOOL_FILES]
        dockerfile+=['COPY tools_overlay.py /opt/jakh/scripts/tools_overlay.py',
                     'RUN python -B /opt/jakh/scripts/tools_overlay.py']
    dockerfile+=['USER 101:101']
    (context/'Dockerfile').write_text('\n'.join(dockerfile)+'\n')
    image_tag='jakh-form-navigation:'+ref[:12]
    R.run('docker','build','--network','none','--pull=false','-t',image_tag,context,timeout=600)
    image=R.run('docker','image','inspect','--format','{{.Id}}',image_tag).decode().strip()
    if not re.fullmatch('sha256:[a-f0-9]{64}',image):raise RuntimeError('Immutable overlay image required')
    return image,hashes


def derive_guard(original,image,release,changes):
    if original.count(BASE_R19)!=1 or original.count(P.guard.RELEASE)!=1:raise RuntimeError('Exact accepted foundation guard required')
    text=original.replace(BASE_R19,image).replace(P.guard.RELEASE,release)
    for name,version in changes.items():
        old=P.guard.VERSIONS[name]
        if text.count(repr(old))!=1:raise RuntimeError('Parent maintained version differs')
        text=text.replace(repr(old),repr(version))
    ast.parse(text)
    return text


def updated_guard(original,image):return derive_guard(original,image,RELEASE,VERSIONS)


def select_parent(home):
    candidates=(
        ('r21',NAV_SOURCE,{**FORM_VERSIONS,'jakh_estimate':'20.0.2.7.0','jakh_core':'20.0.2.26.0','jakh_resources':'20.0.1.19.0'}),
        ('r20',FORM_SOURCE,FORM_VERSIONS),
    )
    if P.exists('jakh-demo-r22-live'):
        raise RuntimeError('R22 has no verified acceptance receipt; inspect instead of adopting it')
    for revision,source,versions in candidates:
        name='jakh-demo-'+revision+'-live'
        if not P.exists(name):continue
        info=R.inspect(name)
        label=info.get('Config',{}).get('Labels',{}).get('jakh.public-release','')
        if not re.fullmatch('public-'+revision+'-live-[a-f0-9]{12}',label):raise RuntimeError('Unknown prior update container')
        parent=home/label
        if parent.resolve()!=parent or parent.stat().st_mode & 0o077:raise RuntimeError('Private original update controls required')
        state=json.loads((parent/'state.private.json').read_text())
        if state.get('committed') is not True or state.get('source')!=source or state.get('image')!=info['Image'] or not info['State']['Running']:
            raise RuntimeError('Prior update is unfinished or differs; inspect its existing job first')
        return name,info['Image'],'jakh-demo-20261110-'+revision,{**P.guard.VERSIONS,**versions}
    return 'jakh-demo-r19-live',BASE_R19,P.guard.RELEASE,dict(P.guard.VERSIONS)


def configure(image):
    R.PARENT=BASE;R.IMAGE=image;R.OLD=OLD
    P.APP=APP;P.PDF='jakh-pdf-r23-unused';P.OLD_PDF=PDF
    P.UPGRADE_APP='jakh-form-navigation-upgrade';P.REFINE_APP='jakh-form-navigation-unused'


def cold_copy(root,folder,user,bucket,restart):
    folder.mkdir(mode=0o700)
    R.run('docker','update','--restart','no',OLD)
    R.run('docker','stop','--time','60',OLD)
    try:
        if R.sql(R.DB,user,"SELECT count(*) FROM pg_stat_activity WHERE datname='jakh_prod' AND pid<>pg_backend_pid() AND backend_type='client backend'")!='0':
            raise RuntimeError('Another client still uses the demo database')
        R.run('docker','stop','--time','60',R.DB)
        for name,volume in R.VOLUMES.items():P.tar_volume(volume,folder/(name+'.tar'))
    finally:
        if not R.inspect(R.DB)['State']['Running']:R.run('docker','start',R.DB);review.ready(R.DB,user)
        if restart:
            R.run('docker','update','--restart','unless-stopped',OLD);R.run('docker','start',OLD)
    hashes={name+'.tar':R.digest(folder/(name+'.tar')) for name in R.VOLUMES}
    for name in R.VOLUMES:R.verify_cloud(folder/(name+'.tar'),bucket+folder.name+'/'+name+'.tar')
    return hashes


def cli(image,config,data,code=None,socket_dir=None,name=None,update=False,database=None,initialize=()):
    if initialize and (code or update or not database or not socket_dir or not database.startswith('jakh_probe_')):
        raise RuntimeError('Fresh initialization requires an explicit isolated database and no shell/upgrade')
    args=['docker','run','--rm' if not name else '--name']+([name] if name else [])
    if name:args+=['--label','jakh.public-release='+R.WORK.name]
    args+=['-i','--network','none' if socket_dir else P.DB_NET,*R.legacy.APP_HARDENING,'--memory','3g',
           '-v',str(config)+':/run/control/clone.conf:ro','-v',str(data)+':/var/lib/jakh-odoo']
    if socket_dir:args+=['-v',str(socket_dir)+':/run/postgresql']
    else:args+=['--add-host','db:'+P.DB_IP]
    args+=['--entrypoint','python',image,'-B','-m','jakh_erp']
    if code:args+=['shell']
    args+=['-c','/run/control/clone.conf','--no-http','--max-cron-threads','0']
    if database:args+=['-d',P.valid_name(database)]
    if initialize:
        # Inert native identities/assets are required for empty initialization,
        # exactly as in container_entrypoint.application_addons('init').
        # Never expose bootstrap descriptors during upgrades or serving.
        args+=['--addons-path','/opt/jakh-runtime/vendor/jakh_erp/addons,/opt/jakh-runtime/addons,/opt/jakh-runtime/bootstrap_addons',
               '-i',','.join(initialize),'--without-demo','--stop-after-init']
    if update:args+=['-u',','.join(VERSIONS),'--stop-after-init','--i18n-overwrite']
    answer=R.run(*args,input=code.encode() if code else None,timeout=1200)
    if name:R.run('docker','rm',name)
    return answer


def upgrade_checked(db,user,config,data,socket_dir=None,name=None):
    columns=P.business_columns(db,user)
    for table in ('jakh_estimate','jakh_estimate_line','jakh_estimate_version','jakh_project_contract','jakh_project_contract_line','jakh_wbs'):
        names=json.loads(R.sql(db,user,"SELECT coalesce(json_agg(column_name ORDER BY ordinal_position),'[]') FROM information_schema.columns WHERE table_schema='public' AND table_name='%s'" % table))
        if names:columns[table]=[P.valid_name(name) for name in names]
    before=P.business_hashes(db,user,columns)
    scalar=P.scalar_state(db,user);audit=P.audit_state(db,user)
    observed_before=C.marker_json(cli(BASE,config,data,MENU_SNAPSHOT,socket_dir=socket_dir),'MENU_SCOPE_JSON:')
    baseline_probe=cli(BASE,config,data,canonical_menu_snapshot_code(),socket_dir=socket_dir)
    visible_before=C.marker_json(baseline_probe,'MENU_SCOPE_JSON:')
    index_probe=C.marker_json(baseline_probe,'MENU_INDEX_PROBE_JSON:')
    start=R.sql(db,user,"SELECT timezone('UTC',clock_timestamp())::text")
    cli(R.IMAGE,config,data,socket_dir=socket_dir,name=name,update=True)
    end=R.sql(db,user,"SELECT timezone('UTC',clock_timestamp())::text")
    P.verify_audit(audit,P.audit_state(db,user),start,end)
    if P.business_hashes(db,user,columns)!=before:raise RuntimeError('Original business values or custom fields changed')
    P.check_scalar(scalar,P.scalar_state(db,user))
    visible_after=C.marker_json(cli(R.IMAGE,config,data,MENU_SNAPSHOT,socket_dir=socket_dir),'MENU_SCOPE_JSON:')
    try:
        recovered=compare_menu_scopes(observed_before,visible_before,visible_after,index_probe)
    except RuntimeError:
        P.save(R.WORK/('menu-mismatch-'+uuid.uuid4().hex[:12]+'.private.json'),{'before':visible_before,'after':visible_after,'observed_before':observed_before,'baseline_index_probe':index_probe})
        raise
    R.phase('existing menu actions preserved for %d internal users' % len(visible_before))
    forms=C.marker_json(cli(R.IMAGE,config,data,FORM_CHECK,socket_dir=socket_dir),'FORM_NAV_JSON:')
    if ENRICH_DEMO and ENRICHMENT_HOOK is not None:
        return ENRICHMENT_HOOK(db,user,config,data,socket_dir=socket_dir,forms=forms,
                               users_checked=len(visible_before),index_probe=index_probe,recovered=recovered)
    if not ENRICH_DEMO:
        acceptance=C.marker_json(cli(R.IMAGE,config,data,AFTER_UPGRADE_CHECK,socket_dir=socket_dir),'ERP_REVIEW_JSON:') if AFTER_UPGRADE_CHECK else {}
        return {**forms,'internal_users_checked':len(visible_before),'existing_user_action_scope_preserved':True,'acceptance':acceptance,'demo_enrichment_applied':False}
    # The authorized demo enrichment is separate from module migrations: the
    # strict original-data/menu check above must pass first. Its own financial,
    # identity, provenance, single-client and zero-email guards remain mandatory.
    source=(Path(__file__).resolve().parents[2]/SHOWCASE).read_text()
    code='''
import json,sys
from pathlib import Path
from jakh_erp import api
sys.path.insert(0,'/opt/jakh/scripts')
from build_framework_fork import transform_python,root_module_names
source=SOURCE
namespace={}
exec(transform_python(source.encode(),'complete_demo_showcase.py',root_module_names(Path('/opt/jakh-runtime/vendor/jakh_erp')))[0],namespace)
manifest=json.loads(env['ir.config_parameter'].sudo().get_str('jakh.sales_demo.manifest') or '{}')
owner=env.ref('base.user_admin')
normal=api.Environment(env.cr,owner.id,{'allowed_company_ids':[manifest.get('company_id')], 'tracking_disable':True,'mail_create_nosubscribe':True,'mail_notify_force_send':False})
report=namespace['run'](normal)
assert report['financial_facts_unchanged'] and not report['mail_queued']
assert not normal['crm.lead'].search_count([('company_id','=',manifest['company_id']),('type','=','opportunity'),('date_deadline','=',False)])
assert normal['crm.activity.report'].search_count([('company_id','=',manifest['company_id'])])
assert normal['jakh.earned.value'].search_count([('company_id','=',manifest['company_id'])])
assert all(row['after'] for row in report['features'].values())
env.cr.commit()
summary={key:report[key] for key in ('stage','periods','settings','features','snapshot_basis','financial_facts_unchanged','protected_model_access_unchanged','mail_queued')}
summary.update(deadlines_filled=len(report['deadline_records']),completed_activities=len(report['completed_activity_messages']),snapshots_added=len(report['snapshot_ids']))
print('SHOWCASE_JSON:'+json.dumps(summary,sort_keys=True))
'''.replace('SOURCE',repr(source))
    showcase=C.marker_json(cli(R.IMAGE,config,data,code,socket_dir=socket_dir),'SHOWCASE_JSON:')
    return {**forms,'existing_user_action_scope_preserved_before_explicit_demo_feature_enablement':True,
            'internal_users_checked':len(visible_before),'baseline_index_probe':index_probe,'recovered_preexisting_shortcuts':recovered,'showcase':showcase}


def main():
    global BASE,OLD
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source',required=True);parser.add_argument('--rollback')
    args=parser.parse_args()
    if os.getuid()!=0 or socket.gethostname()!='instance-20261015-185136' or not re.fullmatch('[a-f0-9]{40}',args.source):
        raise RuntimeError('Exact owner-operated VM/source required')
    os.umask(0o077)
    lock=open('/var/lib/jakh-demo-reset/reset.lock','a');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    home=Path(pwd.getpwnam('jame17291').pw_dir)/'.jakh-releases'
    if args.rollback:
        if not re.fullmatch(re.escape(RELEASE_DIR_PREFIX)+'[a-f0-9]{12}',args.rollback):raise RuntimeError('Exact interrupted release folder required')
        root=home/args.rollback;R.WORK=root
        state=json.loads((root/'state.private.json').read_text())
        OLD=state['parent_app'];BASE=state['parent_image']
        if OLD not in ROLLBACK_PARENTS or R.inspect(OLD)['Image']!=BASE:raise RuntimeError('Recorded rollback parent differs')
        configure(state['image']);P.rollback(root,state)
        for name,active in state['timers'].items():
            if active:R.run('systemctl','start',name)
        print(json.dumps({'rollback_passed':True,'restored_release':state['parent_release']}));return
    if P.exists(APP):raise RuntimeError('Target release already exists; inspect its receipt instead of rerunning')
    # Parent inspection uses R.run, which writes a private diagnostic per command.
    # Establish that journal before the first inspection, including failed checks.
    root=home/(RELEASE_DIR_PREFIX+uuid.uuid4().hex[:12]);root.mkdir(mode=0o700);R.WORK=root
    R.phase('form/navigation release journal '+str(root))
    OLD,BASE,parent_release,parent_versions=select_parent(home)
    source=Path(__file__).resolve().parents[2]
    old=R.inspect(OLD);db=R.inspect(R.DB)
    if old['Image']!=BASE or not old['State']['Running'] or db['Image']!=R.PG_IMAGE or not db['State']['Running']:
        raise RuntimeError('Exact running accepted ERP/PG parent required')
    cfg=reset.config();P.require_reset_target(cfg)
    if reset.demo_app(cfg)!=OLD:raise RuntimeError('Exclusive adopted public ERP alias required')
    if reset.golden_pointer().get('erp',{}).get('image')!=BASE:raise RuntimeError('Matching current-release nightly golden required')
    R.legacy.require_restartable(OLD)
    mounts={m['Destination']:Path(m['Source']) for m in old['Mounts'] if m.get('Type')=='bind'}
    config=mounts['/run/control/clone.conf'];facts_path=mounts['/run/control/facts.json'];facts=json.loads(facts_path.read_text())
    if R.digest(facts_path)!=old['Config']['Cmd'][old['Config']['Cmd'].index('--facts-sha256')+1] or R.digest(config)!=facts['config_sha256']:
        raise RuntimeError('Parent facts/config pins differ')
    if R.digest(source/'deploy/release/public_r19_launcher.py')!=P.GUARD_SHA or R.digest(mounts['/run/control/promoted_launcher.py'])!=facts['launcher_sha256']:
        raise RuntimeError('Accepted parent startup guard source differs')
    if R.VOLUMES['data'] not in {m.get('Name') for m in old['Mounts']} or R.VOLUMES['pg'] not in {m.get('Name') for m in db['Mounts']}:
        raise RuntimeError('Original public named volumes required')
    if db['NetworkSettings']['Networks'][P.DB_NET]['IPAddress']!=P.DB_IP:raise RuntimeError('Recorded public DB address differs')
    if facts['release']!=parent_release or facts['module_versions']!=parent_versions:raise RuntimeError('Recorded parent release versions differ')
    expected_parent_guard=derive_guard((source/'deploy/release/public_r19_launcher.py').read_text(),BASE,parent_release,{k:v for k,v in parent_versions.items() if v!=P.guard.VERSIONS[k]})
    if R.digest(mounts['/run/control/promoted_launcher.py'])!=hashlib.sha256(expected_parent_guard.encode()).hexdigest():raise RuntimeError('Original parent guard recipe differs')
    user=dict(v.split('=',1) for v in db['Config']['Env'] if '=' in v)['POSTGRES_USER']
    bcfg=json.loads(Path('/etc/jakh-backup/config.json').read_text())
    if any(bcfg.get(k)!=cfg[k] for k in ('db_container','database','data_volume')) or bcfg['bucket'].rstrip('/')!=cfg['bucket'].rstrip('/'):
        raise RuntimeError('Backup/reset destinations differ')
    bucket=bcfg['bucket'].rstrip('/')+'/release-recovery/'+root.name+'/'
    if shutil.disk_usage(root).free<3*1024**3:raise RuntimeError('At least 3 GiB recovery headroom required')
    protected={n:R.inspect(n)['Image'] for n in ('jakh-crm-live','jakh-public-website-1','jakh-public-gateway-1')}
    gateway=R.legacy.gateway_conf_path()
    if R.digest(gateway)!=P.GATEWAY_SHA:raise RuntimeError('Recorded gateway configuration differs')
    baseline=P.shell(OLD,C.NATIVE_CHECK,'R19_NATIVE_JSON:')
    R.phase('build verified reviewed form/sidebar overlay without downloading or changing services')
    image,hashes=build_overlay(source,root,args.source);configure(image)
    (root/'public_r19_launcher.py').write_text(updated_guard((source/'deploy/release/public_r19_launcher.py').read_text(),image))
    os.chown(root/'public_r19_launcher.py',101,101);(root/'public_r19_launcher.py').chmod(0o400)
    shutil.copyfile(mounts['/run/control/pdf-token'],root/'pdf-token');os.chown(root/'pdf-token',101,101);(root/'pdf-token').chmod(0o400)
    state={'release':RELEASE,'image':image,'source':args.source,'root':root.name,'bootstrap_user':user,'bucket':bcfg['bucket'].rstrip('/'),
           'committed':False,'database_changed':False,'original_stopped':False,'source_files_sha256':hashes,
           'parent_app':OLD,'parent_image':BASE,'parent_release':parent_release}
    P.save(root/'state.private.json',state)
    reset.private_write(root/'golden-before.private.json',(reset.STATE/'golden.json').read_text())
    controls={'serving.conf':config,'facts.json':facts_path,'launcher.py':mounts['/run/control/promoted_launcher.py'],
              'pdf-token':mounts['/run/control/pdf-token']}
    P.save(root/'parent-container.private.json',old);controls['parent-container.private.json']=root/'parent-container.private.json'
    state['parent_controls']=P.control_archive(root,controls,bucket,'parent-control.tar.gz')
    state['runtime_image']=P.export_image(root,image,bucket);P.save(root/'state.private.json',state)
    timers={n:R.run('systemctl','show',n,'-p','ActiveState','--value').decode().strip()=='active' for n in ('jakh-demo-reset.timer','jakh-backup.timer','jakh-backup-verify.timer')}
    if not all(timers.values()):raise RuntimeError('Existing backup/reset/verification timers must be active')
    for service in ('jakh-backup.service','jakh-backup-verify.service','jakh-demo-reset.service'):
        if R.run('systemctl','show',service,'-p','ActiveState','--value').decode().strip() not in ('inactive','failed'):
            raise RuntimeError('A maintenance job is already active')
    state['timers']=timers;P.save(root/'state.private.json',state)
    clone_db='jakh-form-navigation-'+root.name.rsplit('-',1)[-1]+'-db'
    try:
        for timer in timers:R.run('systemctl','stop',timer)
        R.phase('briefly pause demo for a matched private rehearsal copy, then restart the accepted parent')
        cold_copy(root,root/'preflight-before',user,bucket,restart=True)
        R.legacy.HOSTNAME='demo.jakh.net'
        if not R.legacy.wait_http(R.legacy.gateway_port(),attempts=60):raise RuntimeError('Original demo restart failed')
        clone=root/'sandbox';clone.mkdir(mode=0o700);R.restore_pair(root/'preflight-before',clone)
        sockets=clone/'socket';sockets.mkdir();sockets.chmod(0o777)
        R.run('docker','run','-d','--name',clone_db,'--label','jakh.form-navigation='+root.name,'--network','none','--memory','768m',
              '-e','POSTGRES_USER='+user,'-v',str(clone/'pg')+':/var/lib/postgresql/data','-v',str(sockets)+':/var/run/postgresql',R.PG_IMAGE)
        review.ready(clone_db,user)
        cp=configparser.ConfigParser(interpolation=None);cp.read(config);cp['options']['db_host']='/run/postgresql'
        clone_config=clone/'clone.conf'
        with clone_config.open('w') as stream:cp.write(stream)
        os.chown(clone_config,101,101);clone_config.chmod(0o400)
        R.phase('upgrade isolated original-role copy and compile bilingual CRM/order/contract/project forms')
        preflight=upgrade_checked(clone_db,user,clone_config,clone/'data',sockets)
        R.phase('rehearsal passed; take a fresh cloud-verified final rollback checkpoint')
        state['original_stopped']=True;P.save(root/'state.private.json',state)
        state['checkpoint']=cold_copy(root,root/'before',user,bucket,restart=False)
        state['checkpoint_cloud_verified']=True;P.save(root/'state.private.json',state)
        state['database_changed']=True;P.save(root/'state.private.json',state)
        live_forms=upgrade_checked(R.DB,user,config,R.VOLUMES['data'],name=P.UPGRADE_APP)
        payload=json.loads(R.run('docker','run','--rm','--network','none','--entrypoint','python',image,'-c',
          "import hashlib,json;from pathlib import Path;p=Path('/opt/jakh-runtime/runtime-manifest.json');print(json.dumps({'sha':hashlib.sha256(p.read_bytes()).hexdigest(),'modules':json.loads(p.read_bytes())['includedModules']}))"))
        newfacts={**facts,'release':RELEASE,'candidate_image_id':image,'launcher_sha256':R.digest(root/'public_r19_launcher.py'),'runtime_manifest_sha256':payload['sha'],
                  'module_versions':{**facts['module_versions'],**VERSIONS}}
        nf=root/'facts.json';nf.write_text(json.dumps(newfacts,sort_keys=True)+'\n');os.chown(nf,101,101);nf.chmod(0o400)
        R.run(*P.app_args(root,config,nf,R.VOLUMES['data'],P.DB_NET,P.DB_IP,APP,0))
        R.run('docker','network','connect',P.PDF_NET,APP);P.wait_app(APP);R.legacy.require_restartable(APP)
        native=P.shell(APP,C.NATIVE_CHECK,'R19_NATIVE_JSON:');pdfs=P.shell(APP,C.PDF_CHECK,'R19_PDF_JSON:')
        performance=C.performance_guard(baseline['dashboard_ms'],native['dashboard_ms'])
        if not R.legacy.pdf_refuses_without_token(APP):raise RuntimeError('Governed PDF authentication failed')
        R.run('docker','stop','--time','60',APP)
        R.phase('create matching updated nightly golden and rehearse its restore on the disposable copy')
        stamp=reset.stamp();golden=reset.STATE/'golden'/stamp;manifest=reset.take_copy(cfg,golden)
        destination=bcfg['bucket'].rstrip('/')+'/demo-golden/'+stamp+'/'
        for name in ('database.dump','filestore.tar','manifest.json'):R.verify_cloud(golden/name,destination+name)
        clone_cfg={**cfg,'db_container':clone_db,'data_volume':str(clone/'data')}
        if R.inspect(clone_db)['Config']['Labels'].get('jakh.form-navigation')!=root.name:raise RuntimeError('Disposable restore identity differs')
        reset.put_back(clone_cfg,golden,manifest)
        restored_forms=C.marker_json(cli(image,clone_config,clone/'data',FORM_CHECK,socket_dir=sockets),'FORM_NAV_JSON:')
        spec=importlib.util.spec_from_file_location('jakh_current_backup','/opt/jakh-backup/jakh_backup.py')
        backup=importlib.util.module_from_spec(spec);spec.loader.exec_module(backup)
        backup.backup(backup.load_config());backup.verify(backup.load_config())
        reset.private_write(reset.STATE/'golden.json',json.dumps({'stamp':stamp,'bucket':destination,'erp':{'app':APP,'image':image,'release':RELEASE}})+'\n')
        reset.receipt('golden',{'stamp':stamp,'bucket':destination,'erp':{'app':APP,'image':image,'release':RELEASE},'source':'authorized form/navigation update','cloud_readback_verified':True})
        state['new_controls']=P.control_archive(root,{'serving.conf':config,'facts.json':nf,'launcher.py':root/'public_r19_launcher.py','pdf-token':root/'pdf-token'},bucket,CONTROL_ARCHIVE)
        R.run('docker','rm',APP)
        R.run(*P.app_args(root,config,nf,R.VOLUMES['data'],P.DB_NET,P.DB_IP,APP,1))
        R.run('docker','network','connect',P.PDF_NET,APP);P.wait_app(APP)
        R.run('docker','network','connect','--alias','app',P.PUBLIC_NET,APP)
        if reset.demo_app(cfg)!=APP or not R.legacy.reload_gateway():raise RuntimeError('New public routing identity differs')
        if not R.legacy.wait_http(R.legacy.gateway_port(),attempts=60) or not R.legacy.websocket_accepted(lambda:R.legacy.websocket_status(R.legacy.gateway_port()),attempts=15,delay=2):
            raise RuntimeError('Public HTTP/evented verification failed')
        if R.digest(gateway)!=P.GATEWAY_SHA:raise RuntimeError('Existing gateway config changed')
        for name,expected in protected.items():
            info=R.inspect(name)
            if info['Image']!=expected or not info['State']['Running']:raise RuntimeError('Protected website/OPS/gateway state differs')
        R.run('docker','update','--restart','unless-stopped',APP)
        state.update(committed=True,nightly_golden=stamp,nightly_restore_verified=True,daily_backup_restore_verified=True,
                     native_performance_guard=performance,preflight=preflight,live_forms=live_forms,restored_forms=restored_forms,
                     governed_pdfs=pdfs,studio_and_original_financial_facts_preserved=True,explicit_demo_enrichment_applied=ENRICH_DEMO,website_ops_unchanged=True,browser_acceptance_completed=False)
        P.save(root/'state.private.json',state)
    except BaseException:
        R.phase('update stopped; restore the accepted parent when required')
        P.rollback(root,state)
        raise
    finally:
        if P.exists(clone_db):
            info=R.inspect(clone_db)
            if info['Config'].get('Labels',{}).get('jakh.form-navigation')==root.name:R.run('docker','rm','-f',clone_db)
        if state.get('committed') or state.get('rolled_back') or not state.get('original_stopped'):
            for timer,active in timers.items():
                if active:R.run('systemctl','start',timer)
    if not all(R.run('systemctl','show',n,'-p','ActiveState','--value').decode().strip()=='active' for n in timers):
        raise RuntimeError('Committed update needs timer activation review')
    if (root/'sandbox').exists():shutil.rmtree(root/'sandbox')
    if (root/'preflight-before').exists():shutil.rmtree(root/'preflight-before')  # Already cloud verified; final matched pair retained.
    output={'stage':'public-form-navigation-update','passed':True,'release':RELEASE,'image':image,'source':args.source,
            'demo_completion_tool_sha256':R.digest(Path(__file__).resolve().parents[2]/SHOWCASE),'preflight':preflight,'live_forms':live_forms,'governed_pdfs':pdfs,'native_performance_guard':performance,
            'studio_and_original_financial_facts_preserved':True,'explicit_demo_enrichment_applied':ENRICH_DEMO,'nightly_golden':stamp,'nightly_restore_verified':True,'daily_backup_restore_verified':True,
            'timers_active':True,'website_ops_unchanged':True,'previous_release_rollback_retained':True,'browser_acceptance_completed':False,'receipt_directory':str(root)}
    P.save(root/'public-result.private.json',output);R.verify_cloud(root/'public-result.private.json',bucket+'public-result.private.json')
    print(json.dumps(output,indent=2),flush=True)


if __name__=='__main__':
    def terminate(_signum,_frame):raise KeyboardInterrupt('Maintenance interrupted')
    signal.signal(signal.SIGTERM,terminate)
    try:main()
    except (Exception,KeyboardInterrupt) as error:
        print(json.dumps(R.failure_report(error),indent=2),flush=True)
        R.phase('FORM UPDATE STOPPED: '+(str(error) if isinstance(error,RuntimeError) else type(error).__name__))
        raise SystemExit(1)
