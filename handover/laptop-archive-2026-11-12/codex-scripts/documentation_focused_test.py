import sys
from pathlib import Path
ERP=Path('/Users/jameelkhabaze/Documents/Codex/JAKH-ERP/erp');sys.path.insert(0,str(ERP/'scripts'));import native_staging as s
cfg=s.settings(ERP/'work/documentation-acceptance');c=cfg['customers']['a']
s.offline_odoo(cfg,c,['-u','jakh_core','--test-enable','--test-tags','/jakh_core:TestDocumentation','--http-port','20400','--i18n-overwrite'],'documentation-focused')
