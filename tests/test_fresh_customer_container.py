"""Guard the disposable container rehearsal without assuming local Docker exists."""
import importlib.util
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'deploy/release'))
SPEC=importlib.util.spec_from_file_location('fresh_container',ROOT/'scripts/check_fresh_customer_container.py')
M=importlib.util.module_from_spec(SPEC);SPEC.loader.exec_module(M)


class FreshCustomerContainer(unittest.TestCase):
    def test_stopped_app_remains_selectable_for_its_matched_backup(self):
        def compose(*args,**kwargs):
            # Model Compose's default exclusion of stopped containers.
            identity='a'*64 if '--all' in args else ''
            return subprocess.CompletedProcess(args,0,identity+'\n','')
        self.assertEqual(M.selected_container_id(compose,'app'),'a'*64)

    def test_missing_or_ambiguous_containers_stop_before_copy(self):
        for identity in ['', 'a'*64+'\n'+'b'*64, 'not-a-container-id']:
            with self.subTest(identity=identity),self.assertRaises(RuntimeError):
                M.selected_container_id(lambda *a,**k:subprocess.CompletedProcess(a,0,identity,''),'app')

    def test_http_target_is_the_selected_customers_private_bridge(self):
        networks={'customer_private':{'IPAddress':'172.24.0.3'},'other_private':{'IPAddress':'172.25.0.3'}}
        self.assertEqual(M.bridge_http_base(networks,'customer_private'),'http://172.24.0.3:8069')
        with self.assertRaises(KeyError):M.bridge_http_base(networks,'missing_private')
        for address in ['8.8.8.8','127.0.0.1','0.0.0.0','224.0.0.1','not-an-ip']:
            with self.subTest(address=address),self.assertRaises(ValueError):
                M.bridge_http_base({'customer_private':{'IPAddress':address}},'customer_private')

    def test_mutable_image_names_are_refused_before_any_resource_creation(self):
        with patch.object(M,'checked') as checked:
            for name in ['latest','jakh-demo-candidate:20261105-r17','sha256:short']:
                with self.assertRaises(ValueError):M.run(name)
            checked.assert_not_called()

    def test_negative_readiness_probe_may_return_nonzero_without_masking_it(self):
        with patch.object(M.subprocess,'run',return_value=subprocess.CompletedProcess(['probe'],1)) as run:
            self.assertEqual(M.checked(['probe'],check=False).returncode,1)
            self.assertFalse(run.call_args.kwargs['check'])

    def test_validated_image_is_required_before_secrets_or_compose_resources(self):
        with patch.object(M,'verify_candidate',side_effect=RuntimeError('integrity failed')), patch.object(M.Path,'mkdir') as mkdir:
            with self.assertRaisesRegex(RuntimeError,'integrity failed'):M.run('sha256:'+'a'*64)
            mkdir.assert_not_called()

    def test_image_versions_follow_exact_checkout_instead_of_archived_release(self):
        import json,tempfile
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            manifest=root/'addons/jakh_operations/__manifest__.py'
            manifest.parent.mkdir(parents=True)
            manifest.write_text("{'version':'20.0.6.21.0'}")
            profile=root/'deploy/runtime-modules.json'
            profile.parent.mkdir()
            profile.write_text(json.dumps({'installedModules':['base','jakh_operations']}))
            with patch.object(M,'ROOT',root),patch.object(M,'checked') as checked:
                M.verify_candidate('sha256:'+'a'*64)
                arguments=checked.call_args_list[-1].args[0]
                self.assertEqual(json.loads(arguments[-1]),['base','jakh_operations'])
                self.assertEqual(json.loads(arguments[-2]),{'jakh_operations':'20.0.6.21.0'})
                self.assertIn('assert reviewed == declared',arguments[-3])
                self.assertIn('assert actual == version',arguments[-3])
                self.assertIn('verify_runtime(root)',arguments[-3])

    def test_missing_manifest_inventory_refuses_before_docker(self):
        import tempfile
        with tempfile.TemporaryDirectory() as directory,patch.object(M,'ROOT',Path(directory)),patch.object(M,'checked') as checked:
            with self.assertRaisesRegex(ValueError,'No maintained'):M.verify_candidate('sha256:'+'a'*64)
            checked.assert_not_called()
