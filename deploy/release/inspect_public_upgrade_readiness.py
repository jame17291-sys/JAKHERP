#!/usr/bin/env python3
"""Owner-run read-only R19 public-release/performance inventory. No cutover.

Never print environment values, launch commands, credentials, SQL text, customer
records or raw logs. Six local anonymous GETs per app are a bounded smoke test,
not a capacity certification. Nothing is installed, stopped or reconfigured.
"""
import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import socket
import subprocess

LIVE='jakh-maintenance-r14-live'
PREVIEW='jakh-r19-rehearsal-app-11930ae619fb'
LIVE_DB='jakh-access-presets-r1-a4-working-db'
PREVIEW_DB='jakh-r19-rehearsal-db-11930ae619fb'
GATEWAY='jakh-public-gateway-1'
HTTP_PROBE=r'''
import concurrent.futures,json,time,urllib.request

def hit(_):
    start=time.perf_counter()
    try:
        request=urllib.request.Request('http://127.0.0.1:8069/web/login',headers={'Host':'demo.jakh.net','Accept-Encoding':'gzip'})
        with urllib.request.urlopen(request,timeout=12) as response:
            headers=time.perf_counter();body=response.read()
            return {'status':response.status,'ttfb_ms':round((headers-start)*1000),'total_ms':round((time.perf_counter()-start)*1000),'bytes':len(body)}
    except Exception as error:return {'error':type(error).__name__,'total_ms':round((time.perf_counter()-start)*1000)}
sequential=[hit(i) for i in range(3)]
with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
    concurrent=list(pool.map(hit,range(3)))
print(json.dumps({'scope':'localhost anonymous login; three sequential and three concurrent GETs; no business writes','sequential':sequential,'three_concurrent':concurrent}))
'''
SQL="""BEGIN READ ONLY;
SELECT json_build_object(
 'connections',(SELECT count(*) FROM pg_stat_activity WHERE datname=current_database()),
 'active_other',(SELECT count(*) FROM pg_stat_activity WHERE datname=current_database() AND state='active' AND pid<>pg_backend_pid()),
 'longest_active_seconds',(SELECT coalesce(max(extract(epoch FROM now()-query_start)),0)::int FROM pg_stat_activity WHERE datname=current_database() AND state='active' AND pid<>pg_backend_pid()),
 'cache_hit_percent',(SELECT round(100.0*blks_hit/greatest(blks_hit+blks_read,1),2) FROM pg_stat_database WHERE datname=current_database()),
 'deadlocks',(SELECT deadlocks FROM pg_stat_database WHERE datname=current_database()));
COMMIT;"""


def run(*args,timeout=45):
    answer=subprocess.run(args,capture_output=True,text=True,timeout=timeout)
    if answer.returncode:raise RuntimeError('Read-only check failed: '+' '.join(args[:2]))
    return answer.stdout.strip()


def inspect(name):return json.loads(run('docker','inspect',name))[0]


def container_summary(info):
    cfg=info.get('HostConfig',{});args=info.get('Config',{}).get('Cmd') or []
    workers=args[args.index('--workers')+1] if '--workers' in args[:-1] else None
    return {'image':info['Image'],'running':info['State']['Running'],'status':info['State']['Status'],
        'health':info['State'].get('Health',{}).get('Status'),'oom_killed':info['State'].get('OOMKilled'),
        'memory_limit_bytes':cfg.get('Memory'),'nano_cpus':cfg.get('NanoCpus'),'cpu_quota':cfg.get('CpuQuota'),
        'cpu_period':cfg.get('CpuPeriod'),'cli_workers':workers,'restart_policy':cfg.get('RestartPolicy',{}).get('Name'),
        'networks':sorted(info.get('NetworkSettings',{}).get('Networks',{})),
        'mounts':[{key:row.get(key) for key in ('Type','Name','Source','Destination','RW')} for row in info.get('Mounts',[])]}


def safe_config(path,keys):
    if not path.is_file() or path.is_symlink():return {'present':False}
    raw=path.read_bytes();data=json.loads(raw)
    return {'present':True,'sha256':hashlib.sha256(raw).hexdigest(),
            'settings':{key:data.get(key) for key in keys if key in data},
            'cloud_bucket_configured':bool(data.get('bucket'))}


def db_stats(info):
    role=next((item.split('=',1)[1] for item in info['Config'].get('Env',[]) if item.startswith('POSTGRES_USER=')),None)
    if not role or not re.fullmatch('[a-z_][a-z_0-9]*',role):raise RuntimeError('Recorded database role unavailable')
    raw=run('docker','exec',info['Name'].lstrip('/'),'psql','-X','-qAt','-v','ON_ERROR_STOP=1','-U',role,'-d','jakh_prod','-c',SQL)
    return json.loads(raw)


def main():
    if os.getuid()!=0 or socket.gethostname().split('.')[0]!='instance-20261015-185136':raise RuntimeError('Run as root only on the recorded VM')
    print('Read-only readiness: inspect current services and resource limits',flush=True)
    names=(LIVE,PREVIEW,LIVE_DB,PREVIEW_DB,GATEWAY,'jakh-crm-live','jakh-public-website-1')
    infos={name:inspect(name) for name in names}
    answer={'at_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'Read-only host readiness and bounded anonymous HTTP timings; no release performed',
            'services':{name:container_summary(value) for name,value in infos.items()},'host':{'logical_cpus':os.cpu_count(),'load_average':list(os.getloadavg()),'root_disk':dict(zip(('total_bytes','used_bytes','free_bytes'),shutil.disk_usage('/')))}}
    mem={}
    for line in Path('/proc/meminfo').read_text().splitlines():
        key,_,value=line.partition(':')
        if key in ('MemTotal','MemAvailable','SwapTotal','SwapFree'):mem[key]=value.strip()
    answer['host']['memory']=mem
    raw=run('docker','stats','--no-stream','--format','{{json .}}',*names,timeout=30)
    answer['docker_usage']=[{key:row.get(key) for key in ('Name','CPUPerc','MemUsage','MemPerc','BlockIO','NetIO','PIDs')} for row in (json.loads(line) for line in raw.splitlines())]
    print('Read-only readiness: compare public and preview local response times',flush=True)
    answer['http']={}
    for name in (LIVE,PREVIEW):
        print('Read-only readiness: timing '+name+' (bounded requests; no business writes)',flush=True)
        answer['http'][name]=json.loads(run('docker','exec',name,'python','-B','-c',HTTP_PROBE,timeout=90))
    answer['database']={name:db_stats(infos[name]) for name in (LIVE_DB,PREVIEW_DB)}
    mounts=[row for row in infos[GATEWAY].get('Mounts',[]) if row.get('Destination')=='/etc/nginx/nginx.conf']
    if len(mounts)!=1 or mounts[0].get('Type')!='bind':raise RuntimeError('Expected one existing gateway configuration bind')
    path=Path(mounts[0]['Source'])
    if path.is_symlink() or not path.is_file():raise RuntimeError('Gateway configuration must be a plain existing file')
    raw=path.read_bytes();text=raw.decode()
    answer['gateway']={'config_path':str(path),'sha256':hashlib.sha256(raw).hexdigest(),
        'demo_server_present':'server_name demo.jakh.net;' in text,'gzip_configured':bool(re.search(r'\bgzip\s+on\s*;',text)),
        'keepalive_configured':bool(re.search(r'\bkeepalive\s+\d+\s*;',text)),
        'demo_upstreams':{name:re.findall(r'\bserver\s+([a-zA-Z0-9_.:-]+)(?:\s+(?:resolve|backup))*\s*;',body) for name,body in re.findall(r'upstream\s+(jakh_erp_demo(?:_websocket)?)\s*\{([^}]+)\}',text)}}
    answer['reset']=safe_config(Path('/etc/jakh-demo-reset/config.json'),('db_container','database','data_volume','app_network','app_alias','hostname','gateway'))
    golden=Path('/var/lib/jakh-demo-reset/golden.json')
    if golden.is_file():
        data=json.loads(golden.read_text());erp=data.get('erp') or {};answer['reset']['golden']={'stamp':data.get('stamp'),'erp':{key:erp.get(key) for key in ('app','image','release')}}
    answer['backup']=safe_config(Path('/etc/jakh-backup/config.json'),('db_container','database','data_volume','app_network','app_alias'))
    answer['timers']={name:run('systemctl','show',name,'--property=ActiveState,LastTriggerUSec,NextElapseUSecRealtime,Result',timeout=15).splitlines() for name in ('jakh-demo-reset.timer','jakh-backup.timer')}
    answer['changes_performed']=False
    print(json.dumps(answer,indent=2))


if __name__=='__main__':
    try:main()
    except Exception as error:raise SystemExit('Read-only readiness stopped: '+str(error))
