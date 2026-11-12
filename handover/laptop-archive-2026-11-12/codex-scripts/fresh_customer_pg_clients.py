from pathlib import Path
import json,shutil,hashlib,os
root=Path('/Users/jameelkhabaze/Documents/Codex/JAKH-ERP/erp/work/documentation-acceptance');path=root/'staging.json';cfg=json.loads(path.read_text());assert cfg['marker']=='jakh-isolated-native-staging-v1'
source=Path(cfg['postgres']);target=root.parent/'onboarding-postgresql-16.15'
if not target.exists():shutil.copytree(source,target,symlinks=True)
for name in ['pg_dump','pg_restore','psql']:
 a=source/'bin'/name;b=target/'bin'/name;assert not b.is_symlink();assert hashlib.sha256(a.read_bytes()).digest()==hashlib.sha256(b.read_bytes()).digest()
old=root/'before-pg-client-relocation.private.json'
if not old.exists():old.write_text(path.read_text());old.chmod(0o600)
cfg['postgres']=str(target);temporary=root/'staging-pg-client-update.private.json';temporary.write_text(json.dumps(cfg,indent=2)+'\n');temporary.chmod(0o600);os.replace(temporary,path)
print('Pinned PostgreSQL client bytes copied under accepted workspace root; server/data/roles unchanged.')
