"""Exercise the actual R43 facts contract so ordinary R47 cannot use obsolete facts."""
import ast,copy,importlib.util,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];PATH=ROOT/'deploy/release/r47_demo_launcher.py'
spec=importlib.util.spec_from_file_location('r47_live_contract',PATH);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class Startup(unittest.TestCase):
 def setUp(self):
  required=list(m.VERSIONS)+['base','web']+['native_'+str(i) for i in range(151)]
  self.assertEqual(len(required),166)
  self.f={'schema':1,'release':m.RELEASE,'candidate_image_id':m.IMAGE,'runtime_manifest_sha256':'a'*64,'config_sha256':'b'*64,'launcher_sha256':'c'*64,'marker_sha256':'d'*64,'source_manifest_sha256':'e'*64,'database':'jakh_prod','db_role':'jakh_application','db_ip':'10.79.47.2','owner_uid':2,'owner_login':'owner@synthetic.test','company_id':1,'company_name':'Synthetic company','currency':'AED','module_versions':dict(m.VERSIONS),'required_modules':required}
 def test_actual_schema_one_complete_facts_accepted(self):self.assertIs(m.validate_facts(self.f),self.f)
 def test_obsolete_schema_two_rejected(self):
  self.f['schema']=2
  with self.assertRaises(m.Hold):m.validate_facts(self.f)
 def test_missing_source_receipt_rejected(self):
  del self.f['source_manifest_sha256']
  with self.assertRaises(m.Hold):m.validate_facts(self.f)
 def test_malformed_source_receipt_digest_rejected(self):
  self.f['source_manifest_sha256']='not-a-digest'
  with self.assertRaises(m.Hold):m.validate_facts(self.f)
 def test_wrong_exact_image_rejected(self):
  self.f['candidate_image_id']='sha256:'+'0'*64
  with self.assertRaises(m.Hold):m.validate_facts(self.f)
 def test_old_160_module_inventory_rejected(self):
  self.f['required_modules']=self.f['required_modules'][:160]
  with self.assertRaises(m.Hold):m.validate_facts(self.f)
 def test_repeated_module_inventory_rejected(self):
  self.f['required_modules'][-1]=self.f['required_modules'][-2]
  with self.assertRaises(m.Hold):m.validate_facts(self.f)
 def test_stale_maintained_addon_version_rejected(self):
  self.f['module_versions']['jakh_resources']='20.0.1.35.0'
  with self.assertRaises(m.Hold):m.validate_facts(self.f)
 def test_public_db_endpoint_rejected(self):
  self.f['db_ip']='8.8.8.8'
  with self.assertRaises(m.Hold):m.validate_facts(self.f)
 def test_superuser_owner_rejected(self):
  self.f['owner_uid']=1
  with self.assertRaises(m.Hold):m.validate_facts(self.f)
 def test_actual_original_security_checks_and_serving_kept(self):
  def functions(p):return {n.name:ast.dump(n,include_attributes=False) for n in ast.parse(p.read_text()).body if isinstance(n,ast.FunctionDef)}
  original=functions(ROOT/'tests/fixtures/r43_startup_guard.py');new=functions(PATH)
  for name in ('plain','parse_config','database_guard','serve_command'):
   with self.subTest(name=name):self.assertEqual(original[name],new[name])
if __name__=='__main__':unittest.main()
