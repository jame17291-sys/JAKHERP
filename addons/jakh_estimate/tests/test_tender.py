"""Tender register (30 October 2026)."""
from datetime import timedelta

from odoo import fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user


@tagged('post_install', '-at_install', 'jakh')
class TestTenderRegister(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.estimator = new_test_user(cls.env, login='jakh.tender.estimator', groups='jakh_core.group_estimator', context={'no_reset_password': True})
        cls.client = cls.env['res.partner'].create({'name': 'Tender client'})

    def tender(self):
        return self.env['crm.lead'].with_user(self.estimator).create({
            'name': 'Villa compound tender', 'type': 'opportunity', 'partner_id': self.client.id, 'jakh_is_tender': True,
            'jakh_submission_deadline': fields.Datetime.now() + timedelta(days=10), 'jakh_bid_validity_days': 90})

    def test_bid_decision_needs_reasons_and_records_who_decided(self):
        lead = self.tender()
        self.assertEqual(lead.jakh_journey[1]['state'], 'current', 'The bid decision is the next step')
        with self.assertRaises(UserError):
            lead.action_jakh_bid()
        lead.jakh_bid_reason = 'Good fit, capacity available, known client.'
        lead.action_jakh_bid()
        self.assertEqual((lead.jakh_bid_decision, lead.jakh_tender_status, lead.jakh_bid_decided_by), ('bid', 'estimating', self.estimator))
        self.assertEqual(lead.jakh_journey[1]['state'], 'done')
        sales = new_test_user(self.env, login='jakh.tender.sales', groups='sales_team.group_sale_salesman', context={'no_reset_password': True})
        other = self.tender()
        other.sudo().write({'user_id': sales.id, 'jakh_bid_reason': 'Not our sector.'})
        other = other.with_user(sales)
        with self.assertRaises(AccessError):
            other.action_jakh_no_bid()

    def test_bid_bond_must_cover_the_bid_validity(self):
        lead = self.tender()
        lead.write({'jakh_bond_required': True, 'jakh_bond_amount': 50000, 'jakh_bond_issuer': 'Synthetic bank',
                    'jakh_bond_expiry': fields.Date.today() + timedelta(days=60)})
        self.assertEqual(lead.jakh_bond_status, 'short')
        with self.assertRaises(UserError):
            lead.action_jakh_tender_submitted()
        lead.jakh_bond_expiry = fields.Date.today() + timedelta(days=120)
        self.assertEqual(lead.jakh_bond_status, 'ok')
        lead.action_jakh_tender_submitted()
        self.assertEqual(lead.jakh_tender_status, 'submitted')

    def test_clarifications_are_open_until_answered(self):
        lead = self.tender()
        question = self.env['jakh.tender.clarification'].with_user(self.estimator).create({
            'lead_id': lead.id, 'question': 'Confirm the waterproofing specification for the basement.', 'spec_reference': 'Spec 07 13 00'})
        self.assertEqual((question.state, lead.jakh_open_clarifications), ('open', 1))
        question.write({'response': 'Use the membrane in addendum 2.', 'addendum': 'ADD-02'})
        self.assertEqual((question.state, lead.jakh_open_clarifications), ('answered', 0))
