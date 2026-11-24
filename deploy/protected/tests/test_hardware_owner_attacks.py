from datetime import datetime,timedelta,timezone
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from deploy.protected import hardware_owner_attacks as attack

class OwnerAttackScope(unittest.TestCase):
    def test_debug_refuses_insufficient_window_before_vm_change(self):
        with tempfile.TemporaryDirectory() as t:
            (Path(t)/'window.json').write_text(json.dumps({'expires_utc':(datetime.now(timezone.utc)+timedelta(minutes=5)).isoformat()}))
            with patch.object(attack.c,'ROOT',Path(t)),patch.object(attack,'owner') as owner:
                with self.assertRaisesRegex(RuntimeError,'window_insufficient'):attack.run()
                owner.assert_not_called()
    def test_unknown_boot_is_not_detached_or_overwritten(self):
        row={'status':'TERMINATED','disks':[{'boot':True,'source':'https://example.invalid/unexpected'}]}
        with patch.object(attack.c,'vm',return_value=row),patch.object(attack,'owner') as owner:
            with self.assertRaisesRegex(RuntimeError,'unexpected_boot_attachment'):
                attack.restore_boot({'source':'https://example.invalid/expected'})
            owner.assert_not_called()
    def test_existing_original_boot_is_preserved(self):
        boot={'boot':True,'source':'https://example.invalid/original','deviceName':'persistent-disk-0',
              'interface':'NVME','mode':'READ_WRITE','autoDelete':True}
        row={'status':'TERMINATED','disks':[boot]}
        with patch.object(attack.c,'vm',return_value=row),patch.object(attack,'owner') as owner:
            attack.restore_boot(boot)
            self.assertEqual(owner.call_count,1)
            self.assertEqual(owner.call_args.args[:3],('compute','instances','set-disk-auto-delete'))
