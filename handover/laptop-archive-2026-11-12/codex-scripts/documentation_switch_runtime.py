from pathlib import Path
import sys,json,configparser,io,secrets,os,socket,hashlib
import psycopg2
ERP=Path('/Users/jameelkhabaze/Documents/Codex/JAKH-ERP/erp');BASE=ERP.parent/'wt-continuity-base'
sys.path.insert(0,str(ERP/'scripts'));import native_staging as s
root=Path(sys.argv[1]).resolve();runtime=Path(sys.argv[2]).resolve()
assert root in {(ERP/'work/documentation-acceptance').resolve(),(BASE/'work/cup').resolve()}
cfg=json.loads((root/'staging.json').read_text());assert cfg['marker']==s.MARKER and cfg['root']==str(root)
installed=set();original={}
for key,c in cfg['customers'].items():
 try:
  with socket.create_connection(('127.0.0.1',c['httpPort']),timeout=1):raise RuntimeError('Stop HTTP before selecting source')
 except ConnectionRefusedError:pass
 p=configparser.ConfigParser(interpolation=None);p.read(c['config']);o=p['options']
 with psycopg2.connect(host=o['db_host'],port=o['db_port'],user=o['db_user'],password=o['db_password'],dbname=c['database']) as conn,conn.cursor() as cr:
  if c['initialized']:
   cr.execute("SELECT name FROM ir_module_module WHERE state='installed'");installed.update(r[0] for r in cr.fetchall())
  else:
   cr.execute("SELECT count(*) FROM information_schema.tables WHERE table_schema='public'");assert cr.fetchone()[0]==0
 original[key]=p
s.validate_runtime(runtime,sorted(installed))
from regenerate_rtl_assets import compiler_health
candidate=dict(cfg,source=str(runtime/'vendor'),rtlcssBin=str(ERP.parent/'.local-tools/rtlcss/node_modules/.bin'))
compiler_health(candidate)
previous={'source':cfg['source'],'configs':{k:v['config'] for k,v in cfg['customers'].items()},**{k:cfg[k] for k in ['activeRuntime','runtimeRollback','rtlcssBin','rtlcssReady'] if k in cfg}}
for key,p in original.items():
 p['options']['addons_path']=str(runtime/'vendor/jakh_erp/addons')+','+str(runtime/'addons')
 out=io.StringIO();p.write(out);dest=root/('customer-'+key+'-documentation-'+secrets.token_hex(6)+'.conf');s.write_private(dest,out.getvalue());cfg['customers'][key]['config']=str(dest)
cfg.update(source=candidate['source'],activeRuntime=str(runtime),runtimeRollback=previous,rtlcssBin=candidate['rtlcssBin'],rtlcssReady=True)
temp=root/('documentation-'+secrets.token_hex(6)+'.json');s.write_private(temp,json.dumps(cfg,indent=2)+'\n');os.replace(temp,root/'staging.json')
print('Verified runtime selected offline; original configurations retained; no database rows changed.')
