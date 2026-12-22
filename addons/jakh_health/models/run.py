"""A run of the health checks, and its queue (tickets HC-01 and HC-02).

``request_run`` puts a run in the queue; nothing is checked in a web request. The runner cron takes one
run at a time and saves after every check, so a run whose worker stopped carries on with the checks that
are left. After three such stops it fails and keeps what it has. One run per company is waiting or
running at a time: asking again returns that run. Two people asking at the same moment never make two.

A run keeps the list of checks and the thresholds it was asked with, so a changed threshold never
applies to half a run.
"""
from datetime import timedelta
import logging

from dateutil.relativedelta import relativedelta
from psycopg2.errors import UniqueViolation

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools import mute_logger

_logger = logging.getLogger(__name__)

STATES = [('queued', 'Waiting'), ('running', 'Running'), ('done', 'Finished'), ('failed', 'Stopped')]
ACTIVE = ('queued', 'running')
STALE = timedelta(minutes=10)       # a check takes 20 seconds at most, and each one is saved
MAX_RESTARTS = 3
KEEP_MONTHS = 24


class HealthRun(models.Model):
    _name = 'jakh.health.run'
    _description = 'Health check run'
    _order = 'id desc'

    company_id = fields.Many2one('res.company', required=True, index=True, readonly=True, ondelete='cascade')
    requested_by_id = fields.Many2one('res.users', string='Asked by', required=True, readonly=True, ondelete='restrict')
    origin = fields.Selection([('manual', 'Asked for'), ('schedule', 'Monthly schedule')], string='Started by', required=True,
                              readonly=True, default='manual')
    state = fields.Selection(STATES, string='Status', required=True, readonly=True, default='queued', index=True)
    stop_reason = fields.Selection([('restarts', 'The server stopped three times during the run'),
                                    ('internal', 'An unexpected error')], string='Stopped because', readonly=True)
    started_at = fields.Datetime(string='Started', readonly=True)
    finished_at = fields.Datetime(string='Finished', readonly=True)
    saved_at = fields.Datetime(string='Last saved', readonly=True)
    restarts = fields.Integer(readonly=True)
    plan = fields.Json(string='Checks and thresholds', readonly=True, help='The checks of this run in order, with the thresholds used.')
    app_version = fields.Char(string='Application version', readonly=True)
    result_ids = fields.One2many('jakh.health.result', 'run_id', string='Results', readonly=True)

    _one_active = models.UniqueIndex("(company_id) WHERE state IN ('queued', 'running')",
                                     'A health check of this company is already waiting or running.')

    @api.depends('company_id', 'create_date')
    def _compute_display_name(self):
        for run in self:
            run.display_name = '%s, %s' % (run.company_id.name, fields.Date.to_string(run.create_date) if run.create_date else '')

    # ------------------------------------------------------------ asking for a run

    @api.model
    def request_run(self):
        """Queue a run of the current company. Returns the run's id and status, and whether it already existed."""
        user = self.env.user
        if not (user.has_group('jakh_core.group_manager') or user.has_group('base.group_system')) or user.jakh_access_readonly:
            raise AccessError(self.env._('Only a Construction Director or a system administrator can start a health check.'))
        run, existing = self._queue(self.env.company, 'manual')
        return {'run_id': run.id, 'state': run.state, 'existing': existing}

    @api.model
    def _queue(self, company, origin):
        """(run, whether it was already waiting or running)."""
        Checks = self.env['jakh.health.check']
        plan = [[code, Checks._limits(check)] for code, check in Checks._checks().items()]
        if not plan:
            raise UserError(self.env._('No health checks are installed yet.'))
        active = [('company_id', '=', company.id), ('state', 'in', ACTIVE)]
        Run = self.sudo()
        if run := Run.search(active, limit=1):
            return run, True
        version = self.env['ir.module.module'].sudo()._get('jakh_health').installed_version
        try:
            with mute_logger('odoo.sql_db'), self.env.cr.savepoint():
                run = Run.create({'company_id': company.id, 'requested_by_id': self.env.uid, 'origin': origin, 'plan': plan,
                                  'app_version': version})
        except UniqueViolation:     # someone asked at the same moment
            if run := Run.search(active, limit=1):
                return run, True
            raise UserError(self.env._('A health check of this company was just started. Try again in a moment.'))
        self.env['jakh.audit.event']._append(company, 'health.run.requested', run, {'origin': origin, 'checks': len(plan)})
        self.env.ref('jakh_health.cron_runner').sudo()._trigger()
        return run, False

    # ------------------------------------------------------------ the runner

    @api.model
    def _cron_run(self):
        """The runner cron: woken by ``_queue``, and every ten minutes for runs whose worker stopped."""
        Cron = self.env['ir.cron']
        self._recover()
        Cron._commit_progress(0)
        while run := self._claim():
            Cron._commit_progress(0)            # "running" shows before the first check starts
            try:
                finished = run._run_checks()
            except Exception:                   # noqa: BLE001 - one run never stops the queue
                _logger.exception('Health check run %s stopped', run.id)
                Cron._rollback_progress()
                run._finish('failed', 'internal')
                finished = True
            waiting = self.sudo().search_count([('state', '=', 'queued')])
            if Cron._commit_progress(int(finished), remaining=waiting) <= 0:
                break
        if self.sudo().search_count([('state', '=', 'queued')], limit=1):
            self.env.ref('jakh_health.cron_runner').sudo()._trigger()

    @api.model
    def _claim(self):
        self.env.flush_all()
        self.env.cr.execute("SELECT id FROM jakh_health_run WHERE state = 'queued' ORDER BY id LIMIT 1 FOR UPDATE SKIP LOCKED")
        row = self.env.cr.fetchone()
        run = self.sudo().browse(row and row[0])
        if run:
            now = fields.Datetime.now()
            run.write({'state': 'running', 'started_at': run.started_at or now, 'saved_at': now})
        return run

    @api.model
    def _recover(self):
        """Runs whose worker stopped go back to the queue, three times at most."""
        for run in self.sudo().search([('state', '=', 'running'), ('saved_at', '<', fields.Datetime.now() - STALE)]):
            if run.restarts >= MAX_RESTARTS:
                run._finish('failed', 'restarts')
            else:
                run.write({'state': 'queued', 'restarts': run.restarts + 1})

    def _run_checks(self):
        """Run the checks that have no result yet, saving each. False when the cron's time is up first: the run
        is then back in the queue."""
        self.ensure_one()
        Cron, Checks = self.env['ir.cron'], self.env['jakh.health.check']
        answered = set(self.result_ids.mapped('check_code'))
        left = [(code, limits) for code, limits in self.plan if code not in answered]
        for position, (code, limits) in enumerate(left, 1):
            self.env['jakh.health.result']._store(self, code, Checks._run_one(code, self.company_id, limits))
            self.saved_at = fields.Datetime.now()
            if Cron._commit_progress(0) <= 0 and position < len(left):
                self.state = 'queued'
                return False
        self._finish('done')
        return True

    def _finish(self, state, reason=False):
        self.ensure_one()
        self.write({'state': state, 'stop_reason': reason, 'finished_at': fields.Datetime.now()})
        counts = {}
        for result in self.result_ids:
            counts[result.result] = counts.get(result.result, 0) + 1
        self.with_user(self.requested_by_id).env['jakh.audit.event']._append(
            self.company_id, 'health.run.finished', self, {'state': state, 'reason': reason or '', 'results': counts})

    # ------------------------------------------------------------ the monthly schedule

    @api.model
    def _cron_monthly(self):
        """On the 1st at 04:00 Gulf time: delete runs older than 24 months, then queue one run per company."""
        self.sudo().search([('create_date', '<', fields.Datetime.now() - relativedelta(months=KEEP_MONTHS)),
                            ('state', 'not in', ACTIVE)]).unlink()
        if not self.env['jakh.health.check']._checks():
            return
        for company in self.env['res.company'].sudo().search([]):
            self._queue(company, 'schedule')
