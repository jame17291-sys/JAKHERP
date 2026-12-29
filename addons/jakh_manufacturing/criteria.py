"""Acceptance limits that engineering chooses, and the values an inspector measures against them.

The addon suggests no limit and no standard. A batch without criteria works exactly as before.
"""
import math
from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.addons.jakh_operations.models.procurement import lock_records, refuse_read_only, require_role
from .access import authorise, require_fabrication


class Criterion(models.Model):
    _name = 'jakh.fabrication.criterion'
    _description = 'Acceptance criterion'
    _order = 'sequence, id'
    _check_company_auto = True

    release_id = fields.Many2one('jakh.fabrication.release', required=True, check_company=True, ondelete='restrict',
                                 index=True, string='Fabrication release')
    company_id = fields.Many2one(related='release_id.company_id', store=True)
    revision_id = fields.Many2one('jakh.fabrication.revision', readonly=True, ondelete='restrict', index=True,
                                  string='Used on earlier revision')
    sequence = fields.Integer(default=10)
    name = fields.Char(required=True, string='What is measured')
    unit = fields.Char(string='Unit')
    limit = fields.Selection([('min', 'At least'), ('max', 'At most'), ('range', 'Between')], required=True,
                             default='min', string='Limit')
    lower = fields.Float(digits=(16, 4), min_display_digits=2, string='Lowest value')
    upper = fields.Float(digits=(16, 4), min_display_digits=2, string='Highest value')
    source = fields.Char(required=True, string='Drawing or specification clause')

    @api.constrains('limit', 'lower', 'upper', 'name', 'source')
    def _check_limits(self):
        for row in self:
            if (not (row.name or '').strip() or not (row.source or '').strip()
                    or not math.isfinite(row.lower) or not math.isfinite(row.upper)
                    or row.limit == 'range' and row.lower > row.upper):
                raise UserError(_('Name the measurement, its limits and the drawing or specification clause.'))

    def _accepts(self, value):
        self.ensure_one()
        return (self.limit == 'max' or value >= self.lower) and (self.limit == 'min' or value <= self.upper)

    def _edit(self, batches):
        refuse_read_only(self.env)
        require_fabrication(self.env, ['group_manager', 'group_production'])
        for batch in batches:
            lock_records(batch, touch=True)
        if any(batch.state != 'draft' for batch in batches) or self.filtered('revision_id'):
            raise AccessError(_('Acceptance criteria follow the engineering stage of the batch.'))

    @api.model_create_multi
    def create(self, vals_list):
        if any('revision_id' in vals for vals in vals_list) or 'default_revision_id' in self.env.context:
            raise AccessError(_('Acceptance criteria follow the engineering stage of the batch.'))
        rows = super().create(vals_list)
        rows._edit(rows.release_id)
        return rows

    def write(self, vals):
        if {'revision_id', 'release_id'} & set(vals):
            raise AccessError(_('Acceptance criteria follow the engineering stage of the batch.'))
        self._edit(self.release_id)
        return super().write(vals)

    def unlink(self):
        self._edit(self.release_id)
        return super().unlink()

    def _file(self, revision):
        """Units already built keep the limits they were made to. The next revision starts from a copy."""
        for row in self:
            super(Criterion, row).create([dict(
                release_id=row.release_id.id, sequence=row.sequence, name=row.name, unit=row.unit, limit=row.limit,
                lower=row.lower, upper=row.upper, source=row.source)])
        super().write(dict(revision_id=revision.id))


class Measurement(models.Model):
    _name = 'jakh.fabrication.measurement'
    _description = 'Measured value'
    _order = 'id desc'
    _rec_name = 'reference'
    _check_company_auto = True

    release_id = fields.Many2one('jakh.fabrication.release', required=True, check_company=True, ondelete='restrict',
                                 index=True, string='Fabrication release')
    company_id = fields.Many2one(related='release_id.company_id', store=True)
    lot_id = fields.Many2one('stock.lot', required=True, check_company=True, ondelete='restrict', string='Output lot')
    criterion_id = fields.Many2one('jakh.fabrication.criterion', required=True, check_company=True, ondelete='restrict',
                                   string='What is measured')
    unit = fields.Char(related='criterion_id.unit', string='Unit')
    value = fields.Float(required=True, digits=(16, 4), min_display_digits=2, string='Measured value')
    reference = fields.Char(required=True, string='Test record')
    accepted = fields.Boolean(readonly=True, string='Within limits')
    rework_id = fields.Many2one('jakh.fabrication.rework', readonly=True, ondelete='restrict', string='Rework order')
    choice_lots = fields.Many2many('stock.lot', compute='_choices', compute_sudo=True, string='Lots to choose from')
    choice_criteria = fields.Many2many('jakh.fabrication.criterion', compute='_choices', compute_sudo=True,
                                       string='Criteria to choose from')

    @api.depends('release_id', 'lot_id')
    def _choices(self):
        for row in self:
            row.choice_lots = row.release_id._batch_lots() if row.release_id else False
            row.choice_criteria = row.release_id._criteria_of(row.lot_id) if row.release_id else False

    @api.model_create_multi
    def create(self, vals_list):
        refuse_read_only(self.env)
        require_role(self.env, ['group_quality'])
        allowed = {'release_id', 'lot_id', 'criterion_id', 'value', 'reference'}
        rows = self.browse()
        for vals in vals_list:
            if set(vals) - allowed or any('default_' + name in self.env.context for name in set(self._fields) - allowed):
                raise AccessError(_('Measured values are kept as recorded.'))
            batch = authorise(self.env['jakh.fabrication.release'].browse(
                vals.get('release_id') or self.env.context.get('default_release_id')).exists(), ['group_quality'])
            batch._check_stage(batch._open_stage())
            batch._refuse_author()
            lot = self.env['stock.lot'].sudo().browse(vals.get('lot_id') or [])
            criterion = self.env['jakh.fabrication.criterion'].sudo().browse(vals.get('criterion_id') or [])
            value = vals.get('value')
            if (lot not in batch._batch_lots() or criterion not in batch._criteria_of(lot)
                    or not isinstance(value, (int, float)) or not math.isfinite(value)
                    or not (vals.get('reference') or '').strip()):
                raise UserError(_('Choose a lot of this batch and one of its criteria, then enter the value and its test record.'))
            if batch.inspections.filtered(lambda item: item.lot_id == lot and item.result in ('pass', 'reject')):
                raise UserError(_('This lot already has a final decision.'))
            rows |= super().create(dict(vals, release_id=batch.id, accepted=criterion._accepts(value),
                                        rework_id=batch._last_rework(lot).id))
        return rows

    def write(self, vals):
        raise AccessError(_('Measured values are kept as recorded.'))

    def unlink(self):
        raise AccessError(_('Measured values are kept as recorded.'))


class MeasuredRevision(models.Model):
    _inherit = 'jakh.fabrication.revision'

    criteria = fields.One2many('jakh.fabrication.criterion', 'revision_id', readonly=True, string='Acceptance criteria')


class MeasuredRelease(models.Model):
    _inherit = 'jakh.fabrication.release'

    criteria = fields.One2many('jakh.fabrication.criterion', 'release_id', domain=[('revision_id', '=', False)],
                               string='Acceptance criteria')
    measurements = fields.One2many('jakh.fabrication.measurement', 'release_id', readonly=True, string='Measured values')

    def _snapshot(self):
        rows = self.sudo().criteria.sorted('id')
        return super()._snapshot() + ([['criteria', [[
            row.id, row.name, row.unit, row.limit, row.lower, row.upper, row.source] for row in rows]]] if rows else [])

    def _criteria_of(self, lot):
        """The limits this lot was made to: those of its own revision, or the current ones."""
        rows = self.env['jakh.fabrication.criterion'].sudo().search([('release_id', '=', self.id)])
        built = self.sudo().revisions.filtered(lambda row: lot and lot in row._workshop_orders()._fabrication_lots())
        return rows.filtered(lambda row: row.revision_id == built[:1])

    def _last_rework(self, lot):
        return self.reworks.filtered(lambda row: row.lot_id == lot and row.done).sorted('id')[-1:]

    def _require_evidence(self, holder, lots):
        """The latest value of each criterion counts. A repair changes the lot, so earlier values stop counting."""
        super()._require_evidence(holder, lots)
        for lot in lots:
            rework = self._last_rework(lot)
            values = self.measurements.filtered(lambda row: row.lot_id == lot).sorted('id')
            for criterion in self._criteria_of(lot):
                latest = values.filtered(lambda row: row.criterion_id == criterion)[-1:]
                if not latest:
                    raise UserError(_('Measure "%(name)s" for lot %(lot)s before release.', name=criterion.name, lot=lot.name))
                if latest.rework_id != rework:
                    raise UserError(_('Lot %(lot)s was reworked. Record "%(name)s" again.', lot=lot.name, name=criterion.name))
                if not latest.accepted and not self._accepted_as_is(lot, latest.create_date):
                    raise UserError(_('"%(name)s" of lot %(lot)s is outside the approved limits.',
                                      name=criterion.name, lot=lot.name))

    def _close_revision(self, orders):
        before = self.revisions
        values = super()._close_revision(orders)
        self.invalidate_recordset(['revisions', 'criteria'])
        self.criteria._file(self.revisions - before)
        return values

    def action_measurements(self):
        self.ensure_one()
        self.check_access('read')
        return dict(type='ir.actions.act_window', name=_('Measured values'), res_model='jakh.fabrication.measurement',
                    view_mode='list,form', domain=[('release_id', '=', self.id)], context=dict(default_release_id=self.id))
