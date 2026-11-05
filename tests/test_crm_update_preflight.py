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
    def stage(self, candidate):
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
                       start=Mock(),healthy=Mock(return_value=True),receipt=Mock(return_value={}),report=Mock())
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
