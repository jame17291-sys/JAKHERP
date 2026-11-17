"""How each contract line is measured, and the quantities certificates propose (1 November 2026, plan M2;
design 2.3 and 2.8; critique 49).

A contract line is measured one of five ways:
- remeasured (the default, and every line that existed before): the QS measures the cumulative quantity;
- lump sum by milestones: the share of the line's milestones achieved by the certificate date, each one
  confirmed with its evidence;
- time-related: the months elapsed since the line's start date over its duration, or the project's physical
  progress where the contract says its time-related lines follow progress (measured without the lines no
  schedule measures: preliminaries, and lines whose items are paid by time or by cost);
- % complete: the accepted schedule progress of the line's WBS line;
- reimbursable: the actual cost posted to the line, plus its markup; head-office overhead allocated to the
  project is never billed. Plant the company owns or leases is billed at the client rate of the internal rate
  card its charge was priced with (jakh_resources), never at the internal cost rate, and a plant charge without
  a client rate is not billed. The quantity is rounded down to the six decimals it holds, so the client is
  never billed above cost plus markup.

Preparing a certificate proposes the cumulative quantity of every line that is not remeasured, and "Propose
quantities" proposes them again while the certificate is a draft. The QS can still change them, within the
existing checks: never below what was certified before, never above the contract quantity. A certificate
cannot pass the contract quantity (services.certificate_amounts), so a proposal stops there and says the line
needs a variation: a reimbursable line whose cost and markup pass the line's value, or a time-related line past
its duration, which an extension of time extends only through a variation (critique 49), until approved owner
variations on the line cover what it passes. How a quantity was proposed is said without amounts, markups or
cost ratios, which are financial data (the proposed value).

Milestones are set while the contract is in Finance configuration and total 100% of a lump-sum line. The project
manager, the QS or a Director confirms one achieved with its evidence, its own files, which are then locked. The
approval of a certificate certifies the milestones its quantity bills (those certified before first, then each
achieved by its date in order, while the billed share covers it), records the day, and from then on the
milestone does not change. A confirmation can be reopened until then, but not while a submitted certificate
dated on or after its day waits for approval.

A contract may cap mobilisation: while its final account is not approved, a certificate whose mobilisation
lines pass that share of the revised contract value carries a warning with the figures on the certificate
(financial data) and, without them, in its history. It does not block the certificate.
"""
import math
from datetime import timedelta
from decimal import ROUND_DOWN, Decimal

from dateutil.relativedelta import relativedelta

from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.addons.jakh_assurance.models.documents import claim_photos
from odoo.addons.jakh_core.workflow import has_server_defaults
from odoo.tools.float_utils import float_compare, float_round

from .commercial import MeasurementLine as OriginalMeasurement
from .procurement import FINANCIAL, creation_parents, lock_editable, lock_records, require_role


MEASUREMENT_METHODS = [
    ('remeasured', 'Remeasured'), ('lump_sum', 'Lump sum by milestones'), ('time_related', 'Time-related'),
    ('percent_complete', '% complete'), ('reimbursable', 'Reimbursable'),
]
PRELIM_CHARGES = [('fixed', 'Fixed charge'), ('time_related', 'Time-related charge'), ('removal', 'Removal charge')]
# What a certificate line's proposal writes; only the proposal itself sets these.
PROPOSAL_FIELDS = {'proposed_quantity', 'proposal_basis', 'needs_variation', 'proposed_value'}
# Who sets milestones up and who confirms them achieved.
MILESTONE_EDITORS = ['group_manager', 'group_finance', 'group_commercial']
MILESTONE_CONFIRMERS = ['group_manager', 'group_project_manager', 'group_commercial']
FINAL_ACCOUNT_DONE = ('approved', 'closed')


def months_elapsed(start, as_of):
    """Calendar months from the start of ``start`` to the end of ``as_of``: whole months, plus the share of the
    month under way (1 January to 31 March is 3; 15 January to 31 March is 2 and 17 days of 31)."""
    end = as_of + timedelta(days=1)
    if end <= start:
        return 0.0
    gap = relativedelta(end, start)
    months = gap.years * 12 + gap.months
    anchor = start + relativedelta(months=months)
    following = start + relativedelta(months=months + 1)
    return months + (end - anchor).days / (following - anchor).days


def _number(value, digits=2):
    return ('%%.%df' % digits % value).rstrip('0').rstrip('.')


class ProjectContractMeasurement(models.Model):
    _inherit = 'jakh.project.contract'

    time_related_basis = fields.Selection([('time', 'Months elapsed'), ('progress', 'Physical progress')], string='Time-related lines follow',
                                          required=True, default='time',
                                          help='Months elapsed: a time-related line is certified by the months since its start date over its '
                                               'duration. Physical progress: by the accepted physical progress of the project, where the contract '
                                               'says so.')
    mobilisation_cap_percent = fields.Float(string='Mobilisation cap (%)', digits=(16, 2), default=0, groups=FINANCIAL,
                                            help='The most the mobilisation lines may be certified before completion, as a share of the revised '
                                                 'contract value. A certificate above it carries a warning until the final account is approved. '
                                                 'Zero: no cap.')

    @api.constrains('mobilisation_cap_percent')
    def _check_mobilisation_cap(self):
        for contract in self.sudo():
            cap = contract.mobilisation_cap_percent
            if not math.isfinite(cap) or not 0 <= cap <= 100:
                raise ValidationError(_('The mobilisation cap is a percentage between zero and 100.'))

    def action_activate(self):
        for contract in self:
            contract.line_ids._jakh_check_measurement()
        return super().action_activate()

    def _jakh_completed(self):
        """Whether the contract reached completion: its final account is approved or closed."""
        self.ensure_one()
        return bool(self.env['jakh.project.final.account'].sudo().search_count([
            ('contract_id', '=', self.id), ('state', 'in', FINAL_ACCOUNT_DONE)]))


class ContractLineMeasurement(models.Model):
    _inherit = 'jakh.project.contract.line'

    contract_state = fields.Selection(related='contract_id.state', string='Contract status')
    measurement_method = fields.Selection(MEASUREMENT_METHODS, string='Measured by', required=True, default='remeasured',
                                          help='How certificates propose this item\'s cumulative quantity. Remeasured: the QS measures it. '
                                               'Lump sum by milestones: the share of its milestones achieved. Time-related: the months '
                                               'elapsed over its duration, or the project\'s physical progress where the contract says so. '
                                               '% complete: the accepted progress of its WBS line. Reimbursable: its actual cost plus its '
                                               'markup.')
    prelims_charge_type = fields.Selection(PRELIM_CHARGES, string='Preliminaries charge', compute='_compute_prelims_defaults', store=True,
                                           readonly=False, help='Fixed, time-related or removal: taken from its preliminaries WBS line.')
    is_mobilisation = fields.Boolean(string='Mobilisation item', compute='_compute_prelims_defaults', store=True, readonly=False,
                                     help='Counted against the contract\'s mobilisation cap. Set for items on a mobilisation WBS line.')
    start_date = fields.Date(string='Start date', help='A time-related item is certified by the months from this day.')
    duration_months = fields.Float(string='Duration (months)', digits=(16, 2),
                                   help='The months a time-related item runs. Past them, certifying more needs a variation.')
    reimbursable_markup_percent = fields.Float(string='Markup (%)', digits=(16, 2), default=0, groups=FINANCIAL,
                                               help='Added to the actual cost a reimbursable item is certified for. Plant billed at a '
                                                    'client rate takes no markup.')
    milestone_ids = fields.One2many('jakh.contract.line.milestone', 'contract_line_id', string='Milestones')
    milestone_percent = fields.Float(string='Milestones total (%)', compute='_compute_milestone_percent', digits=(16, 2))

    @api.depends('wbs_id.prelims_charge_type', 'wbs_id.prelims_heading')
    def _compute_prelims_defaults(self):
        for line in self:
            # An active contract keeps what it was approved with.
            if line.contract_id.state not in (False, 'draft'):
                line.prelims_charge_type = line.prelims_charge_type
                line.is_mobilisation = line.is_mobilisation
                continue
            line.prelims_charge_type = line.wbs_id.prelims_charge_type or False
            line.is_mobilisation = line.wbs_id.prelims_heading == 'mobilisation'

    @api.depends('milestone_ids.percent')
    def _compute_milestone_percent(self):
        for line in self:
            line.milestone_percent = sum(line.milestone_ids.mapped('percent'))

    @api.constrains('duration_months', 'reimbursable_markup_percent', 'measurement_method', 'start_date')
    def _check_measurement_terms(self):
        for line in self.sudo():
            values = (line.duration_months, line.reimbursable_markup_percent)
            if not all(math.isfinite(value) and value >= 0 for value in values) or line.reimbursable_markup_percent > 1000:
                raise ValidationError(_('A duration and a markup cannot be negative; a markup is at most 1000%.'))

    def _jakh_check_measurement(self):
        """What Finance approval needs to measure each line by its method."""
        for line in self.sudo():
            method = line.measurement_method
            if method == 'lump_sum' and float_compare(sum(line.milestone_ids.mapped('percent')), 100, precision_digits=2):
                raise ValidationError(_('%s is a lump sum by milestones: its milestones must total 100%%.', line.code))
            if method != 'lump_sum' and line.milestone_ids:
                raise ValidationError(_('%s has milestones: measure it as a lump sum by milestones, or remove them.', line.code))
            if method == 'time_related' and line.contract_id.time_related_basis == 'time' and (not line.start_date or line.duration_months <= 0):
                raise ValidationError(_('%s is time-related: give its start date and its duration in months.', line.code))
            if method == 'reimbursable' and line.unit_price <= 0:
                raise ValidationError(_('%s is reimbursable: it needs a rate, which its cost and markup are certified against.', line.code))

    def action_open_measurement(self):
        self.ensure_one()
        self.check_access('read')
        return {'type': 'ir.actions.act_window', 'name': self.env._('How %s is measured', self.code),
                'res_model': self._name, 'res_id': self.id, 'view_mode': 'form',
                'views': [(self.env.ref('jakh_operations.contract_line_measurement_form').id, 'form')], 'target': 'new'}

    def action_open_milestones(self):
        """The item's milestones in full, to attach evidence and confirm them achieved."""
        self.ensure_one()
        self.check_access('read')
        return {'type': 'ir.actions.act_window', 'name': self.env._('Milestones of %s', self.code), 'res_model': 'jakh.contract.line.milestone',
                'view_mode': 'list,form', 'domain': [('contract_line_id', '=', self.id)], 'target': 'current',
                'views': [(self.env.ref('jakh_operations.contract_milestone_list').id, 'list'),
                          (self.env.ref('jakh_operations.contract_milestone_form').id, 'form')]}

    # What a certificate proposes.

    def _jakh_proposal(self, as_of, prior):
        """The cumulative quantity a certificate dated ``as_of`` proposes for this line: a dict of ``quantity``
        (capped at the contract quantity, never below ``prior``, what was certified before), ``basis`` (how,
        without amounts), ``needs_variation`` and, for reimbursable lines, ``value``. None for remeasured lines."""
        self.ensure_one()
        line = self.sudo()
        method = line.measurement_method
        if method == 'remeasured':
            return None
        limit = line._jakh_measurement_limit(as_of)
        notes, needs_variation, value = [], False, 0.0
        quantity = None  # None: nothing to propose from, so the line keeps what was certified before
        if method == 'lump_sum':
            milestones = line.milestone_ids
            achieved = milestones.filtered(lambda row: row.state in ('achieved', 'certified') and row.achieved_on and row.achieved_on <= as_of)
            share = min(sum(achieved.mapped('percent')), 100) / 100
            quantity = limit * share
            notes.append(self.env._('%(achieved)s of %(total)s milestones achieved: %(percent)s%% of the item.', achieved=len(achieved),
                                    total=len(milestones), percent=_number(share * 100)))
        elif method == 'time_related' and line.contract_id.time_related_basis == 'progress':
            project = line.contract_id.project_id
            percent = self.env['jakh.construction.control'].sudo()._physical_percent(project, as_of, line._jakh_unscheduled_wbs())
            if percent is None:
                notes.append(self.env._('The project has no complete physical progress at this date: measure it, or accept progress '
                                        'for every line.'))
            else:
                quantity = limit * min(percent, 100) / 100
                notes.append(self.env._('Physical progress of the project: %s%%.', _number(percent)))
        elif method == 'time_related':
            if not line.start_date or line.duration_months <= 0:
                notes.append(self.env._('Give its start date and duration to propose it.'))
            else:
                elapsed = months_elapsed(line.start_date, as_of)
                quantity = limit * elapsed / line.duration_months
                notes.append(self.env._('%(elapsed)s of %(duration)s months.', elapsed=_number(elapsed), duration=_number(line.duration_months)))
                if float_compare(elapsed, line.duration_months, precision_digits=4) > 0:
                    if line._jakh_variations_cover((quantity - limit) * line.unit_price, as_of):
                        notes.append(self.env._('It is past its duration; approved variations cover the extension.'))
                    else:
                        needs_variation = True
                        notes.append(self.env._('It is past its duration: an extension of time is certified through a variation.'))
        elif method == 'percent_complete':
            status = self.env['jakh.project.schedule.progress'].sudo().search([
                ('wbs_id', '=', line.wbs_id.id), ('state', '=', 'accepted'), ('as_of_date', '<=', as_of)],
                order='as_of_date desc, id desc', limit=1)
            if not status:
                notes.append(self.env._('Its WBS line has no accepted progress at this date.'))
            else:
                quantity = limit * min(status.progress_percent, 100) / 100
                notes.append(self.env._('Accepted progress of its WBS line: %s%%.', _number(status.progress_percent)))
        elif method == 'reimbursable':
            cost, agreed, unbilled = line._jakh_reimbursable_amounts(line._jakh_reimbursable_facts(as_of))
            value = line.currency_id.round(cost * (1 + line.reimbursable_markup_percent / 100) + agreed)
            if line.unit_price <= 0:
                notes.append(self.env._('It has no rate to certify its cost against.'))
            else:
                # Down to the six decimals a quantity holds: the client is never billed above cost plus markup.
                quantity = float((Decimal(str(value)) / Decimal(str(line.unit_price))).quantize(Decimal('0.000001'), rounding=ROUND_DOWN))
                # The markup and how far cost runs past the value are financial data (proposed_value), not said here.
                notes.append(self.env._('Actual cost to date with its markup, over the item\'s rate.'))
                if float_compare(quantity, limit, precision_digits=6) > 0:
                    if line._jakh_variations_cover(value - limit * line.unit_price, as_of):
                        notes.append(self.env._('It is above the item\'s value; approved variations cover the difference.'))
                    else:
                        needs_variation = True
                        notes.append(self.env._('It is above the item\'s value: certifying more needs a variation.'))
            if unbilled:
                notes.append(self.env._('%s plant charges have no client rate and are not billed: internal cost rates never are.', len(unbilled)))
        if quantity is None:
            quantity = prior
        # A certificate never passes the contract quantity (services.certificate_amounts) nor goes below what was certified.
        quantity = min(quantity, limit)
        if float_compare(quantity, prior, precision_digits=6) < 0:
            notes.append(self.env._('Below what was certified before, which it keeps: a reduction goes through a variation or a credit.'))
            quantity = prior
        return {'quantity': float_round(quantity, precision_digits=6), 'basis': ' '.join(notes),
                'needs_variation': needs_variation, 'value': value}

    def _jakh_unscheduled_wbs(self):
        """WBS line ids of this item's project that no schedule measures, which the physical progress time-related
        items follow leaves out: preliminaries lines, and lines whose items of this contract are all paid by time
        or by cost (time-related or reimbursable), such as the item's own."""
        self.ensure_one()
        contract = self.sudo().contract_id
        prelims = self.env['jakh.wbs'].sudo().search([('project_id', '=', contract.project_id.id), ('jakh_is_prelims', '=', True)])
        by_time_or_cost = contract.line_ids.filtered(lambda item: item.measurement_method in ('time_related', 'reimbursable'))
        return set(prelims.ids) | set((by_time_or_cost.wbs_id - (contract.line_ids - by_time_or_cost).wbs_id).ids)

    def _jakh_variations_cover(self, excess, as_of):
        """Whether owner variations adding to this item, approved and dated by ``as_of``, cover ``excess``: what its
        time or its cost and markup pass its value by. They are certified through their own certificate lines."""
        self.ensure_one()
        line = self.sudo()
        added = self.env['jakh.project.variation'].sudo().search([
            ('contract_id', '=', line.contract_id.id), ('contract_line_id', '=', line.id), ('variation_type', '=', 'owner'),
            ('effect', '=', 'addition'), ('state', 'in', ['approved', 'certified']), ('date', '<=', as_of)])
        return bool(added) and line.currency_id.compare_amounts(sum(added.mapped('amount')), excess) >= 0

    def _jakh_reimbursable_facts(self, as_of):
        """Actual cost posted to this line up to ``as_of``: facts naming it, and facts on its WBS line naming no item
        when it is the only item of an active contract there (a client's priced preliminaries item has its own WBS
        line). Head-office overhead allocated to the project (cost_allocation.py) is never reimbursable cost."""
        self.ensure_one()
        line = self.sudo()
        domain = [('company_id', '=', line.company_id.id), ('project_id', '=', line.contract_id.project_id.id),
                  ('entry_type', '=', 'actual_cost'), ('date', '<=', as_of),
                  ('cost_type', '!=', 'overhead'), ('cost_source', '!=', 'overhead')]
        # Lines of draft or closed contracts on the project do not change what an active contract bills.
        alone = self.sudo().search_count([('wbs_id', '=', line.wbs_id.id), '|', ('contract_id', '=', line.contract_id.id),
                                          ('contract_id.state', '=', 'active')]) == 1
        if alone:
            domain += ['|', ('contract_line_id', '=', line.id), '&', ('wbs_id', '=', line.wbs_id.id), ('contract_line_id', '=', False)]
        else:
            domain.append(('contract_line_id', '=', line.id))
        return self.env['jakh.project.control.entry'].sudo().search(domain)

    def _jakh_reimbursable_amounts(self, facts):
        """(cost billed with the markup, amount billed at agreed client rates without markup, facts not billed). Dependent
        modules value their own facts here: jakh_resources bills company plant at its client rate."""
        return sum(facts.mapped('amount')), 0.0, facts.browse()


class ContractLineMilestone(models.Model):
    _name = 'jakh.contract.line.milestone'
    _description = 'Contract line milestone'
    _order = 'contract_line_id, sequence, id'
    _check_company_auto = True

    contract_line_id = fields.Many2one('jakh.project.contract.line', string='Contract item', required=True, ondelete='cascade',
                                       index=True, check_company=True)
    contract_id = fields.Many2one(related='contract_line_id.contract_id', store=True, string='Contract')
    company_id = fields.Many2one(related='contract_line_id.company_id', store=True, string='Company')
    project_id = fields.Many2one(related='contract_line_id.contract_id.project_id', store=True, string='Project')
    contract_state = fields.Selection(related='contract_line_id.contract_id.state', string='Contract status')
    sequence = fields.Integer(default=10)
    name = fields.Char(string='Milestone', required=True)
    percent = fields.Float(string='Share of the item (%)', digits=(16, 2), required=True)
    achieved_on = fields.Date(string='Achieved on')
    evidence_ids = fields.Many2many('ir.attachment', 'jakh_contract_milestone_evidence_rel', 'milestone_id', 'attachment_id',
                                   string='Evidence', help='Photos, handover records or the Engineer\'s letter that show it was achieved.')
    evidence_note = fields.Text(string='Evidence note')
    state = fields.Selection([('planned', 'Planned'), ('achieved', 'Achieved'), ('certified', 'In a certificate')], string='Status',
                             default='planned', required=True, readonly=True)
    achieved_by = fields.Many2one('res.users', string='Confirmed by', readonly=True)
    confirmed_at = fields.Datetime(string='Confirmed on', readonly=True)
    certified_on = fields.Date(string='First certified on', readonly=True)
    certificate_id = fields.Many2one('jakh.payment.certificate', string='First certified by', readonly=True, check_company=True)

    _server_fields = {'state', 'achieved_by', 'confirmed_at', 'certified_on', 'certificate_id'}
    _set_up_fields = {'name', 'percent', 'sequence', 'contract_line_id'}
    _evidence_fields = {'achieved_on', 'evidence_ids', 'evidence_note'}

    @api.model_create_multi
    def create(self, values_list):
        require_role(self.env, MILESTONE_EDITORS)
        if has_server_defaults(self.env, self._server_fields) or any(set(values) & self._server_fields for values in values_list):
            raise AccessError(_('A milestone is confirmed and certified by its own actions.'))
        lines = creation_parents(self, values_list, 'contract_line_id', 'jakh.project.contract.line')
        lock_editable(lines.contract_id, ('draft',), _('Milestones are set while the contract is in Finance configuration.'))
        return super().create(values_list)

    def write(self, values):
        if set(values) & self._server_fields:
            raise AccessError(_('A milestone is confirmed and certified by its own actions.'))
        if 'contract_line_id' in values and self.filtered(lambda row: row.contract_line_id.id != values['contract_line_id']):
            raise AccessError(_('A milestone stays with its contract item.'))
        if set(values) & self._set_up_fields:
            require_role(self.env, MILESTONE_EDITORS)
            lock_editable(self.contract_id, ('draft',), _('Milestones are set while the contract is in Finance configuration.'))
        if set(values) & self._evidence_fields:
            require_role(self.env, MILESTONE_EDITORS + MILESTONE_CONFIRMERS)
            if self.filtered(lambda row: row.state != 'planned'):
                raise UserError(_('A confirmed milestone keeps its date and evidence. Reopen it to correct them.'))
        return super().write(values)

    def unlink(self):
        require_role(self.env, MILESTONE_EDITORS)
        lock_editable(self.contract_id, ('draft',), _('Milestones are set while the contract is in Finance configuration.'))
        # Its evidence goes first, while the controlled-file check still finds the planned milestone it belongs to.
        self.env['ir.attachment'].sudo().search([('res_model', '=', self._name), ('res_id', 'in', self.ids)]).unlink()
        return super().unlink()

    @api.constrains('percent', 'contract_line_id')
    def _check_percent(self):
        for row in self:
            if not math.isfinite(row.percent) or row.percent <= 0 or row.percent > 100:
                raise ValidationError(_('A milestone is a share of its item above zero and at most 100%.'))
            if float_compare(sum(row.contract_line_id.milestone_ids.mapped('percent')), 100, precision_digits=2) > 0:
                raise ValidationError(_('The milestones of an item total at most 100%.'))

    def _transition(self, operation, **values):
        self.check_access('write')
        result = super().write(values)
        for row in self:
            self.env['jakh.audit.event']._append(row.company_id, 'contract_milestone.' + operation, row, {
                'contract_line_id': row.contract_line_id.id, 'percent': row.percent,
                'achieved_on': str(row.achieved_on) if row.achieved_on else False, 'evidence': row.evidence_ids.ids})
        return result

    def action_confirm_achieved(self):
        """The project manager, the QS or a Director confirms the milestone achieved, on its day and with evidence."""
        require_role(self.env, MILESTONE_CONFIRMERS)
        for row in self:
            lock_records(row)
            row.contract_id.project_id._jakh_assert_open()
            if row.state != 'planned' or row.contract_id.state != 'active':
                raise UserError(_('Confirm a planned milestone of an active contract.'))
            if row.contract_line_id.measurement_method != 'lump_sum':
                raise UserError(_('Only an item measured as a lump sum by milestones has milestones to confirm.'))
            if not row.achieved_on or row.achieved_on > fields.Date.context_today(row):
                raise UserError(_('Give the day the milestone was achieved; it cannot be a future day.'))
            if not row.evidence_ids:
                raise UserError(_('Attach the evidence that the milestone was achieved.'))
            # Files uploaded before the milestone was saved become its own, so the lock on its evidence applies to them;
            # a file that belongs to another record is not locked with the milestone and cannot be its evidence.
            claim_photos(row, 'evidence_ids')
            if row.sudo().evidence_ids.filtered(lambda file: (file.res_model, file.res_id) != (row._name, row.id)):
                raise UserError(_('Attach the evidence to the milestone itself: a file that belongs to another record is not locked '
                                  'with it.'))
            row._transition('achieved', state='achieved', achieved_by=self.env.uid, confirmed_at=fields.Datetime.now())
            # Project managers read the contract; the note in its history keeps them as its author.
            row.contract_id.sudo().message_post(body=self.env._('Milestone %(milestone)s of %(item)s confirmed achieved on %(day)s.',
                                                         milestone=row.name, item=row.contract_line_id.code, day=row.achieved_on))
        return True

    def action_reopen(self):
        """Undo a confirmation before a certificate certifies the milestone, and while no submitted certificate that
        may bill it waits for approval."""
        require_role(self.env, ['group_manager', 'group_project_manager'])
        for row in self:
            lock_records(row)
            # Certificate approval locks the contract too, so a reopening and an approval never cross.
            lock_records(row.contract_id.sudo())
            if row.state != 'achieved':
                raise UserError(_('Only a milestone confirmed and not yet certified can be reopened.'))
            if self.env['jakh.payment.certificate.line'].sudo().search_count([
                    ('contract_line_id', '=', row.contract_line_id.id), ('certificate_id.state', '=', 'submitted'),
                    ('certificate_id.date', '>=', row.achieved_on)]):
                raise UserError(_('A submitted certificate includes this milestone: return the certificate for correction before '
                                  'reopening it.'))
            row._transition('reopened', state='planned', achieved_by=False, confirmed_at=False)
            row.contract_id.sudo().message_post(body=self.env._('Milestone %(milestone)s of %(item)s reopened.', milestone=row.name,
                                                         item=row.contract_line_id.code))
        return True

    def _jakh_certify(self, certificate, quantity):
        """The approval of ``certificate`` certifies the milestones of one item that its cumulative ``quantity`` of
        the item bills (server side): those certified before count first, then each one achieved by its date, in
        order, while the share billed covers it. A milestone it does not bill (confirmed after it was prepared, or
        left out by the QS) stays achieved for a later certificate."""
        item = self.contract_line_id
        if not item:
            return
        item.ensure_one()
        limit = item._jakh_measurement_limit(certificate.date)
        billed = quantity / limit * 100 if limit > 0 else 0.0
        covered = sum(self.filtered(lambda row: row.state == 'certified').mapped('percent'))
        achieved = self.filtered(lambda row: row.state == 'achieved' and row.achieved_on <= certificate.date)
        for row in achieved.sorted(lambda row: (row.sequence, row.id)):
            if float_compare(covered + row.percent, billed, precision_digits=2) > 0:
                continue
            covered += row.percent
            row._transition('certified', state='certified', certified_on=certificate.date, certificate_id=certificate.id)


class PaymentCertificateMeasurement(models.Model):
    _inherit = 'jakh.payment.certificate'

    variation_warning = fields.Char(string='Items that need a variation', compute='_compute_measurement_warnings')
    mobilisation_warning = fields.Char(string='Mobilisation cap', compute='_compute_mobilisation_warning', groups=FINANCIAL)

    @api.depends('line_ids.needs_variation', 'line_ids.contract_line_id')
    def _compute_measurement_warnings(self):
        for certificate in self:
            codes = certificate.line_ids.filtered('needs_variation').contract_line_id.mapped('code')
            certificate.variation_warning = ', '.join(codes) if codes else False

    @api.depends('line_ids.cumulative_quantity', 'contract_id')
    def _compute_mobilisation_warning(self):
        for certificate in self:
            certificate.mobilisation_warning = certificate._jakh_mobilisation_warning() or False

    def _jakh_mobilisation_warning(self):
        """The warning when this certificate's mobilisation items pass the contract's cap before completion, in
        percentages only."""
        self.ensure_one()
        certificate = self.sudo()
        contract = certificate.contract_id
        cap = contract.mobilisation_cap_percent
        if not cap or not contract or contract._jakh_completed():
            return False
        total = contract.current_contract_value
        lines = certificate.line_ids.filtered('contract_line_id.is_mobilisation')
        if total <= 0 or not lines:
            return False
        share = sum(line.cumulative_quantity * line.contract_line_id.unit_price for line in lines) / total * 100
        if float_compare(share, cap, precision_digits=2) <= 0:
            return False
        return self.env._('Mobilisation certified to date is %(share)s%% of the revised contract value, above the contract\'s cap of '
                          '%(cap)s%% before completion.', share=_number(share), cap=_number(cap))

    def action_prepare_lines(self):
        result = super().action_prepare_lines()
        self._jakh_propose_quantities()
        return result

    def action_propose_quantities(self):
        """Propose again the quantities of the items that are not remeasured, for example after a milestone was
        confirmed or the certificate date changed. Remeasured items keep what the QS entered."""
        for certificate in self:
            lock_records(certificate)
            if certificate.state != 'draft' or not certificate.line_ids:
                raise UserError(_('Propose quantities on a draft certificate with its BOQ prepared.'))
            certificate._jakh_propose_quantities()
            certificate.message_post(body=self.env._('Quantities proposed again by how each item is measured.'))
        return True

    def _jakh_propose_quantities(self):
        self.ensure_one()
        certificate = self
        previous = self.search([('contract_id', '=', certificate.contract_id.id), ('state', 'in', ['approved', 'invoiced']),
                                ('id', '!=', certificate.id)], order='approval_sequence desc', limit=1)
        prior = {line.contract_line_id.id: line.cumulative_quantity for line in previous.line_ids}
        for line in certificate.line_ids:
            proposal = line.contract_line_id._jakh_proposal(certificate.date, prior.get(line.contract_line_id.id, 0))
            if proposal is None:
                continue
            line._jakh_write_proposal(proposal)

    def action_submit(self):
        result = super().action_submit()
        self._jakh_post_warnings()
        return result

    def action_approve(self):
        waiting = self.filtered(lambda row: row.state not in ('approved', 'invoiced'))
        result = super().action_approve()
        for certificate in waiting.filtered(lambda row: row.state == 'approved'):
            for line in certificate.line_ids.filtered(lambda row: row.contract_line_id.measurement_method == 'lump_sum'):
                line.contract_line_id.milestone_ids.sudo()._jakh_certify(certificate, line.cumulative_quantity)
            certificate._jakh_post_warnings()
        return result

    def _jakh_post_warnings(self):
        for certificate in self:
            notes = []
            if certificate.variation_warning:
                notes.append(self.env._('Items that need a variation to certify more: %s.', certificate.variation_warning))
            # Everyone who reads the certificate reads its history: the share and the cap stay on the certificate,
            # where only financial users see them.
            if certificate._jakh_mobilisation_warning():
                notes.append(self.env._('Mobilisation certified to date is above the contract\'s cap before completion.'))
            if notes:
                certificate.message_post(body=' '.join(notes))


class MeasurementProposal(models.Model):
    _inherit = 'jakh.payment.certificate.line'

    currency_id = fields.Many2one(related='certificate_id.currency_id')
    measurement_method = fields.Selection(related='contract_line_id.measurement_method', string='Measured by')
    proposed_quantity = fields.Float(string='Proposed quantity', digits=(16, 6), min_display_digits=2, readonly=True,
                                     help='What the certificate proposed by how the item is measured; the cumulative quantity may differ.')
    proposal_basis = fields.Char(string='How it was proposed', readonly=True)
    needs_variation = fields.Boolean(string='Needs a variation', readonly=True,
                                     help='The proposal stopped at the contract quantity: certifying more needs an approved variation.')
    proposed_value = fields.Monetary(string='Value from cost', readonly=True, groups=FINANCIAL,
                                     help='A reimbursable item\'s actual cost plus markup and plant at client rates, before the cap.')

    @api.model_create_multi
    def create(self, values_list):
        if has_server_defaults(self.env, PROPOSAL_FIELDS) or any(set(values) & PROPOSAL_FIELDS for values in values_list):
            raise AccessError(_('Proposed quantities are set by the certificate proposal only.'))
        return super().create(values_list)

    def write(self, values):
        if set(values) & PROPOSAL_FIELDS:
            raise AccessError(_('Proposed quantities are set by the certificate proposal only.'))
        return super().write(values)

    def _jakh_write_proposal(self, proposal):
        """Write a proposal: the cumulative quantity and how it was reached, under the draft certificate's own checks."""
        self.ensure_one()
        super(MeasurementProposal, self).write({
            'cumulative_quantity': proposal['quantity'], 'proposed_quantity': proposal['quantity'],
            'proposal_basis': proposal['basis'] or False, 'needs_variation': proposal['needs_variation']})
        # The value is financial data; the engineer preparing the certificate proposes it without reading it.
        return super(MeasurementProposal, self.sudo()).write({'proposed_value': proposal['value']})


class MilestoneEvidence(models.Model):
    _inherit = 'ir.attachment'

    def _jakh_controlled_attachment_states(self):
        # A milestone's evidence files are locked once it is confirmed achieved, and for good once a certificate
        # certifies it; reopening a confirmation unlocks them (the same lock as site receipts and diaries).
        return {**super()._jakh_controlled_attachment_states(), 'jakh.contract.line.milestone': ('planned',)}
