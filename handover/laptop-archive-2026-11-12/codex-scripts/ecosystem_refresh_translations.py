import sys
from pathlib import Path
b=Path('/Users/jameelkhabaze/Documents/Codex/JAKH-ERP/wt-continuity-base')
sys.path.insert(0,str(b/'scripts')); import native_staging as s
cfg=s.settings(b/'work/cup');c=cfg['customers']['a']
import odoo
from odoo import api
from odoo.modules.registry import Registry
odoo.tools.config.parse_config(['-c',c['config'],'--no-http'],setup_logging=True)
with Registry(c['database']).cursor() as cr:
    env=api.Environment(cr,odoo.SUPERUSER_ID,{})
    assert env['ir.config_parameter'].get_bool('jakh_branding.demonstration_database')
    env['ir.module.module'].search([('name','in',['jakh_resources','jakh_workflow'])])._update_translations(['ar_001'],overwrite=True)
    cr.commit()
    print('Native Arabic resource and workflow translations refreshed.')
