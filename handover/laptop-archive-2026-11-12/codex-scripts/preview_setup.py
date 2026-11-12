# Archived copy (12 November 2026): the local test password was removed; set JAKH_PREVIEW_PASSWORD to run it.
import sys,configparser,io
from pathlib import Path
base=Path('/Users/jameelkhabaze/Documents/Codex/JAKH-ERP/wt-continuity-base')
sys.path.insert(0,str(base/'scripts'))
import native_staging as s
root=base/'work/cup';cfg=s.settings(root)
p=configparser.ConfigParser(interpolation=None);p.read(cfg['customers']['a']['config'])
p['options']['addons_path']=cfg['source']+'/odoo/addons,/Users/jameelkhabaze/Documents/Codex/JAKH-ERP/wt-plant/addons'
buf=io.StringIO();p.write(buf);path=root/'customer-a-upgraded.conf';s.write_private(path,buf.getvalue());s.update_customer_state(root,'a',config=path)
import odoo
from odoo import api,Command
from odoo.modules.registry import Registry
odoo.tools.config.parse_config(['-c',str(path),'--no-http'],setup_logging=True)
with Registry(cfg['customers']['a']['database']).cursor() as cr:
 env=api.Environment(cr,odoo.SUPERUSER_ID,{})
 user=env['res.users'].with_context(no_reset_password=True).create({'name':'QA continuity preview','login':'qa.continuity.preview',
  'password': __import__('os').environ['JAKH_PREVIEW_PASSWORD'], 'company_ids':[Command.set(env['res.company'].search([]).ids)],
  'group_ids':[Command.set((env.ref('base.group_system')|env.ref('jakh_core.group_manager')).ids)]})
 env['res.lang']._activate_lang('ar_001')
 env['ir.module.module'].search([('name','=like','jakh_%'),('state','=','installed')])._update_translations(['ar_001'],overwrite=True)
 cr.commit()
print('SYNTHETIC_PREVIEW_READY')
