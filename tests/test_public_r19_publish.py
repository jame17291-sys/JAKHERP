import copy
import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
# Superseded transports keep their accepted bytes (tests/fixtures/r29), e.g. release.py before
# the PDF service gained --init on 15 November 2026.
sys.path.insert(0,str(Path(__file__).resolve().parent))
from historical_transport import source_bytes  # noqa: E402
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'deploy/release'))
SPEC=importlib.util.spec_from_file_location('publish_r19',ROOT/'deploy/release/publish_public_r19.py')
M=importlib.util.module_from_spec(SPEC);SPEC.loader.exec_module(M)


def receipt():
    return {'stage':'r19-original-role-candidate-readiness','passed':True,'image':M.R.IMAGE,'token':M.C.TOKEN,
            'other_original_business_fields_unchanged':True,'studio_manual_fields_and_published_views_unchanged':True,
            'new_public_guard_verified':True,'pdf_refuses_without_token':True,'native_owner_forms':5,
            'native_performance_guard':{'passed':True},'governed_pdfs':{'en_US':{'pdf':True},'ar_001':{'pdf':True}},
            'http':{'login_status':200,'evented_ready':True}}


class PublicPublish(unittest.TestCase):
    def test_missing_or_mismatched_hosted_acceptance_blocks(self):
        M.require_receipt(receipt())
        for key,value in [('passed',False),('image','different'),('new_public_guard_verified',False),('studio_manual_fields_and_published_views_unchanged',False),('native_owner_forms',0),('native_performance_guard',{'passed':False})]:
            item=receipt();item[key]=value
            with self.subTest(key=key),self.assertRaises(RuntimeError):M.require_receipt(item)

    def test_native_audit_actor_and_transaction_window_are_bounded(self):
        before={'account_move':{'private-id':{'write_uid':2,'write_date':'2026-10-01T00:00:00'}}}
        after={'account_move':{'private-id':{'write_uid':1,'write_date':'2026-11-10T08:00:30'}}}
        args=('2026-11-10T08:00:00','2026-11-10T08:01:00')
        result=M.verify_audit(before,after,*args)
        self.assertEqual(result['account_move']['changed_rows'],1);self.assertNotIn('private-id',str(result))
        for bad in ({'write_uid':2,'write_date':'2026-11-10T08:00:30'},{'write_uid':1,'write_date':'2026-10-01T00:00:00'}):
            with self.subTest(bad=bad),self.assertRaises(RuntimeError):M.verify_audit(before,{'account_move':{'private-id':bad}},*args)
        with self.assertRaises(RuntimeError):M.verify_audit(before,{'account_move':{}},*args)

    def test_studio_contents_and_unexpected_user_preference_changes_block(self):
        old={'tour':{'2':True,'3':False},'manual_fields':'same','custom_views':'same'}
        new=copy.deepcopy(old);new['tour']['2']=False;M.check_scalar(old,new)
        for key in ('manual_fields','custom_views'):
            bad=copy.deepcopy(old);bad[key]='different'
            with self.subTest(key=key),self.assertRaises(RuntimeError):M.check_scalar(old,bad)
        bad=copy.deepcopy(old);bad['tour']['3']=True
        with self.assertRaises(RuntimeError):M.check_scalar(old,bad)

    def test_different_customer_target_refused(self):
        cfg={'db_container':M.R.DB,'database':'jakh_prod','data_volume':M.R.VOLUMES['data'],'app_network':M.PUBLIC_NET,'app_alias':'app','hostname':'demo.jakh.net','gateway':'jakh-public-gateway-1'}
        M.require_reset_target(cfg);cfg['data_volume']='another_customer'
        with self.assertRaises(RuntimeError):M.require_reset_target(cfg)

    def test_completed_release_cannot_silently_restore_old_data(self):
        with patch.object(M.R,'run') as run:
            with self.assertRaises(RuntimeError):M.rollback(Path('/unused'),{'committed':True})
            run.assert_not_called()

    def test_foreign_container_stops_rollback_before_any_delete(self):
        with patch.object(M,'exists',return_value=True),patch.object(M.R,'inspect',return_value={'Image':'unrelated'}),patch.object(M.R,'run') as run:
            with self.assertRaises(RuntimeError):M.rollback(Path('/unused'),{})
            run.assert_not_called()

    def test_bad_checkpoint_checksum_never_reaches_destructive_restore(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);(root/'before').mkdir();(root/'before/pg.tar').write_bytes(b'untrusted')
            with patch.object(M.R,'run') as run:
                with self.assertRaises(RuntimeError):M.restore_checkpoint(root,{'checkpoint':{'pg.tar':'0'*64}})
                run.assert_not_called()

    def test_new_app_has_no_public_alias_before_checks_and_logs_are_bounded(self):
        with patch.object(M.R,'digest',return_value='a'*64):
            args=M.app_args(Path('/private/tmp/release'),Path('/config'),Path('/facts'),'demo-data',M.DB_NET,M.DB_IP,M.APP,0)
        self.assertNotIn(M.PUBLIC_NET,args);self.assertNotIn('--network-alias',args)
        self.assertIn('max-size=10m',args);self.assertIn('max-file=3',args)
        self.assertEqual(args[args.index('--cron-threads')+1],'0')

    def test_nightly_restore_rehearsal_refuses_the_public_database(self):
        with patch.object(M.R,'run') as run:
            with self.assertRaises(RuntimeError):M.restore_golden_copy(M.R.DB,'bootstrap','app',Path('/copy'),Path('/golden'))
            run.assert_not_called()

    def test_exported_stream_is_gzipped_verified_and_local_duplicate_removed(self):
        import io,gzip
        class Process:
            stdout=io.BytesIO(b'synthetic image archive')
            def wait(self,*a,**k):return 0
            def poll(self):return 0
            def kill(self):raise AssertionError('completed export should not be killed')
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            def verify(path,destination):self.assertEqual(gzip.decompress(path.read_bytes()),b'synthetic image archive')
            with patch.object(M.subprocess,'Popen',return_value=Process()),patch.object(M.R,'verify_cloud',side_effect=verify):
                result=M.export_image(root,M.R.IMAGE,'gs://synthetic-private/')
            self.assertTrue(result['cloud_readback_verified']);self.assertFalse(list(root.glob('*.tar.gz')))

    def test_custom_values_on_models_outside_financial_checklist_are_protected(self):
        import json
        def sql(db,user,query):
            if "pg_tables" in query:return '[]'
            if "information_schema.columns" in query and "ir_model_fields" not in query:return '[]'
            if "ir_model_fields" in query:return json.dumps([{'table':'jakh_estimate','column':'x_client_reference'}])
            raise AssertionError(query)
        with patch.object(M.R,'sql',side_effect=sql):
            self.assertEqual(M.business_columns('synthetic-db','reader'),{'jakh_estimate':['id','x_client_reference']})

    def test_publication_transport_pins_all_payload_files(self):
        import hashlib,re
        source=(ROOT/'deploy/release/run_public_r19_publish.sh').read_text()
        pins=re.findall(r'"([a-f0-9]{64})" "\$JAKH_PUBLIC_TOOLS/([^"]+)"',source)
        self.assertEqual(len(pins),11)
        for sha,path in pins:
            with self.subTest(path=path):self.assertEqual(hashlib.sha256(source_bytes(path)).hexdigest(),sha)
