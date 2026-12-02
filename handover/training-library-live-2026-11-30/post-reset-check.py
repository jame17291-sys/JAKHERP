"""Read-only check after the nightly demo reset (training library release, 30 Nov 2026).

Runs on the JAKH VM as root (sent from Cloud Shell; see README). It only reads: reset receipts and the
golden pointer, the running ERP and OPS containers, four SELECT queries and the ERP log. It changes nothing
and does not trigger the scheduler. Every result is one "CHECK <name> <json>" line to paste back.
"""
import datetime
import json
import re
import runpy
import socket
import subprocess

assert socket.gethostname() == 'instance-20261015-185136', 'Run this on the JAKH VM only'
TOOL = '/opt/jakh-demo-reset/demo_reset.py'
R = runpy.run_path(TOOL)  # the installed reset tool; only its read functions are used below
STATE = R['STATE']


def show(label, value):
    print('CHECK %s %s' % (label, json.dumps(value, default=str, ensure_ascii=False)[:2500]), flush=True)


def utc(ts):
    return datetime.datetime.fromtimestamp(ts, datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def sh(*args):
    try:
        result = subprocess.run(args, capture_output=True, text=True, timeout=120)
    except (OSError, subprocess.TimeoutExpired) as error:
        return 'ERROR: %s' % error
    return (result.stdout + result.stderr).strip()


def safe(fn, *args):
    try:
        return fn(*args)
    except BaseException as error:  # the tool's require() raises SystemExit-style errors too
        return 'ERROR: %s' % str(error)[:500]


show('now_utc', utc(datetime.datetime.now().timestamp()))

# 1. The nightly reset (02:00 Dubai = 22:00 UTC) and the golden copy it restores
show('reset_service', sh('systemctl', 'show', 'jakh-demo-reset.service', '-p',
                         'ActiveState,Result,ExecMainStartTimestamp,ExecMainExitTimestamp'))
show('reset_timer', sh('systemctl', 'list-timers', 'jakh-demo-reset.timer', '--all', '--no-pager'))
for name in ('reset', 'reset-refused', 'reset-failed'):
    path = STATE / ('%s.receipt.json' % name)
    show('receipt_' + name, {'written': utc(path.stat().st_mtime), 'body': json.loads(path.read_text())}
         if path.is_file() else None)
pointer = safe(R['golden_pointer'])
show('golden_pointer', pointer)

# 2. What is running now
cfg = R['config']()
app = safe(R['demo_app'], cfg)
erp = safe(R['erp_identity'], app)
show('erp', erp)
show('golden_matches_erp', safe(lambda: R['golden_mismatch'](pointer, erp) or 'yes'))
show('ops', sh('docker', 'inspect', 'jakh-crm-live', '--format', '{{.Image}} {{.State.Status}} since {{.State.StartedAt}}'))
show('database', {'container': cfg['db_container'], 'database': cfg['database']})
show('disk', sh('df', '-h', '/'))


# 3. Scheduled rule 2 "Plan the handover before a project ends" (cron 98, server action 1034): SELECT only
def q(sql):
    return safe(R['psql'], cfg, sql)


show('cron_98', q("select json_build_object('name',cron_name,'active',active,'lastcall',lastcall,'nextcall',nextcall,"
                  "'every',interval_number||' '||interval_type,'failure_count',failure_count,"
                  "'first_failure',first_failure_date,'user_id',user_id,'action_id',ir_actions_server_id) "
                  "from ir_cron where id = 98"))
show('rule_2', q("select json_build_object('enabled',j->'enabled','last_run',j->'last_run','last_error',j->'last_error',"
                 "'failure_code',j->'failure_code','owner_id',j->'owner_id','company_id',j->'company_id','cron_id',j->'cron_id') "
                 "from (select to_jsonb(a) j from jakh_designer_automation a where id = 2) s"))
show('action_1034_groups', q("select coalesce(string_agg(coalesce(d.module||'.'||d.name, g.id::text), ','), 'none') "
                             "from ir_act_server_group_rel r join res_groups g on g.id = r.gid "
                             "left join ir_model_data d on d.model = 'res.groups' and d.res_id = g.id where r.act_id = 1034"))
show('rule_2_receipts_24h', q("select coalesce(json_agg(json_build_object('status',status,'count',n)),'[]') from "
                              "(select status, count(*) n from jakh_designer_automation_receipt "
                              "where rule_id = 2 and create_date > now() - interval '24 hours' group by status) s"))
show('other_scheduled_rules', q("select coalesce(json_agg(json_build_object('rule',a.id,'cron',c.id,'cron_active',c.active,"
                                "'failures',c.failure_count,'action_groups',(select count(*) from ir_act_server_group_rel r "
                                "where r.act_id = c.ir_actions_server_id)) order by a.id),'[]') "
                                "from jakh_designer_automation a join ir_cron c on c.id = a.cron_id where a.id <> 2"))

# 4. The ERP log for the last 12 hours (covers the 22:00 UTC reset): permission errors and this job's lines
if isinstance(app, str) and not app.startswith('ERROR'):
    log = sh('docker', 'logs', '--since', '12h', app).splitlines()
    access = [line for line in log if 'AccessError' in line or 'access error' in line.lower()]
    job = [line for line in log if re.search(r'Job #98\b|#1034\b|Plan the handover', line)]
    show('log_access_errors_12h', {'count': len(access), 'last': [line[:300] for line in access[-3:]]})
    show('log_rule_2_job_12h', {'count': len(job), 'last': [line[:300] for line in job[-5:]]})
print('CHECK done', flush=True)
