"""Small authenticated loopback read comparison; credentials never leave memory."""
from pathlib import Path
import configparser,hashlib,json,statistics,sys,time
import requests
BASE=Path('/Users/jameelkhabaze/Documents/Codex/JAKH-ERP/wt-continuity-base')
WORK=Path('/Users/jameelkhabaze/Documents/Codex/2026-11-03/reg/work')
cfg=json.loads((BASE/'work/cup/staging.json').read_text());c=cfg['customers']['a']
assert c['httpPort']==10330 and c['initialized']
phase=sys.argv[1];assert phase in ('before','after')
if phase=='after':assert cfg.get('activeRuntime','').endswith('clean-runtime-20261103-v2')
url='http://127.0.0.1:10330';session=requests.Session()
def rpc(path,params):
    response=session.post(url+path,json={'jsonrpc':'2.0','method':'call','params':params,'id':1},timeout=60)
    response.raise_for_status();payload=response.json()
    if payload.get('error'):raise RuntimeError('Local read benchmark RPC failed: '+path)
    return payload['result']
owner=rpc('/web/session/authenticate',{'db':c['database'],'login':c['ownerLogin'],
    'password':Path(c['ownerPasswordFile']).read_text().strip()})
assert owner.get('uid')
def call(model,method,context):
    return rpc('/web/dataset/call_kw/'+model+'/'+method,{'model':model,'method':method,'args':[],'kwargs':{'context':context}})
context={'lang':'en_US','tz':'Asia/Dubai','allowed_company_ids':[3]}
def stable(value):
    if isinstance(value,dict):return {k:stable(v) for k,v in value.items() if k not in {'generated_at','generatedAt'}}
    if isinstance(value,list):return [stable(v) for v in value]
    return value
results={}
for name,model,method in [('workspace_dashboard','jakh.dashboard','get_data'),('reports_catalogue','jakh.report.catalogue','get_catalogue')]:
    call(model,method,context);times=[]
    for _ in range(7):
        start=time.perf_counter();result=call(model,method,context);times.append((time.perf_counter()-start)*1000)
    results[name]={'samples':len(times),'median_ms':round(statistics.median(times),2),'max_ms':round(max(times),2),
        'stable_payload_sha256':hashlib.sha256(json.dumps(stable(result),sort_keys=True).encode()).hexdigest()}
(WORK/('cleanup-performance-'+phase+'.json')).write_text(json.dumps(results,indent=2)+'\n')
print(json.dumps(results,indent=2))
