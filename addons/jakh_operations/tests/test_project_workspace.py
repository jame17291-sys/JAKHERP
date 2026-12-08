from datetime import timedelta
from odoo import Command, fields
from odoo.exceptions import AccessError, ValidationError
from odoo.tests import tagged, TransactionCase, new_test_user
from odoo.tools.safe_eval import safe_eval


@tagged('post_install', '-at_install', 'jakh')
class TestProjectWorkspace(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        company = cls.env.company
        values = {'company_id': company.id, 'company_ids': [Command.set(company.ids)],
                  'context': {'no_reset_password': True, 'tracking_disable': True}}
        cls.manager = new_test_user(cls.env, login='workspace.manager', groups='jakh_core.group_manager', **values)
        cls.technical = new_test_user(cls.env, login='workspace.technical', groups='jakh_core.group_technical', **values)
        cls.project = cls.env['project.project'].with_user(cls.manager).create({
            'name': 'Workspace evidence project', 'company_id': company.id, 'privacy_visibility': 'employees'})
        cls.wbs = cls.env['jakh.wbs'].with_user(cls.manager).create({
            'project_id': cls.project.id, 'name': 'Foundation', 'code': 'WORK-01', 'budget_amount': 1000})
        cls.wbs.action_release()

    def test_budget_fallback_is_explicit_and_no_wip_is_not_zero(self):
        brief = self.project.with_user(self.manager).get_jakh_project_workspace()
        self.assertEqual(brief['fallback_count'], 1)
        self.assertIsNone(brief['forecasts'][0]['date'])
        self.assertFalse(brief['wip']['available'])
        self.assertIsNone(brief['wip']['earned'])
        self.assertEqual(brief['cards'][1]['value'], 1000)
        self.assertTrue(all(item['action']['domain'][0] == ('company_id', '=', self.env.company.id)
                            for item in brief['sources']))

    def test_empty_project_does_not_look_like_zero_cost_or_margin(self):
        empty = self.env['project.project'].with_user(self.manager).create({
            'name': 'No budget yet', 'company_id': self.env.company.id})
        brief = empty.get_jakh_project_workspace()
        self.assertFalse(brief['has_basis'])
        self.assertTrue(all(card['value'] is None for card in brief['cards']))

    def test_approved_forecast_basis_and_staleness_use_the_same_control_facts(self):
        day = fields.Date.context_today(self.project) - timedelta(days=45)
        self.env['jakh.project.control.entry'].with_user(self.manager)._record(
            name='Approved forecast source', company=self.env.company, project=self.project, wbs=self.wbs,
            entry_type='forecast_final_cost', amount=1250, source_model=self.wbs._name,
            source_id=self.wbs.id, source_key='workspace-forecast', entry_date=day)
        brief = self.project.with_user(self.manager).get_jakh_project_workspace()
        self.assertEqual(brief['fallback_count'], 0)
        self.assertEqual(brief['stale_count'], 1)
        self.assertIsNone(brief['margin_movement'])  # No approved contract revenue basis in this fixture.
        self.assertFalse(brief['has_contract_basis'])
        self.assertEqual(brief['cards'][1]['value'], 1250)

    def test_technical_user_cannot_read_financial_workspace(self):
        with self.assertRaises(AccessError):
            self.project.with_user(self.technical).get_jakh_project_workspace()

    def test_cross_company_selection_refused(self):
        other = self.env['res.company'].create({'name': 'Workspace other company'})
        project = self.env['project.project'].create({'name': 'Other company work', 'company_id': other.id})
        with self.assertRaises(AccessError):
            project.with_user(self.manager).get_jakh_project_workspace()

    def _form_spec(self, model, view_id):
        """The fields the web client asks the server for when it opens this form for this user."""
        fields_ = model.get_views([(view_id, 'form')])['models'][model._name]['fields']
        return {name: ({'fields': {'display_name': {}}} if description['type'] == 'many2one' else
                       {'fields': {}} if description['type'] in ('one2many', 'many2many') else {})
                for name, description in fields_.items()}

    def test_project_manager_without_sales_rights_opens_new_project_and_template(self):
        """R44 fix: View as Project Manager, Project register > Configuration > Projects (and Project Templates) > New
        stopped with "You do not have enough rights to access the field reinvoiced_sale_order_id". The form opens; the
        field stays out of reach; a salesperson's form still fills it from the sales order item."""
        company = self.env.company
        values = {'company_id': company.id, 'company_ids': [Command.set(company.ids)],
                  'context': {'no_reset_password': True, 'tracking_disable': True}}
        pm = new_test_user(self.env, login='workspace.pm', groups='jakh_core.group_project_manager', **values)
        self.assertFalse(pm.has_group('sales_team.group_sale_salesman'))
        Project = self.env['project.project'].with_user(pm)
        reinvoiced = Project._fields['reinvoiced_sale_order_id']
        self.assertFalse(Project.has_field_access(reinvoiced, 'read'))
        for xmlid in ('project.open_view_project_all_config_group_stage', 'project.open_view_project_template'):
            with self.subTest(action=xmlid):
                action = self.env.ref(xmlid)
                model = Project.with_context(**safe_eval(action.context or '{}', {'uid': pm.id}))
                spec = self._form_spec(model, dict((kind, view) for view, kind in action.views).get('form') or False)
                self.assertIn('sale_line_id', spec)
                self.assertNotIn('reinvoiced_sale_order_id', spec)
                result = model.onchange({}, [], spec)
                self.assertNotIn('reinvoiced_sale_order_id', result['value'])
        with self.assertRaises(AccessError):
            self.project.with_user(pm).read(['reinvoiced_sale_order_id'])

        seller = new_test_user(self.env, login='workspace.seller',
                               groups='jakh_core.group_project_manager,sales_team.group_sale_salesman', **values)
        partner = self.env['res.partner'].create({'name': 'Fictional client for an order item'})
        product = self.env['product.product'].create({'name': 'Fictional fit-out service', 'type': 'service', 'list_price': 100})
        order = self.env['sale.order'].create({'partner_id': partner.id, 'user_id': seller.id, 'company_id': company.id,
                                               'order_line': [Command.create({'product_id': product.id, 'product_uom_qty': 1})]})
        project = self.env['project.project'].with_user(seller).new({
            'name': 'Billable fit-out', 'partner_id': partner.id, 'allow_billable': True, 'sale_line_id': order.order_line.id})
        project._onchange_sale_line_id()
        self.assertEqual(project.reinvoiced_sale_order_id, order)

    def test_report_order_is_each_users_own_and_validated(self):
        Project = self.env['project.project'].with_user(self.manager)
        self.assertEqual(self.project.with_user(self.manager).get_jakh_project_workspace()['report_order'], [])
        self.assertTrue(Project.set_jakh_workspace_order(['wip', 'todo', 'status']))
        self.assertEqual(self.manager.jakh_workspace_order, ['wip', 'todo', 'status'])
        self.assertEqual(self.project.with_user(self.manager).get_jakh_project_workspace()['report_order'],
                         ['wip', 'todo', 'status'])
        # Another user's order is untouched, and the standard order is stored as empty.
        self.assertFalse(self.technical.jakh_workspace_order)
        self.assertTrue(Project.set_jakh_workspace_order([]))
        self.assertFalse(self.manager.jakh_workspace_order)
        for value in (['ghost'], ['wip', 'wip'], 'wip', [1], ['wip'] * 20):
            with self.subTest(value=value), self.assertRaises(ValidationError):
                Project.set_jakh_workspace_order(value)
