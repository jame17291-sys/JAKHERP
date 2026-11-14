"""Saved rehearsal diagnostics must never select live data or weaken cutover gates."""
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
SCRIPT=ROOT/'deploy/release/rehearse_saved_demo_remaining.py'
spec=importlib.util.spec_from_file_location('saved_remaining',SCRIPT)
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)


class SavedRemainingReview(unittest.TestCase):
    def fixture(self,home):
        root=Path(home).resolve()/m.ATTEMPT;root.mkdir(mode=0o700)
        clone=root/'sandbox';clone.mkdir();(clone/'pg').mkdir();(clone/'data').mkdir();(clone/'clone.conf').write_text('private fixture')
        state={'source':m.SOURCE,'parent_app':m.PARENT,'parent_image':m.PARENT_IMAGE,
               'committed':False,'database_changed':False,'original_stopped':False,'rolled_back':True,
               'image':'sha256:'+'a'*64}
        (root/'state.private.json').write_text(json.dumps(state))
        def inspect(name):
            if name==m.PARENT:return {'State':{'Running':True},'Image':m.PARENT_IMAGE}
            if name==state['image']:return {'Id':state['image']}
            return {'Mounts':[{'Source':str(clone/'pg')}]}
        return root,state,inspect

    def test_exact_inactive_failure_and_parent_are_required(self):
        self.assertEqual(m.SOURCE,'8b845fa888dc5222f65533358b309f7fbff3dd97')
        with tempfile.TemporaryDirectory() as home:
            root,state,inspect=self.fixture(home)
            with patch.object(m,'inspect',side_effect=inspect),patch.object(m,'run',return_value=b''):
                self.assertEqual(m.checked_attempt(Path(home).resolve()),(state,root/'sandbox'))
            for key,value in [('committed',True),('database_changed',True),('original_stopped',True),
                              ('rolled_back',False),('source','b'*40),('parent_app','another-app')]:
                altered={**state,key:value};(root/'state.private.json').write_text(json.dumps(altered))
                with patch.object(m,'inspect') as inspector,self.assertRaises(RuntimeError):m.checked_attempt(Path(home).resolve())
                inspector.assert_not_called()

    def test_container_references_and_symlinks_refuse_copy(self):
        with tempfile.TemporaryDirectory() as home:
            root,state,inspect=self.fixture(home)
            with patch.object(m,'inspect',side_effect=inspect),patch.object(m,'run',return_value=b'container-id'):
                with self.assertRaises(RuntimeError):m.checked_attempt(Path(home).resolve())
            (root/'sandbox/data/link').symlink_to('/tmp')
            with patch.object(m,'inspect',side_effect=inspect),patch.object(m,'run',return_value=b''):
                with self.assertRaises(RuntimeError):m.checked_attempt(Path(home).resolve())

    def test_unrecognized_cleanup_container_is_never_removed(self):
        response=subprocess.CompletedProcess([],0,stdout=json.dumps([{'Config':{'Labels':{m.LABEL:'someone-else'}}}]).encode())
        with patch.object(m.subprocess,'run',return_value=response),patch.object(m,'run') as execute:
            with self.assertRaises(RuntimeError):m.remove_own_container('private-name','expected')
            execute.assert_not_called()

    def test_private_command_failure_never_prints_captured_values(self):
        response=subprocess.CompletedProcess([],1,stdout=b'private record',stderr=b'private password')
        with patch.object(m.subprocess,'run',return_value=response):
            with self.assertRaises(RuntimeError) as caught:m.run('synthetic-command')
        self.assertNotIn('password',str(caught.exception));self.assertNotIn('record',str(caught.exception))

    def test_native_probe_rolls_back_and_reports_only_reconciliation_booleans(self):
        compile(m.CODE,'<native remaining-phase review>','exec')
        self.assertIn('env.cr.rollback()',m.CODE)
        self.assertIn('verify_financial_baseline(normal,before)',m.CODE)
        self.assertIn('operations(coverage,inputs)',m.CODE);self.assertIn('reviews(coverage,dict(coverage.records))',m.CODE)
        self.assertNotIn('commit(',m.CODE)
        self.assertIn('hashlib.sha256(patch_source).hexdigest()',m.CODE)
        self.assertIn('exec(transform_python(patch_source',m.CODE)
        self.assertIn('assert identities()==user_access_before',m.CODE)
        self.assertIn("'finance_visible_sources_match'",m.CODE)
        self.assertIn("'charge_amount_matches_expected'",m.CODE)
        source=SCRIPT.read_text()
        self.assertIn("'--network','none'",source)
        self.assertIn("'--cap-drop','ALL','--security-opt','no-new-privileges'",source)
        self.assertIn("'--read-only','--tmpfs','/tmp:rw,noexec,nosuid,size=128m'",source)
        self.assertIn("run('cp','-a','--',str(source/name),str(clone/name)",source)
        self.assertIn('assert_no_container_mounts(clone)\n        shutil.rmtree(clone)',source)
        self.assertNotIn('shutil.rmtree(source)',source)
        self.assertNotIn('systemctl',source)

    def test_launcher_is_pinned_and_survives_disconnection_with_journal_output(self):
        launcher=ROOT/'deploy/release/run_demo_remaining_review.sh';source=launcher.read_text()
        self.assertIn(hashlib.sha256(SCRIPT.read_bytes()).hexdigest(),source)
        operations=ROOT/'scripts/demo_operational_examples.py'
        self.assertEqual(m.OPERATIONS_SHA,hashlib.sha256(operations.read_bytes()).hexdigest())
        self.assertIn(m.OPERATIONS_SHA,source)
        self.assertIn('git -C "$JAKH_REVIEW_CHECKOUT" archive',source)
        self.assertIn('scripts/demo_operational_examples.py',source)
        self.assertIn('systemd-run',source);self.assertIn('journalctl',source)
        self.assertNotIn('--pipe',source)
        self.assertEqual(subprocess.run(['bash','-n',str(launcher)],capture_output=True).returncode,0)
        result=subprocess.run(['bash',str(launcher),'not-a-commit'],capture_output=True)
        self.assertEqual(result.returncode,2)
