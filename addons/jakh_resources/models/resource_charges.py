"""Internal hire charges, period by period (31 October 2026, plan E3; owner decisions 3, 6 and 7;
critique 25, 27, 34, 35 and 36).

A plant booking is charged month by month instead of once at its end. Each charge covers one booking
and one calendar month the booking touches (the first and last months clipped to the booking):
- a month rate charges the share of the calendar month, or 26 working days where the company counts so;
- day and week rates charge working days on the company's calendar without its public holidays (the UAE
  official holidays the company loads); a unit on these rates is charged every day it is on site,
  whatever the site diary says (decision 7, critique 35);
- an hourly rate charges the hours approved site diaries record for the booking (critique 34), plus
  standby at the standby rate for idle hours the client or the job caused, once the plant team or the
  project manager confirmed the cause; idle hours for lack of work or a breakdown are not charged.
The booked share of the unit applies to periods; diary hours are the booking's own. The minimum
quantity of the rate is charged on the final period. A booking no approved diary names that is charged
by the hour keeps its old evidence: the actual hours entered when it is completed.

The monthly run (and the plant team's "Prepare internal hire charges", decision 3: no new rights; the
server checks the caller's role, writes as superuser and audits the real user) charges every month that
has ended except a booking's final one, which its completion charges. Each charge prepares one verified
plant feed that Finance accepts through the existing feed path: Dr the project's cost account (project
analytic account) / Cr the plant register entry's clearing account, or its machine category's recovery
account. A recovery account is an expense account, so recovered plant cost reduces plant cost rather
than counting as revenue, and its credit carries the plant cost centre's analytic account (critique 27).

Charges are never edited. Hours approved late, causes decided again and holidays loaded later change
what a month should be charged: the next run appends a correction, a further charge or a credit
against the accepted feed (as feed corrections already are). A rejected charge is prepared again. A
charge dated in a locked accounting period posts on the first day of the next open one, also when the
period was locked after the charge was prepared. Completing a booking sums its charges as its actual
cost and releases the commitment it no longer needs; a booking with charges is completed, not cancelled,
and Finance corrects its cost through its feeds rather than by typing it.
"""
import logging
from datetime import UTC, datetime, time, timedelta

from dateutil.relativedelta import relativedelta

from odoo import Command, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools.float_utils import float_compare, float_is_zero, float_round
from odoo.tools.misc import format_date

from odoo.addons.jakh_core.models.budget_lines import COST_SOURCES, COST_TYPES
from odoo.addons.jakh_operations.models.execution_controls import SERVER_FEED
from odoo.addons.jakh_operations.models.procurement import FINANCIAL, form_action, lock_records, require_role
from odoo.addons.jakh_operations.models.resource_workflow import RATE_BASES, ResourceAssignment as BaseAssignment

from .diary_plant import STANDBY_CAUSES
from .plant_categories import EXPENSE_ACCOUNT_TYPES

_logger = logging.getLogger(__name__)

# Who may run "Prepare internal hire charges": the plant team for the plant it keeps, project managers for
# their projects, Finance and Directors.
PREPARERS = ['group_plant', 'group_manager', 'group_project_manager', 'group_finance']
UNIT_LABELS = {'hour': 'hours', 'day': 'days', 'week': 'weeks', 'month': 'months'}
INCOME_ACCOUNT_TYPES = ('income', 'income_other')
QUANTITY_SOURCES = [('period', 'The booked period'), ('diary', 'Approved site diaries'), ('booking', "The booking's actual hours")]


class ResourceCharge(models.Model):
    _name = 'jakh.resource.charge'
    _description = 'Internal hire charge'
    _order = 'period_start desc, assignment_id, id'
    _check_company_auto = True

    company_id = fields.Many2one('res.company', string='Company', required=True, readonly=True, index=True)
    currency_id = fields.Many2one(related='company_id.currency_id')
    project_id = fields.Many2one('project.project', string='Project', required=True, readonly=True, index=True)
    wbs_id = fields.Many2one('jakh.wbs', string='WBS line', required=True, readonly=True, check_company=True)
    assignment_id = fields.Many2one('jakh.resource.assignment', string='Booking', readonly=True, index='btree_not_null',
                                    ondelete='restrict', check_company=True)
    resource_id = fields.Many2one('jakh.site.resource', string='Plant register entry', readonly=True, ondelete='restrict')
    equipment_id = fields.Many2one('maintenance.equipment', string='Machine', readonly=True, index='btree_not_null', ondelete='restrict')
    # Returnables lent to a project are charged quantity x days per location and item (a later slice).
    product_id = fields.Many2one('product.product', string='Returnable item', readonly=True, ondelete='restrict')
    stock_location_id = fields.Many2one('stock.location', string='Held at', readonly=True, ondelete='restrict')
    period_start = fields.Date(string='From', required=True, readonly=True)
    period_end = fields.Date(string='To', required=True, readonly=True)
    basis = fields.Selection(RATE_BASES, string='Rate basis', required=True, readonly=True)
    quantity_source = fields.Selection(QUANTITY_SOURCES, string='Quantity from', readonly=True)
    quantity = fields.Float(string='Quantity charged', digits=(16, 4), readonly=True,
                            help='In the rate basis\' unit, times the share of the unit booked; for hourly rates the approved diary hours. '
                                 'Includes what the minimum quantity adds on the final period.')
    minimum_added = fields.Float(string='Added for the minimum', digits=(16, 4), readonly=True,
                                 help='Charged on the booking\'s final period so the booking reaches its rate\'s minimum quantity.')
    worked_hours = fields.Float(string='Worked hours', digits=(16, 2), readonly=True, help='From approved site diaries.')
    idle_hours = fields.Float(string='Idle hours not charged', digits=(16, 2), readonly=True,
                              help='Confirmed idle hours for lack of work or a breakdown: they stay with the plant department.')
    standby_hours = fields.Float(string='Standby hours', digits=(16, 2), readonly=True,
                                 help='Confirmed idle hours the client or the job caused (weather, waiting).')
    standby_quantity = fields.Float(string='Standby hours charged', digits=(16, 2), readonly=True,
                                    help='Standby charged at the standby rate: machines charged by the hour only. Day, week and month '
                                         'rates already charge every day on site.')
    unit_rate = fields.Monetary(string='Rate', readonly=True, groups=FINANCIAL, aggregator=False)
    standby_rate = fields.Monetary(string='Standby rate', readonly=True, groups=FINANCIAL, aggregator=False)
    amount = fields.Monetary(string='Amount', readonly=True, groups=FINANCIAL)
    amount_by_finance = fields.Boolean(string='Amount set by Finance', readonly=True,
                                       help='The booking\'s actual cost Finance set with a reason, charged once for the whole booking.')
    cost_type = fields.Selection(COST_TYPES, string='Cost type', readonly=True)
    cost_source = fields.Selection(COST_SOURCES, string='Cost source', readonly=True)
    correction_of_id = fields.Many2one('jakh.resource.charge', string='Corrects', readonly=True, index='btree_not_null',
                                       ondelete='restrict')
    correction_ids = fields.One2many('jakh.resource.charge', 'correction_of_id', string='Corrections', readonly=True)
    reason = fields.Char(string='What changed', readonly=True)
    feed_id = fields.Many2one('jakh.project.actual.feed', string='Actual-cost feed', readonly=True, check_company=True,
                              ondelete='restrict', groups=FINANCIAL)
    state = fields.Selection([('prepared', 'Waiting for Finance'), ('accepted', 'Accepted'), ('rejected', 'Rejected by Finance')],
                             string='Status', compute='_compute_state', store=True, index=True)
    posting_date = fields.Date(string='Posted on', readonly=True,
                               help='The period\'s last day, or the first day of the next open accounting period when it is locked.')
    prepared_by = fields.Many2one('res.users', string='Prepared by', readonly=True)
    prepared_at = fields.Datetime(string='Prepared on', readonly=True)
    # The diary lines counted, for the record; people see them through Plant hours from site diaries.
    diary_line_ids = fields.Many2many('jakh.site.diary.equipment', 'jakh_resource_charge_diary_line_rel', 'charge_id', 'line_id',
                                      string='Site diary lines', readonly=True, groups='base.group_system')
    diary_hour_ids = fields.Many2many('jakh.equipment.diary.hours', string='Site diary hours', compute='_compute_diary_hours')
    claim_ids = fields.Many2many('jakh.claim', string='Claims', compute='_compute_claims',
                                 groups='jakh_core.group_manager,jakh_core.group_project_manager,jakh_core.group_finance,'
                                        'jakh_core.group_commercial,jakh_core.group_auditor',
                                 help='The claims that recover the client-caused standby of this charge.')

    _one_per_period = models.UniqueIndex('(assignment_id, period_start) WHERE correction_of_id IS NULL AND assignment_id IS NOT NULL',
                                         'A booking is charged once per period; later changes are corrections.')
    _one_returnable_period = models.UniqueIndex(
        '(stock_location_id, product_id, period_start) WHERE correction_of_id IS NULL AND product_id IS NOT NULL',
        'A returnable item is charged once per location and period; later changes are corrections.')
    _what_is_charged = models.Constraint(
        'CHECK((assignment_id IS NOT NULL) OR (product_id IS NOT NULL AND stock_location_id IS NOT NULL))',
        'A charge is for a booking, or for a returnable item at a location.')
    _period_order = models.Constraint('CHECK(period_end >= period_start)', 'A charge period ends on or after its start.')

    @api.depends('feed_id.state')
    def _compute_state(self):
        for charge in self:
            charge.state = {'accepted': 'accepted', 'rejected': 'rejected'}.get(charge.feed_id.state, 'prepared')

    @api.depends('assignment_id', 'product_id', 'period_start', 'period_end', 'correction_of_id')
    def _compute_display_name(self):
        for charge in self:
            record = charge.sudo()
            label = '%s · %s – %s' % (record.assignment_id.name or record.product_id.display_name or '',
                                      format_date(self.env, charge.period_start), format_date(self.env, charge.period_end))
            charge.display_name = self.env._('Correction of %s', label) if charge.correction_of_id else label

    def _compute_diary_hours(self):
        Hours = self.env['jakh.equipment.diary.hours']
        for charge in self:
            charge.diary_hour_ids = Hours.browse(charge.sudo().diary_line_ids.ids)

    def _compute_claims(self):
        for charge in self:
            charge.claim_ids = charge.sudo().diary_line_ids.claim_id

    @api.model_create_multi
    def create(self, values_list):
        if not self.env.su:
            raise AccessError(self.env._('Internal hire charges are prepared by JAKH from bookings and approved site diaries.'))
        return super().create(values_list)

    def write(self, values):
        if not self.env.su:
            raise AccessError(self.env._('Internal hire charges do not change. Later changes are posted as corrections.'))
        return super().write(values)

    def unlink(self):
        raise UserError(self.env._('Internal hire charges are kept. Later changes are posted as corrections.'))

    # Preparing (server side, as superuser, for the real user).

    @api.model
    def _jakh_create(self, booking, row, correction_of=None, reason=False):
        """One charge for ``booking`` from an expected ``row`` (see ``_jakh_expected_charges``), and its feed."""
        resource = booking.resource_id
        charge = self.sudo().create({
            'company_id': booking.company_id.id, 'project_id': booking.project_id.id, 'wbs_id': booking.wbs_id.id,
            'assignment_id': booking.id, 'resource_id': resource.id, 'equipment_id': resource.equipment_id.id,
            'period_start': row['period_start'], 'period_end': row['period_end'], 'basis': booking.rate_basis,
            'quantity_source': row['quantity_source'], 'quantity': row['quantity'], 'minimum_added': row['minimum_added'],
            'worked_hours': row['worked_hours'], 'idle_hours': row['idle_hours'], 'standby_hours': row['standby_hours'],
            'standby_quantity': row['standby_quantity'], 'unit_rate': booking.unit_rate, 'standby_rate': booking.standby_rate,
            'amount': row['amount'], 'amount_by_finance': row.get('amount_by_finance', False),
            'cost_type': resource._jakh_cost_type(), 'cost_source': booking._jakh_cost_source(),
            'correction_of_id': correction_of.id if correction_of else False, 'reason': reason,
            'diary_line_ids': [Command.set(row['lines'].ids)], 'prepared_by': self.env.uid, 'prepared_at': fields.Datetime.now(),
        })
        charge._jakh_post(row.get('credits'))
        return charge

    def _jakh_open_day(self, day, journal):
        """``day``, or the first day after the latest accounting lock date it falls in."""
        self.ensure_one()
        locks = self.company_id.sudo()._get_violated_lock_dates(day, False, journal)
        return locks[-1][0] + timedelta(days=1) if locks else day

    def _jakh_post(self, credits=None):
        """Prepare this charge's verified plant feed and validate it, for Finance to accept. A credit nets
        against ``credits``, the accepted feed it corrects, with that feed's journal and accounts."""
        self.ensure_one()
        charge = self.sudo()
        booking = charge.assignment_id
        resource = charge.resource_id
        if credits:
            journal, expense, clearing = credits.journal_id, credits.expense_account_id, credits.offset_account_id
        else:
            journal, expense, clearing = resource._jakh_cost_accounts()
        day = charge._jakh_open_day(charge.period_end, journal)
        Feed = self.env['jakh.project.actual.feed'].sudo().with_company(charge.company_id).with_context(_jakh_server_feed=SERVER_FEED)
        reference = 'charge:%s' % charge.id
        earlier = Feed.search_count([('company_id', '=', charge.company_id.id), ('source_system', '=', 'plant'), '|',
                                     ('external_id', '=', reference), ('external_id', '=like', reference + ':%')])
        values = {
            'name': charge.display_name, 'source_system': 'plant', 'actual_type': 'plant', 'cost_type': charge.cost_type,
            'external_id': reference + (':%s' % (earlier + 1) if earlier else ''),
            'source_reference': self.env._('Internal hire %(start)s to %(end)s', start=charge.period_start, end=charge.period_end),
            'project_id': charge.project_id.id, 'wbs_id': charge.wbs_id.id, 'contract_line_id': booking.contract_line_id.id,
            'location_id': booking.location_id.id, 'discipline_id': booking.discipline_id.id, 'work_date': day,
            'resource_reference': resource.source_reference,
            'quantity': abs(charge.quantity) + abs(charge.standby_quantity) or 1.0, 'unit_label': UNIT_LABELS[charge.basis],
            'amount': abs(charge.amount), 'journal_id': journal.id, 'expense_account_id': expense.id, 'offset_account_id': clearing.id,
        }
        if credits:
            values.update(effect='credit', correction_of_id=credits.id, correction_reason=charge.reason)
        feed = Feed.create(values)
        feed.action_submit()
        charge.write({'feed_id': feed.id, 'posting_date': day})
        self.env['jakh.audit.event']._append(charge.company_id, 'resource_charge.prepared', charge, {
            'booking': booking.id, 'from': fields.Date.to_string(charge.period_start), 'to': fields.Date.to_string(charge.period_end),
            'quantity': charge.quantity, 'standby': charge.standby_quantity, 'amount': charge.amount, 'feed': feed.id,
            'corrects': charge.correction_of_id.id})
        return feed

    def _jakh_refresh(self, booking, row):
        """Prepare a charge Finance rejected again, with what the period should be charged now."""
        self.ensure_one()
        self.sudo().write({
            'quantity_source': row['quantity_source'], 'quantity': row['quantity'], 'minimum_added': row['minimum_added'],
            'worked_hours': row['worked_hours'], 'idle_hours': row['idle_hours'], 'standby_hours': row['standby_hours'],
            'standby_quantity': row['standby_quantity'], 'amount': row['amount'], 'diary_line_ids': [Command.set(row['lines'].ids)],
            'prepared_by': self.env.uid, 'prepared_at': fields.Datetime.now(),
        })
        self._jakh_post()
        return self

    def _jakh_correct(self, booking, row, live):
        """Append what changed since this period's charges were accepted: a further charge, or credits
        against the accepted feeds of the period (the original first), each at most what is left of it."""
        self.ensure_one()
        currency = booking.company_id.currency_id
        Charge = self.browse()
        delta = currency.round(row['amount'] - sum(live.mapped('amount')))
        if currency.is_zero(delta):
            return Charge
        change = {name: float_round(row[name] - sum(live.mapped(name)), precision_digits=4)
                  for name in ('quantity', 'minimum_added', 'worked_hours', 'idle_hours', 'standby_hours', 'standby_quantity')}
        reason = self.env._('Recounted after the charge: worked hours %(worked)s to %(new_worked)s, standby hours charged %(standby)s '
                            'to %(new_standby)s, quantity %(quantity)s to %(new_quantity)s.',
                            worked=sum(live.mapped('worked_hours')), new_worked=row['worked_hours'],
                            standby=sum(live.mapped('standby_quantity')), new_standby=row['standby_quantity'],
                            quantity=sum(live.mapped('quantity')), new_quantity=row['quantity'])
        if delta > 0:
            return Charge._jakh_create(booking, {**row, **change, 'amount': delta}, correction_of=self, reason=reason)
        remaining = -delta
        Feeds = self.env['jakh.project.actual.feed'].sudo()
        for debit in live.filtered(lambda charge: charge.amount > 0).sorted('id'):
            credited = sum(Feeds.search([('correction_of_id', '=', debit.feed_id.id), ('state', '!=', 'rejected')]).mapped('amount'))
            take = min(currency.round(debit.amount - credited), remaining)
            if take <= 0:
                continue
            share = take / -delta
            part = {name: float_round(value * share, precision_digits=4) for name, value in change.items()}
            Charge |= Charge._jakh_create(booking, {**row, **part, 'amount': -take, 'credits': debit.feed_id},
                                          correction_of=self, reason=reason)
            remaining = currency.round(remaining - take)
            if currency.is_zero(remaining):
                break
        return Charge

    # Running it.

    @api.model
    def action_jakh_prepare_charges(self):
        """Prepare the internal hire charges of every month that has ended, for the bookings the caller may
        read (decision 3: plant, project managers, Finance and Directors; no new rights)."""
        require_role(self.env, PREPARERS)
        _ = self.env._
        bookings = self.env['jakh.resource.assignment'].search([('state', 'in', ('approved', 'completed')),
                                                                ('resource_id.kind', '=', 'plant'), ('rate_basis', '!=', False)])
        charges, held = bookings._jakh_prepare_all()
        action = {'type': 'ir.actions.act_window', 'res_model': self._name, 'view_mode': 'list,form',
                  'views': [(False, 'list'), (False, 'form')], 'name': _('Internal hire charges prepared'),
                  'domain': [('id', 'in', charges.ids)]}
        if charges and not held:
            return action
        message = '\n'.join(held) if held else _('Nothing to prepare: every month that has ended is charged.')
        params = {'title': _('Some bookings were not charged') if held else _('Internal hire charges'), 'message': message,
                  'type': 'warning' if held else 'info', 'sticky': bool(held)}
        if charges:
            params['next'] = action
        return {'type': 'ir.actions.client', 'tag': 'display_notification', 'params': params}

    @api.model
    def _cron_jakh_prepare_charges(self):
        """Monthly: charge every allocated plant booking for the months that have ended, and append the
        corrections that late diary approvals, causes decided again or holidays loaded later call for."""
        for company in self.env['res.company'].sudo().search([]):
            bookings = self.env['jakh.resource.assignment'].sudo().with_company(company).search([
                ('company_id', '=', company.id), ('state', 'in', ('approved', 'completed')),
                ('resource_id.kind', '=', 'plant'), ('rate_basis', '!=', False)])
            charges, held = bookings._jakh_prepare_all()
            for reason in held:
                _logger.warning('Internal hire charge not prepared: %s', reason)
            if charges:
                _logger.info('%s internal hire charges prepared for %s', len(charges), company.name)
        return True


class ResourceAssignment(models.Model):
    _inherit = 'jakh.resource.assignment'

    charge_ids = fields.One2many('jakh.resource.charge', 'assignment_id', string='Internal hire charges', readonly=True)

    def _jakh_charged_by_period(self):
        self.ensure_one()
        return self.resource_id.kind == 'plant' and bool(self.rate_basis)

    def _jakh_charge_periods(self):
        """(first day, last day) of each calendar month the booking touches, in the company's time zone."""
        self.ensure_one()
        zone = self._jakh_calendar()[1]
        first = self.start_at.replace(tzinfo=UTC).astimezone(zone).date()
        last = (self.end_at.replace(tzinfo=UTC).astimezone(zone) - timedelta(microseconds=1)).date()
        periods, day = [], first
        while day <= last:
            stop = min(last, day + relativedelta(day=31))
            periods.append((day, stop))
            day = stop + timedelta(days=1)
        return periods

    def _jakh_period_moments(self, start, end):
        """The part of the booking within the local days ``start`` to ``end``, as naive UTC moments."""
        self.ensure_one()
        zone = self._jakh_calendar()[1]
        begin = datetime.combine(start, time.min, tzinfo=zone).astimezone(UTC).replace(tzinfo=None)
        finish = datetime.combine(end + timedelta(days=1), time.min, tzinfo=zone).astimezone(UTC).replace(tzinfo=None)
        return max(begin, self.start_at), min(finish, self.end_at)

    def _jakh_local_today(self):
        self.ensure_one()
        return datetime.now(self._jakh_calendar()[1]).date()

    def _jakh_expected_charges(self, final):
        """What each period of this booking should be charged now, as dicts: the periods that are over
        except the final one, or every period when the booking is completed (``final``)."""
        self.ensure_one()
        booking = self.sudo()
        currency = booking.company_id.currency_id
        periods = booking._jakh_charge_periods()
        if not final:
            periods = periods[:-1]
        hourly = booking.rate_basis == 'hour'
        Lines = self.env['jakh.site.diary.equipment'].sudo()
        approved = [('assignment_id', '=', booking.id), ('diary_id.state', '=', 'approved')]
        # Hourly machines no approved diary names keep the actual hours entered at completion, also once
        # a diary approved after that names them: their final charge counted those hours.
        from_booking = hourly and bool(
            booking.charge_ids.filtered(lambda charge: charge.quantity_source == 'booking' and not charge.correction_of_id)
            or not Lines.search_count(approved))
        rows = []
        for start, end in periods:
            lines = Lines.search(approved + [('diary_id.date', '>=', start), ('diary_id.date', '<=', end)])
            confirmed = lines.filtered('cause_confirmed_by')
            standby = sum(confirmed.filtered(lambda line: line.idle_cause in STANDBY_CAUSES).mapped('idle_hours'))
            idle = sum(confirmed.filtered(lambda line: line.idle_cause not in STANDBY_CAUSES).mapped('idle_hours'))
            worked = sum(lines.mapped('hours'))
            if hourly:
                quantity, source = (0.0, 'booking') if from_booking else (worked, 'diary')
            else:
                begin, finish = booking._jakh_period_moments(start, end)
                quantity = float_round(booking._jakh_period_quantity(begin, finish, booking.rate_basis) * booking.capacity_percent / 100,
                                       precision_digits=4)
                source = 'period'
            rows.append({'period_start': start, 'period_end': end, 'quantity': quantity, 'quantity_source': source,
                         'minimum_added': 0.0, 'worked_hours': worked, 'idle_hours': idle, 'standby_hours': standby,
                         'standby_quantity': standby if hourly else 0.0, 'lines': lines})
        if final and rows:
            last = rows[-1]
            if from_booking:
                last.update(quantity=max(booking.actual_hours, 0.0), worked_hours=max(booking.actual_hours, 0.0))
            total = sum(row['quantity'] for row in rows)
            if float_compare(booking.minimum_quantity, total, precision_digits=4) > 0:
                last['minimum_added'] = float_round(booking.minimum_quantity - total, precision_digits=4)
                last['quantity'] = float_round(last['quantity'] + last['minimum_added'], precision_digits=4)
        for row in rows:
            row['amount'] = currency.round(row['quantity'] * booking.unit_rate + row['standby_quantity'] * booking.standby_rate)
        return rows

    def _jakh_prepare_charges(self, final=False, until=None):
        """Charge the periods of this booking that are over (``final``: all of them, the booking being
        completed), and append corrections to periods already charged and accepted. Runs as superuser:
        callers check their role first."""
        self.ensure_one()
        booking = self.sudo()
        Charge = self.env['jakh.resource.charge'].sudo()
        currency = booking.company_id.currency_id
        if (not booking._jakh_charged_by_period() or booking.actual_cost_override
                or (currency.is_zero(booking.unit_rate) and currency.is_zero(booking.standby_rate))):
            # Finance's amount is charged once at completion; a zero rate charges nothing (hired-in units).
            return Charge
        lock_records(booking, budget=True)
        today = until or booking._jakh_local_today()
        created = Charge
        for row in booking._jakh_expected_charges(final):
            if not final and row['period_end'] >= today:
                continue
            family = Charge.search([('assignment_id', '=', booking.id), ('period_start', '=', row['period_start'])], order='id')
            original = family.filtered(lambda charge: not charge.correction_of_id)
            if not original:
                if not currency.is_zero(row['amount']):
                    created |= Charge._jakh_create(booking, row)
                continue
            live = family.filtered(lambda charge: charge.state != 'rejected')
            if original.amount_by_finance or live.filtered(lambda charge: charge.state == 'prepared'):
                # Finance has not decided on this period yet, or set the booking's cost itself.
                continue
            if not live:
                if not currency.is_zero(row['amount']):
                    created |= original._jakh_refresh(booking, row)
                continue
            if original.state == 'accepted':
                created |= original._jakh_correct(booking, row, live)
        if created and booking.state == 'completed':
            # A completed booking's actual cost follows its charges; a commitment above it is released.
            booking.invalidate_recordset(['charge_ids'])
            actual = currency.round(sum(booking.charge_ids.filtered(lambda charge: charge.state != 'rejected').mapped('amount')))
            super(BaseAssignment, booking).write({'actual_cost': actual})
            booking._jakh_release_unused(actual, max(booking.planned_quantity, booking.minimum_quantity))
        return created

    def _jakh_charge_set_by_finance(self):
        """The one charge of a booking whose actual cost Finance set with a reason: that amount, for the
        whole booking, dated its last day."""
        self.ensure_one()
        booking = self.sudo()
        Charge = self.env['jakh.resource.charge'].sudo()
        periods = booking._jakh_charge_periods()
        existing = Charge.search([('assignment_id', '=', booking.id), ('period_start', '=', periods[0][0]),
                                  ('correction_of_id', '=', False)], limit=1)
        if existing or booking.company_id.currency_id.is_zero(booking.actual_cost):
            return existing
        quantity = booking._jakh_actual_quantity()
        return Charge._jakh_create(booking, {
            'period_start': periods[0][0], 'period_end': periods[-1][1], 'quantity': quantity, 'quantity_source': 'booking',
            'minimum_added': 0.0, 'worked_hours': booking.actual_hours, 'idle_hours': 0.0, 'standby_hours': 0.0,
            'standby_quantity': 0.0, 'amount': booking.actual_cost, 'amount_by_finance': True,
            'lines': self.env['jakh.site.diary.equipment']}, reason=booking.actual_cost_reason)

    def _jakh_has_diary_hours(self):
        self.ensure_one()
        return bool(self.env['jakh.site.diary.equipment'].sudo().search_count(
            [('assignment_id', '=', self.id), ('diary_id.state', '=', 'approved')], limit=1))

    def _jakh_complete_by_charges(self):
        """Complete a plant booking: charge what is left (the final period carries the minimum), take the
        sum of its charges as its actual cost and release the commitment it no longer needs."""
        self.ensure_one()
        _ = self.env._
        if self.state == 'completed':
            return self.action_jakh_charges()
        booking = self.sudo()
        if self.state != 'approved' or not self.completion_reference:
            raise UserError(_('Complete an allocated booking with its completion evidence.'))
        if (booking.rate_basis == 'hour' and not booking.actual_cost_override and booking.actual_hours <= 0
                and not self._jakh_has_diary_hours()):
            raise UserError(_('Enter the actual hours of a machine charged by the hour that no approved site diary names.'))
        if booking.actual_cost_override:
            booking._jakh_charge_set_by_finance()
        else:
            booking._jakh_prepare_charges(final=True)
        booking.invalidate_recordset(['charge_ids'])
        charges = booking.charge_ids.filtered(lambda charge: charge.state != 'rejected')
        actual = booking.company_id.currency_id.round(sum(charges.mapped('amount')))
        final = charges.filtered('feed_id').sorted(lambda charge: (charge.period_end, charge.id))[-1:]
        self._transition(state='completed', actual_feed_id=final.feed_id.id, actual_cost=actual)
        # What the booking did not use is no longer committed; its charges carry its actual cost.
        quantity = sum(charges.filtered(lambda charge: charge.basis == booking.rate_basis).mapped('quantity'))
        self._jakh_release_unused(actual, max(quantity, booking.minimum_quantity))
        if len(charges) == 1 and final:
            return form_action(final.feed_id)
        return self.action_jakh_charges()

    def _jakh_prepare_all(self):
        """Prepare the charges of these bookings, each on its own: one that cannot be charged now (its WBS
        line closed, its project closed) is listed with the reason and the others go on."""
        created = self.env['jakh.resource.charge'].sudo()
        held = []
        for booking in self:
            record = booking.sudo()
            if record.state == 'completed' and not record.charge_ids:
                # Completed before charges by period, with one feed.
                continue
            try:
                with self.env.cr.savepoint():
                    created |= booking.with_company(record.company_id)._jakh_prepare_charges(final=record.state == 'completed')
            except (UserError, ValidationError, AccessError) as error:
                held.append('%s: %s' % (record.display_name, error.args[0] if error.args else error))
        return created, held

    def action_cancel(self):
        for row in self:
            if row.sudo().charge_ids.filtered(lambda charge: charge.state != 'rejected'):
                raise UserError(self.env._('%(booking)s has internal hire charges. Complete it with its evidence instead of '
                                           'cancelling it.', booking=row.display_name))
        return super().action_cancel()

    def _jakh_check_cost_change(self, amount, reason):
        super()._jakh_check_cost_change(amount, reason)
        if self.sudo().charge_ids.filtered(lambda charge: charge.state != 'rejected'):
            raise UserError(self.env._('This booking is charged month by month. Finance corrects a charge through a cost '
                                       'correction of its feed.'))

    def action_jakh_charges(self):
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id('jakh_resources.action_resource_charges')
        return action | {'domain': [('assignment_id', '=', self.id)], 'context': {}}


class ActualFeed(models.Model):
    _inherit = 'jakh.project.actual.feed'

    def _jakh_charge(self):
        """The internal hire charge this feed posts, read as superuser (empty for other feeds)."""
        self.ensure_one()
        return self.env['jakh.resource.charge'].sudo().search([('feed_id', '=', self.id)], limit=1)

    def _jakh_booking(self):
        booking = super()._jakh_booking()
        if booking:
            return booking
        feed = self.sudo()
        return (feed.correction_of_id or feed)._jakh_charge().assignment_id

    def _jakh_offset_analytic(self):
        """Plant cost recovered on an expense account (a recovery account) reduces the plant department's
        cost: its credit carries the plant cost centre (critique 27)."""
        feed = self.sudo()
        if feed.actual_type != 'plant' or feed.offset_account_id.account_type not in EXPENSE_ACCOUNT_TYPES:
            return super()._jakh_offset_analytic()
        centre = feed.company_id.jakh_plant_analytic_account_id
        if not centre:
            raise UserError(self.env._('Choose the plant cost centre (Purchase settings, Internal plant hire) before accepting plant '
                                       'cost recovered on an expense account: the recovery reduces the plant department\'s cost there.'))
        return {str(centre.id): 100}

    def _check_finance_configuration(self):
        result = super()._check_finance_configuration()
        if self.actual_type == 'plant' and self.offset_account_id.account_type in INCOME_ACCOUNT_TYPES:
            raise UserError(self.env._('Plant cost recovered from projects reduces plant cost: credit a recovery (expense) or '
                                       'clearing account, not income.'))
        return result

    def action_accept(self):
        require_role(self.env, ['group_manager', 'group_finance'])
        for row in self.filtered(lambda feed: feed.state == 'submitted'):
            charge = row._jakh_charge()
            if charge:
                # Locked since the charge was prepared: it posts on the first day of the next open period.
                day = charge._jakh_open_day(row.work_date, row.sudo().journal_id)
                if day != row.work_date:
                    row._jakh_post_on(day)
                    charge.write({'posting_date': day})
        return super().action_accept()


class ResCompany(models.Model):
    _inherit = 'res.company'

    jakh_plant_analytic_account_id = fields.Many2one(
        'account.analytic.account', string='Plant cost centre', groups='jakh_core.group_finance', ondelete='restrict',
        help='The plant department\'s analytic account. Internal hire recovered from projects on an expense (recovery) account '
             'is credited to it, so the plant department\'s cost is shown net of what projects paid.')


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    jakh_plant_analytic_account_id = fields.Many2one(related='company_id.jakh_plant_analytic_account_id', readonly=False,
                                                     groups='jakh_core.group_finance')
