"""Only receipt-listed immutable archive generations may be removed; bucket policies stay unchanged."""
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('offsite_r31',ROOT/'deploy/cleanup/retire_r31_offsite.py')
M=importlib.util.module_from_spec(spec);spec.loader.exec_module(M)
PROTECTION=M.protection
OBJECT_GENERATION=M.object_generation
USAGE=M.remaining_live_usage


class OffsiteRetirement(unittest.TestCase):
    def setUp(self):
        self.bucket={'name':M.BUCKET[5:],'metageneration':4,'generation':10,
            'public_access_prevention':'enforced','uniform_bucket_level_access':True,
            'lifecycle_config':{'rule':[{'action':{'type':'Delete'},'condition':{'age':35}}]},
            'soft_delete_policy':{'retentionDurationSeconds':'604800'}}
        self.generation='12345';self.calls=[];self.deleted=set()
        patches=(patch.object(M,'protection',return_value=self.bucket),
                 patch.object(M,'object_generation',return_value=self.generation),
                 patch.object(M,'hash_generation',side_effect=self.hash),
                 patch.object(M,'description',return_value=None),
                 patch.object(M,'command',side_effect=self.remove),
                 patch.object(M,'remaining_live_usage',return_value={'available':False}))
        for p in patches:p.start();self.addCleanup(p.stop)

    def hash(self,uri,generation):
        self.assertEqual(generation,self.generation)
        return next((size,sha) for name,size,sha in M.ARCHIVES if name==uri)

    def remove(self,*args):
        self.calls.append(args);return subprocess.CompletedProcess(args,0,'','')

    def test_inventory_exactly_matches_verified_owner_receipt(self):
        rows=json.loads((ROOT/'handover/server-cleanup-2026-11-14/live-result.json').read_text())['archives']
        self.assertEqual(M.ARCHIVES,tuple((r['archive_uri'],r['archive_bytes'],r['sha256']) for r in rows))
        M.validate_inventory()

    def test_default_is_read_only(self):
        result=M.retire()
        self.assertTrue(result['passed']);self.assertEqual(result['verified_live_objects'],10)
        self.assertFalse(self.calls);self.assertEqual(result['removed_live_bytes'],0)

    def test_apply_removes_only_exact_generations_not_policy(self):
        result=M.retire(apply=True)
        self.assertEqual(len(self.calls),10)
        self.assertEqual(result['removed_live_bytes'],1072903132)
        self.assertFalse(result['bucket_policy_changed']);self.assertFalse(result['permanent_erasure_confirmed'])
        for args,row in zip(self.calls,M.ARCHIVES):
            self.assertEqual(args,('storage','rm',row[0],'--if-generation-match=12345','--quiet'))

    def test_checksum_failure_on_last_archive_deletes_nothing(self):
        def check(uri,generation):
            if uri==M.ARCHIVES[-1][0]:return (0,'bad')
            return self.hash(uri,generation)
        with patch.object(M,'hash_generation',side_effect=check),self.assertRaises(RuntimeError):M.retire(True)
        self.assertFalse(self.calls)

    def test_bucket_change_before_deletion_stops_all_removal(self):
        with patch.object(M,'protection',side_effect=[self.bucket,{**self.bucket,'metageneration':5}]),self.assertRaises(RuntimeError):M.retire(True)
        self.assertFalse(self.calls)

    def test_object_generation_change_stops_all_removal(self):
        values=['12345']*10+['67890']
        with patch.object(M,'object_generation',side_effect=values),self.assertRaises(RuntimeError):M.retire(True)
        self.assertFalse(self.calls)

    def test_missing_live_objects_are_safe_replay(self):
        with patch.object(M,'object_generation',return_value=None):result=M.retire(True)
        self.assertEqual(result['already_absent'],10);self.assertEqual(result['removed_live_generations'],[])
        self.assertFalse(self.calls)

    def test_holds_and_wrong_sizes_or_identity_refuse_preflight(self):
        uri,size,sha=M.ARCHIVES[0]
        row={'bucket':M.BUCKET[5:],'name':uri[len(M.BUCKET)+1:],'size':str(size),'generation':'12345'}
        with patch.object(M,'description',return_value=row):self.assertEqual(OBJECT_GENERATION(uri,size),'12345')
        for update in ({'temporaryHold':True},{'eventBasedHold':True},{'retention':{'mode':'Locked'}},
                       {'bucket':'another'},{'size':'1'},{'generation':'bad'}):
            with patch.object(M,'description',return_value={**row,**update}),self.assertRaises(RuntimeError):OBJECT_GENERATION(uri,size)

    def test_bucket_rule_changes_are_not_silently_overridden(self):
        with patch.object(M,'description',return_value=self.bucket):PROTECTION()
        for update in ({'public_access_prevention':'inherited'},{'uniform_bucket_level_access':False},
                       {'versioning_enabled':True},{'retention_policy':{'retentionPeriod':'90'}},
                       {'soft_delete_policy':{'retentionDurationSeconds':'0'}},{'lifecycle_config':{}}):
            with patch.object(M,'description',return_value={**self.bucket,**update}),self.assertRaises(RuntimeError):PROTECTION()

    def test_stream_hash_does_not_save_archive_to_disk(self):
        HASH=spec.loader.get_code('offsite_r31');scope={'__name__':'fixture'};exec(HASH,scope)
        class Process:
            stdout=io.BytesIO(b'archive bytes')
            def kill(self):pass
            def wait(self):return 0
            def poll(self):return 0
        import hashlib
        with patch.object(scope['subprocess'],'Popen',return_value=Process()) as start:
            actual=scope['hash_generation'](M.ARCHIVES[0][0],'12345')
        self.assertEqual(actual,(13,hashlib.sha256(b'archive bytes').hexdigest()))
        self.assertEqual(start.call_args.args[0][-1],M.ARCHIVES[0][0]+'#12345')

    def test_usage_summary_never_prints_unrelated_object_names(self):
        text=('   20 2026-11-14T00:00:00Z '+M.BUCKET+'/daily/backup.tar.gz\n'
              '   50 2026-11-14T00:00:00Z '+M.BUCKET+'/private-customer-name/file.tar.gz\n')
        with patch.object(M,'command',return_value=subprocess.CompletedProcess([],0,text,'')):
            result=USAGE()
        self.assertEqual(result['bytes'],70)
        self.assertEqual(result['groups']['daily']['objects'],1)
        self.assertEqual(result['groups']['other']['bytes'],50)
        self.assertNotIn('private-customer-name',json.dumps(result))


if __name__=='__main__':unittest.main()
