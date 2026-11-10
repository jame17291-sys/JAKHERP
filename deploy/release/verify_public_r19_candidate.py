"""Finish original-role R19 candidate checks on the retained isolated copy only.

Rechecks the exact reviewed audit-stamp differences. Tests the new public guard,
native forms, evented HTTP, governed bilingual PDF and scoped dashboard timings.
No public stop, upgrade, new account, password reset or routing change occurs.
"""
import argparse
import ast
import fcntl
import socket
import signal
import subprocess
import json
import math
import statistics
import os
from pathlib import Path
import pwd
import sys
import time

import inspect_public_r19_records as review
import public_r19_launcher as guard
import rehearse_public_r19_recovery as R

TOKEN='a9bf2208e7cd'
AUDIT_REVIEW={
 'res_users':{'added_rows':0,'removed_rows':0,'changed_existing_rows':43,'changed_columns':{'write_date':43,'write_uid':1}},
 'res_company':{'added_rows':0,'removed_rows':0,'changed_existing_rows':1,'changed_columns':{'write_date':1,'write_uid':1}},
 'res_partner':{'added_rows':0,'removed_rows':0,'changed_existing_rows':2,'changed_columns':{'write_date':2,'write_uid':1}},
 'account_move':{'added_rows':0,'removed_rows':0,'changed_existing_rows':431,'changed_columns':{'write_date':431,'write_uid':430}},
 'purchase_order_line':{'added_rows':0,'removed_rows':0,'changed_existing_rows':52,'changed_columns':{'write_date':52,'write_uid':52}},
}
NATIVE_CHECK = r'''
import json,time
from jakh_erp import api
cr=env.cr
cr.execute('SET TRANSACTION READ ONLY')
owner=env.ref('base.user_admin')
user=api.Environment(cr,owner.id,{'allowed_company_ids':owner.company_ids.ids,'lang':'en_US'})
if owner.id<=1 or not user.user.has_group('jakh_core.group_platform_owner'):raise RuntimeError('Retained owner differs')
for model in ('project.project','account.move','sale.order','purchase.order','crm.lead'):
    if not user[model].get_view(view_type='form').get('arch'):raise RuntimeError('Native owner form missing')
measure=[]
for index in range(4):
    started=time.perf_counter();data=user['jakh.dashboard'].get_data()
    if index:measure.append(round((time.perf_counter()-started)*1000,2))
cr.rollback()
print('R19_NATIVE_JSON:'+json.dumps({'native_owner_forms':5,'dashboard_ms':measure,'scope':'ordinary owner; all retained companies; shared ORM process/cache; one warmup then three reads'}))
'''
PDF_CHECK = r'''
import json
import math
import statistics
from jakh_erp import api
owner=env.ref('base.user_admin')
user=api.Environment(env.cr,owner.id,{'allowed_company_ids':owner.company_ids.ids})
project=user['project.project'].search([],limit=1)
if not project:raise RuntimeError('Retained project required')
report=user['jakh.construction.report'].create({'project_id':project.id})
results={}
for lang in ('en_US','ar_001'):
    if not user['res.lang'].search_count([('code','=',lang),('active','=',True)]):raise RuntimeError('Language not active')
    data,kind=user['ir.actions.report'].with_context(lang=lang,force_report_rendering=True)._render_qweb_pdf('jakh_operations.report_construction_control',report.ids)
    if kind!='pdf' or not data.startswith(b'%PDF-') or len(data)<1000:raise RuntimeError('Governed PDF failed')
    results[lang]={'pdf':True,'bytes':len(data)}
env.cr.rollback()
print('R19_PDF_JSON:'+json.dumps(results))
'''
HTTP_PROBE = "import json,urllib.request,socket; r=urllib.request.urlopen('http://127.0.0.1:8069/web/login',timeout=10); s=socket.create_connection(('127.0.0.1',8072),timeout=5);s.close();print(json.dumps({'login_status':r.status,'login_bytes':len(r.read()),'evented_ready':True}))"


def require_review(report,token):
    if (token!=TOKEN or report.get('token')!=TOKEN or report.get('comparison_original_matches_checkpoint') is not True
            or report.get('changed_tables')!=AUDIT_REVIEW or report.get('unchanged_table_count')!=16
            or report.get('source_archives_unchanged') is not True):
        raise RuntimeError('Record changes differ from this exact checkpoint audit review; acceptance refused')


def performance_guard(public,candidate):
    for values in (public,candidate):
        if len(values)!=3 or any(type(value) not in (int,float) or not math.isfinite(value) or value<0 for value in values):
            raise RuntimeError('Expected three finite scoped dashboard timings per source')
    before=statistics.median(public);after=statistics.median(candidate)
    # An engineering regression screen, not a service-level/capacity promise.
    limit=before+max(250,before*.5)
    if after>limit:raise RuntimeError('Native dashboard median exceeds the reviewed regression budget; inspect timing evidence before cutover')
    return {'passed':True,'public_median_ms':before,'candidate_median_ms':after,'limit_ms':limit,
            'basis':'median of three warm shared-process ORM reads; budget is baseline plus greater of 250ms or 50%; not browser/SLA evidence'}


def private_launcher_copy(source,target):
    if source.is_symlink() or not source.is_file():raise RuntimeError('Ordinary reviewed launcher source required')
    content=source.read_bytes()
    with target.open('xb') as stream:stream.write(content)
    os.chown(target,101,101);target.chmod(0o400)
    if target.read_bytes()!=content:raise RuntimeError('Private launcher copy differs')
    return target


def guard_failure_reason(text):
    # Every Hold message in this pinned guard is a literal, not a record value.
    # Forward only that finite message set or an exception class, never raw logs.
    allowed={node.args[0].value for node in ast.walk(ast.parse(Path(guard.__file__).read_text()))
             if isinstance(node,ast.Call) and isinstance(node.func,ast.Name) and node.func.id=='Hold'
             and node.args and isinstance(node.args[0],ast.Constant) and isinstance(node.args[0].value,str)}
    allowed.update({'TypeError','ValueError','KeyError','PermissionError','OperationalError','ProgrammingError',
                    'ModuleNotFoundError','ImportError','OSError','RuntimeError','AttributeError','IndexError','MemoryError'})
    for line in text.splitlines():
        prefix='PROMOTION_START_REFUSED '
        if line.startswith(prefix) and line[len(prefix):] in allowed:return line[len(prefix):]
    if 'Permission denied' in text and '/run/control/promoted_launcher.py' in text:
        return 'Private launcher file is not readable by the ERP identity'
    return None


def marker_json(raw,marker):
    matches=[line[len(marker):] for line in raw.decode(errors='replace').splitlines() if line.startswith(marker)]
    if len(matches)!=1:raise RuntimeError('Expected one bounded native check receipt')
    return json.loads(matches[0])


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--token',required=True);args=parser.parse_args()
    if os.getuid()!=0 or socket.gethostname()!='instance-20261015-185136' or args.token!=TOKEN:
        raise RuntimeError('Only root on the recorded VM may resume this exact checkpoint')
    locked_work=Path(pwd.getpwnam('jame17291').pw_dir)/'.jakh-releases'/('public-r19-recovery-'+args.token)
    if locked_work.resolve()!=locked_work or not locked_work.is_dir() or locked_work.stat().st_mode & 0o077:
        raise RuntimeError('Ordinary private checkpoint directory required')
    operation_lock=open(locked_work/'review.lock','a')
    fcntl.flock(operation_lock,fcntl.LOCK_EX | fcntl.LOCK_NB)
    # This repeats only the read-only comparison, using the cold archive. No
    # cached report is trusted as evidence that the current copy still matches.
    result=review.main(lock_held=True);require_review(result,args.token)
    work=Path(pwd.getpwnam('jame17291').pw_dir)/'.jakh-releases'/('public-r19-recovery-'+args.token)
    control=R.WORK/'readiness';control.mkdir(mode=0o700)
    R.WORK=control
    db='jakh-r19-recovery-'+args.token+'-db';net='jakh-r19-recovery-'+args.token
    app='jakh-r19-readiness-'+args.token;pdf=app+'-pdf'
    source=Path(__file__).resolve().parents[2]
    old=R.inspect(R.OLD)
    parent_path=next(Path(m['Source']) for m in old['Mounts'] if m['Destination']=='/run/control/facts.json')
    parent=json.loads(parent_path.read_text())
    old_args=old['Config']['Cmd'];old_pin=old_args[old_args.index('--facts-sha256')+1]
    if R.digest(parent_path)!=old_pin:raise RuntimeError('Original public launcher facts pin differs')
    cfg=work/'sandbox/clone.conf'
    review.require_sandbox(R.inspect(db),args.token,work/'sandbox/pg')
    for name in (app,pdf):
        exists=subprocess.run(['docker','inspect',name],capture_output=True)
        if exists.returncode==0:raise RuntimeError('An earlier readiness container exists; inspect before retry')
    bootstrap=dict(v.split('=',1) for v in R.inspect(R.DB)['Config']['Env'] if '=' in v)['POSTGRES_USER']
    started=False;app_created=False;pdf_created=False
    try:
        started=True;R.run('docker','start',db);review.ready(db,bootstrap)
        versions=json.loads(R.sql(db,bootstrap,"SELECT json_object_agg(name,latest_version) FROM ir_module_module WHERE state='installed' AND name LIKE 'jakh_%'"))
        if versions!=guard.VERSIONS:raise RuntimeError('All thirteen installed addon versions must match')
        baseline=json.loads((work/'baseline.private.json').read_text())
        fields_sql="SELECT md5(coalesce(string_agg(row_to_json(s)::text,'' ORDER BY id),'')) FROM (SELECT id,name,model,ttype FROM ir_model_fields WHERE state='manual') s"
        studio_sql="SELECT md5(coalesce(string_agg(row_to_json(s)::text,'' ORDER BY id),'')) FROM (SELECT * FROM ir_ui_view WHERE name LIKE 'jakh.designer.%' OR name LIKE 'jakh.screen.%') s"
        if R.sql(db,bootstrap,fields_sql)!=baseline['manual_fields'] or R.sql(db,bootstrap,studio_sql)!=baseline['studio_views']:
            raise RuntimeError('Studio fields or published custom view contents differ')
        tour=json.loads(R.sql(db,bootstrap,'SELECT json_object_agg(id,tour_enabled) FROM res_users'))
        if any(tour.get(uid)!=value and not (value is True and tour.get(uid) is False) for uid,value in baseline['tour'].items()):
            raise RuntimeError('Unexpected onboarding tour change')
        probe="import json,hashlib;from pathlib import Path;p=Path('/opt/jakh-runtime/runtime-manifest.json');m=json.loads(p.read_bytes());marker=Path('/var/lib/jakh-odoo/.owner-enrolled').read_bytes();print(json.dumps({'modules':m['includedModules'],'runtime_sha':hashlib.sha256(p.read_bytes()).hexdigest(),'marker_sha':hashlib.sha256(marker).hexdigest()}))"
        runtime=json.loads(R.run('docker','run','--rm','--network','none','--user','101:101','-v',str(work/'sandbox/data')+':/var/lib/jakh-odoo:ro','--entrypoint','python',R.IMAGE,'-B','-c',probe))
        facts={key:parent[key] for key in ('database','db_role','owner_uid','owner_login','company_id','company_name','currency')}
        launcher=private_launcher_copy(source/'deploy/release/public_r19_launcher.py',control/'public_r19_launcher.py')
        facts.update(schema=1,release=guard.RELEASE,candidate_image_id=R.IMAGE,runtime_manifest_sha256=runtime['runtime_sha'],
                     config_sha256=R.digest(cfg),launcher_sha256=R.digest(launcher),marker_sha256=runtime['marker_sha'],
                     db_ip=R.DB_IP,module_versions=guard.VERSIONS,required_modules=runtime['modules'])
        guard.validate_facts(facts)
        path=control/'facts.json';path.write_text(json.dumps(facts,sort_keys=True)+'\n');os.chown(path,101,101);path.chmod(0o400)
        common=['--network',net,'--add-host','db:'+R.DB_IP,*R.legacy.APP_HARDENING,'--memory','3g',
                '-v',str(cfg)+':/run/control/clone.conf:ro','-v',str(path)+':/run/control/facts.json:ro',
                '-v',str(launcher)+':/run/control/promoted_launcher.py:ro','-v',str(work/'sandbox/data')+':/var/lib/jakh-odoo']
        launcher_args=['-B','/run/control/promoted_launcher.py','check','--facts','/run/control/facts.json','--facts-sha256',R.digest(path),
              '--config','/run/control/clone.conf','--workers','2','--cron-threads','0']
        R.phase('check new public startup guard with original database role and native owner')
        try:
            checked=R.run('docker','run','--rm',*common,'--entrypoint','python',R.IMAGE,*launcher_args)
        except RuntimeError:
            logs=sorted(control.glob('operation-*.private.log'),key=lambda path:path.stat().st_mtime_ns)
            reason=guard_failure_reason(logs[-1].read_text(errors='replace')) if logs else None
            if reason:raise RuntimeError('Startup guard: '+reason) from None
            raise
        if b'JAKH_PROMOTION_START_GUARD' not in checked:raise RuntimeError('Startup guard did not return verified result')
        R.legacy.RELEASE_ROOT=control;R.legacy.SOURCE=source
        R.phase('start isolated governed PDF service and two-worker R19 HTTP')
        pdf_created=True;R.legacy.start_pdf(pdf,R.IMAGE,net)
        launcher_args[2]='serve'
        app_created=True
        R.run('docker','run','-d','--name',app,'--label','jakh.public-r19-readiness='+TOKEN,*common,
              '-e','JAKH_PDF_SERVICE_URL=http://pdf:8070/render','-e','JAKH_PDF_SERVICE_TOKEN_FILE=/run/control/pdf-token',
              '-v',str(control/'pdf-token')+':/run/control/pdf-token:ro','--entrypoint','python',R.IMAGE,*launcher_args)
        http=None
        deadline=time.monotonic()+180
        while time.monotonic()<deadline:
            try:
                raw=R.run('docker','exec',app,'python','-B','-c',HTTP_PROBE,timeout=20)
                http=json.loads(raw)
                if http.get('login_status')==200 and http.get('login_bytes',0)>1000 and http.get('evented_ready') is True:break
            except RuntimeError:pass
            time.sleep(2)
        else:raise RuntimeError('Guarded HTTP/evented readiness failed')
        def shell(name,code,marker):
            return marker_json(R.run('docker','exec','-i','--user','101:101',name,'python','-B','-m','jakh_erp','shell',
                                    '-c','/run/control/clone.conf','--no-http',input=code.encode(),timeout=600),marker)
        R.phase('compile native owner forms and compare scoped native dashboard timings')
        native=shell(app,NATIVE_CHECK,'R19_NATIVE_JSON:')
        public=shell(R.OLD,NATIVE_CHECK,'R19_NATIVE_JSON:')
        timings={'public_r14':public,'candidate_r19':native}
        (control/'native-timings.private.json').write_text(json.dumps(timings,indent=2)+'\n')
        speed=performance_guard(public['dashboard_ms'],native['dashboard_ms'])
        R.phase('render governed English and Arabic construction reports through isolated PDF service')
        pdfs=shell(app,PDF_CHECK,'R19_PDF_JSON:')
        if not R.legacy.pdf_refuses_without_token(app):raise RuntimeError('PDF service did not reject unauthenticated render')
        receipt={'stage':'r19-original-role-candidate-readiness','passed':True,'token':TOKEN,'image':R.IMAGE,
                 'reviewed_changes':AUDIT_REVIEW,'other_original_business_fields_unchanged':True,
                 'studio_manual_fields_and_published_views_unchanged':True,'new_public_guard_verified':True,
                 'native_owner_forms':native['native_owner_forms'],'http':http,'governed_pdfs':pdfs,
                 'pdf_refuses_without_token':True,'native_dashboard_timing':timings,'native_performance_guard':speed,
                 'browser_acceptance_completed':False,'existing_owner_password_login_tested':False,'public_cutover_performed':False,'public_services_changed':False}
        (control/'candidate-readiness.private.json').write_text(json.dumps(receipt,indent=2)+'\n')
    finally:
        try:
            try:
                if app_created:
                    info=R.inspect(app)
                    if info['Config'].get('Labels',{}).get('jakh.public-r19-readiness')!=TOKEN:
                        raise RuntimeError('Readiness app cleanup identity differs')
                    R.run('docker','rm','-f',app)
            finally:
                if pdf_created:
                    info=R.inspect(pdf)
                    tokens=[m.get('Source') for m in info.get('Mounts',[]) if m.get('Destination')=='/run/control/pdf-token']
                    if info['Image']!=R.IMAGE or tokens!=[str(control/'pdf-token')]:
                        raise RuntimeError('Readiness PDF cleanup identity differs')
                    R.run('docker','rm','-f',pdf)
        finally:
            if started:R.run('docker','stop','--time','30',db)
    print(json.dumps(receipt,indent=2),flush=True)


if __name__=='__main__':
    def terminate(_signum,_frame): raise KeyboardInterrupt('Candidate check interrupted')
    signal.signal(signal.SIGTERM,terminate)
    try:main()
    except (Exception,KeyboardInterrupt) as error:
        print(json.dumps(R.failure_report(error),indent=2),flush=True)
        R.phase('CANDIDATE CHECK STOPPED: '+(str(error) if isinstance(error,RuntimeError) else type(error).__name__))
        raise SystemExit(1)
