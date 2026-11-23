"""A signed/encrypted bundle must not excuse readable backend beside it."""
from pathlib import Path
import tempfile
import unittest
from deploy.protected.internal_build import STUB
from deploy.protected.prepare_serving import validate_serving_backend


class ServingBackendDisclosureTests(unittest.TestCase):
    def test_readable_controller_refused_even_if_audit_claims_encryption(self):
        with tempfile.TemporaryDirectory() as temporary:
            build=Path(temporary);root=build/'public/addons/jakh_fixture';root.mkdir(parents=True)
            path=root/'recording.py';path.write_bytes(b'def business_rule(): return 47\n')
            audit={'encrypted_python_files':1,'adapted_backend_encrypted_for_internal_evaluation_only':True}
            with self.assertRaisesRegex(ValueError,'readable_backend_in_serving_input'):
                validate_serving_backend(build,audit)
            path.write_bytes(STUB)
            self.assertEqual(validate_serving_backend(build,audit),1)

    def test_missing_backend_and_symlink_cannot_satisfy_inventory(self):
        with tempfile.TemporaryDirectory() as temporary:
            build=Path(temporary);root=build/'public/addons';root.mkdir(parents=True)
            with self.assertRaisesRegex(ValueError,'inventory_mismatch'):
                validate_serving_backend(build,{'encrypted_python_files':1})
            target=build/'outside.py';target.write_bytes(STUB)
            (root/'linked.py').symlink_to(target)
            with self.assertRaisesRegex(ValueError,'symlink_refused'):
                validate_serving_backend(build,{'encrypted_python_files':1})
