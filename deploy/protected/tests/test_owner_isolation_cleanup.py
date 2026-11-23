"""An interrupted API probe must not retain its temporary project Owner grant."""
import contextlib
import io
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import patch
from deploy.protected import cloud_owner_isolation_check as probe


class OwnerIsolationCleanupTests(unittest.TestCase):
    def test_api_failure_still_removes_owner_and_temporary_identity(self):
        calls=[];granted=False
        def cloud(*args,**kwargs):
            nonlocal granted
            calls.append(args)
            if args[:2]==('projects','describe'):
                return {'projectNumber':'973623904233' if args[2]==probe.PROJECT else '862604638262'}
            if args[:4]==('kms','keys','versions','describe'):
                return {'name':probe.KEY+'/cryptoKeyVersions/1','state':'DISABLED'}
            if args[:3]==('iam','service-accounts','describe'): return None
            if args[:2]==('projects','add-iam-policy-binding'): granted=True
            if args[:2]==('projects','remove-iam-policy-binding'): granted=False
            if args[:2]==('projects','get-iam-policy'):
                return {'bindings':[{'role':'roles/owner','members':['serviceAccount:'+probe.ACCOUNT]}]} if granted else {}
            return {}
        with tempfile.TemporaryDirectory() as temporary:
            with patch.object(probe,'gcloud',side_effect=cloud),patch.object(probe.socket,'gethostname',return_value='synthetic'),patch.object(probe.subprocess,'check_output',return_value=probe.HUMAN),patch.object(probe.subprocess,'run',return_value=SimpleNamespace(returncode=0,stdout='synthetic-token')),patch.object(probe,'api',side_effect=TimeoutError),patch.object(Path,'home',return_value=Path(temporary)),contextlib.redirect_stdout(io.StringIO()):
                probe.main()
            import json
            report=json.loads((Path(temporary)/'jakh-owner-isolation-261123.json').read_text())
        self.assertTrue(report['temporary_owner_grant_removed'])
        self.assertTrue(report['temporary_account_deleted'])
        self.assertFalse(report['all_checks_passed'])
        self.assertTrue(any(call[:2]==('projects','remove-iam-policy-binding') for call in calls))
        self.assertTrue(any(call[:3]==('iam','service-accounts','delete') for call in calls))
        self.assertFalse(any(probe.AUTHOR in call and call[:2] in [('projects','add-iam-policy-binding'),('projects','remove-iam-policy-binding')] for call in calls))

    def test_live_host_is_rejected_before_any_cloud_command(self):
        with patch.object(probe.socket,'gethostname',return_value='instance-20261015-185136'),patch.object(probe,'gcloud') as cloud:
            with self.assertRaisesRegex(RuntimeError,'never_run_on_live_host'): probe.main()
            cloud.assert_not_called()
