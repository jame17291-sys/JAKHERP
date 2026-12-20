"""HR-14b: a worker's mobile number as their phone sign-in, kept in one international form (pure, no ORM)."""
import importlib.util
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('hr14b_mobile', ROOT / 'addons/jakh_resources/models/mobile_sign_in.py')
mobile = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mobile)


class Normalise(unittest.TestCase):
    def test_every_usual_way_of_typing_a_number_gives_one_form(self):
        for typed in ('050 123 4567', '0501234567', '+971 50 123 4567', '00971501234567', '+971-50-123-4567',
                      '(050) 123 4567', '971501234567', '501234567'):
            with self.subTest(typed=typed):
                self.assertEqual(mobile.normalise(typed, '971'), '+971501234567')
        # Saudi Arabia's calling code, for a company there.
        self.assertEqual(mobile.normalise('055 123 4567', 966), '+966551234567')
        # A number typed in the international form keeps its own country.
        self.assertEqual(mobile.normalise('+966 55 123 4567', '971'), '+966551234567')

    def test_what_is_not_a_mobile_number_is_refused(self):
        for typed in ('', None, 'worker@example.com', 'abc', '12345', '+0501234567', '050 123 4567 8899 0011 22',
                      '050 123 4567x'):
            with self.subTest(typed=typed):
                self.assertIsNone(mobile.normalise(typed, '971'))
        # A local number needs the company country's calling code.
        self.assertIsNone(mobile.normalise('050 123 4567'))
        self.assertEqual(mobile.normalise('+971501234567'), '+971501234567')

    def test_sign_in_candidates_and_masking(self):
        self.assertEqual(mobile.candidates('050 123 4567', ['971', '966']), ['+971501234567', '+966501234567'])
        self.assertEqual(mobile.candidates('+971501234567', ['971', '966']), ['+971501234567'])
        self.assertEqual(mobile.candidates('worker@example.com', ['971']), [])
        self.assertTrue(mobile.is_mobile_login('+971501234567'))
        self.assertFalse(mobile.is_mobile_login('worker@example.com'))
        self.assertFalse(mobile.is_mobile_login('0501234567'))
        self.assertEqual(mobile.mask('+971501234567'), '+97150•••••67')
        self.assertEqual(mobile.mask('worker@example.com'), 'worker@example.com')


if __name__ == '__main__':
    unittest.main()
