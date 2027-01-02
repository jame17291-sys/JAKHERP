"""Saved dashboards show only to people who have one (docs/FAULTS.md, 45)."""
import json

from odoo import Command
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user

from odoo.addons.jakh_operations.models.saved_dashboards import DASHBOARDS, OWN_PAGE, SECTION


@tagged('post_install', '-at_install', 'jakh')
class TestSavedDashboards(TransactionCase):
    def opens(self, user):
        menus = self.env['ir.ui.menu'].with_user(user).load_menus(False)
        return {row.get('xmlid'): (row['action_model'], row['action_id']) for key, row in menus.items() if key != 'root'}

    def test_the_menu_follows_the_dashboards_a_person_has(self):
        role = self.env['res.groups'].create({'name': 'Nobody else'})
        user = new_test_user(self.env, 'saved.dashboard.reader', groups='base.group_user')
        self.env['spreadsheet.dashboard'].search([]).write({'group_ids': [Command.set(role.ids)], 'allowed_user_ids': [Command.clear()]})
        action = self.env.ref('spreadsheet_dashboard.ir_actions_dashboard_action')
        without = self.opens(user)
        self.assertNotIn(DASHBOARDS, without)
        self.assertNotIn((action._name, action.id), without.values())
        entry = self.env['jakh.report.catalogue'].search([('action_ref', '=', 'spreadsheet_dashboard.ir_actions_dashboard_action')], limit=1)
        self.assertFalse(entry.with_user(user)._jakh_can_open(action))
        if OWN_PAGE in without:
            self.assertEqual(without[SECTION], without[OWN_PAGE])
        # A dashboard published for the person brings the menu back at once.
        user.group_ids = [Command.link(role.id)]
        self.assertTrue(entry.with_user(user)._jakh_can_open(action))
        self.assertEqual(self.opens(user)[DASHBOARDS], (action._name, action.id))

    def test_supplied_sheets_show_the_company_currency_and_no_typed_figure(self):
        code = self.env.company.currency_id.name
        for sheet in self.env['spreadsheet.dashboard'].search([]):
            with self.subTest(dashboard=sheet.name):
                shown = json.loads(sheet._get_serialized_readonly_dashboard())['snapshot']
                sample = sheet._get_sample_dashboard() or {} if sheet.sample_dashboard_file_path else {}
                for value in [*shown.get('formats', {}).values(), *sample.get('formats', {}).values()]:
                    self.assertNotIn('[$$]', value)
                self.assertNotIn('"-234"', json.dumps(shown))
        sales = self.env.ref('spreadsheet_dashboard_sale.spreadsheet_dashboard_sales', raise_if_not_found=False)
        if sales:
            shown = json.loads(sales._get_serialized_readonly_dashboard())['snapshot']
            self.assertIn('=FORMAT.LARGE.NUMBER(B7)', json.dumps(shown))
            self.assertTrue(any(code in value for value in shown['formats'].values()))
