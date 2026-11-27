from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user
from odoo.tools import file_open

from ..app_icons import MODULE_ICONS, glyph_for, icon_path, icon_url


@tagged('post_install', '-at_install', 'jakh')
class ModuleIconTests(TransactionCase):
    """Vendor app artwork is never shown: every addon has a JAKH icon file."""

    def test_every_listed_addon_resolves_to_an_existing_jakh_icon(self):
        modules = self.env['ir.module.module'].search([])
        self.assertGreater(len(modules), 100)
        for module in modules:
            self.assertEqual(module.jakh_icon_url, icon_url(module.name))
            self.assertTrue(module.jakh_icon_url.startswith(('/jakh_branding/static/img/app_icons/', '/jakh_')))
        for path in {icon_path(name) for name in modules.mapped('name')}:
            with file_open(path, 'rb', filter_ext=('.png',)) as icon:
                self.assertEqual(icon.read(8), b'\x89PNG\r\n\x1a\n', path)

    def test_jakh_addons_keep_their_own_icons_and_vendor_addons_get_tiles(self):
        self.assertEqual(icon_url('jakh_core'), '/jakh_core/static/description/icon.png')
        self.assertEqual(icon_url('crm'), '/jakh_branding/static/img/app_icons/handshake.png')
        self.assertEqual(icon_url('sale_stock'), '/jakh_branding/static/img/app_icons/sell.png')
        self.assertEqual(glyph_for('l10n_ae'), 'flag')
        self.assertEqual(glyph_for('no_such_addon'), 'extension')
        self.assertEqual(set(MODULE_ICONS), {m.name for m in self.env['ir.module.module'].search([('name', '=like', 'jakh\\_%')])})

    def test_module_page_icon_is_the_jakh_tile(self):
        crm = self.env['ir.module.module'].search([('name', '=', 'crm')])
        with file_open(icon_path('crm'), 'rb') as tile:
            self.assertEqual(bytes(crm.icon_image), tile.read())

    def test_apps_list_uses_the_jakh_icon_field(self):
        arch = self.env['ir.module.module'].get_views([(False, 'kanban')])['views']['kanban']['arch']
        self.assertIn('name="jakh_icon_url"', arch)
        self.assertNotIn('name="icon"', arch)

    def test_activity_menu_groups_use_jakh_icons(self):
        user = new_test_user(self.env, 'jakh_icon_activity_user', groups='base.group_user')
        partner = self.env['res.partner'].create({'name': 'Icon activity contact'})
        partner.activity_schedule('mail.mail_activity_data_todo', user_id=user.id)
        groups = self.env['res.users'].with_user(user)._get_activity_groups()
        icons = {group['model']: group['icon'] for group in groups if group.get('model')}
        self.assertEqual(icons['res.partner'], '/jakh_branding/static/img/app_icons/settings.png')
        self.assertTrue(all(icon.startswith(('/jakh_branding/static/img/app_icons/', '/jakh_')) for icon in icons.values()))
