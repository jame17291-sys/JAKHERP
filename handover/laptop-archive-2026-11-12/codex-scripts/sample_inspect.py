from pathlib import Path
import sys,json
ERP=Path('/Users/jameelkhabaze/Documents/Codex/JAKH-ERP/erp');sys.path.insert(0,str(ERP/'scripts'))
cfg=json.loads((ERP/'work/sample1/staging.json').read_text());c=cfg['customers']['a']
import odoo
from odoo import api
from odoo.modules.registry import Registry
odoo.tools.config.parse_config(['-c',c['config'],'--no-http'],setup_logging=True)
models=['jakh.tender.clarification','jakh.boq.import.batch','jakh.schedule.import','jakh.material.request.batch','jakh.material.return','jakh.contract.boq.revision','jakh.project.budget.revision','jakh.subcontract.amendment','jakh.claim','jakh.cost.snapshot','jakh.cost.allocation','jakh.landed.cost','jakh.fixed.asset','jakh.cashflow.policy','jakh.project.cash.forecast','jakh.demobilisation.return','jakh.returnable.writeoff','jakh.returnable.writedown','jakh.report.schedule','jakh.report.inbox','jakh.implementation.import','jakh.approval.rule','jakh.approval.delegation','purchase.requisition','stock.picking.batch','jakh.site.diary.equipment','jakh.integration.binding','jakh.site.resource','maintenance.equipment','jakh.equipment.transfer','jakh.resource.assignment']
with Registry(c['database']).cursor() as cr:
 env=api.Environment(cr,1,{'allowed_company_ids':[3],'lang':'en_US'})
 result={}
 for name in models:
  M=env[name];rows={}
  for k,f in M._fields.items():
   if k in ('create_uid','write_uid','create_date','write_date') or f.related or f.compute or k.startswith(('message_','activity_')):continue
   rows[k]={'type':f.type,'required':f.required,'relation':getattr(f,'comodel_name',None)}
   if f.type=='selection': rows[k]['choices']=f._description_selection(env)
  domain=[('company_id','=',3)] if 'company_id' in M._fields else []
  records=M.search(domain,limit=3)
  result[name]={'fields':rows,'count':M.search_count(domain),'examples':[{'id':r.id,'name':r.display_name} for r in records]}
 Path('/Users/jameelkhabaze/Documents/Codex/2026-11-03/reg/work/sample-schema.json').write_text(json.dumps(result,indent=2,default=str))
 print('Schemas inspected:',len(result))
