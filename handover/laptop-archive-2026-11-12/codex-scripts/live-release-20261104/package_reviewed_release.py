from pathlib import Path
import subprocess,tarfile,io,json,hashlib
ROOT=Path('/Users/jameelkhabaze/Documents/Codex/JAKH-ERP/erp');OUT=Path('/Users/jameelkhabaze/Documents/Codex/2026-11-03/reg/outputs/JAKH-live-release');OUT.mkdir(exist_ok=True)
head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
assert not subprocess.check_output(['git','status','--porcelain'],cwd=ROOT,text=True).strip()
raw=subprocess.check_output(['git','archive','--format=tar',head],cwd=ROOT)
manifest=json.loads((ROOT/'deploy/release/website-r13.json').read_text())
for relative,digest in manifest['files'].items():assert hashlib.sha256((ROOT/'website/dist/client'/relative).read_bytes()).hexdigest()==digest
assert hashlib.sha256((ROOT/'gateway/marketing-routes.candidate.conf').read_bytes()).hexdigest()==manifest['gateway_map_sha256']
status={'source_commit':head,'website_release':manifest['release'],'website_reviewed_plain_files':len(manifest['files']),'status':'prepared; no remote deployment or fresh server backup performed','private_databases_or_filestore_included':False,'blocker':'Automatic approval review forbids agent SSH remote shells in citizen role; operator/admin deployment session required.'}
archive=OUT/'jakh-release-preparation-20261104.tar.gz'
with tarfile.open(archive,'w:gz',compresslevel=6) as output:
 with tarfile.open(fileobj=io.BytesIO(raw),mode='r:') as source:
  for member in source:
   assert member.isfile() or member.isdir()
   member.name='source/'+member.name
   output.addfile(member,source.extractfile(member) if member.isfile() else None)
 output.add(ROOT/'website/dist/client',arcname='source/website/dist/client')
 output.add(ROOT/'gateway/marketing-routes.candidate.conf',arcname='source/gateway/marketing-routes.candidate.conf')
 data=(json.dumps(status,indent=2)+'\n').encode();info=tarfile.TarInfo('PACKAGE-STATUS.json');info.size=len(data);info.mode=0o600;output.addfile(info,io.BytesIO(data))
status['archive_sha256']=hashlib.sha256(archive.read_bytes()).hexdigest();status['archive_bytes']=archive.stat().st_size
(OUT/'verification.json').write_text(json.dumps(status,indent=2)+'\n')
start=f'''JAKH publication handoff — 4 November 2026

Prepared source checkpoint: {head}
Status: NOT DEPLOYED. The agent's SSH connection was rejected by automatic
approval review: direct remote shells are forbidden in the citizen role.
Your GitHub and Cloud Shell logins are confirmed; an authorized operator can
run the following. No passwords or credentials should be pasted into chat.

FIRST BLOCK — run in Cloud Shell (not the laptop, not the VM):

git clone https://github.com/JameelKhab/JAKH.git JAKH-publish-20261104
git -C JAKH-publish-20261104 checkout --detach {head}
python3 -B JAKH-publish-20261104/deploy/release/website_release_r13.py ship --checkout JAKH-publish-20261104 --work "$HOME/jakh-website-r13-shipment"

If Git requests authentication, complete it privately. If that checkout or work
folder exists, stop and inspect it; do not reset or delete it to force this step.
The ship command builds the reviewed site in the pinned Node image, verifies its
manifest and prints the exact transfer command. The owner/operator runs that
printed command and handles any SSH passphrase privately.

THEN — in the authorized VM session, follow:
source/deploy/release/README-20261104.md in the new website-20261104-r13 release.
Run read-only observed_demo_inventory.py and website R13 facts, then isolated
build/rehearsal; only after they pass run website cutover. The separate rollback
command and original Compose folder are preserved.

ERP DEMO — do not run an old R15 cutover or overwrite the hosted database with
a laptop dump. Fresh server inventory, matching database/filestore backup,
isolated restored-upgrade rehearsal and a reviewed current-source migration
plan are required before ERP cutover. The source has the latest ERP and its
sample/documentation helpers; the archive deliberately contains no private
runtime configurations, customer databases, credentials or filestores.

Archive: {archive.name}
SHA-256: {status['archive_sha256']}

The archive is a source/build reference package, not a Docker image or a live
shipment receipt. Use the clean authenticated Git clone and guarded ship workflow.
'''
(OUT/'CLOUD-SHELL-STEPS.txt').write_text(start)
print(json.dumps(status,indent=2))
