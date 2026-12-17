"""Subcontracts › Agreements (R45, walkthrough finding 13): the subcontract purchase orders, for the groups that see the
Subcontracts area and may read purchase orders; no access rule changes."""
from odoo.tools.safe_eval import safe_eval

from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user

GROUPS = ('jakh_core.group_manager', 'jakh_core.group_finance', 'jakh_core.group_procurement')


@tagged('post_install', '-at_install', 'jakh')
class TestSubcontractAgreements(TransactionCase):
    def test_menu_groups_parent_and_action(self):
        menu = self.env.ref('jakh_operations.menu_subcontract_agreements')
        action = self.env.ref('jakh_operations.action_subcontract_agreements')
        self.assertEqual(menu.parent_id, self.env.ref('jakh_operations.menu_area_subcontracts'))
        self.assertEqual(menu.action, action)
        self.assertEqual(set(menu.group_ids), {self.env.ref(xmlid) for xmlid in GROUPS})
        self.assertEqual(action.res_model, 'purchase.order')
        self.assertIn("'create': False", action.context)
        self.assertIn("'hire', 'lease', 'borrow'", action.domain)

    def test_shown_only_to_readers_of_purchase_orders(self):
        context = {'no_reset_password': True, 'mail_create_nolog': True}
        menu = self.env.ref('jakh_operations.menu_subcontract_agreements')
        for xmlid in GROUPS:
            user = new_test_user(self.env, login='qa.agreements.' + xmlid.split('.')[1], groups=xmlid, context=context)
            self.assertTrue(menu.with_user(user)._filter_visible_menus(), xmlid)
            self.assertTrue(self.env['purchase.order'].with_user(user).has_access('read'), xmlid)
            domain = safe_eval(self.env.ref('jakh_operations.action_subcontract_agreements').domain,
                               {'allowed_company_ids': [user.company_id.id]})
            self.assertIn(('company_id', '=', user.company_id.id), domain)
            orders = self.env['purchase.order'].with_user(user).search(domain)
            self.assertFalse(orders.filtered(lambda order: order.company_id != user.company_id))
        for xmlid in ('jakh_core.group_project_manager', 'jakh_core.group_commercial', 'jakh_core.group_commercial_reviewer'):
            user = new_test_user(self.env, login='qa.agreements.no.' + xmlid.split('.')[1], groups=xmlid, context=context)
            self.assertFalse(menu.with_user(user)._filter_visible_menus(), xmlid)
