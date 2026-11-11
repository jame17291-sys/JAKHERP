"""Exact failed-copy cleanup refuses identity, reference and cloud mismatches."""
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'deploy/release'))
spec=importlib.util.spec_from_file_location('failed_r24_cleanup',ROOT/'deploy/release/cleanup_failed_r24_rehearsal.py')
M=importlib.util.module_from_spec(spec);spec.loader.exec_module(M)

class FailedR24Cleanup(unittest.TestCase):
    def setUp(self):
        self.temporary=tempfile.TemporaryDirectory();self.addCleanup(self.temporary.cleanup)
        self.home=Path(self.temporary.name).resolve()
        self.root=self.home/M.FOLDER;self.root.mkdir(mode=0o700)
        self.work=self.home/'journal';self.work.mkdir(mode=0o700)
        self.state={'source':M.SOURCE,'committed':False,'database_changed':False,'original_stopped':False,
                    'rolled_back':True,'parent_app':M.PARENT,'parent_image':M.IMAGE,'bucket':M.BUCKET}
        self.save()
        for name in ('sandbox','preflight-before'):
            (self.root/name).mkdir();(self.root/name/'fixture').write_text('disposable')
        (self.root/'diagnostic.private.log').write_text('retain')
        for target,kwargs in [(patch.object(M.R,'WORK',self.work),{}),
                              (patch.object(M.R,'inspect',return_value={'Image':M.IMAGE,'State':{'Running':True}}),{}),
                              (patch.object(M.H,'all_containers',return_value=[]),{}),
                              (patch.object(M.H,'archived_tree',return_value={'cloud_readback_verified':True}),{})]:
            target.start();self.addCleanup(target.stop)

    def save(self):
        (self.root/'state.private.json').write_text(json.dumps(self.state))

    def test_success_retains_controls_logs_and_never_removes_images_or_volumes(self):
        report=M.cleanup(self.home)
        self.assertEqual(report['removed_directories'],['sandbox','preflight-before'])
        self.assertTrue((self.root/'diagnostic.private.log').exists())
        self.assertTrue((self.root/'state.private.json').exists())
        self.assertFalse(report['live_data_or_images_removed'])
        self.assertFalse(report['services_changed'])
        self.assertEqual(M.cleanup(self.home)['removed_directories'],[])

    def test_cloud_failure_leaves_both_copies(self):
        with patch.object(M.H,'archived_tree',side_effect=[{'cloud_readback_verified':True},RuntimeError('cloud mismatch')]):
            with self.assertRaises(RuntimeError):M.cleanup(self.home)
        self.assertTrue((self.root/'sandbox').exists());self.assertTrue((self.root/'preflight-before').exists())

    def test_stopped_container_mount_also_blocks_cleanup(self):
        stopped={'State':{'Running':False},'Mounts':[{'Source':str(self.root/'sandbox/data')}]}
        with patch.object(M.H,'all_containers',return_value=[stopped]):
            with self.assertRaises(RuntimeError):M.cleanup(self.home)
        self.assertTrue((self.root/'sandbox').exists())

    def test_changed_copy_after_upload_is_retained(self):
        def archive(path,*args):
            if path.name=='preflight-before':(self.root/'sandbox/fixture').write_text('changed')
            return {'cloud_readback_verified':True}
        with patch.object(M.H,'archived_tree',side_effect=archive):
            with self.assertRaises(RuntimeError):M.cleanup(self.home)
        self.assertTrue((self.root/'sandbox').exists());self.assertTrue((self.root/'preflight-before').exists())

    def test_wrong_state_cannot_turn_cleanup_into_current_release_removal(self):
        for key,value in [('committed',True),('database_changed',True),('original_stopped',True),('source','a'*40),('rolled_back',False),('bucket','gs://other')]:
            original=self.state[key];self.state[key]=value;self.save()
            with self.subTest(key=key),self.assertRaises(RuntimeError):M.cleanup(self.home)
            self.state[key]=original
        self.assertTrue((self.root/'sandbox').exists())

    def test_symlinked_copy_is_never_eligible(self):
        import shutil
        shutil.rmtree(self.root/'sandbox')
        (self.home/'retained').mkdir();(self.root/'sandbox').symlink_to(self.home/'retained',target_is_directory=True)
        with self.assertRaises(RuntimeError):M.cleanup(self.home)
        self.assertTrue((self.home/'retained').exists())
