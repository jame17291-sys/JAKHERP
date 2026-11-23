"""Locally constructed log fixtures, not observed Google hardware results."""
import copy
import dataclasses
import unittest

from deploy.protected import host_evidence as evidence,host_proof


class HardwareEvidenceTests(unittest.TestCase):
    def setUp(self):
        pool='jakh-erp-host-eval-test-only'
        self.run=evidence.Run('123456789',pool,
            'projects/'+evidence.AUTHOR+'/locations/global/keyRings/'+pool+'/cryptoKeys/source-unlock/cryptoKeyVersions/1',
            'a'*40,'b'*64,417,'2026-11-20T08:00:00Z','2026-11-20T08:30:00Z','c'*64,'d'*64)
        self.audit={'logName':'projects/'+evidence.AUTHOR+'/logs/cloudaudit.googleapis.com%2Fdata_access',
            'timestamp':'2026-11-20T08:01:00Z','protoPayload':{
                '@type':'type.googleapis.com/google.cloud.audit.AuditLog','serviceName':'cloudkms.googleapis.com',
                'methodName':'AsymmetricDecrypt','resourceName':self.run.key_version,
                'authenticationInfo':{'principalSubject':self.run.subject},
                'authorizationInfo':[{'permission':'cloudkms.cryptoKeyVersions.useToDecrypt',
                    'granted':True,'resource':self.run.key_version}]}}
        self.workload={'logName':'projects/'+evidence.PROJECT+'/logs/confidential-space-launcher',
            'timestamp':'2026-11-20T08:01:00Z','resource':{'type':'gce_instance','labels':{
                'project_id':evidence.PROJECT,'zone':evidence.ZONE,'instance_id':self.run.instance_id}},
            'jsonPayload':{'event':'actual_erp_component_unlocked','source_commit':self.run.source_commit,
                'result_sha256':self.run.result_sha256,'encrypted_python_files':417,
                'full_erp_runtime_tested':False,'customer_erp_accepted':False}}

    def test_both_independent_sources_are_required(self):
        self.assertFalse(evidence.decide(self.run,[self.workload],[])['actual_component_unlock_evidence_matched'])
        self.assertFalse(evidence.decide(self.run,[],[self.audit])['actual_component_unlock_evidence_matched'])
        result=evidence.decide(self.run,[self.workload],[self.audit])
        self.assertTrue(result['actual_component_unlock_evidence_matched'])
        self.assertFalse(result['hardware_unlock_accepted'])
        self.assertFalse(result['host_owner_extraction_resistance_accepted'])
        self.assertFalse(result['full_erp_runtime_accepted'])
        self.assertFalse(result['authenticated_component_result_seen'])

    def test_another_instance_key_failed_status_or_symmetric_fixture_cannot_substitute(self):
        for path,value in [('authenticationInfo',{'principalSubject':self.run.subject+'0'}),
            ('resourceName',self.run.key_version.replace('/1','/2')),
            ('resourceName',self.run.key_version.rsplit('/cryptoKeyVersions/',1)[0]),
            ('methodName','Decrypt'),('status',{'code':7}),('status',{'code':False}),
            ('authorizationInfo',[{'permission':'cloudkms.cryptoKeyVersions.useToDecrypt','granted':False,'resource':self.run.key_version}])]:
            row=copy.deepcopy(self.audit);row['protoPayload'][path]=value
            with self.subTest(field=path,value=value):self.assertFalse(evidence.author_decryption(row,self.run))

    def test_customer_project_log_cannot_replace_author_project_audit(self):
        row=copy.deepcopy(self.audit)
        row['logName']=row['logName'].replace(evidence.AUTHOR,evidence.PROJECT)
        self.assertFalse(evidence.author_decryption(row,self.run))

    def test_stale_logs_and_other_vm_application_results_are_refused(self):
        for field,value in [('timestamp','2026-11-19T08:01:00Z'),('timestamp','2026-11-20T08:31:00Z')]:
            row=copy.deepcopy(self.workload);row[field]=value
            self.assertFalse(evidence.workload_success(row,self.run))
        row=copy.deepcopy(self.workload);row['resource']['labels']['instance_id']='987654321'
        self.assertFalse(evidence.workload_success(row,self.run))
        row=copy.deepcopy(self.workload);row['jsonPayload']['result_sha256']='c'*64
        self.assertFalse(evidence.workload_success(row,self.run))

    def test_run_scope_is_bounded_and_cannot_point_at_another_key_project(self):
        for values in ({'deadline_utc':'2026-11-20T09:00:00Z'},
                       {'key_version':self.run.key_version.replace(evidence.AUTHOR,evidence.PROJECT)},
                       {'encrypted_python_files':True},{'instance_id':'NOT-ENROLLED'}):
            with self.subTest(values=values),self.assertRaises(ValueError):dataclasses.replace(self.run,**values)

    def test_malformed_application_log_structures_do_not_crash_or_pass(self):
        for resource in (None,[],{'labels':None},{'labels':[]}):
            row=copy.deepcopy(self.workload);row['resource']=resource
            with self.subTest(resource=resource):self.assertFalse(evidence.workload_success(row,self.run))

    def test_customer_success_log_needs_a_key_bound_result_proof(self):
        key=b't'*32  # Public, synthetic unit-test key only.
        scope=host_proof.fields(instance_id=self.run.instance_id,run_nonce=self.run.run_nonce,
            bundle_sha256=self.run.bundle_sha256,source_commit=self.run.source_commit,
            result_sha256=self.run.result_sha256,encrypted_python_files=self.run.encrypted_python_files)
        forged=copy.deepcopy(self.workload)
        proof={k:scope[k] for k in ('instance_id','run_nonce','bundle_sha256')}
        proof['hmac_sha256']='0'*64
        forged['jsonPayload']['result_proof']=proof
        self.assertFalse(evidence.decide(self.run,[forged],[self.audit],author_bundle_key=key)['authenticated_component_result_seen'])
        proof['hmac_sha256']=host_proof.make(key,scope)
        matched=evidence.decide(self.run,[forged],[self.audit],author_bundle_key=key)
        self.assertTrue(matched['authenticated_component_and_author_evidence_matched'])
        self.assertFalse(matched['hardware_unlock_accepted'])
        self.assertFalse(evidence.decide(self.run,[forged],[self.audit],author_bundle_key=b'x'*32)['authenticated_component_result_seen'])
        self.assertFalse(evidence.decide(self.run,[forged],[],author_bundle_key=key)['authenticated_component_and_author_evidence_matched'])
        another=dataclasses.replace(self.run,instance_id='987654321')
        replay=copy.deepcopy(forged);replay['resource']['labels']['instance_id']=another.instance_id
        replay['jsonPayload']['result_proof']['instance_id']=another.instance_id
        audit=copy.deepcopy(self.audit);audit['protoPayload']['authenticationInfo']['principalSubject']=another.subject
        self.assertFalse(evidence.decide(another,[replay],[audit],author_bundle_key=key)['authenticated_component_result_seen'])
        proof['run_nonce']='e'*64
        self.assertFalse(evidence.decide(self.run,[forged],[self.audit],author_bundle_key=key)['authenticated_component_result_seen'])
