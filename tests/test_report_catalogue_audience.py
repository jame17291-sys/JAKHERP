"""R45 (19 November 2026, walkthrough 17): every Reports hub card says who uses it as roles, never its own title.

The construction dashboards D1-D6 repeated their own name under "Who uses it" and said only "Your permitted records
only" under what they answer. Each now names the roles its access groups allow and what it answers (the dashboard's own
description), in English and Arabic. The check covers every card of the report catalogue.
"""
from pathlib import Path
import re
import unittest

from lxml import etree
import polib

ROOT = Path(__file__).resolve().parents[1]


def cards():
    for path in sorted(ROOT.glob('addons/*/data/*.xml')):
        for record in etree.parse(str(path)).xpath("//record[@model='jakh.report.catalogue']"):
            values = {field.get('name'): (field.text or '').strip() for field in record.findall('field')}
            yield path.relative_to(ROOT / 'addons').parts[0], record.get('id'), values


class TestReportCatalogueAudience(unittest.TestCase):
    def test_audience_names_roles_not_the_card(self):
        found = list(cards())
        self.assertGreaterEqual(len(found), 90)
        for module, xmlid, values in found:
            with self.subTest(card=values.get('code') or xmlid):
                self.assertTrue(values.get('audience'))
                self.assertNotEqual(values['audience'].lower(), values.get('name', '').lower())
                self.assertNotEqual(values.get('purpose'), 'Your permitted records only')

    def test_dashboard_cards_read_in_arabic(self):
        for module, xmlid, values in cards():
            if not re.fullmatch(r'D\d', values.get('code', '')):
                continue
            catalog = polib.pofile(str(ROOT / 'addons' / module / 'i18n/ar.po'))
            for kind in ('audience', 'purpose'):
                reference = 'model:jakh.report.catalogue,%s:%s.%s' % (kind, module, xmlid)
                with self.subTest(reference=reference):
                    entries = [entry for entry in catalog if (reference, '') in entry.occurrences]
                    self.assertEqual([entry.msgid for entry in entries], [values[kind]])
                    self.assertRegex(entries[0].msgstr, '[؀-ۿ]')


if __name__ == '__main__':
    unittest.main()
