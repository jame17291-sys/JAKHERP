"""Diagnostics must identify source failures without disclosing log contents."""
from pinned_server import checked_hostname
import importlib.util
import json
from pathlib import Path
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('rehearsal_diagnostic', ROOT / 'deploy/release/inspect_demo_rehearsal.py')
M = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(M)


class Diagnostic(unittest.TestCase):
    def test_bare_exception_names_and_standard_library_frames_remain_filtered(self):
        result = M.summarize('File "/usr/local/lib/python3.12/ast.py", line 71, in _raise_malformed_node\nStopIteration\nNameError: PRIVATE_ARGUMENT')
        self.assertEqual(set(result['exception_classes']), {'StopIteration', 'NameError'})
        self.assertEqual(result['source_frames'][0]['line'], 71)
        self.assertNotIn('PRIVATE_ARGUMENT', json.dumps(result))

    def test_arbitrary_log_kind_is_rejected_before_path_or_docker_access(self):
        with patch.object(M.os, 'getuid', return_value=0), \
             patch.object(M.socket, 'gethostname', return_value=checked_hostname(M)), patch.object(M.subprocess, 'run') as run:
            with self.assertRaisesRegex(RuntimeError, 'log kind'):
                M.inspect('a' * 32, '../private')
            run.assert_not_called()

    def test_parse_error_returns_source_and_identifier_not_xml_or_record_data(self):
        raw = '''File "/opt/jakh-runtime/vendor/jakh_erp/tools/convert.py", line 574, in convert_file
jakh_erp.tools.convert.ParseError: while parsing /opt/jakh-runtime/addons/jakh_core/views/project.xml:35
Error while validating view near:
<field name="contact_email" value="private.person@example.invalid"/>
Field "x_missing" does not exist in model "project.project"
{'xmlid': 'jakh_core.project_view', 'name': 'Private customer name'}
'''
        result = M.summarize(raw)
        self.assertEqual(result['exception_classes'], ['ParseError'])
        self.assertEqual(result['xml_sources'][0]['line'], 35)
        self.assertEqual(result['xmlids'], ['jakh_core.project_view'])
        self.assertEqual(result['identifiers']['field'], ['x_missing'])
        self.assertEqual(result['identifiers']['model'], ['project.project'])
        self.assertNotIn('private.person', json.dumps(result))
        self.assertNotIn('Private customer', json.dumps(result))

    def test_database_error_never_returns_failing_row_sql_or_secret_arguments(self):
        raw = '''psycopg2.errors.NotNullViolation: null value in column "account_id" of relation "account_move_line" violates not-null constraint
DETAIL: Failing row contains (PRIVATE_CUSTOMER, 999999, private@example.invalid).
query: INSERT INTO account_move_line VALUES ('PRIVATE_CUSTOMER', 'secret-token-987654321')
ValueError: private_argument=private-argument-do-not-disclose
'''
        result = M.summarize(raw)
        self.assertEqual(result['identifiers']['column'], ['account_id'])
        self.assertEqual(result['identifiers']['relation'], ['account_move_line'])
        for value in ('PRIVATE_CUSTOMER', '999999', 'private@example.invalid', 'secret-token', 'private-argument'):
            self.assertNotIn(value, json.dumps(result))

    def test_external_id_and_xpath_signals_are_identified(self):
        result = M.summarize('ValueError: External ID not found in the system: jakh_core.missing_view\nElement cannot be located in parent view')
        self.assertEqual(result['xmlids'], ['jakh_core.missing_view'])
        self.assertTrue(result['signals']['xpath_target_missing'])

    def test_unknown_exception_arguments_are_not_echoed(self):
        result = M.summarize('CustomerPrivateValue: A_PRIVATE_SECRET\nKeyError: "other-private-secret"')
        self.assertEqual(result['exception_classes'], ['KeyError'])
        self.assertNotIn('SECRET', json.dumps(result))
        self.assertNotIn('other-private', json.dumps(result))

    def test_non_source_paths_and_path_traversal_are_not_disclosed(self):
        for value in ('/srv/private-fixture/customer-record.txt', '/opt/jakh-runtime/../secrets/private',
                      '/opt/jakh-runtime/file?token=private'):
            self.assertIsNone(M.source_path(value))
        self.assertEqual(M.source_path('/opt/jakh-runtime/addons/jakh_core/views/forms.xml'),
                         '/opt/jakh-runtime/addons/jakh_core/views/forms.xml')

    def test_wrong_host_or_token_refuses_before_any_docker_inspection(self):
        with patch.object(M.os, 'getuid', return_value=0), \
             patch.object(M.socket, 'gethostname', return_value='other'), patch.object(M.subprocess, 'run') as run:
            with self.assertRaisesRegex(RuntimeError, 'recorded VM'):
                M.inspect('a' * 32)
            run.assert_not_called()
        with patch.object(M.os, 'getuid', return_value=0), \
             patch.object(M.socket, 'gethostname', return_value=checked_hostname(M)), patch.object(M.subprocess, 'run') as run:
            with self.assertRaisesRegex(RuntimeError, 'rehearsal token'):
                M.inspect('../private')
            run.assert_not_called()


if __name__ == '__main__':
    unittest.main()
