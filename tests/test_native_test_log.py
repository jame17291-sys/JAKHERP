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
    lines += ["INFO odoo.tests.result: 0 failed, 0 error(s) of 540 tests when loading database 'jakh_staging_a'"]
    return '\n'.join(lines)


class NativeLogTests(unittest.TestCase):
    def test_complete_run_records_scope_without_log_contents(self):
        result = checker.check_log(fixture())
        self.assertEqual((result['tests'], result['failures'], result['errors']), (540, 0, 0))
        self.assertEqual(len(result['loaded_addons']), 14)
        self.assertEqual(len(result['started_test_packages']), 14)

    def test_missing_or_multiple_completion_summaries_fail(self):
        for text in ['process exited zero', fixture() + '\n' + fixture()]:
            with self.subTest(text=text[:20]), self.assertRaises(ValueError):
                checker.check_log(text)

    def test_failures_errors_wrong_database_and_truncated_suite_fail(self):
        for old, new in [('0 failed', '1 failed'), ('0 error(s)', '1 error(s)'),
                         ("'jakh_staging_a'", "'other'"), ('540 tests', '500 tests')]:
            with self.subTest(new=new), self.assertRaises(ValueError):
                checker.check_log(fixture().replace(old, new))

    def test_missing_designer_or_control_tests_fail_despite_clean_summary(self):
        for prefix in ['INFO odoo.modules.loading: Module jakh_designer ',
                       'INFO odoo.addons.jakh_operations.tests.',
                       'INFO odoo.addons.jakh_designer.tests.',
                       'INFO odoo.modules.loading: Module jakh_portal ',
                       'INFO odoo.addons.jakh_resources.tests.',
                       'INFO odoo.addons.jakh_workflow.tests.',
                       'INFO odoo.modules.loading: Module jakh_meeting ',
                       'INFO odoo.addons.jakh_meeting.tests.',
                       'INFO odoo.modules.loading: Module jakh_health ',
                       'INFO odoo.addons.jakh_health.tests.',
                       'INFO odoo.modules.loading: Module jakh_ai ',
                       'INFO odoo.addons.jakh_ai.tests.']:
            text = '\n'.join(line for line in fixture().splitlines() if not line.startswith(prefix))
            with self.subTest(prefix=prefix), self.assertRaises(ValueError):
                checker.check_log(text)

    def test_fork_namespace_is_accepted_and_skip_notices_are_visible(self):
        result = checker.check_log(fixture().replace('odoo.', 'jakh_erp.') + '\nSKIP: optional output test\n')
        self.assertEqual(result['skip_notices'], 1)

    def test_failure_excerpt_keeps_only_bounded_redacted_error_records(self):
        hidden = 'synthetic-owner-' + 'value-to-redact'
        log = '\n'.join([
            '2026-10-20 11:27:01,000 1 INFO jakh_staging_a odoo.addons.jakh_core.tests.t: Starting Core.test_ok ...',
            'ordinary continuation that must not appear',
            '2026-10-20 11:27:02,000 1 ERROR jakh_staging_a odoo.addons.jakh_core.tests.t: FAIL: Core.test_bad',
            'Traceback (most recent call last):',
            f'AssertionError: login {hidden} rejected',
            '2026-10-20 11:27:03,000 1 WARNING jakh_staging_a odoo.modules: harmless warning',
            "2026-10-20 11:27:04,000 1 ERROR jakh_staging_a odoo.tests.result: 1 failed, 0 error(s) of 285 tests when loading database 'jakh_staging_a'",
        ])
        excerpt = checker.failure_excerpt(log, [hidden, 'short'])
        self.assertIn('FAIL: Core.test_bad', excerpt)
        self.assertIn('AssertionError: login [redacted] rejected', excerpt)
        self.assertIn('1 failed, 0 error(s) of 285 tests', excerpt)
        for absent in (hidden, 'Starting Core.test_ok', 'ordinary continuation', 'harmless warning'):
            self.assertNotIn(absent, excerpt)
        many = '\n'.join(f'2026-10-20 11:27:02,000 1 ERROR db x: FAIL {n}\n' + 'line\n' * 100 for n in range(60))
        bounded = checker.failure_excerpt(many)
        self.assertLessEqual(len(bounded.splitlines()), 501)
        self.assertEqual(checker.failure_excerpt('INFO only\n'), 'No ERROR or CRITICAL records were found in this log.')


if __name__ == '__main__':
    unittest.main()
