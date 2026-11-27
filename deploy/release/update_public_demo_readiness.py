"""R30: shared corrections plus explicit additive demonstration scenarios on exact R29.

No customer database is seeded. A fresh customer is initialized and restored only
inside the network-isolated rehearsal PostgreSQL container before live cutover.
The inherited original-record/menu, PDF, timing and backup/reset gates remain.
"""
import hashlib
import configparser
import json
import os
from pathlib import Path
import shutil
import signal

import update_public_browser_review as B
import demo_readiness_candidate as candidate

PARENT_APP = 'jakh-demo-r29-live'
PARENT_IMAGE = 'sha256:72220e724abf8d455a3386cf2f814a6d6cdb650256210c3fa6f55b09bc228362'
PARENT_SOURCE = candidate.PARENT_SOURCE
PARENT_DIRECTORY = 'public-r29-live-138663fff911'
PARENT_RELEASE = 'jakh-demo-20261113-r29'
TOOL_FILES = (
    'scripts/customer_product.py', 'scripts/complete_demo_showcase.py',
    'scripts/expand_sales_demo.py', 'scripts/extend_demo_readiness.py',
    'scripts/demo_feature_profile.py', 'scripts/demo_material_walkthrough.py',
    'scripts/demo_evidence.py', 'scripts/demo_operational_examples.py', 'scripts/demo_review_examples.py',
    'scripts/demo_portal_walkthrough.py', 'scripts/demo_presentation_examples.py',
    'scripts/demo_supporting_examples.py', 'scripts/demo_finance_examples.py',
    'scripts/audit_demo_readiness.py', 'scripts/verify_demo_readiness.py',
    'scripts/seed_construction_demo.py', 'scripts/seed_connected_demo.py',
    'scripts/seed_sales_demo_field.py', 'scripts/uae_calendar.py',
    'scripts/native_staging.py', 'scripts/native_recovery_drill.py', 'scripts/runtime_config.py',
    'scripts/runtime_bootstrap.py',
)
PHASES = ('run', 'run_portals', 'run_presentations', 'run_supporting', 'run_finance', 'run_operations', 'run_reviews')


def tool_verification_code():
    return '''
import hashlib,json,sys
from pathlib import Path
sys.path.insert(0,'/opt/jakh/scripts')
tools=json.loads(Path('/opt/jakh/scripts/tool-overlay-manifest.json').read_text())
assert tools['schema']==1 and set(tools['files'])==set(EXPECTED_TOOLS)
runtime=json.loads(Path('/opt/jakh-runtime/runtime-manifest.json').read_text())
assert tools['source_commit']==runtime['sourceOverlays'][-1]['source_commit']
for name,row in tools['files'].items():
    raw=(Path('/opt/jakh')/name).read_bytes()
    assert len(raw)==row['bytes'] and hashlib.sha256(raw).hexdigest()==row['sha256']
'''.replace('EXPECTED_TOOLS', repr(TOOL_FILES))


def probe_code(*, enroll):
    code = tool_verification_code() + '''
from jakh_erp import api,fields
from customer_product import apply_fresh_product_defaults,verify_release_inventory,FEATURE_GROUPS,COMPANY_SETTINGS,DEMO_PARAMETERS
owner=env.ref('base.user_admin')
'''
    if enroll:
        code += '''
import secrets
inventory=apply_fresh_product_defaults(env,runtime='/opt/jakh-runtime')
owner.write({'login':'acceptance-probe@example.invalid','name':'Isolated customer acceptance probe',
             'password':secrets.token_urlsafe(48)})
for key in ('base.group_system','jakh_core.group_platform_owner'):
    owner.write({'group_ids':[fields.Command.link(env.ref(key).id)]})
env['ir.config_parameter'].sudo().set_str('auth_signup.invitation_scope','b2b')
env.cr.commit()
'''
    else:
        code += "inventory=verify_release_inventory(env,runtime='/opt/jakh-runtime')\n"
    code += '''
assert owner.login=='acceptance-probe@example.invalid'
languages=sorted(code for code,name in env['res.lang'].get_installed())
assert languages==['ar_001','en_US']
assert all(env['ir.config_parameter'].sudo().get_str(k) in (None,False,'','False','false','0') for k in DEMO_PARAMETERS)
groups=env.ref('base.group_user').all_implied_ids
assert all(env.ref(key) in groups for key in FEATURE_GROUPS)
assert all(company[key]==value for company in env['res.company'].search([]) for key,value in COMPANY_SETTINGS.items())
assert not env['crm.lead'].search_count([]) and not env['jakh.material.plan'].search_count([])
assert not env['jakh.supplier.submission'].search_count([]) and not env['jakh.wbs'].search_count([])
from lxml import etree
normal=api.Environment(env.cr,owner.id,{'allowed_company_ids':owner.company_ids.ids})
for lang in ('en_US','ar_001'):
    scoped=normal(context=dict(normal.context,lang=lang))
    for model in ('jakh.material.plan','jakh.material.installation','jakh.data.import.job','jakh.supplier.submission'):
        scoped[model].get_view(view_type='form')
    for model in ('project.project','crm.lead'):
        for kind in ('kanban','list'):
            arch=etree.fromstring(scoped[model].get_view(view_type=kind)['arch'])
            assert not arch.xpath('//*[@sample and @sample != \"0\" and @sample != \"false\"]')
inventory.update(languages=languages,generated_placeholder_records_disabled=True,feature_flags=len(FEATURE_GROUPS),company_settings=len(COMPANY_SETTINGS),
                 demo_markers_absent=True,normal_owner_bilingual_forms=True,business_records_seeded=False)
print('CUSTOMER_PROBE_JSON:'+json.dumps(inventory,sort_keys=True))
env.cr.rollback()
'''
    return code


def fresh_customer_probe(db, user, config, data, socket_dir):
    U = B.I.M.U
    R, P = U.R, U.P
    info = R.inspect(db)
    if (socket_dir is None or info['Config'].get('Labels', {}).get('jakh.form-navigation') != R.WORK.name
            or info['HostConfig']['NetworkMode'] != 'none'
            or not Path(data).resolve().is_relative_to(R.WORK.resolve())):
        raise RuntimeError('Fresh customer probe is restricted to this exact network-isolated rehearsal')
    parser=configparser.ConfigParser(interpolation=None)
    if not parser.read(config) or parser['options'].get('db_host')!='/run/postgresql':
        raise RuntimeError('Exact isolated application database configuration required')
    app_user=P.valid_name(parser['options']['db_user'])
    names = ('jakh_probe_customer', 'jakh_probe_customer_restored')
    if R.sql(db,user,"SELECT count(*) FROM pg_database WHERE datname IN ('%s','%s')" % names) != '0':
        raise RuntimeError('Probe databases already exist; inspect, never overwrite')
    inventory = U.C.marker_json(U.cli(R.IMAGE,config,data,
        tool_verification_code()+"\nfrom runtime_bootstrap import validate_bootstrap_metadata\nruntime=Path('/opt/jakh-runtime')\nreport=json.loads((runtime/'runtime-manifest.json').read_text())\nassert validate_bootstrap_metadata(runtime,report,required=True)==runtime/'bootstrap_addons'\nprint('INVENTORY_JSON:'+json.dumps({'modules':report['includedModules']}))\n",
        socket_dir=socket_dir), 'INVENTORY_JSON:')['modules']
    if (len(set(inventory)) != len(inventory) or not set(candidate.VERSION_CHANGES) <= set(inventory)
            or any(P.valid_name(name) != name for name in inventory)):
        raise RuntimeError('Exact selected-runtime module inventory required')
    for name in names:
        R.run('docker','exec','-i',db,'psql','-XqAt','-v','ON_ERROR_STOP=1','-U',user,'-d','postgres',
              input=('CREATE DATABASE '+P.valid_name(name)+' OWNER \"'+app_user+'\" TEMPLATE template0 ENCODING \'UTF8\';\n').encode())
    R.phase('initialize the full shared product without demo data on a separate isolated customer database')
    U.cli(R.IMAGE,config,data,socket_dir=socket_dir,database=names[0],initialize=tuple(sorted(inventory)))
    original = U.C.marker_json(U.cli(R.IMAGE,config,data,probe_code(enroll=True),
                                    socket_dir=socket_dir,database=names[0]),'CUSTOMER_PROBE_JSON:')
    dump = R.run('docker','exec',db,'pg_dump','-Fc','--no-owner','-U',user,'-d',names[0],timeout=300)
    dump_path = R.WORK/'fresh-customer.private.dump'
    with os.fdopen(os.open(dump_path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600),'wb') as stream:
        stream.write(dump)
    R.run('docker','exec','-i',db,'pg_restore','--no-owner','--role',app_user,'-U',user,'-d',names[1],input=dump,timeout=300)
    source = Path(data)/'filestore'/names[0]
    target = Path(data)/'filestore'/names[1]
    if source.exists():
        if source.is_symlink() or any(p.is_symlink() for p in source.rglob('*')) or target.exists():
            raise RuntimeError('Ordinary new isolated filestore paths required')
        shutil.copytree(source,target)
        for path in (target,*target.rglob('*')):
            os.chown(path,101,101)
        def files(directory):
            return {p.relative_to(directory).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
                    for p in directory.rglob('*') if p.is_file()}
        if files(source) != files(target):
            raise RuntimeError('Fresh customer filestore copy differs')
    restored = U.C.marker_json(U.cli(R.IMAGE,config,data,probe_code(enroll=False),
                                    socket_dir=socket_dir,database=names[1]),'CUSTOMER_PROBE_JSON:')
    if original != restored:
        raise RuntimeError('Fresh customer runtime/profile differs after matched restore')
    return {**restored,'matched_restore_verified':True,'backup_sha256':hashlib.sha256(dump).hexdigest(),
            'isolated_only':True,'browser_acceptance_completed':False}


def enrich_demo(db,user,config,data,*,socket_dir,forms,users_checked,index_probe,recovered):
    U = B.I.M.U
    probe = fresh_customer_probe(db,user,config,data,socket_dir) if socket_dir else {'isolated_preflight_only':True}
    summaries = []
    for operation in PHASES:
        U.R.phase('prepare additive demo phase '+operation+' with financial and outbound-mail preservation checks')
        code = tool_verification_code()+'''
from jakh_erp import api
import extend_demo_readiness
manifest=json.loads(env['ir.config_parameter'].sudo().get_str('jakh.sales_demo.manifest') or '{}')
normal=api.Environment(env.cr,env.ref('base.user_admin').id,{'allowed_company_ids':[manifest.get('company_id')],'lang':'en_US'})
result=getattr(extend_demo_readiness,OPERATION)(normal,commit=True)
assert not result['mail_queued']
summary={key:result[key] for key in ('stage','summary','integrity') if key in result}
summary.update(record_groups=len(result['records']),already_present=bool(result.get('already_present')))
print('DEMO_PHASE_JSON:'+json.dumps(summary,sort_keys=True))
'''.replace('OPERATION',repr(operation))
        summaries.append(U.C.marker_json(U.cli(U.R.IMAGE,config,data,code,socket_dir=socket_dir),'DEMO_PHASE_JSON:'))
    replay = U.C.marker_json(U.cli(U.R.IMAGE,config,data,tool_verification_code()+'''
from verify_demo_readiness import verify
print('REPLAY_JSON:'+json.dumps(verify(env),sort_keys=True))
env.cr.rollback()
''',socket_dir=socket_dir),'REPLAY_JSON:')
    if replay['phases'] != len(PHASES) or replay['new_rows_created'] != 0 or not replay['financial_facts_unchanged']:
        raise RuntimeError('Additive demonstration replay/integrity verification failed')
    acceptance = U.C.marker_json(U.cli(U.R.IMAGE,config,data,U.AFTER_UPGRADE_CHECK,socket_dir=socket_dir),'ERP_REVIEW_JSON:')
    return {**forms,'internal_users_checked':users_checked,
            'existing_user_action_scope_preserved_before_explicit_demo_feature_enablement':True,
            'baseline_index_probe':index_probe,'recovered_preexisting_shortcuts':recovered,
            'acceptance':acceptance,'customer_product_probe':probe,
            'demo_phases':summaries,'demo_replay':replay,'demo_enrichment_applied':True}


def configure():
    B.configure()
    M, U = B.I.M, B.I.M.U
    parent_versions = dict(U.VERSIONS)
    M.PARENT_APP, M.PARENT_IMAGE = PARENT_APP, PARENT_IMAGE
    M.PARENT_SOURCE, M.PARENT_DIRECTORY = PARENT_SOURCE, PARENT_DIRECTORY
    M.PARENT_RELEASE, M.PARENT_VERSIONS = PARENT_RELEASE, parent_versions
    M.VERSIONS = {**parent_versions, **candidate.VERSION_CHANGES}
    M.FILES = candidate.FILES
    M.configure()
    U.ADDED_FILES = candidate.NEW_FILES
    U.TOOL_FILES = TOOL_FILES
    U.ENRICH_DEMO, U.ENRICHMENT_HOOK = True, enrich_demo
    U.__doc__ = __doc__
    U.APP, U.RELEASE = 'jakh-demo-r30-live', 'jakh-demo-20261114-r30'
    U.RELEASE_DIR_PREFIX, U.CONTROL_ARCHIVE = 'public-r30-live-', 'r30-control.tar.gz'


if __name__ == '__main__':
    configure()
    signal.signal(signal.SIGTERM,lambda *_: (_ for _ in ()).throw(KeyboardInterrupt('Maintenance interrupted')))
    try:
        B.I.M.U.main()
    except (Exception,KeyboardInterrupt) as error:
        print(json.dumps(B.I.M.U.R.failure_report(error),indent=2),flush=True)
        B.I.M.U.R.phase('DEMO READINESS UPDATE STOPPED: '+(str(error) if isinstance(error,RuntimeError) else type(error).__name__))
        raise SystemExit(1)
