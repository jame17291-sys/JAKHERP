"""HR-02: the wage due date, the agent's cut-off, the steps after late wages and the share transferred through WPS."""
from datetime import date
from decimal import Decimal
import importlib.util
from pathlib import Path
import sys
import unittest
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('hr02_wage_protection',
                                              ROOT / 'addons/jakh_resources/models/wage_protection.py')
wage = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = wage
spec.loader.exec_module(wage)
D = Decimal
STEPS = [(2, 'alerts'), (5, 'permits'), (11, 'fine'), (16, 'dispute'), (21, 'enforcement')]


class WageDueDates(unittest.TestCase):
    def test_due_on_the_first_of_the_following_month(self):
        self.assertEqual(wage.due_date(date(2026, 11, 1), 1), date(2026, 12, 1))
        self.assertEqual(wage.due_date(date(2026, 12, 1), 1), date(2027, 1, 1))
        # A later due day stays within the following month.
        self.assertEqual(wage.due_date(date(2027, 1, 1), 31), date(2027, 2, 28))
        self.assertEqual(wage.cutoff_date(date(2026, 12, 1), 2), date(2026, 11, 29))
        self.assertEqual(wage.cutoff_date(date(2026, 12, 1), -3), date(2026, 12, 1))

    def test_where_the_payment_stands(self):
        due, cutoff = date(2026, 12, 1), date(2026, 11, 29)
        state = lambda today, settled=False, on=None: wage.due_state(today, due, cutoff, 5, settled, on)
        self.assertEqual(state(date(2026, 11, 23)), 'scheduled')
        self.assertEqual(state(date(2026, 11, 24)), 'due_soon')
        self.assertEqual(state(date(2026, 11, 29)), 'due_soon')
        self.assertEqual(state(date(2026, 11, 30)), 'cutoff_passed')
        self.assertEqual(state(date(2026, 12, 1)), 'cutoff_passed')
        self.assertEqual(state(date(2026, 12, 2)), 'late')
        self.assertEqual(state(date(2026, 12, 9), True, date(2026, 12, 1)), 'paid')
        self.assertEqual(state(date(2026, 12, 9), True, date(2026, 12, 2)), 'paid_late')

    def test_steps_after_late_wages_are_numbered_from_the_following_month(self):
        month = date(2026, 11, 1)
        self.assertEqual(wage.day_number(month, date(2026, 12, 1)), 1)
        self.assertEqual(wage.late_steps(month, STEPS, date(2026, 12, 1)), (None, 'alerts', date(2026, 12, 2)))
        self.assertEqual(wage.late_steps(month, STEPS, date(2026, 12, 8)), ('permits', 'fine', date(2026, 12, 11)))
        self.assertEqual(wage.late_steps(month, STEPS, date(2026, 12, 11)), ('fine', 'dispute', date(2026, 12, 16)))
        self.assertEqual(wage.late_steps(month, STEPS, date(2027, 1, 5)), ('enforcement', None, None))
        # The steps are data: their order in the list does not matter.
        self.assertEqual(wage.late_steps(month, list(reversed(STEPS)), date(2026, 12, 3))[0], 'alerts')


class TransferShare(unittest.TestCase):
    line = wage.TransferLine

    def test_the_company_total_against_the_share(self):
        check = wage.transfer_check([self.line(1, D('1000'), D('1000')), self.line(2, D('1000'), D('700'))], 85)
        self.assertEqual((check.percent, check.short, check.short_keys), (D('85.00'), False, (2,)))
        check = wage.transfer_check([self.line(1, D('1000'), D('1000')), self.line(2, D('1000'), D('699.99'))], 85)
        self.assertEqual((check.percent, check.short), (D('84.99'), True))

    def test_the_rounded_percent_never_hides_a_shortfall(self):
        check = wage.transfer_check([self.line(1, D('3'), D('2.55')), self.line(2, D('0.01'), D('0'))], 85)
        self.assertTrue(check.short)
        self.assertLess(check.percent, D(85))

    def test_the_registered_wage_flags_a_worker_but_not_the_total(self):
        check = wage.transfer_check([self.line('a', D('7200'), D('7200'), D('12000'))], 85)
        self.assertEqual((check.short, check.short_keys), (False, ('a',)))
        check = wage.transfer_check([self.line('a', D('7200'), D('7200'), D('8000'))], 85)
        self.assertEqual(check.short_keys, ())

    def test_nothing_due(self):
        check = wage.transfer_check([], 85)
        self.assertEqual((check.percent, check.short, check.short_keys), (D(100), False, ()))


class WageProtectionData(unittest.TestCase):
    def test_the_published_steps_are_data_kept_on_update(self):
        tree = ElementTree.parse(ROOT / 'addons/jakh_resources/data/wage_protection_data.xml')
        data = tree.find('data')
        self.assertEqual(data.get('noupdate'), '1')
        days = [int(record.find("field[@name='day']").text)
                for record in data.findall("record[@model='jakh.wage.late.step']")]
        self.assertEqual(days, [2, 5, 11, 16, 21])

    def test_the_salary_file_leaves_out_workers_left_out_of_wps(self):
        source = (ROOT / 'addons/jakh_resources/models/payroll_wps.py').read_text()
        self.assertIn("self.line_ids.filtered(lambda slip: not slip.wps_exclusion)", source)

    def test_no_bank_or_ministry_contact(self):
        for name in ('payroll_payment.py', 'wage_protection.py'):
            source = (ROOT / 'addons/jakh_resources/models' / name).read_text()
            for word in ('requests', 'urllib', 'http.client', 'smtplib', 'socket'):
                self.assertNotIn('import ' + word, source, name)


if __name__ == '__main__':
    unittest.main()
