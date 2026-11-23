import json
import unittest

from deploy.protected.cloud_fixture_policy import with_empty_override_encodings, with_runtime_hostnames


class RuntimeEnvironmentPolicyTests(unittest.TestCase):
    def test_only_same_vm_hostnames_are_added_and_other_guards_stay_exact(self):
        environment = {'PATH': '/usr/local/bin:/usr/bin', 'PYTHON_VERSION': '3.12.14'}
        prefix = "assertion.hwmodel == 'GCP_INTEL_TDX' && "
        suffix = " && assertion.submods.container.env_override == {} && assertion.secboot == true"
        original = prefix + 'assertion.submods.container.env == ' + json.dumps(environment) + suffix
        updated = with_runtime_hostnames(original)
        self.assertTrue(updated.startswith(prefix))
        self.assertTrue(updated.endswith(suffix))
        profiles = json.JSONDecoder().raw_decode(updated[len(prefix+'assertion.submods.container.env in '):])[0]
        self.assertEqual(len(profiles), 3)
        for profile in profiles:
            self.assertEqual({k:v for k,v in profile.items() if k != 'HOSTNAME'}, environment)
            self.assertTrue(profile['HOSTNAME'].startswith('jakh-protection-fixture'))
        self.assertNotIn('attacker.example', {p['HOSTNAME'] for p in profiles})

    def test_unexpected_environment_keys_are_not_silently_approved(self):
        for key in ('HOSTNAME', 'PYTHONPATH', 'SECRET'):
            condition = 'assertion.submods.container.env == ' + json.dumps({
                'PYTHON_VERSION': '3.12.14', key: 'unexpected'}) + ' && assertion.secboot == true'
            with self.assertRaises(ValueError): with_runtime_hostnames(condition)

    def test_ambiguous_or_missing_environment_clauses_are_refused(self):
        clause = 'assertion.submods.container.env == {"PYTHON_VERSION":"3.12.14"} && '
        for condition in ('true', clause+clause+'true'):
            with self.assertRaises(ValueError): with_runtime_hostnames(condition)

    def test_empty_override_normalization_keeps_effective_settings_guards(self):
        original = ('assertion.submods.container.cmd_override == [] && '
                    'assertion.submods.container.env_override == {} && '
                    "assertion.submods.container.args == ['/approved'] && assertion.secboot == true")
        updated = with_empty_override_encodings(original)
        self.assertTrue(updated.endswith("assertion.submods.container.args == ['/approved'] && assertion.secboot == true"))
        for field, empty in [('cmd_override', '[]'), ('env_override', '{}')]:
            claim = 'assertion.submods.container.' + field
            self.assertIn('(!has('+claim+') || '+claim+' == null || '+claim+' == '+empty+')', updated)

    def test_nonempty_override_rules_cannot_be_silently_normalized(self):
        with self.assertRaises(ValueError):
            with_empty_override_encodings("assertion.submods.container.cmd_override == ['evil'] && assertion.submods.container.env_override == {}")
