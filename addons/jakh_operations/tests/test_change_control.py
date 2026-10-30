"""Change control (30 October 2026): change events, variation cost and budget, claim time bars."""
from datetime import timedelta

from odoo import Command, fields
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user


@tagged('post_install', '-at_install', 'jakh')
class TestChangeControl(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        company = cls.env.company
        cls.manager = new_test_user(cls.env, login='jakh.change.manager', groups='jakh_core.group_manager', context={'no_reset_password': True})
        Account = cls.env['account.account']
        income = Account.create({'code': 'JCC9002', 'name': 'Change control revenue', 'account_type': 'income', 'company_ids': [Command.set(company.ids)]})
        receivable = Account.create({'code': 'JCC9001', 'name': 'Change control receivables', 'account_type': 'asset_receivable',
                                     'reconcile': True, 'company_ids': [Command.set(company.ids)]})
        journal = cls.env['account.journal'].create({'name': 'Change control sales', 'code': 'JCC', 'type': 'sale',
                                                     'company_id': company.id, 'default_account_id': income.id})
        customer = cls.env['res.partner'].create({'name': 'Change control client', 'property_account_receivable_id': receivable.id})
        cls.project = cls.env['project.project'].with_user(cls.manager).create({'name': 'Change control project', 'company_id': company.id})
        cls.wbs = cls.env['jakh.wbs'].with_user(cls.manager).create({'name': 'Basement', 'code': 'CHG-01', 'project_id': cls.project.id, 'budget_amount': 1000})
        cls.wbs.action_release()
        cls.contract = cls.env['jakh.project.contract'].with_user(cls.manager).create({
            'name': 'Change control contract', 'project_id': cls.project.id, 'partner_id': customer.id, 'journal_id': journal.id,
            'income_account_id': income.id, 'line_ids': [Command.create({
                'code': 'CHG-BOQ', 'name': 'Basement works', 'wbs_id': cls.wbs.id, 'quantity': 10, 'unit_price': 150,
                'uom_id': cls.env.ref('uom.product_uom_unit').id})]})
        cls.contract.action_activate()

    def event(self):
        return self.env['jakh.change.event'].with_user(self.manager).create({
            'title': 'Extra waterproofing', 'project_id': self.project.id, 'contract_id': self.contract.id, 'origin': 'site_instruction',
            'reference': 'SI-017', 'basis': '13.3.1', 'scope': 'out', 'description': 'Engineer instructed a second membrane.',
            'time_requested_days': 6, 'completion_date': fields.Date.today()})

    def variation(self, event, variation_type='owner', price=200, cost=120):
        return self.env['jakh.project.variation'].with_user(self.manager).create({
            'name': 'Second membrane', 'variation_type': variation_type, 'project_id': self.project.id, 'wbs_id': self.wbs.id,
            'contract_id': self.contract.id if variation_type == 'owner' else False, 'change_event_id': event.id,
            'description': 'Second waterproofing membrane', 'quantity': 1, 'uom_id': self.env.ref('uom.product_uom_unit').id,
            'unit_price': price, 'estimated_cost': cost if variation_type == 'owner' else 0, 'adjust_budget': variation_type == 'owner'})

    def test_event_numbers_totals_and_margin(self):
        event = self.event()
        self.assertTrue(event.name.startswith('CE-'))
        self.variation(event)
        self.variation(event, 'subcontract', price=90)
        self.assertEqual((event.client_value, event.cost_estimate, event.margin), (200, 210, -10))
        self.assertEqual(event.variation_count, 2)
        event.write({'time_granted_days': 4})
        self.assertEqual(event.revised_completion_date, fields.Date.today() + timedelta(days=4))
        event.action_submit_to_client()
        event.action_client_approved()
        self.assertEqual(event.state, 'approved')

    def test_approving_an_owner_variation_moves_the_budget(self):
        variation = self.variation(self.event())
        variation.action_submit()
        self.assertEqual(self.wbs.control_pending_changes, 120, 'Its estimated cost is pending')
        variation.action_price()
        variation.action_approve()
        self.assertEqual(variation.state, 'approved')
        self.assertEqual(self.wbs.control_budget, 1120, 'Approved change cost is in the revised budget')
        self.assertEqual(self.wbs.control_pending_changes, 0)
        fact = self.env['jakh.project.control.entry'].sudo().search([('source_key', '=', 'jakh.project.variation:%s:approved_budget' % variation.id)])
        self.assertEqual((fact.entry_type, fact.amount, fact.cost_type), ('budget_revision', 120, 'other'))

    def test_claim_time_bars(self):
        aware = fields.Date.today() - timedelta(days=25)
        claim = self.env['jakh.claim'].with_user(self.manager).create({
            'title': 'Late access to site', 'project_id': self.project.id, 'awareness_date': aware, 'user_id': self.manager.id})
        self.assertTrue(claim.name.startswith('CLM-'))
        self.assertEqual((claim.notice_due, claim.detailed_due), (aware + timedelta(days=28), aware + timedelta(days=84)))
        self.assertEqual(claim.deadline_status, 'soon')
        self.env['jakh.claim']._cron_time_bars()
        self.assertTrue(claim.activity_ids.filtered(lambda a: a.user_id == self.manager), 'The responsible person is reminded')
        claim.write({'notice_date': fields.Date.today()})
        self.assertEqual((claim.state, claim.deadline_status), ('notified', 'ok'))
        late = self.env['jakh.claim'].with_user(self.manager).create({
            'title': 'Unforeseen rock', 'project_id': self.project.id, 'awareness_date': fields.Date.today() - timedelta(days=40)})
        self.assertEqual(late.deadline_status, 'late')

    def test_project_pickers_offer_company_projects(self):
        """A record whose company follows its project must not filter the project list by its own (still empty) company."""
        circular = []
        for name, model in self.env.items():
            project, company = model._fields.get('project_id'), model._fields.get('company_id')
            if name.startswith('jakh.') and project and company and project.type == 'many2one' and project.comodel_name == 'project.project' \
                    and (company.related or '').startswith('project_id') and project.check_company:
                circular.append(name)
        self.assertEqual(circular, [])
