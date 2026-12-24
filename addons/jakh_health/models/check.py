"""Where health checks are declared, and how one is run safely (ticket HC-02).

An addon adds checks by extending ``_jakh_health_checks`` (calling super) and adding the methods it
names. A method receives one argument, the context: ``company``, ``today`` and ``limits`` (the check's
thresholds as they stood when the run was asked for). It reads with elevated rights, so it must name the
company in every query; the engine refuses an answer that holds another company's record.

``_run_one`` keeps a check from changing anything or holding up the others:

- it runs inside its own savepoint, which is always rolled back, and which PostgreSQL holds read-only, so
  even a direct SQL write fails;
- its database statements stop at the time limit. Python code cannot be stopped from outside, so an
  answer that comes later than the limit is thrown away too.
"""
from datetime import timedelta
import logging
import time
from types import SimpleNamespace

from psycopg2.errors import QueryCanceled

from odoo import api, fields, models

from ..lib import registry

_logger = logging.getLogger(__name__)

TIME_LIMIT = 20             # seconds per check


class OtherCompany(Exception):
    pass


class _Answered(Exception):
    """Leaves the savepoint with its rollback."""


class HealthCheck(models.AbstractModel):
    _name = 'jakh.health.check'
    _description = 'Health checks'

    @api.model
    def _jakh_health_checks(self):
        """The checks of this addon and of those it extends: a list of ``registry.Check``."""
        return []

    @api.model
    def _checks(self):
        """{code: check}, in the order they run."""
        return {check.code: check for check in registry.ordered(self._jakh_health_checks())}

    @api.model
    def _limits(self, check):
        """The check's thresholds: an administrator's system parameter ``jakh_health.<code>.<name>``, or the default."""
        store = self.env['ir.config_parameter'].sudo()
        return {name: max(0, store.get_int('jakh_health.%s.%s' % (check.code.lower(), name), default))
                for name, default in check.thresholds.items()}

    @api.model
    def _run_one(self, code, company, limits):
        """The check's plain answer: result, reason, severity, total, items and duration_ms."""
        started = time.monotonic()
        answer = self._answer(code, company, limits)
        return {'reason': False, **answer, 'duration_ms': int((time.monotonic() - started) * 1000)}

    @api.model
    def _answer(self, code, company, limits):
        def could_not(reason):
            return {'result': registry.COULD_NOT_CHECK, 'reason': reason, 'severity': False, 'total': 0, 'items': []}

        check = self._checks().get(code)
        if not check:
            return could_not('removed')
        if any(model not in self.env for model in check.models):
            return registry.plain(check, registry.not_applicable())
        reader = self.sudo().with_company(company).with_context(allowed_company_ids=company.ids, lang='en_US')
        context = SimpleNamespace(company=reader.env.company, limits=dict(limits),
                                  today=fields.Date.to_date(fields.Datetime.now() + timedelta(hours=4)))  # Gulf date
        cr, answer = self.env.cr, None
        deadline = time.monotonic() + TIME_LIMIT
        try:
            with cr.savepoint():
                cr.execute('SET LOCAL statement_timeout = %s', [int(TIME_LIMIT * 1000)])
                cr.execute('SET LOCAL transaction_read_only = on')
                answer = registry.plain(check, getattr(reader, check.method)(context))
                reader._same_company(answer['items'], context.company)
                raise _Answered()
        except _Answered:
            pass
        except QueryCanceled:
            _logger.warning('Health check %s reached its %s second limit', code, TIME_LIMIT)
            return could_not('time_limit')
        except OtherCompany:
            _logger.error('Health check %s returned a record of another company; its answer was refused', code)
            return could_not('failed')
        except Exception:           # noqa: BLE001 - one check never stops the others
            _logger.warning('Health check %s failed', code, exc_info=True)
            return could_not('failed')
        if time.monotonic() > deadline:
            _logger.warning('Health check %s answered after its %s second limit', code, TIME_LIMIT)
            return could_not('time_limit')
        return answer

    @api.model
    def _same_company(self, items, company):
        """Refuse an answer with a record of another company: checks read past the record rules."""
        ids = {}
        for item in items:
            if item['res_id']:
                ids.setdefault(item['res_model'], []).append(item['res_id'])
        for model, res_ids in ids.items():
            records = self.env[model].browse(res_ids)
            if 'company_ids' in records._fields:        # people and others that work in several companies
                strangers = records.filtered(lambda record: record.company_ids and company not in record.company_ids)
            elif 'company_id' in records._fields:       # no company: shared by all, such as a contact
                strangers = records.filtered(lambda record: record.company_id and record.company_id != company)
            else:
                continue
            if strangers:
                raise OtherCompany(model)
