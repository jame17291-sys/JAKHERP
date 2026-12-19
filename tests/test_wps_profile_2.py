"""HR-07: WPS file profile 2 (variable pay, days paid in part); profile 1 unchanged byte for byte."""
import csv
from datetime import date, datetime
from decimal import Decimal
import importlib.util
import io
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('hr07_wps_export', ROOT / 'addons/jakh_resources/models/wps_export.py')
wps = importlib.util.module_from_spec(spec)
spec.loader.exec_module(wps)
# Synthetic identifiers only, as in test_r47_wps_export.
EMPLOYEE = dict(person='00000000000047', routing='000000001', account='000000000047', start=date(2043, 11, 1),
                end=date(2043, 11, 30), unpaid=0, basic='6000.00', allowances='1200.00', gross='7200.00',
                deductions='300.00', net='6900.00')
PROFILE_1_BYTES = (b'EDR,00000000000047,000000001,000000000047,2043-11-01,2043-11-30,30,6900.00,0.00,0\r\n'
                   b'SCR,0000000000047,000000002,2043-11-23,1307,112043,1,6900.00,AED,SYNTHETIC47\r\n')


def render(employees, profile=None):
    values = dict(employer='0000000000047', routing='000000002', month=date(2043, 11, 1),
                  created=datetime(2043, 11, 23, 13, 7, 9), reference='SYNTHETIC47', employees=employees)
    if profile:
        values['profile'] = profile
    return wps.render(**values)


def edr(data):
    return list(csv.reader(io.StringIO(data.decode('ascii'))))[0]


class Profile1Unchanged(unittest.TestCase):
    def test_the_same_bytes_as_before(self):
        self.assertEqual(render([EMPLOYEE])[0], PROFILE_1_BYTES)
        self.assertEqual(render([EMPLOYEE], wps.PROFILE)[0], PROFILE_1_BYTES)
        self.assertEqual(wps.PROFILE, 'al-ansari-uae-reference-1')

    def test_still_refuses_variable_pay_and_half_pay(self):
        with self.assertRaises(ValueError):
            render([dict(EMPLOYEE, gross='7556.25', net='7256.25', variable='356.25')])
        with self.assertRaises(ValueError):
            render([dict(EMPLOYEE, half_pay=True)])


class Profile2(unittest.TestCase):
    def test_overtime_is_the_variable_transfer(self):
        data, _filename, total = render([dict(EMPLOYEE, gross='7556.25', net='7256.25', variable='356.25')],
                                        wps.PROFILE_2)
        self.assertEqual(edr(data)[7:], ['6900.00', '356.25', '0'])
        self.assertEqual(total, Decimal('7256.25'))

    def test_a_month_with_days_paid_in_part(self):
        data, _filename, _total = render([dict(EMPLOYEE, basic='5950.00', allowances='1190.00', gross='7140.00',
                                               deductions='0.00', net='7140.00', half_pay=True)], wps.PROFILE_2)
        self.assertEqual(edr(data)[7:], ['7140.00', '0.00', '0'])

    def test_unpaid_days_still_count_whole_days(self):
        data, _filename, _total = render([dict(EMPLOYEE, basic='4800.00', allowances='960.00', gross='5760.00',
                                               deductions='0.00', net='5760.00', unpaid=6)], wps.PROFILE_2)
        self.assertEqual(edr(data)[9], '6')

    def test_fails_closed(self):
        with self.assertRaises(ValueError):          # the lines must reconcile to the payslip
            render([dict(EMPLOYEE, variable='356.25')], wps.PROFILE_2)
        with self.assertRaises(ValueError):          # deductions above the fixed pay
            render([dict(EMPLOYEE, basic='1000.00', allowances='0.00', gross='2500.00', deductions='1250.00',
                         net='1250.00', variable='1500.00')], wps.PROFILE_2)
        with self.assertRaises(ValueError):
            render([EMPLOYEE], 'al-ansari-uae-reference-9')

    def test_a_profile_change_needs_a_new_acceptance(self):
        source = (ROOT / 'addons/jakh_resources/models/payroll_wps.py').read_text()
        self.assertIn('self.specification, self.profile]', source)      # the profile is in the acceptance fingerprint
        self.assertIn("'acceptance_evidence', 'profile'}", source)       # and editable like any other setting
        self.assertIn('self.profile not in wps_export.PROFILES', source)


if __name__ == '__main__':
    unittest.main()
