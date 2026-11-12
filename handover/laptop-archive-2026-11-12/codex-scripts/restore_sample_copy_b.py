from pathlib import Path
import sys,json,configparser,subprocess,shutil,os
ERP=Path('/Users/jameelkhabaze/Documents/Codex/JAKH-ERP/erp');sys.path.insert(0,str(ERP/'scripts'));import native_staging as s
cfg=s.settings(ERP/'work/sample1'); c=cfg['customers']['b']
p=configparser.ConfigParser(interpolation=None);p.read(c['config']);o=p['options']
env=s.environment(cfg);env['PGPASSWORD']=o['db_password'];env['DYLD_LIBRARY_PATH']=str(Path(cfg['postgres'])/'lib')
bak=Path('/Users/jameelkhabaze/Documents/Codex/2026-11-03/reg/work/sample-preview-before-v2')
subprocess.run([str(Path(cfg['postgres'])/'bin/pg_restore'),'-h','127.0.0.1','-p',o['db_port'],'-U',o['db_user'],'--no-owner','--no-acl','--exit-on-error','-d',c['database'],str(bak/'database.dump')],env=env,check=True)
shutil.copytree(bak/'filestore',Path(o['data_dir'])/'filestore'/c['database'])
print('Restored database and matching filestore to new isolated rehearsal cluster; no enrollment marker altered.')
