from odoo import api, fields, models
from odoo.tools import BinaryBytes, file_open

from ..app_icons import icon_path, icon_url


class ModuleIcon(models.Model):
    """The Apps list and module page show JAKH icons, never vendor app artwork."""
    _inherit = 'ir.module.module'

    jakh_icon_url = fields.Char(string='JAKH icon', compute='_compute_jakh_icon_url')

    @api.model
    def _get_view(self, view_id=None, view_type='form', **options):
        # Delivery uses these nodes to build its provider views. Remove them
        # only after inheritance so the Apps catalogue stays read-only.
        arch, view = super()._get_view(view_id, view_type, **options)
        if view_type in ('kanban', 'list', 'form'):
            for button in arch.xpath("//button[@name='button_immediate_install' or @name='button_immediate_install_app']"):
                button.getparent().remove(button)
        return arch, view

    @api.depends('name')
    def _compute_jakh_icon_url(self):
        for module in self:
            module.jakh_icon_url = icon_url(module.name) if module.name else False

    @api.depends('icon')
    def _get_icon_image(self):
        # Keep the native country flag; replace only the addon artwork.
        super()._get_icon_image()
        for module in self.filtered('name'):
            with file_open(icon_path(module.name), 'rb', filter_ext=('.png',)) as icon:
                module.icon_image = BinaryBytes(icon.read())


class ActivityGroupIcon(models.Model):
    _inherit = 'res.users'

    @api.model
    def _get_activity_groups(self):
        """The activity menu shows each record's addon as its JAKH icon."""
        groups = super()._get_activity_groups()
        for group in groups:
            model = group.get('model')
            module = model in self.env and self.env[model]._original_module
            if module:
                group['icon'] = icon_url(module)
        return groups
