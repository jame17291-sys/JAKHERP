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
quantity of the rate is charged on the final period. Each month of an hourly booking takes its own
evidence: approved diaries where they name the machine in that month; otherwise (a month before diaries
named machines on 31 October 2026, or one the site did not record) the actual hours the project manager
enters at completion, less the diary hours charged, which completion charges on the last such month and
which then stays its evidence. A booking returned early is ended then through "Returned early" (an
audited early close), so its final charge stops there; months charged beyond it are credited.

The monthly run (and the plant team's "Prepare internal hire charges", decision 3: no new rights; the
server checks the caller's role, refuses managed read-only users, writes as superuser and audits the
real user) charges every month that has ended except a booking's final one, which its completion
charges. Each charge prepares one verified plant feed that Finance accepts through the existing feed
path: Dr the project's cost account (project analytic account) / Cr a recovery account. The recovery
account is an expense account, so recovered plant cost reduces plant cost rather than counting as
revenue, and its credit carries the plant cost centre's analytic account (critique 27): the plant
register entry's clearing account when it is an expense account, otherwise its machine type's or
category's recovery account. An entry with neither keeps crediting its clearing account, and Data
quality (Z09) lists its bookings for Finance.

Charges are never edited. Hours approved late, causes decided again and holidays loaded later change
what a month should be charged: the next run appends a correction, a further charge or a credit
against the accepted feed (as feed corrections already are). The day count is frozen on the booking
with its rate, so a company changing its working week or month convention re-prices nothing. A charge
or correction Finance rejects stays rejected until what its month should be charged changes again, or
Finance or a Director prepares it again. A charge dated in a locked accounting period posts on the first
day of the next open one, also when the period was locked after the charge was prepared. Completing a
booking takes its charges, less the cost corrections Finance accepted against them, as its actual cost
and releases the commitment it no longer needs; a booking with charges is completed, not cancelled, and
Finance corrects its cost through its feeds rather than by typing it. When Finance set a booking's
actual cost after rejecting its charges, completion charges that amount once. Completed bookings are
looked at again for three months after they end; later changes are Finance's to post.

Items lent to projects (31 October 2026, plan E5; decision 5) are charged here too, without a booking:
returnable and serialised items by quantity and days at each project's "Returnable items on site", month
by month, from the opening balance and the dated stock moves of transfers (jakh_resources/models/returnables.py);
tools counted by quantity once, when they arrive on a project (a share of their value, capped, both company
settings). Their rate is the approved internal rate card of their product category, and their feeds use
Finance's journal and accounts for returnable items.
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

from .diary_plant import STANDBY_CAUSES, refuse_read_only
from .plant_categories import EXPENSE_ACCOUNT_TYPES

_logger = logging.getLogger(__name__)

# Who may run "Prepare internal hire charges": the plant team for the plant it keeps, project managers for
# their projects, Finance and Directors.
PREPARERS = ['group_plant', 'group_manager', 'group_project_manager', 'group_finance']
UNIT_LABELS = {'hour': 'hours', 'day': 'days', 'week': 'weeks', 'month': 'months', 'assignment': 'items'}
# Quantity and days of lent items, in the rate basis' unit (plan E5).
ITEM_UNIT_LABELS = {'day': 'item days', 'week': 'item weeks', 'month': 'item months', 'assignment': 'items'}
CHARGE_BASES = RATE_BASES + [('assignment', 'Once, when assigned')]
CHARGE_KINDS = [('hire', 'Plant booking'), ('returnable', 'Returnable items on site'), ('assignment', 'Tools assigned')]
INCOME_ACCOUNT_TYPES = ('income', 'income_other')
QUANTITY_SOURCES = [('period', 'The booked period'), ('diary', 'Approved site diaries'), ('booking', "The booking's actual hours")]
# Who may prepare again a charge or correction Finance rejected.
DECIDERS = ['group_manager', 'group_finance']
# Completed bookings are looked at again for this many months after they end (late diaries, causes decided
# again, rejected charges); later changes are Finance's to post as verified feeds.
COMPLETED_RESCAN_MONTHS = 3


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
    # Items lent to a project are charged quantity x days per location and item, tools once when they arrive (plan E5).
    kind = fields.Selection(CHARGE_KINDS, string='Charge for', required=True, readonly=True, default='hire', index=True)
    product_id = fields.Many2one('product.product', string='Returnable item', readonly=True, ondelete='restrict')
    stock_location_id = fields.Many2one('stock.location', string='Held at', readonly=True, ondelete='restrict')
    transfer_line_id = fields.Many2one('jakh.equipment.transfer.line', string='Transfer line', readonly=True, ondelete='restrict',
                                       index='btree_not_null', help='The arrival of tools this one-off charge is for.')
    period_start = fields.Date(string='From', required=True, readonly=True)
    period_end = fields.Date(string='To', required=True, readonly=True)
    basis = fields.Selection(CHARGE_BASES, string='Rate basis', required=True, readonly=True)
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
    # The card the charge was priced with, kept so a reimbursable contract item bills it at that card's client rate
    # whatever cards are approved or retired later (1 November 2026, plan M2).
    rate_id = fields.Many2one('jakh.equipment.rate', string='Internal rate card', readonly=True, ondelete='restrict', groups=FINANCIAL,
                              help='The approved card the charge was priced with: the booking\'s card frozen at allocation, or for '
                                   'returnable items their category\'s card in force on the charge\'s first day.')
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
        '(stock_location_id, product_id, period_start) WHERE correction_of_id IS NULL AND product_id IS NOT NULL AND transfer_line_id IS NULL',
        'A returnable item is charged once per location and period; later changes are corrections.')
    _one_tool_assignment = models.UniqueIndex('(transfer_line_id) WHERE correction_of_id IS NULL AND transfer_line_id IS NOT NULL',
                                              'Tools are charged once when they arrive.')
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
            'rate_id': booking.sudo().rate_id.id, 'amount': row['amount'], 'amount_by_finance': row.get('amount_by_finance', False),
            # A correction is reported where its original was, whatever the machine's category says now.
            'cost_type': correction_of.cost_type if correction_of else resource._jakh_cost_type(),
            'cost_source': correction_of.cost_source if correction_of else booking._jakh_cost_source(),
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
        elif booking:
            journal, expense, clearing = resource._jakh_cost_accounts()
            # Internal hire is credited to a recovery (expense) account where there is one (critique 27).
            clearing = resource._jakh_recovery_account() or clearing
        else:
            # Items lent to projects: Finance's journal and accounts for returnable items (plan E5).
            journal, expense, clearing = charge.company_id._jakh_returnable_accounts()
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
            'resource_reference': resource.source_reference if booking else (charge.product_id.default_code or charge.product_id.name),
            'quantity': abs(charge.quantity) + abs(charge.standby_quantity) or 1.0,
            'unit_label': UNIT_LABELS[charge.basis] if booking else ITEM_UNIT_LABELS[charge.basis],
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
            'period_end': row['period_end'], 'quantity_source': row['quantity_source'], 'quantity': row['quantity'],
            'minimum_added': row['minimum_added'], 'worked_hours': row['worked_hours'], 'idle_hours': row['idle_hours'],
            'standby_hours': row['standby_hours'], 'standby_quantity': row['standby_quantity'], 'amount': row['amount'],
            'amount_by_finance': row.get('amount_by_finance', False), 'reason': row.get('reason', False),
            'diary_line_ids': [Command.set(row['lines'].ids)], 'prepared_by': self.env.uid, 'prepared_at': fields.Datetime.now(),
        })
        self._jakh_post()
        return self

    def _jakh_differs(self, row):
        """Whether ``row`` charges this charge's period otherwise than this charge did."""
        self.ensure_one()
        charge = self.sudo()
        return (not charge.company_id.currency_id.is_zero(row['amount'] - charge.amount)
                or any(float_compare(row[name], charge[name], precision_digits=4)
                       for name in ('quantity', 'standby_quantity', 'minimum_added')))

    def _jakh_correct(self, booking, row, live, again=False):
        """Append what changed since this period's charges were accepted: a further charge, or credits
        against the accepted feeds of the period (the original first), each at most what is left of it.
        A change Finance rejected is not proposed again (``again``: it is) until the period changes again."""
        self.ensure_one()
        currency = booking.company_id.currency_id
        Charge = self.browse()
        delta = currency.round(row['amount'] - sum(live.mapped('amount')))
        if currency.is_zero(delta):
            return Charge
        refused = self.sudo().correction_ids.filtered(lambda charge: charge.state == 'rejected' and charge.id > max(live.ids))
        if refused and not again:
            latest = max(refused.mapped('prepared_at'))
            if currency.compare_amounts(sum(refused.filtered(lambda charge: charge.prepared_at == latest).mapped('amount')), delta) == 0:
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

    # List header buttons pass a recordset even when no rows are selected.
    def action_jakh_prepare_charges(self):
        """Prepare the internal hire charges of every month that has ended, for the bookings the caller may
        read (decision 3: plant, project managers, Finance and Directors; no new rights)."""
        require_role(self.env, PREPARERS)
        refuse_read_only(self.env)
        _ = self.env._
        bookings = self.env['jakh.resource.assignment'].search([('state', 'in', ('approved', 'completed')),
                                                                ('resource_id.kind', '=', 'plant'), ('rate_basis', '!=', False)])
        charges, held = bookings._jakh_prepare_all()
        # Items lent to the projects the caller may read (plan E5).
        projects = self.env['project.project'].search([('jakh_returnable_location_id', '!=', False)])
        for company in projects.company_id:
            items, waiting = self.sudo().with_company(company)._jakh_prepare_returnables(company, projects.filtered(
                lambda project: project.company_id == company))
            charges |= items
            held += waiting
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

    def action_jakh_prepare_again(self):
        """Finance or a Director prepares again a charge or correction Finance rejected, which the monthly
        run leaves rejected while its period does not change. Runs as superuser after the role check."""
        require_role(self.env, DECIDERS)
        refuse_read_only(self.env)
        self.check_access('read')
        created = self.browse()
        for charge in self.sudo():
            if charge.state != 'rejected':
                raise UserError(self.env._('Only a charge Finance rejected is prepared again.'))
            booking = charge.assignment_id
            family = charge.correction_of_id or charge
            if family.correction_ids.filtered(lambda row: row.state == 'prepared'):
                raise UserError(self.env._('Finance decides on what this month already waits for first.'))
            if charge.amount_by_finance or not booking:
                # Finance's own amount for the booking, or items lent to a project: posted again as it is.
                charge.write({'prepared_by': self.env.uid, 'prepared_at': fields.Datetime.now()})
                charge._jakh_post()
                created |= charge
            else:
                created |= booking.with_company(booking.company_id)._jakh_prepare_charges(final=booking.state == 'completed', again=charge)
            if booking and booking.state == 'completed':
                booking._jakh_settle_charges()
            self.env['jakh.audit.event']._append(charge.company_id, 'resource_charge.prepared_again', charge, {'booking': booking.id})
        if not created:
            raise UserError(self.env._('Nothing to prepare again: the month is charged as it should be.'))
        return {'type': 'ir.actions.act_window', 'res_model': self._name, 'view_mode': 'list,form',
                'views': [(False, 'list'), (False, 'form')], 'name': self.env._('Internal hire charges prepared'),
                'domain': [('id', 'in', created.ids)]}

    @api.model
    def _cron_jakh_prepare_charges(self):
        """Monthly: charge every allocated plant booking for the months that have ended, and append the
        corrections that late diary approvals, causes decided again or holidays loaded later call for."""
        for company in self.env['res.company'].sudo().search([]):
            bookings = self.env['jakh.resource.assignment'].sudo().with_company(company).search([
                ('company_id', '=', company.id), ('state', 'in', ('approved', 'completed')),
                ('resource_id.kind', '=', 'plant'), ('rate_basis', '!=', False)])
            charges, held = bookings._jakh_prepare_all()
            items, waiting = self.sudo().with_company(company)._jakh_prepare_returnables(company)
            charges |= items
            held += waiting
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
        # A month of an hourly booking charged from the booking's actual hours keeps that evidence, also
        # once a diary approved after that names the machine in it: those actual hours counted it.
        from_booking = set(booking.charge_ids.filtered(
            lambda charge: charge.quantity_source == 'booking' and not charge.correction_of_id and charge.state != 'rejected'
        ).mapped('period_start'))
        rows = []
        for start, end in periods:
            lines = Lines.search(approved + [('diary_id.date', '>=', start), ('diary_id.date', '<=', end)])
            if hourly and (not lines or start in from_booking):
                # No approved diary names the machine this month: the booking's actual hours are its evidence.
                lines = Lines
            confirmed = lines.filtered('cause_confirmed_by')
            standby = sum(confirmed.filtered(lambda line: line.idle_cause in STANDBY_CAUSES).mapped('idle_hours'))
            idle = sum(confirmed.filtered(lambda line: line.idle_cause not in STANDBY_CAUSES).mapped('idle_hours'))
            worked = sum(lines.mapped('hours'))
            if hourly:
                quantity, source = (worked, 'diary') if lines else (0.0, 'booking')
            else:
                begin, finish = booking._jakh_period_moments(start, end)
                quantity = float_round(booking._jakh_period_quantity(begin, finish, booking.rate_basis) * booking.capacity_percent / 100,
                                       precision_digits=4)
                source = 'period'
            rows.append({'period_start': start, 'period_end': end, 'quantity': quantity, 'quantity_source': source,
                         'minimum_added': 0.0, 'worked_hours': worked, 'idle_hours': idle, 'standby_hours': standby,
                         'standby_quantity': standby if hourly else 0.0, 'lines': lines})
        if final and rows:
            booked = [row for row in rows if row['quantity_source'] == 'booking']
            if booked:
                # The actual hours entered at completion are the booking's hours: what the diaries charged
                # is taken off, and the rest is charged on the last month no diary covers.
                diary_hours = sum(row['worked_hours'] for row in rows if row['quantity_source'] == 'diary')
                rest = float_round(max(booking.actual_hours - diary_hours, 0.0), precision_digits=4)
                booked[-1].update(quantity=rest, worked_hours=rest)
            last = rows[-1]
            total = sum(row['quantity'] for row in rows)
            if float_compare(booking.minimum_quantity, total, precision_digits=4) > 0:
                last['minimum_added'] = float_round(booking.minimum_quantity - total, precision_digits=4)
                last['quantity'] = float_round(last['quantity'] + last['minimum_added'], precision_digits=4)
        for row in rows:
            row['amount'] = currency.round(row['quantity'] * booking.unit_rate + row['standby_quantity'] * booking.standby_rate)
        return rows

    def _jakh_uncovered_periods(self):
        """The months of an hourly booking that no approved site diary covers, whose hours come from the
        booking's actual hours."""
        self.ensure_one()
        if self.sudo().rate_basis != 'hour':
            return []
        return [(row['period_start'], row['period_end']) for row in self._jakh_expected_charges(True) if row['quantity_source'] == 'booking']

    def _jakh_prepare_charges(self, final=False, until=None, again=None):
        """Charge the periods of this booking that are over (``final``: all of them, the booking being
        completed), and append corrections to periods already charged and accepted. A charge or change
        Finance rejected stays rejected while its period does not change, unless ``again`` is that charge.
        Runs as superuser: callers check their role first."""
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
        rows = booking._jakh_expected_charges(final)
        # Months charged before the booking was ended early are no longer the booking's: nothing is due.
        current = {start for start, _end in booking._jakh_charge_periods()}
        for original in booking.charge_ids.filtered(lambda charge: not charge.correction_of_id and charge.period_start not in current):
            rows.append({'period_start': original.period_start, 'period_end': original.period_end, 'quantity': 0.0,
                         'quantity_source': original.quantity_source, 'minimum_added': 0.0, 'worked_hours': 0.0, 'idle_hours': 0.0,
                         'standby_hours': 0.0, 'standby_quantity': 0.0, 'lines': self.env['jakh.site.diary.equipment'], 'amount': 0.0,
                         'gone': True})
        for row in rows:
            if not final and not row.get('gone') and row['period_end'] >= today:
                continue
            family = Charge.search([('assignment_id', '=', booking.id), ('period_start', '=', row['period_start'])], order='id')
            original = family.filtered(lambda charge: not charge.correction_of_id)
            asked = bool(again) and again.period_start == row['period_start']
            if not original:
                if not currency.is_zero(row['amount']):
                    created |= Charge._jakh_create(booking, row)
                continue
            live = family.filtered(lambda charge: charge.state != 'rejected')
            if original.amount_by_finance or live.filtered(lambda charge: charge.state == 'prepared'):
                # Finance has not decided on this period yet, or set the booking's cost itself.
                continue
            if not live:
                # Finance rejected the period's charge: it stays rejected until the period changes.
                if not currency.is_zero(row['amount']) and (asked or original._jakh_differs(row)):
                    created |= original._jakh_refresh(booking, row)
                continue
            if original.state == 'accepted':
                created |= original._jakh_correct(booking, row, live, again=asked)
        if booking.state == 'completed':
            booking.invalidate_recordset(['charge_ids'])
            booking._jakh_settle_charges()
        return created

    def _jakh_charge_set_by_finance(self):
        """The one charge of a booking whose actual cost Finance set with a reason: that amount, for the
        whole booking, dated its last day. Finance's reason stays on the booking, which the plant team
        does not read; the charge says only that Finance set the amount. A first month's charge Finance
        rejected before setting the cost carries Finance's amount now."""
        self.ensure_one()
        booking = self.sudo()
        Charge = self.env['jakh.resource.charge'].sudo()
        periods = booking._jakh_charge_periods()
        existing = Charge.search([('assignment_id', '=', booking.id), ('period_start', '=', periods[0][0]),
                                  ('correction_of_id', '=', False)], limit=1)
        if (existing and existing.state != 'rejected') or booking.company_id.currency_id.is_zero(booking.actual_cost):
            return existing
        row = {'period_start': periods[0][0], 'period_end': periods[-1][1], 'quantity': booking._jakh_actual_quantity(),
               'quantity_source': 'booking', 'minimum_added': 0.0, 'worked_hours': booking.actual_hours, 'idle_hours': 0.0,
               'standby_hours': 0.0, 'standby_quantity': 0.0, 'amount': booking.actual_cost, 'amount_by_finance': True,
               'reason': self.env._('Actual cost set by Finance'), 'lines': self.env['jakh.site.diary.equipment']}
        if existing:
            return existing._jakh_refresh(booking, row)
        return Charge._jakh_create(booking, row, reason=row['reason'])

    def _jakh_charged_cost(self):
        """What this booking's charges cost its project: the charges Finance did not reject, less the cost
        corrections Finance accepted against their feeds (critique 34: Finance corrects a charge through
        its feed)."""
        self.ensure_one()
        booking = self.sudo()
        charges = booking.charge_ids.filtered(lambda charge: charge.state != 'rejected')
        feeds = booking.charge_ids.feed_id
        corrected = self.env['jakh.project.actual.feed'].sudo().search([
            ('correction_of_id', 'in', feeds.ids), ('state', '=', 'accepted'), ('id', 'not in', feeds.ids)])
        return booking.company_id.currency_id.round(sum(charges.mapped('amount')) - sum(corrected.mapped('amount')))

    def _jakh_settle_charges(self):
        """A completed booking's actual cost follows its charges and Finance's corrections of them; the
        part of its commitment above that is released, keeping the quantity its charges charged."""
        self.ensure_one()
        booking = self.sudo()
        actual = booking._jakh_charged_cost()
        if booking.company_id.currency_id.compare_amounts(actual, booking.actual_cost):
            super(BaseAssignment, booking).write({'actual_cost': actual})
        charges = booking.charge_ids.filtered(lambda charge: charge.state != 'rejected' and charge.basis == booking.rate_basis)
        booking._jakh_release_unused(actual, max(sum(charges.mapped('quantity')), booking.minimum_quantity))
        return actual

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
        currency = booking.company_id.currency_id
        # A unit at a zero rate (hired in or borrowed, plan E6) is charged nothing, so it needs no hours to complete.
        rated = not (currency.is_zero(booking.unit_rate) and currency.is_zero(booking.standby_rate))
        if booking.rate_basis == 'hour' and not booking.actual_cost_override and booking.actual_hours <= 0 and rated:
            uncovered = booking._jakh_uncovered_periods()
            if uncovered:
                raise UserError(_('Enter the actual hours of %(booking)s: no approved site diary names the machine from %(start)s '
                                  'to %(end)s.', booking=booking.display_name, start=format_date(self.env, uncovered[0][0]),
                                  end=format_date(self.env, uncovered[0][1])))
        if booking.actual_cost_override:
            booking._jakh_charge_set_by_finance()
        else:
            booking._jakh_prepare_charges(final=True)
        booking.invalidate_recordset(['charge_ids'])
        charges = booking.charge_ids.filtered(lambda charge: charge.state != 'rejected')
        final = charges.filtered('feed_id').sorted(lambda charge: (charge.period_end, charge.id))[-1:]
        self._transition(state='completed', actual_feed_id=final.feed_id.id)
        # What the booking did not use is no longer committed; its charges carry its actual cost.
        booking._jakh_settle_charges()
        if len(charges) == 1 and final:
            return form_action(final.feed_id)
        return self.action_jakh_charges()

    def _jakh_prepare_all(self):
        """Prepare the charges of these bookings, each on its own: one that cannot be charged now (its WBS
        line closed, its project closed) is listed with the reason and the others go on."""
        created = self.env['jakh.resource.charge'].sudo()
        held = []
        since = fields.Datetime.now() - relativedelta(months=COMPLETED_RESCAN_MONTHS)
        for booking in self:
            record = booking.sudo()
            if record.state == 'completed' and ((not record.charge_ids and record.actual_feed_id) or record.end_at < since):
                # Completed before charges by period, with one feed; or ended long ago: Finance posts what changes.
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
                raise UserError(self.env._('%(booking)s has internal hire charges. Record when the machine was returned if it came '
                                           'back early, and complete the booking with its evidence instead of cancelling it.',
                                           booking=row.display_name))
        return super().action_cancel()

    def action_jakh_return_early(self):
        """Open the dialog in which the project manager records that the machine came back early."""
        self.ensure_one()
        require_role(self.env, ['group_manager', 'group_project_manager'])
        self.check_access('write')
        return {'type': 'ir.actions.act_window', 'res_model': 'jakh.resource.early.return', 'view_mode': 'form',
                'views': [(False, 'form')], 'target': 'new', 'name': self.env._('Returned early'),
                'context': {'jakh_assignment_id': self.id}}

    def _jakh_return_early(self, moment, reason):
        """The project manager records that the booked unit came back before its booking ended: the booking
        ends then (the audited early close), so its final charge stops there, months charged beyond it are
        credited and the rest of its commitment is released. Allocated bookings cannot otherwise change their
        timing, and a booking with charges cannot be cancelled."""
        self.ensure_one()
        _ = self.env._
        require_role(self.env, ['group_manager', 'group_project_manager'])
        refuse_read_only(self.env)
        self.check_access('write')
        self.project_id._jakh_assert_open()
        if self.state != 'approved':
            raise UserError(_('Record the early return of an allocated booking.'))
        if moment > fields.Datetime.now():
            raise UserError(_('Record a return that has happened.'))
        return self._jakh_close_at(moment, reason)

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

    def _jakh_settle_bookings(self):
        """Completed bookings charged by period whose charges these feeds post or correct: their actual
        cost and commitment follow Finance's decision at once."""
        bookings = self.env['jakh.resource.assignment'].sudo()
        for feed in self.sudo():
            booking = (feed.correction_of_id or feed)._jakh_charge().assignment_id
            if booking.state == 'completed':
                bookings |= booking
        for booking in bookings:
            booking._jakh_settle_charges()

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
        result = super().action_accept()
        self._jakh_settle_bookings()
        return result

    def action_reject(self):
        result = super().action_reject()
        self._jakh_settle_bookings()
        return result


class ResourceEarlyReturn(models.TransientModel):
    _name = 'jakh.resource.early.return'
    _description = 'Record the early return of a booked unit'

    assignment_id = fields.Many2one('jakh.resource.assignment', string='Booking', required=True, readonly=True, ondelete='cascade')
    returned_at = fields.Datetime(string='Returned on', required=True, default=fields.Datetime.now,
                                  help='When the unit left the project. The booking ends then; its charges stop there.')
    reason = fields.Text(string='Reason', required=True, help='Why it came back before its booking ended. Kept on the booking and in the audit trail.')

    @api.model
    def default_get(self, fields_list):
        values = super().default_get(fields_list)
        booking = self.env['jakh.resource.assignment'].browse(self.env.context.get('jakh_assignment_id')).exists()
        if booking:
            booking.check_access('read')
            values['assignment_id'] = booking.id
        return values

    def action_apply(self):
        self.ensure_one()
        self.assignment_id._jakh_return_early(self.returned_at, self.reason)
        return {'type': 'ir.actions.act_window_close'}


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
