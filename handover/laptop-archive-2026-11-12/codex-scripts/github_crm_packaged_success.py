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
  if job['conclusion']!='success' or job['name']!='crm':continue
  try:
   with urllib.request.build_opener(NoRedirect).open(urllib.request.Request('https://api.github.com/repos/'+repo+'/actions/jobs/'+str(job['id'])+'/logs',headers=headers),timeout=30) as r:data=r.read()
  except urllib.error.HTTPError as e:
   assert e.code==302
   with urllib.request.urlopen(e.headers['Location'],timeout=30) as r:data=r.read()
  path=Path('work/ci-'+str(job['id'])+'.private.log');path.write_bytes(data);path.chmod(0o600)
  lines=data.decode(errors='replace').splitlines()
  import re
  clean='\n'.join(re.sub(r'^\d{4}-\d\d-\d\dT\S+Z ', '', line) for line in lines)
  accepted=None
  for start in re.finditer(r'(?m)^\{',clean):
   try: value,_=json.JSONDecoder().raw_decode(clean[start.start():])
   except json.JSONDecodeError:continue
   if isinstance(value,dict) and value.get('scope','').startswith('empty synthetic CRM container'):accepted=value
  assert accepted and accepted['status']=='passed' and accepted['health']=='ok'
  result={'source_commit':commit,'run_url':run['html_url'],'private_archive_permission_control_reproduced':'Original private-source EACCES reproduced' in clean,'proof':accepted}
  Path('work/crm-packaged-ci-proof.json').write_text(json.dumps(result,indent=2)+'\n')
  print(json.dumps(result,indent=2))
