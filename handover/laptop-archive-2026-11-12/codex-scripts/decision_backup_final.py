from pathlib import Path
import configparser,hashlib,json,os,shutil,socket,subprocess
import psycopg2
ERP=Path('/Users/jameelkhabaze/Documents/Codex/JAKH-ERP/erp');BASE=ERP.parent/'wt-continuity-base';DEST=Path('/Users/jameelkhabaze/Documents/Codex/2026-11-03/reg/work/decision-preview-after-v10')
cfg=json.loads((BASE/'work/cup/staging.json').read_text());c=cfg['customers']['a'];assert cfg['marker']=='jakh-isolated-native-staging-v1'
try:
 with socket.create_connection(('127.0.0.1',c['httpPort']),timeout=1):raise RuntimeError('Stop preview before backup')
except ConnectionRefusedError:pass
p=configparser.ConfigParser(interpolation=None);p.read(c['config']);o=p['options'];os.umask(0o077);DEST.mkdir(mode=0o700,exist_ok=False)
data=Path(o['data_dir'])
with psycopg2.connect(host=o['db_host'],port=o['db_port'],user=o['db_user'],password=o['db_password'],dbname=c['database']) as conn,conn.cursor() as cr:
 cr.execute("SELECT value FROM ir_config_parameter WHERE key='jakh_branding.demonstration_database'");assert cr.fetchone()==('True',)
 cr.execute('SELECT store_fname,checksum FROM ir_attachment WHERE store_fname IS NOT NULL');refs=cr.fetchall()
 for name,checksum in refs:
  path=data/'filestore'/c['database']/name;assert path.is_relative_to(data/'filestore'/c['database']);assert hashlib.sha1(path.read_bytes()).hexdigest()==checksum
pg=Path(cfg['postgres'])/'bin';env=dict(os.environ,PGPASSWORD=o['db_password'],DYLD_LIBRARY_PATH=str(Path(cfg['postgres'])/'lib'))
subprocess.run([str(pg/'pg_dump'),'-h',o['db_host'],'-p',o['db_port'],'-U',o['db_user'],'-Fc','-f',str(DEST/'database.dump'),c['database']],env=env,check=True)
assert not any(x.is_symlink() for x in data.rglob('*'));shutil.copytree(data,DEST/'application-data')
for source,name in [(Path(c['config']),'runtime.private.conf'),(BASE/'work/cup/staging.json','staging.private.json'),(Path(c['ownerPasswordFile']),'owner-bootstrap.private')]:shutil.copy2(source,DEST/name)
with (DEST/'archive-index.private.txt').open('w') as stream:subprocess.run([str(pg/'pg_restore'),'--list',str(DEST/'database.dump')],env=env,stdout=stream,check=True)
files=[{'path':str(x.relative_to(DEST/'application-data')),'sha256':hashlib.sha256(x.read_bytes()).hexdigest(),'bytes':x.stat().st_size} for x in (DEST/'application-data').rglob('*') if x.is_file()]
manifest={'stage':'project-decisions-preview-after','database_sha256':hashlib.sha256((DEST/'database.dump').read_bytes()).hexdigest(),'application_files':files,'attachment_references_verified':len(refs),'runtime':cfg['activeRuntime'],'runtime_manifest_sha256':hashlib.sha256((Path(cfg['activeRuntime'])/'runtime-manifest.json').read_bytes()).hexdigest(),'restore_rehearsal':'not performed for this new local archive; archive index and all attachment references verified'}
(DEST/'manifest.private.json').write_text(json.dumps(manifest,indent=2)+'\n')
for x in DEST.rglob('*'):x.chmod(0o700 if x.is_dir() else 0o600)
print(json.dumps({'matched_backup':True,'attachment_references_verified':len(refs),'application_files':len(files)}))
