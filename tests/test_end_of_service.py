"""HR-04: the end-of-service rules: gratuity, its monthly provision, the savings scheme and the settlement amounts."""
import ast
from datetime import date
from decimal import Decimal
import importlib
from pathlib import Path
import sys
import types
import unittest

ROOT = Path(__file__).resolve().parents[1]
MODELS = ROOT / 'addons/jakh_resources/models'
# The pure modules only, as a package of their own: the addon's __init__ needs Odoo.
package = types.ModuleType('hr04_models')
package.__path__ = [str(MODELS)]
sys.modules.setdefault('hr04_models', package)
eos = importlib.import_module('hr04_models.end_of_service')
D = Decimal


class Service(unittest.TestCase):
    def test_days_counted_leave_out_unpaid_days(self):
        self.assertEqual(eos.eligible_days(date(2041, 1, 1), date(2041, 12, 31)), 365)
        self.assertEqual(eos.eligible_days(date(2041, 1, 1), date(2041, 12, 31), unpaid_days=10), 355)
        with self.assertRaises(ValueError):
            eos.eligible_days(date(2041, 1, 2), date(2041, 1, 1))

    def test_settlement_is_due_fourteen_days_after_the_contract_ends(self):
        self.assertEqual(eos.settlement_due(date(2043, 11, 30)), date(2043, 12, 14))


class Gratuity(unittest.TestCase):
    def test_nothing_before_a_full_year(self):
        self.assertEqual(eos.gratuity(6000, 364, 144000), D('0.00'))
        self.assertEqual(eos.gratuity(6000, 365, 144000), D('4200.00'))

    def test_21_days_a_year_for_five_years_then_30(self):
        # 5 x 21 x 200 + 2 x 30 x 200
        self.assertEqual(eos.gratuity(6000, 7 * 365, 144000), D('33000.00'))

    def test_never_more_than_two_years_wage(self):
        self.assertEqual(eos.gratuity(6000, 30 * 365, 144000), D('144000.00'))

    def test_part_time_is_pro_rata(self):
        self.assertEqual(eos.gratuity(6000, 365, 144000, fraction=D('0.5')), D('2100.00'))


class Provision(unittest.TestCase):
    def test_the_first_year_is_provided_from_the_first_day_unless_the_company_waits(self):
        self.assertEqual(eos.accrued_gratuity(6000, 182, 144000), D('2094.25'))
        self.assertEqual(eos.accrued_gratuity(6000, 182, 144000, from_first_day=False), D('0.00'))
        self.assertEqual(eos.accrued_gratuity(6000, 365, 144000, from_first_day=False), D('4200.00'))

    def test_true_up_re_measures_past_years_on_the_new_basic(self):
        before = eos.accrued_gratuity(6000, 3 * 365, 999999)
        after = eos.accrued_gratuity(7000, 3 * 365, 999999)
        self.assertEqual(before, D('12600.00'))
        self.assertEqual(after - before, D('2100.00'))

    def test_savings_scheme_rate_rises_after_five_years(self):
        self.assertEqual(eos.savings_contribution(6000, 100), (D('5.83'), D('349.80')))
        self.assertEqual(eos.savings_contribution(6000, 5 * 365), (D('8.33'), D('499.80')))


class Settlement(unittest.TestCase):
    def test_leave_on_basic_and_notice_on_the_full_wage(self):
        self.assertEqual(eos.leave_pay(D('12.5'), 6000), D('2500.00'))
        self.assertEqual(eos.notice_pay(15, 7200), D('3600.00'))

    def test_recoveries_take_at_most_half_in_order(self):
        self.assertEqual(eos.capped_deductions([('1', 3000), ('2', 3000)], 10000), [('1', D('3000.00')), ('2', D('2000.00'))])
        self.assertEqual(eos.capped_deductions([('1', 100)], 0), [('1', D('0.00'))])

    def test_settings_default_to_the_first_day_and_the_records_are_frozen(self):
        tree = ast.parse((MODELS / 'payroll_settings.py').read_text())
        defaults = {node.targets[0].id: kw.value.value for node in ast.walk(tree) if isinstance(node, ast.Assign)
                    and isinstance(node.value, ast.Call) and isinstance(node.targets[0], ast.Name)
                    for kw in node.value.keywords if kw.arg == 'default' and isinstance(kw.value, ast.Constant)}
        self.assertEqual(defaults['gratuity_provision_start'], 'first_day')
        settlement = (MODELS / 'final_settlement.py').read_text()
        # D9: the settlement never pays salary days; the payroll pays up to the contract end.
        self.assertNotIn('salary_days', settlement)
        self.assertIn("version.contract_date_end != end", settlement)
        registry = (ROOT / 'addons/jakh_core/excel_registry.py').read_text()
        for name in ('jakh.final.settlement', 'jakh.payroll.provision', 'jakh.payroll.provision.line'):
            self.assertIn("'%s':" % name, registry)

    def test_leave_salary_provision_is_a_kind_of_monthly_provision(self):
        provision = (MODELS / 'payroll_provision.py').read_text()
        self.assertIn("('leave', 'Leave salary')", provision)
        self.assertIn('def _line_leave', provision)
        # A leaver's unused leave is paid out of the provision when the company keeps one.
        self.assertIn('settings.leave_provision_account_id or expense', (MODELS / 'final_settlement.py').read_text())


if __name__ == '__main__':
    unittest.main()
