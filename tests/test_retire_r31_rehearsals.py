"""Cleanup refuses reference, recovery, concurrent-change and archive failures."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('retire_r31',ROOT/'deploy/cleanup/retire_r31_rehearsals.py')
M=importlib.util.module_from_spec(spec);spec.loader.exec_module(M)
VERIFY_LIVE=M.verify_live
ARCHIVE=M.archive


class RetireR31(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.home=Path(self.temp.name).resolve();self.work=self.home/'journal';self.work.mkdir()
        self.root=self.home/next(iter(M.ATTEMPTS));self.root.mkdir(mode=0o700)
        parent,image=M.ATTEMPTS[self.root.name]
        self.state={'source':'e'*40,'root':self.root.name,'committed':False,'database_changed':False,
                    'original_stopped':False,'rolled_back':True,'parent_app':parent,'parent_image':image,'bucket':M.BUCKET}
        self.save()
        for name in M.COPIES:
            (self.root/name).mkdir();(self.root/name/'fixture').write_text('fictional rehearsal only')
        (self.root/'diagnostic.private.log').write_text('retained diagnostic')
        self.info={'Id':'live','Name':'/'+M.LIVE,'Image':M.LIVE_IMAGE_PREFIX+'a'*52,
                   'State':{'Running':True},'Mounts':[],'Config':{},'Args':[]}
        for p in (patch.object(M,'containers',return_value=[self.info]),
                  patch.object(M,'verify_live'),patch.object(M,'references',return_value=([],'')),
                  patch.object(M,'archive',return_value={'cloud_readback_verified':True})):
            p.start();self.addCleanup(p.stop)

    def save(self):
        (self.root/'state.private.json').write_text(json.dumps(self.state))

    def test_success_is_replay_safe_and_retains_controls_and_services(self):
        result=M.cleanup(self.home,self.work)
        self.assertEqual(len(result['removed_copies']),2)
        self.assertTrue(result['passed'])
        self.assertFalse(result['services_changed']);self.assertFalse(result['images_removed']);self.assertFalse(result['volumes_removed'])
        self.assertTrue((self.root/'state.private.json').is_file())
        self.assertTrue((self.root/'diagnostic.private.log').is_file())
        self.assertEqual(M.cleanup(self.home,self.work)['removed_copies'],[])

    def test_every_archive_must_finish_before_first_removal(self):
        with patch.object(M,'archive',side_effect=[{'cloud_readback_verified':True},RuntimeError('readback failure')]):
            with self.assertRaises(RuntimeError):M.cleanup(self.home,self.work)
        self.assertTrue(all((self.root/n).exists() for n in M.COPIES))

    def test_false_archive_receipt_cannot_authorize_removal(self):
        with patch.object(M,'archive',return_value={'cloud_readback_verified':False}):
            with self.assertRaises(RuntimeError):M.cleanup(self.home,self.work)
        self.assertTrue(all((self.root/n).exists() for n in M.COPIES))

    def test_successful_or_changed_database_is_never_disposable(self):
        for key,value in [('committed',True),('database_changed',True),('original_stopped',True),
                          ('rolled_back',False),('parent_image','other'),('bucket','gs://other'),('source','bad')]:
            with self.subTest(key=key):
                old=self.state[key];self.state[key]=value;self.save()
                with self.assertRaises(RuntimeError):M.cleanup(self.home,self.work)
                self.state[key]=old;self.save()
        self.assertTrue(all((self.root/n).exists() for n in M.COPIES))

    def test_mounted_or_configured_copies_stay_in_place(self):
        target=self.root/'sandbox'
        for refs in (([target/'pgdata'],''),([self.root],''),([],str(target)),([],str(self.root))):
            with patch.object(M,'references',return_value=refs),self.assertRaises(RuntimeError):
                M.cleanup(self.home,self.work)
        self.assertTrue(target.exists())

    def test_symlink_is_never_followed_for_cleanup(self):
        target=self.root/'sandbox';import shutil;shutil.rmtree(target)
        retained=self.home/'retained';retained.mkdir();target.symlink_to(retained,target_is_directory=True)
        with self.assertRaises(RuntimeError):M.cleanup(self.home,self.work)
        self.assertTrue(retained.exists())

    def test_concurrent_content_or_container_change_prevents_removal(self):
        def archive(p,*args):
            if p.name=='preflight-before':(self.root/'sandbox/fixture').write_text('changed')
            return {'cloud_readback_verified':True}
        with patch.object(M,'archive',side_effect=archive),self.assertRaises(RuntimeError):M.cleanup(self.home,self.work)
        self.assertTrue(all((self.root/n).exists() for n in M.COPIES))
        changed={**self.info,'Image':'other'}
        with patch.object(M,'containers',side_effect=[[self.info],[changed]]),self.assertRaises(RuntimeError):
            M.cleanup(self.home,self.work)
        self.assertTrue(all((self.root/n).exists() for n in M.COPIES))

    def test_live_receipt_requires_current_image_and_restore_acceptance(self):
        folder=self.home/M.LIVE_DIRECTORY;folder.mkdir()
        row={'image':self.info['Image'],'source':M.LIVE_SOURCE,'release':'jakh-demo-20261114-r31',
             **{k:True for k in ('passed','nightly_restore_verified','daily_backup_restore_verified','timers_active',
                                 'studio_and_original_financial_facts_preserved','previous_release_rollback_retained')}}
        verify=VERIFY_LIVE
        runner=patch.object(M,'run',side_effect=lambda *a,**kw:b'active\nactive\n' if a[1]=='is-active' else b'')
        runner.start();self.addCleanup(runner.stop)
        (folder/'public-result.private.json').write_text(json.dumps(row));verify(self.home,[self.info])
        for key,value in [('image','sha256:'+'b'*64),('source','f'*40),('daily_backup_restore_verified',False)]:
            old=row[key];row[key]=value;(folder/'public-result.private.json').write_text(json.dumps(row))
            with self.assertRaises(RuntimeError):verify(self.home,[self.info])
            row[key]=old

    def test_archive_checks_downloaded_bytes_before_retiring_local_archive(self):
        for corrupt in (False,True):
            cloud={}
            def cp(*args,**kwargs):
                self.assertEqual(args[:3],('gcloud','storage','cp'))
                source,target=map(str,args[3:5])
                if target.startswith('gs://'):
                    cloud[target]=Path(source).read_bytes()
                else:
                    Path(target).write_bytes(b'bad download' if corrupt else cloud[source])
                return b''
            with patch.object(M,'run',side_effect=cp):
                if corrupt:
                    with self.assertRaises(RuntimeError):ARCHIVE(self.root/'sandbox',self.work)
                else:
                    receipt=ARCHIVE(self.root/'sandbox',self.work)
                    self.assertTrue(receipt['cloud_readback_verified'])
                    self.assertGreater(receipt['archive_bytes'],0)
                    self.assertEqual(len(receipt['sha256']),64)
            self.assertTrue((self.root/'sandbox/fixture').is_file())

    def test_transport_pins_the_standalone_tool_and_survives_disconnect(self):
        import hashlib
        import subprocess
        script=ROOT/'deploy/cleanup/run_retire_r31_rehearsals.sh'
        text=script.read_text()
        self.assertIn(hashlib.sha256((ROOT/'deploy/cleanup/retire_r31_rehearsals.py').read_bytes()).hexdigest(),text)
        self.assertIn('--wait --collect',text)
        self.assertIn('--after-cursor',text)
        self.assertIn('jakh-retired-cleanup-',text)
        subprocess.run(['bash','-n',str(script)],check=True)
        for forbidden in ('docker system prune','docker volume prune','docker image prune','docker builder prune'):
            self.assertNotIn(forbidden,text)


if __name__=='__main__':unittest.main()
