"""Reject unsafe clean-build requests before emitting a deployable directory."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from build_clean_runtime import build_clean_runtime


class CleanRuntimeTests(unittest.TestCase):
    def fixture(self, directory):
        root = Path(directory)
        profile = root / 'profile.json'
        profile.write_text(json.dumps({'schema': 1, 'languages': ['ar_001', 'en_US'],
            'installedModules': ['base', 'web'], 'excludedOptionalModules': {'unused': 'Outside the reviewed scope'}}))
        addons = root / 'addons'; addons.mkdir()
        archive = root / 'vendor.tar.gz'; archive.write_bytes(b'Untrusted archive content')
        return root, profile, addons, archive

    def test_existing_directory_and_its_files_are_never_overwritten(self):
        with tempfile.TemporaryDirectory() as directory:
            root, profile, addons, archive = self.fixture(directory)
            target = root / 'retained'; target.mkdir(); (target / 'evidence').write_text('retained')
            with self.assertRaisesRegex(ValueError, 'must be NEW'):
                build_clean_runtime(archive, target, profile_path=profile, custom_addons=addons)
            self.assertEqual((target / 'evidence').read_text(), 'retained')

    def test_a_corrupt_vendor_archive_emits_no_runtime_and_cleans_temporary_files(self):
        with tempfile.TemporaryDirectory() as directory:
            root, profile, addons, archive = self.fixture(directory)
            before = set(root.iterdir())
            with self.assertRaisesRegex(ValueError, 'reviewed lock'):
                build_clean_runtime(archive, root / 'candidate', profile_path=profile, custom_addons=addons)
            self.assertEqual(set(root.iterdir()), before)

    def test_cleanup_without_an_explicit_exclusion_policy_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root, profile, addons, archive = self.fixture(directory)
            value = json.loads(profile.read_text()); value.pop('excludedOptionalModules'); profile.write_text(json.dumps(value))
            with self.assertRaisesRegex(ValueError, 'reviewed optional-module exclusion policy'):
                build_clean_runtime(archive, root / 'candidate', profile_path=profile, custom_addons=addons)
            self.assertFalse((root / 'candidate').exists())
