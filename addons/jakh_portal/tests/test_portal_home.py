"""Portal home cards: Odoo 20 counters through _prepare_portal_counter_values; synthetic DB only."""
from odoo.tests import tagged

from odoo.addons.jakh_operations.tests.test_subcontract_workflow import TestSubcontractWorkflow
from odoo.addons.jakh_operations.tests.test_subcontract_cash_workflow import TestSubcontractCashWorkflow

from .common import PortalCase

COUNTERS = {'jakh_project_count': 'service_category', 'jakh_court_count': 'service_category',
            'jakh_subcontract_count': 'service_category', 'invoice_count': 'billing_category'}


@tagged('post_install', '-at_install', 'jakh')
class TestPortalHome(PortalCase):
    _order = TestSubcontractWorkflow.__dict__['_order']
    _agreement = TestSubcontractCashWorkflow.__dict__['_agreement']

    def counters(self, user):
        self.login(user)
        return self.make_jsonrpc_request('/my/counters', {'counters': COUNTERS})

    def test_cards_follow_live_memberships(self):
        self._agreement(self._order())
        expected = {
            self.client_user: (1, 0, 0), self.engineer_user: (1, 1, 0), self.mep_user: (1, 1, 0),
            self.revoked_user: (0, 0, 0), self.expired_user: (0, 0, 0), self.foreign_user: (0, 0, 0),
            self.sub_user: (0, 0, 1), self.other_user: (1, 0, 0),
        }
        for user, (projects, court, subcontracts) in expected.items():
            with self.subTest(user=user.login):
                counts = self.counters(user)
                self.assertEqual((counts['jakh_project_count'], counts['jakh_court_count'], counts['jakh_subcontract_count']),
                                 (projects, court, subcontracts))
                self.assertIn('invoice_count', counts, 'other counters still come from their own modules')

    def test_home_shows_the_cards(self):
        self.login(self.engineer_user)
        home = self.url_open('/my')
        self.assertEqual(home.status_code, 200)
        for placeholder in ('jakh_project_count', 'jakh_court_count'):
            self.assertIn(placeholder, home.text)
