"""Public dashboard links are for dashboard administrators only (31 October 2026)."""
from odoo.exceptions import AccessError
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user


@tagged('post_install', '-at_install', 'jakh')
class TestDashboardSharing(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        context = {'no_reset_password': True}
        cls.staff = new_test_user(cls.env, login='jakh.share.staff', groups='base.group_user', context=context)
        cls.admin = new_test_user(cls.env, login='jakh.share.admin', groups='base.group_user,spreadsheet_dashboard.group_dashboard_manager',
                                  context=context)
        group = cls.env['spreadsheet.dashboard.group'].create({'name': 'Sharing test'})
        cls.dashboard = cls.env['spreadsheet.dashboard'].create({'name': 'Project costs', 'dashboard_group_id': group.id,
                                                                 'group_ids': [(6, 0, cls.env.ref('base.group_user').ids)]})

    def test_staff_cannot_publish_a_dashboard_but_administrators_can(self):
        Share = self.env['spreadsheet.dashboard.share']
        with self.assertRaises(AccessError):
            Share.with_user(self.staff).action_get_share_url({'dashboard_id': self.dashboard.id, 'spreadsheet_data': '{}'})
        with self.assertRaises(AccessError):
            Share.with_user(self.staff).create({'dashboard_id': self.dashboard.id, 'spreadsheet_data': '{}'})
        url = Share.with_user(self.admin).action_get_share_url({'dashboard_id': self.dashboard.id, 'spreadsheet_data': '{}'})
        self.assertIn('/dashboard/share/', url)

    def test_links_published_by_other_users_are_closed(self):
        Share = self.env['spreadsheet.dashboard.share'].sudo()
        staff_link = Share.with_user(self.staff).sudo().create({'dashboard_id': self.dashboard.id, 'spreadsheet_data': '{}'})
        admin_link = Share.with_user(self.admin).sudo().create({'dashboard_id': self.dashboard.id, 'spreadsheet_data': '{}'})
        self.assertEqual(staff_link.create_uid, self.staff)
        Share._jakh_close_unmanaged_links()
        self.assertEqual((staff_link.active, admin_link.active), (False, True))
        self.assertFalse(self.env.ref('spreadsheet_dashboard.spreadsheet_dashboard_share_create_uid_rule').active)
