from odoo import Command
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user

from odoo.addons.jakh_core.tests.forms import open_form


@tagged('post_install', '-at_install', 'jakh', 'jakh_estimate')
class TestSalesTeam(TransactionCase):
    def test_a_sales_team_opens_for_a_reader_without_rights_to_leads(self):
        seller = new_test_user(self.env, login='team.seller', groups='sales_team.group_sale_salesman')
        reader = new_test_user(self.env, login='team.reader', groups='account.group_account_invoice')
        team = self.env['crm.team'].create({'name': 'Counts team', 'crm_team_member_ids': [Command.create({'user_id': seller.id})]})
        self.assertFalse(self.env['crm.lead'].with_user(reader).has_access('read'))
        self.assertEqual(open_form(team, reader)['name'], 'Counts team')
