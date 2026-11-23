import contextlib
import io
import json
import subprocess
import unittest
from unittest.mock import patch

from deploy.protected import cloud_erp_readiness as check


class CloudErpReadinessTests(unittest.TestCase):
    def test_live_server_guard_makes_no_cloud_calls(self):
        with patch.object(check.socket,'gethostname',return_value='instance-20261015-185136'),patch.object(check,'cloud') as cloud:
            with self.assertRaisesRegex(RuntimeError,'Use Cloud Shell'):
                check.main()
            cloud.assert_not_called()

    def test_read_only_report_does_not_echo_billing_identifiers_or_policies(self):
        calls=[]
        def cloud(*args):
            calls.append(args)
            family=args[:3]
            if args[:2]==('projects','describe'):
                return {'projectNumber':'973623904233' if args[2]==check.PROJECT else '862604638262','lifecycleState':'ACTIVE'}
            if family==('billing','projects','describe'):
                return {'billingEnabled':True,'billingAccountName':'NEVER-ECHO-BILLING-ID'}
            if family in (('compute','instances','list'),('compute','disks','list')):return []
            if family==('compute','images','describe-from-family'):
                return {'name':'reviewed-production-image','id':'123','status':'READY'}
            if family==('compute','regions','describe'):return {'quotas':[{'metric':'C3_CPUS','limit':8,'usage':0}]}
            if family==('kms','keys','versions'):return {'state':'DESTROY_SCHEDULED','destroyTime':'2026-11-20T17:44:43Z'}
            raise AssertionError('Unexpected cloud command')
        output=io.StringIO()
        with patch.object(check.socket,'gethostname',return_value='cloudshell'),patch.object(check,'cloud',side_effect=cloud),patch.object(check.subprocess,'run',return_value=subprocess.CompletedProcess([],0,'29.9.3\n','')),contextlib.redirect_stdout(output):
            check.main()
        self.assertNotIn('NEVER-ECHO-BILLING-ID',output.getvalue())
        self.assertIn('"ready_for_next_preparation_step": true',output.getvalue())
        self.assertTrue(all(not {'create','delete','enable','update','add-iam-policy-binding','set-iam-policy'}&set(call) for call in calls))

    def test_cloud_error_response_is_captured_and_not_embedded_in_exception(self):
        result=subprocess.CompletedProcess([],1,'PRIVATE-RESPONSE','PRIVATE-TOKEN')
        with patch.object(check.subprocess,'run',return_value=result):
            with self.assertRaises(RuntimeError) as error:check.cloud('projects','describe',check.PROJECT)
        self.assertNotIn('PRIVATE',str(error.exception))
