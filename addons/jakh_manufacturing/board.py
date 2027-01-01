"""The planning board: which operation runs at which work centre, on which day (1 January 2027).

It books nothing in a new way. A move uses the same free slots, shifts, stoppages and locks as "Plan operations" and "Move affected
work", and whatever can then no longer keep its time follows by itself. Orders of a project that the reader may not open are shown
as taken time, without a name.
"""
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from odoo import _, api, fields, models
from odoo.exceptions import UserError
from odoo.tools.date_utils import localized
from odoo.tools.misc import format_date, format_datetime
from odoo.addons.jakh_operations.models.procurement import lock_records, refuse_read_only
from .access import PRODUCTION, authorise, require_fabrication
from .workboard import DESK_OF_GROUP, DESKS

PLANNERS = ['group_manager', 'group_production']
READERS = [*PLANNERS, 'group_planner']
OPEN, RUNNING = ('ready', 'blocked', 'progress'), ('confirmed', 'progress', 'to_close')
LENGTHS = (7, 14)


class PlanningBoard(models.AbstractModel):
    _name = 'jakh.workshop.board'
    _description = 'Planning board'

    @api.model
    def _zone(self):
        return ZoneInfo(self.env.company.tz or self.env.user.tz or 'UTC')

    @api.model
    def _midnight(self, day):
        return datetime.combine(day, time(), self._zone())

    @api.model
    def _stored(self, moment):
        return moment.astimezone(ZoneInfo('UTC')).replace(tzinfo=None)

    @api.model
    def _today(self):
        return localized(fields.Datetime.now()).astimezone(self._zone()).date()

    @api.model
    def _centres(self):
        return self.env['mrp.workcenter'].sudo().search([('company_id', 'in', (False, self.env.company.id))])

    @api.model
    def _operations(self, *more):
        return self.env['mrp.workorder'].sudo().search([
            ('company_id', '=', self.env.company.id), ('state', 'in', OPEN), ('production_state', 'in', RUNNING), *more],
            order='date_start, production_id, sequence, id')

    @api.model
    def _named(self, orders):
        """The orders whose project the reader may open. An order without a project belongs to the workshop."""
        projects = {order.id: order._quality_project() for order in orders}
        wanted = self.env['project.project'].union(projects.values())
        allowed = set(self.env['project.project'].with_context(active_test=False).search([('id', 'in', wanted.ids)]).ids)
        return orders.filtered(lambda order: not projects[order.id] or projects[order.id].id in allowed)

    @api.model
    def _needed(self, order):
        """The day the units are needed: on site for a batch, else the deadline of the order."""
        batch = order._fabrication_releases()[:1]
        if batch.promised:
            return batch.promised
        return localized(order.date_deadline).astimezone(self._zone()).date() if order.date_deadline else False

    @api.model
    def _may_plan(self):
        try:
            refuse_read_only(self.env)
            require_fabrication(self.env, PLANNERS)
        except UserError:  # AccessError is one of them.
            return False
        return True

    # ------------------------------------------------------------------ reading

    @api.model
    def get_board(self, start=False, days=7):
        """Everything the board shows from one day on: the work centres by day, their operations, and the orders without a slot."""
        require_fabrication(self.env, READERS)
        days = days if days in LENGTHS else LENGTHS[0]
        first = fields.Date.to_date(start) or self._today()
        begin, end = self._midnight(first), self._midnight(first + timedelta(days=days))
        centres, operations = self._centres(), self._operations()
        booked = operations.filtered(lambda op: op.leave_id and op.date_start and op.date_finished)
        named = self._named(operations.production_id)
        shown = booked.filtered(lambda op: localized(op.date_finished) > begin and localized(op.date_start) < end)
        lost = self._without_time(booked)
        may_plan = self._may_plan()
        return {
            'start': fields.Date.to_string(first), 'today': fields.Date.to_string(self._today()), 'days': self._days(first, days),
            'centres': [self._centre(centre, booked.filtered(lambda op, centre=centre: op.workcenter_id == centre), first, days)
                        for centre in centres],
            'jobs': [self._job(op, op.production_id in named, op in lost, first, days, may_plan) for op in shown],
            'waiting': self._waiting((operations - booked).production_id, named, may_plan), 'can_plan': may_plan,
            'moved': len(lost),
        }

    @api.model
    def _without_time(self, booked):
        """Operations whose slot was lost to a stoppage or an overlap. Running work keeps its place, so it never waits for a new one."""
        return (booked._slot_lost() | booked.filtered('has_conflicts')).filtered(lambda op: op.state != 'progress')

    @api.model
    def _days(self, first, days):
        return [{'date': fields.Date.to_string(day), 'name': format_date(self.env, day, date_format='EEE d MMM')}
                for day in (first + timedelta(days=index) for index in range(days))]

    @api.model
    def _centre(self, centre, booked, first, days):
        now, cells = localized(fields.Datetime.now()), []
        for index in range(days):
            begin = self._midnight(first + timedelta(days=index))
            end = self._midnight(first + timedelta(days=index + 1))
            hours, planned = centre._open_and_planned(booked, max(now, begin), end) if end > now else (0, 0)
            cells.append({'open': round(hours, 1), 'planned': round(planned, 1), 'past': end <= now, 'today': begin <= now < end, 'over': planned > hours + 1 / 60})
        stopped = centre._open_stoppage()
        return {'id': centre.id, 'name': centre.display_name, 'cells': cells,
                'stopped': _('Stopped until %s', self._moment(stopped.expected_end)) if stopped else ''}

    @api.model
    def _moment(self, value):
        return format_datetime(self.env, value, tz=self._zone().key, dt_format='EEE d MMM, HH:mm') if value else ''

    @api.model
    def _job(self, op, named, lost, first, days, may_plan):
        begin, finish = (localized(moment).astimezone(self._zone()) for moment in (op.date_start, op.date_finished))
        # An operation that ends at midnight does not touch the next day.
        last = (finish - timedelta(seconds=1)).date()
        job = {
            'id': op.id, 'centre': op.workcenter_id.id, 'from': max((begin.date() - first).days, 0), 'to': min((last - first).days, days - 1),
            'earlier': begin.date() < first, 'running': op.state == 'progress', 'starts': self._moment(op.date_start),
            'ends': self._moment(op.date_finished), 'hours': round(op._minutes_left() / 60, 1), 'named': named, 'movable': False,
        }
        if not named:
            return dict(job, name=_('Other work'))
        needed = self._needed(op.production_id)
        return dict(job, **self._order_facts(op.production_id, needed), **{
            'name': op.name, 'movable': may_plan and op.state != 'progress', 'clash': lost,
            'late': bool(needed and last > needed),
            'centres': [{'id': centre.id, 'name': centre.display_name} for centre in op._may_run_at()],
            'day': fields.Date.to_string(begin.date()),
        })

    @api.model
    def _order_facts(self, order, needed):
        batch = order._fabrication_releases()[:1]
        return {
            'order': order.name, 'order_id': order.id, 'product': order.product_id.display_name, 'quantity': order.product_qty,
            'uom': order.uom_id.name, 'project': order._quality_project().display_name or '', 'mark': batch.mark or '',
            'needed': format_date(self.env, needed, date_format='d MMM') if needed else '',
        }

    @api.model
    def _waiting(self, orders, named, may_plan):
        rows = []
        for order in orders & named:
            ops = order.workorder_ids.filtered(lambda op: op.state in OPEN and not op.leave_id)
            needed = self._needed(order)
            rows.append((needed or fields.Date.to_date('9999-12-31'), order.id, dict(
                self._order_facts(order, needed), operations=len(ops), hours=round(sum(ops.mapped('duration_expected')) / 60, 1),
                late=bool(needed and needed < self._today()), movable=may_plan)))
        return [row for _needed, _id, row in sorted(rows, key=lambda row: row[:2])]

    # ------------------------------------------------------------------ planning

    @api.model
    def _open_to_plan(self, order):
        """Check the person, then return the batch (if any) for the workflow's own reading and writing."""
        refuse_read_only(self.env)
        require_fabrication(self.env, PLANNERS)
        order = order.sudo()
        if not order.exists() or order.company_id != self.env.company or not self._named(order):
            raise UserError(_('This order is not open to you. Refresh the board.'))
        if order.state not in RUNNING:
            raise UserError(_('This order is not in production any more. Refresh the board.'))
        batch = order._fabrication_releases()[:1]
        if batch:
            batch = authorise(batch.with_env(self.env), PLANNERS)
            batch._check_stage(batch._open_stage())
            batch._lock_capacity(batch._open_orders())
        else:
            self.env['jakh.fabrication.release'].sudo()._lock_capacity(order)
        return batch

    @api.model
    def _moment_from(self, day):
        day = fields.Date.to_date(day)
        if not day or day < self._today():
            raise UserError(_('Choose today or a later day.'))
        return max(fields.Datetime.now(), self._stored(self._midnight(day)))

    @api.model
    def plan_order(self, order_id, day):
        """Give every operation of an order its first free time from this day on."""
        order = self.env['mrp.production'].sudo().browse(order_id)
        self._give_time(order, self._moment_from(day))
        ops = order.workorder_ids.filtered('leave_id')
        return _('%(order)s is planned from %(start)s to %(end)s.', order=order.name,
                 start=self._moment(min(ops.mapped('date_start'))), end=self._moment(max(ops.mapped('date_finished'))))

    @api.model
    def _give_time(self, order, moment):
        batch = self._open_to_plan(order)
        if order.is_planned:
            raise UserError(_('This order is planned already. Refresh the board.'))
        order._plan_from(max(moment, batch._parts_ready(order)) if batch else moment)

    @api.model
    def plan_waiting(self):
        """Give every waiting order the first free time, the earliest needed first and sub-assemblies before what uses them."""
        refuse_read_only(self.env)
        require_fabrication(self.env, PLANNERS)
        operations = self._operations()
        orders = operations.filtered(lambda op: not op.leave_id).production_id
        orders = self._named(orders).filtered(lambda order: not order.is_planned)
        last = fields.Date.to_date('9999-12-31')
        needed = {order.id: self._needed(order) or last for order in orders}
        levels = {order.id: len(order.bom_id._fabrication_levels()) if order.bom_id else 0 for order in orders}
        planned = 0
        for order in orders.sorted(lambda order: (needed[order.id], levels[order.id], order.id)):
            with self.env.cr.savepoint():
                self._give_time(order, fields.Datetime.now())
            planned += 1
        return _('Orders that have a time now: %s', planned)

    @api.model
    def move_operation(self, operation_id, centre_id, day):
        """Move one operation to the first free time of a work centre from this day on. What follows it moves along."""
        op = self.env['mrp.workorder'].sudo().browse(operation_id)
        order = op.exists().production_id
        batch, moment = self._open_to_plan(order), self._moment_from(day)
        if op.state == 'progress':
            raise UserError(_('%s is running. It keeps its place.', op.name))
        if op.state not in OPEN or not op.leave_id:
            raise UserError(_('This operation is no longer on the board. Refresh the board.'))
        centre = self._centres().filtered(lambda row: row.id == centre_id)
        if not centre or centre not in op._may_run_at():
            raise UserError(_('%(operation)s can run at %(centres)s. To allow another work centre, add it as an alternative on the work centre.',
                              operation=op.name, centres=', '.join(op._may_run_at().mapped('display_name'))))
        ready = max(filter(None, (op._earlier_finish(), batch._parts_ready(order) if batch else None)), default=moment)
        if ready > moment:
            # The same day is fine: the operation then starts after the work it waits for.
            if self._midnight(fields.Date.to_date(day) + timedelta(days=1)) <= localized(ready):
                raise UserError(_('%(operation)s waits for earlier work, which is planned until %(time)s. Choose that day or a later one, or move the earlier work first.',
                                  operation=op.name, time=self._moment(ready)))
            moment = ready
        with self.env.cr.savepoint():
            op._book(moment, centre)
            if batch:
                batch._reflow(op.browse())
            else:
                order._follow(fields.Datetime.now(), op.browse())
        return _('%(operation)s starts on %(time)s at %(centre)s.', operation=op.name, time=self._moment(op.date_start),
                 centre=op.workcenter_id.display_name)

    @api.model
    def take_off(self, order_id):
        """Take an order that has not started off the plan. It waits for a new day."""
        order = self.env['mrp.production'].sudo().browse(order_id)
        self._open_to_plan(order)
        if order.workorder_ids.filtered(lambda op: op.state in ('progress', 'done')):
            raise UserError(_('Work on %s has started. Move the operations that are left instead.', order.name))
        order.workorder_ids.action_unplan()
        return _('%s is off the plan and waits for a new day.', order.name)

    @api.model
    def move_lost(self):
        """Find a new time for every operation whose slot was lost to a stoppage or an overlap."""
        refuse_read_only(self.env)
        require_fabrication(self.env, PLANNERS)
        ops = self._operations(('leave_id', '!=', False))
        lost = self._without_time(ops)
        named, moved = self._named(lost.production_id), 0
        batches = self.env['jakh.fabrication.release']
        for order in named:
            batch = self._open_to_plan(order)
            if batch and batch not in batches:
                batches |= batch
                batch.with_env(self.env).action_reschedule()
            elif not batch:
                order._follow(fields.Datetime.now(), lost.filtered(lambda op, order=order: op.production_id == order))
            moved += 1
        return _('Orders with a new time: %s', moved)

    # ------------------------------------------------------------------ the first page of Manufacturing

    @api.model
    def _centres_now(self):
        """Each work centre today: what runs, what is next, and how full the day is."""
        today, operations = self._today(), self._operations()
        named, rows = self._named(operations.production_id), []
        for centre in self._centres():
            mine = operations.filtered(lambda op, centre=centre: op.workcenter_id == centre)
            hours, planned = centre._open_and_planned(
                mine.filtered(lambda op: op.leave_id and op.date_start and op.date_finished), self._midnight(today), self._midnight(today + timedelta(days=1)))
            running, waiting = mine.filtered(lambda op: op.state == 'progress'), mine.filtered(lambda op: op.state == 'ready')
            stopped = centre._open_stoppage()
            title = lambda op: '%s · %s' % (op.name, op.production_id.product_id.display_name) if op.production_id in named else _('Other work')
            rows.append({
                'id': centre.id, 'name': centre.display_name, 'stopped': _('Stopped until %s', self._moment(stopped.expected_end)) if stopped else '',
                'now': title(running[0]) if running else '', 'more': max(len(running) - 1, 0), 'next': title(waiting[0]) if waiting else '',
                'waiting': len(waiting), 'open': round(hours, 1), 'planned': round(planned, 1),
                'load': min(round(100 * planned / hours), 999) if hours else 100 if planned else 0})
        return rows


class ManufacturingOverview(models.AbstractModel):
    _inherit = 'jakh.dashboard'

    @api.model
    def get_manufacturing(self):
        """The first page of Manufacturing: figures, what waits for a decision, and the work centres now. Each figure opens its records."""
        if not self.env.user.has_group('base.group_user'):
            return {}
        figures = self._jakh_reminders(self._fabrication_rows('making', 'operations', 'running', 'late', 'stopped'), self._jakh_scope())
        waiting = self._jakh_reminders(self._fabrication_rows(*self._steps_of_reader()), self._jakh_scope())
        try:
            require_fabrication(self.env, READERS)
            centres = self.env['jakh.workshop.board']._centres_now()
        except UserError:  # The people who plan see the work centres. AccessError is one of them.
            centres = False
        return {'figures': figures, 'waiting': [row for row in waiting if row['count']], 'centres': centres}

    def _steps_of_reader(self):
        """Who runs the workshop or the company follows every step. Everybody else sees the steps of their own desk."""
        steps = ('unreleased', 'review', 'change', 'designs', 'components', 'operation_checks', 'to_inspect', 'tests', 'curing_failed', 'to_replace', 'to_rework', 'rework',
                 'concessions', 'sharing', 'receiving', 'site', 'away', 'tools', 'notices', 'recalled', 'scrap', 'waste', 'reversal', 'loss', 'costs')
        if any(self.env.user.has_group(group) for group in (PRODUCTION, 'jakh_core.group_manager', 'base.group_system')):
            return steps
        mine = {step for group, desk in DESK_OF_GROUP.items() if self.env.user.has_group(group) for step in DESKS[desk]}
        return tuple(step for step in steps if step in mine)
