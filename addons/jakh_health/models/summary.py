"""Read-only review guide and role-scoped totals for completed runs."""
import json

from markupsafe import Markup

from odoo import api, fields, models
from odoo.exceptions import UserError


class HealthSummary(models.Model):
    _inherit = 'jakh.health.run'

    summary_text = fields.Text(string='Run summary', compute='_compute_summary_text')

    def _visible_totals(self):
        """One source for the run and optional review. Never read private finding details."""
        self.ensure_one()
        self.check_access('read')
        if self.state != 'done':
            raise UserError(self.env._('Select a finished run.'))
        results = self.env['jakh.health.result'].search([('run_id', '=', self.id)])
        tr = self.env._
        return [
            (tr('Checks passed'), sum(r.result == 'passed' for r in results)),
            (tr('Checks with findings'), sum(r.result == 'problems' for r in results)),
            (tr('High or critical checks with findings'),
             sum(r.result == 'problems' and r.severity in ('critical', 'high') for r in results)),
            (tr('Records flagged across checks'), sum(r.total for r in results)),
            (tr('Could not check'), sum(r.result == 'could_not_check' for r in results)),
            (tr('Not applicable'), sum(r.result == 'not_applicable' for r in results)),
        ]

    @api.depends('state', 'result_ids.result', 'result_ids.total', 'result_ids.severity')
    @api.depends_context('uid', 'lang', 'allowed_company_ids')
    def _compute_summary_text(self):
        for run in self:
            run.summary_text = False
            if run.state == 'done':
                run.summary_text = '   ·   '.join('%s (%d)' % pair for pair in run._visible_totals())

    @api.model
    def _demo_examples(self):
        params = self.env['ir.config_parameter'].sudo()
        if not params.get_bool('jakh_branding.demonstration_database'):
            return False
        try:
            manifest = json.loads(params.get_str('jakh.sales_demo.manifest') or '{}')
        except ValueError:
            return False
        return (isinstance(manifest, dict) and manifest.get('scenario') == 'jakh-sales-demo-v3'
                and type(manifest.get('company_id')) is int and manifest['company_id'] == self.env.company.id
                and self.env.companies.ids == self.env.company.ids)

    def action_review_guide(self):
        self.browse().check_access('read')
        return dict(type='ir.actions.act_window', name=self.env._('Review guide'),
                    res_model='jakh.health.guide', res_id=self.env.ref('jakh_health.review_help').id,
                    views=[(False, 'form')], target='new')


class HealthGuide(models.Model):
    _name = 'jakh.health.guide'
    _description = 'Health Check guide'

    name = fields.Char(readonly=True, translate=True, required=True)
    examples = fields.Html(string='Demo examples', compute='_compute_examples')

    @api.depends_context('uid', 'lang', 'allowed_company_ids')
    def _compute_examples(self):
        self.examples = self._examples()

    @api.model
    def _examples(self):
        runs = self.env['jakh.health.run']
        runs.check_access('read')
        if not runs._demo_examples():
            return False
        tr = self.env._
        rows = [
            ('A4', tr('New'), tr('A new internal account has never signed in. Confirm who needs it.')),
            ('B4', tr('Changed'), tr('An approval is now three days overdue. Review the deadline with the approver.')),
        ]
        if self.env.user.has_group('jakh_core.group_manager') or self.env.user.has_group('jakh_core.group_auditor'):
            rows.extend([
                ('C4', tr('Cleared'), tr('The journal now has an active default account. The previous finding is gone.')),
                ('D1', tr('Accepted'), tr('A supplier has no phone or email. The director accepted the risk for one week. It still counts.')),
                ('E3', tr('Expired'), tr('All work packages are still drafts. Review the risk again before starting work.')),
            ])
        checks = self.env['jakh.health.check']._checks()
        cards = Markup('').join(
            Markup('<div class="border-bottom py-2"><strong>%s · %s</strong><div>%s</div><p>%s</p></div>')
            % (code, status, tr(checks[code].name), text) for code, status, text in rows if code in checks)
        return Markup('<div><h4>%s</h4>%s</div>') % (tr('Fictional examples outside your run history'), cards)
