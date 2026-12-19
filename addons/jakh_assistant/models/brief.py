"""The morning brief (tickets JA-22, JA-23, JA-24, JA-26, JA-27, JA-76 and JA-77).

Each user gets up to five items on the JAKH home screen by 06:30 Gulf time, ranked by money and
days at stake. Phase 1 ships the first three watches; all three run inside JAKH (owner decision
JA-01, 18 December 2026: the assistant runs inside JAKH), as fixed rules on JAKH's own data, so no
data leaves JAKH for the brief:

- guarantee_expiry: active bonds, advance payment guarantees and other guarantees that expire within
  45 days (the guarantee register).
- invoice_mismatch: supplier bills of the last seven days whose lines bill more than was received,
  or at a price more than 1% off the purchase order.
- notice_time_bar: instructions, variations that ask for time, and RFI answers with a cost or time
  impact, on contracts whose notice clauses a contracts lead has confirmed. JAKH computes each
  deadline from the clause's time limit; an unconfirmed clause is never used.

Ranking (proposals to tune in the pilot): score = money at stake in AED × urgency × feedback weight.
Urgency by days left: 7 or fewer 1.0; 8 to 14, 0.7; 15 to 30, 0.4; over 30, 0.2. The weight per user
and watch starts at 1.0; each "Not useful" multiplies it by 0.8 (down to 0.3) and each item acted on
by 1.1 (up to 1.5). Money unknown (a notice) counts at the company's AI materiality amount.

An item goes only to users whose role fits the watch and who can open every one of its sources.
Its key is watch, record and deadline: it shows again only if its amount or deadline changes.
"""
from datetime import date, timedelta
import logging

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools import LazyTranslate

_lt = LazyTranslate(__name__)

_logger = logging.getLogger(__name__)

PER_USER = 5
GUARANTEE_DAYS = 45
INVOICE_DAYS = 7
PRICE_TOLERANCE = 0.01
NOTICE_LOOKBACK_DAYS = 60
WEIGHT_DOWN, WEIGHT_UP, WEIGHT_MIN, WEIGHT_MAX = 0.8, 1.1, 0.3, 1.5
WATCH_ROLES = {
    'guarantee_expiry': ('jakh_core.group_manager', 'jakh_core.group_finance', 'jakh_core.group_commercial'),
    'invoice_mismatch': ('jakh_core.group_manager', 'jakh_core.group_finance', 'jakh_core.group_procurement',
                         'jakh_core.group_ap_clerk'),
    'notice_time_bar': ('jakh_core.group_manager', 'jakh_core.group_project_manager', 'jakh_core.group_commercial'),
}
# The watches run nightly, in this order; models/watches.py adds margin slip, cash gap and people's own.
CANDIDATE_WATCHES = ['guarantee_expiry', 'invoice_mismatch', 'notice_time_bar']
WATCH_LABELS = {'guarantee_expiry': _lt('Guarantee expiring'), 'invoice_mismatch': _lt('Supplier bill does not match'),
                'notice_time_bar': _lt('Notice deadline')}
GUARANTEE_KINDS = {'bid': _lt('Bid bond'), 'performance': _lt('Performance bond'),
                   'advance': _lt('Advance payment guarantee'), 'retention': _lt('Retention bond'),
                   'other': _lt('Guarantee')}
# Item text is stored as a template key and its values, and written in the reader's language.
TEXTS = {
    'guarantee_title': _lt('%(kind)s %(name)s expires in %(days)s days'),
    'guarantee_why': _lt('%(kind)s %(name)s from %(bank)s expires on %(date)s. Ask the bank to extend it, or confirm '
                         'it can be released, before then.'),
    'guarantee_open': _lt('Open the guarantee'),
    'guarantee_ask': _lt('Ask about it'),
    'guarantee_question': _lt('What should I do about guarantee %(name)s before it expires?'),
    'bill_title': _lt('Bill %(bill)s from %(supplier)s does not match its order'),
    'bill_why': _lt('Check it with the supplier before paying: %(reasons)s.'),
    'bill_over': _lt('%(line)s bills %(quantity)s more than was received'),
    'bill_price': _lt('%(line)s is billed at %(billed)s against %(ordered)s on the order'),
    'bill_open': _lt('Open the bill'),
    'order_open': _lt('Open the order'),
    'notice_title': _lt('Notice under clause %(clause)s due in %(days)s days'),
    'notice_why': _lt('%(event)s on %(date)s may need a notice under clause %(clause)s of %(contract)s, within '
                      '%(limit)s days: by %(due)s.'),
    'notice_why_party': _lt('%(event)s on %(date)s may need a notice to %(party)s under clause %(clause)s of '
                            '%(contract)s, within %(limit)s days: by %(due)s.'),
    'notice_open': _lt('Open the event'),
    'notice_ask': _lt('Ask what the notice needs'),
    'notice_question': _lt('What does a notice under clause %(clause)s of %(contract)s need to say?'),
    'an_event': _lt('An event'),
    'a_line': _lt('A line'),
}


def text(key, **values):
    return [key, values]


def urgency(days_left):
    if days_left <= 7:
        return 1.0
    if days_left <= 14:
        return 0.7
    if days_left <= 30:
        return 0.4
    return 0.2


def weight(not_useful, acted):
    value = 1.0 * (WEIGHT_DOWN ** not_useful) * (WEIGHT_UP ** acted)
    return max(WEIGHT_MIN, min(WEIGHT_MAX, value))


def score(amount, days_left, feedback_weight):
    return round(max(amount, 0.0) * urgency(days_left) * feedback_weight, 2)


class AssistantBrief(models.AbstractModel):
    _name = 'jakh.assistant.brief'
    _description = 'Morning brief'

    # ------------------------------------------------------------ watches (fixed rules, sudo, one company)

    @api.model
    def _aed(self, company, amount, currency, day):
        aed = self.env.ref('base.AED', raise_if_not_found=False) or company.currency_id
        if not currency or currency == aed:
            return float(amount or 0.0)
        return currency._convert(amount or 0.0, aed, company, day or fields.Date.today())

    @api.model
    def _watch_guarantee_expiry(self, company, today):
        Guarantee = self.env['jakh.bank.guarantee'].sudo()
        rows = Guarantee.search([('company_id', '=', company.id), ('state', '=', 'active'),
                                 ('expiry_date', '>=', today), ('expiry_date', '<=', today + timedelta(days=GUARANTEE_DAYS))])
        found = []
        for guarantee in rows:
            days_left = (guarantee.expiry_date - today).days
            kind = guarantee.kind if guarantee.kind in GUARANTEE_KINDS else 'other'
            found.append({
                'watch': 'guarantee_expiry', 'record': ('jakh.bank.guarantee', guarantee.id), 'due': guarantee.expiry_date,
                'amount': self._aed(company, guarantee.amount, guarantee.currency_id, today), 'days_left': days_left,
                'title': text('guarantee_title', kind=['kind', kind], name=guarantee.name, days=days_left),
                'why': text('guarantee_why', kind=['kind', kind], name=guarantee.name, bank=guarantee.bank_id.name or '',
                            date=guarantee.expiry_date.isoformat()),
                'sources': [('jakh.bank.guarantee', guarantee.id)] + (
                    [('jakh.project.contract', guarantee.contract_id.id)] if guarantee.contract_id else []),
                'actions': [{'label': 'guarantee_open', 'source': 0},
                            {'label': 'guarantee_ask', 'question': text('guarantee_question', name=guarantee.name)}],
            })
        return found

    @api.model
    def _watch_invoice_mismatch(self, company, today):
        Line = self.env['account.move.line'].sudo()
        lines = Line.search([('company_id', '=', company.id), ('move_id.move_type', '=', 'in_invoice'),
                             ('move_id.state', 'in', ('draft', 'posted')), ('purchase_line_id', '!=', False),
                             ('move_id.create_date', '>=', fields.Datetime.now() - timedelta(days=INVOICE_DAYS))])
        by_bill = {}
        for line in lines:
            order_line = line.purchase_line_id
            # qty_invoiced counts every bill line that is not cancelled, draft bills included.
            over_qty = min(line.quantity, max(0.0, order_line.qty_invoiced - order_line.qty_received))
            price_gap = 0.0
            if order_line.price_unit and abs(line.price_unit - order_line.price_unit) / order_line.price_unit > PRICE_TOLERANCE:
                price_gap = line.price_unit - order_line.price_unit
            if over_qty <= 1e-6 and not price_gap:
                continue
            money = over_qty * line.price_unit + max(price_gap, 0.0) * line.quantity
            entry = by_bill.setdefault(line.move_id, {'money': 0.0, 'orders': set(), 'reasons': []})
            entry['money'] += self._aed(company, money, line.currency_id, today)
            entry['orders'].add(order_line.order_id.id)
            if over_qty > 1e-6:
                entry['reasons'].append(text('bill_over', line=line.name or ['text', 'a_line'], quantity='%g' % over_qty))
            if price_gap:
                entry['reasons'].append(text('bill_price', line=line.name or ['text', 'a_line'],
                                             billed='%.2f' % line.price_unit, ordered='%.2f' % order_line.price_unit))
        found = []
        for bill, entry in by_bill.items():
            due = bill.invoice_date_due or (bill.invoice_date or today) + timedelta(days=30)
            reasons = entry['reasons'][:3]
            found.append({
                'watch': 'invoice_mismatch', 'record': ('account.move', bill.id), 'due': due,
                'amount': entry['money'], 'days_left': max(0, (due - today).days),
                'title': text('bill_title', bill=bill.ref or bill.name or str(bill.id), supplier=bill.partner_id.name or ''),
                'why': text('bill_why', reasons=['list', reasons]),
                'sources': [('account.move', bill.id)] + [('purchase.order', order) for order in sorted(entry['orders'])],
                'actions': [{'label': 'bill_open', 'source': 0}, {'label': 'order_open', 'source': 1}],
            })
        return found

    @api.model
    def _notice_events(self, contract, since):
        """(model, id, date, kind, text, amount) of events on the contract's project since ``since``."""
        events = []
        project = contract.project_id
        if not project:
            return events
        Correspondence = self.env['jakh.project.correspondence'].sudo()
        for row in Correspondence.search([('project_id', '=', project.id), ('direction', '=', 'incoming'),
                                          ('kind', 'in', ('letter', 'reply')),
                                          ('sent_received_at', '>=', fields.Datetime.to_datetime(since))]):
            events.append(('jakh.project.correspondence', row.id, row.sent_received_at.date(), 'incoming_letter',
                           row.subject or row.name or '', 0.0))
        Variation = self.env['jakh.project.variation'].sudo()
        for row in Variation.search([('project_id', '=', project.id), ('date', '>=', since)]):
            amount = abs(row.amount or 0.0)
            kinds = ['variation'] + (['delay'] if row.time_requested_days > 0 else [])
            for kind in kinds:
                events.append(('jakh.project.variation', row.id, row.date, kind, row.description or row.name or '', amount))
        Rfi = self.env['jakh.rfi'].sudo()
        impact = [('cost_impact', '=', True)] if 'cost_impact' in Rfi._fields else []
        if 'time_impact' in Rfi._fields:
            impact = ['|', ('cost_impact', '=', True), ('time_impact', '=', True)] if impact else [('time_impact', '=', True)]
        if impact and 'answer' in Rfi._fields:
            for row in Rfi.search([('project_id', '=', project.id), ('answer', '!=', False),
                                   ('write_date', '>=', fields.Datetime.to_datetime(since))] + impact):
                events.append(('jakh.rfi', row.id, row.write_date.date(), 'rfi_answer', row.name or '', 0.0))
        return events

    @api.model
    def _watch_notice_time_bar(self, company, today):
        Clause = self.env['jakh.assistant.notice.clause'].sudo()
        clauses = Clause.search([('company_id', '=', company.id), ('confirmed_by', '!=', False),
                                 ('trigger_event', '!=', False)])
        materiality = float(company.jakh_ai_materiality or 50000.0)
        since = today - timedelta(days=NOTICE_LOOKBACK_DAYS)
        found = []
        for contract in clauses.contract_id:
            events = self._notice_events(contract, since)
            for clause in clauses.filtered(lambda row: row.contract_id == contract):
                for model, record_id, event_date, kind, event_text, amount in events:
                    if kind != clause.trigger_event:
                        continue
                    due = event_date + timedelta(days=clause.days_limit)
                    if due < today:
                        continue
                    days_left = (due - today).days
                    found.append({
                        'watch': 'notice_time_bar', 'record': (model, record_id), 'due': due,
                        'amount': amount or materiality, 'days_left': days_left,
                        'title': text('notice_title', clause=clause.clause, days=days_left),
                        'why': text('notice_why_party' if clause.notify_party else 'notice_why',
                                    event=event_text[:120] or ['text', 'an_event'],
                                    date=event_date.isoformat(), clause=clause.clause, contract=contract.name,
                                    limit=clause.days_limit, due=due.isoformat(), party=clause.notify_party or ''),
                        'sources': [(model, record_id), ('jakh.project.contract', contract.id),
                                    ('jakh.assistant.notice.clause', clause.id)],
                        'actions': [{'label': 'notice_open', 'source': 0},
                                    {'label': 'notice_ask', 'question': text('notice_question', clause=clause.clause,
                                                                             contract=contract.name)}],
                    })
        return found

    @api.model
    def _candidates(self, company, today):
        found = []
        for name in CANDIDATE_WATCHES:
            try:
                with self.env.cr.savepoint():
                    found += getattr(self, '_watch_' + name)(company, today)
            except Exception:              # noqa: BLE001 - one broken watch must not stop the others
                _logger.exception('Brief watch %s failed for company %s', name, company.id)
        return found

    # ------------------------------------------------------------ text in the reader's language

    @api.model
    def _value(self, value):
        if isinstance(value, list) and len(value) == 2 and value[0] == 'kind':
            return self.env._(GUARANTEE_KINDS.get(value[1], GUARANTEE_KINDS['other']))
        if isinstance(value, list) and len(value) == 2 and value[0] == 'text':
            return self.env._(TEXTS[value[1]])
        if isinstance(value, list) and len(value) == 2 and value[0] == 'list':
            return '; '.join(self._render(item) for item in value[1])
        if isinstance(value, list) and len(value) == 2 and isinstance(value[0], str) and value[0] in TEXTS:
            return self._render(value)
        return value

    @api.model
    def _render(self, stored):
        """A stored [template key, values] in the current language; plain text as it is."""
        if not isinstance(stored, list) or len(stored) != 2 or stored[0] not in TEXTS:
            return stored if isinstance(stored, str) else ''
        values = {name: self._value(value) for name, value in (stored[1] or {}).items()}
        try:
            return self.env._(TEXTS[stored[0]]) % values
        except (KeyError, TypeError, ValueError):
            return ''

    # ------------------------------------------------------------ building each user's brief

    @api.model
    def _can_open(self, user, sources):
        for model, record_id in sources:
            if model not in self.env:
                return False
            record = self.env[model].with_user(user).with_company(user.company_id).browse(record_id).exists()
            if not record:
                return False
            try:
                record.check_access('read')
            except AccessError:
                return False
        return True

    @api.model
    def _weights(self, user, company):
        Item = self.env['jakh.assistant.brief.item'].sudo()
        weights = {}
        for watch in WATCH_ROLES:
            not_useful = Item.search_count([('user_id', '=', user.id), ('company_id', '=', company.id),
                                            ('watch_key', '=', watch), ('status', '=', 'not_useful')])
            acted = Item.search_count([('user_id', '=', user.id), ('company_id', '=', company.id),
                                       ('watch_key', '=', watch), ('status', '=', 'acted')])
            weights[watch] = weight(not_useful, acted)
        return weights

    @api.model
    def _build_company(self, company, today=None):
        today = today or fields.Date.context_today(self)
        candidates = self._candidates(company, today)
        Item = self.env['jakh.assistant.brief.item'].sudo()
        users = self.env['res.users'].sudo().search([('share', '=', False), ('active', '=', True),
                                                     ('company_ids', 'in', company.id)])
        live_keys = set()
        made = 0
        for user in users:
            roles = {watch for watch, groups in WATCH_ROLES.items() if any(user.has_group(group) for group in groups)}
            own = any(candidate.get('owner') == user.id for candidate in candidates)
            if not roles and not own:
                continue
            weights = self._weights(user, company)
            for candidate in candidates:
                allowed = candidate['owner'] == user.id if candidate.get('owner') else candidate['watch'] in roles
                if not allowed or not self._can_open(user, candidate['sources']):
                    continue
                key = '%s:%s,%s:%s' % (candidate['watch'], candidate['record'][0], candidate['record'][1],
                                       candidate['due'].isoformat())
                live_keys.add((user.id, key))
                amount = round(candidate['amount'], 2)
                existing = Item.search([('user_id', '=', user.id), ('company_id', '=', company.id),
                                        ('dedupe_key', '=', key)], order='id desc', limit=1)
                value = score(amount, candidate['days_left'], weights.get(candidate['watch'], 1.0))
                if existing and abs(existing.amount_aed - amount) < 0.01:
                    if existing.status in ('new', 'seen'):
                        existing.write({'score': value})
                    continue           # shown again only if its amount or deadline changes
                if existing and existing.status in ('new', 'seen'):
                    existing.write({'status': 'resolved'})
                Item.create({
                    'company_id': company.id, 'user_id': user.id, 'watch_key': candidate['watch'], 'dedupe_key': key,
                    'score': value, 'amount_aed': amount, 'due_date': candidate['due'],
                    'title': self.with_context(lang='en_US')._render(candidate['title']),
                    'why': self.with_context(lang='en_US')._render(candidate['why']), 'brief_date': today,
                    'text_json': {'title': candidate['title'], 'why': candidate['why']},
                    'record_ids': [{'model': model, 'id': record_id} for model, record_id in candidate['sources']],
                    'actions_json': candidate['actions'],
                })
                made += 1
        # An item whose finding is gone (a guarantee extended, a bill corrected) leaves the brief.
        stale = Item.search([('company_id', '=', company.id), ('status', 'in', ('new', 'seen'))])
        stale.filtered(lambda item: (item.user_id.id, item.dedupe_key) not in live_keys).write({'status': 'resolved'})
        return made

    @api.model
    def _cron_build(self):
        """06:00 Gulf time: every company's watches, then each user's brief."""
        for company in self.env['res.company'].sudo().search([]):
            try:
                with self.env.cr.savepoint():
                    self.with_company(company)._build_company(company)
            except Exception:              # noqa: BLE001 - one company must not stop the others
                _logger.exception('Morning brief failed for company %s', company.id)

    # ------------------------------------------------------------ the home screen

    @api.model
    def _mine(self):
        return self.env['jakh.assistant.brief.item'].sudo().search(
            [('user_id', '=', self.env.uid), ('company_id', '=', self.env.company.id), ('status', 'in', ('new', 'seen'))],
            order='score desc, id', limit=PER_USER)

    @api.model
    def my_brief(self):
        items = self._mine()
        show_amounts = self.env.user.has_group('jakh_core.group_financial')
        out = []
        for item in items:
            sources = item.record_ids or []
            if not self._can_open(self.env.user, [(row['model'], row['id']) for row in sources]):
                continue           # rights changed since the brief was built
            stored = item.text_json or {}
            label = WATCH_LABELS.get(item.watch_key)
            out.append({'id': item.id, 'watch': item.watch_key, 'label': self.env._(label) if label else '',
                        'title': self._render(stored.get('title')) or item.title or '',
                        'why': self._render(stored.get('why')) or item.why or '',
                        'amount': item.amount_aed if show_amounts else None,
                        'due_date': item.due_date and item.due_date.isoformat() or '',
                        'actions': [{'index': index, 'label': self._render([action.get('label'), {}]),
                                     'kind': 'ask' if action.get('question') else 'open'}
                                    for index, action in enumerate((item.actions_json or [])[:2])],
                        'sources': len(sources)})
        new = items.filtered(lambda item: item.status == 'new')
        new.write({'status': 'seen'})
        return {'items': out}

    @api.model
    def _own_item(self, item_id):
        item = self.env['jakh.assistant.brief.item'].sudo().browse(item_id).exists()
        if not item or item.user_id != self.env.user:
            raise AccessError(self.env._('You can\'t change that brief item.'))
        return item

    @api.model
    def act(self, item_id, index):
        """An item's action, checked again against the person's rights when clicked."""
        item = self._own_item(item_id)
        actions = item.actions_json or []
        if not isinstance(index, int) or not 0 <= index < len(actions):
            raise UserError(self.env._('That action is not available.'))
        action = actions[index]
        item.write({'status': 'acted', 'feedback': 'acted'})
        if action.get('question'):
            return {'question': self._render(action['question'])}
        sources = item.record_ids or []
        position = action.get('source', 0)
        if not 0 <= position < len(sources):
            raise UserError(self.env._('That action is not available.'))
        model, record_id = sources[position]['model'], sources[position]['id']
        if not self._can_open(self.env.user, [(model, record_id)]):
            raise UserError(self.env._('You can\'t open this record, or it no longer exists.'))
        return {'action': {'type': 'ir.actions.act_window', 'res_model': model, 'res_id': record_id,
                           'views': [[False, 'form']], 'target': 'current'}}

    @api.model
    def dismiss(self, item_id, not_useful=False):
        item = self._own_item(item_id)
        before = item.status
        item.write({'status': 'not_useful' if not_useful else 'dismissed',
                    'feedback': 'not_useful' if not_useful else 'dismissed'})
        return {'undo': before}

    @api.model
    def undo(self, item_id, status):
        item = self._own_item(item_id)
        if item.status not in ('dismissed', 'not_useful') or status not in ('new', 'seen'):
            raise UserError(self.env._('This can no longer be undone.'))
        item.write({'status': status, 'feedback': False})
        return True
