"""Make one approved request in several batches.

A batch without shares takes its requests whole. A batch with shares takes an exact quantity per
location. The server fills in what no other batch has planned, and the request lock keeps the
total of all batches within the approved quantity.
"""
import math
from odoo import Command, _, api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.addons.jakh_operations.models.procurement import form_action, lock_records, refuse_read_only
from .access import authorise, require_fabrication


class Share(models.Model):
    _name = 'jakh.fabrication.share'
    _description = 'Planned share of a request'
    _order = 'id'
    _check_company_auto = True

    release_id = fields.Many2one('jakh.fabrication.release', required=True, readonly=True, check_company=True,
                                 ondelete='cascade', index=True, string='Fabrication release')
    company_id = fields.Many2one(related='release_id.company_id', store=True)
    line_id = fields.Many2one('jakh.boq.location.budget.line', required=True, readonly=True, check_company=True,
                              ondelete='restrict', index=True, string='Building allocation')
    location_id = fields.Many2one(related='line_id.location_id', string='Site location')
    contract_line_id = fields.Many2one(related='line_id.allocation_id.contract_line_id', string='BOQ item')
    approved = fields.Float(related='line_id.quantity', string='Approved quantity')
    others = fields.Float(compute='_others', compute_sudo=True, digits=(16, 6), min_display_digits=2, string='In other batches')
    quantity = fields.Float(required=True, digits=(16, 6), min_display_digits=2, string='Quantity in this batch')
    _once = models.Constraint('UNIQUE(release_id,line_id)', 'Each location appears once in a batch.')

    @api.depends('line_id', 'release_id')
    def _others(self):
        for row in self:
            row.others = row.release_id._taken().get(row.line_id, 0)

    @api.model_create_multi
    def create(self, vals_list):
        raise AccessError(_('Planned shares are filled in by the batch.'))

    def write(self, vals):
        refuse_read_only(self.env)
        require_fabrication(self.env, ['group_manager', 'group_production'])
        if set(vals) - {'quantity'}:
            raise AccessError(_('Planned shares are filled in by the batch.'))
        for batch in self.release_id:
            lock_records(batch, touch=True)
            if batch.state != 'draft' or batch.sudo()._has_units():
                raise AccessError(_('Release decisions are controlled by workflow.'))
            lock_records(batch._demands().sorted('id'), budget=True)
        result = super().write(vals)
        for batch in self.release_id:
            batch._check_batch()
        return result

    def unlink(self):
        raise AccessError(_('Planned shares are filled in by the batch.'))

    def _fill(self, values):
        return super().create(values)

    def _remove(self):
        return super().unlink()


class SharedRelease(models.Model):
    _inherit = 'jakh.fabrication.release'

    share_ids = fields.One2many('jakh.fabrication.share', 'release_id', string='Quantity by location')

    @api.depends('share_ids.quantity')
    def _batch_quantity(self):
        super()._batch_quantity()

    def _claims(self):
        """What this batch takes: (request, approved location line, quantity)."""
        self.ensure_one()
        batch = self.sudo()
        if batch.share_ids:
            return [(demand, share.line_id, share.quantity) for demand in batch._demands()
                    for share in batch.share_ids if share.line_id.allocation_id == demand.allocation_id and share.quantity]
        taken = {} if batch._origin.id else batch._taken()
        return [(demand, line, line.quantity - taken.get(line, 0)) for demand in batch._demands()
                for line in demand.allocation_id.line_ids if line.quantity > taken.get(line, 0)]

    def _claimed(self, demand):
        return math.fsum(quantity for source, _line, quantity in self._claims() if source == demand)

    def _taken(self):
        """What other batches plan from the same requests, by approved location line."""
        self.ensure_one()
        batch, taken = self.sudo(), {}
        sources = batch._demands()
        others = self.sudo().search([('id', '!=', batch._origin.id), '|', ('demand_id', 'in', sources.ids),
                                     ('extra_demand_ids', 'in', sources.ids)])
        for other in others:
            for _demand, line, quantity in other._claims():
                taken[line] = taken.get(line, 0) + quantity
        return taken

    def _check_claims(self):
        """Called with the requests locked. The sum of all batches never exceeds an approved quantity."""
        batch = self.sudo()
        taken, unit = batch._taken(), batch.demand_id.uom_id
        whole = unit == self.env.ref('uom.product_uom_unit')
        if not batch.share_ids:
            if any(unit.compare(quantity, 0) > 0 for line, quantity in taken.items()
                   if line.allocation_id in batch._demands().allocation_id):
                raise UserError(_('Use each fabrication request only once.'))
            return
        for share in batch.share_ids:
            if (not math.isfinite(share.quantity) or share.quantity < 0 or unit.compare(unit.round(share.quantity), share.quantity)
                    or whole and share.quantity != int(share.quantity)):
                raise UserError(_('Enter whole units, zero or more, for each location.'))
            left = share.line_id.quantity - taken.get(share.line_id, 0)
            if unit.compare(share.quantity, left) > 0:
                raise UserError(_('Only %(left)s %(unit)s is left to plan for %(location)s.', left=unit.round(max(0, left)),
                                  unit=unit.name, location=share.location_id.display_name))
        if any(unit.compare(batch._claimed(demand), 0) <= 0 for demand in batch._demands()):
            raise UserError(_('Plan a quantity above zero from every request.'))

    def _sync_shares(self, part=False):
        """Give every location of the chosen requests a share, once this batch or another takes only part."""
        batch = self.sudo()
        taken = batch._taken()
        if not (part or batch.share_ids or any(taken.values())):
            return
        lines = batch._demands().allocation_id.line_ids.filtered(lambda line: line.quantity > 0)
        batch.share_ids.filtered(lambda share: share.line_id not in lines)._remove()
        batch.share_ids._fill([dict(release_id=batch.id, line_id=line.id, quantity=max(0, line.quantity - taken.get(line, 0)))
                               for line in lines - batch.share_ids.line_id])
        batch.invalidate_recordset(['share_ids', 'batch_quantity'])
        batch.modified(['share_ids'])

    def action_plan_part(self):
        self = authorise(self, ['group_manager', 'group_production'])  # noqa: PLW0642
        lock_records(self, touch=True)
        self._check_batch()
        if self.state != 'draft' or self._has_units():
            raise UserError(_('Plan part of a request before the batch is submitted and before units are built.'))
        self._sync_shares(part=True)
        return True


class SharedDemand(models.Model):
    _inherit = 'jakh.fabrication.demand'

    batch_ids = fields.Many2many('jakh.fabrication.release', compute='_plan', compute_sudo=True, string='Batches')
    planned = fields.Float(compute='_plan', compute_sudo=True, digits=(16, 6), min_display_digits=2, string='Planned in batches')
    remaining = fields.Float(compute='_plan', compute_sudo=True, digits=(16, 6), min_display_digits=2, string='Not planned yet')

    @api.depends('quantity')
    def _plan(self):
        for demand in self:
            batches = self.env['jakh.fabrication.release'].search(
                ['|', ('demand_id', '=', demand.id), ('extra_demand_ids', 'in', demand.ids)], order='id')
            demand.batch_ids = batches
            demand.planned = math.fsum(batch._claimed(demand) for batch in batches)
            demand.remaining = max(0, demand.quantity - demand.planned)

    def action_plan_remaining(self):
        """Open a new batch. Saving it fills in whatever no other batch has planned."""
        self.ensure_one()
        self.check_access('read')
        require_fabrication(self.env, ['group_manager', 'group_production'])
        self.invalidate_recordset(['planned', 'remaining'])
        if self.uom_id.compare(self.remaining, 0) <= 0:
            raise UserError(_('Every approved unit of this request is already planned.'))
        self.sudo().allocation_id._check_fabrication_source(review=True)
        return dict(type='ir.actions.act_window', res_model='jakh.fabrication.release',
                    view_mode='form', views=[(False, 'form')], context={'default_demand_id': self.id})

    def action_engineering(self):
        self.ensure_one()
        self.check_access('read')
        require_fabrication(self.env, ['group_manager', 'group_production'])
        batches = self.batch_ids.with_env(self.env)
        if len(batches) > 1:
            return dict(type='ir.actions.act_window', name=_('Fabrication releases'), res_model='jakh.fabrication.release',
                        view_mode='list,form', domain=[('id', 'in', batches.ids)])
        return form_action(batches) if batches else self.action_plan_remaining()
