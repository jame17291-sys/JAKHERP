"""Preserve original business-document bindings; allow only reviewed demo artwork."""
import ast,hashlib,json,re
from collections import defaultdict
from pathlib import Path
from xml.etree import ElementTree

class BindingChanged(RuntimeError):pass

def compare(before,after,pictures,upstream,neutral,placeholder,old_bytes,new_bytes):
 by_id={r['id']:r for r in after};by_binding=defaultdict(list)
 for row in after:by_binding[(row['res_model'],row['res_id'],row['res_field'])].append(row)
 result={'original_rows':len(before),'unchanged_bindings':0,'compiled_asset_bindings_regenerated':0,'approved_placeholder_images_updated':0,'approved_native_vehicle_marks_updated':0,'approved_artwork_rows_recreated':0,'business_document_attachment_bindings_preserved':True}
 for old in before:
  new=by_id.get(old['id'])
  if new==old:result['unchanged_bindings']+=1;continue
  if (old.get('url') or '').startswith('/web/assets/'):
   result['compiled_asset_bindings_regenerated']+=1;continue
  key=(old['res_model'],old['res_id'],old['res_field'])
  if new is not None and (new['res_model'],new['res_id'],new['res_field'])!=key:raise BindingChanged('Original attachment ID was reassigned')
  model,rid,field=key;kind=None
  if model in ('res.partner','hr.employee') and field in ('image_1920','image_1024','image_512','image_256','image_128') and rid in pictures.get(model+'/image_1920',{}).get('ids',[]):
   blob=old_bytes(old)
   if hashlib.sha1(blob).hexdigest()==old['checksum'] and placeholder.fullmatch(blob):kind='approved_placeholder_images_updated'
  elif model=='fleet.vehicle.model.brand' and field=='image_128' and old['checksum']==upstream.get(rid):kind='approved_native_vehicle_marks_updated'
  if kind is None:raise BindingChanged('An original business-document attachment binding changed or disappeared')
  if new is None:
   matches=by_binding[key]
   if len(matches)!=1:raise BindingChanged('No unique replacement for the recorded generated artwork')
   new=matches[0];result['approved_artwork_rows_recreated']+=1
  if kind=='approved_native_vehicle_marks_updated' and new['checksum']!=neutral and rid not in pictures.get(model+'/'+field,{}).get('ids',[]):raise BindingChanged('Unreviewed vehicle artwork replacement')
  blob=new_bytes(new)
  if not blob.startswith(b'\x89PNG\r\n\x1a\n') or len(blob)>60*1024 or len(blob)!=new['file_size'] or hashlib.sha1(blob).hexdigest()!=new['checksum']:raise BindingChanged('Replacement artwork bytes do not match the native record')
  result[kind]+=1
 return result

def verify(m):
 before=json.loads((m.STATE/'before.private.json').read_bytes())['attachments'];after=m.facts()['attachments'];root=m.STATE/'rehearsal-data/filestore'/m.DB
 tree=ast.parse((m.PACKAGE/'migration/r45/scripts/demo_r45_pictures.py').read_text());node=next(n.value for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='PLACEHOLDER' for t in n.targets));placeholder=re.compile(ast.literal_eval(node.args[0]))
 pictures=json.loads(m.sql("SELECT value FROM ir_config_parameter WHERE key='jakh.sales_demo.r45_pictures.v1';"))['pictures']
 ids=json.loads(m.sql("SELECT json_object_agg(name,res_id) FROM ir_model_data WHERE module='fleet' AND model='fleet.vehicle.model.brand';"));addons=m.PACKAGE/'runtime/vendor/jakh_erp/addons';upstream={}
 for record in ElementTree.parse(addons/'fleet/data/fleet_cars_data.xml').iter('record'):
  image=record.find("field[@name='image_128']")
  if record.get('model')=='fleet.vehicle.model.brand' and image is not None and image.get('file') and record.get('id') in ids:
   path=Path(image.get('file'));m.require(not path.is_absolute() and '..' not in path.parts,'unsafe_upstream_image');upstream[ids[record.get('id')]]=hashlib.sha1((addons/path).read_bytes()).hexdigest()
 neutral=hashlib.sha1((m.PACKAGE/'migration/r45/addons/jakh_resources/static/img/neutral_make.png').read_bytes()).hexdigest()
 def blob(row):
  name=row.get('store_fname');m.require(isinstance(name,str) and re.fullmatch('[a-f0-9]{2}/[a-f0-9]{40}',name),'unverifiable_original_or_replacement_artwork');return (root/name).read_bytes()
 report=compare(before,after,pictures,upstream,neutral,placeholder,blob,blob)
 # Validate final artwork against the actual recorded drawing recipe, using the
 # CURRENT R47 models. No older ERP is run against the upgraded database.
 code="""import importlib,json,sys
from jakh_erp import api
sys.path.insert(0,'/opt/jakh-r47-migration/r45/scripts')
from extend_demo_readiness import require_demo
from seed_construction_demo import offline_only
owner=env.ref('base.user_admin');manifest=json.loads(env['ir.config_parameter'].sudo().get_str('jakh.sales_demo.manifest'));normal=api.Environment(env.cr,owner.id,{'allowed_company_ids':[manifest['company_id']],'lang':'en_US','tz':'Asia/Dubai'});require_demo(normal)
with offline_only():result=importlib.import_module('demo_r45_pictures').verify(normal)
assert result['new_rows_created']==0
env.cr.rollback()
print('R47_RESULT:'+json.dumps({'recorded_native_artwork_verified':True,'new_rows_created':0}))
"""
 app='jakh-r47-existing-20261123-app';was_running=bool(m.inspect(app) and m.inspect(app)['State']['Running'])
 if was_running:m.cmd('docker','stop','--time','45',app)
 try:proof=m.shell('r47',code,'final-native-artwork-readonly')
 finally:
  if was_running:m.cmd('docker','start',app)
 m.require(proof['recorded_native_artwork_verified'] is True,'artwork_recipe_verification_failed');report.update(proof);m.private('attachment-binding-review.private.json',report);m.event('business_documents_and_reviewed_artwork_verified',**report);return report
