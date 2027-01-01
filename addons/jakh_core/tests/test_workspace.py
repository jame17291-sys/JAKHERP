"""Designation workspaces hide menus by preset, never access; fresh synthetic DB only."""
from odoo import Command
from odoo.exceptions import AccessError
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user

from odoo.addons.jakh_core.models.workspace import DEFAULT_WORKSPACES


@tagged('post_install', '-at_install', 'jakh')
class TestJakhWorkspace(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        context = {'no_reset_password': True, 'mail_create_nolog': True, 'tracking_disable': True}
        cls.administrator = new_test_user(cls.env, login='qa.workspace.administrator', groups='base.group_system',
                                          context=context, company_id=cls.company.id, company_ids=[Command.set(cls.company.ids)])

    def preset(self, code):
        return self.env['jakh.access.preset'].search([('code', '=', code)], limit=1)

    def person(self, code, login):
        wizard = self.env['jakh.access.setup'].with_user(self.administrator).create({
            'preset_id': self.preset(code).id, 'company_ids': [Command.set(self.company.ids)],
            'company_id': self.company.id, 'project_scope': 'company', 'name': login, 'login': login,
            'designation': code, 'lang': 'en_US', 'reason': 'Synthetic workspace acceptance'})
        wizard.action_preview()
        wizard.action_apply()
        return wizard.target_user_id or self.env['res.users'].search([('login', '=', login)], limit=1)

    def visible(self, user):
        menus = self.env['ir.ui.menu'].with_user(user).load_menus(False)
        return {menu['xmlid'] for key, menu in menus.items() if isinstance(key, int)}

    def test_quantity_surveyor_sees_boq_variations_and_certificates_only(self):
        surveyor = self.person('quantity_surveyor', 'qa.workspace.qs')
        visible = self.visible(surveyor)
        for xmlid in ('jakh_core.menu_dashboard', 'jakh_core.menu_activities'):
            self.assertIn(xmlid, visible)
        for xmlid in ('jakh_estimate.menu_estimates', 'jakh_operations.menu_variations',
                      'jakh_operations.menu_payment_certificates'):
            if self.env.ref(xmlid, raise_if_not_found=False):
                self.assertIn(xmlid, visible)
        # Allowed by the surveyor's rights, but outside the workspace.
        self.assertNotIn('jakh_core.menu_wbs', visible)
        self.assertTrue(self.env['jakh.wbs'].with_user(surveyor).has_access('read'), 'hiding a menu never removes access')
        preset = self.preset('quantity_surveyor')
        preset.with_user(self.administrator).write({'workspace_customized': True, 'workspace_menu_ids': [Command.clear()]})
        self.assertIn('jakh_core.menu_wbs', self.visible(surveyor), 'an empty custom workspace shows every permitted menu')

    def test_custom_workspace_and_administrators(self):
        surveyor = self.person('quantity_surveyor', 'qa.workspace.custom')
        certificates = self.env.ref('jakh_operations.menu_payment_certificates', raise_if_not_found=False)
        estimates = self.env.ref('jakh_estimate.menu_estimates', raise_if_not_found=False)
        if not (certificates and estimates):
            self.skipTest('Workspace menus come from the operations and estimate addons')
        preset = self.preset('quantity_surveyor')
        preset.with_user(self.administrator).write({'workspace_customized': True, 'workspace_menu_ids': [Command.set(certificates.ids)]})
        visible = self.visible(surveyor)
        self.assertIn('jakh_operations.menu_payment_certificates', visible)
        self.assertNotIn('jakh_estimate.menu_estimates', visible)
        self.assertEqual(preset.workspace_effective_ids, certificates)
        preset.with_user(self.administrator).write({'workspace_customized': False})
        self.assertIn('jakh_estimate.menu_estimates', self.visible(surveyor), 'back to the reviewed default')
        self.assertIn('jakh_core.menu_wbs', self.visible(self.administrator), 'administrators see every menu')
        with self.assertRaises(AccessError):
            preset.with_user(surveyor).write({'workspace_customized': True})

    def test_designations_without_a_default_keep_the_full_menu(self):
        director = self.person('director', 'qa.workspace.director')
        self.assertFalse(self.preset('director').workspace_effective_ids)
        self.assertIsNone(director._jakh_workspace_menus())
        self.assertIn('jakh_core.menu_wbs', self.visible(director))

    def test_every_default_workspace_menu_opens_for_its_designation(self):
        """A workspace may only list menus the designation's own rights can open."""
        checked = 0
        Menu = self.env['ir.ui.menu']
        allowed, shown = set(), set()
        for code, xmlids in DEFAULT_WORKSPACES.items():
            preset = self.preset(code)
            if not preset.available:
                continue
            person = self.person(code, 'qa.workspace.all.' + code)
            visible = self.visible(person)
            shown |= visible
            allowed |= set(Menu.with_user(person)._visible_menu_ids())
            for xmlid in xmlids:
                if self.env.ref(xmlid, raise_if_not_found=False):
                    checked += 1
                    with self.subTest(designation=code, menu=xmlid):
                        self.assertIn(xmlid, visible, 'a workspace menu its designation cannot open')
        self.assertTrue(checked)
        # A screen that a designation may open, but that no workspace lists, is a screen only a Director finds. Set-up and the
        # assistant's own screens stay with the people who keep the full menu.
        for preset in self.env['jakh.access.preset'].search([('available', '=', True)]):
            if preset.code not in DEFAULT_WORKSPACES and preset.code not in ('director', 'cfo', 'accountant', 'auditor'):
                shown |= self.visible(self.person(preset.code, 'qa.workspace.all.' + preset.code))
        kept = Menu.search([('id', 'child_of', [self.env.ref(xmlid).id for xmlid in (
            'jakh_core.menu_administration', 'jakh_core.menu_data_centre', 'jakh_assistant.menu_assistant_root', 'jakh_meeting.menu_recording_configuration') if self.env.ref(xmlid, raise_if_not_found=False)])])
        screens = Menu.browse(allowed).filtered(lambda menu: menu.action) - kept
        lost = {xmlid for xmlid in screens.get_external_id().values() if xmlid.startswith('jakh_')} - shown
        self.assertFalse(lost, 'add these screens to the workspace of the people who use them')
