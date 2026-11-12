import os,sys,json,subprocess,urllib.request,urllib.error
from pathlib import Path
repo='JameelKhab/JAKH';commit=subprocess.check_output(['git','rev-parse',sys.argv[1]],text=True).strip()
cred=subprocess.run(['git','credential','fill'],input='protocol=https\nhost=github.com\n\n',capture_output=True,text=True,env=dict(os.environ,GIT_TERMINAL_PROMPT='0'),check=True)
token=dict(x.split('=',1) for x in cred.stdout.splitlines() if '=' in x)['password']
headers={'Authorization':'Bearer '+token,'Accept':'application/vnd.github+json'}
def get(path):
 with urllib.request.urlopen(urllib.request.Request('https://api.github.com/repos/'+repo+path,headers=headers),timeout=30) as r:return json.load(r)
class NoRedirect(urllib.request.HTTPRedirectHandler):
 def redirect_request(self,*args):return None
runs=get('/actions/runs?head_sha='+commit+'&per_page=3')['workflow_runs']
for run in runs:
 for job in get('/actions/runs/'+str(run['id'])+'/jobs?per_page=100')['jobs']:
  if job['conclusion']!='success' or job['name']!='customer-onboarding-container':continue
  try:
   with urllib.request.build_opener(NoRedirect).open(urllib.request.Request('https://api.github.com/repos/'+repo+'/actions/jobs/'+str(job['id'])+'/logs',headers=headers),timeout=30) as r:data=r.read()
  except urllib.error.HTTPError as e:
   assert e.code==302
   with urllib.request.urlopen(e.headers['Location'],timeout=30) as r:data=r.read()
  path=Path('work/ci-'+str(job['id'])+'.private.log');path.write_bytes(data);path.chmod(0o600)
  lines=data.decode(errors='replace').splitlines()
  import re
  clean='\n'.join(re.sub(r'^\d{4}-\d\d-\d\dT\S+Z ', '', line) for line in lines)
  needle='{\n  "scope": "synthetic managed customer onboarding; not live deployment"'
  offset=clean.find(needle)
  assert offset>=0,'Successful job lacks structured journey evidence'
  proof, _=json.JSONDecoder().raw_decode(clean[offset:])
  assert proof['status']=='passed' and proof['environment']['stage']=='passed'
  target=Path('work/customer-onboarding-ci-proof.json');target.write_text(json.dumps({'source_commit':commit,'run_url':run['html_url'],'proof':proof},indent=2)+'\n');target.chmod(0o600)
  print(json.dumps({'source_commit':commit,'run_url':run['html_url'],'proof':proof},indent=2))
