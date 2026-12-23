"""Build/export guards; no Docker daemon or cloud account is used by unit tests."""
import gzip
import importlib.util
import io
from pathlib import Path
import subprocess
import tarfile
import tempfile
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('candidate_build_test', ROOT/'deploy/release/build_demo_candidate.py')
M = importlib.util.module_from_spec(SPEC); SPEC.loader.exec_module(M)


class CandidateBuild(unittest.TestCase):
    def test_source_extraction_refuses_traversal_and_symlinks(self):
        for name, kind in [('../escape', tarfile.REGTYPE), ('/absolute', tarfile.REGTYPE), ('link', tarfile.SYMTYPE)]:
            with self.subTest(name=name), tempfile.TemporaryDirectory() as tmp:
                root=Path(tmp); archive=root/'source.tar'; dest=root/'context';dest.mkdir()
                with tarfile.open(archive,'w') as writer:
                    info=tarfile.TarInfo(name);info.type=kind;info.linkname='/outside';writer.addfile(info)
                with self.assertRaises(ValueError): M.extract_source(archive,dest)
                self.assertFalse(list(dest.iterdir()))

    def test_runtime_and_dependency_checks_use_immutable_unprivileged_offline_image(self):
        with patch.object(M,'run') as run:
            M.verify_image('sha256:'+'a'*64)
        for call in run.call_args_list:
            args=call.args[0]
            self.assertIn('--network',args);self.assertEqual(args[args.index('--network')+1],'none')
            self.assertEqual(args[args.index('--user')+1],'101:101')
            self.assertIn('sha256:'+'a'*64,args)
        self.assertIn('verify_runtime(root)',M.CHECK)
        self.assertIn("assert pypdf.__version__ == '7.2.0'",M.CHECK)

    def test_current_pdf_pin_matches_container_and_ci(self):
        lock = (ROOT / 'deploy/requirements-jakh.lock.txt').read_text()
        pin = next(line.split()[0] for line in lock.splitlines() if line.startswith('pypdf=='))
        self.assertEqual(pin, 'pypdf==7.2.0')
        self.assertIn(pin, (ROOT / '.github/workflows/quality.yml').read_text().split())
        self.assertIn("else:\n    assert pypdf.__version__ == '7.2.0'", M.CHECK)

    def test_failed_docker_save_never_publishes_final_archive(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(M.subprocess,'Popen') as popen:
            process=Mock();process.stdout=io.BytesIO(b'incomplete image');process.wait.return_value=9;popen.return_value=process
            dest=Path(tmp)/'image.tar.gz'
            with self.assertRaises(RuntimeError):M.export_image('sha256:'+'b'*64,dest)
            self.assertFalse(dest.exists());self.assertTrue(dest.with_suffix('.gz.partial').exists())

    def test_valid_save_is_gzip_checked_and_checksummed_without_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(M.subprocess,'Popen') as popen:
            process=Mock();process.stdout=io.BytesIO(b'controlled image bytes');process.wait.return_value=0;popen.return_value=process
            dest=Path(tmp)/'image.tar.gz';receipt=M.export_image('sha256:'+'b'*64,dest)
            with gzip.open(dest,'rb') as stream:self.assertEqual(stream.read(),b'controlled image bytes')
            self.assertEqual(receipt['sha256'],M.sha256(dest))
            with self.assertRaises(ValueError):M.export_image('unused',dest)
            self.assertEqual(popen.call_count,1)

    def test_existing_candidate_tag_refuses_build_or_export(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(M,'output',return_value='commit'), patch.object(M,'run',return_value=Mock(stdout='image-exists')) as run:
            with self.assertRaisesRegex(ValueError,'tag already exists'):M.build(Path(tmp),Path(tmp))
            self.assertEqual(len(run.call_args_list),1)
            self.assertEqual(list(Path(tmp).iterdir()),[])

    def test_dependency_failure_stops_before_runtime_check(self):
        with patch.object(M,'run',side_effect=subprocess.CalledProcessError(1,['pip','check'])) as run:
            with self.assertRaises(subprocess.CalledProcessError):M.verify_image('immutable')
            self.assertEqual(run.call_count,1)

    def test_insufficient_docker_storage_never_creates_build_work(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(M,'output',side_effect=['commit',tmp]), patch.object(M,'run',return_value=Mock(stdout='')), patch.object(M.shutil,'disk_usage',return_value=Mock(free=1)):
            with self.assertRaisesRegex(ValueError,'8 GiB'):M.build(Path(tmp),Path(tmp))
            self.assertEqual(list(Path(tmp).iterdir()),[])

    def test_failed_candidate_validation_cannot_reach_export(self):
        real_run = subprocess.run
        with tempfile.TemporaryDirectory() as tmp:
            parent = Path(tmp)
            checkout = parent/'fixture';checkout.mkdir()
            feature = checkout/'addons/jakh_operations/models/project_workspace.py'
            feature.parent.mkdir(parents=True);feature.write_text('# isolated Git archive fixture\n')
            (checkout/'deploy').mkdir();(checkout/'deploy/Dockerfile').write_text('FROM scratch\n')
            real_run(['git','init','--quiet',str(checkout)],check=True)
            real_run(['git','-C',str(checkout),'add','.'],check=True)
            real_run(['git','-C',str(checkout),'-c','user.name=Synthetic Test','-c','user.email=fixture@example.invalid','-c','commit.gpgsign=false','commit','--quiet','-m','Synthetic build fixture'],check=True)
            fixture_commit=subprocess.check_output(['git','-C',str(checkout),'rev-parse','HEAD'],text=True).strip()
            def execute(args, **kwargs):
                if args[0] == 'git':
                    return real_run(args, **kwargs)
                value = ''
                if args[:3] == ['docker', 'info', '--format']:
                    value = str(parent)
                elif args[:3] == ['docker', 'image', 'inspect']:
                    value = 'sha256:' + 'c'*64
                return subprocess.CompletedProcess(args, 0, value, '')
            with patch.object(M, 'SOURCE', fixture_commit), patch.object(M, 'run', side_effect=execute), patch.object(M.shutil, 'disk_usage', return_value=Mock(free=20*1024**3)), patch.object(M, 'verify_image', side_effect=RuntimeError('candidate validation failed')), patch.object(M, 'export_image') as export:
                with self.assertRaisesRegex(RuntimeError, 'validation failed'):
                    M.build(checkout, parent)
                export.assert_not_called()
            contexts = list(parent.glob('jakh-demo-r17-*/source'))
            self.assertEqual(len(contexts), 1)
            self.assertFalse((contexts[0]/'work').exists())
            self.assertTrue((contexts[0]/'addons/jakh_operations/models/project_workspace.py').is_file())
