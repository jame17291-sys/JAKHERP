"""Navigation must retain source/target ACLs, company scope and read-only roles."""
from odoo.exceptions import AccessError
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user


@tagged('post_install', '-at_install', 'jakh', 'jakh_process_navigation')
class TestProcessNavigation(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.manager = new_test_user(cls.env, login='jakh.navigation.manager', groups='jakh_core.group_manager')
        cls.technical = new_test_user(cls.env, login='jakh.navigation.technical', groups='jakh_core.group_technical')
        cls.customer = cls.env['res.partner'].create({'name': 'Synthetic navigation client'})
        cls.project = cls.env['project.project'].with_user(cls.manager).create({
            'name': 'Navigation project', 'company_id': cls.env.company.id, 'user_id': cls.manager.id})
        cls.project.message_subscribe(partner_ids=[cls.technical.partner_id.id])
        cls.other_project = cls.env['project.project'].with_user(cls.manager).create({
            'name': 'Unrelated navigation project', 'company_id': cls.env.company.id, 'user_id': cls.manager.id})
        cls.contract = cls.env['jakh.project.contract'].with_user(cls.manager).create({
            'name': 'Navigation contract', 'project_id': cls.project.id, 'partner_id': cls.customer.id})
        cls.other_contract = cls.env['jakh.project.contract'].with_user(cls.manager).create({
            'name': 'Unrelated contract', 'project_id': cls.other_project.id, 'partner_id': cls.customer.id})
        cls.certificate = cls.env['jakh.payment.certificate'].with_user(cls.manager).create({
            'name': 'Navigation measurement', 'contract_id': cls.contract.id})
        cls.other_certificate = cls.env['jakh.payment.certificate'].with_user(cls.manager).create({
            'name': 'Unrelated measurement', 'contract_id': cls.other_contract.id})

    def test_project_counts_and_actions_retain_exact_source_scope(self):
        project = self.project.with_user(self.manager)
        self.assertEqual(project.jakh_process_contract_count, 1)
        self.assertEqual(project.jakh_process_certificate_count, 1)
        action = project.action_jakh_process_certificates()
        self.assertEqual(project.env[action['res_model']].search(action['domain']), self.certificate)
        self.assertIn(('company_id', '=', project.company_id.id), action['domain'])
        self.assertEqual(self.contract.action_open_certificates()['domain'], [
            ('contract_id', '=', self.contract.id), ('company_id', '=', project.company_id.id)])
        self.assertEqual(self.contract.state, 'draft')
        self.assertEqual(self.certificate.state, 'draft')

    def test_technical_role_keeps_quantity_navigation_without_financial_access(self):
        project = self.project.with_user(self.technical)
        self.assertEqual(project.jakh_process_contract_count, 1)
        self.assertEqual(project.jakh_process_certificate_count, 1)
        contract = self.contract.with_user(self.technical)
        self.assertEqual(contract.jakh_process_certificate_count, 1)
        action = contract.action_open_certificates()
        self.assertEqual(project.env[action['res_model']].search(action['domain']).ids, self.certificate.ids)
        action = project.action_jakh_process_certificates()
        self.assertEqual(project.env[action['res_model']].search(action['domain']).ids, self.certificate.ids)
        fields = project.fields_get()
        self.assertNotIn('jakh_process_final_count', fields)
        self.assertNotIn('jakh_process_material_count', fields)
        for source, method in [
            (project, 'action_jakh_process_final_accounts'),
            (project, 'action_jakh_process_services'),
            (self.contract.with_user(self.technical), 'action_open_cash_documents'),
            (self.certificate.with_user(self.technical), 'action_jakh_process_invoice'),
        ]:
            with self.subTest(method=method), self.assertRaises(AccessError), self.cr.savepoint():
                getattr(source, method)()

    def test_rpc_navigation_cannot_bypass_forbidden_source_company(self):
        company = self.env['res.company'].create({'name': 'Other synthetic navigation customer entity'})
        other_manager = new_test_user(self.env, login='jakh.navigation.other.manager',
            groups='jakh_core.group_manager', company_id=company.id, company_ids=[(6, 0, company.ids)])
        foreign_env = self.env['project.project'].with_user(other_manager).with_company(company)
        foreign = foreign_env.create({'name': 'Foreign project', 'company_id': company.id, 'user_id': other_manager.id})
        self.env['jakh.project.contract'].with_user(other_manager).with_company(company).create({
            'name': 'Foreign contract', 'project_id': foreign.id, 'partner_id': self.customer.id})
        restricted = foreign.with_user(self.manager).with_context(allowed_company_ids=self.env.company.ids)
        with self.assertRaises(AccessError), self.cr.savepoint():
            restricted.action_jakh_process_contracts()
        self.assertEqual(self.project.jakh_process_contract_count, 1)
