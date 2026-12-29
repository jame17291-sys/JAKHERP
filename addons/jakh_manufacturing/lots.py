"""Workshop evidence for one finished lot, when it differs from the rest of the batch.

A batch cast over several days has a mix, mould, curing and strength record for every cast.
A lot with its own record is judged on that record. Every other lot uses the batch record.
"""
from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.addons.jakh_operations.models.procurement import lock_records, refuse_read_only, require_role
from .access import authorise
from .workshop import WORKSHOP


EVIDENCE = WORKSHOP | {'process_ref'}


class LotRecord(models.Model):
    _name = 'jakh.fabrication.lot'
    _inherit = ['jakh.fabrication.workshop']
    _description = 'Lot record'
    _rec_name = 'lot_id'
    _order = 'id'
    _check_company_auto = True

    release_id = fields.Many2one('jakh.fabrication.release', required=True, check_company=True, ondelete='restrict',
                                 index=True, string='Fabrication release')
    company_id = fields.Many2one(related='release_id.company_id', store=True)
    trade = fields.Selection(related='release_id.trade')
    lot_id = fields.Many2one('stock.lot', required=True, check_company=True, ondelete='restrict', string='Output lot')
    bom_id = fields.Many2one('mrp.bom', compute='_source', compute_sudo=True, string='Bill of materials')
    decided = fields.Boolean(compute='_source', compute_sudo=True, string='Decided')
    choice_lots = fields.Many2many('stock.lot', compute='_source', compute_sudo=True, string='Lots to choose from')
    _once = models.Constraint('UNIQUE(release_id,lot_id)', 'This lot already has its own record.')

    @api.depends('lot_id', 'release_id.inspections.result')
    def _source(self):
        for row in self:
            batch = row.release_id
            row.bom_id = row._workshop_orders()[:1].bom_id or batch.bom_id
            row.decided = bool(batch.inspections.filtered(
                lambda item: item.lot_id == row.lot_id and item.result in ('pass', 'reject')))
            row.choice_lots = batch._batch_lots() - (batch.lot_records - row).lot_id

    def _workshop_orders(self):
        self.ensure_one()
        origins = self.release_id._origins(self.lot_id)
        return self.release_id.orders.filtered(
            lambda order: not order.fabrication_relabel_id and origins & (order.lot_producing_ids | order._fabrication_output().lot_id))

    @api.model_create_multi
    def create(self, vals_list):
        refuse_read_only(self.env)
        require_role(self.env, ['group_quality'])
        allowed = {'release_id', 'lot_id'} | EVIDENCE
        for vals in vals_list:
            if set(vals) - allowed or any('default_' + name in self.env.context for name in set(self._fields) - allowed):
                raise AccessError(_('Lot records are controlled by workflow.'))
            batch = authorise(self.env['jakh.fabrication.release'].browse(
                vals.get('release_id') or self.env.context.get('default_release_id')).exists(), ['group_quality'])
            batch._check_stage(batch._open_stage())
            batch._refuse_author()
            if vals.get('lot_id') not in batch._batch_lots().ids:
                raise UserError(_('Choose a lot made in this batch.'))
        rows = super().create(vals_list)
        if rows.filtered('decided'):
            raise UserError(_('This lot already has a final decision.'))
        return rows

    def write(self, vals):
        refuse_read_only(self.env)
        require_role(self.env, ['group_quality'])
        for row in self:
            batch = authorise(row.release_id, ['group_quality'])
            lock_records(batch, touch=True)
            batch._refuse_author()
            if row.decided or set(vals) - EVIDENCE:
                raise AccessError(_('Lot records are controlled by workflow.'))
        return super().write(vals)

    def unlink(self):
        raise AccessError(_('Lot records are controlled by workflow.'))

    def _copy_from(self, release, lots, record=None):
        """Built units keep the evidence recorded for them when the batch changes revision or a lot is split."""
        record = record or release
        values = {name: record[name] for name in EVIDENCE}
        return super().create([dict(values, release_id=release.id, lot_id=lot.id) for lot in lots])


class RecordedRelease(models.Model):
    _inherit = 'jakh.fabrication.release'

    lot_records = fields.One2many('jakh.fabrication.lot', 'release_id', string='Lot records')

    def _batch_lots(self):
        self.ensure_one()
        orders = self._made_orders()
        return orders.filtered(lambda order: order.state != 'done').lot_producing_ids | self.env['stock.lot'].union(orders._fabrication_lots())

    def _refuse_author(self):
        if self.env.user in self._engineers():
            raise AccessError(_('An independent inspector is required.'))

    def action_lot_records(self):
        self.ensure_one()
        self.check_access('read')
        return dict(type='ir.actions.act_window', name=_('Lot records'), res_model='jakh.fabrication.lot',
                    view_mode='list,form', domain=[('release_id', '=', self.id)], context=dict(default_release_id=self.id))

    def _lot_record(self, lot):
        return self.lot_records.filtered(lambda row: row.lot_id == lot)

    def _require_evidence(self, holder, lots):
        """Check every lot on its own record, and the rest on the record of their quantity."""
        records = self.lot_records.filtered(lambda row: row.lot_id in lots)
        for record in records:
            record._require_workshop()
        if not lots or lots - records.lot_id:
            holder._require_workshop()
