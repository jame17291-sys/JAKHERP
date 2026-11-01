"""Salvage credit on material returns (1 November 2026, plan M4; owner decision 9). Fresh synthetic database only.

A reusable bought for one project is issued to it and charged in full. Where the company's policy allows it (a Finance
setting), what comes back may be credited at its assessed value: the return says what share of the issue cost it is
still worth and why, the project manager approves the return, and Finance (not whoever assessed or approved it)
approves that value. Until then nothing is taken back into the store and nothing is credited; after it, the native
return is valued at the assessed share, so its journal, the store's stock value and the project's ledger credit all
carry it. A return at issue cost is unchanged, Finance may reject the assessed value, and people without financial
data never see the amounts."""
from odoo import Command
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user


@tagged('post_install', '-at_install', 'jakh')
class TestSalvageReturns(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        context = {'no_reset_password': True, 'mail_create_nolog': True, 'tracking_disable': True}
        companies = {'company_id': cls.company.id, 'company_ids': [Command.set(cls.company.ids)]}
        user = lambda login, groups: new_test_user(cls.env, login='qa.salvage.' + login, groups=groups, context=context, **companies)
        cls.administrator = user('administrator', 'base.group_system')
        cls.director = user('director', 'jakh_core.group_manager')
        cls.pm = user('pm', 'jakh_core.group_project_manager')
        cls.finance = user('finance', 'jakh_core.group_finance')
        cls.controller = user('controller', 'jakh_core.group_finance')
        cls.storekeeper = user('storekeeper', 'jakh_core.group_storekeeper')

        def account(code, kind):
            return cls.env['account.account'].create({'name': 'QA salvage ' + kind, 'code': code, 'account_type': kind,
                                                      'company_ids': [Command.set(cls.company.ids)]})
        cls.inventory = account('QSV901', 'asset_current')
        cls.expense = account('QSV902', 'expense_direct_cost')
        cls.income = account('QSV903', 'income')
        stock_journal = cls.env['account.journal'].create({'name': 'QA salvage stock', 'code': 'QSVS', 'type': 'general',
                                                           'company_id': cls.company.id})
        sales = cls.env['account.journal'].create({'name': 'QA salvage sales', 'code': 'QSVI', 'type': 'sale', 'company_id': cls.company.id})
        cls.company.write({'account_stock_journal_id': stock_journal.id, 'account_stock_valuation_id': cls.inventory.id})
        # Hoarding panels bought for the project, valued at average cost in perpetual valuation.
        category = cls.env['product.category'].create({
            'name': 'QA salvage reusables', 'property_valuation': 'real_time', 'property_cost_method': 'average',
            'property_stock_valuation_account_id': cls.inventory.id, 'property_account_expense_categ_id': cls.expense.id})
        cls.panel = cls.env['product.product'].create({'name': 'QA hoarding panel', 'type': 'consu', 'is_storable': True,
                                                       'categ_id': category.id, 'standard_price': 100})
        cls.client = cls.env['res.partner'].create({'name': 'QA salvage client'})
        cls.project = cls.env['project.project'].with_user(cls.director).create({
            'name': 'QA salvage site', 'company_id': cls.company.id, 'user_id': cls.pm.id, 'privacy_visibility': 'employees'})
        cls.wbs = cls.env['jakh.wbs'].with_user(cls.director).create({'name': 'QA hoarding', 'code': 'QA-SAL-1',
                                                                     'project_id': cls.project.id, 'budget_amount': 5000})
        cls.wbs.action_release()
        cls.contract = cls.env['jakh.project.contract'].with_user(cls.director).create({
            'name': 'QA salvage contract', 'project_id': cls.project.id, 'partner_id': cls.client.id, 'journal_id': sales.id,
            'income_account_id': cls.income.id,
            'line_ids': [Command.create({'code': 'QA-SAL-BOQ', 'name': 'Site hoarding', 'wbs_id': cls.wbs.id, 'quantity': 1,
                                         'unit_price': 5000, 'uom_id': cls.panel.uom_id.id})]})
        cls.building = cls.env['jakh.project.location'].with_user(cls.director).create({
            'name': 'QA salvage plot', 'code': 'QSP', 'project_id': cls.project.id, 'kind': 'building'})
        cls.contract.line_ids.write({'location_id': cls.building.id})
        cls.contract.action_activate()
        cls.warehouse = cls.env['stock.warehouse'].search([('company_id', '=', cls.company.id)], limit=1)
        cls.warehouse.int_type_id.write({'active': True})
        cls.store = cls.warehouse.lot_stock_id
        cls.consumption = cls.env['stock.location'].create({'name': 'QA salvage consumption', 'usage': 'inventory',
                                                            'company_id': cls.company.id, 'valuation_account_id': cls.expense.id})
        # Ten panels received into the store at 100 each (no purchase order: valued at the product's cost).
        receipt = cls.env['stock.move'].create({
            'product_id': cls.panel.id, 'product_uom_qty': 10, 'uom_id': cls.panel.uom_id.id, 'company_id': cls.company.id,
            'location_id': cls.env.ref('stock.stock_location_suppliers').id, 'location_dest_id': cls.store.id})
        receipt._action_confirm()
        receipt.write({'quantity': 10, 'picked': True})
        receipt._action_done()
        # Issued in full to the project, which is charged their whole cost.
        demand = cls.env['jakh.material.request'].with_user(cls.director).create({
            'name': 'QA hoarding panels', 'project_id': cls.project.id, 'wbs_id': cls.wbs.id, 'contract_line_id': cls.contract.line_ids.id,
            'location_id': cls.building.id, 'product_id': cls.panel.id, 'quantity': 10, 'source_location_id': cls.store.id,
            'consumption_location_id': cls.consumption.id, 'reason': 'QA site hoarding'})
        demand.action_submit()
        demand.action_approve()
        picking = cls.env['stock.picking'].with_user(cls.director).browse(demand.action_prepare_issue()['res_id'])
        picking.move_ids.write({'quantity': 10, 'picked': True})
        picking.move_ids._action_done()
        cls.issue = picking.move_ids
        cls.Entry = cls.env['jakh.project.control.entry']

    def fact(self, moves):
        return self.Entry.search([('source_model', '=', 'stock.move'), ('source_id', 'in', moves.ids)])

    def returned(self, quantity, user=None, **values):
        """A return of ``quantity`` panels with its evidence, in draft."""
        user = user or self.pm
        document = self.env['jakh.material.return'].with_user(user).create({
            'name': 'QA panels back', 'issue_move_id': self.issue.id, 'quantity': quantity,
            'reason': 'QA hoarding taken down', **values})
        evidence = self.env['ir.attachment'].with_user(user).create({'name': 'QA condition.txt', 'raw': b'QA condition report',
                                                                     'res_model': document._name, 'res_id': document.id})
        document.write({'evidence_attachment_ids': [Command.set(evidence.ids)]})
        return document

    def take_back(self, document):
        """Stores prepare the return transfer and validate it; return its moves."""
        picking = self.env['stock.picking'].with_user(self.director).browse(document.with_user(self.director).action_prepare_picking()['res_id'])
        picking.move_ids.write({'quantity': document.quantity, 'picked': True})
        picking.move_ids._action_done()
        return picking.move_ids

    def test_an_assessed_return_is_credited_only_once_finance_approves_it(self):
        issued = self.fact(self.issue)
        self.assertEqual((issued.amount, issued.cost_source), (1000, 'stock_issue'))
        # The salvage credit is the company's policy only where Finance says so (decision 9); its setting is Finance's.
        self.assertNotIn('jakh_salvage_credit', self.env['res.company'].with_user(self.pm).fields_get())
        self.assertIn('jakh_salvage_credit', self.env['res.company'].with_user(self.finance).fields_get())
        with self.assertRaisesRegex(ValidationError, 'not the policy'), self.cr.savepoint():
            self.returned(4, valuation='assessed', recoverable_percent=40)
        self.company.jakh_salvage_credit = True
        for share in (0, 120):
            with self.assertRaisesRegex(ValidationError, 'more than 0 and at most 100'), self.cr.savepoint():
                self.returned(4, valuation='assessed', recoverable_percent=share)
        document = self.returned(4, valuation='assessed', recoverable_percent=40)
        self.assertEqual(document.salvage_status, 'to_approve')
        # The assessment says why.
        with self.assertRaisesRegex(UserError, 'condition the items are in'), self.cr.savepoint():
            document.action_submit()
        document.write({'assessment_note': 'QA panels dented, about 40% of their value left'})
        document.action_submit()
        self.assertEqual(document.assessed_by, self.pm)
        with self.assertRaises(UserError), self.cr.savepoint():
            document.write({'recoverable_percent': 90})
        document.with_user(self.director).action_approve()
        self.assertEqual(document.state, 'approved')
        # Nothing comes back, and nothing is credited, before Finance approves the value.
        with self.assertRaisesRegex(UserError, 'Finance approves the salvage credit'), self.cr.savepoint():
            document.with_user(self.director).action_prepare_picking()
        self.assertFalse(document.picking_ids)
        self.assertEqual(self.Entry.search_count([('project_id', '=', self.project.id), ('entry_type', '=', 'actual_cost')]), 1)
        # Finance approves; not whoever assessed or approved the return (a Director is Finance too).
        with self.assertRaises(AccessError), self.cr.savepoint():
            document.with_user(self.pm).action_approve_salvage()
        with self.assertRaisesRegex(AccessError, 'another member of Finance'), self.cr.savepoint():
            document.with_user(self.director).action_approve_salvage()
        # People with financial data see the issue cost and the credit; stores see the share only.
        self.assertEqual((document.with_user(self.finance).issue_value, document.with_user(self.finance).credit_value), (400, 160))
        self.assertNotIn('credit_value', self.env['jakh.material.return'].with_user(self.storekeeper).fields_get())
        self.assertEqual(document.with_user(self.storekeeper).recoverable_percent, 40)
        document.with_user(self.finance).action_approve_salvage()
        self.assertEqual((document.salvage_status, document.salvage_approved_by), ('approved', self.finance))
        with self.assertRaisesRegex(UserError, 'once'), self.cr.savepoint():
            document.with_user(self.controller).action_approve_salvage()
        moves = self.take_back(document)
        # The four panels come back at 40% of their issue cost: 160, in the stock journal, the store and the ledger.
        self.assertEqual(moves.value, 160)
        self.assertIn('Assessed value: 40% of the issue value', moves.value_justification)
        credit = moves.account_move_id.line_ids.filtered(lambda line: line.account_id == self.expense)
        self.assertEqual(credit.balance, -160)
        self.assertEqual(self.panel.with_company(self.company).standard_price, 40, 'The store holds the panels at their assessed value')
        fact = self.fact(moves)
        self.assertEqual((fact.amount, fact.quantity, fact.cost_type, fact.cost_source, fact.wbs_id),
                         (-160, -4, issued.cost_type, issued.cost_source, self.wbs))
        self.assertEqual(fact.account_move_line_id, credit)
        self.assertEqual(document.state, 'done')
        self.assertTrue(self.env['jakh.audit.event'].search_count([('resource_model', '=', document._name), ('resource_id', '=', document.id),
                                                                   ('operation', '=', 'material_return.salvage_approved')]))
        notes = ' '.join(document.message_ids.mapped('body'))
        self.assertIn('40%', notes)
        self.assertNotIn('160', notes, 'Stores read the return: its history carries the share, not the amount')

    def test_finance_may_reject_the_value_and_a_return_at_issue_cost_is_unchanged(self):
        self.company.jakh_salvage_credit = True
        document = self.returned(2, valuation='assessed', recoverable_percent=70, assessment_note='QA nearly new')
        document.action_submit()
        document.with_user(self.director).action_approve()
        document.with_user(self.finance).action_reject_salvage()
        self.assertEqual(document.state, 'rejected')
        with self.assertRaises(UserError), self.cr.savepoint():
            document.with_user(self.director).action_prepare_picking()
        self.assertFalse(self.fact(document.picking_ids.move_ids))
        # At issue cost (the default), as before: the project gets back what the issue cost it, with no Finance step.
        plain = self.returned(2)
        self.assertEqual((plain.valuation, plain.salvage_status), ('issue_cost', 'none'))
        plain.action_submit()
        plain.with_user(self.director).action_approve()
        with self.assertRaises(UserError), self.cr.savepoint():
            plain.with_user(self.finance).action_approve_salvage()
        moves = self.take_back(plain)
        self.assertEqual(moves.value, 200)
        self.assertEqual(self.fact(moves).amount, -200)
        # Turning the policy off keeps returns at issue cost only.
        self.company.jakh_salvage_credit = False
        with self.assertRaisesRegex(ValidationError, 'not the policy'), self.cr.savepoint():
            self.returned(1, valuation='assessed', recoverable_percent=50)

    def test_salvage_credits_reach_finance(self):
        def person(code, login):
            preset = self.env['jakh.access.preset'].search([('code', '=', code)], limit=1)
            wizard = self.env['jakh.access.setup'].with_user(self.administrator).create({
                'preset_id': preset.id, 'company_ids': [Command.set(self.company.ids)], 'company_id': self.company.id, 'name': login,
                'login': login, 'project_scope': 'company', 'designation': code, 'lang': 'en_US', 'reason': 'Synthetic salvage acceptance'})
            wizard.action_preview()
            wizard.action_apply()
            return wizard.target_user_id or self.env['res.users'].search([('login', '=', login)], limit=1)

        def visible(user):
            menus = self.env['ir.ui.menu'].with_user(user).load_menus(False)
            return {menu['xmlid'] for key, menu in menus.items() if isinstance(key, int)}

        for code, expected in (('project_accountant', True), ('director', True), ('storekeeper', False), ('project_manager', False)):
            with self.subTest(designation=code):
                self.assertEqual('jakh_operations.menu_salvage_credits' in visible(person(code, 'qa.salvage.menu.' + code)), expected)
