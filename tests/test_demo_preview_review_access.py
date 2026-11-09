"""Preview credentials must never affect a live container or expose a secret."""
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
def load(name):
    spec=importlib.util.spec_from_file_location(name,ROOT/'deploy/release'/(name+'.py'))
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module
M=load('preview_review_access');D=load('open_preview_review_access')


class ReviewAccess(unittest.TestCase):
    def test_receipt_schema_cannot_echo_extra_credentials_or_secret_values_in_boolean_fields(self):
        good={'stage':'private-preview-review-access','login':M.LOGIN,'passed':True,'created':True,
              'owner_permissions':True,'password_verified':True,'existing_accounts_unchanged':True,
              'mail_queued':False,'original_owner_password_tested':False,'live_services_changed':False}
        M.validate_answer(good)
        for wrong in ({**good,'password':'SECRET_CANARY'},{**good,'created':'SECRET_CANARY'},
                      {**good,'live_services_changed':True}):
            with self.assertRaisesRegex(RuntimeError,'no raw result'):
                M.validate_answer(wrong)

    def test_password_validation_never_echoes_supplied_value(self):
        for value in ('SHORT_SECRET', 'CANARY_SECRET'+ '\n'+'x'*20, 'x'*257, None):
            with self.assertRaisesRegex(RuntimeError,'Choose a password'):
                M.validate_secret(value)
        M.validate_secret('Synthetic-only-valid-secret-123')

    def test_transport_hash_and_native_payload_match_reviewed_source(self):
        self.assertEqual(D.TOOL_SHA,hashlib.sha256((ROOT/'deploy/release/preview_review_access.py').read_bytes()).hexdigest())
        compile(M.ACCOUNT_PAYLOAD,'<preview-only-account>','exec')

    def test_exact_private_copy_identity_and_all_mounts_are_required(self):
        work=Path('/private/preview-copy')
        info={'Name':'/'+M.APP,'Image':M.IMAGE,'Config':{'User':'101:101','Labels':{'jakh.restore-check':M.TOKEN}},
              'State':{'Running':True},'Mounts':[{'Type':'bind','Source':str(work/source),'Destination':dest}
              for source,dest in [('data','/var/lib/jakh-odoo'),('socket','/run/postgresql'),('control','/rehearsal')]]}
        M.validate_container(info,work)
        info['Mounts'].append({'Type':'tmpfs','Destination':'/tmp'})
        M.validate_container(info,work)
        for key,value in [('Name','/jakh-maintenance-r14-live'),('Image','different')]:
            wrong=copy.deepcopy(info);wrong[key]=value
            with self.assertRaisesRegex(RuntimeError,'exact private preview'):
                M.validate_container(wrong,work)
        wrong=copy.deepcopy(info);wrong['Mounts'][0]['Source']='/var/lib/docker/volumes/live/_data'
        with self.assertRaisesRegex(RuntimeError,'exact private preview'):
            M.validate_container(wrong,work)
        wrong=copy.deepcopy(info);wrong['Config']['Labels']['jakh.restore-check']='different'
        with self.assertRaisesRegex(RuntimeError,'exact private preview'):
            M.validate_container(wrong,work)

    def test_wrong_host_or_password_stops_before_any_docker_operation(self):
        with patch.object(M.os,'getuid',return_value=0),patch.object(M.socket,'gethostname',return_value='other-host'), \
             patch.object(M,'private_receipt') as receipt:
            with self.assertRaisesRegex(RuntimeError,'recorded VM'):
                M.run('Valid-synthetic-secret-123')
            receipt.assert_not_called()

    def test_driver_refuses_noninteractive_secret_input_before_remote_action(self):
        source=(ROOT/'deploy/release/preview_review_access.py').read_bytes()
        with patch.object(D.subprocess,'check_output',return_value=source),patch.object(D.sys.stdin,'isatty',return_value=False), \
             patch.object(D.subprocess,'run') as remote:
            with self.assertRaisesRegex(RuntimeError,'interactive Cloud Shell'):
                D.main('a'*40)
            remote.assert_not_called()

    def test_driver_sends_secret_only_over_stdin_not_argv_or_files(self):
        source=(ROOT/'deploy/release/preview_review_access.py').read_bytes();secret='Synthetic-canary-secret-123'
        answer=json.dumps({'passed':True,'login':M.LOGIN})
        with patch.object(D.subprocess,'check_output',return_value=source),patch.object(D.sys.stdin,'isatty',return_value=True), \
             patch.object(D.getpass,'getpass',side_effect=[secret,secret]),patch.object(D.subprocess,'run',return_value=subprocess.CompletedProcess([],0,answer)) as remote, \
             patch('builtins.print'):
            D.main('a'*40)
        self.assertNotIn(secret,str(remote.call_args.args[0]))
        self.assertEqual(json.loads(remote.call_args.kwargs['input'])['password'],secret)
        self.assertNotIn('env',remote.call_args.kwargs)


if __name__=='__main__':unittest.main()
