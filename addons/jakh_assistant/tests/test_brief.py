"""The morning brief (JA-22, JA-23, JA-24, JA-26, JA-27, JA-76, JA-77) on a fresh synthetic database."""
from datetime import timedelta

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged
from odoo.tests.common import new_test_user

from ..models import brief as brief_module
from .common import CONTEXT, AssistantCase


class BriefFixtures(AssistantCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        mine = {'company_id': cls.company.id, 'company_ids': [Command.set(cls.company.ids)]}
        cls.finance = new_test_user(cls.env, login='qa.assistant.finance', groups='jakh_core.group_finance',
                                    context=CONTEXT, **mine)
        cls.today = fields.Date.context_today(cls.env['jakh.assistant.brief'])
        cls.client = cls.env['res.partner'].create({'name': 'QA Brief client'})
        cls.bank = cls.env['res.partner'].create({'name': 'QA Brief bank', 'is_company': True})
        cls.lead = cls.env['crm.lead'].create({'name': 'QA Brief tender', 'type': 'opportunity',
                                               'partner_id': cls.client.id})

    def guarantee(self, days=10, amount=200000, name='QA-BB-1'):
        guarantee = self.env['jakh.bank.guarantee'].with_user(self.finance).create({
            'name': name, 'kind': 'bid', 'partner_id': self.client.id, 'bank_id': self.bank.id,
            'lead_id': self.lead.id, 'amount': amount, 'issue_date': self.today - timedelta(days=30),
            'expiry_date': self.today + timedelta(days=days)})
        guarantee.action_activate()
        return guarantee

    def build(self):
        return self.env['jakh.assistant.brief']._build_company(self.company, self.today)

    def brief(self, user):
        return self.env['jakh.assistant.brief'].with_user(user).with_company(self.company)


@tagged('post_install', '-at_install')
class BriefCase(BriefFixtures):

    def test_scoring_rules(self):
        self.assertEqual(brief_module.urgency(7), 1.0)
        self.assertEqual(brief_module.urgency(14), 0.7)
        self.assertEqual(brief_module.urgency(30), 0.4)
        self.assertEqual(brief_module.urgency(31), 0.2)
        self.assertAlmostEqual(brief_module.weight(1, 0), 0.8)
        self.assertEqual(brief_module.weight(10, 0), 0.3)
        self.assertEqual(brief_module.weight(0, 10), 1.5)
        self.assertEqual(brief_module.score(100000, 5, 1.0), 100000.0)

    def test_expiring_guarantee_reaches_only_users_whose_role_fits(self):
        guarantee = self.guarantee()
        self.build()
        mine = self.brief(self.finance).my_brief()['items']
        self.assertEqual(len(mine), 1)
        item = mine[0]
        self.assertEqual(item['watch'], 'guarantee_expiry')
        self.assertIn(guarantee.name, item['title'])
        self.assertEqual(item['amount'], 200000)
        self.assertEqual(len(item['actions']), 2)
        self.assertFalse(self.brief(self.plain).my_brief()['items'])
        stored = self.env['jakh.assistant.brief.item'].search([('user_id', '=', self.finance.id)])
        self.assertEqual(stored.score, 200000 * 0.7)          # 10 days left
        self.assertTrue(stored.dedupe_key.startswith('guarantee_expiry:jakh.bank.guarantee,%d:' % guarantee.id))

    def test_guarantee_far_from_expiry_is_not_in_the_brief(self):
        self.guarantee(days=60)
        self.build()
        self.assertFalse(self.brief(self.finance).my_brief()['items'])

    def test_repeat_only_when_amount_or_deadline_changes(self):
        guarantee = self.guarantee()
        self.build()
        self.build()
        Item = self.env['jakh.assistant.brief.item']
        self.assertEqual(Item.search_count([('user_id', '=', self.finance.id)]), 1)
        guarantee.with_user(self.finance).write({'expiry_date': self.today + timedelta(days=12)})
        self.build()
        items = Item.search([('user_id', '=', self.finance.id)])
        self.assertEqual(len(items), 2)
        self.assertEqual(sorted(items.mapped('status')), ['new', 'resolved'])

    def test_extended_guarantee_leaves_the_brief(self):
        guarantee = self.guarantee()
        self.build()
        guarantee.with_user(self.finance).write({'expiry_date': self.today + timedelta(days=200)})
        self.build()
        self.assertFalse(self.brief(self.finance).my_brief()['items'])

    def test_dismiss_undo_not_useful_and_weight(self):
        self.guarantee()
        self.build()
        item = self.brief(self.finance).my_brief()['items'][0]
        result = self.brief(self.finance).dismiss(item['id'])
        self.assertFalse(self.brief(self.finance).my_brief()['items'])
        self.brief(self.finance).undo(item['id'], result['undo'])
        self.assertEqual(len(self.brief(self.finance).my_brief()['items']), 1)
        self.brief(self.finance).dismiss(item['id'], not_useful=True)
        weights = self.env['jakh.assistant.brief']._weights(self.finance, self.company)
        self.assertAlmostEqual(weights['guarantee_expiry'], 0.8)
        self.assertEqual(self.env['jakh.assistant.brief']._weights(self.manager, self.company)['guarantee_expiry'], 1.0)
        with self.assertRaises(AccessError):
            self.brief(self.manager).dismiss(item['id'])

    def test_actions_are_checked_again(self):
        guarantee = self.guarantee()
        self.build()
        item = self.brief(self.finance).my_brief()['items'][0]
        opened = self.brief(self.finance).act(item['id'], 0)
        self.assertEqual(opened['action']['res_id'], guarantee.id)
        asked = self.brief(self.finance).act(item['id'], 1)
        self.assertIn(guarantee.name, asked['question'])
        with self.assertRaises(UserError):
            self.brief(self.finance).act(item['id'], 5)
        with self.assertRaises(AccessError):
            self.brief(self.plain).act(item['id'], 0)

    def test_bill_that_bills_more_than_received(self):
        product = self.env['product.product'].create({'name': 'QA Brief service', 'type': 'service',
                                                      'purchase_method': 'purchase'})
        order = self.env['purchase.order'].create({
            'partner_id': self.client.id, 'company_id': self.company.id,
            'order_line': [Command.create({'product_id': product.id, 'product_qty': 10, 'price_unit': 1000})]})
        order.button_confirm()
        line = order.order_line
        line.qty_received = 5
        bill = self.env['account.move'].create({
            'move_type': 'in_invoice', 'partner_id': self.client.id, 'invoice_date': self.today,
            'invoice_line_ids': [Command.create({'product_id': product.id, 'quantity': 8, 'price_unit': 1100,
                                                'purchase_line_id': line.id})]})
        found = self.env['jakh.assistant.brief']._watch_invoice_mismatch(self.company, self.today)
        mine = [entry for entry in found if entry['record'] == ('account.move', bill.id)]
        self.assertEqual(len(mine), 1)
        # 3 more than received at 1,100, plus 100 over the order price on 8.
        self.assertAlmostEqual(mine[0]['amount'], 3 * 1100 + 100 * 8)
        self.assertIn(('purchase.order', order.id), mine[0]['sources'])

    def test_notice_clause_needs_confirmation_and_edits_unconfirm_it(self):
        Account = self.env['account.account']
        income = Account.create({'code': 'QAB9002', 'name': 'QA Brief revenue', 'account_type': 'income',
                                 'company_ids': [Command.set(self.company.ids)]})
        journal = self.env['account.journal'].create({'name': 'QA Brief sales', 'code': 'QAB', 'type': 'sale',
                                                      'company_id': self.company.id, 'default_account_id': income.id})
        contract = self.env['jakh.project.contract'].with_user(self.manager).create({
            'name': 'QA Brief contract', 'project_id': self.project.id, 'partner_id': self.client.id,
            'journal_id': journal.id, 'income_account_id': income.id})
        Clause = self.env['jakh.assistant.notice.clause']
        clause = Clause.with_user(self.manager).create({'contract_id': contract.id, 'clause': '20.1',
                                                        'trigger': 'Any event giving rise to a claim',
                                                        'days_limit': 28})
        with self.assertRaises(ValidationError):
            clause.with_user(self.manager).action_confirm()
        clause.with_user(self.manager).write({'trigger_event': 'variation'})
        clause.with_user(self.manager).action_confirm()
        self.assertEqual(clause.confirmed_by, self.manager)
        clause.with_user(self.manager).write({'days_limit': 14})
        self.assertFalse(clause.confirmed_by)
        with self.assertRaises(AccessError):
            clause.with_user(self.finance).action_confirm()


@tagged('post_install', '-at_install')
class BriefSeededCases(BriefFixtures):
    """JA-28: 15 seeded risks. Every risk the watches should find is found, nothing else is, and every
    deadline is the one JAKH computes (expiry date, bill due date, event date + clause days)."""

    def test_fifteen_seeded_risks(self):
        expected = {}
        # Guarantees: found within 45 days of expiry while active.
        for number, days in enumerate((0, 3, 7, 14, 30, 45)):
            guarantee = self.guarantee(days=days, name='QA-SEED-G%d' % number)
            expected[('jakh.bank.guarantee', guarantee.id)] = self.today + timedelta(days=days)
        self.guarantee(days=46, name='QA-SEED-G-LATE')                 # too far off
        draft = self.env['jakh.bank.guarantee'].with_user(self.finance).create({
            'name': 'QA-SEED-G-DRAFT', 'kind': 'bid', 'partner_id': self.client.id, 'bank_id': self.bank.id,
            'lead_id': self.lead.id, 'amount': 1000, 'issue_date': self.today,
            'expiry_date': self.today + timedelta(days=5)})          # not active: not found
        self.assertEqual(draft.state, 'draft')
        # Supplier bills: over-billed and over-priced are found; matching and within 1% are not.
        product = self.env['product.product'].create({'name': 'QA Seed service', 'type': 'service',
                                                      'purchase_method': 'purchase'})

        def bill(received, quantity, price, due_days):
            order = self.env['purchase.order'].create({
                'partner_id': self.client.id, 'company_id': self.company.id,
                'order_line': [Command.create({'product_id': product.id, 'product_qty': 10, 'price_unit': 1000})]})
            order.button_confirm()
            order.order_line.qty_received = received
            return self.env['account.move'].create({
                'move_type': 'in_invoice', 'partner_id': self.client.id, 'invoice_date': self.today,
                'invoice_date_due': self.today + timedelta(days=due_days),
                'invoice_line_ids': [Command.create({'product_id': product.id, 'quantity': quantity, 'price_unit': price,
                                                    'purchase_line_id': order.order_line.id})]})
        for received, quantity, price, due in ((4, 6, 1000, 20), (10, 10, 1200, 10), (10, 10, 1005, 15), (10, 10, 1000, 5)):
            move = bill(received, quantity, price, due)
            if quantity > received or abs(price - 1000) / 1000 > 0.01:
                expected[('account.move', move.id)] = self.today + timedelta(days=due)
        # Notices: a confirmed clause finds the event, with the deadline from the clause's days; an
        # unconfirmed clause and a deadline already passed find nothing.
        Account = self.env['account.account']
        income = Account.create({'code': 'QAS9002', 'name': 'QA Seed revenue', 'account_type': 'income',
                                 'company_ids': [Command.set(self.company.ids)]})
        journal = self.env['account.journal'].create({'name': 'QA Seed sales', 'code': 'QAS', 'type': 'sale',
                                                      'company_id': self.company.id, 'default_account_id': income.id})
        contracts, variations = [], []
        for number, (age, confirmed) in enumerate(((5, True), (5, False), (40, True))):
            project = self.env['project.project'].create({'name': 'QA Seed project %d' % number,
                                                          'company_id': self.company.id})
            wbs = self.env['jakh.wbs'].with_user(self.manager).create({'name': 'QA Seed WBS %d' % number,
                                                                      'code': 'QAS-%d' % number,
                                                                      'project_id': project.id, 'budget_amount': 1000})
            contract = self.env['jakh.project.contract'].with_user(self.manager).create({
                'name': 'QA Seed contract %d' % number, 'project_id': project.id, 'partner_id': self.client.id,
                'journal_id': journal.id, 'income_account_id': income.id})
            variation = self.env['jakh.project.variation'].with_user(self.manager).create({
                'name': 'QA Seed VO %d' % number, 'project_id': project.id, 'wbs_id': wbs.id, 'contract_id': contract.id,
                'date': self.today - timedelta(days=age), 'description': 'Seeded variation %d' % number, 'quantity': 1,
                'unit_price': 25000, 'uom_id': self.env.ref('uom.product_uom_unit').id})
            clause = self.env['jakh.assistant.notice.clause'].with_user(self.manager).create({
                'contract_id': contract.id, 'clause': '20.1', 'trigger': 'A variation', 'trigger_event': 'variation',
                'days_limit': 28})
            if confirmed:
                clause.with_user(self.manager).action_confirm()
            if confirmed and age < 28:
                expected[('jakh.project.variation', variation.id)] = variation.date + timedelta(days=28)
            variations.append(variation)
        found = {}
        for entry in self.env['jakh.assistant.brief']._candidates(self.company, self.today):
            found[entry['record']] = entry['due']
        self.assertEqual(len(expected), 9)          # of 15 seeded situations
        missing = [key for key in expected if key not in found]
        self.assertFalse(missing, 'risks not found: %s' % missing)
        wrong = [key for key in expected if found.get(key) != expected[key]]
        self.assertFalse(wrong, 'wrong deadlines: %s' % wrong)
        extra = [key for key in found if key not in expected and (
            key[0] in ('jakh.bank.guarantee', 'account.move') or key in {('jakh.project.variation', v.id) for v in variations})]
        self.assertFalse(extra, 'found without a risk: %s' % extra)
