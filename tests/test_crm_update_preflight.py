"""A failed offline candidate must never reach live container replacement."""
import importlib.util
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

ROOT=Path(__file__).resolve().parents[1]
SPEC=importlib.util.spec_from_file_location('crm_preflight_test',ROOT/'deploy/release/crm_release.py')
M=importlib.util.module_from_spec(SPEC);SPEC.loader.exec_module(M)


class CrmUpdatePreflight(unittest.TestCase):
    def stage(self, candidate, health=True, rollback=None):
        events=[]
        def execute(*args,**kwargs):events.append(args)
        def before(*args):events.append(('offline-preflight',));return candidate(*args)
        with tempfile.TemporaryDirectory() as tmp:
            mocks=dict(modules=Mock(return_value=(Mock(),None)),read_receipt=Mock(),running=Mock(return_value=True),
                       build=Mock(return_value=('jakh-crm:012345abcdef','sha256:new')),
                       inspect=Mock(side_effect=lambda name: {'Image':'sha256:old'} if name==M.CONTAINER else None),
                       backup=Mock(return_value={'destination':'gs://synthetic/crm/','local_directory':'/var/backups/jakh/crm/synthetic'}),
                       env_text=Mock(return_value='CRM_DB=/data/crm.sqlite\n'),candidate_preflight=Mock(side_effect=before),
                       ensure_pdf=Mock(return_value='sha256:pdf'),private_file=Mock(),run=Mock(side_effect=execute),
                       start=Mock(),healthy=Mock(return_value=health),receipt=Mock(return_value={}),report=Mock(),
                       rollback_schema_state=Mock(side_effect=rollback if isinstance(rollback,Exception) else None,
                           return_value=rollback or {'image_schema':12,'database_schema':12,'compatible':True}))
            with patch.multiple(M,STATE=Path(tmp),**mocks):
                try:M.stage_update(SimpleNamespace(restart=False))
                except M.Stop as error:return events,mocks,error
                return events,mocks,None

    def test_unhealthy_candidate_leaves_live_container_and_environment_alone(self):
        def reject(*args):raise M.Stop('offline health failed')
        events,mocks,error=self.stage(reject)
        self.assertIsNotNone(error)
        mocks['backup'].assert_called_once()
        mocks['run'].assert_not_called();mocks['start'].assert_not_called()
        mocks['private_file'].assert_not_called();mocks['ensure_pdf'].assert_not_called()

    def test_successful_preflight_precedes_the_live_stop(self):
        events,mocks,error=self.stage(lambda *args:{'image':'sha256:new'})
        self.assertIsNone(error)
        self.assertLess(events.index(('offline-preflight',)),events.index(('docker','stop','--time','20',M.CONTAINER)))
        mocks['start'].assert_called_once_with('sha256:new')

    def test_changed_candidate_identity_is_refused_before_stop(self):
        events,mocks,error=self.stage(lambda *args:{'image':'sha256:other'})
        self.assertIsNotNone(error);mocks['run'].assert_not_called();mocks['private_file'].assert_not_called()

    def test_offline_health_requires_source_and_live_reconciliation(self):
        for missing in ['candidate_health','source_backup_unchanged','live_health_after']:
            proof=dict(candidate_health=True,source_backup_unchanged=True,live_health_after=True)
            proof[missing]=False
            checker=SimpleNamespace(main=Mock(return_value=proof))
            with self.subTest(missing=missing),patch.object(M,'load',return_value=checker),patch.object(M,'receipt') as receipt:
                with self.assertRaises(M.Stop):M.candidate_preflight('tag',{'local_directory':'fixture'},'env')
                receipt.assert_not_called()

    def test_failed_update_never_swaps_newer_data_into_an_old_image(self):
        events,mocks,error=self.stage(lambda *args:{'image':'sha256:new'},health=False,
            rollback={'image_schema':11,'database_schema':12,'compatible':False})
        self.assertIn('differs from previous image schema',str(error))
        self.assertNotIn(('docker','rm','--force',M.CONTAINER),events)
        self.assertNotIn(('docker','rename',M.PREVIOUS,M.CONTAINER),events)
        self.assertEqual(mocks['receipt'].call_args.args[0],'update-schema-hold')

    def test_compatible_failure_retains_the_existing_code_rollback(self):
        events,mocks,error=self.stage(lambda *args:{'image':'sha256:new'},health=False)
        self.assertIn(('docker','rm','--force',M.CONTAINER),events)
        self.assertIn(('docker','rename',M.PREVIOUS,M.CONTAINER),events)

    def test_unknown_schema_failure_preserves_new_container_and_data(self):
        events,mocks,error=self.stage(lambda *args:{'image':'sha256:new'},health=False,rollback=M.Stop('probe unavailable'))
        self.assertIn('compatibility is unknown',str(error))
        self.assertNotIn(('docker','rm','--force',M.CONTAINER),events)
        self.assertNotIn(('docker','rename',M.PREVIOUS,M.CONTAINER),events)

    def test_manual_incompatible_rollback_refuses_before_touching_live_container(self):
        with patch.object(M,'inspect',return_value={'Image':'sha256:'+'a'*64}),patch.object(M,'rollback_schema_state',
             return_value={'image_schema':11,'database_schema':12,'compatible':False}),patch.object(M,'run') as run:
            with self.assertRaisesRegex(M.Stop,'Live CRM was not stopped'):M.stage_update_rollback(None)
            run.assert_not_called()

    def test_schema_probe_uses_existing_volume_read_only_without_network(self):
        with patch.object(M,'out',side_effect=['[]','{"image_schema":11,"database_schema":12}']) as out:
            proof=M.rollback_schema_state('sha256:'+'a'*64)
            self.assertFalse(proof['compatible'])
            self.assertEqual(out.call_args_list[0].args,('docker','volume','inspect',M.VOLUME))
            args=out.call_args_list[1].args
            self.assertEqual(args[args.index('--network')+1],'none')
            self.assertIn('readonly',args[args.index('--mount')+1])
            self.assertIn('readOnly:true',args[-1])

    def test_lower_schema_does_not_silently_migrate_during_code_rollback(self):
        with patch.object(M,'out',side_effect=['[]','{"image_schema":12,"database_schema":11}']):
            self.assertFalse(M.rollback_schema_state('sha256:'+'a'*64)['compatible'])
