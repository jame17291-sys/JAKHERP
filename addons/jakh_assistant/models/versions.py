"""Job type versions (spec: "Jobs"; ticket JA-19).

A job type's configuration (model, effort, system prompt, tools and playbook) lives in git
(lib/jobtypes.py and prompts/). Each distinct configuration that JAKH runs is kept here as a version,
with a copy of everything it was made of, so:

- A merge that changes any part of a type's configuration makes a new version the first time JAKH
  needs it (``_current``).
- A version takes new jobs only after it passed the evaluation cases: an administrator records a live
  evaluation run of that exact configuration (``scripts/assistant_eval.py --live --gate ... --save``),
  and JAKH checks that the report names this version's digest and passed the release gate. Until then
  new jobs go to the newest version of the type that passed. An administrator may also let an
  unevaluated version take jobs; that choice is kept with their name and the time.
- A running job stays on the version it started on, whatever is merged after it started: its requests
  are built from the version's copy (``lib/request.build(version=...)``), not from the files.
"""
import base64
import json

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

from ..lib import jobtypes as jobtypes_lib

VERSION_STATES = [('new', 'Not evaluated'), ('passed', 'Passed the evaluation'),
                  ('allowed', 'Allowed before evaluation'), ('retired', 'Retired')]
TAKES_JOBS = ('passed', 'allowed')


class AssistantJobVersion(models.Model):
    _name = 'jakh.assistant.job.version'
    _description = 'Job type version'
    _order = 'type, id desc'

    type = fields.Char(required=True, readonly=True, index=True, help='The job type, such as payment_application.')
    digest = fields.Char(string='Version', required=True, readonly=True, index=True,
                         help='Names this exact configuration; any change to it makes a new version.')
    name = fields.Char(string='Name', compute='_compute_name')
    state = fields.Selection(VERSION_STATES, string='Status', required=True, default='new', readonly=True)
    config_json = fields.Json(string='Configuration', readonly=True,
                              help='Everything this version of the job works with, as it was when it was tested.')
    model = fields.Char(readonly=True)
    effort = fields.Char(readonly=True)
    budget_usd = fields.Float(string='Budget (USD)', readonly=True)
    evaluation_json = fields.Json(string='Evaluation report', readonly=True)
    evaluated_at = fields.Datetime(string='Evaluated on', readonly=True)
    decided_by = fields.Many2one('res.users', string='Recorded by', readonly=True)
    job_count = fields.Integer(string='Jobs', compute='_compute_job_count')

    _digest_unique = models.Constraint('UNIQUE(type, digest)', 'Each configuration is one version.')

    @api.depends('type', 'digest')
    def _compute_name(self):
        for version in self:
            version.name = '%s %s' % (version.type or '', (version.digest or '')[:8])

    def _compute_job_count(self):
        counts = {version.id: count for version, count in self.env['jakh.assistant.job'].sudo()._read_group(
            [('version_id', 'in', self.ids)], ['version_id'], ['__count'])} if self.ids else {}
        for version in self:
            version.job_count = counts.get(version.id, 0)

    # ------------------------------------------------------------ which version takes new jobs

    @api.model
    def _current(self, job_type):
        """The version made from this release's files, created the first time it is needed."""
        settings = jobtypes_lib.config(job_type)
        digest = jobtypes_lib.digest(settings)
        found = self.sudo().search([('type', '=', job_type), ('digest', '=', digest)], limit=1)
        if not found:
            found = self.sudo().create({'type': job_type, 'digest': digest, 'config_json': settings,
                                        'model': settings['model'], 'effort': settings['effort'],
                                        'budget_usd': settings['budget_usd']})
        return found

    @api.model
    def _for_new_job(self, job_type):
        """The version a new job runs on: this release's if it may take jobs, else the newest that may.
        None when no version of the type may take jobs yet."""
        current = self._current(job_type)
        if current.state in TAKES_JOBS:
            return current
        return self.sudo().search([('type', '=', job_type), ('state', 'in', TAKES_JOBS)], order='id desc', limit=1) or None

    def _request_version(self):
        """What ``lib/request.build`` needs to rebuild this version's requests."""
        self.ensure_one()
        settings = self.config_json or {}
        return {key: settings[key] for key in ('model', 'effort', 'system', 'surface_playbook', 'playbook', 'tools')
                if key in settings}

    # ------------------------------------------------------------ the administrator's decisions

    def _check_admin(self):
        if not self.env.user.has_group('base.group_system'):
            raise AccessError(self.env._('Only an administrator can change which job versions take jobs.'))

    def action_allow(self):
        """Let a version take jobs before its evaluation run: the owner's call, kept on the version."""
        self._check_admin()
        self.filtered(lambda row: row.state == 'new').sudo().write(
            {'state': 'allowed', 'decided_by': self.env.uid, 'evaluated_at': False})

    def action_retire(self):
        self._check_admin()
        self.sudo().write({'state': 'retired', 'decided_by': self.env.uid})

    def record_evaluation(self, report):
        """Record a live evaluation run (the JSON that ``assistant_eval.py --save`` writes). The version
        passes only if the report's release gate passed and it names this version's digest."""
        self.ensure_one()
        self._check_admin()
        if not isinstance(report, dict):
            raise UserError(self.env._('That is not an evaluation report.'))
        digests = report.get('job_versions') or {}
        if digests.get(self.type) != self.digest:
            raise UserError(self.env._('That evaluation report was run on another version of this job type.'))
        if not report.get('live') or not report.get('gate_passed'):
            raise UserError(self.env._('That evaluation run did not pass the release gate, so the version stays as it is.'))
        self.sudo().write({'state': 'passed', 'evaluation_json': report, 'evaluated_at': fields.Datetime.now(),
                           'decided_by': self.env.uid})
        return True


class AssistantJobVersionEvaluation(models.TransientModel):
    _name = 'jakh.assistant.job.version.evaluation'
    _description = 'Record an evaluation run for a job version'

    version_id = fields.Many2one('jakh.assistant.job.version', required=True)
    report_file = fields.Binary(string='Evaluation report (JSON)', required=True)

    def action_record(self):
        self.ensure_one()
        try:
            report = json.loads(base64.b64decode(self.report_file or b'').decode('utf-8'))
        except (ValueError, UnicodeDecodeError) as error:
            raise UserError(self.env._('That file is not an evaluation report.')) from error
        self.version_id.record_evaluation(report)
        return {'type': 'ir.actions.act_window_close'}
