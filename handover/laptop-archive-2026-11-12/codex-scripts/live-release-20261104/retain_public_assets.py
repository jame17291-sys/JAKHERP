from pathlib import Path
from html.parser import HTMLParser
from urllib.request import Request,urlopen
from urllib.parse import urljoin,urlparse
import json,re,hashlib,gzip
ERP=Path('/Users/jameelkhabaze/Documents/Codex/JAKH-ERP/erp');PUBLIC=ERP/'website/public';WORK=Path(__file__).parent
ORIGIN='https://jakh.net'
def get(url):
 with urlopen(Request(url,headers={'User-Agent':'JAKH-release-verification/1.0','Accept-Encoding':'identity'}),timeout=20) as res:
  assert res.status==200
  data=res.read(8*1024*1024+1);assert len(data)<=8*1024*1024
  return data,res.geturl()
class Assets(HTMLParser):
 def __init__(self):super().__init__();self.urls=[]
 def handle_starttag(self,tag,attrs):
  a=dict(attrs)
  if tag=='script' and a.get('src'):self.urls.append(a['src'])
  if tag=='link' and a.get('rel') in ('stylesheet','modulepreload'):self.urls.append(a['href'])
html,url=get(ORIGIN+'/en/');parser=Assets();parser.feed(html.decode());queue=[urljoin(url,p) for p in parser.urls if p.startswith('/assets/')];seen={};entries=[]
while queue:
 url=queue.pop(0)
 if url in seen:continue
 u=urlparse(url);assert u.scheme=='https' and u.netloc=='jakh.net' and re.fullmatch(r'/assets/[A-Za-z0-9_.-]+',u.path)
 data,final=get(url);assert final==url;seen[url]=True
 dest=PUBLIC/u.path.lstrip('/');dest.parent.mkdir(parents=True,exist_ok=True);assert not dest.is_symlink()
 if dest.exists():assert dest.read_bytes()==data, 'Immutable public asset changed'
 else:dest.write_bytes(data)
 for f in (dest,):entries.append({'path':str(f.relative_to(PUBLIC)),'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()})
 if u.path.endswith(('.js','.css')):
  text=data.decode()
  for ref in re.findall(r'''["'(]((?:\./|/assets/|assets/)?[A-Za-z0-9_.-]+\.(?:js|css|woff2))(?:["')])''',text):
   target=urljoin(url,ref if not ref.startswith('assets/') else '/'+ref)
   if target.startswith(ORIGIN+'/assets/'):queue.append(target)
  for suffix in ('.gz',):
   f=Path(str(dest)+suffix);compressed=gzip.compress(data,mtime=0)
   if f.exists():assert gzip.decompress(f.read_bytes())==data
   else:f.write_bytes(compressed)
   entries.append({'path':str(f.relative_to(PUBLIC)),'bytes':f.stat().st_size,'sha256':hashlib.sha256(f.read_bytes()).hexdigest()})
p=ERP/'website/deploy/retained-assets.json';m=json.loads(p.read_text());by={r['path']:r for r in m['files']}
for e in entries:
 if e['path'] in by:assert by[e['path']]==e
 else:m['files'].append(e)
m['reason']='Preserve compatible assets for cached public website HTML, including the published R6-R12 main assets. R12 public bytes reverified 4 November 2026 before the R13 release. These intentionally retained files are not dead source code.'
p.write_text(json.dumps(m,indent=2)+'\n')
report={'observed_url':ORIGIN+'/en/','public_assets':list(seen),'retained_entries':len(entries),'website_replaced':False}
(WORK/'public-assets.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
