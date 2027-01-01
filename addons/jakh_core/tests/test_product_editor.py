"""The inventory manager adds products; groups, units and deleting stay with the administrator."""
from odoo import Command
from odoo.exceptions import AccessError
from odoo.tests import Form, TransactionCase, tagged
from odoo.tests.common import new_test_user


@tagged('post_install', '-at_install', 'jakh')
class TestProductEditor(TransactionCase):
    def staff(self, code):
        administrator = new_test_user(self.env, login='product.admin.%s' % code, groups='base.group_system')
        wizard = self.env['jakh.access.setup'].with_user(administrator).create({
            'preset_id': self.env['jakh.access.preset'].search([('code', '=', code)]).id, 'name': code,
            'login': 'product.%s' % code, 'email': False, 'designation': code, 'lang': 'en_US',
            'company_ids': [Command.set(self.env.company.ids)], 'company_id': self.env.company.id,
            'project_scope': 'company', 'reason': 'Synthetic designation check'})
        wizard.action_preview()
        wizard.action_apply()
        return self.env['res.users'].search([('login', '=', 'product.%s' % code)])

    def test_inventory_manager_adds_and_corrects_a_product(self):
        manager = self.staff('inventory_manager')
        form = Form(self.env['product.template'].with_user(manager))
        form.name = 'Waterproofing membrane'
        product = form.save()
        self.assertTrue(product.product_variant_id)
        with Form(product) as form:
            form.default_code = 'WPM-10'
            form.standard_price = 120
        self.assertEqual(product.product_variant_id.default_code, 'WPM-10')
        with self.assertRaises(AccessError):
            product.unlink()
        for model in ('product.category', 'uom.uom'):
            self.assertFalse(self.env[model].with_user(manager).has_access('create'), model)

    def test_others_do_not_gain_it(self):
        for code in ('storekeeper', 'director', 'production_manager'):
            preset = self.env['jakh.access.preset'].search([('code', '=', code)])
            if preset:
                self.assertFalse(self.env['product.template'].with_user(self.staff(code)).has_access('create'), code)
