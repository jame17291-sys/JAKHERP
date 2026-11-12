"""Consistent final private backup of the marked demo; never publish this state."""
from pathlib import Path
import sys, socket, configparser, subprocess, shutil, os, json, hashlib
import psycopg2
BASE=Path('/Users/jameelkhabaze/Documents/Codex/JAKH-ERP/wt-continuity-base')
WORK=Path('/Users/jameelkhabaze/Documents/Codex/2026-11-03/reg/work')
sys.path.insert(0,str(BASE/'scripts'));import native_staging as s
cfg=s.settings(BASE/'work/cup');c=cfg['customers']['a']
try:
    with socket.create_connection(('127.0.0.1',c['httpPort']),timeout=1):raise RuntimeError('Stop preview for consistent final backup')
except ConnectionRefusedError:pass
p=configparser.ConfigParser(interpolation=None);p.read(c['config']);o=p['options']
conn=psycopg2.connect(host='127.0.0.1',port=o['db_port'],user=o['db_user'],password=o['db_password'],dbname=c['database'])
with conn.cursor() as cr:
    cr.execute("SELECT value FROM ir_config_parameter WHERE key='jakh_branding.demonstration_database'")
    assert cr.fetchone()==('True',)
conn.close()
dest=WORK/'sample-preview-before-v2';dest.mkdir(mode=0o700,exist_ok=False)
env=s.environment(cfg);env['DYLD_LIBRARY_PATH']=str(Path(cfg['postgres'])/'lib');env['PGPASSWORD']=o['db_password']
subprocess.run([str(Path(cfg['postgres'])/'bin/pg_dump'),'-h','127.0.0.1','-p',o['db_port'],'-U',o['db_user'],
    '-Fc','-f',str(dest/'database.dump'),c['database']],env=env,check=True)
shutil.copytree(Path(o['data_dir'])/'filestore'/c['database'],dest/'filestore')
for path in dest.rglob('*'):
    assert not path.is_symlink()
    os.chmod(path,0o700 if path.is_dir() else 0o600)
with (dest/'archive-index.txt').open('w') as stream:
    subprocess.run([str(Path(cfg['postgres'])/'bin/pg_restore'),'--list',str(dest/'database.dump')],env=env,stdout=stream,check=True)
entries=[{'path':str(f.relative_to(dest/'filestore')),'bytes':f.stat().st_size,'sha256':hashlib.sha256(f.read_bytes()).hexdigest()}
    for f in sorted((dest/'filestore').rglob('*')) if f.is_file()]
report={'kind':'local private current demo backup','database_sha256':hashlib.sha256((dest/'database.dump').read_bytes()).hexdigest(),
    'attachment_files':len(entries),'attachment_bytes':sum(e['bytes'] for e in entries),'files':entries,
    'source_git_base':subprocess.check_output(['git','rev-parse','HEAD'],cwd=BASE.parent/'erp',text=True).strip(),
    'source_status':'ecosystem source changes pending final commit; see source handover and completion receipt'}
(dest/'manifest.json').write_text(json.dumps(report,indent=2)+'\n')
for path in dest.glob('*'):
    if path.is_file():path.chmod(0o600)
print(json.dumps({k:v for k,v in report.items() if k not in {'files','source_git_base','source_status'}},indent=2))
