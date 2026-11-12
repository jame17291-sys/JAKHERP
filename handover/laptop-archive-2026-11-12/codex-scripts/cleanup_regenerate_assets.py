"""Rebuild only derived native web assets after the local source-path switch."""
from pathlib import Path
import configparser,hashlib,json,sys
BASE=Path('/Users/jameelkhabaze/Documents/Codex/JAKH-ERP/wt-continuity-base')
ERP=BASE.parent/'erp';WORK=Path('/Users/jameelkhabaze/Documents/Codex/2026-11-03/reg/work')
cfg=json.loads((BASE/'work/cup/staging.json').read_text());c=cfg['customers']['a']
assert cfg['activeRuntime']==str(ERP/'work/clean-runtime-20261103-v2')
import odoo
from odoo import api
from odoo.modules.registry import Registry
sys.path.insert(0,str(ERP/'scripts'));from regenerate_rtl_assets import regenerate
odoo.tools.config.parse_config(['-c',c['config'],'--no-http'],setup_logging=True)
with Registry(c['database']).cursor() as cr:
    env=api.Environment(cr,odoo.SUPERUSER_ID,{})
    assert env['ir.config_parameter'].get_bool('jakh_branding.demonstration_database')
    result=regenerate(env)
    expected=json.loads((WORK/'cleanup-preview-integrity.json').read_text())['tables']
    actual={}
    for table in ['jakh_project_control_entry','account_move','account_move_line']:
        cr.execute('SELECT to_jsonb(t)::text FROM '+table+' t ORDER BY id');rows=cr.fetchall()
        actual[table]={'rows':len(rows),'sha256':hashlib.sha256(json.dumps(rows).encode()).hexdigest()}
    cr.execute("SELECT to_jsonb(t)::text FROM ir_attachment t WHERE NOT (public IS TRUE AND COALESCE(url,'') LIKE '/web/assets/%%' AND COALESCE(res_model,'')='ir.ui.view' AND COALESCE(res_id,-1)=0 AND COALESCE(create_uid,-1)=1) ORDER BY id")
    rows=cr.fetchall();actual['business_attachments']={'rows':len(rows),'sha256':hashlib.sha256(json.dumps(rows).encode()).hexdigest()}
    assert actual==expected,'Financial or business attachment rows changed during derived asset rebuilding'
    cr.commit()
    result.pop('urls',None);result['financial_and_business_attachments_unchanged']=True
    (WORK/'cleanup-assets-result.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))
