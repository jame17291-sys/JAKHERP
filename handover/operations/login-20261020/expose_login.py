"""Expose the tested login-only candidate on the existing ERP route."""
import hashlib,http.client,json,os,subprocess,time,traceback,urllib.request
from pathlib import Path
ROOT=Path('/home/jame17291/.jakh-releases/login-option1-20261020-r4-final-runtime')
IMAGE='sha256:fbbbd25b2c0680ece15224af83a5c52d76db000da557c47c5d3e340ecda19b88'
RECEIPT='344ad9c342673b69ddacec0129d4428c85c6a1acb91244500e87a37f7c38987f'
OLD='jakh-access-presets-r1-erp-a4-live'
OLDID='2933afaaa5ef817d5d9bdb366c3cb6465ec4f75f1d8d4f908a6f925b37246d53'
DB='jakh-access-presets-r1-a4-working-db'
DBID='1bdf082e639caef5d144a6aacdb4c7d41363c70fba55fe12863b5952b5d4abfe'
CANDIDATE='jakh-login-r4-final-candidate'
LIVE='jakh-login-option1-r4-live'
NET='jakh-access-presets-r1-a4-working-net'
GATEWAY='jakh-public-gateway-1'
GATEWAYID='90ded121aaa00b33522bfc23ad44c3d9a82bec8ee4a580bed2feb1f4e4cacd07'
GUARD=Path('/home/jame17291/.jakh-releases/login-option1-20261020-r4-operator-a3/promoted_launcher.py')
GUARDSHA='b787d0463543dfed726276b3a5387a6b41b0fb5f94968165b537488fbc3cd056'

def sha(b):return hashlib.sha256(b).hexdigest()
def inspect(name):return json.loads(subprocess.check_output(['docker','inspect',name]))[0]
def run(*args):return subprocess.run(['docker',*args],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
def save(path,data):
    b=(json.dumps(data,sort_keys=True,indent=2)+'\n').encode()
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
    with os.fdopen(fd,'wb') as f:f.write(b);f.flush();os.fsync(f.fileno())
    return sha(b)
def healthy(host):
    for _ in range(60):
        c=http.client.HTTPConnection(host,8069,timeout=3)
        try:
            c.request('GET','/web/login',headers={'Host':'jakh.net','X-Forwarded-Proto':'https'})
            r=c.getresponse();b=r.read(1024*1024)
            if r.status==200 and b'csrf_token' in b and b'PROJECT COMMAND CENTRE' in b:return
        except (OSError,http.client.HTTPException):pass
        finally:c.close()
        time.sleep(1)
    raise RuntimeError('Candidate health failed; no automatic data rollback permitted')

def main():
    assert os.getuid()==0
    raw=(ROOT/'prepared-receipt.private.json').read_bytes();assert sha(raw)==RECEIPT
    r=json.loads(raw);assert r['same_business_database'] and r['public_route_changed'] is False
    assert r['candidate_image_id']==IMAGE and r['source_app_id']==OLDID and r['source_db_id']==DBID
    old=inspect(OLD);db=inspect(DB);candidate=inspect(CANDIDATE);gateway=inspect(GATEWAY)
    assert old['Id']==OLDID and not old['State']['Running'] and db['Id']==DBID and db['State']['Running']
    assert candidate['Id']==r['candidate_id'] and candidate['Image']==IMAGE and candidate['State']['Running']
    assert set(candidate['NetworkSettings']['Networks'])=={NET}
    assert gateway['Id']==GATEWAYID and gateway['State']['Running']
    assert 'deploy_private' in old['NetworkSettings']['Networks'] and 'app' in old['NetworkSettings']['Networks']['deploy_private']['Aliases']
    assert sha(GUARD.read_bytes())==GUARDSHA
    cfg=Path(r['config_path']);facts=Path(r['facts_path']);assert sha(cfg.read_bytes())==r['config_sha256'] and sha(facts.read_bytes())==r['facts_sha256']
    names=subprocess.check_output(['docker','ps','-a','--format','{{.Names}}']).decode().splitlines();assert LIVE not in names
    healthy(r['private_test_target']['host'])
    stage=ROOT/'exposure';stage.mkdir(mode=0o700)
    save(stage/'intent.private.json',{'prepared_receipt_sha256':RECEIPT,'same_database_id':DBID,'old_app_id':OLDID,'tested_candidate_id':candidate['Id'],'new_name':LIVE,'public_network':'deploy_private','public_ip':'172.18.0.3','public_alias':'app','gateway_id':GATEWAYID,'automatic_rollback_permitted':False})
    run('stop','--time','30',CANDIDATE)
    mounts=['--mount','type=volume,src=jakh-access-presets-r1-a4-working-data,dst=/var/lib/jakh-odoo']
    for source,dest in [(cfg,'clone.conf'),(facts,'facts.json'),(GUARD,'promoted_launcher.py')]:mounts+=['--mount','type=bind,src='+str(source)+',dst=/run/control/'+dest+',readonly']
    f=json.loads(facts.read_bytes())
    run('run','-d','--name',LIVE,'--restart','unless-stopped','--network',NET,'--add-host','db:'+f['db_ip'],'--user','101:101','--read-only','--cap-drop','ALL','--security-opt','no-new-privileges','--tmpfs','/tmp:rw,noexec,nosuid,size=128m',*mounts,'--entrypoint','/usr/local/bin/python',IMAGE,'-B','/run/control/promoted_launcher.py','serve','--facts','/run/control/facts.json','--facts-sha256',r['facts_sha256'],'--config','/run/control/clone.conf','--cron-threads','1')
    live=inspect(LIVE);assert live['Image']==IMAGE
    healthy(live['NetworkSettings']['Networks'][NET]['IPAddress'])
    network=inspect('deploy_private')
    assert all(v['IPv4Address'].split('/')[0]!='172.18.0.3' or k==OLDID for k,v in network.get('Containers',{}).items()),'Public address unexpectedly occupied'
    if OLDID in network.get('Containers',{}):run('network','disconnect','deploy_private',OLD)
    assert all(v['IPv4Address'].split('/')[0]!='172.18.0.3' for v in inspect('deploy_private').get('Containers',{}).values()),'Public address is not free after original disconnect'
    run('network','connect','--ip','172.18.0.3','--alias','app','deploy_private',LIVE)
    run('exec',GATEWAY,'nginx','-t')
    run('exec',GATEWAY,'nginx','-s','reload')
    live=inspect(LIVE);assert live['NetworkSettings']['Networks']['deploy_private']['IPAddress']=='172.18.0.3'
    assert inspect(DB)['Id']==DBID and not inspect(OLD)['State']['Running']
    with urllib.request.urlopen('https://jakh.net/web/login?login_version=20261020-option1-r4',timeout=30) as response:
        body=response.read(1024*1024);assert response.status==200 and b'PROJECT COMMAND CENTRE' in body and b'csrf_token' in body
    digest=save(stage/'result.private.json',{'new_app_id':live['Id'],'image':IMAGE,'same_database_id':DBID,'public_ip':'172.18.0.3','cron_threads':1,'public_login_200':True,'original_app_retained_stopped':True})
    print('LOGIN_PUBLIC_EXPOSED '+json.dumps({'login_url':'https://jakh.net/web/login','same_database':True,'cron_threads':1,'result_sha256':digest}),flush=True)

if __name__=='__main__':
    try:main()
    except BaseException as e:
        path=ROOT/'exposure-error.private.log'
        if not path.exists():
            fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600)
            with os.fdopen(fd,'w') as f:f.write(traceback.format_exc())
        print('LOGIN_EXPOSURE_HELD '+type(e).__name__+'; inspect private stage and exact route before any recovery',flush=True)
        raise SystemExit(2)
