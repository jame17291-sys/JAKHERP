"""The manual and the menus of this database agree: no screen without its page, no page of a screen that is gone."""
import json

from odoo.addons.jakh_core.models.documentation import MANUAL, manual
from odoo.exceptions import UserError
from odoo.tests import TransactionCase, new_test_user, tagged


@tagged('post_install', '-at_install', 'jakh')
class TestManual(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        waiting = json.loads((MANUAL / 'missing.json').read_text())
        cls.pages = {menu for row in manual().values() for menu in row['menus']}
        cls.waiting = {menu for menus in waiting.values() for menu in menus}

    def test_every_screen_of_an_administrator_has_a_page(self):
        """With every role and optional feature, so that their screens count too. Screens of the developer mode do not."""
        groups = self.env['ir.ui.menu'].sudo().search([]).group_ids  # some screens are for one special role only
        for field in self.env['res.config.settings']._fields.values():
            for name in filter(None, (getattr(field, 'implied_group', None) or '').split(',')):
                groups |= self.env.ref(name, raise_if_not_found=False) or groups
        outside = self.env.ref('base.group_portal') | self.env.ref('base.group_public')
        groups = groups.filtered(lambda group: not group.all_implied_ids & outside)
        administrator = self.env.ref('base.user_admin')
        for group in groups | self.env.ref('jakh_core.group_platform_owner'):
            try:
                with self.cr.savepoint():
                    administrator.write({'group_ids': [(4, group.id)]})
            except UserError:
                continue  # the role of one designation: given through Users & Access only, and its screens are not its alone
        library = self.env['jakh.documentation'].with_user(administrator).with_context(lang='en_US')
        menus = library._menus()
        gaps = {}
        for row in menus.values():
            if row.get('action_id') and row.get('xmlid') and row['xmlid'] not in self.pages | self.waiting:
                module = menus.get(row.get('app_id'), row)['name']
                gaps.setdefault(module, []).append('%s (%s)' % (row['name'], row['xmlid']))
        self.assertFalse(gaps, 'Screens without a page in the manual. See docs/DOCUMENTATION.md, "The manual".')

    def test_no_page_describes_a_screen_that_is_gone(self):
        gone = sorted(menu for menu in self.pages | self.waiting if not self.env.ref(menu, raise_if_not_found=False))
        self.assertFalse(gone, 'Remove these from the manual, or name the screen that replaced them.')

    def test_pages_open_for_internal_users_only(self):
        key = next(iter(manual()))
        reader = new_test_user(self.env, login='manual.reader', groups='base.group_user')
        page = self.env['jakh.documentation'].with_user(reader).get_page(key)
        self.assertTrue(page['shots'][0]['picture'].startswith('/jakh_core/static/documentation/manual/'))
        portal = new_test_user(self.env, login='manual.portal', groups='base.group_portal')
        with self.assertRaises(Exception):
            self.env['jakh.documentation'].with_user(portal).get_page(key)
        for wrong in ('no-such-page', '../index', None, 5):
            with self.assertRaises(Exception):
                self.env['jakh.documentation'].with_user(reader).get_page(wrong)
