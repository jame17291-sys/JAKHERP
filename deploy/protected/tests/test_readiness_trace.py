import subprocess
from types import SimpleNamespace
import unittest

from deploy.protected.cloud_trace_readiness import trace_commands


class ReadinessTraceTests(unittest.TestCase):
    def test_credential_stdout_is_returned_to_caller_without_display(self):
        output = []
        result = SimpleNamespace(stdout='synthetic-secret-sentinel')
        base = SimpleNamespace(gcloud=lambda *a, **kw: result)
        trace_commands(base, lambda text, **kw: output.append(text))
        self.assertIs(base.gcloud('auth', 'print-access-token'), result)
        self.assertNotIn(result.stdout, '\n'.join(output))

    def test_timeout_names_stage_without_printing_exception_args_or_output(self):
        output = []
        def fail(*args, **kwargs):
            raise subprocess.TimeoutExpired(['secret-argument-sentinel'], 40,
                                            output='secret-output-sentinel')
        base = SimpleNamespace(gcloud=fail)
        trace_commands(base, lambda text, **kw: output.append(text))
        with self.assertRaises(RuntimeError) as captured:
            base.gcloud('logging', 'read', 'private-query-sentinel',
                        '--project=jakh-protection-keys-261119')
        self.assertIn('logging read / key project timed out', str(captured.exception))
        combined = '\n'.join(output)+str(captured.exception)
        self.assertNotIn('sentinel', combined)
