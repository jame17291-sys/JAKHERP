import json,subprocess,os
from pathlib import Path
ERP=Path('/Users/jameelkhabaze/Documents/Codex/JAKH-ERP/erp');python=ERP.parent/'.venv/bin/python'
modules=','.join(json.loads((ERP/'deploy/runtime-modules.json').read_text())['installedModules'])
subprocess.run([str(python),'-B',str(ERP/'scripts/native_staging.py'),'install','--root',str(ERP/'work/documentation-acceptance'),'--customer','a','--modules',modules,'--rtlcss-bin',str(ERP.parent/'.local-tools/rtlcss/node_modules/.bin')],cwd=ERP,check=True)
