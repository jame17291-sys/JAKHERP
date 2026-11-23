"""Initialization dependencies must not become an addon injection route."""
import hashlib
from pathlib import Path
import tempfile
import unittest
from deploy.protected.internal_entry import initialization_metadata_path


class InitializationMetadataTests(unittest.TestCase):
    def test_customer_file_injection_and_changes_are_refused(self):
        with tempfile.TemporaryDirectory() as temporary:
            build=Path(temporary)
            root=build/'public/bootstrap_addons';root.mkdir(parents=True)
            sentinel=root/'empty.py';sentinel.write_bytes(b'')
            receipt={'initialization_only_metadata':{'empty.py':hashlib.sha256(b'').hexdigest()}}
            self.assertEqual(initialization_metadata_path(build,receipt),root)
            sentinel.write_bytes(b'print("unapproved code")')
            with self.assertRaisesRegex(ValueError,'metadata_changed'):
                initialization_metadata_path(build,receipt)
            sentinel.write_bytes(b'')
            (root/'injected.py').write_bytes(b'print("unapproved code")')
            with self.assertRaisesRegex(ValueError,'metadata_changed'):
                initialization_metadata_path(build,receipt)

    def test_root_and_nested_symlinks_are_refused(self):
        with tempfile.TemporaryDirectory() as temporary:
            build=Path(temporary);(build/'public').mkdir()
            outside=build/'outside';outside.mkdir()
            root=build/'public/bootstrap_addons';root.symlink_to(outside)
            receipt={'initialization_only_metadata':{}}
            with self.assertRaisesRegex(ValueError,'directory_refused'):
                initialization_metadata_path(build,receipt)
            root.unlink();root.mkdir();(root/'link').symlink_to(outside)
            with self.assertRaisesRegex(ValueError,'symlink_refused'):
                initialization_metadata_path(build,receipt)

    def test_legacy_fixture_has_no_new_addon_path(self):
        self.assertIsNone(initialization_metadata_path(Path('/unused'),{}))
