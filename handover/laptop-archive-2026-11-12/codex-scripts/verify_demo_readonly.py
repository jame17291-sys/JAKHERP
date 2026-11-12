import json,configparser,sys
from pathlib import Path
from decimal import Decimal
import psycopg2
BASE=Path('/Users/jameelkhabaze/Documents/Codex/JAKH-ERP/wt-continuity-base')
sys.path.insert(0,str(BASE/'scripts'))
import native_staging
cfg=native_staging.settings(BASE/'work/cup');c=cfg['customers']['a']
p=configparser.ConfigParser(interpolation=None);p.read(c['config']);o=p['options']
assert o['http_interface']=='127.0.0.1' and cfg['pgPort']==19306
connection=psycopg2.connect(host='127.0.0.1',port=cfg['pgPort'],dbname=c['database'],user=c['role'],password=o['db_password'])
connection.set_session(readonly=True,autocommit=False)
receipt={'mode':'read-only; retained fictional local demo','production_changed':False}
with connection.cursor() as cr:
 cr.execute("SELECT id FROM res_company WHERE name=%s",['JAKH Demo Contracting LLC']);company=cr.fetchone()[0]
 cr.execute('SELECT id,to_jsonb(t) FROM jakh_project_control_entry t ORDER BY id')
 current={str(i):r for i,r in cr.fetchall()}
 old=json.loads(Path('/Users/jameelkhabaze/Documents/Codex/2026-11-03/reg/work/upgrade-before.json').read_text())['ledger']
 changed=[i for i,row in old.items() if i not in current or any(current[i].get(k)!=v for k,v in row.items())]
 assert not changed,'Original ledger facts changed'
 receipt['original_ledger_rows_preserved']=len(old);receipt['ledger_rows_current']=len(current)
 cr.execute("SELECT count(*) FROM account_move WHERE company_id=%s AND state='posted'",[company]);receipt['posted_journals_checked']=cr.fetchone()[0]
 cr.execute("SELECT m.id FROM account_move m JOIN account_move_line l ON l.move_id=m.id WHERE m.company_id=%s AND m.state='posted' GROUP BY m.id HAVING abs(sum(l.balance))>0.01",[company])
 receipt['unbalanced_posted_journals']=len(cr.fetchall());assert receipt['unbalanced_posted_journals']==0
 cr.execute("SELECT count(*) FROM jakh_site_resource r JOIN maintenance_equipment e ON e.id=r.equipment_id WHERE r.company_id=%s AND e.serial_no=%s",[company,'JSD-PL-EXAMPLE'])
 receipt['registered_example_machines']=cr.fetchone()[0];assert receipt['registered_example_machines']==1
 cr.execute('SELECT SUM(actual_cost),SUM(revised_budget),SUM(billed_revenue) FROM jakh_project_control_report_line WHERE wizard_id=1')
 actual,budget,billed=cr.fetchone();assert actual is not None
 cr.execute("SELECT COALESCE(SUM(amount),0) FROM jakh_project_control_entry WHERE project_id=6 AND entry_type='actual_cost'")
 ledger_actual=cr.fetchone()[0]
 assert abs(actual-ledger_actual)<Decimal('.01')
 receipt['palm_crest_cvr']={'actual_cost':str(actual),'revised_budget':str(budget),'billed_revenue':str(billed),'ledger_actual':str(ledger_actual),'actual_reconciles':True}
connection.rollback();connection.close()
output=Path('/Users/jameelkhabaze/Documents/Codex/2026-11-03/reg/outputs/JAKH-walkthrough/Demo-integrity-check.json')
output.write_text(json.dumps(receipt,indent=2));print(json.dumps(receipt))
