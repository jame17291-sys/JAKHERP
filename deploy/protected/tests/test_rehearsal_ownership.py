import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from deploy.protected import offline_rehearsal


class RehearsalOwnershipTests(unittest.TestCase):
    def test_existing_marked_target_is_not_stopped_or_rewritten(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)/'existing';root.mkdir()
            marker=root/'staging.json';marker.write_text('{"existing":true}\n')
            receipt=root/'rehearsal-receipt.json';receipt.write_text('{"preserved":true}\n')
            build=Path(directory)/'build';build.mkdir()
            (build/'build-receipt.json').write_text('{}')
            argv=['offline_rehearsal','--build',str(build),'--root',str(root),
                  '--postgres',str(Path(directory)/'postgres')]
            with patch.object(sys,'argv',argv),patch.object(offline_rehearsal.subprocess,'run') as run:
                with self.assertRaisesRegex(ValueError,'new_synthetic_rehearsal_directory_required'):
                    offline_rehearsal.main()
                run.assert_not_called()
            self.assertEqual(marker.read_text(),'{"existing":true}\n')
            self.assertEqual(json.loads(receipt.read_text()),{'preserved':True})
