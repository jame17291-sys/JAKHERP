"""Reject successful process exits with absent, failed or incomplete native suites."""
import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location('jakh_native_log', Path(__file__).resolve().parents[1] / 'scripts/check_native_test_log.py')
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)


def fixture():
    lines = ['INFO odoo.modules.loading: Module %s loaded in 0.1s' % name for name in sorted(checker.ADDONS)]
    lines += ['INFO odoo.addons.%s.tests.test_control: Starting Control.test_guard ...' % name
              for name in sorted(checker.TEST_PACKAGES)]
    lines += ["INFO odoo.tests.result: 0 failed, 0 error(s) of 210 tests when loading database 'jakh_staging_a'"]
    return '\n'.join(lines)


class NativeLogTests(unittest.TestCase):
    def test_complete_run_records_scope_without_log_contents(self):
        result = checker.check_log(fixture())
        self.assertEqual((result['tests'], result['failures'], result['errors']), (210, 0, 0))
        self.assertEqual(len(result['loaded_addons']), 8)
        self.assertEqual(len(result['started_test_packages']), 7)

    def test_missing_or_multiple_completion_summaries_fail(self):
        for text in ['process exited zero', fixture() + '\n' + fixture()]:
            with self.subTest(text=text[:20]), self.assertRaises(ValueError):
                checker.check_log(text)

    def test_failures_errors_wrong_database_and_truncated_suite_fail(self):
        for old, new in [('0 failed', '1 failed'), ('0 error(s)', '1 error(s)'),
                         ("'jakh_staging_a'", "'other'"), ('210 tests', '8 tests')]:
            with self.subTest(new=new), self.assertRaises(ValueError):
                checker.check_log(fixture().replace(old, new))

    def test_missing_designer_or_control_tests_fail_despite_clean_summary(self):
        for prefix in ['INFO odoo.modules.loading: Module jakh_designer ',
                       'INFO odoo.addons.jakh_operations.tests.',
                       'INFO odoo.addons.jakh_designer.tests.']:
            text = '\n'.join(line for line in fixture().splitlines() if not line.startswith(prefix))
            with self.subTest(prefix=prefix), self.assertRaises(ValueError):
                checker.check_log(text)

    def test_fork_namespace_is_accepted_and_skip_notices_are_visible(self):
        result = checker.check_log(fixture().replace('odoo.', 'jakh_erp.') + '\nSKIP: optional output test\n')
        self.assertEqual(result['skip_notices'], 1)


if __name__ == '__main__':
    unittest.main()
