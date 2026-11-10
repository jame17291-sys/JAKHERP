import importlib.util
from pathlib import Path
import unittest

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('showcase_failure',ROOT/'deploy/release/inspect_demo_showcase_failure.py')
M=importlib.util.module_from_spec(spec);spec.loader.exec_module(M)

class ShowcaseFailure(unittest.TestCase):
    def test_only_software_frames_and_safe_missing_module_leave_private_log(self):
        text='Traceback (most recent call last):\n  File "/private/runtime/tool.py", line 9, in prepare\n    secret_value = "not-for-output"\nModuleNotFoundError: No module named \'mock\'\n'
        result=M.summarize(text)
        self.assertEqual(result['software_frames'],[{'file':'tool.py','line':9,'function':'prepare'}])
        self.assertEqual(result['exceptions'][0]['reason'],"No module named 'mock'")
        self.assertNotIn('not-for-output',str(result));self.assertNotIn('/private',str(result))

    def test_private_business_error_message_is_withheld(self):
        text='Traceback (most recent call last):\n  File "<string>", line 13, in run\njakh_erp.exceptions.AccessError: Customer record confidential value\n'
        result=M.summarize(text)
        self.assertEqual(result['exceptions'][0]['type'],'AccessError')
        self.assertNotIn('confidential',str(result))

    def test_known_guard_reason_is_reported(self):
        reason='Offline preparation queued mail; transaction must roll back.'
        result=M.summarize('Traceback (most recent call last):\njakh_erp.exceptions.UserError: '+reason)
        self.assertEqual(result['exceptions'][0]['reason'],reason)
