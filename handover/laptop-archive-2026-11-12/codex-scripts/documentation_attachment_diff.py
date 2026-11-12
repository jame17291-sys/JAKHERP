"""Offline upgrade of the marked retained preview; no practice-data reset."""
from pathlib import Path
import sys,json,subprocess,os,hashlib
ERP=Path('/Users/jameelkhabaze/Documents/Codex/JAKH-ERP/erp');BASE=ERP.parent/'wt-continuity-base';WORK=Path('/Users/jameelkhabaze/Documents/Codex/2026-11-03/reg/work')
cfg=json.loads((BASE/'work/cup/staging.json').read_text());c=cfg['customers']['a']
import odoo
from odoo import api
from odoo.modules.registry import Registry
odoo.tools.config.parse_config(['-c',c['config'],'--no-http'],setup_logging=True)
def snapshot():
 with Registry(c['database']).cursor() as cr:
  env=api.Environment(cr,1,{})
  assert env['ir.config_parameter'].get_bool('jakh_branding.demonstration_database')
  result={}
  tables=['jakh_project_control_entry','account_move','account_move_line','purchase_order','stock_picking','hr_expense','jakh_training_assignment','jakh_project_contract','jakh_payment_certificate','res_groups_users_rel']
  from psycopg2 import sql
  for table in tables:
   cr.execute(sql.SQL('SELECT to_jsonb(t)::text FROM {} t ORDER BY to_jsonb(t)::text').format(sql.Identifier(table)));rows=cr.fetchall()
   result[table]={'rows':len(rows),'sha256':hashlib.sha256(json.dumps(rows).encode()).hexdigest()}
  cr.execute("SELECT to_jsonb(t)::text FROM ir_attachment t WHERE NOT (public IS TRUE AND COALESCE(url,'') LIKE '/web/assets/%%' AND COALESCE(res_model,'')='ir.ui.view' AND COALESCE(res_id,-1)=0 AND COALESCE(create_uid,-1)=1) ORDER BY id");rows=cr.fetchall()
  result['business_attachments']={'rows':len(rows),'sha256':hashlib.sha256(json.dumps(rows).encode()).hexdigest()}
  return result


p=__import__('configparser').ConfigParser(interpolation=None);p.read(c['config']);o=p['options']
env=dict(os.environ,DYLD_LIBRARY_PATH=str(ERP.parent/'.local-tools/postgresql/lib'))
dump=subprocess.check_output([str(ERP.parent/'.local-tools/postgresql/bin/pg_restore'),'--data-only','--table=ir_attachment','--file=-',str(WORK/'documentation-preview-before/database.dump')],env=env,text=True)
import re,csv,io,psycopg2
match=re.search(r'COPY public.ir_attachment \((.*?)\) FROM stdin;\n(.*?)\n\\\.',dump,re.S);assert match
cols=[s.strip() for s in match[1].split(',')]
def unescape(v):
 if v==r'\N':return None
 return re.sub(r'\\([\\ntbrfv])',lambda m:{'n':'\n','t':'\t','r':'\r','b':'\b','f':'\f','v':'\v','\\':'\\'}[m[1]],v)
old={int(row[0]):dict(zip(cols,[unescape(v) for v in row])) for row in (line.split('\t') for line in match[2].splitlines())}
conn=psycopg2.connect(host='127.0.0.1',port=o['db_port'],user=o['db_user'],password=o['db_password'],dbname=c['database'])
with conn.cursor() as cr:
 cr.execute('SELECT row_to_json(t) FROM ir_attachment t ORDER BY id');now={r[0]['id']:r[0] for r in cr.fetchall()}
changes=[]
for ident in old.keys() & now.keys():
 fields=[]
 for k,v in old[ident].items():
  n=now[ident][k]
  if isinstance(n,bool):n='t' if n else 'f'
  elif n is not None:n=str(n)
  if k in {'create_date','write_date'} and v and n:
   from datetime import datetime
   v=datetime.fromisoformat(v).isoformat();n=datetime.fromisoformat(n).isoformat()
  if v!=n:fields.append(k)
 if fields:
  changes.append({'id':ident,'changed_fields':fields,'res_model':now[ident]['res_model'],'res_id':now[ident]['res_id'],'is_public':now[ident]['public'],'same_binary_checksum':old[ident]['checksum']==now[ident]['checksum']})
(WORK/'documentation-attachment-diff.json').write_text(json.dumps(changes,indent=2))
print(json.dumps(changes,indent=2))
