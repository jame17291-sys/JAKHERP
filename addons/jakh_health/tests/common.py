"""Synthetic fixtures for the health check tests (fresh synthetic database only).

The checks here are made up for the engine's own tests; the real ones come with tickets HC-03 to HC-06.
"""
from contextlib import contextmanager
from unittest.mock import patch

from odoo import Command
from odoo.tests import TransactionCase
from odoo.tests.common import new_test_user

from ..lib import registry as R

CONTEXT = {'no_reset_password': True, 'mail_create_nolog': True, 'tracking_disable': True}


class HealthCase(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.other_company = cls.env['res.company'].create({'name': 'QA Health Other Company'})
        mine = {'company_id': cls.company.id, 'company_ids': [Command.set(cls.company.ids)]}
        other = {'company_id': cls.other_company.id, 'company_ids': [Command.set(cls.other_company.ids)]}
        cls.manager = new_test_user(cls.env, login='qa.health.manager', groups='jakh_core.group_manager', context=CONTEXT, **mine)
        cls.other_manager = new_test_user(cls.env, login='qa.health.other', groups='jakh_core.group_manager', context=CONTEXT, **other)
        cls.admin = new_test_user(cls.env, login='qa.health.admin', groups='base.group_system', context=CONTEXT, **mine)
        cls.finance = new_test_user(cls.env, login='qa.health.finance', groups='jakh_core.group_finance', context=CONTEXT, **mine)
        cls.plain = new_test_user(cls.env, login='qa.health.plain', groups='base.group_user', context=CONTEXT, **mine)
        cls.auditor = new_test_user(cls.env, login='qa.health.auditor', groups='base.group_user', context=CONTEXT, **mine)
        setup = cls.env['jakh.access.setup'].create({
            'target_user_id': cls.auditor.id, 'preset_id': cls.env.ref('jakh_core.access_preset_auditor').id,
            'name': cls.auditor.name, 'login': cls.auditor.login, 'project_scope': 'company', 'company_id': cls.company.id,
            'company_ids': [Command.set(cls.company.ids)], 'reason': 'QA health check auditor'})
        setup.action_preview()
        setup.action_apply()

    @contextmanager
    def checks(self, **methods):
        """Install made-up checks: A1=method, or A1=(method, {Check values})."""
        Model = self.env.registry['jakh.health.check']
        found, patches = [], []
        for code, spec in methods.items():
            method, values = spec if isinstance(spec, tuple) else (spec, {})
            name = '_qa_' + code.lower()
            area = {'A': 'access', 'B': 'approvals', 'C': 'accounting', 'D': 'master_data', 'E': 'projects'}[code[0]]
            found.append(R.Check(**{'code': code, 'area': area, 'severity': 'high', 'name': 'QA ' + code, 'method': name, **values}))
            patches.append(patch.object(Model, name, method, create=True))
        patches.append(patch.object(Model, '_jakh_health_checks', lambda self: list(found)))
        for item in patches:
            item.start()
        try:
            yield
        finally:
            for item in reversed(patches):
                item.stop()

    @contextmanager
    def runner(self, left=float('inf'), after=None):
        """Let the cron method run inside a test transaction. ``left``: the seconds the cron says are left."""
        commits = []

        def commit(cron, processed=0, *, remaining=None, deactivate=False):
            cron.env.flush_all()
            commits.append(processed)
            return left() if callable(left) else left

        Cron = self.env.registry['ir.cron']
        with patch.object(Cron, '_commit_progress', commit), patch.object(Cron, '_rollback_progress', lambda cron: None):
            yield commits

    def run_now(self, user=None):
        """Ask for a run and let the runner finish it."""
        Run = self.env['jakh.health.run']
        answer = Run.with_user(user or self.manager).with_company(self.company).request_run()
        with self.runner():
            Run._cron_run()
        return Run.browse(answer['run_id'])


def passes(self, context):
    return R.found([])


def flags(model, *ids, **values):
    """A made-up check that flags these records."""
    return lambda self, context: R.found([R.Item(model, res_id, **values) for res_id in ids])
