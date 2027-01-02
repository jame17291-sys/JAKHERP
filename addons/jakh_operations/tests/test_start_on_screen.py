"""A cost forecast, a retention release and a final account are started from their own screens (1 January 2027).

Each takes its company from the WBS line or contract that is chosen first. That box must offer the records of the
person's company while the record is new, and never the records of a company the person has not opened.
"""
from odoo import Command
from odoo.exceptions import AccessError
from odoo.tests import Form, HttpCase, tagged
from odoo.tests.common import new_test_user
from odoo.tools.safe_eval import safe_eval
from odoo.addons.jakh_core.tests.screen import start_on_screen


@tagged('post_install', '-at_install', 'jakh')
class TestStartOnScreen(HttpCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.other = cls.env['res.company'].create({'name': 'QA other company', 'currency_id': cls.company.currency_id.id})
        cls.env.user.company_ids |= cls.other
        people = {'company_id': cls.company.id, 'company_ids': [Command.set(cls.company.ids)]}
        director = new_test_user(cls.env, login='qa.screen.director', groups='jakh_core.group_manager', **people)
        cls.project_manager = new_test_user(cls.env, login='qa.screen.manager', groups='jakh_core.group_project_manager', **people)
        cls.finance = new_test_user(cls.env, login='qa.screen.finance', groups='jakh_core.group_finance', **people)
        income = cls.env['account.account'].create({'code': 'QSC901', 'name': 'QA screen revenue', 'account_type': 'income',
                                                    'company_ids': [Command.set(cls.company.ids)]})
        cls.journal = cls.env['account.journal'].create({'name': 'QA screen sales', 'code': 'QSC', 'type': 'sale',
                                                         'company_id': cls.company.id, 'default_account_id': income.id})
        cls.project = cls.env['project.project'].create({'name': 'QA screen project', 'company_id': cls.company.id,
                                                         'user_id': cls.project_manager.id})
        cls.project.message_subscribe(partner_ids=(cls.finance | director).partner_id.ids)
        cls.wbs = cls.env['jakh.wbs'].with_user(director).create({
            'name': 'QA screen foundations', 'code': 'QA-SCR-01', 'project_id': cls.project.id, 'budget_amount': 1000})
        cls.wbs.action_release()
        cls.contract = cls.env['jakh.project.contract'].with_user(director).create({
            'name': 'QA screen contract', 'project_id': cls.project.id, 'journal_id': cls.journal.id, 'income_account_id': income.id,
            'partner_id': cls.env['res.partner'].create({'name': 'QA screen client'}).id,
            'line_ids': [Command.create({'code': 'QA-SCR', 'name': 'QA screen work', 'wbs_id': cls.wbs.id, 'quantity': 10,
                                         'unit_price': 100, 'uom_id': cls.env.ref('uom.product_uom_unit').id})]})
        cls.contract.action_activate()
        cls.foreign_project = cls.env['project.project'].with_company(cls.other).create({
            'name': 'QA screen project elsewhere', 'company_id': cls.other.id})
        cls.foreign_wbs = cls.env['jakh.wbs'].with_company(cls.other).create({
            'name': 'QA screen foundations elsewhere', 'code': 'QA-SCR-02', 'project_id': cls.foreign_project.id})

    def _offered(self, user, model, field):
        """What the box offers on a new record, read as the page reads it."""
        model = self.env[model].with_user(user)
        domain = safe_eval(model.fields_get([field], ['domain'])[field]['domain'], {'allowed_company_ids': user.company_ids.ids})
        comodel = model.env[model._fields[field].comodel_name].with_context(allowed_company_ids=user.company_ids.ids)
        return comodel.browse([choice['id'] for choice in comodel.web_name_search('QA screen', {'display_name': {}}, domain=domain)])

    def test_boxes_offer_the_persons_own_company_only(self):
        self.assertEqual(self._offered(self.project_manager, 'jakh.project.forecast', 'wbs_id'), self.wbs)
        for model in ('jakh.contract.cash.document', 'jakh.project.final.account'):
            self.assertEqual(self._offered(self.finance, model, 'contract_id'), self.contract)
        with self.assertRaises(AccessError):
            self.env['jakh.project.forecast'].with_user(self.finance).create({
                'wbs_id': self.foreign_wbs.id, 'forecast_final_cost': 1, 'basis': 'Not allowed'})

    def test_forms_save_and_take_the_company_from_the_choice(self):
        with Form(self.env['jakh.project.forecast'].with_user(self.project_manager)) as form:
            form.wbs_id = self.wbs
            form.basis = 'Costs so far and the work still to order'
        self.assertEqual((form.record.company_id, form.record.state), (self.company, 'draft'))
        with Form(self.env['jakh.contract.cash.document'].with_user(self.finance)) as form:
            form.name, form.contract_id, form.kind = 'QA retention release', self.contract, 'retention'
            form.amount, form.reason = 50, 'Work accepted'
        self.assertEqual((form.record.company_id, form.record.state), (self.company, 'draft'))

    def test_project_manager_starts_a_forecast_in_the_browser(self):
        forecast = start_on_screen(self, self.project_manager, 'jakh_operations.action_forecasts', [('wbs_id', self.wbs.name)],
                                   basis='Costs so far and the work still to order')
        self.assertEqual((forecast.wbs_id, forecast.company_id, forecast.state), (self.wbs, self.company, 'draft'))

    def test_finance_starts_a_retention_release_in_the_browser(self):
        release = start_on_screen(self, self.finance, 'jakh_operations.action_contract_cash_documents',
                                  [('contract_id', self.contract.name)], name='QA retention release', kind='retention', amount=50,
                                  reason='Work accepted')
        self.assertEqual((release.contract_id, release.company_id, release.state), (self.contract, self.company, 'draft'))
