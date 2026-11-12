import subprocess,json
from pathlib import Path
ERP=Path('/Users/jameelkhabaze/Documents/Codex/JAKH-ERP/erp')
modules=','.join(sorted(p.parent.name for p in (ERP/'addons').glob('*/__manifest__.py')))
subprocess.run([str(ERP.parent/'.venv/bin/python'),'-B',str(ERP/'scripts/native_staging.py'),'test','--root',str(ERP/'work/documentation-acceptance'),'--customer','a','--modules',modules,'--overwrite-translations'],cwd=ERP,check=True)
