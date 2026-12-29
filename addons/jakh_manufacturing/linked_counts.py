"""Counters on standard forms never refuse the form to a reader who may not open what they count (see jakh_operations)."""
from odoo import models


class Production(models.Model):
    _inherit = 'mrp.production'

    def _compute_delay_alert_date(self):
        if self.env['stock.move'].has_access('read'):
            return super()._compute_delay_alert_date()
        self.delay_alert_date = False

    def _compute_json_popover(self):
        if self.env['stock.move'].has_access('read'):
            return super()._compute_json_popover()
        self.json_popover = False

    def _compute_picking_ids(self):
        if self.env['stock.move'].has_access('read'):
            return super()._compute_picking_ids()
        for order in self.sudo():
            order.picking_ids, order.delivery_count = False, 0

    def _compute_scrap_move_count(self):
        if self.env['stock.move'].has_access('read'):
            return super()._compute_scrap_move_count()
        self.scrap_count = 0

    def _compute_forecasted_issue(self):
        if self.env['stock.move'].has_access('read'):
            return super()._compute_forecasted_issue()
        self.forecasted_issue = False


class WorkCentre(models.Model):
    _inherit = 'mrp.workcenter'

    def _compute_has_routing_lines(self):
        if self.env['mrp.routing.workcenter'].has_access('read'):
            return super()._compute_has_routing_lines()
        self.has_routing_lines = False
