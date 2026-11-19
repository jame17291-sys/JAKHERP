import copy
import unittest

from deploy.protected.cloud_enable_key_audit import audit_update


class KeyAuditUpdateTests(unittest.TestCase):
    def test_preserves_other_audits_and_excludes_bindings_from_request(self):
        policy = {"etag": "test-concurrency", "version": 3,
                  "bindings": [{"role": "roles/owner", "members": ["user:example"]}],
                  "auditConfigs": [{"service": "other.googleapis.com", "auditLogConfigs": [
                      {"logType": "DATA_WRITE", "exemptedMembers": ["user:keep"]}]}]}
        original = copy.deepcopy(policy)
        result = audit_update(policy)
        self.assertEqual(policy, original)
        self.assertEqual(result["updateMask"], "auditConfigs,etag")
        self.assertEqual(set(result["policy"]), {"etag", "auditConfigs"})
        self.assertEqual(result["policy"]["auditConfigs"][0], original["auditConfigs"][0])

    def test_update_is_idempotent(self):
        first = audit_update({"etag": "test"})
        self.assertEqual(audit_update(first["policy"]), first)

    def test_existing_read_exemption_is_not_removed_or_silently_accepted(self):
        for service in ("cloudkms.googleapis.com", "allServices"):
            with self.subTest(service=service), self.assertRaises(SystemExit):
                audit_update({"etag": "test", "auditConfigs": [{"service": service,
                    "auditLogConfigs": [{"logType": "DATA_READ", "exemptedMembers": ["user:keep"]}]}]})

    def test_no_unconditional_write_without_etag(self):
        with self.assertRaises(SystemExit):
            audit_update({})
