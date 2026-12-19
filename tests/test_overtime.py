"""HR-03: overtime bands, the hourly basis, Ramadan hours and the settings defaults."""
import ast
from datetime import date, datetime
from decimal import Decimal
import importlib.util
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('hr03_overtime', ROOT / 'addons/jakh_resources/models/overtime.py')
overtime = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = overtime
spec.loader.exec_module(overtime)
D = Decimal
# 2 November 2043 is a Monday; Saturday 7 and Sunday 8 are rest days; Wednesday 4 is a synthetic public holiday.
KINDS = {date(2043, 11, 4): 'holiday', date(2043, 11, 7): 'rest', date(2043, 11, 8): 'rest'}


def kind(day):
    return KINDS.get(day, 'work')


def at(day, hour, minute=0):
    return datetime(2043, 11, day, hour, minute)


class Bands(unittest.TestCase):
    def test_evening_overtime_is_normal_until_the_night_window(self):
        self.assertEqual(overtime.split_bands(at(2, 17), at(2, 19), kind), {'normal': D(2)})
        self.assertEqual(overtime.split_bands(at(3, 21), at(3, 23, 30), kind), {'normal': D(1), 'night': D('1.5')})

    def test_the_night_window_crosses_midnight(self):
        self.assertEqual(overtime.split_bands(at(2, 23), at(3, 2), kind), {'night': D(3)})
        self.assertEqual(overtime.split_bands(at(3, 3), at(3, 5), kind), {'night': D(1), 'normal': D(1)})

    def test_rest_days_and_public_holidays_are_their_own_bands(self):
        self.assertEqual(overtime.split_bands(at(7, 8), at(7, 12), kind), {'rest_day': D(4)})
        self.assertEqual(overtime.split_bands(at(4, 22), at(4, 23), kind), {'public_holiday': D(1)})
        # Friday night into Saturday: the Saturday hours are rest-day hours.
        self.assertEqual(overtime.split_bands(at(6, 22), at(7, 2), kind), {'night': D(2), 'rest_day': D(2)})

    def test_the_night_window_is_a_setting(self):
        self.assertEqual(overtime.split_bands(at(2, 20), at(2, 22), kind, 21, 5), {'normal': D(1), 'night': D(1)})
        self.assertEqual(overtime.split_bands(at(2, 20), at(2, 22), kind, 22, 22), {'normal': D(2)})


class Pay(unittest.TestCase):
    def test_hourly_basis_is_basic_over_30_days_of_8_hours(self):
        self.assertEqual(overtime.hourly_rate(6000), D(25))
        self.assertEqual(overtime.hourly_rate(6000, 26, 8), D(6000) / 26 / 8)
        with self.assertRaises(ValueError):
            overtime.hourly_rate(6000, 0, 8)

    def test_each_band_at_its_rate_rounded_once(self):
        pay = overtime.OvertimePay()
        pay.add('normal', D(2), D(25), 1.25)
        pay.add('night', D('1.5'), D(25), 1.5)
        pay.add('rest_day', D(4), D(25), 1.5)
        pay.add('public_holiday', D(2), D(25), 1.5)
        self.assertEqual(pay.amounts, {'normal': D('62.50'), 'night': D('56.25'), 'rest_day': D('150.00'),
                                       'public_holiday': D('75.00')})
        self.assertEqual(pay.total, D('343.75'))
        # Thirds of an hour add up before rounding: three 20-minute pieces are one hour.
        thirds = overtime.OvertimePay()
        for _piece in range(3):
            thirds.add('normal', D(1) / 3, D(6000) / 30 / 8, 1.25)
        self.assertEqual(thirds.amounts['normal'], D('31.25'))
        self.assertEqual(set(pay.snapshot()), {'hours', 'amounts', 'attendances', 'total'})

    def test_ramadan_hours_past_the_shortened_day(self):
        self.assertEqual(overtime.ramadan_extra(8, 8, 2, 0), D(2))
        self.assertEqual(overtime.ramadan_extra(9, 8, 2, 1), D(2))
        # A Ramadan schedule already shortened by HR: the rules counted the excess, nothing more is added.
        self.assertEqual(overtime.ramadan_extra(9, 8, 2, 3), D(0))
        self.assertEqual(overtime.ramadan_extra(5, 8, 2, 0), D(0))


class Defaults(unittest.TestCase):
    def test_the_settings_defaults_are_the_published_rules(self):
        tree = ast.parse((ROOT / 'addons/jakh_resources/models/payroll_settings.py').read_text())
        defaults = {}
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign) and isinstance(node.value, ast.Call):
                for keyword in node.value.keywords:
                    if keyword.arg == 'default' and isinstance(keyword.value, ast.Constant):
                        defaults[node.targets[0].id] = keyword.value.value
        self.assertEqual({name: defaults[name] for name in (
            'overtime_normal_rate', 'overtime_night_rate', 'night_start', 'night_end', 'overtime_rest_day_rate',
            'overtime_public_holiday_rate', 'overtime_days_per_month', 'overtime_hours_per_day',
            'overtime_daily_limit', 'ramadan_reduction_hours')},
            {'overtime_normal_rate': 1.25, 'overtime_night_rate': 1.5, 'night_start': 22.0, 'night_end': 4.0,
             'overtime_rest_day_rate': 1.5, 'overtime_public_holiday_rate': 1.5, 'overtime_days_per_month': 30.0,
             'overtime_hours_per_day': 8.0, 'overtime_daily_limit': 2.0, 'ramadan_reduction_hours': 2.0})

    def test_wps_profile_1_still_refuses_variable_pay(self):
        # Profile 1 refuses a payslip with overtime; profile 2 (HR-07) carries it, after its own provider test.
        spec = importlib.util.spec_from_file_location('hr03_wps', ROOT / 'addons/jakh_resources/models/wps_export.py')
        wps = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(wps)
        employee = dict(person='00000000000047', routing='000000001', account='000000000047', start=date(2043, 11, 1),
                        end=date(2043, 11, 30), unpaid=0, basic='6000.00', allowances='1200.00', gross='7556.25',
                        deductions='0.00', net='7556.25', variable='356.25')
        arguments = ('0000000000047', '000000002', date(2043, 11, 1), datetime(2043, 11, 23, 13, 7), 'SYNTHETIC',
                     [employee])
        with self.assertRaises(ValueError):
            wps.render(*arguments)
        self.assertIn(b',7200.00,356.25,0', wps.render(*arguments, profile=wps.PROFILE_2)[0])


if __name__ == '__main__':
    unittest.main()
