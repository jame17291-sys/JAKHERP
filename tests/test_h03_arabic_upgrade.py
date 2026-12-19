"""Report H03's Arabic name follows its menu on upgraded databases too (main/live sync, 2 December 2026).

A fresh install takes the new Arabic name from ar.po; an upgrade keeps the stored one. The 20.0.2.5.1 post-migrate step
clears the former shipped wording so the catalog supplies the new one (checked on an upgraded live-baseline copy).
"""
import ast
from pathlib import Path
import re
import unittest

ADDON = Path(__file__).resolve().parents[1] / 'addons/jakh_assurance'


def catalog():
    text = (ADDON / 'i18n/ar.po').read_text()
    entries = {}
    for block in text.split('\n\n'):
        msgid = re.search(r'^msgid "(.*)"$', block, re.M)
        msgstr = re.search(r'^msgstr "(.*)"$', block, re.M)
        if msgid and msgstr:
            entries[msgid.group(1)] = (msgstr.group(1), block)
    return entries


class H03ArabicUpgrade(unittest.TestCase):
    def test_the_upgrade_step_runs_at_this_version_and_names_the_former_wording(self):
        # The step ran when databases upgraded to 20.0.2.5.1; later versions keep it in place.
        version = ast.literal_eval((ADDON / '__manifest__.py').read_text())['version']
        step = '20.0.2.5.1'
        self.assertGreaterEqual(tuple(map(int, version.split('.'))), tuple(map(int, step.split('.'))))
        script = ADDON / 'migrations' / step / 'post-migrate.py'
        self.assertTrue(script.is_file(), 'the step must run when upgrading to the version that shipped it')
        tree = ast.parse(script.read_text())
        former = next(ast.literal_eval(node.value) for node in tree.body
                      if isinstance(node, ast.Assign) and getattr(node.targets[0], 'id', '') == 'FORMER')
        entries = catalog()
        old, _block = entries['Quality & HSE Actions']
        new, block = entries['All quality & HSE actions']
        self.assertEqual(former, {'ar_001': old})
        self.assertIn('model:jakh.report.catalogue,name:jakh_assurance.report_h03', block)
        self.assertNotIn('report_h03', entries['Quality & HSE Actions'][1])
        self.assertNotEqual(old, new)


if __name__ == '__main__':
    unittest.main()
