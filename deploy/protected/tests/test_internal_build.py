from pathlib import Path
import tempfile
import unittest

from deploy.protected.internal_build import public_import_overlap


class UpstreamImportOverlapTests(unittest.TestCase):
    def test_empty_and_import_only_files_require_identical_upstream_content(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'__init__.py'
            for raw in (b'',b'from . import models\n'):
                path.write_bytes(raw)
                self.assertTrue(public_import_overlap(raw,path))
                self.assertFalse(public_import_overlap(raw+b'\n',path))

    def test_real_executable_bodies_never_receive_an_overlap_exception(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'x.py'
            for raw in (b'def private_logic(): return 47\n',b'VALUE=47\n',b'print(47)\n'):
                path.write_bytes(raw)
                self.assertFalse(public_import_overlap(raw,path))

    def test_symlink_to_an_identical_upstream_file_is_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'original.py';path.write_bytes(b'')
            link=Path(directory)/'link.py';link.symlink_to(path)
            self.assertFalse(public_import_overlap(b'',link))
