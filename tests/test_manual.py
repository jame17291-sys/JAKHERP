"""Every screen of the product has its page in the manual, in both languages, with numbered pictures.

Screens that still wait for theirs are listed in addons/jakh_core/data/documentation/manual/missing.json. That list can
only get shorter: a new screen is not on it and therefore needs its page before it can be merged. The menus of a real
database are compared in addons/jakh_core/tests/test_manual.py."""
import json
from pathlib import Path
import re
import subprocess
import sys
import unittest
from unittest.mock import patch

from lxml import etree

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import build_manual as manual  # noqa: E402

LIST = 'addons/jakh_core/data/documentation/manual/missing.json'
# jakh_core/models/foundation.py turns these first menus off: each area has its own since.
REPLACED = {'menu_crm', 'menu_projects', 'menu_purchase', 'menu_stores'}
HOW = 'Write the page in docs/walkthrough/manual (see docs/DOCUMENTATION.md, "The manual").'


def flat(gaps):
    return {menu for menus in gaps.values() for menu in menus}


def declared_menus():
    """The menus that open something, as the source of the JAKH modules declares them."""
    found = {}
    for path in (ROOT / 'addons').glob('*/**/*.xml'):
        module = path.relative_to(ROOT / 'addons').parts[0]
        if b'menuitem' not in path.read_bytes():
            continue
        for node in etree.parse(str(path)).getroot().iter('menuitem'):
            name = node.get('id')
            if node.get('action') and name not in REPLACED:
                found[name if '.' in name else '%s.%s' % (module, name)] = '%s: %s' % (module, node.get('name') or name)
    return found


class ManualCoverage(unittest.TestCase):
    def test_the_manual_is_up_to_date_and_within_its_size(self):
        result = subprocess.run([sys.executable, '-B', str(ROOT / 'scripts/build_manual.py'), '--check'], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_the_list_of_missing_pages_only_gets_shorter(self):
        before = subprocess.run(['git', 'show', 'origin/main:' + LIST], cwd=ROOT, capture_output=True, text=True)
        if before.returncode:
            self.skipTest('main has no list yet')
        new = flat(json.loads((ROOT / LIST).read_text())) - flat(json.loads(before.stdout))
        self.assertFalse(sorted(new), 'These screens have no page in the manual. ' + HOW)

    def test_every_declared_menu_is_known_to_the_manual(self):
        known = {row['menu'] for row in manual.load(manual.MENUS)} | set(manual.load(manual.LEFT_OUT))
        new = sorted('%s (%s)' % (text, menu) for menu, text in declared_menus().items() if menu not in known)
        self.assertFalse(new, 'New menus without documentation. ' + HOW)

    def test_a_new_screen_and_a_removed_screen_are_both_noticed(self):
        real = manual.load
        menus = real(manual.MENUS)
        extra = dict(menus[0], menu='jakh_core.menu_invented', path={'en': ['Projects', 'Invented'], 'ar': ['المشاريع', 'مختلق']})
        with patch.object(manual, 'load', lambda path, empty=None: menus + [extra] if path == manual.MENUS else real(path, empty)):
            self.assertIn('jakh_core.menu_invented', manual.missing()['Projects'])
        covered = sorted(manual.covered())[0]
        with patch.object(manual, 'load', lambda path, empty=None: [row for row in menus if row['menu'] != covered] if path == manual.MENUS else real(path, empty)):
            with self.assertRaisesRegex(SystemExit, 'does not exist any more'):
                manual.compiled()

    def test_menu_paths_named_in_the_articles_exist(self):
        """"Open Finance & accounting → Finance set-up" must be a place in the menu, in both languages."""
        menus = json.loads((ROOT / 'docs/walkthrough/manual/menus.json').read_text(encoding='utf-8'))
        for language, arrow in (('en', ' → '), ('ar', ' ← ')):
            paths = {arrow.join(row['path'][language][:end]).lower() for row in menus for end in range(2, len(row['path'][language]) + 1)}
            for source in ('addons/jakh_core/data/documentation/handbook.json', 'addons/jakh_manufacturing/guide.json'):
                articles = json.loads((ROOT / source).read_text(encoding='utf-8'))
                for article in articles['articles'] if isinstance(articles, dict) else articles:
                    for line in [article['purpose'][language], *article['steps'][language], *article['checks'][language]]:
                        self.assertNotRegex(line, '›', (article['key'], 'use the arrow of the language'))
                        for place in re.finditer(re.escape(arrow), line):
                            self.assertTrue(any(found <= place.start() < found + len(path) for path in paths
                                                for found in [line.lower().find(path)] if found >= 0), (article['key'], language, line[:200]))

    def test_what_is_left_out_has_a_written_reason(self):
        for menu, reason in manual.load(manual.LEFT_OUT).items():
            self.assertGreater(len(reason), 30, menu)

    def test_each_page_is_complete_and_bilingual(self):
        pages = [page for path in sorted(manual.DATA.glob('*.json')) if path.name not in ('index.json', 'missing.json')
                 for page in json.loads(path.read_text()).values()]
        self.assertGreaterEqual(len(pages), 40)
        for page in pages:
            with self.subTest(page=page['key']):
                english, arabic = page['en'], page['ar']
                for text in (english, arabic):
                    self.assertTrue(text['shots'] and text['mistakes'] and text['example'] and text['purpose'] and text['when'])
                    steps = [step for shot in text['shots'] for step in shot['steps']]
                    self.assertEqual([step['number'] for step in steps], list(range(1, len(steps) + 1)))
                    self.assertNotRegex(json.dumps(text), r'\{(\w+:|\})')
                    self.assertTrue(all(row['label'] and row['note'] for part in text['fields'] for row in part['rows']))
                    self.assertTrue(all(shot['alt'] and min(shot['size']) > 100 for shot in text['shots']))
                    for value in re.findall(r'"text": "((?:[^"\\]|\\.)*)"', json.dumps(text)):
                        self.assertEqual(value.count('**') % 2, 0, value)
                self.assertEqual([len(shot['steps']) for shot in english['shots']], [len(shot['steps']) for shot in arabic['shots']])
                self.assertEqual([len(part['rows']) for part in english['fields']], [len(part['rows']) for part in arabic['fields']])
                for value in (arabic['title'], arabic['purpose'], arabic['when'], arabic['example'], *(step['text'] for shot in arabic['shots'] for step in shot['steps']),
                              *(row['text'] for row in arabic['mistakes']), *(row['note'] for part in arabic['fields'] for row in part['rows'])):
                    self.assertRegex(value, '[\u0600-\u06ff]', page['key'])


if __name__ == '__main__':
    unittest.main()
