import sys
from pathlib import Path
base=Path('/Users/jameelkhabaze/Documents/Codex/JAKH-ERP/wt-continuity-base')
branch=Path('/Users/jameelkhabaze/Documents/Codex/JAKH-ERP/wt-plant')
sys.path.insert(0,str(base/'scripts'))
import native_staging as s
cfg=s.settings(base/'work/cup');customer=cfg['customers']['a']
paths=[str(Path(cfg['source'])/'odoo/addons'),str(branch/'addons')]
s.offline_odoo(cfg,customer,['--addons-path',','.join(paths),'-u','jakh_core,jakh_estimate,jakh_operations,jakh_assurance,jakh_migration,jakh_workflow,jakh_branding,jakh_designer,jakh_resources,jakh_portal,jakh_mcp,jakh_meeting,jakh_ai'],'upgrade-a')
