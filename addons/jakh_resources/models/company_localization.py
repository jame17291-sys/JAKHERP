from odoo.tools.translate import LazyTranslate
_lt = LazyTranslate('jakh_resources')

from odoo import api, fields, models
from odoo.exceptions import ValidationError

WORKFORCE_PROGRAMS = [('AE', 'Emiratisation'), ('SA', 'Saudization (Nitaqat)')]
LOCALIZED_COUNTRIES = frozenset(code for code, _label in WORKFORCE_PROGRAMS)


class Company(models.Model):
    _inherit = 'res.company'

    jakh_workforce_program = fields.Selection(WORKFORCE_PROGRAMS, string='Workforce programme',
                                              compute='_compute_jakh_workforce_program')

    @api.depends('root_id.country_id.code')
    def _compute_jakh_workforce_program(self):
        for company in self:
            code = company.root_id.country_id.code
            company.jakh_workforce_program = code if code in LOCALIZED_COUNTRIES else False

    @api.model_create_multi
    def create(self, values_list):
        prepared = []
        for values in values_list:
            country = self.env['res.country'].browse(values.get('country_id'))
            if not country and values.get('partner_id'):
                country = self.env['res.partner'].browse(values['partner_id']).country_id
            if (country.code in LOCALIZED_COUNTRIES and country.currency_id and 'currency_id' not in values
                    and not values.get('parent_id', self.env.context.get('default_parent_id'))):
                values = dict(values, currency_id=country.currency_id.id)
            prepared.append(values)
        return super().create(prepared)

    def write(self, values):
        if 'country_id' not in values:
            return super().write(values)
        self.check_access('write')
        country = self.env['res.country'].browse(values['country_id'])
        changed = self.filtered(lambda company: company.country_id != country and not company.parent_id)
        for company in changed:
            has_assessment = self.env['jakh.workforce.localization'].sudo().search_count(
                [('company_id', '=', company.id)], limit=1)
            uses_local_profile = company.country_id.code in LOCALIZED_COUNTRIES or country.code in LOCALIZED_COUNTRIES
            if has_assessment or (uses_local_profile and (company.chart_template or company._existing_accounting())):
                raise ValidationError(self.env._(_lt('The fiscal country cannot change after local accounting or workforce assessments have been recorded.')))
        # Base schedules the chart on first country assignment. It skips a correction
        # from a different address country, even for an empty, unconfigured company.
        pending = changed.filtered(lambda company: company.country_id and not company.chart_template)
        if country.code not in LOCALIZED_COUNTRIES:
            return super().write(values)
        if changed and country.currency_id and 'currency_id' not in values:
            super(Company, changed).write(dict(values, currency_id=country.currency_id.id))
            if self - changed:
                super(Company, self - changed).write(values)
            result = True
        else:
            result = super().write(values)
        if pending:
            pending.install_l10n_modules()
        return result


class WorkforceLocalization(models.Model):
    _name = 'jakh.workforce.localization'
    _description = 'Workforce Localization Assessment'
    _rec_name = 'establishment_reference'
    _order = 'review_date desc, id desc'

    company_id = fields.Many2one('res.company', required=True, default=lambda self: self.env.company, index=True)
    programme = fields.Selection(related='company_id.jakh_workforce_program', readonly=True)
    establishment_reference = fields.Char(required=True)
    assessment_scope = fields.Char(required=True, help='Economic activity, establishment or occupation group in the official assessment.')
    review_date = fields.Date(required=True, default=fields.Date.context_today)
    authority_reference = fields.Char(required=True, help='Reference for the assessment from the relevant authority portal.')
    reported_target = fields.Char(help='Record the target in the units shown by the authority.')
    reported_band = fields.Char(string='Reported band or status')
    rate_reported = fields.Boolean(string='Authority supplied a rate')
    reported_rate = fields.Float(string='Reported localization rate (%)', digits=(6, 2),
                                 help='Enter the rate shown by the authority for this scope.')
    notes = fields.Text()

    _assessment_per_scope = models.Constraint(
        'UNIQUE(company_id, establishment_reference, assessment_scope, review_date)',
        'This establishment and scope already have an assessment on that date.')

    @api.constrains('company_id', 'reported_rate')
    def _check_assessment(self):
        for assessment in self:
            if assessment.company_id.parent_id or assessment.company_id.country_id.code not in LOCALIZED_COUNTRIES:
                raise ValidationError(self.env._(_lt('Choose a UAE or Saudi legal entity for this assessment.')))
            if not 0 <= assessment.reported_rate <= 100:
                raise ValidationError(self.env._(_lt('The reported localization rate must be between 0 and 100 percent.')))
