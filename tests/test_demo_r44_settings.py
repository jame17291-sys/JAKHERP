"""R44 `settings`: the demonstration's owner-chosen settings, applied by a demo phase (scripts/demo_r44_settings.py)
with sample CRM data, and its release acceptance (deploy/release/r44_checks/settings.py). Native behaviour is exercised
by the phase's own run() and verify() on a seeded synthetic demonstration (see the R44 settings hand-over notes)."""
import ast
from datetime import date, timedelta
from decimal import Decimal
import json
import os
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
PHASE = ROOT / 'scripts/demo_r44_settings.py'
CHECK = ROOT / 'deploy/release/r44_checks/settings.py'
SOURCE = PHASE.read_text()
TREE = ast.parse(SOURCE)


def constants():
    scope = {'Decimal': Decimal}
    body = [node for node in TREE.body if isinstance(node, ast.Assign)]
    exec(compile(ast.Module(body=body, type_ignores=[]), str(PHASE), 'exec'), scope)
    return scope


def function(name):
    return next(node for node in TREE.body if isinstance(node, ast.FunctionDef) and node.name == name)


def text(name):
    return ast.unparse(function(name))


class SettingsPhaseBoundaries(unittest.TestCase):
    def test_contract(self):
        scope = constants()
        self.assertEqual((scope['KEY'], scope['STAGE'], scope['COLLEAGUES'], scope['STAFF_LOGIN']),
                         ('jakh.sales_demo.r44_settings.v1', 'settings', 'jakh_branding.view_as_colleagues', 'staff.'))
        for term in ('require_demo(env)', 'with offline_only(), env.cr.savepoint()', "patch.object(type(env['mail.thread']), '_notify_thread'",
                     'if financial_baseline(env) != before:', 'if prior:', 'env.cr.rollback()', 'replay = run(env)',
                     "'accounting_and_project_facts_unchanged': True", "'mail_queued': False", "'invitations_sent': False",
                     "'new_rows_created': 0", "'read_only_transaction': True", "STAGE + '-verification'", 'already_present'):
            self.assertIn(term, SOURCE)
        run = function('run')
        self.assertIs(run.args.kw_defaults[0].value, False, 'the default rolls back')

    def test_settings_never_install_modules_or_store_a_key(self):
        code = SOURCE.split('"""', 2)[2]
        for term in ('button_immediate_install', 'button_install', 'button_uninstall', 'button_immediate_uninstall', '_install_modules',
                     '.execute()', 'set_values(', '.unlink(', 'su=True', 'commit=True', 'jakh.ai.secret', 'set_key', 'api_key',
                     'set_str(AI_PROVIDER', 'res_groups_users_rel', "'group_ids'", 'UPDATE ', 'INSERT ', 'DELETE '):
            self.assertNotIn(term, code)
        # Groups are applied as the settings page applies them, from the settings model's own classification.
        self.assertIn("_get_classified_fields(list(GROUP_SETTINGS))['group']", text('setting_groups'))
        self.assertIn('groups._apply_group(implied)', text('apply_groups'))
        self.assertIn("route.write({'active': True})", text('apply_route'))
        self.assertIn('company.write(values)', text('apply_companies'))
        self.assertIn("'ai.switched_on'", text('apply_ai'))
        # Leads switched on: the teams that use opportunities use leads too, as the settings page does.
        self.assertIn('moved.use_leads = True', text('apply_leads_teams'))
        self.assertIn('team._alias_get_creation_values()', text('apply_leads_teams'))

    def test_verification_is_read_only(self):
        for name in ('verify', 'crm_check', 'groups_check', 'ai_check', 'boundary_check', 'row_counts', 'sequence_numbers',
                     'order_template', 'colleague', 'holders', 'recorded_missing', 'company_values', 'group_is_on'):
            body = text(name)
            for term in ('.write(', 'set_str', 'set_bool', '_apply_group', '.commit(', 'UPDATE ', '_append('):
                self.assertNotIn(term, body, (name, term))
            self.assertNotRegex(body, r'(?<!Command)\.create\(', name)
        approval = text('approval_check')
        self.assertIn('with env.cr.savepoint():', approval)
        self.assertIn('raise _Rollback()', approval)
        self.assertIn("'name': 'R44 approval check (%s)' % label", approval, 'a named order takes no order number')
        self.assertIn("('product_id.type', '=', 'service')", text('order_template'), 'a service line: no transfer is numbered')
        self.assertIn("buyer.has_group('purchase.group_purchase_manager')", approval, 'a manager would skip the approval')
        self.assertIn('.new(', text('boundary_check'))
        verify = text('verify')
        self.assertIn('row_counts(env) != rows_before', verify)
        self.assertIn('sequence_numbers(env) != numbers_before', verify)


class PurchaseApprovalMinimum(unittest.TestCase):
    def test_five_thousand_dollars_in_each_currency(self):
        scope = constants()
        self.assertEqual(scope['PO_MINIMUM_USD'], Decimal('5000.00'))
        self.assertEqual(scope['AED_PER_USD'], Decimal('3.6725'), 'the UAE dirham peg (UAE Central Bank)')
        self.assertEqual(scope['PO_MINIMUM'], {'USD': Decimal('5000.00'), 'AED': Decimal('18362.50')})
        self.assertIn('if code not in PO_MINIMUM:', text('po_minimum'), 'any other currency is refused')


class SettingsDefinitions(unittest.TestCase):
    def test_groups_match_the_engine_settings(self):
        scope = constants()
        expected = {
            'group_analytic_accounting': ('analytic.group_analytic_accounting', ('base.group_user',)),
            'group_stock_production_lot': ('stock.group_production_lot', ('base.group_user', 'base.group_portal')),
            'group_lot_on_delivery_slip': ('stock.group_lot_on_delivery_slip', ('base.group_user', 'base.group_portal')),
            'group_stock_tracking_owner': ('stock.group_tracking_owner', ('base.group_user',)),
            'group_lot_on_invoice': ('stock_account.group_lot_on_invoice', ('base.group_user',)),
            'group_use_lead': ('crm.group_use_lead', ('base.group_user',)),
            'group_use_recurring_revenues': ('crm.group_use_recurring_revenues', ('base.group_user',)),
        }
        self.assertEqual(scope['GROUP_SETTINGS'], expected)
        self.assertEqual(scope['MTO_ROUTE'], 'stock.route_warehouse0_mto')
        native = os.environ.get('JAKH_NATIVE_SOURCE')
        if not native:
            self.skipTest('JAKH_NATIVE_SOURCE is not set')
        addons = Path(native) / 'odoo/addons'
        found = {}
        for path in addons.glob('*/models/res_config_settings.py'):
            source = path.read_text()
            for match in re.finditer(r"(group_\w+) = fields\.Boolean\((.*?)\)\n", source, re.S):
                implied = re.search(r"implied_group=['\"]([\w.]+)['\"]", match.group(2))
                groups = re.search(r"\bgroup=['\"]([\w.,]+)['\"]", match.group(2))
                if implied:
                    found[match.group(1)] = (implied.group(1), tuple((groups.group(1) if groups else 'base.group_user').split(',')))
        for name, definition in expected.items():
            self.assertEqual(found.get(name), definition, name)
        light = ''.join(path.read_text() for path in addons.glob('*/models/res_groups.py'))
        for implied, _targets in expected.values():
            self.assertIn("'%s'" % implied, light, '%s is a light group: nobody becomes a regular user' % implied)

    def test_settings_left_out_are_modules_that_stay_uninstalled(self):
        scope = constants()
        self.assertEqual(scope['NOT_IN_R44'], {'Margin Analysis': 'product_margin', 'Expiration Dates': 'product_expiry',
                                               'Landed Costs': 'stock_landed_costs', 'Dropshipping': 'stock_dropshipping'})
        installed = set(json.loads((ROOT / 'deploy/runtime-modules.json').read_text())['installedModules'])
        self.assertTrue({'analytic', 'stock_account', 'purchase_stock', 'crm', 'jakh_ai'} <= installed, 'every setting is in an installed module')

    def test_r46_runtime_includes_the_four_deferred_modules_and_their_bridges(self):
        installed = set(json.loads((ROOT / 'deploy/runtime-modules.json').read_text())['installedModules'])
        deferred = set(constants()['NOT_IN_R44'].values())
        self.assertTrue(deferred | {'project_stock_landed_costs', 'sale_stock_product_expiry'} <= installed)


class DemonstrationData(unittest.TestCase):
    def test_leads_and_plans_are_fictional_bilingual_and_complete(self):
        scope = constants()
        leads, todos, opportunities = scope['LEADS'], scope['LEAD_TODOS'], scope['OPPORTUNITIES']
        self.assertEqual(len(leads), 8)
        self.assertEqual({row[1] for row in leads}, {'website', 'phone', 'referral', 'portal'})
        self.assertTrue(all(row[7] in {'az', 'aj', 'du', 'fu', 'rk', 'sh', 'uq'} for row in leads), 'UAE emirates only')
        self.assertTrue(all(row[8] > 0 and row[9] in ('0', '1', '2') for row in leads))
        self.assertTrue(set(scope['TAGS']) >= {row[1] for row in leads} | {row[2] for row in leads if row[2]} | {row[5] for row in opportunities})
        for english, arabic in scope['TAGS'].values():
            self.assertTrue(english.isascii() and re.search('[؀-ۿ]', arabic), english)
        self.assertEqual([(key, months) for key, _en, _ar, months in scope['PLANS']], [('annual', 12), ('monthly', 1)])
        self.assertTrue(all(re.search('[؀-ۿ]', arabic) for _key, _en, arabic, _months in scope['PLANS']))
        self.assertTrue(all(row[1] in {'annual', 'monthly'} and row[2] > 0 and 0 < row[4] < 100 for row in opportunities))
        self.assertEqual(len(opportunities), 3)
        self.assertTrue(all(0 <= index < len(leads) and kind.startswith('mail.mail_activity_data_') and days > 0
                            for index, kind, _summary, days in todos))
        words = json.dumps([leads, todos, opportunities, scope['TAGS'], scope['PLANS']], ensure_ascii=False)
        self.assertNotIn('Odoo', words)
        self.assertNotRegex(words, r'@|https?:|www\.', 'no e-mail address or website')
        self.assertNotRegex(words, r'\+?\d[\d -]{7,}\d', 'no telephone number')

    def test_working_days_skip_the_uae_weekend(self):
        scope = {'timedelta': timedelta}
        exec(compile(ast.Module(body=[function('working_day')], type_ignores=[]), str(PHASE), 'exec'), scope)
        thursday = date(2026, 11, 19)
        self.assertEqual(scope['working_day'](thursday, 1), date(2026, 11, 20))
        self.assertEqual(scope['working_day'](thursday, 2), date(2026, 11, 23), 'Saturday and Sunday are skipped')
        self.assertEqual(scope['working_day'](date(2026, 11, 21), 1), date(2026, 11, 23))

    def test_crm_records_are_owned_and_created_by_the_tendering_colleague(self):
        crm = text('crm_data')
        self.assertIn("env['crm.lead'].with_user(owner)", crm)
        self.assertIn("'user_id': owner.id", crm)
        self.assertIn("'type': 'lead'", crm)
        self.assertIn("'recurring_plan': plans[plan].id", crm)
        self.assertIn('mail_activity_quick_update=True', crm)
        self.assertIn("TENDERING, ORDINARY, BUYER, APPROVER, AI_DESIGNATION = 'tendering_manager', 'storekeeper', 'procurement', "
                      "'purchase_manager', 'project_manager'", SOURCE)


class SettingsAcceptance(unittest.TestCase):
    def test_read_only_and_prefixed(self):
        scope = {}
        exec(CHECK.read_text(), scope)
        check = scope['CHECK']
        compile(check, 'settings-check', 'exec')
        self.assertTrue(check.rstrip().endswith('}'))
        self.assertIn('env.cr.rollback()', check)
        self.assertRegex(check, r'(?m)^r44_settings=\{')
        for term in ('.create(', '.write(', '.unlink(', 'set_str', 'set_bool', 'set_param', '_apply_group', '.commit(', 'UPDATE ',
                     'INSERT ', 'DELETE ', 'button_immediate_install', 'set_values'):
            self.assertNotIn(term, check)
        names = {node.id for node in ast.walk(ast.parse(check)) if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store)}
        self.assertEqual({name for name in names if not name.startswith('r44set_')}, {'r44_settings'})
        asserts = [node for node in ast.walk(ast.parse(check)) if isinstance(node, ast.Assert)]
        self.assertGreaterEqual(len(asserts), 12)
        for node in asserts:
            self.assertIn('R44 settings', ast.unparse(node.msg), 'every assertion names the feature')
        self.assertNotIn('import odoo', check)
        self.assertNotIn('from odoo', check)
        # The same definitions as the phase.
        for name, (implied, targets) in constants()['GROUP_SETTINGS'].items():
            self.assertIn("'%s':('%s',%s)" % (name, implied, json.dumps(sorted(targets)).replace('"', "'").replace(', ', ',')), check)


if __name__ == '__main__':
    unittest.main()
