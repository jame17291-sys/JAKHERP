"""The fabrication server package is complete, repeatable and refuses changed or private files."""
import hashlib
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import package_fabrication as package  # noqa: E402


class TestFabricationPackage(unittest.TestCase):

    def setUp(self):
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        self.home = Path(holder.name).resolve()
        self.folder = self.home / 'jakh-erp-fabrication-1'
        (self.folder / 'deploy').mkdir(parents=True)
        (self.folder / 'deploy/start.sh').write_text('#!/bin/bash\n')
        (self.folder / 'PACKAGE.json').write_text('{}\n')
        self.listed()

    def listed(self):
        files = sorted(path for path in self.folder.rglob('*') if path.is_file() and path.name != 'SHA256SUMS')
        (self.folder / 'SHA256SUMS').write_text(''.join(
            f'{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.relative_to(self.folder).as_posix()}\n' for path in files))

    def test_scripts_bring_what_they_import(self):
        names = package.script_closure(package.ENTRIES)
        self.assertLessEqual(set(package.ENTRIES), set(names))
        self.assertIn('build_lean_runtime', names)
        self.assertFalse([name for name in names if 'fabrication' in name or 'race' in name or 'demo' in name])
        text = (ROOT / 'deploy/Dockerfile').read_text() + (ROOT / 'deploy/container_entrypoint.py').read_text()
        started = {path.stem for path in (ROOT / 'scripts').glob('*.py') if f'scripts/{path.name}' in text}
        self.assertLessEqual(started, set(names))
        for name in package.DEPLOY:
            self.assertTrue((ROOT / 'deploy' / name).exists(), name)

    def test_the_same_files_give_the_same_archive(self):
        first = package.archive(self.folder, self.home / 'one.tar.gz')
        (self.folder / 'PACKAGE.json').touch()
        self.assertEqual(package.archive(self.folder, self.home / 'two.tar.gz'), first)
        with tarfile.open(self.home / 'one.tar.gz') as bundle:
            modes = {item.name.split('/', 1)[1]: (item.mode, item.uid, item.mtime) for item in bundle}
        self.assertEqual(modes['deploy/start.sh'], (0o755, 0, 0))
        self.assertEqual(modes['PACKAGE.json'], (0o644, 0, 0))
        with self.assertRaises(FileExistsError):
            package.archive(self.folder, self.home / 'one.tar.gz')

    def test_changed_missing_and_added_files_are_refused(self):
        self.assertEqual(package.verify(self.folder), 2)
        extra = self.folder / 'extra.txt'
        extra.write_text('x')
        with self.assertRaisesRegex(ValueError, 'extra.txt'):
            package.verify(self.folder)
        extra.unlink()
        (self.folder / 'PACKAGE.json').write_text('{"changed": 1}')
        with self.assertRaisesRegex(ValueError, 'Changed files: PACKAGE.json'):
            package.verify(self.folder)
        (self.folder / 'PACKAGE.json').unlink()
        with self.assertRaisesRegex(ValueError, 'PACKAGE.json'):
            package.verify(self.folder)

    def test_private_files_never_enter(self):
        class Found:
            returncode, stdout, stderr = 0, 'addons/x/.env\n', ''
        original, subprocess.run = subprocess.run, lambda *_args, **_options: Found
        self.addCleanup(setattr, subprocess, 'run', original)
        with self.assertRaisesRegex(ValueError, 'private or generated'):
            package.published_only(ROOT / 'addons/jakh_health')

    def test_the_standard_edition_stays_without_manufacturing(self):
        import json
        standard = json.loads((ROOT / 'deploy/runtime-modules.json').read_text())
        self.assertFalse({'mrp', package.ADDON} & set(standard['installedModules']))
        self.assertIn('mrp', standard['excludedOptionalModules'])
        self.assertFalse((ROOT / 'addons' / package.ADDON).exists())


if __name__ == '__main__':
    unittest.main()
