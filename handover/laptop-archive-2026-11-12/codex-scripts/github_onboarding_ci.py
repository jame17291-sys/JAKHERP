import json,os,subprocess,sys,urllib.request,urllib.error
REPO='JameelKhab/JAKH'
env=dict(os.environ,GIT_TERMINAL_PROMPT='0',GCM_INTERACTIVE='never')
p=subprocess.run(['git','credential','fill'],input='protocol=https\nhost=github.com\n\n',capture_output=True,text=True,env=env,timeout=30,check=True)
credential=dict(line.split('=',1) for line in p.stdout.splitlines() if '=' in line)
token=credential.get('password');assert token,'GitHub credential helper did not supply API authentication'
def api(path):
 request=urllib.request.Request('https://api.github.com/repos/'+REPO+path,headers={'Authorization':'Bearer '+token,'Accept':'application/vnd.github+json','X-GitHub-Api-Version':'2022-11-28'})
 with urllib.request.urlopen(request,timeout=30) as response:return json.load(response)
commit=subprocess.check_output(['git','rev-parse',sys.argv[1] if len(sys.argv)>1 else 'HEAD'],text=True).strip()
runs=api('/actions/runs?head_sha='+commit+'&per_page=5')['workflow_runs']
result=[]
for r in runs:
 jobs=api('/actions/runs/'+str(r['id'])+'/jobs?per_page=100')['jobs']
 result.append({'id':r['id'],'url':r['html_url'],'status':r['status'],'conclusion':r['conclusion'],'jobs':[{'id':j['id'],'name':j['name'],'status':j['status'],'conclusion':j['conclusion'],'steps':[{'name':s['name'],'status':s['status'],'conclusion':s['conclusion']} for s in j.get('steps',[])]} for j in jobs]})
Path = __import__('pathlib').Path
Path('work/ci-status-'+commit+'.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps([{'id':r['id'],'url':r['url'],'status':r['status'],'conclusion':r['conclusion'],'jobs':[{'name':j['name'],'status':j['status'],'conclusion':j['conclusion'],'active':[x['name'] for x in j['steps'] if x['status']=='in_progress']} for j in r['jobs']]} for r in result],indent=2))
