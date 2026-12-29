"""Curing and strength tests (29 December 2026).

An engineer writes a curing schedule: how long a unit stays in its mould, how long it cures, and which strength is needed before it
is taken out, lifted or delivered. The workshop gets one curing record for each cast, with its tests and their dates. The system
reminds people, and it holds a unit back while a needed test is open or failed. Every limit comes from the engineer.
"""
from datetime import timedelta

from odoo import _, api, Command, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.addons.jakh_assurance.models.documents import claim_photos
from odoo.addons.jakh_operations.models.procurement import lock_records, refuse_read_only
from .access import PRODUCTION, require_fabrication

NEEDED = [('strip', 'Before it leaves the mould'), ('lift', 'Before it is lifted or accepted'), ('deliver', 'Before it is delivered'), ('record', 'For the record only')]
_CURE = object()  # In-process only: a step of the curing record.
TESTERS, KEEPERS = ['group_quality', 'group_manager'], ['group_production', 'group_quality', 'group_manager']


class CuringPlan(models.Model):
    _name = 'jakh.curing.plan'
    _description = 'Curing schedule'
    _inherit = ['mail.thread', 'jakh.audit.mixin']
    _check_company_auto = True

    name = fields.Char(required=True, tracking=True)
    company_id = fields.Many2one('res.company', required=True, default=lambda self: self.env.company, index=True)
    active = fields.Boolean(default=True, tracking=True)
    reference = fields.Char(string='Mix design or specification', required=True, tracking=True, help='Where these times and strengths come from.')
    strip_hours = fields.Float(string='Hours in the mould', required=True, tracking=True)
    cure_days = fields.Float(string='Days of curing', required=True, tracking=True)
    lowest = fields.Float(string='Lowest temperature (°C)')
    highest = fields.Float(string='Highest temperature (°C)')
    instructions = fields.Text(string='How to cure', translate=True)
    line_ids = fields.One2many('jakh.curing.plan.line', 'plan_id', string='Strength tests', copy=True)
    _times = models.Constraint('CHECK(strip_hours >= 0 AND cure_days >= 0 AND strip_hours <= cure_days * 24)',
                               'The time in the mould cannot be longer than the curing time.')
    _jakh_audit_fields = ('name', 'active', 'reference', 'strip_hours', 'cure_days', 'lowest', 'highest', 'line_ids')

    @api.constrains('lowest', 'highest')
    def _check_temperature(self):
        for row in self:
            if row.highest and row.highest <= row.lowest:
                raise ValidationError(_('The highest temperature must be above the lowest one.'))


class CuringPlanLine(models.Model):
    _name = 'jakh.curing.plan.line'
    _description = 'Strength test in a curing schedule'
    _order = 'age_days, id'

    plan_id = fields.Many2one('jakh.curing.plan', required=True, ondelete='cascade', index=True)
    company_id = fields.Many2one(related='plan_id.company_id', store=True)
    name = fields.Char(string='Test', required=True, translate=True)
    age_days = fields.Float(string='Age (days)', required=True)
    needed_for = fields.Selection(NEEDED, required=True, default='record', string='When it is needed')
    minimum = fields.Float(string='Lowest strength (MPa)')
    specimens = fields.Integer(string='Specimens', default=3)
    _numbers = models.Constraint('CHECK(age_days > 0 AND minimum >= 0 AND specimens > 0)', 'Enter positive numbers.')

    @api.constrains('needed_for', 'minimum')
    def _check_minimum(self):
        for row in self:
            if row.needed_for != 'record' and not row.minimum:
                raise ValidationError(_('Give the strength that is needed. It comes from the responsible engineer.'))


class Curing(models.Model):
    _name = 'jakh.curing'
    _description = 'Curing record'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _check_company_auto = True
    _order = 'cast_at desc, id desc'

    name = fields.Char(string='Number', readonly=True, default='/')
    company_id = fields.Many2one('res.company', required=True, readonly=True, index=True)
    plan_id = fields.Many2one('jakh.curing.plan', required=True, readonly=True, ondelete='restrict', string='Curing schedule')
    workorder_id = fields.Many2one('mrp.workorder', readonly=True, ondelete='set null', index='btree_not_null', string='Operation')
    production_id = fields.Many2one('mrp.production', required=True, readonly=True, ondelete='restrict', index=True, string='Production order')
    product_id = fields.Many2one(related='production_id.product_id', store=True)
    lot_names = fields.Char(compute='_compute_lot_names', compute_sudo=True, string='Lots')
    project_id = fields.Many2one('project.project', readonly=True, ondelete='restrict', index='btree_not_null')
    tool_id = fields.Many2one('jakh.fabrication.tool', readonly=True, ondelete='restrict', index='btree_not_null', string='Mould')
    quantity = fields.Float(readonly=True, digits='Product Unit', string='Units')
    cast_at = fields.Datetime(string='Cast at', required=True)
    place = fields.Char(string='Curing place')
    strip_from = fields.Datetime(compute='_compute_times', store=True, string='May leave the mould from')
    cure_until = fields.Datetime(compute='_compute_times', store=True, string='Cure until')
    strip_hours = fields.Float(readonly=True, string='Hours in the mould')
    cure_days = fields.Float(readonly=True, string='Days of curing')
    lowest = fields.Float(readonly=True, string='Lowest temperature (°C)')
    highest = fields.Float(readonly=True, string='Highest temperature (°C)')
    instructions = fields.Text(related='plan_id.instructions')
    test_ids = fields.One2many('jakh.curing.test', 'curing_id', string='Strength tests')
    reading_ids = fields.One2many('jakh.curing.reading', 'curing_id', string='Temperature readings')
    stripped_at = fields.Datetime(readonly=True, string='Left the mould')
    stripped_by = fields.Many2one('res.users', readonly=True, string='Taken out by')
    closed_at = fields.Datetime(readonly=True, string='Closed on')
    closed_by = fields.Many2one('res.users', readonly=True, string='Closed by')
    state = fields.Selection([('curing', 'Curing'), ('failed', 'Strength too low'), ('done', 'Cured'), ('cancelled', 'Cancelled')], default='curing', required=True,
                             readonly=True, tracking=True, index=True, string='Status')
    next_test = fields.Datetime(compute='_compute_next_test', store=True, string='Next test')
    open_reason = fields.Char(compute='_compute_open_reason', string='What it waits for')
    _editable = {'cast_at', 'place', 'test_ids', 'reading_ids'}

    @api.depends('production_id.lot_producing_ids')
    def _compute_lot_names(self):
        for row in self:
            row.lot_names = ', '.join(row.production_id.lot_producing_ids.mapped('name'))

    @api.depends('cast_at', 'strip_hours', 'cure_days')
    def _compute_times(self):
        for row in self:
            row.strip_from = row.cast_at and row.cast_at + timedelta(hours=row.strip_hours)
            row.cure_until = row.cast_at and row.cast_at + timedelta(days=row.cure_days)

    @api.depends('test_ids.state', 'test_ids.due_at')
    def _compute_next_test(self):
        for row in self:
            row.next_test = min(row.test_ids.filtered(lambda test: test.state == 'waiting').mapped('due_at'), default=False)

    @api.depends('state', 'stripped_at', 'test_ids.state', 'cure_until')
    def _compute_open_reason(self):
        for row in self:
            row.open_reason = '' if row.state in ('done', 'cancelled') else row._waits_for(['strip', 'lift', 'deliver']) or (
                _('Curing ends on %s', fields.Datetime.context_timestamp(row, row.cure_until).strftime('%Y-%m-%d %H:%M')) if row.cure_until > fields.Datetime.now() else '')

    def _in_mould(self):
        return self.state in ('curing', 'failed') and not self.stripped_at and bool(self.tool_id)

    @api.model_create_multi
    def create(self, vals_list):
        if self.env.context.get('_fabrication_cure') is not _CURE:
            raise AccessError(_('A curing record starts when a casting operation is finished.'))
        return super().create(vals_list)

    def write(self, vals):
        refuse_read_only(self.env)
        lock_records(self, touch=True)
        if set(vals) - self._editable - {'message_follower_ids', 'activity_ids', 'message_ids'}:
            raise AccessError(_('This decision follows its workflow.'))
        if set(vals) & self._editable:
            require_fabrication(self.env, KEEPERS)
            if self.filtered(lambda row: row.state in ('done', 'cancelled')):
                raise UserError(_('This curing record is closed.'))
        if 'cast_at' in vals:
            if self.test_ids.filtered(lambda test: test.state != 'waiting') or self.filtered('stripped_at'):
                raise UserError(_('The casting time cannot change after a test or after the unit left its mould.'))
            if not vals['cast_at'] or fields.Datetime.to_datetime(vals['cast_at']) > fields.Datetime.now():
                raise UserError(_('Enter when the unit was cast.'))
        return super().write(vals)

    def unlink(self):
        raise UserError(_('Curing records are kept as evidence.'))

    def _set(self, **vals):
        super(Curing, self.sudo()).write(vals)

    # ------------------------------------------------------------ what is held back

    def _latest(self, needed):
        """The last attempt of every test that is needed at these moments."""
        tests = self.test_ids.filtered(lambda test: test.needed_for in needed)
        return tests - tests.previous_id

    def _waits_for(self, needed):
        """Why these moments are not reached yet, or an empty text."""
        self.ensure_one()
        for test in self._latest(needed).sorted('due_at'):
            if test.state == 'fail':
                return _('%(test)s of %(record)s is below the strength that is needed.', test=test.name, record=self.name)
            if test.state == 'waiting':
                return _('The strength test "%(test)s" of %(record)s has no result yet.', test=test.name, record=self.name)
        return ''

    @api.model
    def _of_lots(self, lots):
        """Curing records of these finished lots, also after they got new numbers."""
        orders = self.env['mrp.production'].sudo().search([('lot_producing_ids', 'in', lots.ids)])
        moves = self.env['stock.move.line'].sudo().search([('lot_id', 'in', lots.ids), ('move_id.production_id', '!=', False), ('state', '=', 'done')])
        return self.sudo().search([('production_id', 'in', (orders | moves.move_id.production_id).ids), ('state', '!=', 'cancelled')])

    @api.model
    def _require_strength(self, lots, needed):
        for row in self._of_lots(lots) if lots else self.browse():
            reason = row._waits_for(needed)
            if reason:
                raise UserError(reason)

    # ------------------------------------------------------------ steps

    def _step(self, roles, states=('curing',)):
        self.ensure_one()
        refuse_read_only(self.env)
        require_fabrication(self.env, roles)
        self.check_access('write')
        lock_records(self, touch=True)
        if self.state not in states:
            raise UserError(_('This step does not fit the current stage. Refresh the page.'))

    def action_strip(self):
        """The unit leaves its mould. The mould is free again."""
        for row in self:
            row._step(KEEPERS)
            if row.stripped_at:
                raise UserError(_('This step does not fit the current stage. Refresh the page.'))
            if row.strip_from > fields.Datetime.now():
                raise UserError(_('This unit stays in its mould until %s.', fields.Datetime.context_timestamp(row, row.strip_from).strftime('%Y-%m-%d %H:%M')))
            reason = row._waits_for(['strip'])
            if reason:
                raise UserError(reason)
            row._set(stripped_at=fields.Datetime.now(), stripped_by=self.env.uid)
        return True

    def action_close(self):
        """Curing is complete. The evidence goes to the batch, when it has none yet."""
        for row in self:
            row._step(TESTERS)
            if not row.stripped_at:
                raise UserError(_('Take the unit out of its mould first.'))
            if row.cure_until > fields.Datetime.now():
                raise UserError(_('Curing is not complete yet.'))
            reason = row._waits_for([key for key, _label in NEEDED])
            if reason:
                raise UserError(reason)
            row._set(state='done', closed_at=fields.Datetime.now(), closed_by=self.env.uid)
            row.sudo().activity_ids.unlink()
            row._give_evidence()
            self.env['jakh.audit.event']._append(row.company_id, 'curing.done', row, {
                'tests': [[test.name, test.strength, test.minimum, test.reference] for test in row.test_ids]})
        return True

    def _give_evidence(self):
        """Fill what nobody entered in the workshop record of the batch. The person at work has this right already."""
        order = self.sudo().production_id
        batch = order._fabrication_releases()[:1]
        if not batch or any(order[name] for name in order._fabrication_links()) or batch.state != 'work':
            return
        passed = self.test_ids.filtered(lambda test: test.state == 'pass').sorted('due_at')
        lifting = passed.filtered(lambda test: test.needed_for in ('strip', 'lift'))[-1:]
        cured = self.closed_at or self.cure_until <= fields.Datetime.now() and self.cure_until
        found = {'mould': self.sudo().tool_id.code, 'cast_at': self.cast_at, 'cure_at': cured,
                 'strength_ref': passed[-1:].reference, 'lift_ref': (lifting or passed[-1:]).reference}
        batch._set_change({name: value for name, value in found.items() if value and not batch[name]})

    def action_cancel(self):
        """Only for a unit that was scrapped or never cast."""
        for row in self:
            row._step(TESTERS, ('curing', 'failed'))
            left = sum(self.env['stock.quant'].sudo().search([
                ('lot_id', 'in', row.sudo().production_id.lot_producing_ids.ids), ('location_id.usage', 'in', ('internal', 'transit'))]).mapped('quantity'))
            if row.sudo().production_id.state != 'cancel' and (left > 0 or row.sudo().production_id.state != 'done'):
                raise UserError(_('Scrap these units first. Their curing record closes after that.'))
            row._set(state='cancelled', closed_at=fields.Datetime.now(), closed_by=self.env.uid)
            row.sudo().activity_ids.unlink()
        return True

    # ------------------------------------------------------------ reminders

    @api.model
    def _cron_remind(self):
        """Tests that are due within a day, units that may leave their mould, and units whose curing is over."""
        now, Check = fields.Datetime.now(), self.env['jakh.quality.check'].sudo()
        quality = lambda row: self.env['jakh.quality.point'].new({'company_id': row.company_id.id})._people()
        for test in self.env['jakh.curing.test'].search([
                ('state', '=', 'waiting'), ('curing_id.state', '=', 'curing'), ('due_at', '<=', now + timedelta(days=1))]):
            Check._remind_on(test.curing_id, quality(test.curing_id), _('Strength test: %s', test.name))
        Tool = self.env['jakh.fabrication.tool']
        for row in self.search([('state', '=', 'curing'), ('stripped_at', '=', False), ('strip_from', '<=', now)]):
            if not row._waits_for(['strip']):
                Check._remind_on(row, Tool._production_people(row.company_id), _('Take this unit out of its mould'))
        for row in self.search([('state', '=', 'curing'), ('stripped_at', '!=', False), ('cure_until', '<=', now)]):
            if not row._waits_for([key for key, _label in NEEDED]):
                Check._remind_on(row, quality(row), _('Close this curing record'))
        Tool._cron_remind()


class CuringTest(models.Model):
    _name = 'jakh.curing.test'
    _description = 'Strength test'
    _order = 'due_at, id'
    _check_company_auto = True

    curing_id = fields.Many2one('jakh.curing', required=True, readonly=True, ondelete='cascade', index=True, string='Curing record')
    company_id = fields.Many2one(related='curing_id.company_id', store=True)
    project_id = fields.Many2one(related='curing_id.project_id', store=True)
    product_id = fields.Many2one(related='curing_id.product_id', store=True)
    name = fields.Char(string='Test', required=True, readonly=True)
    needed_for = fields.Selection(NEEDED, required=True, readonly=True, string='When it is needed')
    age_days = fields.Float(string='Age (days)', readonly=True)
    minimum = fields.Float(string='Lowest strength (MPa)', readonly=True)
    specimens = fields.Integer(readonly=True)
    due_at = fields.Datetime(compute='_compute_due_at', store=True, string='Test on')
    strength = fields.Float(string='Strength (MPa)')
    reference = fields.Char(string='Laboratory report')
    file_ids = fields.Many2many('ir.attachment', 'jakh_curing_test_file_rel', 'test_id', 'attachment_id', string='Files')
    state = fields.Selection([('waiting', 'Waiting'), ('pass', 'Strong enough'), ('fail', 'Too weak')], default='waiting', required=True, readonly=True, string='Result')
    tested_by = fields.Many2one('res.users', readonly=True, string='Recorded by')
    tested_at = fields.Datetime(readonly=True, string='Recorded on')
    previous_id = fields.Many2one('jakh.curing.test', readonly=True, ondelete='restrict', string='Earlier attempt')
    _editable = {'strength', 'reference', 'file_ids'}

    @api.depends('curing_id.cast_at', 'age_days')
    def _compute_due_at(self):
        for row in self:
            row.due_at = row.curing_id.cast_at and row.curing_id.cast_at + timedelta(days=row.age_days)

    @api.model_create_multi
    def create(self, vals_list):
        if self.env.context.get('_fabrication_cure') is not _CURE:
            raise AccessError(_('Strength tests come from the curing schedule.'))
        return super().create(vals_list)

    def write(self, vals):
        refuse_read_only(self.env)
        if set(vals) - self._editable:
            raise AccessError(_('Strength tests come from the curing schedule.'))
        require_fabrication(self.env, TESTERS)
        if self.filtered(lambda row: row.state != 'waiting') or self.curing_id.filtered(lambda row: row.state in ('done', 'cancelled')):
            raise UserError(_('This result is recorded already.'))
        result = super().write(vals)
        if 'file_ids' in vals:
            claim_photos(self, 'file_ids')
        return result

    def unlink(self):
        raise UserError(_('Curing records are kept as evidence.'))

    def _set(self, **vals):
        super(CuringTest, self.sudo()).write(vals)

    def action_record(self):
        """Compare the result with the strength that the engineer asked for."""
        for row in self:
            refuse_read_only(self.env)
            require_fabrication(self.env, TESTERS)
            row.check_access('write')
            curing = row.curing_id
            lock_records(curing.sudo(), touch=True)
            if row.state != 'waiting' or curing.state not in ('curing', 'failed'):
                raise UserError(_('This result is recorded already.'))
            if row.strength <= 0 or not (row.reference or '').strip():
                raise UserError(_('Enter the strength and the laboratory report.'))
            good = row.strength >= row.minimum
            row._set(state='pass' if good else 'fail', tested_by=self.env.uid, tested_at=fields.Datetime.now())
            broken = (curing.test_ids - curing.test_ids.previous_id).filtered(lambda test: test.state == 'fail')
            curing._set(state='failed' if broken else 'curing')
            # The reminder keeps the language it was written in, which is often not the language of the person who records.
            texts = {self.with_context(lang=code).env._('Strength test: %s', row.name) for code, _name in self.env['res.lang'].get_installed()}
            curing.sudo().activity_ids.filtered(lambda activity: activity.summary in texts).unlink()
            self.env['jakh.audit.event']._append(row.company_id, 'curing.' + row.state, curing, {
                'test': row.name, 'strength': row.strength, 'minimum': row.minimum, 'reference': row.reference})
        return True

    def action_repeat(self):
        """Another test after a weak result. The weak result stays on record."""
        self.ensure_one()
        refuse_read_only(self.env)
        require_fabrication(self.env, TESTERS)
        self.check_access('write')
        lock_records(self.curing_id.sudo(), touch=True)
        if self.state != 'fail' or self.curing_id.state not in ('curing', 'failed') or self.search_count([('previous_id', '=', self.id)]):
            raise UserError(_('Only a weak result is tested again, once.'))
        age = (fields.Datetime.now() - self.curing_id.cast_at).total_seconds() / 86400
        self.sudo().with_context(_fabrication_cure=_CURE).create({
            'curing_id': self.curing_id.id, 'name': self.name, 'needed_for': self.needed_for, 'age_days': max(age, self.age_days),
            'minimum': self.minimum, 'specimens': self.specimens, 'previous_id': self.id})
        if not (self.curing_id.test_ids - self.curing_id.test_ids.previous_id).filtered(lambda test: test.state == 'fail'):
            self.curing_id._set(state='curing')
        return True


class CuringReading(models.Model):
    _name = 'jakh.curing.reading'
    _description = 'Curing temperature'
    _order = 'at desc, id desc'

    curing_id = fields.Many2one('jakh.curing', required=True, ondelete='cascade', index=True)
    company_id = fields.Many2one(related='curing_id.company_id', store=True)
    at = fields.Datetime(string='Read at', required=True, default=fields.Datetime.now)
    temperature = fields.Float(string='Temperature (°C)', required=True)
    outside = fields.Boolean(compute='_compute_outside', store=True, string='Outside the limits')
    note = fields.Char(string='Remarks')

    @api.depends('temperature', 'curing_id.lowest', 'curing_id.highest')
    def _compute_outside(self):
        for row in self:
            low, high = row.curing_id.lowest, row.curing_id.highest
            row.outside = bool(high and not low <= row.temperature <= high)

    def _check_open(self):
        refuse_read_only(self.env)
        if not self.env.user.has_group('mrp.group_mrp_user') and not self.env.user.has_group(PRODUCTION):
            require_fabrication(self.env, KEEPERS)
        if self.sudo().curing_id.filtered(lambda row: row.state in ('done', 'cancelled')):
            raise UserError(_('This curing record is closed.'))

    @api.model_create_multi
    def create(self, vals_list):
        rows = super().create(vals_list)
        rows._check_open()
        if rows.filtered(lambda row: row.at > fields.Datetime.now() + timedelta(minutes=5)):
            raise UserError(_('Enter when the temperature was read.'))
        return rows

    def write(self, vals):
        self._check_open()
        return super().write(vals)

    def unlink(self):
        self._check_open()
        return super().unlink()


class CuringOperation(models.Model):
    _inherit = 'mrp.routing.workcenter'

    curing_plan_id = fields.Many2one('jakh.curing.plan', string='Curing schedule', check_company=True, ondelete='restrict',
                                     help='A curing record starts when this operation is finished.')


class CuringWorkOrder(models.Model):
    _inherit = 'mrp.workorder'

    curing_ids = fields.One2many('jakh.curing', 'workorder_id', readonly=True, string='Curing records')

    def _start_curing(self, units):
        plan = self.sudo().operation_id.curing_plan_id
        if not plan:
            return
        work, order = self.sudo(), self.sudo().production_id
        now = fields.Datetime.now()
        row = self.env['jakh.curing'].sudo().with_context(_fabrication_cure=_CURE, mail_create_nosubscribe=True).create({
            'name': self.env['ir.sequence'].sudo().next_by_code('jakh.curing') or '/', 'company_id': order.company_id.id, 'plan_id': plan.id,
            'workorder_id': work.id, 'production_id': order.id, 'project_id': order._quality_project().id, 'tool_id': work.tool_id.id, 'quantity': units,
            'cast_at': now, 'strip_hours': plan.strip_hours, 'cure_days': plan.cure_days, 'lowest': plan.lowest, 'highest': plan.highest,
            'test_ids': [Command.create({
                'name': line.name, 'needed_for': line.needed_for, 'age_days': line.age_days, 'minimum': line.minimum, 'specimens': line.specimens})
                for line in plan.line_ids]})
        if not work.tool_id and not plan.strip_hours:
            row._set(stripped_at=now, stripped_by=self.env.uid)


class CuredInspection(models.Model):
    _inherit = 'jakh.fabrication.release'

    def _require_evidence(self, holder, lots):
        """A lot passes only with the strength that it needs for lifting."""
        Curing, cured = self.env['jakh.curing'], self._origins(lots) | lots
        Curing._require_strength(cured, ['strip', 'lift'])
        # What the curing record knows is not typed again. Tests for the record, such as 28 days, may still be open.
        for row in Curing._of_lots(cured) if cured else Curing:
            row._give_evidence()
        return super()._require_evidence(holder, lots)


class CuredCheck(models.Model):
    _inherit = 'jakh.quality.check'

    def _check_answers(self):
        super()._check_answers()
        if self.stage == 'finished' and self.uom_id.compare(self.rejected_quantity, self.quantity) < 0:
            self.env['jakh.curing']._require_strength(self.lot_id, ['strip', 'lift'])


class CuredMoveLine(models.Model):
    _inherit = 'stock.move.line'

    def _action_done(self):
        """A unit leaves for a customer or a site only with the strength that it needs."""
        leaving = self.filtered(lambda line: line.lot_id and line.quantity > 0 and line.location_id.usage == 'internal' and not line.move_id.is_scrap
                                and (line.location_dest_id.usage == 'customer' or line.move_id.jakh_material_request_id and line.location_dest_id.usage == 'inventory'))
        if leaving:
            self.env['jakh.curing']._require_strength(leaving.lot_id, ['strip', 'lift', 'deliver'])
        return super()._action_done()
