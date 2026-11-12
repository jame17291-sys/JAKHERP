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
  if job['conclusion']!='failure':continue
  try:
   with urllib.request.build_opener(NoRedirect).open(urllib.request.Request('https://api.github.com/repos/'+repo+'/actions/jobs/'+str(job['id'])+'/logs',headers=headers),timeout=30) as r:data=r.read()
  except urllib.error.HTTPError as e:
   assert e.code==302
   with urllib.request.urlopen(e.headers['Location'],timeout=30) as r:data=r.read()
  path=Path('work/ci-'+str(job['id'])+'.private.log');path.write_bytes(data);path.chmod(0o600)
  lines=data.decode(errors='replace').splitlines()
  print('\nJOB',job['name'])
  hits=[i for i,line in enumerate(lines) if any(word in line for word in ['FAIL:','ERROR:','AssertionError','FAILED (','ModuleNotFoundError','fatal:','npm error','Error:','##[error]'])]
  selected=set()
  for i in hits:
   for j in range(max(0,i-1),min(len(lines),i+5)):selected.add(j)
  for i in sorted(selected):print(lines[i])
