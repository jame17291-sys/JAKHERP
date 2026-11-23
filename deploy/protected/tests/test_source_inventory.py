from pathlib import Path
import subprocess
import tempfile
import unittest

from scripts.protected_source_inventory import inventory


class SourceInventoryTests(unittest.TestCase):
    def test_only_committed_maintained_files_are_read_and_no_ownership_is_invented(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            def git(*args):
                return subprocess.check_output(['git', '-C', str(root), *args], stderr=subprocess.DEVNULL).decode().strip()
            git('init')
            git('config', 'user.name', 'Synthetic inventory test')
            git('config', 'user.email', 'fixture@example.invalid')
            addon = root / 'addons/synthetic'
            addon.mkdir(parents=True)
            (addon / '__manifest__.py').write_text("{'name': 'Synthetic', 'license': 'LGPL-3'}")
            code = addon / 'model.py'; code.write_text('# original committed fixture\n')
            git('add', 'addons'); git('commit', '-m', 'Synthetic initial source')
            original = git('rev-parse', 'HEAD')
            later = '# copyright Odoo S.A.; synthetic review fixture\n'
            code.write_text(later)
            git('add', 'addons'); git('commit', '-m', 'Synthetic source update')
            code.write_text('# uncommitted text must not enter report\n')
            (root / 'secrets').mkdir(); (root / 'secrets/local.txt').write_text('untracked fixture')
            (addon / 'untracked.py').write_text('untracked fixture')
            report = inventory(root)
            self.assertEqual(report['file_count'], 2)
            self.assertFalse(report['ownership_accepted'])
            self.assertFalse(report['relicensing_authorized_by_this_report'])
            row = next(r for r in report['files'] if r['path'].endswith('/model.py'))
            self.assertEqual(row['first_seen_reachable_commit'], original)
            self.assertEqual(row['bytes'], len(later.encode()))
            self.assertTrue(row['upstream_notice_requires_review'])
            self.assertEqual(row['ownership_and_provenance_clearance'], 'not_verified')


if __name__ == '__main__':
    unittest.main()
