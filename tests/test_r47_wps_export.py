"""Independent decoding assertions for the offline reference draft."""
import csv
from datetime import date, datetime
from decimal import Decimal
import importlib.util
import io
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('wps_export', ROOT/'addons/jakh_resources/models/wps_export.py')
wps = importlib.util.module_from_spec(spec)
spec.loader.exec_module(wps)


class WPSFormat(unittest.TestCase):
    def setUp(self):
        self.employee = dict(person='00000000000047', routing='000000001', account='000000000047',
            start=date(2026,11,1), end=date(2026,11,30), unpaid=0, basic='6000.00',
            allowances='1200.00', gross='7200.00', deductions='300.00', net='6900.00')

    def render(self, employees=None, **changes):
        values = dict(employer='0000000000047', routing='000000002', month=date(2026,11,1),
                      created=datetime(2026,11,23,13,7,9), reference='SYNTHETIC47',
                      employees=[self.employee] if employees is None else employees)
        values.update(changes)
        return wps.render(**values)

    def test_exact_records_use_net_not_gross_and_preserve_leading_zeros(self):
        data, filename, total = self.render()
        self.assertEqual(filename, '0000000000047261123130709.SIF')
        self.assertEqual(total, Decimal('6900'))
        self.assertTrue(data.endswith(b'\r\n'))
        rows = list(csv.reader(io.StringIO(data.decode('ascii'))))
        self.assertEqual(rows[0], ['EDR','00000000000047','000000001','000000000047',
            '2026-11-01','2026-11-30','30','6900.00','0.00','0'])
        self.assertEqual(rows[1], ['SCR','0000000000047','000000002','2026-11-23',
            '1307','112026','1','6900.00','AED','SYNTHETIC47'])

    def test_two_employees_and_partial_period(self):
        second = dict(self.employee, person='00000000000048', start=date(2026,11,16),
                      unpaid=2, basic='3000', allowances='600', gross='3600', deductions='0', net='3600')
        data, _, total = self.render([self.employee, second])
        rows = list(csv.reader(io.StringIO(data.decode())))
        self.assertEqual(rows[1][6:], ['15','3600.00','0.00','2'])
        self.assertEqual(rows[-1][6:9], ['2','10500.00','AED'])
        self.assertEqual(total, Decimal('10500'))

    def test_identifier_injection_unicode_and_iban_validation(self):
        for key, value in [('person','٤'*14), ('person','47'), ('routing','000000001\n'),
                           ('account','=SUM(A1)'), ('account','AE000331234567890123456')]:
            with self.subTest(key=key,value=value), self.assertRaises(ValueError):
                self.render([dict(self.employee, **{key:value})])
        # Construct a synthetic IBAN with a valid checksum; no real account.
        bban = '000'+'0'*14+'47'
        check = 98-int(bban+'101400') % 97
        valid = f'AE{check:02d}'+bban
        self.assertEqual(wps.account(valid), valid)

    def test_fail_closed_for_unreconciled_or_unsupported_inputs(self):
        cases = [dict(net='7200'), dict(gross='7300'), dict(net='-1'), dict(net='NaN'),
            dict(net='1.001'), dict(unpaid=31), dict(unpaid=True), dict(half_pay=True),
            dict(end=date(2026,12,1)), dict(start=date(2026,11,30),end=date(2026,11,1))]
        for changes in cases:
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                self.render([dict(self.employee, **changes)])
        for employees in ([], [self.employee,self.employee]):
            with self.assertRaises(ValueError): self.render(employees)
        with self.assertRaises(ValueError): self.render(reference='INJECT,RECORD')


if __name__ == '__main__':
    unittest.main()
