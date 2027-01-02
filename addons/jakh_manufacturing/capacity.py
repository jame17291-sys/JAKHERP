"""Workshop capacity: shifts, stoppages, moved work and the weekly load.

Shifts are the working hours of each work centre. A stoppage uses Odoo's own blocking reason and an
absence on the work centre, so planning, starting and the load report all read the same facts.
"""
from datetime import timedelta
from zoneinfo import ZoneInfo
from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools.date_utils import localized, sum_intervals
from odoo.tools.intervals import Intervals
from odoo.addons.jakh_operations.models.procurement import lock_records, refuse_read_only
from .access import authorise, require_fabrication

_RELOAD = dict(type='ir.actions.client', tag='reload')


class WorkCentre(models.Model):
    _inherit = 'mrp.workcenter'

    def _open_stoppage(self):
        return self.env['jakh.fabrication.stoppage'].sudo().search(
            [('workcenter_id', 'in', self.ids), ('ended_on', '=', False)])

    def unblock(self):
        """Odoo's own button ends the stoppage as well, so the two never disagree."""
        stoppage = self._open_stoppage()
        return stoppage.with_env(self.env).action_end() if stoppage else super().unblock()

    def _working_intervals(self, start, end):
        """(open hours, open hours without absences) between two aware datetimes."""
        self.ensure_one()
        resource = self.sudo().resource_id
        calendar, zones = self.sudo().resource_calendar_id, resource._get_resources_per_tz()
        return tuple(calendar._work_intervals_batch(start, end, resources_per_tz=zones, compute_leaves=leaves)[resource.id]
                     for leaves in (False, True))

    def _open_and_planned(self, booked, start, end):
        """(open hours, planned hours) of these booked operations between two aware datetimes."""
        (every, free), planned = self._working_intervals(start, end), 0
        for op in booked:
            begin, finish = localized(op.date_start), localized(op.date_finished)
            slot = Intervals([(max(start, begin), min(end, finish), op)])
            # Work still booked inside a stoppage keeps its hours. Overtime has no open hour at all and counts at its
            # full length; a day without open hours that an operation only passes over, a weekend, counts nothing.
            hours = sum_intervals(slot & free) or sum_intervals(slot & every)
            if slot and not hours and not ((begin < start or finish > end) and self._working_intervals(begin, finish)[0]):
                hours = sum_intervals(slot)
            planned += hours
        return sum_intervals(free), planned


class Operation(models.Model):
    _inherit = 'mrp.workorder'

    def button_start(self, raise_on_invalid_state=False):
        centres = self.workcenter_id.sudo()
        if self.production_id.sudo().filtered(lambda order: order._controlled()):
            lock_records(centres.sorted('id'), touch=True)  # A stoppage reported at this moment wins.
        stopped = centres._open_stoppage()
        if stopped:
            raise UserError(_('%s is stopped. End the stoppage before work starts.', stopped[0].workcenter_id.display_name))
        return super().button_start(raise_on_invalid_state=raise_on_invalid_state)

    def _minutes_left(self):
        self.ensure_one()
        return max(self.duration_expected - self.duration, 0) if self.state == 'progress' else self.duration_expected

    def _slot_lost(self):
        """Booked operations whose slot no longer holds their work, because of an absence or a pause.

        Overtime that a planner booked by hand outside the shifts is left alone.
        """
        now, lost = fields.Datetime.now(), self.browse()
        for op in self:
            if not op.leave_id or not op.date_finished or op.time_ids.filtered(lambda time: not time.date_end):
                continue
            started, needed = op.state == 'progress', op._minutes_left()
            if started and needed and op.date_finished <= now:
                lost |= op
                continue
            start = max(op.date_start, now) if started else op.date_start
            if start >= op.date_finished:
                continue
            every, free = op.workcenter_id._working_intervals(localized(start), localized(op.date_finished))
            hours = sum_intervals(free)
            if sum_intervals(every) - hours > 1 / 60 and hours * 60 + 1 < needed:
                lost |= op
        return lost

    def _may_run_at(self):
        """The work centre of the approved operation, and the alternatives kept on it."""
        self.ensure_one()
        planned = self.operation_id.workcenter_id | self.workcenter_id
        return planned | planned.alternative_workcenter_ids

    def _earlier_finish(self):
        """When the operations that come before this one are planned to be finished."""
        return max(self.blocked_by_workorder_ids.filtered(
            lambda row: row.state not in ('done', 'cancel') and row.date_finished).mapped('date_finished'), default=None)

    def _book(self, earliest, centres=None):
        """Move one operation to the first clear slot after the given time. Recorded hours stay as they are."""
        self.ensure_one()
        started, best = self.state == 'progress', None
        own = self.workcenter_id
        self.leave_id.unlink()
        for centre in centres or (own if started else own | own.alternative_workcenter_ids):
            expected = self.duration_expected if centre == own else self._get_duration_expected(alternative_workcenter=centre)
            begin, end = centre._get_first_available_slot(earliest, self._minutes_left() if started else expected)
            if begin and (not best or end < best[1]):
                best = begin, end, centre, expected
        if not best:
            raise UserError(_('No clear slot was found. The previous booking was kept.'))
        begin, end, centre, expected = best
        self.write(dict(date_start=begin, date_finished=end, workcenter_id=centre.id, duration_expected=expected,
                        leave_id=[fields.Command.create(dict(
                            name=self.display_name, calendar_id=centre.resource_calendar_id.id, date_from=begin, date_to=end,
                            resource_id=centre.resource_id.id, count_as='working_time'))]))


class PlannedOrder(models.Model):
    _inherit = 'mrp.production'

    def _follow(self, ready, moving):
        """Operations in their order: the moving ones, and every later one that would start before the one before it ends."""
        self.ensure_one()
        earliest = max(fields.Datetime.now(), ready)
        ops = self.workorder_ids.filtered(lambda row: row.state in ('ready', 'blocked', 'progress'))
        for op in ops.sorted(lambda row: (row.sequence, row.id)):
            start = max(earliest, op._earlier_finish() or earliest)
            # A running operation keeps its place. An unplanned one waits until its order is planned.
            if op in moving or op.leave_id and op.state != 'progress' and op.date_start < start:
                op._book(start)

    def _plan_from(self, moment):
        """Give every operation of this confirmed order a slot, not earlier than the given time."""
        self.ensure_one()
        self.date_start = max(fields.Datetime.now(), moment)
        self.with_context(workcenter_to_plan_on=False).button_plan(as_soon_as_possible=False)


class PlannedRelease(models.Model):
    _inherit = 'jakh.fabrication.release'

    interrupted = fields.Integer(compute='_interruptions', compute_sudo=True, string='Interrupted operations')

    def _interruptions(self):
        for row in self:
            row.interrupted = len(row._open_operations()._slot_lost())

    def _open_operations(self):
        return self._open_orders().workorder_ids.filtered(lambda op: op.state in ('ready', 'blocked', 'progress'))

    def _by_level(self, orders):
        """Sub-assemblies first, then whatever uses them."""
        return orders.sorted(lambda order: (len(order.bom_id._fabrication_levels()) if order.bom_id else 0, order.id))

    def _parts_ready(self, order):
        """When the sub-assemblies of this order are planned to be finished."""
        made = order.bom_id.bom_line_ids.fabrication_bom_id
        finishes = self._open_orders().filtered(lambda row: row.bom_id in made).workorder_ids.filtered(
            lambda op: op.state not in ('done', 'cancel') and op.date_finished).mapped('date_finished')
        return max(finishes, default=fields.Datetime.now())

    def action_schedule(self):
        self = authorise(self, ['group_manager', 'group_production'])  # noqa: PLW0642
        self._check_stage(self._open_stage())
        orders = self._open_orders().filtered(lambda order: order.state == 'confirmed' and not order.is_planned)
        if orders:
            self._lock_capacity(orders)
        for order in self._by_level(orders):
            order._plan_from(self._parts_ready(order))
        return dict(_RELOAD)

    def _reflow(self, moving):
        """Book these operations again, sub-assemblies first, and whatever can then no longer keep its slot."""
        ops = self._open_operations()
        for order in self._by_level(self._open_orders()):
            order._follow(self._parts_ready(order), moving & ops)

    def action_reschedule(self):
        """Move the operations that lost their slot, and whatever follows them. Finished work and hours stay."""
        self = authorise(self, ['group_manager', 'group_production'])  # noqa: PLW0642
        self._check_stage(self._open_stage())
        self._lock_capacity(self._open_orders())
        ops = self._open_operations()
        moving = self._downtime_operations() | ops._slot_lost() | ops.filtered('has_conflicts')
        if moving:
            with self.env.cr.savepoint():
                self._reflow(moving)
                self.invalidate_recordset()
                if self._downtime_operations() | self._open_operations().filtered('has_conflicts'):
                    raise UserError(_('No clear slot was found. The previous booking was kept.'))
        self.invalidate_recordset(['blocked_starts', 'interrupted', 'scheduled_end', 'conflicts', 'schedule_risk'])
        return dict(_RELOAD)


class Stoppage(models.Model):
    _name = 'jakh.fabrication.stoppage'
    _description = 'Work centre stoppage'
    _rec_name = 'workcenter_id'
    _order = 'started_on desc, id desc'
    _check_company_auto = True

    workcenter_id = fields.Many2one('mrp.workcenter', required=True, check_company=True, ondelete='restrict', index=True,
                                    string='Work centre')
    company_id = fields.Many2one(related='workcenter_id.company_id', store=True)
    loss_id = fields.Many2one('mrp.workcenter.productivity.loss', required=True, ondelete='restrict', string='Reason',
                              domain=[('manual', '=', True), ('loss_type', 'in', ('availability', 'quality'))])
    note = fields.Char(required=True, string='What happened')
    expected_end = fields.Datetime(required=True, string='Expected back')
    started_on = fields.Datetime(readonly=True, required=True, default=fields.Datetime.now, string='Stopped at')
    ended_on = fields.Datetime(readonly=True, string='Back at work')
    reported_by = fields.Many2one('res.users', readonly=True, required=True, default=lambda self: self.env.uid, string='Reported by')
    ended_by = fields.Many2one('res.users', readonly=True, string='Ended by')
    timer_id = fields.Many2one('mrp.workcenter.productivity', readonly=True, ondelete='restrict', string='Downtime record')
    leave_id = fields.Many2one('resource.calendar.leaves', readonly=True, ondelete='restrict', string='Calendar entry')
    affected = fields.Many2many('jakh.fabrication.release', compute='_affected', string='Batches to move')
    _open = models.UniqueIndex('(workcenter_id) WHERE ended_on IS NULL', 'This work centre is already stopped.')

    @api.depends_context('uid')
    @api.depends('ended_on', 'expected_end')
    def _affected(self):
        """Only batches the reader may open. Others are never counted or named."""
        if not self.env['jakh.fabrication.release'].has_access('read'):
            self.affected = False
            return
        for row in self:
            ops = self.env['mrp.workorder'].sudo().search([
                ('workcenter_id', '=', row.workcenter_id.id), ('state', 'in', ('ready', 'blocked', 'progress')),
                ('leave_id', '!=', False)])
            groups = ops._slot_lost().production_id.production_group_id
            row.affected = self.env['jakh.fabrication.release'].search([
                ('production_id.production_group_id', 'in', groups.ids), ('state', 'in', ('work', 'released')),
                ('accepted_by', '=', False)]) if groups else False

    @api.model_create_multi
    def create(self, vals_list):
        refuse_read_only(self.env)
        if not self.env.user.has_group('mrp.group_mrp_user'):
            require_fabrication(self.env, ['group_manager', 'group_production'])
        allowed = {'workcenter_id', 'loss_id', 'note', 'expected_end'}
        if any(set(vals) - allowed for vals in vals_list) or any(
                'default_' + name in self.env.context for name in set(self._fields) - allowed):
            raise AccessError(_('Stoppage times and names are recorded by the system.'))
        centres = self.env['mrp.workcenter'].browse(sorted({vals['workcenter_id'] for vals in vals_list if vals.get('workcenter_id')}))
        centres.check_access('read')
        lock_records(centres.sudo(), touch=True)
        if centres._open_stoppage():
            raise UserError(_('This work centre is already stopped.'))
        rows = super().create(vals_list)
        for row in rows:
            loss = row.loss_id.sudo()
            if (not (row.note or '').strip() or not loss.manual or loss.loss_type not in ('availability', 'quality')
                    or row.expected_end <= row.started_on):
                raise UserError(_('Give a stoppage reason, what happened and a later time when work can go on.'))
            centre = row.workcenter_id.sudo()
            centre.order_ids.end_all()
            timer = self.env['mrp.workcenter.productivity'].sudo().create(dict(
                workcenter_id=centre.id, company_id=(centre.company_id or self.env.company).id, loss_id=loss.id,
                description=row.note, date_start=row.started_on, user_id=self.env.uid))
            leave = self.env['resource.calendar.leaves'].sudo().create(dict(
                name=loss.name, resource_id=centre.resource_id.id, calendar_id=centre.resource_calendar_id.id,
                company_id=(centre.company_id or self.env.company).id,
                date_from=row.started_on, date_to=row.expected_end, count_as='absence'))
            super(Stoppage, row.sudo()).write(dict(timer_id=timer.id, leave_id=leave.id))
        return rows

    def write(self, vals):
        """Only the expected return can move while the work centre is stopped."""
        for row in self:
            authorise(row, ['group_manager', 'group_production'])
            lock_records(row.workcenter_id.sudo(), touch=True)
            lock_records(row.sudo(), touch=True)
            end = fields.Datetime.to_datetime(vals.get('expected_end'))
            if set(vals) != {'expected_end'} or row.ended_on or not end or end <= max(row.started_on, fields.Datetime.now()):
                raise UserError(_('Only a later expected return can be entered while work is stopped.'))
            row.sudo().leave_id.date_to = end
        return super().write(vals)

    def unlink(self):
        raise AccessError(_('Stoppages are kept as history.'))

    def action_end(self):
        row = authorise(self, ['group_manager', 'group_production'])
        lock_records(row.workcenter_id, touch=True)
        lock_records(row, touch=True)
        if row.ended_on:
            raise UserError(_('This stoppage has already ended.'))
        now = max(fields.Datetime.now(), fields.Datetime.add(row.started_on, seconds=1))
        super(Stoppage, row).write(dict(ended_on=now, ended_by=self.env.uid))
        row._close_downtime(now)
        return True

    def _close_downtime(self, end):
        """Downtime is counted in the hours in which the centre could work. The absence that this stoppage put in the
        calendar would leave none of them, so it steps aside while its own hours are counted."""
        self.ensure_one()
        self.leave_id.date_to = self.started_on
        self.timer_id.date_end = end
        self.timer_id.flush_recordset(['duration'])
        self.leave_id.date_to = end

    def action_move(self):
        """Move the work of every batch the caller may change."""
        self.ensure_one()
        require_fabrication(self.env, ['group_manager', 'group_production'])
        if not self.affected:
            raise UserError(_('No planned operation has to move.'))
        for batch in self.affected:
            batch.action_reschedule()
        self.invalidate_recordset(['affected'])
        return dict(_RELOAD)


class Load(models.TransientModel):
    """Hours per work centre and week. It names no order, project or person."""
    _name = 'jakh.fabrication.load'
    _description = 'Workshop capacity'
    _rec_name = 'workcenter_id'
    _order = 'workcenter_id, week'

    workcenter_id = fields.Many2one('mrp.workcenter', readonly=True, ondelete='cascade', string='Work centre')
    company_id = fields.Many2one('res.company', readonly=True)
    week = fields.Date(readonly=True, string='Week from')
    available = fields.Float(readonly=True, string='Open hours')
    planned = fields.Float(readonly=True, string='Planned hours')
    free = fields.Float(readonly=True, string='Free hours')
    waiting = fields.Float(readonly=True, string='Hours without a slot')
    load = fields.Float(readonly=True, aggregator='avg', string='Load (%)')
    overbooked = fields.Boolean(readonly=True, string='Over capacity')
    stopped = fields.Boolean(readonly=True, string='Stopped now')

    @api.model_create_multi
    def create(self, vals_list):
        raise AccessError(_('Open the capacity report from its menu.'))

    @api.model
    def action_open(self, weeks=8):
        require_fabrication(self.env, ['group_manager', 'group_planner', 'group_production'])
        centres = self.env['mrp.workcenter'].sudo().search([('company_id', 'in', (False, self.env.company.id))])
        values = [vals for centre in centres for vals in self._centre_weeks(centre, weeks)]
        rows = super(Load, self.sudo()).create(values).ids  # The rows still belong to the caller.
        return dict(type='ir.actions.act_window', name=_('Workshop capacity'), res_model=self._name,
                    view_mode='list,pivot,graph', domain=[('id', 'in', rows)], context={'search_default_centre': 1})

    def _centre_weeks(self, centre, weeks):
        now = localized(fields.Datetime.now()).astimezone(
            ZoneInfo(centre.resource_id.tz or self.env.company.tz or 'UTC'))
        monday = (now - timedelta(days=now.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
        ops = self.env['mrp.workorder'].sudo().search([
            ('workcenter_id', '=', centre.id), ('state', 'in', ('ready', 'blocked', 'progress')),
            ('production_state', 'in', ('confirmed', 'progress', 'to_close'))])
        booked, waiting = ops.filtered('leave_id'), sum(op._minutes_left() for op in ops if not op.leave_id) / 60
        for index in range(weeks):
            week = monday + timedelta(days=7 * index)
            available, planned = centre._open_and_planned(booked, max(now, week), week + timedelta(days=7))
            yield dict(
                workcenter_id=centre.id, company_id=self.env.company.id, week=week.date(), available=available, planned=planned,
                free=max(0, available - planned), waiting=0 if index else waiting,
                load=100 * planned / available if available else 100 if planned else 0,
                overbooked=planned > available + 1 / 60, stopped=not index and bool(centre._open_stoppage()))


class DemoCalendar(models.AbstractModel):
    _inherit = 'jakh.demo.calendar'

    @api.model
    def _open_items(self):
        """A planned operation keeps its booking: the calendar entry moves with the operation."""
        items = super()._open_items()
        booked = self.env['mrp.workorder'].sudo().search([('state', 'not in', ('done', 'cancel')), ('leave_id', '!=', False)]).leave_id
        return {**items, **{(booked._name, name): booked for name in ('date_from', 'date_to')}}
