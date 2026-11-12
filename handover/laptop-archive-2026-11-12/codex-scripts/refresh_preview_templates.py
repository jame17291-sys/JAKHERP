import sys
from pathlib import Path
base=Path('/Users/jameelkhabaze/Documents/Codex/JAKH-ERP/wt-continuity-base');branch=Path('/Users/jameelkhabaze/Documents/Codex/JAKH-ERP/wt-plant')
sys.path.insert(0,str(base/'scripts'));import native_staging as s
cfg=s.settings(base/'work/cup')
import odoo
from odoo import api
from odoo.modules.registry import Registry
odoo.tools.config.parse_config(['-c',cfg['customers']['a']['config'],'--no-http'],setup_logging=True)
with Registry(cfg['customers']['a']['database']).cursor() as cr:
 env=api.Environment(cr,odoo.SUPERUSER_ID,{})
 for module, codes in [('jakh_operations',['D1','D2','D4','D5','D6']),('jakh_resources',['D3'])]:
  for code in codes:env.ref(module+'.dashboard_'+code.lower()).spreadsheet_data=(branch/'addons'/module/'data/dashboards'/(code+'.osheet.json')).read_text()
 env['jakh.project.portfolio.summary']._jakh_refresh()
 cr.commit()
print('SYNTHETIC_TEMPLATES_REFRESHED')
