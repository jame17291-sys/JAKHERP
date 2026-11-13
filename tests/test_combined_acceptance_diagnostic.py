"""Saved-log diagnostics expose software locations, not customer values."""
import importlib.util
from pathlib import Path
import unittest

SPEC = importlib.util.spec_from_file_location('combined_failure', Path(__file__).resolve().parents[1] /
    'deploy/release/inspect_combined_acceptance_failure.py')
M = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(M)


class CombinedFailureDiagnostic(unittest.TestCase):
    def test_error_values_and_paths_are_withheld_but_frames_remain(self):
        result = M.summarize('Traceback (most recent call last):\n'
            '  File "/private/path/script.py", line 42, in verify\n'
            'AccessError: SECRET CUSTOMER VALUE\n')
        self.assertEqual(result['software_frames'], [{'file': 'script.py', 'line': 42, 'function': 'verify'}])
        self.assertNotIn('SECRET', str(result))
        self.assertNotIn('/private/path', str(result))

    def test_assertion_location_is_available_without_its_value(self):
        result = M.summarize('Traceback (most recent call last):\n'
            '  File "<string>", line 123, in <module>\nAssertionError: PRIVATE RECORD\n')
        self.assertEqual(result['software_frames'][-1]['line'], 123)
        self.assertEqual(result['exceptions'][-1]['type'], 'AssertionError')
        self.assertNotIn('PRIVATE RECORD', str(result))

    def test_pins_exact_attempt(self):
        self.assertEqual(M.FOLDER, 'public-r28-live-09a6c4d3c6d5')
        self.assertEqual(M.SOURCE, 'e5e505bb742188aeb7b08e61387c6de7c17bc691')
        self.assertEqual(M.LOG, 'operation-a19222ccc3a64da5b7f17fbd1598eede.private.log')
