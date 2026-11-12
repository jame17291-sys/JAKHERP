from pathlib import Path
import json
from xml.sax.saxutils import escape
root=Path('/Users/jameelkhabaze/Documents/Codex/JAKH-ERP/wt-plant')
def make(module, code, title, model, rowfield, measures, groups, section):
 folder=root/'addons'/module/'data/dashboards';folder.mkdir(exist_ok=True)
 cols=[{'id':m,'fieldName':m} for m in measures]
 pivot={'type':'ODOO','id':'1','formulaId':'1','model':model,'name':title,'domain':[], 'context':{},'fieldMatching':{},'measures':cols,'rows':[{'fieldName':rowfield}],'columns':[]}
 filters=[]
 if rowfield=='project_id':
  filters=[{'id':'project','type':'relation','label':'Project','modelName':'project.project','defaultValueDisplayNames':[]}]
  pivot['fieldMatching']={'project':{'chain':'project_id','type':'many2one'}}
 cells={'A1':title,'A2':'Your permitted records only','A3':'As of','B3':'=NOW()','A6':'=PIVOT(1,50,true,true)'}
 figures=[]
 for i,m in enumerate(measures[:4]):
  col=chr(65+2*i);cells[col+'5']='=PIVOT.VALUE(1,"'+m+'")'
  figures.append({'id':code+'-'+m,'tag':'chart','width':220,'height':110,'col':0,'row':0,'offset':{'x':i*230,'y':70},'data':{'type':'scorecard','title':{'text':m.replace('_',' ').title()},'keyValue':col+'5','humanize':False,'chartId':code+'-'+m}})
 data={'version':'19.3.10','sheets':[{'id':'dashboard','name':title,'colNumber':12,'rowNumber':90,'cells':cells,'figures':figures,'merges':[],'cols':{'0':{'size':280}},'rows':{}}], 'pivots':{'1':pivot},'pivotNextId':2,'globalFilters':filters,'lists':{},'listNextId':1,'styles':{},'formats':{},'borders':{},'settings':{},'revisionId':'START_REVISION'}
 if code=='D1':
  # Show the source refresh time as well as the spreadsheet evaluation time.
  data['lists']={'1':{'id':'1','model':model,'columns':['project_id','as_of','refreshed_at'],'domain':[],'orderBy':[{'name':'refreshed_at','asc':False}],'context':{},'fieldMatching':pivot['fieldMatching']}}
  data['listNextId']=2;cells['A70']='Dataset refreshed';cells['B70']='=ODOO.LIST(1,1,"refreshed_at")'
 (folder/(code+'.osheet.json')).write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
 grouprefs=','.join("ref('%s')"%g for g in groups)
 xid='dashboard_'+code.lower();action='action_'+xid;menu='menu_'+xid
 return f'''<record id="{xid}" model="spreadsheet.dashboard"><field name="name">{escape(title)}</field><field name="dashboard_group_id" ref="jakh_operations.dashboard_group_construction"/><field name="spreadsheet_binary_data" type="bytes" file="{module}/data/dashboards/{code}.osheet.json"/><field name="group_ids" eval="[Command.set([{grouprefs}])]"/><field name="main_data_model_ids" eval="[Command.set([ref('{model.replace('.','_').join([])}')])]"/></record>'''.replace(f'''<field name="main_data_model_ids" eval="[Command.set([ref('')])]"/>''','')+f'''
<record id="{action}" model="ir.actions.client"><field name="name">{escape(title)}</field><field name="tag">action_spreadsheet_dashboard</field><field name="params" eval="{{'dashboard_id': ref('{xid}')}}"/></record>
<menuitem id="{menu}" name="{escape(title)}" parent="jakh_operations.menu_construction_dashboards" action="{action}" groups="{','.join(groups)}"/>
<record id="report_{code.lower()}" model="jakh.report.catalogue"><field name="code">{code}</field><field name="name">{escape(title)}</field><field name="section">{section}</field><field name="purpose">Your permitted records only</field><field name="audience">{escape(title)}</field><field name="group_ids" eval="[Command.set([{grouprefs}])]"/><field name="home_menu_id" ref="{menu}"/><field name="display">spreadsheet</field><field name="status">standard</field><field name="frequency">live</field></record>'''
configs=[
 ('jakh_operations','D1','Executive portfolio','jakh.project.portfolio.summary','project_id',['revised_budget','actual','forecast','margin'],['jakh_core.group_manager','account.group_account_manager'],'executive'),
 ('jakh_operations','D2','Project control','jakh.project.cost.analysis','project_id',['budget','commitment','actual','certified'],['jakh_core.group_manager','jakh_core.group_project_manager','jakh_core.group_commercial','jakh_core.group_finance'],'project_cost'),
 ('jakh_resources','D3','Plant & equipment','jakh.plant.utilisation','equipment_id',['worked_hours','idle_hours','recorded_hours'],['jakh_core.group_manager','jakh_core.group_plant'],'plant'),
 ('jakh_operations','D4','Procurement & stores','stock.quant','location_id',['quantity','reserved_quantity'],['jakh_core.group_manager','jakh_core.group_procurement','jakh_core.group_storekeeper'],'stores'),
 ('jakh_operations','D5','Commercial & cash','jakh.project.cost.analysis','project_id',['certified','billed','actual'],['jakh_core.group_manager','jakh_core.group_commercial','account.group_account_manager'],'commercial'),
 ('jakh_operations','D6','Quality & HSE','jakh.assurance.case','kind',['__count'],['jakh_core.group_manager','jakh_core.group_quality'],'site_quality')]
for mod in ['jakh_operations','jakh_resources']:
 head='''<record id="dashboard_group_construction" model="spreadsheet.dashboard.group"><field name="name">Construction</field></record><menuitem id="menu_construction_dashboards" name="Construction dashboards" parent="jakh_core.menu_reports" sequence="12"/>''' if mod=='jakh_operations' else ''
 xml='<odoo>'+head+'\n'+'\n'.join(make(*c) for c in configs if c[0]==mod)+'\n</odoo>\n'
 (root/'addons'/mod/'data/construction_dashboards.xml').write_text(xml)
p=root/'addons/jakh_operations/__manifest__.py';s=p.read_text().replace("'account'],","'account', 'spreadsheet_dashboard'],").replace("'data/report_catalogue.xml'","'data/report_catalogue.xml', 'data/construction_dashboards.xml', 'views/report_distribution_views.xml'");p.write_text(s)
p=root/'addons/jakh_resources/__manifest__.py';s=p.read_text().replace("'data/report_catalogue.xml'","'data/report_catalogue.xml', 'data/construction_dashboards.xml'");p.write_text(s)
