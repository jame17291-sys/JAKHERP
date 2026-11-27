"""Superseded exports retire only with unchanged recovery and archived-history evidence."""
import importlib.util,io,json,pathlib,subprocess,unittest
from unittest.mock import patch
ROOT=pathlib.Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('superseded',ROOT/'deploy/cleanup/retire_superseded_exports_r32.py')
M=importlib.util.module_from_spec(spec);spec.loader.exec_module(M)
COMMAND=M.command

class SupersededExports(unittest.TestCase):
    def setUp(self):
        self.calls=[]
        for p in (patch.object(M,'protection',return_value={'metageneration':4}),
                  patch.object(M,'recovery_proof',return_value=('verified',)),
                  patch.object(M,'object_generation',return_value='123'),
                  patch.object(M,'description',return_value=None),
                  patch.object(M,'remaining_live_usage',return_value={'available':False}),
                  patch.object(M,'command',side_effect=self.command)):
            p.start();self.addCleanup(p.stop)
    def command(self,*args):
        self.calls.append(args);return subprocess.CompletedProcess(args,0,'','')
    def test_command_reports_progress_without_exposing_receipt_contents(self):
        M._cloud_checks=0;output=io.StringIO()
        response=subprocess.CompletedProcess([],0,'private receipt data','')
        with patch.object(M.subprocess,'run',return_value=response) as run,patch('sys.stdout',output):
            self.assertIs(COMMAND('storage','objects','describe','gs://example'),response)
        self.assertIn('cloud operation 1',output.getvalue())
        self.assertNotIn('private receipt data',output.getvalue())
        self.assertEqual(run.call_args.kwargs['timeout'],120)
    def test_interrupt_cleans_up_heartbeat_and_propagates(self):
        with patch.object(M.subprocess,'run',side_effect=KeyboardInterrupt),self.assertRaises(KeyboardInterrupt):
            COMMAND('storage','objects','describe','gs://example')
    def test_r33_recovery_protects_all_eight_current_objects(self):
        prefix=M.BUCKET+'/release-recovery/'+M.R33_FOLDER+'/'
        def metadata(uri):
            return {'bucket':M.BUCKET[5:],'name':uri[len(M.BUCKET)+1:],'size':'100','generation':'123'}
        data={'passed':True,'source':M.R33_SOURCE,'image':'sha256:'+'a'*64,'release':'jakh-demo-20261114-r33',
              'receipt_directory':'/private/'+M.R33_FOLDER,**{g:True for g in ('nightly_restore_verified','daily_backup_restore_verified','previous_release_rollback_retained','timers_active')}}
        response=subprocess.CompletedProcess([],0,json.dumps(data),'')
        with patch.object(M,'description',side_effect=metadata),patch.object(M,'command',return_value=response):
            proof=M.r33_proof();self.assertEqual(len(proof),8)
            self.assertTrue(all(uri.startswith(prefix) for uri,_,_ in proof))
        data['daily_backup_restore_verified']=False
        with patch.object(M,'description',side_effect=metadata),patch.object(M,'command',return_value=subprocess.CompletedProcess([],0,json.dumps(data),'')),self.assertRaises(RuntimeError):M.r33_proof()
    def test_r33_missing_archive_refuses(self):
        data={'passed':True,'source':M.R33_SOURCE,'image':'sha256:'+'a'*64,'release':'jakh-demo-20261114-r33',
              'receipt_directory':'/private/'+M.R33_FOLDER,**{g:True for g in ('nightly_restore_verified','daily_backup_restore_verified','previous_release_rollback_retained','timers_active')}}
        with patch.object(M,'description',side_effect=[{'size':'100','generation':'123'},{}]),patch.object(M,'command',return_value=subprocess.CompletedProcess([],0,json.dumps(data),'')),self.assertRaises(RuntimeError):M.r33_proof()
    def test_manifest_only_superseded_and_retired_history(self):
        M.validate_inventory();self.assertEqual(len(M.TARGETS),49)
        self.assertEqual(sum(s for _,s in M.TARGETS),8256817607)
        self.assertFalse(any('/historical-20261022/' in u or '/daily/' in u or '/demo-golden/' in u or '/ops/' in u or '/crm/' in u for u,_ in M.TARGETS))
        self.assertFalse({u for u,_ in M.TARGETS}&{u for u,_ in M.PROTECTED})
    def test_default_no_deletion(self):
        self.assertTrue(M.retire()['passed']);self.assertFalse(self.calls)
    def test_exact_generation_conditional_deletion(self):
        r=M.retire(True);self.assertEqual(r['removed_live_bytes'],8256817607)
        self.assertEqual(self.calls,[('storage','rm',u,'--if-generation-match=123','--quiet') for u,_ in M.TARGETS])
    def test_changed_generation_blocks_first_delete(self):
        with patch.object(M,'object_generation',side_effect=['123']*49+['456']),self.assertRaises(RuntimeError):M.retire(True)
        self.assertFalse(self.calls)
    def test_changed_recovery_blocks_all(self):
        with patch.object(M,'recovery_proof',side_effect=[('a',),('b',)]),self.assertRaises(RuntimeError):M.retire(True)
        self.assertFalse(self.calls)
    def test_absent_targets_safe_replay(self):
        with patch.object(M,'object_generation',return_value=None):r=M.retire(True)
        self.assertEqual(r['already_absent'],49);self.assertFalse(self.calls)
    def test_history_receipt_must_prove_all_19_archives(self):
        rows=[{'archive_name':u.rsplit('/',1)[1],'archive_bytes':s,'archive_sha256':'a'*64,'cloud_readback_verified':True} for u,s in M.TARGETS if '/release-history/' in u]
        meta={'size':'8741','generation':'123'}
        for invalid in (False,True):
            copy=json.loads(json.dumps(rows))
            if invalid:copy[-1]['cloud_readback_verified']=False
            response=subprocess.CompletedProcess([],0,json.dumps({'archived_folders':copy}),'')
            with patch.object(M,'description',return_value=meta),patch.object(M,'command',return_value=response):
                if invalid:
                    with self.assertRaises(RuntimeError):M.history_proof()
                else:self.assertEqual(M.history_proof(),'123')
    def test_different_history_receipt_refuses(self):
        with patch.object(M,'description',return_value={'size':'99','generation':'123'}),self.assertRaises(RuntimeError):M.history_proof()

if __name__=='__main__':unittest.main()
