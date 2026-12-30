"""Every step-by-step guide opens a screen that exists, and each designation can open the guides it is told are its own."""
from odoo.addons.jakh_core.models.documentation import roles, tasks
from odoo.tests import TransactionCase, new_test_user, tagged


@tagged('post_install', '-at_install', 'jakh')
class TestGuides(TransactionCase):
    def test_every_guide_opens_a_screen(self):
        guides = self.env['jakh.documentation'].with_user(self.env.ref('base.user_admin')).get_index()['guides']
        self.assertEqual({row['key'] for row in guides}, {row['key'] for row in tasks()})

    def test_a_designation_can_open_its_own_guides(self):
        administrator = new_test_user(self.env, login='guides.admin', groups='base.group_system')
        wrong = []
        for preset in self.env['jakh.access.preset'].search([('available', '=', True), ('code', 'in', list(roles()))]):
            wizard = self.env['jakh.access.setup'].with_user(administrator).create({
                'preset_id': preset.id, 'company_ids': self.env.company.ids, 'company_id': self.env.company.id,
                'project_scope': 'company', 'name': preset.code, 'login': 'guides.' + preset.code,
                'designation': preset.code, 'lang': 'en_US', 'reason': 'Synthetic guide acceptance'})
            wizard.action_preview()
            wizard.action_apply()
            library = self.env['jakh.documentation'].with_user(self.env['res.users'].search([('login', '=', wizard.login)]))
            shown = library._guides(library._menus())
            self.assertGreaterEqual(len(shown['role']['habits']), 3)
            wrong += [(preset.code, row['key']) for row in tasks() if preset.code in row['roles']
                      and not next(guide for guide in shown['guides'] if guide['key'] == row['key'])['mine']]
        self.assertFalse(wrong)
