from pathlib import Path
import stat
import subprocess
import tempfile
import unittest

from deploy.protected.prepare_host_eval import prepare


ROOT=Path(__file__).resolve().parents[3]


class HostEvalPreparationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        (ROOT/'work').mkdir(mode=0o700,exist_ok=True)

    def test_operator_package_contains_ciphertext_and_public_verification_only(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'work') as temporary:
            repository=Path(temporary)/'source';repository.mkdir()
            def git(*args):
                return subprocess.check_output(['git','-C',str(repository),*args],stderr=subprocess.DEVNULL)
            git('init');git('config','user.name','Synthetic protection test');git('config','user.email','fixture@example.invalid')
            addon=repository/'addons/jakh_fixture';addon.mkdir(parents=True)
            (addon/'__manifest__.py').write_text("{'name':'Synthetic fixture','license':'LGPL-3'}")
            (addon/'__init__.py').write_text('from . import models\n')
            (addon/'models.py').write_text('def total(quantity, rate): return quantity * rate\n')
            git('add','addons');git('commit','-m','Owned synthetic protection fixture')
            (repository/'work').mkdir()
            destination=repository/'work/fresh'
            receipt=prepare(repository,destination)
            package=destination/'operator-package'
            self.assertEqual({p.name for p in package.iterdir()},
                {'erp.bundle.json','expected-manifest.json','release-public-key.bin'})
            for name in ('bundle-key.bin','signer.bin'):
                private=destination/'author-private'/name
                self.assertEqual(stat.S_IMODE(private.stat().st_mode),0o600)
                self.assertTrue(all(private.read_bytes() not in path.read_bytes() for path in package.iterdir()))
            self.assertEqual(receipt['encrypted_python_files'],2)
            self.assertFalse(receipt['host_owner_extraction_tested'])
            self.assertFalse(receipt['cloud_vm_started'])
            self.assertFalse(receipt['customer_distribution_approved'])

    def test_existing_destination_is_never_overwritten(self):
        with tempfile.TemporaryDirectory(dir=ROOT/'work') as temporary:
            directory=Path(temporary)/'existing';directory.mkdir()
            canary=directory/'preserve';canary.write_bytes(b'owned-preserved-content')
            with self.assertRaisesRegex(ValueError,'new_host_evaluation_directory_required'):
                prepare(ROOT,directory)
            self.assertEqual(canary.read_bytes(),b'owned-preserved-content')
