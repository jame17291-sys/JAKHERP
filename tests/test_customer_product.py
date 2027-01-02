"""A demo feature setting must not silently disappear from clean customers."""
import ast
from pathlib import Path
import sys
import unittest
from unittest.mock import MagicMock, patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import customer_product as product


class CustomerProduct(unittest.TestCase):
    def test_demo_showcase_and_customer_capability_defaults_match(self):
        tree=ast.parse((ROOT/'scripts/complete_demo_showcase.py').read_text())
        features=next(ast.literal_eval(n.value) for n in ast.walk(tree) if isinstance(n,ast.Assign)
            and any(isinstance(t,ast.Name) and t.id=='feature_ids' for t in n.targets))
        settings=next(ast.literal_eval(n.iter.func.value) for n in ast.walk(tree) if isinstance(n,ast.For)
            and isinstance(n.iter,ast.Call) and isinstance(n.iter.func,ast.Attribute)
            and isinstance(n.iter.func.value,ast.Dict) and n.iter.func.attr=='items'
            and 'quotation_validity_days' in ast.literal_eval(n.iter.func.value))
        self.assertEqual(product.FEATURE_GROUPS[:len(features)],features)
        self.assertEqual(set(product.FEATURE_GROUPS) - set(features), set(product.FEATURE_PURPOSES))
        profile=(ROOT/'scripts/demo_feature_profile.py').read_text()
        self.assertIn('from customer_product import FEATURE_GROUPS, COMPANY_SETTINGS',profile)
        self.assertIn('require_exclusive_database(env)',profile)
        self.assertEqual(product.COMPANY_SETTINGS,settings)

    def test_r44_group_and_route_defaults_match_the_demo_phase(self):
        names = {'GROUP_SETTINGS', 'MTO_ROUTE'}
        source = ast.parse((ROOT/'scripts/demo_r44_settings.py').read_text())
        settings = {
            node.targets[0].id: ast.literal_eval(node.value)
            for node in source.body if isinstance(node, ast.Assign)
            and isinstance(node.targets[0], ast.Name) and node.targets[0].id in names
        }
        self.assertEqual(product.R44_GROUP_SETTINGS, settings['GROUP_SETTINGS'])
        self.assertEqual(product.MTO_ROUTE, settings['MTO_ROUTE'])
        self.assertTrue(product.PROFILE_COMPANY_SETTINGS['restrictive_audit_trail'])
        self.assertTrue(product.PROFILE_COMPANY_SETTINGS['jakh_ai_enabled'])
        self.assertTrue(product.PROFILE_COMPANY_SETTINGS['jakh_certificate_independent_default'])
        self.assertTrue(product.PROFILE_COMPANY_SETTINGS['jakh_variation_cost_required'])
        self.assertTrue(product.PROFILE_COMPANY_SETTINGS['jakh_require_wbs_on_purchases'])
        self.assertNotIn('po_double_validation', product.PROFILE_COMPANY_SETTINGS)
        self.assertNotIn('po_double_validation_amount', product.PROFILE_COMPANY_SETTINGS)

    def test_customer_init_uses_full_image_inventory_without_demo_and_enables_profile(self):
        entry=(ROOT/'deploy/container_entrypoint.py').read_text()
        self.assertIn("','.join(initialization_modules())",entry)
        self.assertIn("'--without-demo'",entry)
        self.assertIn("'--product-defaults'",entry)
        self.assertNotIn('seed_sales_demo',entry)
        self.assertNotIn('complete_demo_showcase',entry)
        bootstrap=(ROOT/'scripts/bootstrap_owner.py').read_text()
        self.assertLess(bootstrap.index('Refusing to modify an already-enrolled owner'),bootstrap.index('apply_fresh_product_defaults(env'))
        self.assertIn("'ERP owner' if args.product_defaults",bootstrap)
        self.assertIn('COPY scripts ./scripts',(ROOT/'deploy/Dockerfile').read_text())

    def test_enrolled_database_refused_before_any_changes(self):
        env=MagicMock();env.ref.return_value.login='real.owner@example.test'
        with self.assertRaisesRegex(ValueError,'fresh-enrollment only'):
            product.apply_fresh_product_defaults(env,runtime=Path('/selected-image'))
        env.__getitem__.assert_not_called()

    def test_demo_marker_refused_without_deleting_or_scrubbing_records(self):
        env=MagicMock();env.ref.return_value.login='admin'
        env.__getitem__.return_value.sudo.return_value.get_str.return_value='True'
        with self.assertRaisesRegex(ValueError,'Demo configuration'):
            product.require_empty_customer(env)
        env.__getitem__.return_value.sudo.return_value.unlink.assert_not_called()

    def test_empty_contract_includes_operational_history_and_material_approvals(self):
        for model in ('crm.lead','account.move','project.project','stock.move','hr.employee',
                      'jakh.document','jakh.assurance.case','jakh.material.installation.decision',
                      'jakh.supplier.remittance','jakh.supplier.submission','jakh.training.assignment',
                      'jakh.project.party.member','jakh.data.import.job','survey.user_input'):
            self.assertIn(model,product.EMPTY_BUSINESS_MODELS)
        self.assertNotIn('res.partner',product.EMPTY_BUSINESS_MODELS)
        self.assertNotIn('res.currency',product.EMPTY_BUSINESS_MODELS)

    def test_workshop_and_quality_records_never_reach_a_customer(self):
        """Every record kind of the workshop examples is on the list of what a new customer database must not hold."""
        for model in ('jakh.quality.gauge', 'jakh.quality.check', 'jakh.quality.rejection', 'jakh.quality.recovery', 'jakh.fabrication.release',
                      'jakh.fabrication.tool', 'jakh.fabrication.cutting', 'jakh.curing', 'jakh.curing.plan', 'mrp.production',
                      'jakh.steel.list', 'jakh.steel.piece', 'jakh.steel.load', 'jakh.steel.certificate', 'jakh.steel.machine.file', 'jakh.steel.takeoff'):
            self.assertIn(model, product.EMPTY_BUSINESS_MODELS)
        for script in ('demo_workshop.py', 'demo_people_and_contracts.py', 'demo_order_closing.py', 'demo_planning.py', 'demo_corrections.py', 'demo_steel.py'):
            source = (ROOT/'scripts'/script).read_text()
            key = next(ast.literal_eval(n.value) for n in ast.parse(source).body if isinstance(n, ast.Assign) and n.targets[0].id == 'KEY')
            self.assertIn(key, product.DEMO_PARAMETERS)

    def test_people_pay_and_letters_never_reach_a_customer(self):
        for model in ('jakh.payroll', 'jakh.final.settlement', 'jakh.camp', 'jakh.health.insurance', 'jakh.employee.review',
                      'jakh.project.correspondence', 'jakh.health.run', 'hr.applicant'):
            self.assertIn(model, product.EMPTY_BUSINESS_MODELS)

    def test_a_new_customer_checks_goods_at_receiving(self):
        source = (ROOT/'scripts/customer_product.py').read_text()
        self.assertIn('add_receiving_check(env)', source[source.index('def apply_fresh_product_defaults'):])
        self.assertNotRegex(source[source.index('RECEIVING_CHECK = '):source.index('AI_ENABLED = ')], r'minimum|maximum')

    def test_default_application_never_invokes_demo_seed_or_external_integration(self):
        source=(ROOT/'scripts/customer_product.py').read_text()
        for forbidden in ('.unlink(','.action_approve(','.action_post(','.send_mail(', 'subprocess.run('):
            self.assertNotIn(forbidden,source)

    def test_customer_image_inventory_and_addon_versions_must_match(self):
        import tempfile
        with tempfile.TemporaryDirectory() as directory:
            runtime=Path(directory)
            for name in product.REQUIRED_ADDONS:
                manifest=runtime/'addons'/name/'__manifest__.py'
                manifest.parent.mkdir(parents=True)
                manifest.write_text("{'version':'20.0.6.24.0'}")
            (runtime/'runtime-manifest.json').write_text('{}')
            env=MagicMock()
            modules=env.__getitem__.return_value.sudo.return_value.search.return_value
            modules.mapped.return_value=['base',*product.REQUIRED_ADDONS]
            modules.installed_version='20.0.6.24.0'
            with patch('build_framework_fork.verify_runtime',return_value=({'includedModules':['base',*product.REQUIRED_ADDONS]},None)):
                result=product.verify_release_inventory(env,runtime)
                self.assertEqual(result['modules'],1+len(product.REQUIRED_ADDONS))
                self.assertEqual(len(result['runtime_manifest_sha256']),64)
                with patch('build_framework_fork.verify_runtime',return_value=({'includedModules':['base','l10n_ae','l10n_sa',*product.REQUIRED_ADDONS]},None)):
                    modules.mapped.return_value=['base','l10n_ae',*product.REQUIRED_ADDONS]
                    self.assertEqual(product.verify_release_inventory(env,runtime)['modules'],3+len(product.REQUIRED_ADDONS),
                                     "a customer system installs its own country's localisation only")
                    modules.mapped.return_value=['base','l10n_ae','another_app',*product.REQUIRED_ADDONS]
                    with self.assertRaisesRegex(ValueError,'installed-module inventory'):
                        product.verify_release_inventory(env,runtime)
                modules.mapped.return_value=['base']
                with self.assertRaisesRegex(ValueError,'installed-module inventory'):
                    product.verify_release_inventory(env,runtime)
                modules.mapped.return_value=['base',*product.REQUIRED_ADDONS]
                modules.installed_version='old-version'
                with self.assertRaisesRegex(ValueError,'addon version'):
                    product.verify_release_inventory(env,runtime)

    def test_every_maintained_addon_is_required_for_customer_product(self):
        self.assertEqual(set(product.REQUIRED_ADDONS),{p.parent.name for p in (ROOT/'addons').glob('*/__manifest__.py')})


class UaeTaxNameTests(unittest.TestCase):
    def test_every_uae_vat_rate_gets_a_readable_name_that_keeps_its_emirate(self):
        names = product.UAE_TAX_NAMES
        self.assertEqual(names['uae_sale_tax_5_dubai'], ('5% DU', 'VAT 5% (Dubai)'))
        self.assertEqual(len({new for _old, new in names.values()}), len(names))
        self.assertTrue(all(new.startswith('VAT 5%') for _old, new in names.values()))
