import unittest

from deploy.protected import cloud_host_policy as policy


class CloudHostPolicyTests(unittest.TestCase):
    def setUp(self):
        self.config = {'User':'65532:65532','Entrypoint':list(policy.ARGV),'Cmd':[],
                       'WorkingDir':'/opt/jakh-eval','Labels':dict(policy.LABELS),
                       'Env':['PATH=/usr/local/bin:/usr/bin','PYTHON_VERSION=3.12.14']}
        self.inputs = {'digest':'sha256:'+'f'*64,'instance_name':'jakh-erp-eval-test',
                       'workload_account':'erp-eval-test@'+policy.PROJECT+'.iam.gserviceaccount.com'}

    def test_enrollment_changes_only_the_expected_instance_id(self):
        disabled = policy.condition(self.config, **self.inputs)
        enrolled = policy.condition(self.config, **self.inputs, instance_id='123456789')
        self.assertEqual(disabled.count('NOT-ENROLLED'), 1)
        self.assertEqual(enrolled, disabled.replace('NOT-ENROLLED', '123456789'))
        self.assertIn('jakh-erp-eval-test.us-central1-c.c.'+policy.PROJECT+'.internal', enrolled)
        self.assertIn('disabled-since-boot', enrolled)
        self.assertIn(self.inputs['digest'], enrolled)

    def test_image_with_an_unsafe_override_or_operator_configuration_is_refused(self):
        for override in ({'User':'0'}, {'ExposedPorts':{'22/tcp':{}}},
                         {'Labels':{**policy.LABELS,'tee.launch_policy.allow_cmd_override':'true'}},
                         {'Env':self.config['Env']+['PYTHONPATH=/data']}):
            with self.subTest(override=override), self.assertRaises(ValueError):
                policy.condition({**self.config, **override}, **self.inputs)

    def test_other_project_or_non_digest_reference_is_refused(self):
        for override in ({'workload_account':'erp-eval-test@unrelated.iam.gserviceaccount.com'},
                         {'digest':'latest'}, {'instance_id':'*'}):
            with self.subTest(override=override), self.assertRaises(ValueError):
                policy.condition(self.config, **{**self.inputs, **override})
