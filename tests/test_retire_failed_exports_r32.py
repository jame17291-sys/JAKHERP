"""Only exact obsolete exports may retire while current recovery and bucket protections hold."""
import importlib.util,json,pathlib,subprocess,unittest
from unittest.mock import patch
ROOT=pathlib.Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('failed_exports',ROOT/'deploy/cleanup/retire_failed_exports_r32.py')
M=importlib.util.module_from_spec(spec);spec.loader.exec_module(M)

class FailedExports(unittest.TestCase):
    def setUp(self):
        self.calls=[]
        for p in (patch.object(M,'protection',return_value={'metageneration':4}),
                  patch.object(M,'recovery_proof',return_value=('verified',)),
                  patch.object(M,'object_generation',return_value='123'),
                  patch.object(M,'description',return_value=None),
                  patch.object(M,'remaining_live_usage',return_value={'available':False}),
                  patch.object(M,'command',side_effect=self.remove)):
            p.start();self.addCleanup(p.stop)
    def remove(self,*args):
        self.calls.append(args);return subprocess.CompletedProcess(args,0,'','')
    def test_manifest_matches_owner_inventory_excluding_controls(self):
        rows=json.loads((ROOT/'handover/server-cleanup-2026-11-14/release-recovery-inventory.json').read_text())['inventory']
        self.assertEqual(M.TARGETS,tuple((r['uri'],r['bytes']) for r in rows if r['review_class']=='failed-attempt-candidate' and not r['uri'].endswith('parent-control.tar.gz')))
        self.assertEqual(sum(s for _,s in M.TARGETS),9503581534);M.validate_inventory()
    def test_default_no_deletion(self):
        self.assertTrue(M.retire()['passed']);self.assertFalse(self.calls)
    def test_exact_generation_conditional_deletion(self):
        r=M.retire(True);self.assertEqual(r['removed_live_bytes'],9503581534)
        self.assertEqual(self.calls,[('storage','rm',u,'--if-generation-match=123','--quiet') for u,_ in M.TARGETS])
    def test_changed_generation_blocks_first_delete(self):
        with patch.object(M,'object_generation',side_effect=['123']*40+['456']),self.assertRaises(RuntimeError):M.retire(True)
        self.assertFalse(self.calls)
    def test_missing_target_safe_replay(self):
        with patch.object(M,'object_generation',return_value=None):r=M.retire(True)
        self.assertEqual(r['already_absent'],40);self.assertFalse(self.calls)
    def test_changed_protected_recovery_blocks_all(self):
        with patch.object(M,'recovery_proof',side_effect=[('a',),('b',)]),self.assertRaises(RuntimeError):M.retire(True)
        self.assertFalse(self.calls)
    def test_missing_restore_gate_refuses_receipt(self):
        meta={'size':'100','generation':'123'};data={'passed':True,'source':'source','image':'sha256:'+'a'*64}
        with patch.object(M,'description',return_value=meta),patch.object(M,'command',return_value=subprocess.CompletedProcess([],0,json.dumps(data),'')),self.assertRaises(RuntimeError):M.receipt('test','source','sha256:'+'a'*64)
    def test_receipt_validates_full_hash_even_when_known_prefix(self):
        meta={'size':'100','generation':'123'};data={'passed':True,'source':'source','image':'sha256:'+'a'*64,**{g:True for g in ('nightly_restore_verified','daily_backup_restore_verified','previous_release_rollback_retained','timers_active')}}
        with patch.object(M,'description',return_value=meta),patch.object(M,'command',return_value=subprocess.CompletedProcess([],0,json.dumps(data),'')):
            self.assertEqual(M.receipt('test','source','sha256:'+'a'*12),'123')
        data['image']='sha256:'+'a'*12
        with patch.object(M,'description',return_value=meta),patch.object(M,'command',return_value=subprocess.CompletedProcess([],0,json.dumps(data),'')),self.assertRaises(RuntimeError):M.receipt('test','source','sha256:'+'a'*12)

if __name__=='__main__':unittest.main()
