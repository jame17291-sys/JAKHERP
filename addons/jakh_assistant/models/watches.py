"""More watches for the morning brief (spec: "Watches"; tickets JA-54, JA-97, JA-98, JA-55, JA-99).

Like phase 1's watches, these run as fixed rules inside JAKH, so every figure is JAKH's own:

- Margin slip (JA-54): projects whose forecast margin fell by 2 points or more in 30 days, with the cost
  lines whose cost grew most in that time cited by name and amount. (The spec has the model write this
  explanation; a rule citing the lines gives the same facts with no figure from the model.)
- Real payment days (JA-97): each customer's average days from invoice to payment, weighted by amount,
  from the invoices they paid in the last 12 months.
- Cash gap (JA-98): the next 30 days of open customer invoices, expected on each customer's real payment
  days, against open supplier bills by their due date and the bank balance today.
- Watch templates (JA-55): a threshold on a project report, or a date rule on guarantees, invoices or
  bills, with its parameters and its owner; each runs nightly and posts items like the built-in watches.
- "Add a watch" (JA-99): plain words become a watch from a template, shown for confirmation first; a
  request no template fits gets a plain answer.
"""
from collections import defaultdict
from datetime import timedelta
from decimal import Decimal
import logging

from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.tools import LazyTranslate

from odoo.addons.jakh_ai import access as ai_access

from ..lib import request as request_lib
from ..lib import sitenotes as site_lib
from . import brief as brief_module
from .brief import text

_logger = logging.getLogger(__name__)
_lt = LazyTranslate(__name__)

MARGIN_POINTS = 2.0
MARGIN_DAYS = 30
CASH_DAYS = 30
PAYMENT_HISTORY_DAYS = 365
MIN_PAID_INVOICES = 3

REPORT_METRICS = ('forecast_margin_percent', 'physical_percent', 'financial_percent', 'billing_percent',
                  'cost_percent')
RULES = {
    # rule: (model, date field, domain builder) — every rule looks a number of days ahead or past.
    'guarantee_expiry': 'jakh.bank.guarantee',
    'customer_invoice_overdue': 'account.move',
    'supplier_bill_due': 'account.move',
}
OWNER_GROUPS = ('jakh_core.group_manager', 'jakh_core.group_finance', 'jakh_core.group_project_manager',
                'jakh_core.group_commercial')

brief_module.WATCH_ROLES.update({
    'margin_slip': ('jakh_core.group_manager', 'jakh_core.group_project_manager', 'jakh_core.group_commercial',
                    'jakh_core.group_finance'),
    'cash_gap': ('jakh_core.group_manager', 'jakh_core.group_finance'),
})
brief_module.CANDIDATE_WATCHES.extend(['margin_slip', 'cash_gap', 'custom'])
brief_module.WATCH_LABELS.update({'margin_slip': _lt('Margin falling'), 'cash_gap': _lt('Cash gap ahead'),
                                  'custom': _lt('Your watch')})
brief_module.TEXTS.update({
    'margin_title': _lt('%(project)s forecast margin fell %(points)s points in 30 days'),
    'margin_why': _lt('Forecast margin went from %(before)s%% to %(now)s%%. Cost grew most on %(lines)s.'),
    'margin_open': _lt('Open the project'),
    'margin_ask': _lt('Ask why'),
    'margin_question': _lt('Why did the forecast margin of %(project)s fall in the last 30 days?'),
    'cash_title': _lt('Cash may run short on %(date)s'),
    'cash_why': _lt('Bank balance %(balance)s, customers expected to pay %(receipts)s on their real payment days, '
                    'supplier bills due %(bills)s: short by %(gap)s on %(date)s.'),
    'cash_ask': _lt('Ask about it'),
    'cash_question': _lt('How can we cover the cash gap on %(date)s?'),
    'custom_title': _lt('Your watch: %(name)s'),
    'custom_why': _lt('%(detail)s'),
    'custom_open': _lt('Open it'),
})


class AssistantBriefWatches(models.AbstractModel):
    _inherit = 'jakh.assistant.brief'

    # ------------------------------------------------------------ margin slip (JA-54)

    @api.model
    def _margin_percent(self, summary):
        revenue, margin = summary.get('revised_revenue'), summary.get('forecast_margin')
        if not revenue or margin is None:
            return None
        return float(Decimal(str(margin)) / Decimal(str(revenue)) * 100)

    @api.model
    def _watch_margin_slip(self, company, today):
        Control = self.env['jakh.construction.control'].sudo()
        projects = self.env['project.project'].sudo().search([('company_id', '=', company.id)])
        before_day = today - timedelta(days=MARGIN_DAYS)
        found = []
        for project in projects:
            try:
                now, before = Control._summary(project, today), Control._summary(project, before_day)
            except Exception:       # noqa: BLE001 - a project without reports is skipped, never guessed
                continue
            now_pct, before_pct = self._margin_percent(now), self._margin_percent(before)
            if now_pct is None or before_pct is None or before_pct - now_pct < MARGIN_POINTS:
                continue
            lines = self._grown_lines(Control, project, before_day, today)
            drop = float(Decimal(str(before.get('forecast_margin') or 0)) - Decimal(str(now.get('forecast_margin') or 0)))
            found.append({
                'watch': 'margin_slip', 'record': ('project.project', project.id), 'due': today,
                'amount': self._aed(company, abs(drop), company.currency_id, today), 'days_left': 0,
                'title': text('margin_title', project=project.display_name, points='%.1f' % (before_pct - now_pct)),
                'why': text('margin_why', before='%.1f' % before_pct, now='%.1f' % now_pct,
                            lines=', '.join(lines) or '-'),
                'sources': [('project.project', project.id)],
                'actions': [{'label': 'margin_open', 'source': 0},
                            {'label': 'margin_ask', 'question': text('margin_question', project=project.display_name)}],
            })
        return found

    @api.model
    def _grown_lines(self, Control, project, before_day, today, limit=3):
        def by_key(rows):
            totals = defaultdict(Decimal)
            names = {}
            for row in rows:
                key = row.get('wbs_id') or 0
                totals[key] += Decimal(str(row.get('actual_cost') or 0)) + Decimal(str(row.get('commitments') or 0))
                names[key] = row.get('wbs') or ''
            return totals, names
        now, names = by_key(Control._cost_rows(project, today))
        before, _ = by_key(Control._cost_rows(project, before_day))
        grown = sorted(((now[key] - before.get(key, Decimal(0)), key) for key in now), reverse=True)
        return ['%s (+%s)' % (names[key], '{:,.0f}'.format(float(amount))) for amount, key in grown[:limit] if amount > 0]

    # ------------------------------------------------------------ real payment days (JA-97) and cash gap (JA-98)

    @api.model
    def _payment_days(self, company, today=None):
        """partner id -> (average days from invoice to payment, weighted by amount; invoices counted)."""
        today = today or fields.Date.context_today(self)
        Move = self.env['account.move'].sudo()
        invoices = Move.search([('company_id', '=', company.id), ('move_type', '=', 'out_invoice'), ('state', '=', 'posted'),
                                ('payment_state', 'in', ('paid', 'in_payment')),
                                ('invoice_date', '>=', today - timedelta(days=PAYMENT_HISTORY_DAYS))])
        sums = defaultdict(lambda: [0.0, 0.0, 0])
        for invoice in invoices:
            lines = invoice.line_ids.filtered(lambda line: line.account_id.account_type == 'asset_receivable')
            dates = [date for date in lines.matched_credit_ids.mapped('max_date') if date]
            if not dates or not invoice.invoice_date:
                continue
            days = max(0, (max(dates) - invoice.invoice_date).days)
            weight = abs(invoice.amount_total_signed) or 1.0
            row = sums[invoice.commercial_partner_id.id]
            row[0] += days * weight
            row[1] += weight
            row[2] += 1
        return {partner: (round(total / weight, 1), count) for partner, (total, weight, count) in sums.items()
                if count >= MIN_PAID_INVOICES}

    @api.model
    def _watch_cash_gap(self, company, today):
        Move = self.env['account.move'].sudo()
        days = self._payment_days(company, today)
        horizon = today + timedelta(days=CASH_DAYS)
        flows = defaultdict(float)
        receipts = 0.0
        for invoice in Move.search([('company_id', '=', company.id), ('move_type', '=', 'out_invoice'),
                                    ('state', '=', 'posted'), ('payment_state', 'in', ('not_paid', 'partial'))]):
            real = days.get(invoice.commercial_partner_id.id)
            expected = (invoice.invoice_date + timedelta(days=real[0])) if real and invoice.invoice_date else \
                (invoice.invoice_date_due or invoice.invoice_date)
            expected = max(expected or today, today)
            if expected <= horizon:
                flows[expected] += abs(invoice.amount_residual_signed)
                receipts += abs(invoice.amount_residual_signed)
        bills = 0.0
        for bill in Move.search([('company_id', '=', company.id), ('move_type', '=', 'in_invoice'), ('state', '=', 'posted'),
                                 ('payment_state', 'in', ('not_paid', 'partial'))]):
            due = max(bill.invoice_date_due or bill.invoice_date or today, today)
            if due <= horizon:
                flows[due] -= abs(bill.amount_residual_signed)
                bills += abs(bill.amount_residual_signed)
        journals = self.env['account.journal'].sudo().search([('company_id', '=', company.id), ('type', 'in', ('bank', 'cash'))])
        balance = 0.0
        for journal in journals:
            account = journal.default_account_id
            if account:
                balance += sum(self.env['account.move.line'].sudo().search(
                    [('account_id', '=', account.id), ('parent_state', '=', 'posted')]).mapped('balance'))
        running = balance
        for day in sorted(flows):
            running += flows[day]
            if running < 0:
                money = '{:,.0f}'.format
                return [{
                    'watch': 'cash_gap', 'record': ('res.company', company.id), 'due': day,
                    'amount': self._aed(company, -running, company.currency_id, today), 'days_left': (day - today).days,
                    'title': text('cash_title', date=day.isoformat()),
                    'why': text('cash_why', balance=money(balance), receipts=money(receipts), bills=money(bills),
                                gap=money(-running), date=day.isoformat()),
                    'sources': [('res.company', company.id)],
                    'actions': [{'label': 'cash_ask', 'question': text('cash_question', date=day.isoformat())}],
                }]
        return []

    # ------------------------------------------------------------ watch templates (JA-55)

    @api.model
    def _watch_custom(self, company, today):
        found = []
        for watch in self.env['jakh.assistant.watch'].sudo().search([('company_id', '=', company.id),
                                                                     ('active', '=', True)]):
            owner = watch.owner_id
            if not owner.active or company not in owner.company_ids:
                continue
            try:
                hits = watch.with_user(owner).with_company(company)._run(today)
            except Exception:       # noqa: BLE001 - one broken watch does not stop the brief
                _logger.exception('Assistant watch %s failed', watch.id)
                continue
            for record, due, detail in hits:
                found.append({
                    'watch': 'custom', 'owner': owner.id, 'record': (record._name, record.id), 'due': due,
                    'amount': 0.0, 'days_left': max(0, (due - today).days),
                    'title': text('custom_title', name=watch.name or watch.template), 'why': text('custom_why', detail=detail),
                    'sources': [(record._name, record.id)], 'actions': [{'label': 'custom_open', 'source': 0}],
                })
        return found


class AssistantWatch(models.Model):
    _inherit = 'jakh.assistant.watch'

    name = fields.Char(readonly=True)
    template = fields.Selection([('report_threshold', 'Threshold on a project report'), ('rule', 'Date rule')],
                                required=True, readonly=True)

    @api.model
    def _check_params(self, template, params):
        params = dict(params or {})
        if template == 'report_threshold':
            if params.get('metric') not in REPORT_METRICS or params.get('op') not in ('below', 'above'):
                raise UserError(self.env._('That threshold is not one JAKH can watch.'))
            params['value'] = float(params.get('value'))
            if params.get('project_id'):
                project = self.env['project.project'].browse(int(params['project_id'])).exists()
                if not project:
                    raise UserError(self.env._('That project does not exist or you can\'t open it.'))
                project.check_access('read')
                params['project_id'] = project.id
            else:
                params['project_id'] = False
        elif template == 'rule':
            if params.get('rule') not in RULES:
                raise UserError(self.env._('That rule is not one JAKH can watch.'))
            params['days'] = max(0, min(365, int(params.get('days') or 0)))
            self.env[RULES[params['rule']]].check_access('read')
        else:
            raise UserError(self.env._('That watch template does not exist.'))
        return params

    def _run(self, today):
        """(record, due date, detail) for each hit, read with the owner's rights."""
        self.ensure_one()
        params = self.params_json or {}
        hits = []
        if self.template == 'report_threshold':
            Control = self.env['jakh.construction.control']
            projects = self.env['project.project'].browse(params['project_id']) if params.get('project_id') else \
                self.env['project.project'].search([('company_id', '=', self.company_id.id)])
            for project in projects:
                summary = Control._summary(project, today)
                value = self._metric(summary, params['metric'])
                if value is None:
                    continue
                if (params['op'] == 'below' and value < params['value']) or (params['op'] == 'above' and value > params['value']):
                    hits.append((project, today, '%s: %s %.1f (%s %s)' % (project.display_name, params['metric'], value,
                                                                         params['op'], params['value'])))
            return hits
        rule, days = params['rule'], params['days']
        if rule == 'guarantee_expiry':
            for row in self.env['jakh.bank.guarantee'].search([('company_id', '=', self.company_id.id), ('state', '=', 'active'),
                                                               ('expiry_date', '>=', today),
                                                               ('expiry_date', '<=', today + timedelta(days=days))]):
                hits.append((row, row.expiry_date, '%s expires on %s' % (row.display_name, row.expiry_date)))
        else:
            move_type = 'out_invoice' if rule == 'customer_invoice_overdue' else 'in_invoice'
            domain = [('company_id', '=', self.company_id.id), ('move_type', '=', move_type), ('state', '=', 'posted'),
                      ('payment_state', 'in', ('not_paid', 'partial'))]
            if rule == 'customer_invoice_overdue':
                domain.append(('invoice_date_due', '<=', today - timedelta(days=days)))
            else:
                domain += [('invoice_date_due', '>=', today), ('invoice_date_due', '<=', today + timedelta(days=days))]
            for move in self.env['account.move'].search(domain, limit=50):
                hits.append((move, move.invoice_date_due, '%s, due %s' % (move.display_name, move.invoice_date_due)))
        return hits

    @api.model
    def _metric(self, summary, metric):
        if metric == 'forecast_margin_percent':
            return self.env['jakh.assistant.brief']._margin_percent(summary)
        if metric == 'cost_percent':
            budget, actual = summary.get('revised_budget'), summary.get('actual_cost')
            return float(Decimal(str(actual)) / Decimal(str(budget)) * 100) if budget else None
        value = summary.get(metric)
        return None if value is None else float(value)

    # ------------------------------------------------------------ "Add a watch" (JA-99)

    @api.model
    def interpret(self, words):
        """Plain words to a watch from a template, for the person to confirm. Creates nothing."""
        if not self.env.user.has_groups(','.join(OWNER_GROUPS)):
            raise UserError(self.env._('Watches are for managers, finance, project managers and commercial staff.'))
        mode, _reason = self.env['jakh.assistant.ask']._state()
        if mode != 'ready':
            raise UserError(self.env._('The assistant is not available.'))
        params = ai_access.params(self.env)
        definition = {
            'name': 'watch_from_words', 'strict': True,
            'description': 'The watch the person asked for, from the two templates, or none when neither fits.',
            'input_schema': {'type': 'object', 'additionalProperties': False,
                             'required': ['fits', 'name', 'template', 'metric', 'op', 'value', 'project_name', 'rule',
                                          'days', 'reason'],
                             'properties': {
                                 'fits': {'type': 'boolean'}, 'name': {'type': 'string'},
                                 'template': {'type': ['string', 'null'], 'enum': ['report_threshold', 'rule', None]},
                                 'metric': {'type': ['string', 'null'], 'enum': list(REPORT_METRICS) + [None]},
                                 'op': {'type': ['string', 'null'], 'enum': ['below', 'above', None]},
                                 'value': {'type': ['number', 'null']},
                                 'project_name': {'type': ['string', 'null']},
                                 'rule': {'type': ['string', 'null'], 'enum': list(RULES) + [None]},
                                 'days': {'type': ['integer', 'null']},
                                 'reason': {'type': 'string', 'description': 'When it does not fit: why, plainly.'}}}}
        built = {'model': request_lib.MODEL, 'max_tokens': 4000, 'inference_geo': params['geo'],
                 'thinking': {'type': 'adaptive', 'display': 'omitted'}, 'output_config': {'effort': 'low'},
                 'fallbacks': 'default', 'betas': [request_lib.FALLBACK_BETA], 'tools': [definition],
                 'tool_choice': {'type': 'auto'},
                 'system': [{'type': 'text', 'text': (
                     'Map the request to one JAKH watch template. report_threshold watches a project metric '
                     '(forecast_margin_percent, physical_percent, financial_percent, billing_percent, cost_percent) '
                     'below or above a value. rule watches guarantee_expiry (days ahead), customer_invoice_overdue '
                     '(days past due) or supplier_bill_due (days ahead). JAKH records nothing else, such as '
                     'subcontractor insurance: then fits is false. Call watch_from_words once.')}],
                 'messages': [{'role': 'user', 'content': [{'type': 'text', 'text': '<request>%s</request>' %
                                                            (words or '')[:1000]}]}]}
        spec, _rows, code = site_lib.call_tool(self.env['jakh.assistant.ask']._client(), built, 'watch_from_words')
        if spec is None:
            raise UserError(self.env._('That could not be understood (%s). Try other words.', code))
        if not spec.get('fits'):
            return {'fits': False, 'reason': spec.get('reason') or self.env._('No watch template fits this yet.')}
        result = {'fits': True, 'name': spec.get('name') or '', 'template': spec.get('template')}
        if spec.get('template') == 'report_threshold':
            project = False
            if spec.get('project_name'):
                project = self.env['project.project'].search([('name', 'ilike', spec['project_name'])], limit=2)
                project = project if len(project) == 1 else False
            result['params'] = {'metric': spec.get('metric'), 'op': spec.get('op'), 'value': spec.get('value'),
                                'project_id': project.id if project else False}
            result['project'] = project.display_name if project else self.env._('All projects')
        else:
            result['params'] = {'rule': spec.get('rule'), 'days': spec.get('days') or 0}
        try:
            self._check_params(result['template'], result['params'])
        except (UserError, TypeError, ValueError):
            return {'fits': False, 'reason': self.env._('No watch template fits this yet.')}
        return result

    @api.model
    def add_confirmed(self, name, template, params):
        """Create the watch after the person confirmed it; it runs from the next morning brief."""
        if not self.env.user.has_groups(','.join(OWNER_GROUPS)):
            raise UserError(self.env._('Watches are for managers, finance, project managers and commercial staff.'))
        params = self._check_params(template, params)
        watch = self.sudo().create({'company_id': self.env.company.id, 'owner_id': self.env.uid, 'template': template,
                                    'params_json': params, 'name': (name or '')[:120] or template})
        return watch.id

    @api.model
    def my_watches(self):
        return [{'id': row.id, 'name': row.name, 'template': row.template, 'params': row.params_json}
                for row in self.sudo().search([('owner_id', '=', self.env.uid), ('active', '=', True)])]

    def stop(self):
        watch = self.sudo().browse(self.id)
        if watch.owner_id != self.env.user:
            raise UserError(self.env._('Only its owner can stop a watch.'))
        watch.active = False
        return True
