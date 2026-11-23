"""Synthetic evidence-validation tests, not observed hardware results."""
import copy
import hashlib
import unittest
from deploy.protected import hardware_r47_evidence as evidence,host_proof
from deploy.protected.erp_vault import canonical


class CurrentHardwareEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.key=b't'*32;self.bundle='b'*64;self.nonce='c'*64
        self.result={'checks':{'synthetic_'+str(i):True for i in range(25)},'all_checks_passed':True,
            'installed_modules':166,'synthetic_only':True,'http_listener_started':False,
            'database_stopped':True,'attestation_sha256':'d'*64,'attestation_issued_at':1795507260,
            'completed_utc':'2026-11-24T08:02:00Z'}
        self.audit={'logName':f'projects/{evidence.AUTHOR}/logs/cloudaudit.googleapis.com%2Fdata_access',
            'timestamp':'2026-11-24T08:01:00Z','protoPayload':{
                '@type':'type.googleapis.com/google.cloud.audit.AuditLog','serviceName':'cloudkms.googleapis.com',
                'methodName':'AsymmetricDecrypt','resourceName':evidence.KEY,
                'authenticationInfo':{'principalSubject':evidence.SUBJECT},
                'authorizationInfo':[{'permission':'cloudkms.cryptoKeyVersions.useToDecrypt','granted':True,'resource':evidence.KEY}]}}
        self.report={'instance_id':evidence.PILOT,'positive_case':True,'vm_stopped':True,
            'started_utc':'2026-11-24T08:00:00Z','ended_utc':'2026-11-24T08:03:00Z','observed':{}}
        self.sign()

    def sign(self):
        digest=hashlib.sha256(canonical(self.result)).hexdigest()
        scope=host_proof.fields(instance_id=evidence.PILOT,run_nonce=self.nonce,bundle_sha256=self.bundle,
            source_commit=evidence.SOURCE,result_sha256=digest,encrypted_python_files=475)
        self.report['observed']['native_result']={'event':'r47_hardware_native_result','instance_id':evidence.PILOT,
            'source_commit':evidence.SOURCE,'encrypted_python_files':475,'result':self.result,'result_sha256':digest,
            'result_proof':dict(scope,hmac_sha256=host_proof.make(self.key,scope))}

    def check(self,**kwargs):
        return evidence.verify_positive(self.report,kwargs.pop('audits',[self.audit]),bundle_key=kwargs.pop('key',self.key),
            bundle_sha256=self.bundle,run_nonce=kwargs.pop('nonce',self.nonce),seen_tokens=kwargs.pop('seen',set()))

    def test_synthetic_valid_proof_authenticates_only_its_narrow_statement(self):
        value=self.check()
        self.assertTrue(value['native_hardware_result_authenticated'])
        self.assertFalse(value['all_extraction_paths_accepted'])
        self.assertFalse(value['customer_distribution_approved'])

    def test_bad_key_nonce_result_or_missing_independent_audit_refused(self):
        for changes in ({'key':b'x'*32},{'nonce':'e'*64},{'audits':[]}):
            with self.subTest(changes=tuple(changes)),self.assertRaises(ValueError):self.check(**changes)
        self.result['checks']['synthetic_0']=False
        with self.assertRaises(ValueError):self.check()

    def test_same_boot_replay_refused(self):
        seen=set();self.check(seen=seen)
        with self.assertRaises(ValueError):self.check(seen=seen)

    def test_stale_attestation_even_with_valid_source_key_signature_refused(self):
        self.result['attestation_issued_at']-=3600;self.sign()
        with self.assertRaises(ValueError):self.check()

    def test_customer_log_old_key_other_principal_or_denied_audit_refused(self):
        for mutate in (
            lambda a:a.update(logName='projects/customer/logs/cloudaudit.googleapis.com%2Fdata_access'),
            lambda a:a['protoPayload'].update(resourceName=evidence.KEY[:-1]+'2'),
            lambda a:a['protoPayload']['authenticationInfo'].update(principalSubject=evidence.SUBJECT+'0'),
            lambda a:a['protoPayload'].update(status={'code':7}),
            lambda a:a['protoPayload'].update(status={'code':False}),
            lambda a:a.update(timestamp='2026-11-24T07:59:59Z')):
            audit=copy.deepcopy(self.audit);mutate(audit)
            with self.subTest(audit=audit),self.assertRaises(ValueError):self.check(audits=[audit])
