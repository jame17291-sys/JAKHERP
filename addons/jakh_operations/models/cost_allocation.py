"""Overhead allocation (30 October 2026): head-office or shared costs of a period spread over
projects in proportion to their direct cost or labour hours, in equal shares or by fixed
percentages.

Posting creates one balanced journal (project overhead cost against overhead recovered,
each project line carrying the project's analytic account) and one project-control fact per
project with cost type "Head office overhead". A posted allocation is reversed, never edited.
"""
from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools import float_compare

from .procurement import FINANCIAL, lock_records, require_role

BASES = [('direct_cost', 'Direct cost in the period'), ('labour_hours', 'Labour hours in the period'),
         ('equal', 'Equal shares'), ('fixed', 'Fixed percentages')]
ROLES = ['group_manager', 'group_finance']


class CostAllocation(models.Model):
    _name = 'jakh.cost.allocation'
    _description = 'Overhead allocation to projects'
    _inherit = ['mail.thread']
    _check_company_auto = True
    _order = 'date_to desc, id desc'

    name = fields.Char(string='Number', required=True, readonly=True, copy=False, default=lambda self: _('New'))
    company_id = fields.Many2one('res.company', required=True, default=lambda self: self.env.company, index=True)
    currency_id = fields.Many2one(related='company_id.currency_id')
    description = fields.Char(required=True, help='What is allocated, for example head office overhead for October.')
    date_from = fields.Date(string='From', required=True)
    date_to = fields.Date(string='To', required=True, help='The period end. The journal and project costs are dated on it.')
    basis = fields.Selection(BASES, required=True, default='direct_cost', tracking=True)
    amount = fields.Monetary(string='Amount to allocate', required=True, tracking=True, groups=FINANCIAL)
    journal_id = fields.Many2one('account.journal', check_company=True, domain="[('type', '=', 'general')]", groups=FINANCIAL)
    expense_account_id = fields.Many2one('account.account', string='Project overhead account', check_company=True, groups=FINANCIAL,
                                         help='Debited per project, with the project analytic account.')
    recovery_account_id = fields.Many2one('account.account', string='Overhead recovered account', check_company=True, groups=FINANCIAL,
                                          help='Credited with the total: the overhead taken out of head-office cost.')
    line_ids = fields.One2many('jakh.cost.allocation.line', 'allocation_id', string='Projects', copy=True)
    allocated = fields.Monetary(compute='_compute_allocated', groups=FINANCIAL)
    state = fields.Selection([('draft', 'Draft'), ('posted', 'Posted'), ('reversed', 'Reversed')], default='draft', required=True,
                             readonly=True, tracking=True, string='Status')
    move_id = fields.Many2one('account.move', string='Journal entry', readonly=True, copy=False, check_company=True, groups=FINANCIAL)
    reversal_move_id = fields.Many2one('account.move', string='Reversal entry', readonly=True, copy=False, check_company=True, groups=FINANCIAL)

    unbudgeted_projects = fields.Char(string='Projects without a line for overhead', compute='_compute_unbudgeted_projects')

    @api.depends('line_ids.wbs_unbudgeted', 'line_ids.project_id')
    def _compute_unbudgeted_projects(self):
        for row in self:
            row.unbudgeted_projects = ', '.join('%s: %s' % (line.project_id.display_name, line.wbs_id.display_name)
                                                for line in row.line_ids if line.wbs_unbudgeted) or False

    _server_fields = {'state', 'move_id', 'reversal_move_id'}

    @api.depends('line_ids.amount')
    def _compute_allocated(self):
        for row in self:
            row.allocated = sum(row.line_ids.mapped('amount'))

    @api.model_create_multi
    def create(self, values_list):
        require_role(self.env, ROLES)
        if any(set(values) & self._server_fields for values in values_list):
            raise AccessError(_('Allocation status and journals are assigned by its actions.'))
        for values in values_list:
            if values.get('name', _('New')) in (_('New'), 'New', False):
                values['name'] = self.env['ir.sequence'].next_by_code('jakh.cost.allocation') or _('New')
        return super().create(values_list)

    def write(self, values):
        require_role(self.env, ROLES)
        if set(values) & self._server_fields:
            raise AccessError(_('Use the allocation actions.'))
        if self.filtered(lambda row: row.state != 'draft') and set(values) - {'message_main_attachment_id'}:
            raise UserError(_('A posted allocation is reversed, never changed.'))
        return super().write(values)

    def unlink(self):
        if self.filtered(lambda row: row.state != 'draft'):
            raise UserError(_('Only draft allocations can be deleted.'))
        return super().unlink()

    @api.constrains('date_from', 'date_to', 'amount')
    def _check_period(self):
        for row in self.sudo():
            if row.date_from > row.date_to:
                raise ValidationError(_('The allocation period ends before it starts.'))
            if row.amount < 0:
                raise ValidationError(_('Allocate a positive amount.'))

    def _project_values(self):
        """{project: basis value} from the project-control ledger for the period."""
        self.ensure_one()
        domain = [('company_id', '=', self.company_id.id), ('entry_type', '=', 'actual_cost'), ('cost_type', '!=', 'overhead'),
                  ('date', '>=', self.date_from), ('date', '<=', self.date_to)]
        if self.basis == 'labour_hours':
            domain.append(('cost_type', '=', 'labour'))
        values = {}
        for entry in self.env['jakh.project.control.entry'].sudo().search(domain):
            values[entry.project_id] = values.get(entry.project_id, 0.0) + (entry.quantity if self.basis == 'labour_hours' else entry.amount)
        return {project: value for project, value in values.items() if value > 0}

    @api.model
    def _overhead_wbs(self, project):
        """The released WBS line that carries overheads: one budgeted for overhead or preliminaries, else the first top line."""
        released = self.env['jakh.wbs'].sudo().search([('project_id', '=', project.id), ('state', '=', 'released')], order='code, id')
        for kind in ('overhead', 'preliminaries'):
            match = released.filtered(lambda wbs: kind in wbs.budget_line_ids.mapped('cost_type'))
            if match:
                return match[:1]
        return released.filtered(lambda wbs: not wbs.parent_id)[:1] or released[:1]

    def action_compute(self):
        """Fill the projects and their shares. Fixed percentages and chosen WBS lines are kept."""
        require_role(self.env, ROLES)
        for row in self:
            lock_records(row)
            if row.state != 'draft':
                raise UserError(_('Only a draft allocation can be recalculated.'))
            existing = {line.project_id: line for line in row.line_ids}
            if row.basis in ('direct_cost', 'labour_hours'):
                values = row._project_values()
                if not values:
                    raise UserError(_('No project has %s recorded between %s and %s.',
                                      _('labour hours') if row.basis == 'labour_hours' else _('direct cost'), row.date_from, row.date_to))
            else:
                projects = row.line_ids.project_id or self.env['project.project'].browse([p.id for p in row._project_values()])
                if not projects:
                    raise UserError(_('Add the projects to share the overhead between.'))
                values = {project: 1.0 for project in projects}
            total = sum(values.values())
            commands = [(2, line.id) for project, line in existing.items() if project not in values]
            for project, value in values.items():
                line = existing.get(project)
                share = {'basis_value': value if row.basis in ('direct_cost', 'labour_hours') else 0.0}
                if row.basis != 'fixed':
                    share['percent'] = value / total * 100
                if line:
                    commands.append((1, line.id, share))
                else:
                    commands.append((0, 0, {'project_id': project.id, 'wbs_id': row._overhead_wbs(project).id, **share}))
            super(CostAllocation, row).write({'line_ids': commands})
            row._spread()
        return True

    def _spread(self):
        """Amounts from percentages; the last line takes the rounding difference."""
        for row in self.sudo():
            lines = row.line_ids.sorted('id')
            if not lines:
                continue
            spent = 0.0
            for line in lines[:-1]:
                amount = row.currency_id.round(row.amount * line.percent / 100)
                line.amount = amount
                spent += amount
            lines[-1].amount = row.currency_id.round(row.amount - spent) if row.currency_id.compare_amounts(sum(lines.mapped('percent')), 100) == 0 \
                else row.currency_id.round(row.amount * lines[-1].percent / 100)

    def _check_ready(self):
        self.ensure_one()
        row = self.sudo()
        if not row.line_ids or row.currency_id.is_zero(row.amount):
            raise UserError(_('Calculate the allocation before posting it.'))
        if float_compare(sum(row.line_ids.mapped('percent')), 100, precision_digits=2):
            raise UserError(_('The project shares must add up to 100%.'))
        if row.currency_id.compare_amounts(sum(row.line_ids.mapped('amount')), row.amount):
            raise UserError(_('The project amounts must add up to the amount to allocate. Recalculate the allocation.'))
        if not (row.journal_id and row.expense_account_id and row.recovery_account_id) or row.expense_account_id == row.recovery_account_id:
            raise UserError(_('Select the journal, the project overhead account and a different overhead recovered account.'))
        for line in row.line_ids:
            if line.project_id.company_id != row.company_id or line.wbs_id.project_id != line.project_id or line.wbs_id.state != 'released':
                raise UserError(_('Charge %s to one of its released WBS lines.', line.project_id.display_name))

    def action_post(self):
        require_role(self.env, ROLES)
        Entry = self.env['jakh.project.control.entry']
        for row in self:
            lock_records(row)
            if row.state != 'draft':
                continue
            row._check_ready()
            data = row.sudo()
            lines = [(0, 0, {'name': '%s · %s' % (data.description, line.project_id.display_name), 'account_id': data.expense_account_id.id,
                             'debit': line.amount, 'credit': 0.0, 'jakh_allocation_line_id': line.id,
                             'analytic_distribution': {str(line.project_id.account_id.id): 100} if line.project_id.account_id else False})
                     for line in data.line_ids if not data.currency_id.is_zero(line.amount)]
            lines.append((0, 0, {'name': data.description, 'account_id': data.recovery_account_id.id, 'debit': 0.0, 'credit': data.amount}))
            move = self.env['account.move'].sudo().create({'move_type': 'entry', 'journal_id': data.journal_id.id, 'date': data.date_to,
                                                           'ref': '%s %s' % (data.name, data.description), 'company_id': data.company_id.id,
                                                           'line_ids': lines})
            move.action_post()
            for line in data.line_ids.filtered(lambda line: not data.currency_id.is_zero(line.amount)):
                fact = Entry._record(name='%s %s' % (data.name, data.description), company=data.company_id, project=line.project_id,
                                     wbs=line.wbs_id, entry_type='actual_cost', amount=line.amount, source_model=line._name,
                                     source_id=line.id, source_key='%s:%s:actual_cost' % (line._name, line.id), entry_date=data.date_to,
                                     cost_type='overhead', notes=_('Overhead allocation'))
                fact._attach_posting(move.line_ids.filtered(lambda item: item.jakh_allocation_line_id == line))
            super(CostAllocation, row.sudo()).write({'state': 'posted', 'move_id': move.id})
            row.message_post(body=_('Posted as %s.', move.display_name))
        return True

    def action_reverse(self):
        require_role(self.env, ROLES)
        Entry = self.env['jakh.project.control.entry']
        for row in self:
            lock_records(row)
            if row.state != 'posted':
                raise UserError(_('Only a posted allocation can be reversed.'))
            data = row.sudo()
            reversal = data.move_id.with_context(jakh_cost_distribution_reversal=True)._reverse_moves(
                [{'date': fields.Date.context_today(self), 'ref': _('Reversal of %s', data.name)}], cancel=True)
            for line in data.line_ids.filtered(lambda line: not data.currency_id.is_zero(line.amount)):
                fact = Entry._record(name=_('Reversal of %s', data.name), company=data.company_id, project=line.project_id, wbs=line.wbs_id,
                                     entry_type='actual_cost', amount=-line.amount, source_model=line._name, source_id=line.id,
                                     source_key='%s:%s:reversal' % (line._name, line.id), entry_date=reversal.date, cost_type='overhead',
                                     notes=_('Overhead allocation reversed'))
                fact._attach_posting(reversal.line_ids.filtered(lambda item: item.jakh_allocation_line_id == line))
            super(CostAllocation, row.sudo()).write({'state': 'reversed', 'reversal_move_id': reversal.id})
            row.message_post(body=_('Reversed by %s.', reversal.display_name))
        return True


class CostAllocationLine(models.Model):
    _name = 'jakh.cost.allocation.line'
    _description = 'Project share of an overhead allocation'
    _order = 'allocation_id, id'

    allocation_id = fields.Many2one('jakh.cost.allocation', required=True, ondelete='cascade', index=True)
    company_id = fields.Many2one(related='allocation_id.company_id', store=True)
    currency_id = fields.Many2one(related='allocation_id.currency_id')
    state = fields.Selection(related='allocation_id.state', string='Status')
    project_id = fields.Many2one('project.project', required=True, index=True)
    wbs_id = fields.Many2one('jakh.wbs', string='Charged to WBS line', required=True, domain="[('project_id', '=', project_id), ('state', '=', 'released')]")
    basis_value = fields.Float(string='Basis', readonly=True, digits=(16, 2), help='Direct cost or labour hours of the project in the period.')
    percent = fields.Float(string='Share (%)', digits=(16, 4))
    amount = fields.Monetary(groups=FINANCIAL, readonly=True)

    _one_project = models.UniqueIndex('(allocation_id, project_id)', 'A project appears once in an allocation.')
    _share_positive = models.Constraint('CHECK(percent >= 0)', 'A project share cannot be negative.')

    wbs_unbudgeted = fields.Boolean(string='No budget for overhead', compute='_compute_wbs_unbudgeted',
                                    help='The WBS line has no budget for overhead or preliminaries: the cost lands on a line of work.')

    @api.depends('wbs_id')
    def _compute_wbs_unbudgeted(self):
        for line in self:
            kinds = set(line.sudo().wbs_id.budget_line_ids.mapped('cost_type'))
            line.wbs_unbudgeted = bool(line.wbs_id) and not kinds & {'overhead', 'preliminaries'}

    @api.model_create_multi
    def create(self, values_list):
        require_role(self.env, ROLES)
        allocations = self.env['jakh.cost.allocation'].browse([values.get('allocation_id') for values in values_list])
        if allocations.filtered(lambda row: row.state != 'draft'):
            raise UserError(_('A posted allocation is reversed, never changed.'))
        return super().create(values_list)

    def write(self, values):
        require_role(self.env, ROLES)
        if self.allocation_id.filtered(lambda row: row.state != 'draft'):
            raise UserError(_('A posted allocation is reversed, never changed.'))
        result = super().write(values)
        if 'percent' in values:
            self.allocation_id._spread()
        return result

    def unlink(self):
        if self.allocation_id.filtered(lambda row: row.state != 'draft'):
            raise UserError(_('A posted allocation is reversed, never changed.'))
        return super().unlink()

    @api.onchange('project_id')
    def _onchange_project(self):
        if self.project_id and self.wbs_id.project_id != self.project_id:
            self.wbs_id = self.env['jakh.cost.allocation']._overhead_wbs(self.project_id)


class AccountMoveLine(models.Model):
    _inherit = 'account.move.line'

    jakh_allocation_line_id = fields.Many2one('jakh.cost.allocation.line', string='Overhead allocation line', readonly=True, copy=True, index='btree_not_null',
                                              groups=FINANCIAL)
