"""Small corrections of the engine's own screens: choices that its Arabic catalogue leaves in English (docs/FAULTS.md, no. 31), and two
figures that refused the whole screen to people who may read an order or a design but not the work on it."""
from lxml import etree

from odoo import api, fields, models
from odoo.exceptions import UserError

ORDER_WORK = ('button_mark_done', 'action_confirm', 'button_plan', 'button_unplan', 'action_start', 'action_assign', 'do_unreserve', 'action_cancel',
              'action_reset_to_draft', 'action_reset_to_progress', 'action_toggle_is_locked', 'button_unbuild', 'action_generate_bom',
              'action_update_bom', 'action_generate_serial', 'action_clear_lot_producing_ids')


class AnalyticLine(models.Model):
    _inherit = 'account.analytic.line'

    @api.model
    def _selection_billable_type(self):
        _ = self.env._
        named = {
            'Service Revenue (Fixed Price)': _('Service Revenue (Fixed Price)'),
            'Service Revenue (Time & Materials)': _('Service Revenue (Time & Materials)'),
            'Service Revenue (Milestones)': _('Service Revenue (Milestones)'),
            'Service Revenue (Manual)': _('Service Revenue (Manual)'),
            'Timesheets (Fixed Price)': _('Timesheets (Fixed Price)'),
            'Timesheets (Time & Materials)': _('Timesheets (Time & Materials)'),
            'Timesheets (Milestones)': _('Timesheets (Milestones)'),
            'Timesheets (Manual)': _('Timesheets (Manual)'),
            'Timesheets (Non-Billable)': _('Timesheets (Non-Billable)'),
            'Expenses (Costs)': _('Expenses (Costs)'),
            'Expenses (Revenue)': _('Expenses (Revenue)'),
            'Inventory Transfers (Costs)': _('Inventory Transfers (Costs)'),
            'Inventory Transfers (Revenue)': _('Inventory Transfers (Revenue)'),
            'Manufacturing Orders': _('Manufacturing Orders'),
            'Purchase Orders': _('Purchase Orders'),
            'Materials': _('Materials'),
            'Other Costs': _('Other Costs'),
            'Other Revenue': _('Other Revenue'),
        }
        return [(value, named.get(label, label)) for value, label in super()._selection_billable_type()]


class OperationType(models.Model):
    _inherit = 'stock.picking.type'

    def _jakh_label_choices(self, choices):
        _ = self.env._
        words = {
            'One per lot/SN': _('One per lot/SN'), 'One per unit': _('One per unit'),
            'with price': _('with price'), 'with packaging': _('with packaging'),
            'ZPL Labels': _('ZPL Labels'), 'Alternative': _('Alternative'), 'Jewelry': _('Jewelry'), 'Normal': _('Normal'), 'Small': _('Small'),
            'Barcode': _('Barcode'), 'Dymo': _('Dymo'),
        }
        named = []
        for value, label in choices:
            for english, local in words.items():
                label = label.replace(english, local)
            named.append((value, label))
        return named

    @api.model
    def _get_product_label_format_selection(self):
        return self._jakh_label_choices(super()._get_product_label_format_selection())

    @api.model
    def _get_lot_label_format_selection(self):
        return self._jakh_label_choices(super()._get_lot_label_format_selection())


class Order(models.Model):
    _inherit = 'mrp.production'

    @api.model
    def get_view(self, view_id=None, view_type='form', **options):
        """Who may only read an order, such as the storekeeper, sees no buttons that change it. They would all refuse."""
        result = super().get_view(view_id, view_type, **options)
        if view_type == 'form' and not self.env.su and not self.has_access('write'):
            arch = etree.fromstring(result['arch'])
            resize = str(self.env.ref('mrp.action_change_production_qty').id)
            for button in arch.iter('button'):
                if button.get('name') in ORDER_WORK or button.get('name') == resize:
                    button.set('invisible', 'True')
            result['arch'] = etree.tostring(arch, encoding='unicode')
        return result

    active_workcenter_ids = fields.Many2many(compute_sudo=True)

    def _unplan_workorders(self):
        begun = self.filtered(lambda order: any(op.state in ('progress', 'done') for op in order.workorder_ids))
        if begun:
            raise UserError(self.env._('Work on %s has started. Move the operations that are left instead.', ', '.join(begun.mapped('name'))))
        return super()._unplan_workorders()


class Design(models.Model):
    _inherit = 'mrp.bom'

    show_copy_operations_button = fields.Boolean(compute_sudo=True)
