"""Odoo refuses to compile a template with t-field on a table, row, cell or list tag (found by CI on the HR-04
settlement statement, December 2026): every JAKH template puts the field on an inner element instead."""
from pathlib import Path
import unittest

from lxml import etree

ROOT = Path(__file__).resolve().parents[1]
REFUSED = {'table', 'tbody', 'thead', 'tfoot', 'tr', 'td', 'li', 'ul', 'ol', 'dl', 'dt', 'dd', 't'}


class QWebFieldTags(unittest.TestCase):
    def test_no_t_field_on_a_tag_odoo_refuses(self):
        found = []
        for path in sorted(ROOT.glob('addons/jakh_*/**/*.xml')):
            tree = etree.parse(str(path), etree.XMLParser(remove_comments=True))
            for element in tree.iter():
                if isinstance(element.tag, str) and element.get('t-field') and element.tag in REFUSED:
                    found.append('%s:%s <%s t-field="%s">' % (path.relative_to(ROOT), element.sourceline,
                                                                element.tag, element.get('t-field')))
        self.assertEqual(found, [])


if __name__ == '__main__':
    unittest.main()
