import hashlib
import importlib.util
import json
from pathlib import Path
import re
import sys
import tempfile
import unittest
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'deploy/release'))
SPEC=importlib.util.spec_from_file_location('menu_review',ROOT/'deploy/release/inspect_form_navigation_failure.py')
M=importlib.util.module_from_spec(SPEC);SPEC.loader.exec_module(M)

class MenuReview(unittest.TestCase):
    def test_summary_hides_users_and_identifiers_and_keeps_action_changes(self):
        before={'users':{'123':[[50,'ir.actions.act_window',4]],'456':[[50,'ir.actions.act_window',4]]},'menus':{'50':'hr.menu_hr_root'},'actions':{'ir.actions.act_window:4':'hr.action_employees'}}
        after={'users':{'123':[[50,'ir.actions.act_window',5]],'456':[[50,'ir.actions.act_window',5]]},'menus':{'50':'hr.menu_hr_root'},'actions':{'ir.actions.act_window:5':'hr.action_manager'}}
        result=M.summarize(before,after)
        self.assertEqual(result['affected_users'],2);self.assertEqual(result['differences'][0]['users'],2)
        text=json.dumps(result)
        for value in ('123','456'):self.assertNotIn(value,text)
        self.assertIn('hr.action_manager',text);self.assertIn('hr.action_employees',text)
        self.assertEqual(M.summarize(before,before)['differences'],[])

    def test_refuses_completed_or_live_changed_or_unknown_source(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory).resolve();root.chmod(0o700)
            state={'source':M.FAILED_SOURCE,'image':'sha256:'+'a'*64,'parent_app':'jakh-demo-r19-live','committed':False,'database_changed':False,'original_stopped':False}
            M.require_state(root,state)
            for key,value in [('committed',True),('database_changed',True),('original_stopped',True),('source','b'*40),('parent_app','jakh-crm-live')]:
                with self.subTest(key=key),self.assertRaises(RuntimeError):M.require_state(root,{**state,key:value})
            root.chmod(0o755)
            with self.assertRaises(RuntimeError):M.require_state(root,state)

    def test_native_payload_is_read_only_and_source_menus_only(self):
        payload=M.payload();compile(payload,'<payload>','exec')
        self.assertIn('SET TRANSACTION READ ONLY',payload)
        self.assertNotIn('.write(',payload);self.assertNotIn('.sudo(',payload)
        self.assertIn('get_external_id()',payload)

    def test_transport_pins_all_existing_controls_and_product_files(self):
        script=(ROOT/'deploy/release/run_form_navigation_review.sh').read_text()
        pins=re.findall(r'"([a-f0-9]{64})" "\$JAKH_FORM_TOOLS/([^\"]+)"',script)
        self.assertEqual(len(pins),38)
        for sha,path in pins:
            with self.subTest(path=path):self.assertEqual(hashlib.sha256((ROOT/path).read_bytes()).hexdigest(),sha)
        self.assertIn('--token 0d480002286d',script);self.assertNotIn('--source',script)
        self.assertIn('StandardOutput=journal',script)
