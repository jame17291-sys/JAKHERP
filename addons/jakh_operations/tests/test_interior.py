"""The redesigned screens retain controls, conditional hire inputs and role boundaries."""
from lxml import etree
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user


@tagged('post_install', '-at_install', 'jakh', 'jakh_interior')
class TestInterior(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.manager = new_test_user(cls.env, login='interior.manager', groups='jakh_core.group_manager')
        cls.technical = new_test_user(cls.env, login='interior.technical', groups='jakh_core.group_technical')

    def arch(self, model, xmlid, user, lang='en_US'):
        return etree.fromstring(self.env[model].with_user(user).with_context(lang=lang).get_view(
            view_id=self.env.ref(xmlid).id, view_type='form')['arch'])

    def test_project_overview_is_first_and_setup_is_secondary(self):
        for lang in ('en_US', 'ar_001'):
            doc = self.arch('project.project', 'project.edit_project', self.manager, lang)
            self.assertEqual(doc.xpath('//notebook/page[1]')[0].get('name'), 'jakh_overview')
            self.assertTrue(doc.xpath('//page[@name="jakh_project_setup"]//button[@name="action_jakh_prepare_cost_centre"]'))
            self.assertTrue(doc.xpath('//page[@name="jakh_overview"]//field[@name="task_ids"]/list[@edit="0"]'))

    def test_technical_role_keeps_tasks_but_not_financial_overview_or_finance_policy(self):
        doc = self.arch('project.project', 'project.edit_project', self.technical)
        self.assertTrue(doc.xpath('//page[@name="jakh_overview"]//button[@name="action_view_tasks"]'))
        self.assertFalse(doc.xpath('//page[@name="jakh_overview"]//button[@name="action_jakh_project_workspace"]'))
        doc = self.arch('jakh.project.contract', 'jakh_operations.contract_form', self.technical)
        self.assertFalse(doc.xpath('//field[@name="current_contract_value"]'))
        self.assertFalse(doc.xpath('//field[@name="retention_account_id"]'))

    def test_hire_columns_react_to_purchase_hire_and_mixed_lines(self):
        Request = self.env['jakh.purchase.request'].with_user(self.manager)
        request = Request.new({'line_ids': [(0, 0, {'name': 'Purchase', 'jakh_acquisition': 'purchase'})]})
        self.assertFalse(request.jakh_has_hire)
        request.line_ids[0].jakh_acquisition = 'hire'
        self.assertTrue(request.jakh_has_hire)
        request.line_ids[0].jakh_acquisition = 'purchase'
        self.assertFalse(request.jakh_has_hire)

    def test_invoice_corrections_retain_security_and_native_methods(self):
        doc = self.arch('account.move', 'account.view_move_form', self.manager)
        for method in ('action_reverse', 'button_draft', 'action_debit_note'):
            buttons = doc.xpath('//details[contains(@class,"jakh-corrections")]//button[@name="%s"]' % method)
            self.assertEqual(len(buttons), 1)
            self.assertTrue(buttons[0].get('invisible'))
            self.assertEqual(buttons[0].get('type'), 'object')
        self.assertTrue(doc.xpath('//header/button[@name="action_post"]'))
