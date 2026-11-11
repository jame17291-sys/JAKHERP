"""Shared wrapping must survive compilation and the real native RTL transform.

The accompanying browser fixture reproduces the native cell selector that beat
R25's name-field rule. See the handover for browser execution and measured bounds.
"""
from pathlib import Path
import unittest

from test_label_layout import compiled_rules, sass
import test_rtl_layout as rtl

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(rtl.READY, 'Requires libsass, native source and actual rtlcss')
class SharedTableVisibility(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        css = sass.compile(filename=str(ROOT/'addons/jakh_branding/static/src/interior.scss'))
        cls.sheets = [tuple(compiled_rules(css)),
                      tuple(compiled_rules(rtl.TestNativeRtlLayout.convert(css)))]

    def test_descriptive_values_wrap_but_amounts_remain_unbroken_in_both_directions(self):
        for rules in self.sheets:
            wrapping = [r for r in rules if any('td.o_data_cell:where(' in s and s.endswith('))') for s in r.selectors)]
            self.assertTrue(wrapping)
            self.assertEqual(wrapping[0].declarations['white-space'], ('normal', True))
            self.assertEqual(wrapping[0].declarations['overflow-wrap'][0], 'anywhere')
            numbers = [r for r in rules if any(s.endswith('td.o_list_number') for s in r.selectors)]
            self.assertTrue(numbers)
            self.assertEqual(numbers[0].declarations['white-space'][0], 'nowrap')
            self.assertGreaterEqual(int(numbers[0].declarations['min-width'][0].removesuffix('px')), 155)

    def test_wrapped_actions_have_a_growing_nonshrinking_header_in_both_directions(self):
        for rules in self.sheets:
            header = next(r for r in rules if not r.media and any(s.endswith(' .o_form_statusbar') for s in r.selectors))
            self.assertEqual(header.declarations['height'], ('auto', True))
            self.assertEqual(header.declarations['flex'][0], '0 0 auto')
            self.assertEqual(header.declarations['flex-wrap'][0], 'wrap')
