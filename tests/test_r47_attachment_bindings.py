import hashlib,importlib.util,re,unittest
from pathlib import Path
s=importlib.util.spec_from_file_location('audit',Path(__file__).resolve().parents[1]/'deploy/release/existing_r47_attachment_audit.py');a=importlib.util.module_from_spec(s);s.loader.exec_module(a)
class Audit(unittest.TestCase):
 def setUp(self):
  self.old=b'<svg>native-initial</svg>';self.png=b'\x89PNG\r\n\x1a\nsynthetic';self.row={'id':1,'res_model':'res.partner','res_id':7,'res_field':'image_128','url':None,'store_fname':'aa/x','checksum':hashlib.sha1(self.old).hexdigest(),'file_size':len(self.old)};self.new={**self.row,'id':2,'checksum':hashlib.sha1(self.png).hexdigest(),'file_size':len(self.png)}
 def run_audit(self,old=None,after=None,blob=None):return a.compare([old or self.row],[self.new] if after is None else after,{'res.partner/image_1920':{'ids':[7]}},{},'neutral',re.compile(rb'<svg>native-initial</svg>'),lambda r:self.old,lambda r:self.png if blob is None else blob)
 def test_recreated_native_placeholder(self):self.assertEqual(self.run_audit()['approved_artwork_rows_recreated'],1)
 def test_lost_business_document(self):
  with self.assertRaises(a.BindingChanged):self.run_audit(old={**self.row,'res_field':False},after=[])
 def test_real_photo_cannot_be_replaced(self):
  with self.assertRaises(a.BindingChanged):self.run_audit(old={**self.row,'checksum':'real-photo'})
 def test_id_reassigned(self):
  with self.assertRaises(a.BindingChanged):self.run_audit(after=[{**self.new,'id':1,'res_id':8}])
 def test_wrong_binding(self):
  with self.assertRaises(a.BindingChanged):self.run_audit(after=[{**self.new,'res_id':8}])
 def test_ambiguous_replacement(self):
  with self.assertRaises(a.BindingChanged):self.run_audit(after=[self.new,{**self.new,'id':3}])
 def test_bad_image_bytes(self):
  with self.assertRaises(a.BindingChanged):self.run_audit(blob=b'not png')
 def test_changed_bytes_checksum(self):
  with self.assertRaises(a.BindingChanged):self.run_audit(blob=self.png+b'x')
 def test_untouched_document(self):self.assertEqual(self.run_audit(old={**self.row,'res_field':False},after=[{**self.row,'res_field':False}])['unchanged_bindings'],1)
if __name__=='__main__':unittest.main()
