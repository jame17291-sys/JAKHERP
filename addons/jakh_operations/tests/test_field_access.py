from lxml import etree

from odoo.tests import TransactionCase, new_test_user, tagged

# The record itself opens these, the person never chooses it.
OPENED_FROM = {('jakh.correspondence.decision', 'record_id')}


@tagged('post_install', '-at_install', 'jakh')
class TestFieldAccess(TransactionCase):
    def test_a_role_can_fill_in_what_it_must(self):
        """Who may create a record can also read what its required fields choose from."""
        administrator = new_test_user(self.env, login='field.access.admin', groups='base.group_system')
        wrong, presets = [], self.env['jakh.access.preset'].search([('available', '=', True)])
        self.assertGreater(len(presets), 20)
        for preset in presets:
            wizard = self.env['jakh.access.setup'].with_user(administrator).create({
                'preset_id': preset.id, 'company_ids': self.env.company.ids, 'company_id': self.env.company.id,
                'project_scope': 'company', 'name': preset.code, 'login': 'field.access.' + preset.code,
                'designation': preset.code, 'lang': 'en_US', 'reason': 'Synthetic field access acceptance'})
            wizard.action_preview()
            wizard.action_apply()
            role = preset.code
            person = self.env(user=self.env['res.users'].search([('login', '=', wizard.login)]).id)
            for name in self.env.registry:
                model = person[name]
                if not name.startswith('jakh.') or model._abstract or not model.has_access('create'):
                    continue
                wrong += [(role, name, field.name, field.comodel_name) for field in model._fields.values()
                          if field.type == 'many2one' and field.required and not field.compute and not field.related
                          and field.comodel_name != 'hr.employee' and (name, field.name) not in OPENED_FROM
                          and not person[field.comodel_name].has_access('read')]
        self.assertFalse(wrong)

    def test_a_field_without_a_list_is_shown_only(self):
        """A choice from records the role may not read is not offered, and its value is kept."""
        storekeeper = new_test_user(self.env, login='field.access.stores', groups='stock.group_stock_user,sales_team.group_sale_salesman_all_leads')
        clerk = new_test_user(self.env, login='field.access.clerk', groups='account.group_account_invoice')
        self.assertFalse(self.env['crm.lead'].with_user(clerk).has_access('read'))
        for person, offered in ((storekeeper, True), (clerk, False)):
            arch = etree.fromstring(self.env['sale.order'].with_user(person).get_view(view_type='form')['arch'])
            field = arch.xpath('//field[@name="opportunity_id"]')[0]
            self.assertEqual(field.get('force_save') == 'True' and field.get('readonly') == 'True', not offered, person.login)
