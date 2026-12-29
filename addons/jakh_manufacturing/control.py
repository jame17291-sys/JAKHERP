"""Protect issued recipes and route pre-production changes through a second person."""
from odoo import _, api, models
from odoo.exceptions import UserError
from odoo.tools import SQL
from .access import _CANCEL


class Recipe(models.Model):
    _inherit = 'mrp.bom'

    def _check_fabrication_edit(self):
        if not self:
            return
        # Resolve protected rows even for a native engineer without project visibility.
        self.env['jakh.fabrication.release'].flush_model(['bom_id', 'state'])
        previous = self.env['jakh.fabrication.release']._fields['prior_orders']
        self.env['mrp.production'].flush_model(['bom_id'])
        self.env['jakh.fabrication.revision'].flush_model(['bom_id'])
        self.env.cr.execute(SQL("""
            SELECT 1 FROM jakh_fabrication_release
             WHERE bom_id=ANY(%s) AND state IN ('work','change','released')
            UNION ALL SELECT 1 FROM jakh_fabrication_revision WHERE bom_id=ANY(%s)
            UNION ALL SELECT 1 FROM jakh_fab_release_level_rel level
              JOIN jakh_fabrication_release batch ON batch.id=level.release_id
             WHERE level.bom_id=ANY(%s) AND batch.state IN ('work','change','released')
            UNION ALL SELECT 1 FROM jakh_fab_revision_level_rel WHERE bom_id=ANY(%s)
            UNION ALL
            SELECT 1 FROM %s history
              JOIN mrp_production old ON old.id=history.%s
             WHERE old.bom_id=ANY(%s) LIMIT 1
        """, self.ids, self.ids, self.ids, self.ids, SQL.identifier(previous.relation),
            SQL.identifier(previous.column2), self.ids))
        if self.env.cr.fetchone():
            raise UserError(_('This fabrication revision is frozen. Use a new bill of materials.'))

    def write(self, vals):
        self._check_fabrication_edit()
        return super().write(vals)

    @api.ondelete(at_uninstall=False)
    def _keep_fabrication_revision(self):
        self._check_fabrication_edit()


class ControlledPart:
    __slots__ = ()

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        records.bom_id._check_fabrication_edit()
        return records

    def write(self, vals):
        self.bom_id._check_fabrication_edit()
        if vals.get('bom_id'):
            self.env['mrp.bom'].browse(vals['bom_id'])._check_fabrication_edit()
        return super().write(vals)

    def unlink(self):
        self.bom_id._check_fabrication_edit()
        return super().unlink()


class Component(ControlledPart, models.Model):
    _inherit = 'mrp.bom.line'


class Operation(ControlledPart, models.Model):
    _inherit = 'mrp.routing.workcenter'


class Byproduct(ControlledPart, models.Model):
    _inherit = 'mrp.bom.byproduct'


class Production(models.Model):
    _inherit = 'mrp.production'

    def _protect_prior_order(self):
        if not self:
            return
        previous = self.env['jakh.fabrication.release']._fields['prior_orders']
        self.env.cr.execute(SQL('SELECT 1 FROM %s WHERE %s=ANY(%s) LIMIT 1',
            SQL.identifier(previous.relation), SQL.identifier(previous.column2), self.ids))
        if self.env.cr.fetchone():
            raise UserError(_('Keep superseded orders for engineering history.'))

    def write(self, vals):
        if set(vals) & {'bom_id', 'product_id', 'product_qty', 'state', 'project_id'}:
            self._protect_prior_order()
        result = super().write(vals)
        if 'product_qty' in vals:
            # Refuse a larger plan at once, before it reserves or orders material.
            for release in self.sudo()._fabrication_releases():
                for holder, orders, quantity in release._buckets():
                    release._check_planned(holder, orders, quantity)
        return result

    @api.ondelete(at_uninstall=False)
    def _keep_prior_order(self):
        self._protect_prior_order()

    def action_cancel(self):
        if self and self.env.context.get('_fabrication_cancel') is not _CANCEL:
            self.env['jakh.fabrication.release'].flush_model(['production_id'])
            self.env.cr.execute("""
                SELECT 1 FROM jakh_fabrication_release r
                JOIN mrp_production root ON root.id=r.production_id
                WHERE root.production_group_id=ANY(%s) LIMIT 1
            """, [self.production_group_id.ids])
            if self.env.cr.fetchone():
                raise UserError(_('Request an engineering change before cancelling this order.'))
        return super().action_cancel()


class WorkOrder(models.Model):
    _inherit = 'mrp.workorder'

    def _check_engineering_hold(self):
        if self:
            self.env['jakh.fabrication.release'].flush_model(['production_id', 'state'])
            self.env['mrp.production'].flush_model(['production_group_id'])
            # The share lock makes a start and a simultaneous change request take turns.
            self.env.cr.execute("""
                SELECT batch.state FROM jakh_fabrication_release batch
                  JOIN mrp_production root ON root.id=batch.production_id
                 WHERE root.production_group_id=ANY(%s) FOR SHARE OF batch
            """, [self.production_id.production_group_id.ids])
            if any(state == 'change' for state, in self.env.cr.fetchall()):
                raise UserError(_('An engineering change is awaiting review.'))

    def button_start(self, raise_on_invalid_state=False):
        self._check_engineering_hold()
        return super().button_start(raise_on_invalid_state=raise_on_invalid_state)

    def button_finish(self):
        self._check_engineering_hold()
        return super().button_finish()
