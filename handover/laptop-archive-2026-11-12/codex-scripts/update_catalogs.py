from pathlib import Path
import ast,json,xml.etree.ElementTree as ET
import polib
root=Path('/Users/jameelkhabaze/Documents/Codex/JAKH-ERP/wt-plant/addons')
translations={'Construction':'الإنشاءات','Construction dashboards':'لوحات متابعة الإنشاءات','Executive portfolio':'محفظة المشاريع التنفيذية','Project control':'رقابة المشروع','Plant & equipment':'الآليات والمعدات','Procurement & stores':'المشتريات والمخازن','Commercial & cash':'العقود والتدفقات النقدية','Quality & HSE':'الجودة والصحة والسلامة والبيئة','Your permitted records only':'السجلات المصرح لك بها فقط','Your projects only':'مشاريعك المصرح بها فقط','As of':'حتى تاريخ','Dataset refreshed':'آخر تحديث للبيانات','Project':'المشروع','Revised Budget':'الميزانية المعدلة','Actual':'التكلفة الفعلية','Forecast':'التكلفة المتوقعة','Margin':'الهامش','Budget':'الميزانية','Commitment':'الالتزام','Certified':'المعتمد بالشهادات','Worked Hours':'ساعات العمل','Idle Hours':'ساعات التوقف','Recorded Hours':'الساعات المسجلة','Quantity':'الكمية','Reserved Quantity':'الكمية المحجوزة','Billed':'المفوتر','  Count':'العدد','__count':'العدد','Combined guarantee cover can be reduced by':'مقدار تخفيض إجمالي تغطية الضمانات','Material returned':'المواد المرتجعة','Site stock sent out':'مخزون مرسل من الموقع','My scheduled reports':'تقاريري المجدولة','Recipient designations':'المسميات الوظيفية للمستلمين','Report':'التقرير','Month-end project pack':'حزمة المشروع لنهاية الشهر','Plant utilisation':'استخدام الآليات','Preliminaries recovery':'استرداد تكاليف الأعمال التمهيدية','Approve the previous month-end snapshot before scheduling its project pack.':'اعتمد لقطة نهاية الشهر السابق قبل جدولة حزمة المشروع الخاصة بها.','Each active person with a selected access preset receives their own permission-filtered snapshot in the app. No email is sent.':'يتلقى كل مستخدم نشط ضمن صلاحيات الوصول المحددة لقطته الخاصة وفق صلاحياته داخل التطبيق، دون إرسال بريد إلكتروني.'}
for module in ['jakh_operations','jakh_resources','jakh_workflow','jakh_core']:
 path=root/module/'i18n/ar.po';po=polib.pofile(str(path));existing={x.msgid:x for x in po}
 def add(term, occurrence, marker=''):
  entry=existing.get(term)
  if not entry:
   if term not in translations:print('MISSING',module,repr(term));return
   entry=polib.POEntry(msgid=term,msgstr=translations[term]);po.append(entry);existing[term]=entry
  if occurrence not in entry.occurrences:entry.occurrences.append(occurrence)
  if marker and marker not in entry.comment:entry.comment=(entry.comment+'\n'+marker).strip()
 for f in (root/module/'data/dashboards').glob('*.json'):
  d=json.loads(f.read_text());terms={d['sheets'][0]['name'],'Your permitted records only','As of','Project'}
  if d.get('lists'):terms.add('Dataset refreshed')
  terms.update(c['data']['title']['text'] for c in d['sheets'][0]['figures'])
  for term in terms:add(term,('code:addons/'+module+'/data/dashboards/'+f.name,'0'),'odoo-javascript')
 for f in [root/module/'data/construction_dashboards.xml',root/module/'views/report_distribution_views.xml']:
  if not f.exists():continue
  for rec in ET.parse(f).iter('record'):
   for el in rec.iter():
    if el.tag=='field' and el.get('name') in ('name','purpose','audience') and el.text and len(list(el))==0:
     add(el.text,('model:'+rec.get('model')+','+el.get('name')+':'+module+'.'+rec.get('id'),''))
  for el in ET.parse(f).iter('menuitem'):add(el.get('name'),('model:ir.ui.menu,name:'+module+'.'+el.get('id'),''))
 for f in (root/module).rglob('*.py'):
  if 'tests' in f.parts:continue
  for node in ast.walk(ast.parse(f.read_text())):
   if isinstance(node,ast.Call) and node.args and getattr(node.func,'attr',None)=='_' and isinstance(node.args[0],ast.Constant) and isinstance(node.args[0].value,str):
    term=node.args[0].value
    if term not in existing or f.name=='report_distribution.py':add(term,('code:addons/'+module+'/'+str(f.relative_to(root/module)),str(node.lineno)),'odoo-python')
 for term in ['Material returned','Site stock sent out'] if module=='jakh_workflow' else []:
  add(term,('model:ir.model.fields.selection,name:'+module+'.selection__jakh_demobilisation_return__kind__'+('material_return' if term=='Material returned' else 'store_transfer'),''))
 po.save()
