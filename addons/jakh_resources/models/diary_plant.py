"""Site diaries name their machines (31 October 2026, plan E3; owner decision 7; critique 25, 34 and 46).

A site diary's equipment line may name a machine in the plant register. JAKH then finds the booking
that holds it on that project that day, so the line's hours count for that booking's internal hire
charges. Each line records the hours worked, the hours idle and why (no work, breakdown, weather,
waiting for materials, access or instructions, or caused by the client), and may name the operator.

A line keeps finding its booking: when the diary is approved, and when a booking of that machine,
project and day is allocated, cancelled or ends early, the lines not charged yet are matched again.
Data quality (Z09) lists approved plant that no allocated or completed booking holds. A machine works
and stands idle at most 24 hours a day, over every site diary of that day.

Who decides what the project pays (critique 34): the site engineer records the cause, and the plant
team or the project manager confirms it once the diary is submitted; whoever prepared the diary does
not confirm it (a Director may), nor does a managed user whose business records are read-only. Only
approved diaries count. For machines charged by the hour, worked hours are charged at the rate; idle
hours for no work or a breakdown stay with the plant department (decision 7); idle hours for weather,
waiting or the client are standby, charged at the standby rate once confirmed. Machines on day, week or
month rates are charged every day on site whatever the diary says. Client-caused standby is linked to its claim in the claims register, or the project
manager gets a to-do to record one (critique 46); only people who read claims see the link.

Charged hours are frozen: the diary is a record of the day and its lines no longer change. A cause
decided again later (with its reason) is posted at the next preparation as a correction of the charge.
The plant team does not read site diaries (no new rights, decision 3): it reads the hours of the
machines through "Plant hours from site diaries", and confirms causes there through server methods,
audited for the real user.

An approved diary also adds each machine's worked hours to its hour meter (critique 25), unless the
meter was read on or after the diary's day, or its booking's completion already counted them.
"""
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools import SQL

from odoo.addons.jakh_operations.models.procurement import require_role

from .plant import BOOKING_READERS, HOLDING_STATES
from .plant_categories import EXPENSE_ACCOUNT_TYPES

IDLE_CAUSES = [
    ('no_work', 'No work for it'), ('breakdown', 'Breakdown'), ('weather', 'Weather'),
    ('waiting', 'Waiting for materials, access or instructions'), ('client', 'Caused by the client'),
]
# Idle hours the project pays at the standby rate (decision 7); no work and breakdowns stay with the plant department.
STANDBY_CAUSES = ('weather', 'waiting', 'client')
CONFIRMERS = ['group_plant', 'group_project_manager', 'group_manager']
CLAIM_READERS = ('jakh_core.group_manager,jakh_core.group_project_manager,jakh_core.group_finance,'
                 'jakh_core.group_commercial,jakh_core.group_auditor')
CONFIRMED = {'cause_confirmed_by', 'cause_confirmed_at', 'cause_note'}
FROZEN = {'equipment_id', 'hours', 'idle_hours', 'count', 'diary_id'}
# Passed in the context by the confirmation server method only; no client request can carry it.
CONFIRMING = object()
# Site diaries name their machines from this day (plan E3).
DIARY_UNITS_FROM = date(2026, 10, 31)


def refuse_read_only(env):
    """Managed users whose business records are read-only may read charges and plant hours, never change
    what a project pays: the server methods that write as superuser refuse them first."""
    user = env.user
    if user.jakh_access_managed and user.jakh_access_readonly:
        raise AccessError(env._('Your access to business records is read-only.'))


def local_day(company, day):
    """The naive UTC moments at which ``day`` starts and ends in the company's time zone."""
    zone = ZoneInfo(company.tz or 'Asia/Dubai')
    start = datetime.combine(day, time.min, tzinfo=zone)
    return (start.astimezone(UTC).replace(tzinfo=None),
            (start + timedelta(days=1)).astimezone(UTC).replace(tzinfo=None))


class SiteDiaryEquipment(models.Model):
    _inherit = 'jakh.site.diary.equipment'

    project_id = fields.Many2one(related='diary_id.project_id', store=True, index=True)
    equipment_id = fields.Many2one('maintenance.equipment', string='Machine', index='btree_not_null', ondelete='restrict',
                                   domain="[('jakh_registered', '=', True)]",
                                   help='The machine from the plant register. Its approved hours count for the booking that holds it '
                                        'on this project that day. Leave empty for plant that is not registered.')
    resource_id = fields.Many2one('jakh.site.resource', string='Plant register entry', compute='_compute_jakh_booking', store=True,
                                  compute_sudo=True, index='btree_not_null', groups=BOOKING_READERS)
    assignment_id = fields.Many2one('jakh.resource.assignment', string='Booking', compute='_compute_jakh_booking', store=True,
                                    compute_sudo=True, index='btree_not_null', groups=BOOKING_READERS,
                                    help='The allocated booking that holds the machine on this project that day.')
    operator_employee_id = fields.Many2one('hr.employee', string='Operator', ondelete='restrict')
    idle_cause = fields.Selection(IDLE_CAUSES, string='Why idle',
                                  help='No work and breakdowns stay with the plant department. Weather, waiting and the client are '
                                       'standby, charged at the standby rate once the plant team or the project manager confirms it.')
    standby_hours = fields.Float(string='Standby hours each', compute='_compute_standby_hours', store=True,
                                 help='Idle hours for weather, waiting or the client: charged at the standby rate to machines charged by '
                                      'the hour, once the cause is confirmed.')
    cause_confirmed_by = fields.Many2one('res.users', string='Cause confirmed by', readonly=True, copy=False)
    cause_confirmed_at = fields.Datetime(string='Cause confirmed on', readonly=True, copy=False)
    cause_note = fields.Char(string='Reason for the cause', readonly=True, copy=False,
                             help='Why the plant team or the project manager decided another cause than the one recorded on site.')
    claim_id = fields.Many2one('jakh.claim', string='Claim', ondelete='restrict', index='btree_not_null', groups=CLAIM_READERS,
                               domain="[('project_id', '=', project_id)]",
                               help='The claim in the claims register that recovers client-caused standby from the client.')

    @api.depends('equipment_id', 'diary_id.date', 'diary_id.project_id')
    def _compute_jakh_booking(self):
        Bookings = self.env['jakh.resource.assignment'].sudo()
        for line in self:
            # Charged lines never get here: their machine is frozen and their diary is approved.
            resource = line.equipment_id.sudo().jakh_resource_ids[:1]
            booking = Bookings
            diary = line.diary_id
            if resource and diary.date and diary.project_id:
                begin, end = local_day(diary.company_id or self.env.company, diary.date)
                booking = Bookings.search([('resource_id', '=', resource.id), ('project_id', '=', diary.project_id.id),
                                           ('state', 'in', HOLDING_STATES), ('start_at', '<', end), ('end_at', '>', begin)],
                                          order='capacity_percent desc, start_at, id', limit=1)
            line.resource_id = resource
            line.assignment_id = booking

    @api.depends('idle_hours', 'idle_cause')
    def _compute_standby_hours(self):
        for line in self:
            line.standby_hours = line.idle_hours if line.idle_cause in STANDBY_CAUSES else 0.0

    @api.constrains('equipment_id', 'count', 'hours', 'idle_hours', 'idle_cause', 'claim_id')
    def _check_jakh_machine(self):
        for line in self:
            if line.claim_id and line.claim_id.project_id != line.diary_id.project_id:
                raise ValidationError(self.env._('Link standby to a claim of the same project.'))
            if not line.equipment_id:
                continue
            if line.count != 1:
                raise ValidationError(self.env._('A line naming a machine is for that one unit. Add a line for each machine.'))
            # Over every line naming the machine on a site diary of that day, on any project.
            same_day = self.sudo().search([('equipment_id', '=', line.equipment_id.id), ('diary_id.date', '=', line.diary_id.date)])
            if sum(row.hours + row.idle_hours for row in same_day | line.sudo()) > 24:
                raise ValidationError(self.env._('A machine cannot work and stand idle more than 24 hours in a day.'))
            if line.idle_hours > 0 and not line.idle_cause:
                raise ValidationError(self.env._('Say why %(machine)s stood idle.', machine=line.equipment_id.display_name))

    @api.onchange('equipment_id')
    def _onchange_jakh_equipment(self):
        if self.equipment_id:
            self.name = self.equipment_id.name
            self.count = 1

    @api.model_create_multi
    def create(self, values_list):
        if any(set(values) & CONFIRMED for values in values_list):
            raise AccessError(self.env._('Idle causes are confirmed from Plant hours from site diaries.'))
        Equipment = self.env['maintenance.equipment']
        for values in values_list:
            if values.get('equipment_id') and not values.get('name'):
                values['name'] = Equipment.browse(values['equipment_id']).name
        return super().create(values_list)

    def write(self, values):
        if self.env.context.get('_jakh_cause_confirmation') is CONFIRMING:
            return super(SiteDiaryEquipment, self.with_context(_jakh_diary_transition=True)).write(values)
        if set(values) & CONFIRMED:
            raise AccessError(self.env._('Idle causes are confirmed from Plant hours from site diaries.'))
        if set(values) & (FROZEN | {'idle_cause'}) and self._jakh_charged():
            raise UserError(self.env._('These hours are charged to the project. The diary is the record of the day: '
                                       'a cause decided again is corrected in the next charge.'))
        if set(values) & {'equipment_id', 'idle_hours', 'idle_cause'}:
            # The site recorded something else: the plant team or the project manager confirms it again.
            values = {**values, 'cause_confirmed_by': False, 'cause_confirmed_at': False, 'cause_note': False}
        return super().write(values)

    def unlink(self):
        if self._jakh_charged():
            raise UserError(self.env._('These hours are charged to the project and stay on the diary.'))
        return super().unlink()

    def _jakh_relink(self):
        """Match these lines to the booking that holds their machine now, except lines a charge counted
        (their hours are frozen). Runs as superuser for server flows."""
        lines = self.sudo().filtered(lambda line: line.equipment_id)
        counted = self.env['jakh.resource.charge'].sudo().search([('diary_line_ids', 'in', lines.ids), ('state', '!=', 'rejected')])
        lines -= counted.diary_line_ids
        if lines:
            self.env.add_to_compute(lines._fields['assignment_id'], lines)
            self.env.add_to_compute(lines._fields['resource_id'], lines)
            lines.flush_recordset(['assignment_id', 'resource_id'])
        return lines

    def _jakh_charged(self):
        """Whether an internal hire charge not rejected by Finance counted any of these lines."""
        ids = [line_id for line_id in self.ids if line_id]
        return bool(ids) and bool(self.env['jakh.resource.charge'].sudo().search_count(
            [('diary_line_ids', 'in', ids), ('state', '!=', 'rejected')], limit=1))

    def _jakh_confirm_cause(self, cause=None, note=None, claim=None):
        """The plant team or the project manager confirms the cause of a machine's idle hours, or decides
        another one with its reason, and may link client-caused standby to its claim. They may not read
        the diary itself, so they act on the rows of Plant hours from site diaries they may read; the
        line is written as superuser and the change audited for the real user (decision 3)."""
        require_role(self.env, CONFIRMERS)
        refuse_read_only(self.env)
        _ = self.env._
        Hours = self.env['jakh.equipment.diary.hours']
        now = fields.Datetime.now()
        for line in self:
            Hours.browse(line.id).check_access('read')
            record = line.sudo()
            diary = record.diary_id
            if not record.equipment_id or record.idle_hours <= 0:
                raise UserError(_('Only a machine\'s idle hours have a cause to confirm.'))
            if diary.state not in ('submitted', 'approved'):
                raise UserError(_('Confirm idle causes once the site diary is submitted.'))
            if diary.create_uid == self.env.user and not self.env.user.has_group('jakh_core.group_manager'):
                raise UserError(_('Another person confirms the idle causes of the site diary you prepared.'))
            new_cause = cause or record.idle_cause
            if new_cause not in dict(IDLE_CAUSES):
                raise ValidationError(_('Choose why the machine stood idle.'))
            reason = (note or '').strip()
            if new_cause != record.idle_cause and not reason:
                raise UserError(_('Give the reason for deciding another cause than the one recorded on site.'))
            values = {'idle_cause': new_cause, 'cause_confirmed_by': self.env.uid, 'cause_confirmed_at': now,
                      'cause_note': reason or record.cause_note or False}
            if claim:
                claim.check_access('read')
                values['claim_id'] = claim.id
            previous = record.idle_cause
            record.with_context(_jakh_cause_confirmation=CONFIRMING).write(values)
            self.env['jakh.audit.event']._append(diary.company_id, 'site_diary.idle_cause_confirmed', diary, {
                'line': record.id, 'machine': record.equipment_id.id, 'cause': new_cause, 'recorded': previous,
                'reason': reason, 'claim': record.claim_id.id})
            label = dict(self.env['jakh.site.diary.equipment']._fields['idle_cause']._description_selection(self.env))
            diary.message_post(body=_('%(user)s confirmed %(hours)s idle hours of %(machine)s: %(cause)s.',
                                      user=self.env.user.name, hours=record.idle_hours, machine=record.equipment_id.display_name,
                                      cause=label[new_cause]) + (' ' + reason if reason else ''))
            if new_cause == 'client' and not record.claim_id:
                summary = _('Client-caused standby to claim')
                if not diary.activity_ids.filtered(lambda activity: activity.summary == summary):
                    diary.activity_schedule(
                        'mail.mail_activity_data_todo', user_id=(diary.project_id.user_id or self.env.user).id, summary=summary,
                        note=_('%(machine)s stood by for %(hours)s hours on %(date)s because of the client. Record it in the claims '
                               'register and link the claim to the diary line, so it is recovered from the client.',
                               machine=record.equipment_id.display_name, hours=record.idle_hours, date=diary.date))
        return True

    def _jakh_record_meter(self):
        """Add an approved diary line's worked hours to its machine's hour meter, once. Skipped when the meter
        was read on or after the diary's day (that reading counts them) or the booking's completion already
        added its hours."""
        Readings = self.env['jakh.equipment.meter.reading'].sudo()
        for line in self.sudo().filtered(lambda row: row.equipment_id and row.hours > 0 and row.diary_id.state == 'approved'):
            equipment = line.equipment_id
            if Readings.search_count([('diary_line_id', '=', line.id)]):
                continue
            if line.assignment_id and Readings.search_count([('booking_id', '=', line.assignment_id.id)]):
                continue
            if Readings.search_count([('equipment_id', '=', equipment.id), ('source', 'in', ('manual', 'correction')),
                                      ('date', '>=', line.diary_id.date)]):
                continue
            latest = Readings.search([('equipment_id', '=', equipment.id)], order='date desc, id desc', limit=1)
            Readings.create({'equipment_id': equipment.id, 'date': max(line.diary_id.date, latest.date or line.diary_id.date),
                             'hours': equipment.jakh_meter_hours + line.hours, 'source': 'diary', 'diary_line_id': line.id,
                             'note': line.diary_id.display_name})


class SiteDiary(models.Model):
    _inherit = 'jakh.site.diary'

    def action_approve(self):
        result = super().action_approve()
        lines = self.sudo().equipment_line_ids
        # A machine booked after the diary was written, or whose booking was cancelled and replaced, is
        # found now, before its hours count.
        lines.filtered(lambda line: line.equipment_id and line.assignment_id.state not in HOLDING_STATES)._jakh_relink()
        lines._jakh_record_meter()
        return result


class ResourceAssignment(models.Model):
    _inherit = 'jakh.resource.assignment'

    def _jakh_diary_lines(self):
        """Site diary lines naming this booking's machine on its project during its days, read as superuser."""
        self.ensure_one()
        booking = self.sudo()
        equipment = booking.resource_id.equipment_id
        if not equipment:
            return self.env['jakh.site.diary.equipment'].sudo()
        zone = booking._jakh_calendar()[1]
        first = booking.start_at.replace(tzinfo=UTC).astimezone(zone).date()
        last = (booking.end_at.replace(tzinfo=UTC).astimezone(zone) - timedelta(microseconds=1)).date()
        return self.env['jakh.site.diary.equipment'].sudo().search([
            ('equipment_id', '=', equipment.id), ('project_id', '=', booking.project_id.id),
            ('diary_id.date', '>=', first), ('diary_id.date', '<=', last)])

    def _jakh_relink_diary_lines(self, lines=None):
        """Site diaries name machines, not bookings: when a booking starts or stops holding its machine,
        the lines it covers (or covered) find the booking that holds the machine now."""
        Lines = self.env['jakh.site.diary.equipment'].sudo()
        found = Lines.browse() if lines is None else lines
        if lines is None:
            for booking in self:
                found |= booking._jakh_diary_lines() | Lines.search([('assignment_id', '=', booking.id)])
        return found._jakh_relink()

    def _jakh_allocate(self, check_budget=True):
        result = super()._jakh_allocate(check_budget=check_budget)
        self._jakh_relink_diary_lines()
        return result

    def action_cancel(self):
        result = super().action_cancel()
        self._jakh_relink_diary_lines()
        return result

    def _jakh_close_at(self, moment, reason):
        lines = self.env['jakh.site.diary.equipment'].sudo().search([('assignment_id', 'in', self.ids)])
        result = super()._jakh_close_at(moment, reason)
        self._jakh_relink_diary_lines(lines)
        return result


class DiaryHours(models.Model):
    """The machines' lines of site diaries, for the plant team and project managers: hours worked, idle
    and on standby, why, and who confirmed it. Read-only; causes are confirmed through its buttons."""
    _name = 'jakh.equipment.diary.hours'
    _description = 'Plant hours from site diaries'
    _auto = False
    _order = 'date desc, equipment_id, id'
    _rec_name = 'equipment_id'
    _depends = {
        'jakh.site.diary.equipment': ['diary_id', 'equipment_id', 'resource_id', 'assignment_id', 'operator_employee_id', 'hours',
                                      'idle_hours', 'idle_cause', 'standby_hours', 'cause_confirmed_by', 'cause_confirmed_at',
                                      'cause_note', 'claim_id'],
        'jakh.site.diary': ['project_id', 'company_id', 'date', 'state'],
        'jakh.resource.charge': ['state', 'diary_line_ids'],
    }

    diary_id = fields.Many2one('jakh.site.diary', string='Site diary', readonly=True)
    date = fields.Date(readonly=True)
    project_id = fields.Many2one('project.project', string='Project', readonly=True)
    company_id = fields.Many2one('res.company', string='Company', readonly=True)
    diary_state = fields.Selection([('draft', 'Draft'), ('submitted', 'Submitted'), ('approved', 'Approved')], string='Diary', readonly=True)
    equipment_id = fields.Many2one('maintenance.equipment', string='Machine', readonly=True)
    resource_id = fields.Many2one('jakh.site.resource', string='Plant register entry', readonly=True)
    assignment_id = fields.Many2one('jakh.resource.assignment', string='Booking', readonly=True)
    operator_employee_id = fields.Many2one('hr.employee', string='Operator', readonly=True)
    worked_hours = fields.Float(string='Worked hours', readonly=True)
    idle_hours = fields.Float(string='Idle hours', readonly=True)
    idle_cause = fields.Selection(IDLE_CAUSES, string='Why idle', readonly=True)
    standby_hours = fields.Float(string='Standby hours', readonly=True,
                                 help='Idle hours for weather, waiting or the client: charged at the standby rate to machines charged '
                                      'by the hour, once the cause is confirmed.')
    cause_status = fields.Selection([('none', 'Not idle'), ('to_confirm', 'To confirm'), ('confirmed', 'Confirmed')],
                                    string='Cause', readonly=True)
    cause_confirmed_by = fields.Many2one('res.users', string='Cause confirmed by', readonly=True)
    cause_confirmed_at = fields.Datetime(string='Cause confirmed on', readonly=True)
    cause_note = fields.Char(string='Reason for the cause', readonly=True)
    claim_id = fields.Many2one('jakh.claim', string='Claim', readonly=True, groups=CLAIM_READERS)
    charged = fields.Boolean(string='Charged', readonly=True, help='Counted by an internal hire charge.')

    @property
    def _table_sql(self):
        flush = [self.env[name]._fields[field] for name, field_names in self._depends.items() for field in field_names]
        return SQL("""(
            SELECT line.id, line.diary_id, diary.date, diary.project_id, diary.company_id, diary.state AS diary_state,
                   line.equipment_id, line.resource_id, line.assignment_id, line.operator_employee_id,
                   line.hours AS worked_hours, line.idle_hours, line.idle_cause, line.standby_hours,
                   CASE WHEN COALESCE(line.idle_hours, 0) <= 0 THEN 'none'
                        WHEN line.cause_confirmed_by IS NULL THEN 'to_confirm' ELSE 'confirmed' END AS cause_status,
                   line.cause_confirmed_by, line.cause_confirmed_at, line.cause_note, line.claim_id,
                   EXISTS (SELECT 1 FROM jakh_resource_charge_diary_line_rel counted
                             JOIN jakh_resource_charge charge ON charge.id = counted.charge_id
                            WHERE counted.line_id = line.id AND charge.state != 'rejected') AS charged
              FROM jakh_site_diary_equipment line
              JOIN jakh_site_diary diary ON diary.id = line.diary_id
             WHERE line.equipment_id IS NOT NULL
        )""", to_flush=flush)

    def action_confirm_cause(self):
        """Confirm the cause recorded on site."""
        self.env['jakh.site.diary.equipment'].browse(self.ids)._jakh_confirm_cause()
        return True

    def action_change_cause(self):
        require_role(self.env, CONFIRMERS)
        refuse_read_only(self.env)
        self.check_access('read')
        return {'type': 'ir.actions.act_window', 'res_model': 'jakh.diary.cause.change', 'view_mode': 'form',
                'views': [(False, 'form')], 'target': 'new', 'name': self.env._('Decide the idle cause'),
                'context': {'jakh_diary_line_ids': self.ids}}


class DiaryCauseChange(models.TransientModel):
    _name = 'jakh.diary.cause.change'
    _description = 'Decide the cause of idle hours'

    idle_cause = fields.Selection(IDLE_CAUSES, string='Why idle', required=True)
    note = fields.Text(string='Reason', help='Why this cause, when it is not the one recorded on site. Kept with the line and audited.')
    claim_id = fields.Many2one('jakh.claim', string='Claim', groups=CLAIM_READERS,
                               help='For client-caused standby: the claim that recovers it from the client.')

    @api.model
    def default_get(self, fields_list):
        values = super().default_get(fields_list)
        rows = self.env['jakh.equipment.diary.hours'].browse(self.env.context.get('jakh_diary_line_ids') or []).exists()
        if len(rows) == 1 and 'idle_cause' in fields_list:
            values['idle_cause'] = rows.idle_cause
        return values

    def action_apply(self):
        self.ensure_one()
        lines = self.env['jakh.site.diary.equipment'].browse(self.env.context.get('jakh_diary_line_ids') or [])
        if not lines:
            raise UserError(self.env._('Choose the diary lines whose cause you decide.'))
        claim = self.sudo().claim_id if self.env.user.has_groups(CLAIM_READERS) else None
        lines._jakh_confirm_cause(self.idle_cause, self.note, claim or None)
        return {'type': 'ir.actions.act_window_close'}


class DataQualityIssue(models.Model):
    """Z09 (critique 59): plant on an approved site diary that names no machine of the plant register, or
    a machine no allocated or completed booking holds on that project that day (a cancelled one does not).
    Its hours cannot be charged to the project. Diaries name their machines from 31 October 2026; earlier
    diaries could not and are not listed.

    Also (critique 27): an allocated plant booking with a rate whose internal hire would credit no
    recovery (expense) account, because neither its plant register entry's clearing account nor its
    machine's type or category recovery account is one. Its charges then credit the clearing account, and
    the recovery does not reduce plant cost; Finance sets a recovery account."""
    _inherit = 'jakh.data.quality.issue'
    _depends = {
        'jakh.site.diary.equipment': ['diary_id', 'equipment_id', 'assignment_id', 'name'],
        'jakh.site.diary': ['company_id', 'project_id', 'date', 'state'],
        'jakh.resource.assignment': ['state', 'resource_id', 'project_id', 'wbs_id', 'company_id', 'start_at', 'rate_basis',
                                     'unit_rate', 'standby_rate'],
        'jakh.site.resource': ['kind', 'name', 'clearing_account_id', 'equipment_id'],
        'maintenance.equipment': ['category_id'],
        'maintenance.equipment.category': ['jakh_parent_id', 'jakh_recovery_account_id'],
        'account.account': ['account_type'],
    }

    kind = fields.Selection(selection_add=[('diary_plant_unbooked', 'Site diary plant not linked to a booked machine'),
                                           ('plant_hire_no_recovery', 'Internal hire without a recovery account')])

    @api.model
    def _jakh_quality_queries(self):
        return super()._jakh_quality_queries() + [
            SQL("""SELECT line.id::bigint * 100 + 3, 'diary_plant_unbooked', diary.company_id, diary.project_id, NULL::integer,
                          diary.date, line.name::varchar, 'jakh.site.diary'::varchar, diary.id, NULL::numeric
                     FROM jakh_site_diary_equipment line
                     JOIN jakh_site_diary diary ON diary.id = line.diary_id
                     LEFT JOIN jakh_resource_assignment booking ON booking.id = line.assignment_id
                    WHERE diary.state = 'approved' AND (booking.id IS NULL OR booking.state NOT IN %s)
                      AND diary.date >= %s""", HOLDING_STATES, DIARY_UNITS_FROM),
            SQL("""SELECT booking.id::bigint * 100 + 4, 'plant_hire_no_recovery', booking.company_id, booking.project_id, booking.wbs_id,
                          booking.start_at::date, resource.name::varchar, 'jakh.site.resource'::varchar, resource.id, NULL::numeric
                     FROM jakh_resource_assignment booking
                     JOIN jakh_site_resource resource ON resource.id = booking.resource_id
                     LEFT JOIN account_account clearing ON clearing.id = resource.clearing_account_id
                     LEFT JOIN maintenance_equipment machine ON machine.id = resource.equipment_id
                     LEFT JOIN maintenance_equipment_category kind ON kind.id = machine.category_id
                     LEFT JOIN maintenance_equipment_category parent ON parent.id = kind.jakh_parent_id
                    WHERE booking.state = 'approved' AND resource.kind = 'plant' AND booking.rate_basis IS NOT NULL
                      AND (COALESCE(booking.unit_rate, 0) <> 0 OR COALESCE(booking.standby_rate, 0) <> 0)
                      AND (clearing.account_type IS NULL OR clearing.account_type NOT IN %s)
                      AND kind.jakh_recovery_account_id IS NULL AND parent.jakh_recovery_account_id IS NULL""",
                EXPENSE_ACCOUNT_TYPES),
        ]
