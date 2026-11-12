from pathlib import Path
import sys,subprocess,json,hashlib,os,socket
BASE=Path('/Users/jameelkhabaze/Documents/Codex/JAKH-ERP/wt-continuity-base');ERP=BASE.parent/'erp';WORK=Path('/Users/jameelkhabaze/Documents/Codex/2026-11-03/reg/work')
sys.path.insert(0,str(BASE/'scripts'));import native_staging as s
cfg=s.settings(BASE/'work/cup');c=cfg['customers']['a']
try:
 with socket.create_connection(('127.0.0.1',10330),timeout=1):raise RuntimeError('Preview must be stopped before offline update')
except ConnectionRefusedError:pass
import configparser
p=configparser.ConfigParser(interpolation=None);p.read(c['config']);opts=p['options']
env=s.environment(cfg);env['PGPASSWORD']=opts['db_password']
backup=WORK/'design-preview-before.dump'
if not backup.exists():
 subprocess.run([str(Path(cfg['postgres'])/'bin/pg_dump'),'-h','127.0.0.1','-p',opts['db_port'],'-U',opts['db_user'],'-Fc','-f',str(backup),c['database']],env=env,check=True)
 os.chmod(backup,0o600)
import psycopg2
conn=psycopg2.connect(host='127.0.0.1',port=opts['db_port'],user=opts['db_user'],password=opts['db_password'],dbname=c['database'])
def facts():
 with conn.cursor() as cr:
  cr.execute("SELECT value FROM ir_config_parameter WHERE key='jakh_branding.demonstration_database'");assert cr.fetchone()[0]=='True'
  result={}
  for table in ['jakh_project_control_entry','account_move','account_move_line']:
   cr.execute('SELECT to_jsonb(t)::text FROM '+table+' t ORDER BY id');rows=cr.fetchall()
   result[table]={'rows':len(rows),'sha256':hashlib.sha256(json.dumps(rows).encode()).hexdigest()}
  conn.rollback();return result
before=facts();(WORK/'design-integrity-before.json').write_text(json.dumps(before,indent=2))
s.offline_odoo(cfg,c,['--addons-path',str(Path(cfg['source'])/'odoo/addons')+','+str(ERP/'addons'),'-u','jakh_core,jakh_operations,jakh_branding','--i18n-overwrite'],'design-upgrade-a')
after=facts();assert before==after,(before,after)
(WORK/'design-integrity-after.json').write_text(json.dumps({'unchanged':before==after,'tables':after},indent=2))
print('Preview upgraded; project-control ledger and all accounting rows match the pre-update hashes.')
