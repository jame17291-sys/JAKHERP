"""Read-only file and provenance checks for the disposable snapshot route."""
from hashlib import sha256
from pathlib import Path
import tempfile
import unittest

from deploy.protected.cloud_snapshot_inspect import scan


class SnapshotScanTests(unittest.TestCase):
    def test_matches_known_content_without_following_links(self):
        private_canary = b'synthetic source test marker'
        index = {str(len(private_canary)): [sha256(private_canary).hexdigest()]}
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            mounted = root / 'read-only-copy'
            mounted.mkdir()
            outside = root / 'outside-copy'
            outside.write_bytes(private_canary)
            (mounted / 'link').symlink_to(outside)
            (mounted / 'same-size-control').write_bytes(b'\x00' * len(private_canary))
            self.assertEqual(scan(mounted, index), (0, 1))
            (mounted / 'copied-canary').write_bytes(private_canary)
            self.assertEqual(scan(mounted, index), (1, 2))
