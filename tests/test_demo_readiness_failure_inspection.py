import importlib.util
from pathlib import Path
import unittest
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('readiness_failure',ROOT/'deploy/release/inspect_demo_readiness_failure.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)

class ReadinessFailure(unittest.TestCase):
    def test_exact_attempt_and_parent_are_pinned(self):
        self.assertEqual(m.FOLDER,'public-r30-live-05deb0c32637')
        self.assertEqual(m.SOURCE,'8b845fa888dc5222f65533358b309f7fbff3dd97')
        self.assertIn("('jakh-demo-r29-live',)",Path(m.__file__).read_text())

    def test_chained_native_metadata_failure_retains_technical_root_cause(self):
        text='Traceback (most recent call last):\n  File "/private/source/ir_model.py", line 80, in lookup\nValueError: External ID not found in the system: base.module_category_example\nDuring handling of the above exception, another exception occurred:\nTraceback (most recent call last):\n  File "/private/source/convert.py", line 180, in parse\njakh_erp.tools.convert.ParseError: Confidential XML record values\n'
        result=m.summarize(text)
        self.assertEqual(result['exceptions'][0]['reason'],'External ID not found in the system: base.module_category_example')
        self.assertEqual(result['exceptions'][1]['type'],'ParseError')
        self.assertNotIn('Confidential',str(result));self.assertNotIn('/private',str(result))

    def test_postgresql_classes_are_reported_without_private_details(self):
        result=m.summarize('Traceback (most recent call last):\n  File "sql_db.py", line 418, in execute\npsycopg2.errors.InsufficientPrivilege: permission denied for schema public\n')
        self.assertEqual(result['exceptions'][0],{'type':'InsufficientPrivilege','reason':'permission denied for schema public'})
        result=m.summarize('Traceback (most recent call last):\npsycopg2.errors.UndefinedTable: private customer table name\n')
        self.assertEqual(result['exceptions'][0]['type'],'UndefinedTable')
        self.assertNotIn('private customer',str(result))

    def test_other_values_and_command_source_are_never_printed(self):
        result=m.summarize('Traceback (most recent call last):\n  File "<string>", line 1, in run\n    password="secret"\nValueError: Customer financial or credential values\n')
        self.assertEqual(result['exceptions'][0]['reason'],'Message withheld; software frames reported without record values')
        self.assertNotIn('secret',str(result));self.assertNotIn('financial',str(result))

    def test_remaining_prerequisites_are_read_only_boolean_aggregates(self):
        source=Path(m.__file__).read_text()
        self.assertIn('BEGIN READ ONLY;',source)
        self.assertIn('ROLLBACK;',source)
        self.assertIn("result['remaining_demo_prerequisites']=json.loads(answer.stdout.strip())",source)
        result=m.summarize('Traceback (most recent call last):\nUserError: The retained fictional project-manager employee is required.\n')
        self.assertEqual(result['exceptions'][0]['reason'],'The retained fictional project-manager employee is required.')
