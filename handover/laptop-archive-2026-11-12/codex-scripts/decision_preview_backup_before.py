from pathlib import Path
import configparser, hashlib, json, os, shutil, socket, subprocess, sys
import psutil, psycopg2

ERP=Path('/Users/jameelkhabaze/Documents/Codex/JAKH-ERP/erp')
BASE=ERP.parent/'wt-continuity-base'
DEST=Path('/Users/jameelkhabaze/Documents/Codex/2026-11-03/reg/work/decision-preview-before')
cfg=json.loads((BASE/'work/cup/staging.json').read_text())
assert cfg['marker']=='jakh-isolated-native-staging-v1'
c=cfg['customers']['a']
parser=configparser.ConfigParser(interpolation=None);parser.read(c['config']);o=parser['options']
process=psutil.Process(65796)
assert c['config'] in process.cmdline()
assert any(connection.status=='LISTEN' and connection.laddr.port==10330 for connection in process.connections(kind='inet'))
original_args, original_env, original_cwd = process.cmdline(), process.environ(), process.cwd()
assert c['httpPort']==10330
os.umask(0o077)
DEST.mkdir(mode=0o700,exist_ok=False)
process.terminate();process.wait(timeout=30)
try:
    try:
        with socket.create_connection(('127.0.0.1',10330),timeout=1):raise RuntimeError('Preview still listening')
    except ConnectionRefusedError:pass
    conn=psycopg2.connect(host=o['db_host'],port=o['db_port'],user=o['db_user'],password=o['db_password'],dbname=c['database'])
    with conn,conn.cursor() as cr:
        cr.execute("SELECT value FROM ir_config_parameter WHERE key='jakh_branding.demonstration_database'")
        assert cr.fetchone()==('True',)
        cr.execute("SELECT count(*), max(id), md5(coalesce(string_agg(id::text||':'||state||':'||amount_total_signed::text, ',' ORDER BY id),'')) FROM account_move")
        moves=cr.fetchone()
        cr.execute("SELECT count(*), max(id), md5(coalesce(string_agg(id::text||':'||move_id::text||':'||balance::text, ',' ORDER BY id),'')) FROM account_move_line")
        lines=cr.fetchone()
    conn.close()
    pg=Path(cfg['postgres'])/'bin'
    env=dict(os.environ,PGPASSWORD=o['db_password'],DYLD_LIBRARY_PATH=str(Path(cfg['postgres'])/'lib'))
    subprocess.run([str(pg/'pg_dump'),'-h',o['db_host'],'-p',o['db_port'],'-U',o['db_user'],'-Fc','-f',str(DEST/'database.dump'),c['database']],env=env,check=True)
    data=Path(o['data_dir'])
    assert not data.is_symlink() and not any(p.is_symlink() for p in data.rglob('*'))
    shutil.copytree(data,DEST/'application-data')
    shutil.copy2(c['config'],DEST/'runtime.private.conf')
    shutil.copy2(BASE/'work/cup/staging.json',DEST/'staging.private.json')
    owner=Path(c['ownerPasswordFile'])
    if owner.is_file():shutil.copy2(owner,DEST/'owner-bootstrap.private')
    with (DEST/'archive-index.private.txt').open('w') as stream:
        subprocess.run([str(pg/'pg_restore'),'--list',str(DEST/'database.dump')],env=env,stdout=stream,check=True)
    manifest={'stage':'local-preview-before-project-workspace','database_sha256':hashlib.sha256((DEST/'database.dump').read_bytes()).hexdigest(),
        'application_files':[{'path':str(p.relative_to(DEST/'application-data')),'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in (DEST/'application-data').rglob('*') if p.is_file()],
        'original_moves':{'count':moves[0],'max_id':moves[1],'fingerprint':moves[2]},
        'original_journal_lines':{'count':lines[0],'max_id':lines[1],'fingerprint':lines[2]},
        'original_source':cfg['source'],'original_runtime':cfg.get('activeRuntime')}
    (DEST/'manifest.private.json').write_text(json.dumps(manifest,indent=2)+'\n')
    for p in DEST.rglob('*'):p.chmod(0o700 if p.is_dir() else 0o600)
    print(json.dumps({'backup_verified':True,'preview_stopped':True,'application_files':len(manifest['application_files']),
        'original_moves':moves[0],'original_journal_lines':lines[0]},indent=2))
except Exception:
    with (DEST/'recovery.private.log').open('ab') as recovery:
        subprocess.Popen(original_args,cwd=original_cwd,env=original_env,stdout=recovery,stderr=subprocess.STDOUT)
    raise
