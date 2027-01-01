"""Supplied screens as people see them (docs/FAULTS.md, nos. 7, 17 and 31)."""
import re

from lxml import etree

from odoo.tests import tagged
from odoo.tests.common import TransactionCase

ARABIC = re.compile('[\u0600-\u06ff]')
# Names that are the same in every language.
SAME = re.compile(r'(JAKH|PDF|ZPL|CSV|XLSX|Excel|BIC/SWIFT|GLN|QR|URL|IBAN|[A-Z]{2,5})$')


@tagged('post_install', '-at_install', 'jakh')
class TestSuppliedScreens(TransactionCase):
    def screens(self, root=None):
        menus = self.env['ir.ui.menu'].sudo().search([('id', 'child_of', root.id)] if root else [])
        for action in {menu.action for menu in menus if menu.action and menu.action._name == 'ir.actions.act_window'}:
            if action.res_model in self.env:
                yield action

    def test_opening_filters_exist(self):
        missing = {action.display_name: names for action in self.screens()
                   if (names := set(re.findall(r'search_default_(\w+)', action.context or '')) - action._jakh_filter_names())}
        self.assertFalse(missing)

    def english(self, action):
        """The names of a screen that carry no Arabic."""
        found = set()
        for view_id, view_type in action.views:
            if view_type not in ('list', 'form', 'kanban', 'search'):
                continue
            arch = etree.fromstring(self.env[action.res_model].get_view(view_id, view_type)['arch'])
            hidden = '[@invisible="1" or @invisible="True" or @column_invisible="1" or @column_invisible="True"]'
            fields = [node.get('name') for node in arch.iter('field')
                      if not node.xpath('ancestor::field') and not node.xpath('ancestor-or-self::*' + hidden) and node.get('nolabel') != '1']
            labels = [described['string'] for described in self.env[action.res_model].fields_get(fields, ['string']).values()]
            labels += [node.get('string') for node in arch.iter('button', 'filter', 'page', 'group') if node.get('invisible') not in ('1', 'True')]
            found |= {label for label in labels if label and re.search('[A-Za-z]{3}', label) and not ARABIC.search(label) and not SAME.match(label)}
        return found

    def test_arabic_screens_have_arabic_names(self):
        self.env['res.lang']._activate_lang('ar_001')
        self.env = self.env(context=dict(self.env.context, lang='ar_001'))
        menus = self.env['ir.ui.menu'].sudo().search([('id', 'child_of', self.env.ref('mrp.menu_mrp_root').id)])
        self.assertFalse(menus.filtered(lambda menu: not ARABIC.search(menu.name)).mapped('name'))
        fleet = self.env.ref('fleet.fleet_vehicle_log_contract_action') | self.env.ref('fleet.fleet_vehicle_log_services_action')
        # The administrator's settings list names of outside services, which stay as they are.
        left = {action.name: names for action in {*self.screens(self.env.ref('mrp.menu_mrp_root')), *fleet}
                if action.res_model != 'res.config.settings' and (names := self.english(action))}
        self.assertFalse(left)
