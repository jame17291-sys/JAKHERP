"""HR-20 (HR Phase 3, December 2026): Emiratisation counted from live records, against figures HR enters each year.

An HR manager enters each year's figures for the company from the ministry's notices (emiratisation.py lists them),
with the notice they come from; JAKH ships none, and every change is an audit event. The check counts the company's
employees on a date from their records: everyone employed that day, those in skilled jobs (each employee's skill
level for Emiratisation, from the work permit), and the UAE nationals among them (by nationality). It shows the
positions required by the figures, the gap and the contribution it would cost, and names what it could not count:
employees without a skill level, and UAE nationals whose contract is not on pension. It does not say the company
complies; the ministry's own assessment, recorded under Workforce localization, is shown beside it.
"""

from odoo import api, fields, models
from odoo.exceptions import AccessError, ValidationError
from odoo.tools.translate import LazyTranslate

from . import emiratisation

_lt = LazyTranslate('jakh_resources')

SKILL = [('skilled', 'Skilled'), ('not_skilled', 'Not skilled')]
ROUNDING = [('down', 'Down'), ('nearest', 'To the nearest'), ('up', 'Up')]
RULES = [('percent', 'Percentage of skilled workers'), ('minimum', 'Minimum for a smaller establishment')]
FIGURES = ('large_from', 'target_percent', 'small_from', 'small_minimum', 'listed', 'monthly_contribution', 'rounding')


class Employee(models.Model):
    _inherit = 'hr.employee'

    jakh_emiratisation_skill = fields.Selection(SKILL, string='Skill level for Emiratisation', groups='hr.group_hr_user',
                                                help='As classified on the work permit. Only skilled jobs count '
                                                     'towards the percentage target.')


class EmiratisationYear(models.Model):
    _name = 'jakh.emiratisation.year'
    _description = 'Emiratisation figures of a year'
    _order = 'year desc, id desc'
    _rec_name = 'year'

    company_id = fields.Many2one('res.company', string='Company', required=True, default=lambda self: self.env.company,
                                 index=True)
    currency_id = fields.Many2one(related='company_id.currency_id')
    year = fields.Integer(string='Year', required=True, default=lambda self: fields.Date.context_today(self).year)
    large_from = fields.Integer(string='Percentage target from (employees)',
                                help='Establishments with at least this many employees have the percentage target.')
    target_percent = fields.Float(string='Target (% of skilled workers)', digits=(5, 2),
                                  help='UAE nationals required in skilled jobs, as a percentage of all skilled workers.')
    small_from = fields.Integer(string='Minimum from (employees)',
                                help='Smaller establishments with at least this many employees, in a listed activity, '
                                     'must employ the minimum below.')
    small_minimum = fields.Integer(string='Minimum UAE nationals (smaller establishments)')
    listed = fields.Boolean(string='Our activity is on the list for smaller establishments',
                            help="Tick when the company's licensed activity is among those the minimum applies to.")
    monthly_contribution = fields.Monetary(string='Contribution per missing position a month')
    rounding = fields.Selection(ROUNDING, string='Part positions are rounded', required=True,
                                help='How the percentage target is turned into whole positions.')
    source = fields.Char(string='Source', required=True,
                         help="The ministry's notice or resolution these figures come from.")
    note = fields.Text(string='Note')

    _year_once = models.Constraint('UNIQUE(company_id, year)', 'This company already has figures for this year.')

    @api.constrains('year', 'large_from', 'target_percent', 'small_from', 'small_minimum', 'monthly_contribution')
    def _check_figures(self):
        for row in self:
            if not 2000 <= row.year <= 2100:
                raise ValidationError(self.env._(_lt('Enter the year in four digits.')))
            if min(row.large_from, row.small_from, row.small_minimum, row.target_percent, row.monthly_contribution) < 0 \
                    or row.target_percent > 100:
                raise ValidationError(self.env._(_lt('The figures cannot be negative, and the target is at most 100%.')))
            if row.small_from and row.large_from and row.small_from >= row.large_from:
                raise ValidationError(self.env._(_lt('The minimum for smaller establishments starts below the size of '
                                                     'the percentage target.')))

    def _audit(self, operation):
        for row in self:
            self.env['jakh.audit.event']._append(row.company_id, operation, row, {
                'year': row.year, 'source': row.source, **{name: row[name] for name in FIGURES}})

    @api.model_create_multi
    def create(self, vals_list):
        rows = super().create(vals_list)
        rows._audit('emiratisation.figures_set')
        return rows

    def write(self, values):
        result = super().write(values)
        self._audit('emiratisation.figures_set')
        return result

    def unlink(self):
        self._audit('emiratisation.figures_removed')
        return super().unlink()


class EmiratisationCheck(models.TransientModel):
    _name = 'jakh.emiratisation.check'
    _description = 'Emiratisation check'

    company_id = fields.Many2one('res.company', string='Company', required=True, default=lambda self: self.env.company)
    currency_id = fields.Many2one(related='company_id.currency_id')
    date = fields.Date(string='On', required=True, default=fields.Date.context_today)
    year_id = fields.Many2one('jakh.emiratisation.year', string='Figures used', compute='_compute_position')
    headcount = fields.Integer(string='Employees', compute='_compute_position')
    skilled = fields.Integer(string='In skilled jobs', compute='_compute_position')
    nationals = fields.Integer(string='UAE nationals in skilled jobs', compute='_compute_position')
    rule = fields.Selection(RULES, string='Figure that applies', compute='_compute_position')
    required = fields.Integer(string='Required', compute='_compute_position')
    gap = fields.Integer(string='Gap', compute='_compute_position')
    monthly = fields.Monetary(string='Contribution a month', compute='_compute_position')
    yearly = fields.Monetary(string='Contribution if the gap stays all year', compute='_compute_position')
    summary = fields.Text(string='Summary', compute='_compute_position')

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.user.has_group('hr.group_hr_manager'):
            raise AccessError(self.env._(_lt('An HR manager runs the Emiratisation check.')))
        return super().create(vals_list)

    def _employees(self):
        """The company's employees under contract on the date, departed ones included, read as superuser after the
        role check: the check shows counts."""
        self.ensure_one()
        return self.env['hr.employee'].sudo().with_context(active_test=False).search(
            [('company_id', '=', self.company_id.id)]).filtered(lambda employee: employee._is_in_contract(self.date))

    def _counts(self):
        employees = self._employees()
        skilled = employees.filtered(lambda employee: employee.jakh_emiratisation_skill == 'skilled')
        national = lambda employee: employee.country_id.code == 'AE'
        return {'employees': employees, 'skilled': skilled, 'nationals': skilled.filtered(national),
                'unknown': employees.filtered(lambda employee: not employee.jakh_emiratisation_skill),
                'off_pension': employees.filtered(national).filtered(
                    lambda employee: employee._get_version(self.date).jakh_end_of_service != 'pension')}

    @api.depends('company_id', 'date')
    def _compute_position(self):
        for check in self:
            empty = {'year_id': False, 'headcount': 0, 'skilled': 0, 'nationals': 0, 'rule': False, 'required': 0,
                     'gap': 0, 'monthly': 0, 'yearly': 0, 'summary': False}
            if not check.company_id or not check.date:
                check.update(empty)
                continue
            counts = check._counts()
            figures = self.env['jakh.emiratisation.year'].sudo().search([
                ('company_id', '=', check.company_id.id), ('year', '=', check.date.year)], limit=1)
            result = emiratisation.position(len(counts['employees']), len(counts['skilled']), len(counts['nationals']),
                                            {name: figures[name] for name in FIGURES} if figures else {},
                                            listed=figures.listed)
            check.update({'year_id': figures.id, 'headcount': len(counts['employees']),
                          'skilled': len(counts['skilled']), 'nationals': len(counts['nationals']),
                          'rule': result.rule or False, 'required': result.required, 'gap': result.gap,
                          'monthly': float(result.monthly), 'yearly': float(result.yearly)})
            check.summary = '\n'.join(check._summary(counts, figures, result))

    def _summary(self, counts, figures, result):
        money = lambda amount: '{:,.2f} {}'.format(amount, self.company_id.currency_id.name or '')
        year = self.date.year
        if not figures:
            yield self.env._(_lt("No Emiratisation figures are entered for %s. Enter them from the ministry's notice "
                                 "under Emiratisation figures.", year))
        elif result.rule == 'percent':
            yield self.env._(_lt('UAE nationals required in skilled jobs: %(required)s, that is %(percent)s%% of %(skilled)s '
                                 'skilled workers, as entered for %(year)s.', required=result.required,
                                 percent='{:g}'.format(figures.target_percent), skilled=len(counts['skilled']),
                                 year=year))
        elif result.rule == 'minimum':
            yield self.env._(_lt('UAE nationals required for an establishment of this size in a listed activity: '
                                 '%(required)s, as entered for %(year)s.', required=result.required, year=year))
        else:
            yield self.env._(_lt('Employees: %(count)s. No figure entered for %(year)s applies at this size.',
                                 count=len(counts['employees']), year=year))
        if result.gap:
            yield self.env._(_lt('Short by %(gap)s. At the contribution entered, that is %(monthly)s a month, '
                                 '%(yearly)s if the gap stays all year.', gap=result.gap, monthly=money(result.monthly),
                                 yearly=money(result.yearly)))
        elif result.rule:
            yield self.env._(_lt("The count reaches the figures entered. Check it against the ministry's own "
                                 "assessment."))
        if counts['unknown']:
            yield self.env._(_lt('Employees without a skill level for Emiratisation, left out of the skilled count: %s.',
                                 len(counts['unknown'])))
        if counts['off_pension']:
            yield self.env._(_lt('UAE nationals counted whose contract is not on pension: %s. Check how the ministry '
                                 'counts them.', len(counts['off_pension'])))
        assessment = self.env['jakh.workforce.localization'].sudo().search([
            ('company_id', '=', self.company_id.id), ('review_date', '<=', self.date)], limit=1)
        if assessment:
            yield self.env._(_lt("The ministry's last assessment recorded: %(date)s, %(reference)s.",
                                 date=assessment.review_date.strftime('%d/%m/%Y'),
                                 reference=assessment.authority_reference))

    def _open(self, employees, name):
        return {'type': 'ir.actions.act_window', 'res_model': 'hr.employee', 'name': name,
                'view_mode': 'list,form', 'views': [(False, 'list'), (False, 'form')],
                'domain': [('id', 'in', employees.ids)]}

    def action_open_nationals(self):
        self.ensure_one()
        return self._open(self._counts()['nationals'], self.env._(_lt('UAE nationals in skilled jobs')))

    def action_open_unknown(self):
        self.ensure_one()
        return self._open(self._counts()['unknown'], self.env._(_lt('Skill level for Emiratisation not set')))
