import copy
import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'deploy/release'))
SPEC=importlib.util.spec_from_file_location('history_cleanup',ROOT/'deploy/release/cleanup_public_history.py')
M=importlib.util.module_from_spec(SPEC);SPEC.loader.exec_module(M)


class HistoryCleanup(unittest.TestCase):
    def test_only_stopped_readonly_older_demo_app_containers_qualify(self):
        info={'Name':'/jakh-maintenance-r13-live','State':{'Running':False},'HostConfig':{'ReadonlyRootfs':True},'Mounts':[{'Name':M.R.VOLUMES['data']}]}
        self.assertTrue(M.eligible_old_container(info,Path('/private/tmp/home')))
        for key,value in [('Name','/jakh-maintenance-r14-live'),('State',{'Running':True}),('HostConfig',{'ReadonlyRootfs':False}),('Mounts',[{'Name':'another_customer'}])]:
            bad=copy.deepcopy(info);bad[key]=value
            with self.subTest(key=key):self.assertFalse(M.eligible_old_container(bad,Path('/private/tmp/home')))
        for name in ('/jakh-crm-live','/jakh-pdf-crm','/jakh-ops-db','/jakh-demo-r19-live'):
            bad=copy.deepcopy(info);bad['Name']=name;self.assertFalse(M.eligible_old_container(bad,Path('/private/tmp/home')))

    def test_live_mounted_files_parent_mounts_and_unit_references_protect_folder(self):
        root=Path('/private/tmp/history')
        self.assertTrue(M.referenced(root,[root/'web/nginx.conf'],''))
        self.assertTrue(M.referenced(root,[root.parent],''))
        self.assertTrue(M.referenced(root,[],'ExecStart='+str(root/'controller.py')))
        self.assertFalse(M.referenced(root,[Path('/other')],''))

    def test_archive_is_verified_before_caller_can_remove_source(self):
        with tempfile.TemporaryDirectory() as directory:
            parent=Path(directory);source=parent/'old';source.mkdir();(source/'file').write_text('retained source')
            work=parent/'work';work.mkdir()
            with patch.object(M.R,'verify_cloud') as verify:
                result=M.archived_tree(source,work,'gs://synthetic-private/')
                verify.assert_called_once()
            self.assertTrue(source.is_dir());self.assertTrue(result['cloud_readback_verified'])
            self.assertFalse(list(work.glob('*.tar.gz')))

    def test_changed_folder_never_gets_accepted_as_archived(self):
        with tempfile.TemporaryDirectory() as directory:
            parent=Path(directory);source=parent/'old';source.mkdir();file=source/'file';file.write_text('before')
            work=parent/'work';work.mkdir()
            with patch.object(M.R,'verify_cloud',side_effect=lambda *a:file.write_text('changed')):
                with self.assertRaises(RuntimeError):M.archived_tree(source,work,'gs://synthetic-private/')
            self.assertEqual(file.read_text(),'changed')

    def test_no_cleanup_before_cloud_backed_successful_cutover(self):
        with patch.object(M.R,'inspect') as inspect:
            with self.assertRaises(RuntimeError):M.cleanup(Path('/private/tmp/current'),{'committed':False})
            inspect.assert_not_called()
