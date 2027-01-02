"""Manufacturing as one area (1 January 2027).

The workshop's own screens and the standard production screens used to live in two places. They now share the sections of
one area. The standard menus keep their identity, page and access; only their place, order and some names change, and
removing the addon puts them back.
"""
from odoo import Command, api, models

ROOT, AREA = 'mrp.menu_mrp_root', 'jakh_manufacturing.action_area_manufacturing'
VIEWERS = ('jakh_manufacturing.group_viewer', 'jakh_core.group_manager')
_M = 'jakh_manufacturing.'
# menu: (parent, sequence, name) here, and (parent, sequence, name) in the standard product. An empty name keeps the standard one.
STANDARD_MENUS = {
    ROOT: ((None, 55, None), (None, 145, None)),
    'mrp.mrp_planning_menu_root': ((ROOT, 30, None), (ROOT, 15, None)),
    'mrp.menu_mrp_bom': ((ROOT, 40, 'Designs and materials'), (ROOT, 20, 'Products')),
    'mrp.menu_mrp_reporting': ((ROOT, 90, None), (ROOT, 25, None)),
    'mrp.menu_mrp_production_action': ((_M + 'menu_workshop', 5, None), ('mrp.menu_mrp_manufacturing', 1, None)),
    'mrp.menu_mrp_workorder_todo': ((_M + 'menu_workshop', 10, None), ('mrp.menu_mrp_manufacturing', 10, None)),
    'mrp.menu_mrp_unbuild': ((_M + 'menu_workshop', 60, None), ('mrp.menu_mrp_manufacturing', 20, None)),
    'mrp.menu_mrp_scrap': ((_M + 'menu_scrap', 40, 'Other scrap'), ('mrp.menu_mrp_manufacturing', 25, 'Scrap')),
    'mrp.menu_mrp_bom_form_action': (('mrp.menu_mrp_bom', 10, None), ('mrp.menu_mrp_bom', 13, None)),
    'mrp.menu_mrp_product_form': (('mrp.menu_mrp_bom', 30, None), ('mrp.menu_mrp_bom', 1, None)),
    'mrp.menu_mrp_traceability': (('mrp.menu_mrp_bom', 40, None), ('mrp.menu_mrp_bom', 15, None)),
}


class Menu(models.Model):
    _inherit = 'ir.ui.menu'

    @api.model
    def _place_standard_menus(self, place):
        """Put every standard production menu at its place of the given side (0: this area, 1: the standard product)."""
        translated = [code for code, _name in self.env['res.lang'].get_installed() if code != 'en_US']
        for xmlid, sides in STANDARD_MENUS.items():
            menu = self.env.ref(xmlid, raise_if_not_found=False)
            if not menu:
                continue
            parent, sequence, name = sides[place]
            menu = menu.with_context(lang='en_US')
            values = {'parent_id': self.env.ref(parent).id if parent else False, 'sequence': sequence}
            if name and menu.name != name:
                values['name'] = name
            menu.write(values)
            if 'name' in values and translated:
                # The standard translation describes the replaced name. This addon's ar.po supplies the new one.
                menu.update_field_translations('name', dict.fromkeys(translated, False))

    @api.model
    def _jakh_configure_module_menus(self):
        result = super()._jakh_configure_module_menus()
        area = self.env.ref(AREA, raise_if_not_found=False)
        if area and self.env.ref(_M + 'menu_workshop', raise_if_not_found=False):
            self._place_standard_menus(0)
            groups = self.env['res.groups'].union(self.env.ref(name) for name in VIEWERS)
            self.env.ref(ROOT).write({
                'action': '%s,%d' % (area._name, area.id), 'group_ids': [Command.link(group.id) for group in groups]})
            self._jakh_repair_menu_paths()
        return result


def restore_menus(env):
    """Before the addon is removed: its sections go, so the standard menus return to the standard product's own."""
    env['ir.ui.menu']._place_standard_menus(1)
    groups = env['res.groups'].union(env.ref(name) for name in VIEWERS)
    env.ref(ROOT).write({'action': False, 'group_ids': [Command.unlink(group.id) for group in groups]})
