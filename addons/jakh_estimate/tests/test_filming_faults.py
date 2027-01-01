"""One result for a tender (fault found while filming, 1 January 2027)."""
from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install', 'jakh')
class TestTenderResult(TransactionCase):
    def tender(self, **values):
        return self.env['crm.lead'].create({'name': 'Film tender', 'type': 'opportunity', 'jakh_is_tender': True,
                                            'jakh_tender_status': 'submitted', **values})

    def test_won_in_either_place_is_won_in_both(self):
        for button in ('action_jakh_tender_won', 'action_set_won_rainbowman'):
            with self.subTest(button=button):
                tender = self.tender()
                getattr(tender, button)()
                self.assertEqual((tender.jakh_tender_status, tender.won_status), ('won', 'won'))

    def test_lost_asks_for_the_reason_and_can_be_taken_back(self):
        tender = self.tender()
        action = tender.action_jakh_tender_lost()
        self.assertEqual(action['res_model'], 'crm.lead.lost')
        reason = self.env['crm.lost.reason'].create({'name': 'Price'})
        wizard = self.env['crm.lead.lost'].with_context(**action['context']).create({'lost_reason_id': reason.id})
        wizard.action_lost_reason_apply()
        self.assertEqual((tender.jakh_tender_status, tender.won_status, tender.lost_reason_id), ('lost', 'lost', reason))
        register = self.env.ref('jakh_estimate.action_tender_register')
        self.assertIn('active_test', register.context, 'A lost tender stays in the register')
        tender.action_restore()
        self.assertEqual((tender.jakh_tender_status, tender.active), ('submitted', True))

    def test_other_opportunities_keep_their_own_way(self):
        lead = self.env['crm.lead'].create({'name': 'Film lead', 'type': 'opportunity'})
        lead.action_set_won()
        self.assertEqual((lead.jakh_tender_status, lead.won_status), ('invitation', 'won'))

    def test_a_tender_without_an_estimate_is_known(self):
        self.assertFalse(self.tender().jakh_has_estimate)
