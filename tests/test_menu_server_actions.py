"""A menu that runs a server action must work for everybody who sees it.

Without groups of its own, a server action may only be run by people who can change records of its model. A menu that only
opens a list then shows for readers, and answers "You don't have enough access rights to run this action".
"""
from pathlib import Path
import unittest
import xml.etree.ElementTree as ET

ADDONS = Path(__file__).resolve().parents[1] / 'addons'


class MenuServerActions(unittest.TestCase):
    def test_every_menu_server_action_names_its_groups(self):
        actions, used = {}, set()
        for path in sorted(ADDONS.glob('*/**/*.xml')):
            if 'static' in path.parts:
                continue
            module, root = path.relative_to(ADDONS).parts[0], ET.parse(path).getroot()

            def full(name):
                return name if '.' in name else f'{module}.{name}'
            for record in root.iter('record'):
                if record.get('model') == 'ir.actions.server':
                    fields = {field.get('name') for field in record.iter('field')}
                    actions[full(record.get('id'))] = 'group_ids' in fields
                elif record.get('model') == 'ir.ui.menu':
                    used |= {full(field.get('ref')) for field in record.iter('field') if field.get('name') == 'action' and field.get('ref')}
            used |= {full(item.get('action')) for item in root.iter('menuitem') if item.get('action')}
        opened = sorted(used & actions.keys())
        self.assertIn('jakh_resources.action_returnables_on_site_open', opened)
        self.assertEqual([name for name in opened if not actions[name]], [])


if __name__ == '__main__':
    unittest.main()
