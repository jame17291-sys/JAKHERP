"""An access line must not stop an upgrade of the engine's own apps.

While such an app is loaded, the fields that later apps add are not known yet. A fixed condition that asks for 'access' through such a
field stops the whole upgrade. The same condition inside 'any' is only read when it is used, and means the same.
"""
import csv
import re
import unittest
from pathlib import Path

ADDONS = Path(__file__).resolve().parents[1] / 'addons'
# Fields that the model's own app defines, so they are always known.
OWN = {'order_id', 'move_id', 'picking_id'}
# jakh_manufacturing adds the company to these two when it is installed (demand.py), which has the same effect.
SCOPED = {'material_pm_picking_read', 'material_pm_move_read'}


def unsafe(row):
    domain = row['domain'] or ''
    if row['model_id'].startswith('jakh.') or row['id'] in SCOPED or re.search(r'\b(user|company_ids)\b', domain):
        return set()
    outside = re.sub(r"'any',\s*\[.*?\]\)", '', domain)
    return set(re.findall(r"\('([\w.]+)',\s*'access'", outside)) - OWN


class AccessUpgrade(unittest.TestCase):
    def test_engine_models_name_no_later_field(self):
        found = []
        for path in sorted(ADDONS.glob('*/**/ir.access.csv')):
            with path.open(encoding='utf-8', newline='') as handle:
                for row in csv.DictReader(handle):
                    found += ['%s: %s (%s)' % (path.parent.name, row['id'], name) for name in unsafe(row)]
        self.assertEqual(found, [])

    def test_check_sees_the_mistake(self):
        row = {'id': 'x', 'model_id': 'mrp.production', 'domain': "[('project_id', 'access', 'read')]"}
        self.assertEqual(unsafe(row), {'project_id'})
        row['domain'] = "[('project_id', 'any', [('id', 'access', 'read')])]"
        self.assertEqual(unsafe(row), set())


if __name__ == '__main__':
    unittest.main()
