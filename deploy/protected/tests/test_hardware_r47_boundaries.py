import json
import contextlib
import io
from datetime import datetime,timedelta,timezone
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from deploy.protected import cloud_hardware_r47 as cloud


class HardwareScopeTests(unittest.TestCase):
    def test_verifier_permission_must_be_explicit_and_match_live_window(self):
        account='erp-eval-s4721b-pilot@'+cloud.P+'.iam.gserviceaccount.com';expiry='2026-11-24T07:33:44Z'
        binding={'role':'roles/confidentialcomputing.workloadUser','members':['serviceAccount:'+account],
            'condition':{'title':'bounded-hardware-verifier','expression':'request.time < timestamp("'+expiry+'")'}}
        with patch.object(cloud,'g',return_value={'bindings':[binding]}):cloud.require_verifier_binding(account,expiry)
        for policy in ({'bindings':[]},{'bindings':[dict(binding,role='roles/logging.logWriter')]},
                       {'bindings':[dict(binding,members=['serviceAccount:another'])]}):
            with patch.object(cloud,'g',return_value=policy),self.assertRaisesRegex(RuntimeError,'verifier_grant_required'):
                cloud.require_verifier_binding(account,expiry)
        with patch.object(cloud,'g',return_value={'bindings':[binding]}),self.assertRaisesRegex(RuntimeError,'verifier_grant_required'):
            cloud.require_verifier_binding(account,'2026-11-24T08:00:00Z')

    def prepare_with_pem(self,temporary,pem):
        def fake_cloud(*args):
            if args[:2]==('projects','get-iam-policy'):
                return {'auditConfigs':[{'service':'cloudkms.googleapis.com','auditLogConfigs':[{'logType':'DATA_READ'}]}]}
            if args[:4]==('kms','keys','versions','describe'):
                return {'name':cloud.KEY,'state':'ENABLED','algorithm':'RSA_DECRYPT_OAEP_3072_SHA256','protectionLevel':'SOFTWARE'}
            return []
        with patch.object(cloud,'ROOT',Path(temporary)),patch.object(cloud,'preflight'),\
             patch.object(cloud,'vm',return_value={'status':'TERMINATED','confidentialInstanceConfig':{'confidentialInstanceType':'TDX'}}),\
             patch.object(cloud,'g',side_effect=fake_cloud),patch.object(cloud,'cmd',return_value=pem),\
             contextlib.redirect_stdout(io.StringIO()):
            cloud.prepare()

    def test_public_key_PEM_is_not_mistaken_for_JSON(self):
        with tempfile.TemporaryDirectory() as temporary:
            pem='-----BEGIN PUBLIC KEY-----\npublic synthetic test\n-----END PUBLIC KEY-----\n'
            self.prepare_with_pem(temporary,pem)
            authority=json.loads((Path(temporary)/'authority-public.json').read_text())
            self.assertEqual(authority['pem'],pem)
            self.assertEqual(authority['name'],cloud.KEY)
            self.assertFalse((Path(temporary)/'window.json').exists())

    def test_bad_public_key_response_refuses_before_enrollment(self):
        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaisesRegex(RuntimeError,'public_key_format_mismatch'):
                self.prepare_with_pem(temporary,'unexpected response')
            self.assertFalse((Path(temporary)/'authority-public.json').exists())

    def test_live_compute_resource_is_rejected_before_getting_any_token(self):
        with patch.object(cloud,'owner_token') as token:
            with self.assertRaisesRegex(RuntimeError,'unapproved_compute_api'):
                cloud.api_compute('instance-20261015-185136/setMetadata',{})
            token.assert_not_called()

    def test_replaced_test_instance_id_cannot_be_touched(self):
        name=next(iter(cloud.NAMES))
        with patch.object(cloud,'g',return_value={'id':'different-instance'}):
            with self.assertRaisesRegex(RuntimeError,'original_instance_id_mismatch'):cloud.vm(name)

    def test_insufficient_window_refuses_before_metadata_or_start(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary)
            (root/'window.json').write_text(json.dumps({'expires_utc':(datetime.now(timezone.utc)+timedelta(minutes=2)).isoformat()}))
            with patch.object(cloud,'ROOT',root),patch.object(cloud,'metadata') as metadata:
                with self.assertRaisesRegex(RuntimeError,'window_insufficient'):
                    cloud.run_case(next(iter(cloud.NAMES)),'bounded',positive=True)
                metadata.assert_not_called()

    def test_forged_plain_log_is_not_automatically_accepted_as_hardware_success(self):
        rows=[{'jsonPayload':{'message':'{"event":"r47_hardware_native_result","result":{"all_checks_passed":true}}'}}]
        values=cloud.payloads(rows)
        self.assertTrue(any(x.get('event')=='r47_hardware_native_result' for x in values))
        # This parser only collects evidence. It never manufactures a source-key
        # HMAC or an author KMS audit and grants no acceptance on its own.
        self.assertTrue(all('result_proof' not in x for x in values))
