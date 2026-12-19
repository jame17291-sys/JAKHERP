"""Monitoring, alerts and caps (JA-29) and the weekly answer audit (JA-30).

Every day JAKH measures, per company, over the last seven days: cost, time to first words and to a
whole answer, tool errors, number-check misses, refusals and the brief's "Not useful" rate. It alerts
the company's system administrators in their JAKH inbox when number-check misses reach 0.5% of
answers, "Not useful" 25% of brief feedback, tool errors 2% of tool calls, or the month's cost 80% of
the company's monthly cap. At 100% of the cap Ask stops taking questions (models/ask.py).

Every week JAKH picks 50 finished answers per company for a person to check against JAKH. Each one
marked as a mistake gets a draft evaluation case for the team to add to the evaluation set.
"""
from datetime import timedelta
import random

from odoo import api, fields, models
from odoo.tools import LazyTranslate

_lt = LazyTranslate(__name__)

WINDOW_DAYS = 7
THRESHOLDS = {'unchecked_rate': 0.005, 'not_useful_rate': 0.25, 'tool_error_rate': 0.02, 'cap_used': 0.8}
AUDIT_SAMPLE = 50
ALERT_TEXTS = {
    'unchecked_rate': _lt('Ask: %(value).1f%% of answers in the last 7 days had a figure the number check could not '
                          'match (alert at 0.5%%).'),
    'not_useful_rate': _lt('Morning brief: %(value).1f%% of brief feedback in the last 7 days was "Not useful" '
                           '(alert at 25%%).'),
    'tool_error_rate': _lt('Assistant: %(value).1f%% of tool calls in the last 7 days failed or were refused '
                           '(alert at 2%%).'),
    'cap_used': _lt('Assistant: this month\'s cost has reached %(value).0f%% of the company\'s monthly limit.'),
}


def median(values):
    values = sorted(values)
    if not values:
        return 0
    middle = len(values) // 2
    return values[middle] if len(values) % 2 else (values[middle - 1] + values[middle]) / 2


def percentile(values, share):
    values = sorted(values)
    if not values:
        return 0
    return values[min(len(values) - 1, int(round(share * (len(values) - 1))))]


class AssistantMonitor(models.AbstractModel):
    _name = 'jakh.assistant.monitor'
    _description = 'Assistant monitoring'

    @api.model
    def _metrics(self, company, days=WINDOW_DAYS):
        since = fields.Datetime.now() - timedelta(days=days)
        Message = self.env['jakh.assistant.message'].sudo()
        answers = Message.search([('company_id', '=', company.id), ('role', '=', 'assistant'),
                                  ('create_date', '>=', since), ('state', '!=', 'running')])
        finished = answers.filtered(lambda row: row.state in ('done', 'cut_off'))
        audit = self.env['jakh.assistant.audit'].sudo()
        calls = audit.search_count([('company_id', '=', company.id), ('create_date', '>=', since)])
        failed_calls = audit.search_count([('company_id', '=', company.id), ('create_date', '>=', since),
                                           ('error', '!=', False)])
        items = self.env['jakh.assistant.brief.item'].sudo()
        feedback = items.search_count([('company_id', '=', company.id), ('write_date', '>=', since),
                                       ('status', 'in', ('acted', 'dismissed', 'not_useful'))])
        not_useful = items.search_count([('company_id', '=', company.id), ('write_date', '>=', since),
                                         ('status', '=', 'not_useful')])
        unchecked = len(finished.filtered(lambda row: (row.content_json or {}).get('unchecked')))
        cap = self.env['jakh.assistant.ask']._monthly_cap()
        month_cost = self.env['jakh.assistant.ask']._month_cost(company)
        return {
            'answers': len(answers), 'cost_usd': round(sum(answers.mapped('cost_usd')), 4),
            'cost_per_day_usd': round(sum(answers.mapped('cost_usd')) / days, 4),
            'first_words_median_ms': median([row.first_text_ms for row in finished if row.first_text_ms]),
            'answer_p90_ms': percentile([row.duration_ms for row in finished if row.duration_ms], 0.9),
            'refusals': len(answers.filtered(lambda row: row.state == 'refused')),
            'failed': len(answers.filtered(lambda row: row.state == 'failed')),
            'unchecked_rate': unchecked / len(finished) if finished else 0.0,
            'tool_calls': calls, 'tool_error_rate': failed_calls / calls if calls else 0.0,
            'brief_feedback': feedback, 'not_useful_rate': not_useful / feedback if feedback else 0.0,
            'month_cost_usd': round(month_cost, 4), 'monthly_cap_usd': cap,
            'cap_used': month_cost / cap if cap else 0.0,
        }

    @api.model
    def _alerts(self, metrics):
        found = []
        for key, limit in THRESHOLDS.items():
            if metrics[key] >= limit and (key != 'unchecked_rate' or metrics['answers']):
                found.append((key, metrics[key] * 100))
        return found

    @api.model
    def _cron_monitor(self):
        for company in self.env['res.company'].sudo().search([]):
            metrics = self._metrics(company)
            alerts = self._alerts(metrics)
            if not alerts:
                continue
            admins = self.env['res.users'].sudo().search([('company_ids', 'in', company.id), ('share', '=', False)])
            admins = admins.filtered(lambda user: user.has_group('base.group_system'))
            if not admins:
                continue
            body = '<br/>'.join(self.env._(ALERT_TEXTS[key]) % {'value': value} for key, value in alerts)
            self.env['mail.thread'].sudo().message_notify(
                partner_ids=admins.partner_id.ids, subject=self.env._('JAKH Assistant alert: %s', company.name),
                body=body)

    @api.model
    def _cron_weekly_audit(self):
        """Pick up to 50 finished answers per company from the last week for a person to check."""
        since = fields.Datetime.now() - timedelta(days=7)
        Message = self.env['jakh.assistant.message'].sudo()
        picked = 0
        for company in self.env['res.company'].sudo().search([]):
            pool = Message.search([('company_id', '=', company.id), ('role', '=', 'assistant'), ('state', '=', 'done'),
                                   ('create_date', '>=', since), ('audit_status', '=', False)])
            sample = random.sample(list(pool), min(AUDIT_SAMPLE, len(pool)))
            if sample:
                Message.browse([row.id for row in sample]).write({'audit_status': 'to_check'})
                picked += len(sample)
        return picked
