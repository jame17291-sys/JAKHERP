from pinned_server import checked_hostname
import hashlib
from historical_transport import source_bytes
import importlib.util
import json
from pathlib import Path
import re
import sys
import tempfile
import unittest
from unittest.mock import patch
from types import SimpleNamespace
from contextlib import ExitStack
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'deploy/release'))
SPEC=importlib.util.spec_from_file_location('menu_review',ROOT/'deploy/release/inspect_form_navigation_failure.py')
M=importlib.util.module_from_spec(SPEC);SPEC.loader.exec_module(M)

class MenuReview(unittest.TestCase):
    def test_controller_initializes_logging_before_first_host_probe_and_cleans_only_copies(self):
        with tempfile.TemporaryDirectory() as directory, tempfile.TemporaryFile(mode='a+') as lock, ExitStack() as stack:
            home=Path(directory).resolve()
            root=home/'.jakh-releases/public-r21-live-0d480002286d';root.mkdir(parents=True,mode=0o700)
            state={'source':M.FAILED_SOURCE,'image':'sha256:'+'a'*64,'parent_image':'sha256:'+'b'*64,'parent_app':'jakh-demo-r19-live',
                   'committed':False,'database_changed':False,'original_stopped':False,'bootstrap_user':'synthetic_admin',
                   'source_files_sha256':{name:hashlib.sha256((ROOT/name).read_bytes()).hexdigest() for name in M.M.FILES}}
            (root/'state.private.json').write_text(json.dumps(state))
            def inspect(name):
                self.assertIsNotNone(M.R.WORK,'Private logging must be initialized before any inspect/run')
                self.assertTrue(M.R.WORK.is_dir())
                return {'Image':state['parent_image'],'State':{'Running':True}}
            def restore(_archives,target):
                for part in ('pg','data'):(target/part).mkdir()
            snapshot={'users':{'123':[[50,'ir.actions.act_window',4]]},'menus':{'50':'hr.menu_hr_root'},'actions':{'ir.actions.act_window:4':'hr.action_employees'}}
            stack.enter_context(patch.object(M.R,'WORK',None))
            stack.enter_context(patch.object(M.R,'inspect',side_effect=inspect))
            run=stack.enter_context(patch.object(M.R,'run',return_value=b''))
            stack.enter_context(patch.object(M.R,'restore_pair',side_effect=restore))
            stack.enter_context(patch.object(M.R,'phase'))
            stack.enter_context(patch.object(M.M.review,'ready'))
            stack.enter_context(patch.object(M.M,'cli',return_value=('MENU_REVIEW_JSON:'+json.dumps(snapshot)).encode()))
            stack.enter_context(patch.object(M.os,'getuid',return_value=0))
            stack.enter_context(patch.object(M.os,'umask'))
            stack.enter_context(patch.object(M.socket,'gethostname',return_value=checked_hostname(M)))
            stack.enter_context(patch.object(M.pwd,'getpwnam',return_value=SimpleNamespace(pw_dir=str(home))))
            stack.enter_context(patch.object(M,'open',return_value=lock,create=True))
            stack.enter_context(patch.object(M.fcntl,'flock'))
            stack.enter_context(patch.object(M.shutil,'disk_usage',return_value=SimpleNamespace(free=3*1024**3)))
            stack.enter_context(patch.object(sys,'argv',['review','--token','0d480002286d']))
            stack.enter_context(patch('builtins.print'))
            M.main()
            reviews=list(root.glob('menu-review-*'));self.assertEqual(len(reviews),1)
            result=json.loads((reviews[0]/'summary.private.json').read_text())
            self.assertEqual(result['affected_users'],0);self.assertFalse(result['public_services_changed'])
            for kind in ('before','after'):self.assertFalse((reviews[0]/kind).exists())
            for call in run.call_args_list:
                args=call.args
                self.assertNotIn(args[:2],[('docker','stop'),('docker','start'),('docker','restart')])
                if args[:2]==('docker','rm'):self.assertTrue(args[-1].startswith('jakh-menu-review-'))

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
        self.assertEqual(len(pins),39)
        for sha,path in pins:
            with self.subTest(path=path):self.assertEqual(hashlib.sha256(source_bytes(path)).hexdigest(),sha)
        self.assertIn('--token 0d480002286d',script);self.assertNotIn('--source',script)
        self.assertIn('StandardOutput=journal',script)
