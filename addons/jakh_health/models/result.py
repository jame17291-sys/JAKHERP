"""What a run found, and the risks a company accepts (ticket HC-01).

Only the server writes these tables: no role has more than read access. Results and flagged records
follow their area: a system administrator who is not also a Construction Director or an auditor reads
the access and approval areas only.
"""
from odoo import api, fields, models
from odoo.exceptions import AccessError

AREAS = [('access', 'Access'), ('approvals', 'Approvals'), ('accounting', 'Accounting'), ('master_data', 'Master data'),
         ('projects', 'Projects')]
SEVERITIES = [('critical', 'Critical'), ('high', 'High'), ('medium', 'Medium'), ('low', 'Low')]
RESULTS = [('passed', 'Passed'), ('problems', 'Problems found'), ('not_applicable', 'Not applicable'),
           ('could_not_check', 'Could not check')]
REASONS = [('failed', 'The check failed'), ('time_limit', 'The check took too long'), ('removed', 'The check is no longer installed')]
FINANCIAL = 'jakh_core.group_financial'


class HealthResult(models.Model):
    _name = 'jakh.health.result'
    _description = 'Health check result'
    _order = 'run_id desc, id'
    _rec_name = 'check_code'

    run_id = fields.Many2one('jakh.health.run', required=True, readonly=True, index=True, ondelete='cascade')
    company_id = fields.Many2one(related='run_id.company_id', store=True, index=True)
    check_code = fields.Char(string='Check', required=True, readonly=True)
    check_name = fields.Char(string='What it checks', compute='_compute_check_name')
    area = fields.Selection(AREAS, readonly=True, help='Empty when the check is no longer installed.')
    result = fields.Selection(RESULTS, required=True, readonly=True)
    reason = fields.Selection(REASONS, string='Could not check because', readonly=True)
    severity = fields.Selection(SEVERITIES, readonly=True, help='The worst severity among the records flagged.')
    total = fields.Integer(string='Records flagged', readonly=True, help='The true number, also when only the first 200 are kept.')
    duration_ms = fields.Integer(string='Duration (ms)', readonly=True)
    item_ids = fields.One2many('jakh.health.item', 'result_id', string='Flagged records', readonly=True)

    _once = models.Constraint('UNIQUE(run_id, check_code)', 'A run holds one result per check.')

    @api.depends('check_code')
    @api.depends_context('lang')
    def _compute_check_name(self):
        checks = self.env['jakh.health.check']._checks()
        for result in self:
            check = checks.get(result.check_code)
            result.check_name = str(self.env._(check.name)) if check else result.check_code

    @api.model
    def _store(self, run, code, answer):
        check = self.env['jakh.health.check']._checks().get(code)
        return self.sudo().create({
            'run_id': run.id, 'check_code': code, 'area': check.area if check else False,
            **{name: answer[name] for name in ('result', 'reason', 'severity', 'total', 'duration_ms')},
            'item_ids': [fields.Command.create(item) for item in answer['items']]})


class HealthItem(models.Model):
    _name = 'jakh.health.item'
    _description = 'Health check flagged record'
    _order = 'result_id, id'
    _rec_name = 'record_label'

    result_id = fields.Many2one('jakh.health.result', required=True, readonly=True, index=True, ondelete='cascade')
    company_id = fields.Many2one(related='result_id.company_id', store=True, index=True)
    currency_id = fields.Many2one(related='company_id.currency_id')
    area = fields.Selection(related='result_id.area', store=True)
    severity = fields.Selection(SEVERITIES, required=True, readonly=True)
    stable_key = fields.Char(required=True, readonly=True, index=True, groups=fields.NO_ACCESS)
    facts_key = fields.Char(required=True, readonly=True, groups=fields.NO_ACCESS)
    # The facts of a record the reader may not open must not reach them: the report reads these on the server.
    facts = fields.Json(readonly=True, groups=fields.NO_ACCESS)
    amount = fields.Monetary(readonly=True, groups=FINANCIAL)
    res_model = fields.Char(string='Record type', readonly=True)
    res_id = fields.Many2oneReference(string='Record ID', model_field='res_model', readonly=True)
    record_label = fields.Char(string='Record', compute='_compute_record_label')

    _once = models.Constraint('UNIQUE(result_id, stable_key)', 'A result flags a record once.')

    @api.depends('res_model', 'res_id')
    @api.depends_context('uid', 'allowed_company_ids', 'lang')
    def _compute_record_label(self):
        """The record's name for people who may open it, and for nobody else."""
        hidden = self.env._('A record you cannot open')
        for item in self:
            item.record_label = False
            if not item.res_id:
                continue
            item.record_label = hidden
            if item.res_model in self.env:
                record = self.env[item.res_model].browse(item.res_id).exists()
                try:
                    if record and record.has_access('read'):
                        item.record_label = record.display_name
                except AccessError:     # a name built from something the reader may not see
                    pass


class HealthAcceptance(models.Model):
    """A known risk a company accepts until a date. Accepting arrives with ticket HC-07; the table is here."""
    _name = 'jakh.health.acceptance'
    _description = 'Health check accepted risk'
    _order = 'date_until, id'
    _rec_name = 'check_code'

    company_id = fields.Many2one('res.company', required=True, readonly=True, index=True, ondelete='cascade')
    check_code = fields.Char(string='Check', required=True, readonly=True)
    area = fields.Selection(AREAS, required=True, readonly=True)
    stable_key = fields.Char(required=True, readonly=True, index=True, groups=fields.NO_ACCESS)
    facts_key = fields.Char(required=True, readonly=True, groups=fields.NO_ACCESS)
    res_model = fields.Char(string='Record type', readonly=True)
    res_id = fields.Many2oneReference(string='Record ID', model_field='res_model', readonly=True)
    reason = fields.Text(required=True, readonly=True)
    date_until = fields.Date(string='Accepted until', required=True, readonly=True)
    accepted_by_id = fields.Many2one('res.users', string='Accepted by', required=True, readonly=True, ondelete='restrict')
    accepted_at = fields.Datetime(string='Accepted on', required=True, readonly=True, default=fields.Datetime.now)
