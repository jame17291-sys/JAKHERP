"""Stock kept for a project, in the workshop. What a batch uses, scraps or takes back counts for its project, and an
approved loan between batches of two projects releases what the first one holds."""
from odoo import api, models
from odoo.tools import SQL


class KeptStock(models.Model):
    _inherit = 'jakh.project.stock'
    _depends = {
        'stock.move': ['raw_material_production_id', 'unbuild_id', 'origin_returned_move_id'],
        'mrp.production': ['project_id'],
        'mrp.unbuild': ['mo_id'],
        'jakh.fabrication.release': ['production_id'],
        'jakh.fabrication.scrap': ['release_id', 'move_id', 'state'],
    }

    @api.model
    def _movements(self):
        lines = """
              FROM stock_move_line line
              JOIN stock_move move ON move.id = line.move_id
              JOIN stock_location source ON source.id = line.location_id
              JOIN stock_location target ON target.id = line.location_dest_id"""
        done = "line.state = 'done' AND line.owner_id IS NULL"
        return super()._movements() + [SQL(query) for query in (
            self._line_columns(8, 'made.project_id', 'source', '-') + lines
            + " JOIN mrp_production made ON made.id = move.raw_material_production_id WHERE " + done + " AND source.usage = 'internal'",
            self._line_columns(9, 'made.project_id', 'target', '') + lines
            + """ JOIN mrp_unbuild undone ON undone.id = move.unbuild_id JOIN mrp_production made ON made.id = undone.mo_id
              JOIN stock_move used ON used.id = move.origin_returned_move_id AND used.raw_material_production_id IS NOT NULL
             WHERE """ + done + " AND target.usage = 'internal'",
            self._line_columns(10, 'made.project_id', 'source', '-') + lines
            + """ JOIN jakh_fabrication_scrap scrap ON scrap.move_id = move.id AND scrap.state = 'posted'
              JOIN jakh_fabrication_release batch ON batch.id = scrap.release_id JOIN mrp_production made ON made.id = batch.production_id
             WHERE """ + done + " AND source.usage = 'internal'")]


class KeptMove(models.Model):
    _inherit = 'stock.move'

    def _jakh_taking_project(self):
        """A workshop order takes stock for its project. One without a project takes only what nobody holds."""
        order = self.sudo().raw_material_production_id
        if order and self.sudo().company_id.jakh_keep_project_stock:
            return order.project_id
        return super()._jakh_taking_project()


class KeptTransfer(models.Model):
    _inherit = 'jakh.fabrication.transfer'

    def _release_kept(self, giver, taker):
        """The managers agreed already. Record which stock changes hands, lot by lot."""
        order = self.source_id.sudo().production_id
        place = order.location_dest_id if self.kind == 'units' else order.location_src_id
        if self.company_id.jakh_keep_project_stock and giver != taker:
            self.env['jakh.project.stock.release']._grant(giver, taker, self.product_id, place, self.quantity, self.reason,
                                                          asked_by=self.create_uid, lot=self.lot_id)

    def action_approve(self):
        waiting = self.state == 'requested'
        result = super().action_approve()
        if waiting:
            self._release_kept(self.source_id.sudo().project_id, self.release_id.sudo().project_id)
        return result

    def action_return(self):
        result = super().action_return()
        self._release_kept(self.release_id.sudo().project_id, self.source_id.sudo().project_id)
        return result
