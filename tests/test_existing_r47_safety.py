"""Failure cases for preserving the retained demo during an ordinary upgrade."""
import copy,hashlib,importlib.util,json,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('existing_r47',ROOT/'deploy/release/rehearse_existing_r47.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class Preservation(unittest.TestCase):
 def setUp(self):
  self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup);self.root=Path(self.t.name);self.p=patch.object(m,'STATE',self.root);self.p.start();self.addCleanup(self.p.stop)
  self.before={'account_move':[{'id':1,'amount_total':100,'invoice_partner_display_name':'Previous','write_uid':2,'write_date':'old'}],'account_move_line':[{'id':4,'balance':100}],'jakh_project_control_entry':[{'id':3,'amount':100}],'users':[{'id':2,'login':'owner@synthetic.test','password':'synthetic-verifier','active':True,'share':False,'partner_id':3}]};self.after=copy.deepcopy(self.before)
  raw=b'synthetic attachment';self.name=hashlib.sha1(raw).hexdigest();self.rel=self.name[:2]+'/'+self.name;self.file=self.root/'rehearsal-data/filestore/jakh_prod'/self.rel;self.file.parent.mkdir(parents=True);self.file.write_bytes(raw)
  (self.root/'baseline').mkdir();(self.root/'baseline/manifest.json').write_text(json.dumps({'attachment_inventory':{self.rel:{'bytes':len(raw),'sha1':self.name}}}))
 def test_preserves_original_rows_and_file(self):self.assertTrue(m.preserve(self.before,self.after)['physical_attachments']['preserved'])
 def test_permits_only_accounting_display_update(self):
  self.after['account_move'][0].update(invoice_partner_display_name='New label',write_uid=3,write_date='new');self.assertTrue(m.preserve(self.before,self.after)['account_move']['preserved'])
 def test_rejects_changed_invoice_amount(self):
  self.after['account_move'][0]['amount_total']=99
  with self.assertRaises(m.Stop):m.preserve(self.before,self.after)
 def test_rejects_changed_ledger_balance(self):
  self.after['account_move_line'][0]['balance']=99
  with self.assertRaises(m.Stop):m.preserve(self.before,self.after)
 def test_rejects_changed_project_cost(self):
  self.after['jakh_project_control_entry'][0]['amount']=99
  with self.assertRaises(m.Stop):m.preserve(self.before,self.after)
 def test_rejects_lost_original_row(self):
  self.after['account_move_line']=[]
  with self.assertRaises(m.Stop):m.preserve(self.before,self.after)
 def test_rejects_changed_existing_password(self):
  self.after['users'][0]['password']='different-synthetic-verifier'
  with self.assertRaises(m.Stop):m.preserve(self.before,self.after)
 def test_rejects_changed_account_login(self):
  self.after['users'][0]['login']='different@synthetic.test'
  with self.assertRaises(m.Stop):m.preserve(self.before,self.after)
 def test_rejects_changed_file_bytes(self):
  self.file.write_bytes(b'changed')
  with self.assertRaises(m.Stop):m.preserve(self.before,self.after)
 def test_rejects_missing_file(self):
  self.file.unlink()
  with self.assertRaises(m.Stop):m.preserve(self.before,self.after)
 def test_accepts_additional_new_rows(self):
  self.after['account_move'].append({'id':9,'amount_total':100});self.assertTrue(m.preserve(self.before,self.after)['account_move']['preserved'])
 def test_wrong_host_refused_before_commands(self):
  with patch.object(m.os,'geteuid',return_value=0),patch.object(m.socket,'gethostname',return_value='wrong-host'),patch.object(m,'cmd') as command:
   with self.assertRaises(m.Stop):m.preflight()
   command.assert_not_called()
 def test_unlabelled_container_is_never_stopped(self):
  with patch.object(m,'inspect',return_value={'Config':{'Labels':{}},'State':{'Running':True}}),patch.object(m,'cmd') as command:
   with self.assertRaises(m.Stop):m.stop_clone()
   command.assert_not_called()
if __name__=='__main__':unittest.main()
