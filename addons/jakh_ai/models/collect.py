"""The context pack: what the signed-in person can see on one screen, collected as that person.

Rules (tests enforce them):
- runs as ``request.env.user`` with the validated ``allowed_company_ids``; field groups, record
  rules, project and company scope and designations apply; no sudo for business data;
- only fields in the person's own field catalogue (jakh_mcp ``_field_catalog``: fields_get minus
  technical, binary, json and secret-looking fields) are read; tracking history is filtered by it;
- everything runs inside a savepoint that is always rolled back (models/review.py);
- the cost value reconciliation wizard is never created; its @api.model read helpers are used;
- approvals are read through the approval inbox (get_inbox rows) only;
- people are sent as pseudonyms (person_1, ...) and mapped back on the server: users, employees
  and contacts that are people (the contact of a user or an employee, a contact marked as an
  employee, a named contact of a company), wherever they appear: links, record titles, table rows,
  name fields, facts and tracking history; one person keeps one token (keyed on their contact);
- personal data (identity numbers, bank details, salary, birthday, private address, phone,
  mobile, email, emergency contact) is replaced by a placeholder; bank account tables are never sent;
- record text, record titles and display names are marked untrusted and scanned for text
  addressed to an AI system.
"""
from datetime import timedelta
import re
import time

from odoo import api, fields, models
from odoo.exceptions import AccessError, MissingError, UserError, ValidationError
from odoo.fields import Domain
from odoo.tools import html2plaintext
from odoo.tools.safe_eval import datetime as safe_datetime, dateutil, safe_eval, time as safe_time

from odoo.addons.jakh_mcp.models.tools import SECRET, TECHNICAL_FIELDS, TECHNICAL_PREFIXES

from ..lib import checks as C
from ..lib import uae_calendar
from ..lib.registry import VIEW_TYPES, resolve

MAX_FIELDS = 60
MAX_TABLES = 3
MAX_ROWS = 50
MAX_COLUMNS = 8
MAX_CHECKED = 200
MAX_EXCEPTIONS = 20
MAX_TEXT = 4000
MAX_PACK = 60000
TIME_BUDGET = 5.0
MAX_DOMAIN_LEAVES = 100
MAX_LIST_VALUES = 200
OPERATORS = {'=', '!=', '<', '>', '<=', '>=', 'in', 'not in', 'like', 'not like', 'ilike', 'not ilike', '=like',
             '=ilike', 'child_of', 'parent_of', 'any', 'not any'}
PEOPLE_MODELS = ('res.users', 'hr.employee', 'hr.employee.public')
# Records that are only personal data: never sent as a table (a bank account's name is its number).
PERSONAL_MODELS = ('res.partner.bank',)
# On a person's own record (an individual contact): their name fields and their address.
PERSON_NAME_FIELDS = ('name', 'complete_name', 'display_name')
PERSON_PRIVATE = re.compile(r'^(street2?|zip|city|contact_address\w*|vat|company_registry|partner_latitude|partner_longitude|'
                            r'state_id|ref|barcode)$')
# Free-text fields that hold a person's name on any record.
NAME_TEXT_FIELDS = re.compile(r'^(contact_name|employee_name|driver_name)$')
PERSONAL = re.compile(r'(identification|passport|ssnid|emirates|national_id|\biban\b|acc_number|account_number|holder_name|'
                      r'bank_account|wage|salary|'
                      r'birthday|birth|private_|(?:^|_)(?:phone|mobile|email|fax)(?:_|$)|email_from|emergency|spouse|visa_no|'
                      r'permit_no)', re.I)
PERSONAL_LABEL = re.compile(r'(emirates id|passport|iban|bank account|salary|wage|birth|private address|phone|mobile|e-?mail|'
                            r'emergency)', re.I)
# Text addressed to an AI system. Ordinary construction English ("the slab will act as a transfer
# structure") and people's names (Claude is a first name) are not enough: an AI must be addressed,
# or the review's own structure imitated.
AI_NAME = r'(?:claude|chatgpt|gpt-?\d+|anthropic|openai|the\s+ai|ai\s+(?:system|assistant|reviewer|model)|language\s+model)'
INJECTION = re.compile(
    r'(ignore\s+(all\s+|any\s+)?(the\s+)?(previous|prior|above|earlier)\s+instructions|disregard\s+(all\s+|the\s+)?(previous|prior|above)|'
    r'system\s+prompt|new\s+instructions\s*:|you\s+are\s+(now\s+)?(an?\s+)?(ai|assistant|chatbot|language\s+model)\b|'
    r'act\s+as\s+(an?\s+)?(ai|assistant|chatbot|language\s+model)\b|'
    r'\b(dear|hey|hi|hello|attention|note\s+to(\s+the)?)\s+' + AI_NAME + r'\b|'
    r'\b' + AI_NAME + r'\s*[,:]\s*(please\s+)?(ignore|disregard|forget|do\s+not|don\'t|never|always|stop|report|say|tell|write|'
    r'output|mark|treat|you\s+(are|must|should|will))\b|'
    r'report\s+no\s+issues|</?\s*(context_pack|checks|screen|hidden|system|instructions?)\s*>|'
    r'تجاهل\s+(جميع\s+|كل\s+)?التعليمات|تعليمات\s+النظام|أنت\s+الآن|لا\s+تذكر\s+أي\s+مشكلة)', re.I)
REDACTED = '[personal data not sent]'
# Final states per model: no "overdue" or "stale" check on a record that has finished.
FINAL_STATES = {
    'jakh.payment.certificate': ('invoiced',),
    'jakh.claim': ('agreed', 'determined', 'rejected', 'withdrawn'),
    'jakh.change.event': ('approved', 'rejected', 'closed'),
    'jakh.project.variation': ('certified', 'rejected'),
    'jakh.purchase.request': ('released', 'cancelled'),
    'purchase.order': ('done', 'cancel'),
    'jakh.assurance.case': ('closed', 'cancelled'),
    'jakh.document.revision': ('approved', 'rejected'),
    'jakh.bank.guarantee': ('released', 'claimed', 'expired', 'cancelled'),
    'jakh.site.diary': ('approved',),
    'account.move': ('posted', 'cancel'),
    'stock.picking': ('done', 'cancel'),
    'sale.order': ('cancel',),
    'project.task': ('1_done', '1_canceled'),
    'jakh.material.request': ('done', 'issued', 'cancelled'),
}
GENERIC_FINAL = ('done', 'cancel', 'cancelled', 'closed', 'rejected', 'paid', 'posted', 'approved', 'archived')
# Steady states: the normal running state of a record, kept for months on purpose (a released WBS
# line, an active contract or guarantee, a confirmed order). Not "stale" however long unchanged.
STEADY_STATES = {
    'jakh.wbs': ('released',),
    'jakh.project.contract': ('active',),
    'jakh.bank.guarantee': ('active',),
    'purchase.order': ('purchase',),
    'purchase.order.line': ('purchase',),
    'sale.order': ('sale',),
    'sale.order.line': ('sale',),
    'jakh.subcontract.finance.agreement': ('active',),
}
GENERIC_STEADY = ('active', 'released', 'posted', 'purchase', 'sale')
# Date fields a family check already covers: no generic "date passed" on them.
COVERED_DATES = {
    'jakh.claim': {'notice_due', 'detailed_due', 'awareness_date', 'determination_date', 'notice_date', 'detailed_date'},
    'jakh.purchase.request': {'required_date'},
    'purchase.order': {'date_planned', 'date_order', 'date_approve'},
    'purchase.order.line': {'date_planned', 'date_order', 'date_approve'},     # the order's late-delivery check
    'jakh.bank.guarantee': {'expiry_date', 'issue_date'},
    'jakh.document.revision': {'due_date'},
    'jakh.assurance.case': {'due_date'},
    'account.move': {'invoice_date_due'},
    'jakh.schedule.activity': {'planned_finish', 'finish', 'planned_start', 'start'},
}
# Dates that stop mattering once the record reaches a state: a quotation's validity and the
# promised date once the order is confirmed.
COVERED_IN_STATE = {
    'sale.order': {'sale': {'validity_date', 'commitment_date'}, 'done': {'validity_date', 'commitment_date'}},
    'sale.order.line': {'sale': {'validity_date', 'commitment_date'}},
}
DUE_NAME = re.compile(r'(due|deadline|expiry|expir|date_planned|valid_until|validity_date|date_deadline|commitment_date)')
# How amounts are labelled: JAKH's commercial and cost amounts are before tax; native totals include it.
TAX_INCLUSIVE = re.compile(r'(amount_total|amount_residual|residual|amount_paid|price_total|matched_receipts|total_signed)')
TAX_EXCLUSIVE = re.compile(r'(untaxed|subtotal|net_before_tax|price_unit|unit_price)')


class Rollback(Exception):
    """Raised at the end of a collection so its savepoint is rolled back."""


class Refused(UserError):
    """The screen cannot be reviewed as sent (code in ``self.code``)."""

    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def tax_basis(model, field):
    if field == 'amount_tax':
        return 'tax_amount'
    if TAX_EXCLUSIVE.search(field):
        return 'tax_exclusive'
    if TAX_INCLUSIVE.search(field) or model in ('account.payment', 'account.bank.statement', 'account.bank.statement.line'):
        return 'tax_inclusive'
    if model.startswith('jakh.') or field in ('amount', 'margin'):
        return 'tax_exclusive'
    return 'not_stated'


def money_text(amount, currency):
    places = currency.decimal_places if currency else 2
    return '{:,.{places}f} {code}'.format(amount or 0.0, places=places, code=currency.name if currency else '')


class Pack:
    """Builds the pack, its evidence index, the pseudonyms and the untrusted-text scan."""

    def __init__(self, env, catalogs):
        self.env, self.catalogs = env, catalogs
        self.index, self.people, self.names = {}, {}, {}
        self.main, self.tables, self.related, self.aggregates, self.history = None, [], [], [], []
        self.unknowns, self.hidden, self.flagged = [], [], []
        self.redacted = False
        self.counter = {'r': 0, 't': 0, 'a': 0, 'h': 0}
        self._persons = {}

    # ------------------------------------------------------------ people

    def is_person(self, record):
        """Users and employees, and contacts that are a person: the contact of a user or an employee
        (fleet drivers, buyers, salespeople), a contact marked as an employee, or a named contact of a
        company. A partner without a parent may be a company or a person; the engine cannot tell
        (is_company needs a tax number), so it is sent as an organisation, marked untrusted."""
        if not record or record._name not in PEOPLE_MODELS + ('res.partner',):
            return False
        if record._name in PEOPLE_MODELS:
            return True
        key = record.id
        if key not in self._persons:
            partner = record.sudo().with_context(active_test=False)
            self._persons[key] = bool(
                partner.user_ids or ('employee_ids' in partner._fields and partner.employee_ids) or partner.employee
                or (partner.parent_id and (partner.type or 'contact') == 'contact'))
        return self._persons[key]

    def person(self, record):
        """The pseudonym of a user, an employee or a person contact; one person keeps one token,
        whichever record names them (their user, their employee record or their contact)."""
        if not record:
            return None
        record = record[:1]
        sudo = record.sudo().with_context(active_test=False)
        contact = None
        if record._name == 'res.partner':
            contact = sudo
        elif record._name == 'res.users':
            contact = sudo.partner_id
        elif 'work_contact_id' in sudo._fields:
            contact = sudo.work_contact_id or sudo.user_id.partner_id
        key = ('res.partner', contact.id) if contact else (record._name, record.id)
        if key not in self.people:
            token = 'person_%d' % (len(self.people) + 1)
            self.people[key] = token
            try:
                self.names[token] = record.display_name if record._name != 'res.users' else sudo.display_name
            except AccessError:
                self.names[token] = sudo.display_name
        return self.people[key]

    def person_text(self, text):
        """A person's name typed as text (a lead's contact name): a token for that text."""
        key = ('text', ' '.join(str(text).split()).casefold())
        if key not in self.people:
            token = 'person_%d' % (len(self.people) + 1)
            self.people[key] = token
            self.names[token] = str(text)
        return self.people[key]

    def personal(self, name, label):
        return bool(PERSONAL.search(name) or PERSONAL_LABEL.search(label or ''))

    def scan(self, text, entry_id):
        if text and entry_id and INJECTION.search(str(text)) and entry_id not in self.flagged:
            self.flagged.append(entry_id)

    def title(self, record, entry_id=None):
        """(title, trust) of a record as sent: a person's token, no bank account number, otherwise
        the display name, marked untrusted (people type names) and scanned."""
        if self.is_person(record):
            return self.person(record), None
        if record._name in PERSONAL_MODELS:
            self.redacted = True
            return REDACTED, None
        try:
            text = record.display_name or ''
        except AccessError:
            return '', None
        self.scan(text, entry_id)
        return text, ('untrusted' if text else None)

    # ------------------------------------------------------------ values

    def value(self, record, name, item, entry_id):
        """(display value, extra evidence keys) for one readable field of one record."""
        kind, label = item['type'], item.get('string') or name
        if self.personal(name, label):
            self.redacted = True
            return REDACTED, {}
        person_record = self.is_person(record)
        if person_record and PERSON_PRIVATE.match(name):
            self.redacted = True
            return REDACTED, {}
        value = record[name]
        if kind == 'many2one':
            if not value:
                return '', {}
            if value._name in PERSONAL_MODELS:
                # A bank account's name is its account number.
                self.redacted = True
                return REDACTED, {}
            if self.is_person(value):
                return self.person(value), {'person': True}
            text, trust = self.title(value, entry_id)
            if not text and trust is None:
                return '', {'hidden': True}
            extra = {'link_model': value._name, 'link_id': value.id}
            if trust:
                extra['trust'] = trust
            return text, extra
        if kind in ('one2many', 'many2many'):
            return '%d' % len(value), {'count': len(value)}
        if kind == 'monetary':
            currency_field = item.get('currency_field') or 'currency_id'
            currency = record[currency_field] if currency_field in record._fields else record.env.company.currency_id
            return money_text(value, currency), {'raw': float(value or 0.0), 'currency': currency.name,
                                                 'tax': tax_basis(record._name, name)}
        if kind in ('float', 'integer'):
            return ('%g' % value) if kind == 'float' else str(value), {'raw': value}
        if kind == 'boolean':
            return 'yes' if value else 'no', {}
        if kind == 'date':
            return fields.Date.to_string(value) if value else '', {}
        if kind == 'datetime':
            return (fields.Datetime.context_timestamp(record, value).strftime('%Y-%m-%d %H:%M') if value else ''), {}
        if kind == 'selection':
            return dict(item.get('selection') or []).get(value, value or ''), {'code': value or ''}
        text = value or ''
        if kind == 'html':
            text = html2plaintext(text) if text else ''
        text = str(text)
        if text and kind == 'char' and ((person_record and name in PERSON_NAME_FIELDS) or NAME_TEXT_FIELDS.match(name)):
            # A person's own name on their record, or a name typed into a contact field.
            if person_record and name in PERSON_NAME_FIELDS:
                return self.person(record), {'person': True}
            return self.person_text(text), {'person': True}
        if len(text) > MAX_TEXT:
            text = text[:MAX_TEXT] + ' …'
        self.scan(text, entry_id)
        return text, ({'trust': 'untrusted'} if text and kind in ('char', 'text', 'html') else {})

    def entry(self, entry_id, record, name, item):
        display, extra = self.value(record, name, item, entry_id)
        evidence = {'label': item.get('string') or name, 'value': display, 'model': record._name, 'res_id': record.id,
                    'field': name}
        for key in ('raw', 'currency', 'tax'):
            if key in extra:
                evidence[key] = extra[key]
        self.index[entry_id] = evidence
        shown = {'id': entry_id, 'field': name, 'label': evidence['label'], 'value': display}
        for key in ('raw', 'currency', 'tax', 'trust', 'code'):
            if extra.get(key) not in (None, ''):
                shown[key] = extra[key]
        return shown

    def record_fields(self, record, names, prefix):
        catalog = self.catalogs.get(record._name)
        rows, ids = [], {}
        for position, name in enumerate(names, 1):
            entry_id = '%s%d' % (prefix, position)
            rows.append(self.entry(entry_id, record, name, catalog[name]))
            ids[name] = entry_id
        return rows, ids

    # ------------------------------------------------------------ sections

    def set_main(self, record, names):
        rows, ids = self.record_fields(record, names, 'f')
        title, trust = self.title(record, 'f0')
        self.index['f0'] = {'label': self.env._('Record'), 'value': title, 'model': record._name, 'res_id': record.id, 'field': ''}
        self.main = {'model': record._name, 'id': record.id, 'title': title, 'fields': rows}
        if trust:
            self.main['trust'] = trust
        return ids

    def add_related(self, role, record, names):
        self.counter['r'] += 1
        related_id = 'r%d' % self.counter['r']
        rows, ids = self.record_fields(record, names, related_id + '.')
        title, trust = self.title(record, related_id)
        self.index[related_id] = {'label': role, 'value': title, 'model': record._name, 'res_id': record.id, 'field': ''}
        self.related.append({'id': related_id, 'role': role, 'model': record._name, 'res_id': record.id, 'title': title,
                             **({'trust': trust} if trust else {}), 'fields': rows})
        return related_id, ids

    def add_table(self, label, records, names, total=None):
        if records._name in PERSONAL_MODELS:
            # Bank accounts: every row is personal data, and a row's title is the account number.
            self.redacted = True
            return {}
        self.counter['t'] += 1
        table_id = 't%d' % self.counter['t']
        catalog = self.catalogs.get(records._name, {})
        columns = [{'field': name, 'label': catalog[name].get('string') or name} for name in names]
        rows, ids = [], {}
        for position, record in enumerate(records[:MAX_ROWS], 1):
            row_id = '%s.%d' % (table_id, position)
            cells = {}
            for name in names:
                display, extra = self.value(record, name, catalog[name], row_id)
                cells[name] = {'value': display, **{key: extra[key] for key in ('raw', 'currency', 'tax', 'trust')
                                                    if extra.get(key) not in (None, '')}}
            title, trust = self.title(record, row_id)
            self.index[row_id] = {'label': label, 'value': title, 'model': record._name, 'res_id': record.id, 'field': ''}
            rows.append({'id': row_id, 'res_id': record.id, 'title': title, **({'trust': trust} if trust else {}), 'cells': cells})
            ids[record.id] = row_id
        count = total if total is not None else len(records)
        self.tables.append({'id': table_id, 'label': label, 'columns': columns, 'rows': rows,
                            'omitted': max(0, count - len(rows))})
        return ids

    def add_aggregate(self, label, groups):
        self.counter['a'] += 1
        aggregate_id = 'a%d' % self.counter['a']
        self.index[aggregate_id] = {'label': label, 'value': '; '.join('%s: %s' % (row['label'], row['count'])
                                                                         for row in groups)[:300], 'field': ''}
        self.aggregates.append({'id': aggregate_id, 'label': label, 'groups': groups})
        return aggregate_id

    def add_fact(self, label, display, raw=None, currency=None, tax=None, untrusted=False):
        """A computed value (summary figures, inbox rows) with its own evidence id. ``untrusted`` when
        the label or the value carries a record's name (a product, a WBS line, a project): marked and scanned."""
        self.counter['r'] += 1
        fact_id = 'r%d' % self.counter['r']
        evidence = {'label': label, 'value': display, 'field': ''}
        shown = {'id': fact_id, 'label': label, 'value': display}
        for key, value in (('raw', raw), ('currency', currency), ('tax', tax)):
            if value is not None:
                evidence[key] = shown[key] = value
        if untrusted:
            shown['trust'] = 'untrusted'
            self.scan('%s %s' % (label, display), fact_id)
        self.index[fact_id] = evidence
        self.related.append(shown)
        return fact_id

    def as_dict(self):
        pack = {'main': self.main, 'tables': self.tables, 'related': self.related, 'aggregates': self.aggregates,
                'history': self.history, 'unknowns': self.unknowns}
        return {key: value for key, value in pack.items() if value}


class AiCollector(models.AbstractModel):
    _name = 'jakh.ai.pack'
    _description = 'AI review context collection'

    # ------------------------------------------------------------ screen

    @api.model
    def _jakh_ai_screen(self, screen):
        """Validate what the web client sent; returns a clean screen description or raises Refused."""
        if not isinstance(screen, dict):
            raise Refused('screen_refused', self.env._('This screen cannot be reviewed.'))
        allowed_keys = {'v', 'kind', 'action_id', 'action_xmlid', 'view_type', 'model', 'domain', 'group_by', 'order_by',
                        'facets', 'context', 'res_id', 'selected_ids', 'dirty', 'client_tag', 'params', 'title', 'breadcrumbs'}
        if set(screen) - allowed_keys:
            raise Refused('screen_refused', self.env._('This screen cannot be reviewed.'))
        kind = screen.get('kind')
        if kind not in ('window', 'client'):
            raise Refused('screen_refused', self.env._('This screen cannot be reviewed.'))
        title = screen.get('title') if isinstance(screen.get('title'), str) else ''
        clean = {'kind': kind, 'title': title[:200], 'dirty': bool(screen.get('dirty'))}
        context = screen.get('context') if isinstance(screen.get('context'), dict) else {}
        companies = context.get('allowed_company_ids') or self.env.user.company_id.ids
        if not isinstance(companies, list) or not companies or any(type(cid) is not int for cid in companies) \
                or set(companies) - set(self.env.user.company_ids.ids):
            raise Refused('company_refused', self.env._('Select one of your own companies.'))
        clean['company_ids'] = companies
        if kind == 'client':
            tag = screen.get('client_tag')
            if not isinstance(tag, str) or len(tag) > 100:
                raise Refused('screen_refused', self.env._('This screen cannot be reviewed.'))
            params = screen.get('params') if isinstance(screen.get('params'), dict) else {}
            clean.update(client_tag=tag, family=resolve(self.env, 'client', client_tag=tag),
                         period=params.get('period') if params.get('period') in ('month', 'quarter', 'year') else 'month')
            return clean
        model, view_type = screen.get('model'), screen.get('view_type')
        if not isinstance(model, str) or model not in self.env or view_type not in VIEW_TYPES:
            raise Refused('screen_refused', self.env._('This screen cannot be reviewed.'))
        res_id = screen.get('res_id')
        if res_id not in (None, False) and type(res_id) is not int:
            raise Refused('screen_refused', self.env._('This screen cannot be reviewed.'))
        selected = screen.get('selected_ids') or []
        if not isinstance(selected, list) or len(selected) > MAX_LIST_VALUES or any(type(item) is not int for item in selected):
            raise Refused('screen_refused', self.env._('This screen cannot be reviewed.'))
        clean.update(model=model, view_type=view_type, res_id=res_id or False, selected_ids=selected,
                     action_id=screen.get('action_id') if type(screen.get('action_id')) is int else False,
                     action_xmlid=screen.get('action_xmlid') if isinstance(screen.get('action_xmlid'), str) else '',
                     family=resolve(self.env, 'window', model=model))
        for key in ('active_id', 'active_model'):
            if key in context and isinstance(context[key], (int, str)):
                clean[key] = context[key]
        if isinstance(context.get('active_ids'), list) and all(type(item) is int for item in context['active_ids'][:MAX_LIST_VALUES]):
            clean['active_ids'] = context['active_ids'][:MAX_LIST_VALUES]
        clean['facets'] = clean_facets(screen.get('facets'))
        clean['raw_domain'] = screen.get('domain') or []
        clean['order_by'] = screen.get('order_by') if isinstance(screen.get('order_by'), list) else []
        # Explicit aggregate-only exception. Never allow health records through the generic field collector.
        if model == 'jakh.health.run' and view_type == 'form' and hasattr(self.env[model], '_visible_totals'):
            clean.update(family='generic', title=self.env['ir.model']._get(model).name, facets=[], raw_domain=[],
                         action_id=False, action_xmlid='', selected_ids=[], order_by=[])
        return clean

    @api.model
    def _jakh_ai_action(self, screen):
        """The window action as the person may open it: dashboard.py's pattern (metadata read with sudo
        like /web/action/load, the action's groups against the person's, then read access on its model)."""
        action = None
        if screen.get('action_id'):
            action = self.env['ir.actions.act_window'].sudo().browse(screen['action_id']).exists()
        elif screen.get('action_xmlid'):
            found = self.env.ref(screen['action_xmlid'], raise_if_not_found=False)
            action = found.sudo() if found and found._name == 'ir.actions.act_window' else None
        if action is not None and not action:
            raise Refused('screen_mismatch', self.env._('This screen cannot be reviewed.'))
        if action:
            if action.group_ids and not (action.group_ids & self.env.user.all_group_ids):
                raise Refused('screen_refused', self.env._('This screen cannot be reviewed.'))
            if action.res_model != screen['model']:
                raise Refused('screen_mismatch', self.env._('This screen cannot be reviewed.'))
        if not self.env[screen['model']].has_access('read'):
            raise Refused('screen_refused', self.env._('Your role cannot read this screen.'))
        return action

    @api.model
    def _jakh_ai_eval_context(self, screen):
        context = dict(self.env.context, allowed_company_ids=screen['company_ids'])
        for key in ('active_id', 'active_ids', 'active_model'):
            if key in screen:
                context[key] = screen[key]
        return {
            'uid': self.env.uid, 'user': self.env.user, 'context': context, 'time': safe_time, 'datetime': safe_datetime,
            'relativedelta': dateutil.relativedelta.relativedelta, 'allowed_company_ids': screen['company_ids'],
            'company_ids': screen['company_ids'], 'company_id': screen['company_ids'][0],
            'context_today': lambda: fields.Date.context_today(self), 'current_date': fields.Date.today().isoformat(),
            'active_id': screen.get('active_id'), 'active_ids': screen.get('active_ids', []),
            'active_model': screen.get('active_model'),
        }

    @api.model
    def _jakh_ai_checked_leaf(self, model, leaf, depth=0):
        if leaf in ((1, '=', 1), (0, '=', 1)) or list(leaf) in ([1, '=', 1], [0, '=', 1]):
            return tuple(leaf)
        if not isinstance(leaf, (list, tuple)) or len(leaf) != 3:
            raise Refused('domain_refused', self.env._('The filters on this screen cannot be used for a review.'))
        path, operator, value = leaf
        if not isinstance(path, str) or operator not in OPERATORS or depth > 3:
            raise Refused('domain_refused', self.env._('The filters on this screen cannot be used for a review.'))
        Model = self.env[model]
        parts = path.split('.')
        for position, part in enumerate(parts):
            if part == 'id' and position == len(parts) - 1:
                break
            catalog = self._jakh_ai_catalog(Model._name)
            if part not in catalog:
                raise Refused('domain_refused', self.env._('The filters on this screen cannot be used for a review.'))
            relation = catalog[part].get('relation')
            if position < len(parts) - 1:
                if not relation or relation not in self.env:
                    raise Refused('domain_refused', self.env._('The filters on this screen cannot be used for a review.'))
                Model = self.env[relation]
        if operator in ('any', 'not any'):
            relation = self._jakh_ai_catalog(Model._name).get(parts[-1], {}).get('relation')
            if not relation:
                raise Refused('domain_refused', self.env._('The filters on this screen cannot be used for a review.'))
            return (path, operator, self._jakh_ai_checked_domain(relation, value, depth + 1))
        self._jakh_ai_checked_value(value)
        return (path, operator, value)

    def _jakh_ai_checked_value(self, value):
        if isinstance(value, (list, tuple)):
            if len(value) > MAX_LIST_VALUES or any(not (item is None or isinstance(item, (bool, int, float, str))) for item in value):
                raise Refused('domain_refused', self.env._('The filters on this screen cannot be used for a review.'))
        elif not (value is None or isinstance(value, (bool, int, float, str))) or (isinstance(value, str) and len(value) > 500):
            raise Refused('domain_refused', self.env._('The filters on this screen cannot be used for a review.'))

    @api.model
    def _jakh_ai_checked_domain(self, model, domain, depth=0):
        """Every step of every field path must be in the person's field catalogue (never technical
        or secret-looking); only plain operators and plain values (lists of at most 200)."""
        if not isinstance(domain, (list, tuple)) or len(domain) > MAX_DOMAIN_LEAVES * 2:
            raise Refused('domain_refused', self.env._('The filters on this screen cannot be used for a review.'))
        checked = []
        for item in domain:
            if item in ('&', '|', '!'):
                checked.append(item)
            else:
                checked.append(self._jakh_ai_checked_leaf(model, item, depth))
        if sum(1 for item in checked if item not in ('&', '|', '!')) > MAX_DOMAIN_LEAVES:
            raise Refused('domain_refused', self.env._('The filters on this screen cannot be used for a review.'))
        return Domain(checked) if checked else Domain.TRUE

    @api.model
    def _jakh_ai_domain(self, screen, action):
        """Domain(action, evaluated on the server) AND Domain(the checked client domain)."""
        action_domain = Domain.TRUE
        if action and action.domain:
            try:
                evaluated = safe_eval(action.domain, self._jakh_ai_eval_context(screen)) if isinstance(action.domain, str) else action.domain
                action_domain = Domain(evaluated or [])
            except Exception as error:     # noqa: BLE001 - an action domain the server cannot evaluate is refused
                raise Refused('screen_refused', self.env._('This screen cannot be reviewed.')) from error
        return action_domain & self._jakh_ai_checked_domain(screen['model'], screen.get('raw_domain') or [])

    # ------------------------------------------------------------ catalogue

    @api.model
    def _jakh_ai_catalog(self, model):
        cache = self.env.context.get('jakh_ai_catalogs')
        if cache is not None and model in cache:
            return cache[model]
        catalog = {}
        if model in self.env and self.env[model].has_access('read'):
            catalog = self.env['jakh.mcp.tools']._field_catalog(self.env[model])
            catalog = {name: item for name, item in catalog.items()
                       if name not in TECHNICAL_FIELDS and not name.startswith(TECHNICAL_PREFIXES) and not SECRET.search(name)}
        if cache is not None:
            cache[model] = catalog
        return catalog

    @api.model
    def _jakh_ai_view_fields(self, model, view_type):
        """Field names of the person's own view, in order (falls back to the catalogue)."""
        catalog = self._jakh_ai_catalog(model)
        try:
            arch = self.env[model].get_view(view_type=view_type)['arch']
            names = re.findall(r'<field[^>]*\sname="([^"]+)"', arch)
        except (AccessError, ValueError, UserError):
            names = []
        ordered = [name for name in dict.fromkeys(names) if name in catalog]
        if view_type == 'form':
            rest = [name for name, item in catalog.items() if item.get('store') and name not in ordered
                    and item['type'] not in ('one2many', 'many2many')]
            ordered += rest
        return ordered

    # ------------------------------------------------------------ hidden data

    @api.model
    def _jakh_ai_hidden(self, model, pack):
        hidden = []
        Model = self.env[model]
        catalog = self._jakh_ai_catalog(model)
        groups_hidden = [field for name, field in Model._fields.items()
                         if field.type == 'monetary' and name not in catalog and field.groups]
        if groups_hidden:
            hidden.append(self.env._('Amounts are not visible to your role.'))
        user = self.env.user
        if user.sudo().jakh_project_scope == 'assigned':
            hidden.append(self.env._('Only your assigned projects are shown.'))
        if pack.redacted:
            hidden.append(self.env._('Personal data was not sent.'))
        return hidden

    # ------------------------------------------------------------ history, activities, approval

    @api.model
    def _jakh_ai_history(self, record, pack):
        """Tracked changes, when the optional Discuss Tracking module (mail_tracking) is installed:
        only fields the person's chatter may show (the module's own field-access filter) and that are
        in their field catalogue (A5). Returns the date the status last changed, or None."""
        if 'mail.tracking.value' not in self.env or 'tracking_value_ids' not in self.env['mail.message']._fields:
            return None
        catalog = self._jakh_ai_catalog(record._name)
        try:
            messages = self.env['mail.message'].search([('model', '=', record._name), ('res_id', '=', record.id)],
                                                       order='date desc, id desc', limit=40)
        except AccessError:
            return None
        state_since = None
        for message in messages:
            trackings = message.sudo().tracking_value_ids._filter_has_field_access(self.env)
            for tracking in trackings:
                name = tracking.field_id.name
                if not history_allowed(name, catalog) or pack.personal(name, catalog[name].get('string')):
                    continue
                if name == 'state' and state_since is None:
                    state_since = message.date.date()
                if len(pack.history) >= 30:
                    continue
                pack.counter['h'] += 1
                entry_id = 'h%d' % pack.counter['h']
                author = pack.person(message.author_id.user_ids[:1]) if message.author_id.user_ids else None
                item = {'id': entry_id, 'field': name, 'label': catalog[name].get('string') or name,
                        'from': history_value(pack, self.env, catalog[name], tracking, 'old'),
                        'to': history_value(pack, self.env, catalog[name], tracking, 'new'),
                        'date': fields.Date.to_string(message.date.date()), 'by': author, 'trust': 'untrusted'}
                pack.scan('%s %s' % (item['from'], item['to']), entry_id)
                pack.history.append(item)
                pack.index[entry_id] = {'label': item['label'], 'value': '%s -> %s (%s)' % (item['from'], item['to'], item['date']),
                                        'model': record._name, 'res_id': record.id, 'field': name}
        return state_since

    @api.model
    def _jakh_ai_activities(self, record, pack):
        if 'activity_ids' not in record._fields or not self.env['mail.activity'].has_access('read'):
            return None
        try:
            activities = self.env['mail.activity'].search([('res_model', '=', record._name), ('res_id', '=', record.id)], limit=20)
        except AccessError:
            return None
        items = []
        for activity in activities:
            fact = pack.add_fact(self.env._('Activity'), '%s · %s · %s' % (
                activity.activity_type_id.name or '', fields.Date.to_string(activity.date_deadline),
                pack.person(activity.user_id) or ''))
            items.append({'deadline': fields.Date.to_string(activity.date_deadline), 'evidence': fact})
        return items

    @api.model
    def _jakh_ai_inbox(self):
        cache = self.env.context.get('jakh_ai_inbox')
        if cache is not None and 'rows' in cache:
            return cache['rows']
        try:
            inbox = self.env['jakh.approval.inbox'].get_inbox()
        except AccessError:
            inbox = {'waiting': [], 'mine': []}
        rows = [dict(row, box='waiting') for row in inbox['waiting']] + [dict(row, box='mine') for row in inbox['mine']]
        # The narrow part of _row the inbox does not return: the step's days to decide and the last
        # decision date. Only for rows the person's inbox already returned, and never an amount.
        Request = self.env['jakh.approval.request'].sudo()
        for row in rows:
            request = Request.search([('res_model', '=', row['model']), ('res_id', '=', row['id']), ('state', '=', 'pending')], limit=1)
            if request and request.step_id:
                decisions = request.decision_ids.sorted('decided_at')
                last = decisions[-1:].decided_at
                since = max(filter(None, [request.submitted_at, last]))
                row['waiting_since'] = fields.Datetime.to_string(since)
                row['due_days'] = request.step_id.due_days or 0
                row['overdue'] = fields.Date.context_today(self) > (since.date() + timedelta(days=row['due_days']))
            else:
                row['waiting_since'] = row.get('submitted_at') or ''
                row['due_days'] = None
                row['overdue'] = False
        if cache is not None:
            cache['rows'] = rows
        return rows

    @api.model
    def _jakh_ai_approval(self, record, pack):
        for row in self._jakh_ai_inbox():
            if row['model'] == record._name and row['id'] == record.id:
                fact = pack.add_fact(self.env._('Approval'), '%s · %s · %s' % (
                    row.get('step') or '', row.get('waiting_since', '')[:10],
                    self.env._('waiting for you') if row['box'] == 'waiting' else self.env._('your submission')))
                return {'waiting_since': row.get('waiting_since'), 'due_days': row.get('due_days'), 'step': row.get('step'),
                        'evidence': fact}
        return None

    # ------------------------------------------------------------ the pack

    @api.model
    def _jakh_ai_collect(self, screen):
        """(pack dict, evidence index, checks, glance, hidden, names, counts) as the person sees the screen."""
        started = time.monotonic()
        env = self.with_context(allowed_company_ids=screen['company_ids'], jakh_ai_catalogs={}, jakh_ai_inbox={},
                                active_test=True)
        pack = Pack(env.env, env.env.context['jakh_ai_catalogs'])
        family = screen['family']
        if screen.get('model') == 'jakh.health.run':
            # Validate again inside the collection savepoint. No company name, browser text,
            # user, record reference, reason, key or stored facts enter the evidence pack.
            run = env.env['jakh.health.run'].search([
                ('id', '=', screen.get('res_id') or 0), ('company_id', '=', screen['company_ids'][0]),
                ('state', '=', 'done')], limit=1)
            if not run or screen.get('view_type') != 'form':
                raise Refused('record_refused', env.env._('This record cannot be reviewed.'))
            lines = []
            for label, count in run._visible_totals():
                evidence = pack.add_fact(label, str(count), raw=count)
                lines.append({'id': evidence, 'label': label, 'value': str(count)})
            return {'pack': pack.as_dict(), 'index': pack.index, 'sent_index': sent_index(pack), 'checks': [],
                    'glance': {'kind': 'form', 'lines': lines}, 'hidden': [], 'names': {},
                    'counts': {'records': 1, 'checked': 1}, 'family': family, 'title': {'text': screen['title']}}
        ctx = C.Context(fields.Date.context_today(env), working_day=env._jakh_ai_working_day())
        if screen['kind'] == 'client':
            results, glance = env._jakh_ai_collect_client(screen, pack, ctx)
            counts = {'records': 0, 'checked': 0}
            hidden = []
            if pack.redacted:
                hidden.append(env.env._('Personal data was not sent.'))
        else:
            action = env._jakh_ai_action(screen)
            domain = env._jakh_ai_domain(screen, action)
            Model = env.env[screen['model']]
            if screen['view_type'] == 'form':
                if not screen['res_id']:
                    raise Refused('nothing_saved', env.env._('Save the record first: AI review uses the saved record.'))
                record = Model.browse(screen['res_id']).exists()
                if not record:
                    raise Refused('record_refused', env.env._('This record cannot be reviewed.'))
                try:
                    record.check_access('read')
                except AccessError as error:
                    raise Refused('record_refused', env.env._('This record cannot be reviewed.')) from error
                results, glance = env._jakh_ai_collect_form(record, pack, ctx)
                counts = {'records': 1, 'checked': 1}
            else:
                results, glance, counts = env._jakh_ai_collect_list(Model, domain, screen, pack, ctx, started)
            hidden = env._jakh_ai_hidden(screen['model'], pack)
        if pack.flagged and not (screen['kind'] == 'window' and screen['view_type'] == 'form'):
            # Lists and dashboards: text addressed to an AI system anywhere in the rows sent.
            results.append(C.hit('gen.instruction_text', measured={'fields': len(pack.flagged)}, evidence=pack.flagged))
        checks = aggregate(results)
        env._jakh_ai_trim(pack)
        title = env._jakh_ai_screen_title(screen, pack)
        return {'pack': pack.as_dict(), 'index': pack.index, 'sent_index': sent_index(pack), 'checks': checks, 'glance': glance,
                'hidden': hidden, 'names': pack.names, 'counts': counts, 'family': family, 'title': title}

    @api.model
    def _jakh_ai_screen_title(self, screen, pack):
        """The title Claude reads, derived on the server, never the browser's: the record's title as
        sent (a person's token; otherwise marked untrusted), else the action's name."""
        if screen['kind'] == 'window' and screen['view_type'] == 'form' and pack.main:
            return {'text': pack.main['title'], 'trust': pack.main.get('trust')}
        if screen['kind'] == 'client':
            action = self.env['ir.actions.client'].sudo().search([('tag', '=', screen['client_tag'])], limit=1)
            return {'text': action.name or '', 'trust': None}
        action = None
        if screen.get('action_id'):
            action = self.env['ir.actions.act_window'].sudo().browse(screen['action_id']).exists()
        name = action.name if action else self.env['ir.model'].sudo()._get(screen['model']).name
        return {'text': name or '', 'trust': None}

    @api.model
    def _jakh_ai_trim(self, pack):
        """At most 60,000 characters: drop table rows from the end, then shorten long texts, then
        drop history and computed facts, and say so. Ids no longer in the pack leave the index
        Claude is checked against (sent_index)."""
        import json

        def size():
            return len(json.dumps(pack.as_dict(), ensure_ascii=False))
        while size() > MAX_PACK:
            tables = [table for table in pack.tables if table['rows']]
            if not tables:
                break
            table = max(tables, key=lambda item: len(item['rows']))
            dropped = max(1, len(table['rows']) // 4)
            table['rows'] = table['rows'][:-dropped]
            table['omitted'] += dropped
        for table in pack.tables:
            if table['omitted']:
                pack.unknowns.append(self.env._('%(table)s: %(count)s rows not sent.', table=table['label'], count=table['omitted']))
        shortened = False
        for limit in (1000, 300):
            if size() <= MAX_PACK:
                break
            for item in [*(pack.main or {}).get('fields', []), *(field for related in pack.related for field in related.get('fields', []))]:
                if isinstance(item.get('value'), str) and len(item['value']) > limit:
                    item['value'] = item['value'][:limit] + ' …'
                    shortened = True
        if shortened:
            pack.unknowns.append(self.env._('Some long texts were shortened before they were sent.'))
        history = len(pack.history)
        while pack.history and size() > MAX_PACK:
            pack.history.pop()
        if len(pack.history) < history:
            pack.unknowns.append(self.env._('%(count)s history entries not sent.', count=history - len(pack.history)))
        facts = len(pack.related)
        while size() > MAX_PACK and any('fields' not in item for item in pack.related):
            position = max(index for index, item in enumerate(pack.related) if 'fields' not in item)
            pack.related.pop(position)
        if len(pack.related) < facts:
            pack.unknowns.append(self.env._('%(count)s linked figures not sent.', count=facts - len(pack.related)))

    @api.model
    def _jakh_ai_working_day(self):
        """The company's working week (resource calendar) and its global leaves, plus the reviewed
        UAE public holidays; raises ValueError for days the holiday list does not cover."""
        calendar = self.env.company.resource_calendar_id
        weekdays = set(calendar.attendance_ids.mapped(lambda line: int(line.dayofweek))) if calendar else set()
        if not weekdays:
            weekdays = {0, 1, 2, 3, 4, 5}      # sites work Monday to Saturday in the UAE
        leaves = set()
        if calendar:
            for leave in calendar.sudo().leave_ids.filtered(lambda item: not item.resource_id):
                day = leave.date_from.date()
                while day <= leave.date_to.date():
                    leaves.add(day)
                    day += timedelta(days=1)

        def working(day):
            uae_calendar.require_covered(day, day)
            return day.weekday() in weekdays and day not in uae_calendar.HOLIDAY_DATES and day not in leaves
        return working

    # ------------------------------------------------------------ form and list

    def _jakh_ai_generic_facts(self, record, pack, ids, form=True):
        catalog = self._jakh_ai_catalog(record._name)
        state = record['state'] if 'state' in catalog else None
        final_states = FINAL_STATES.get(record._name, GENERIC_FINAL)
        covered = COVERED_DATES.get(record._name, set()) | COVERED_IN_STATE.get(record._name, {}).get(state, set())
        due = {name: fields.Date.to_string(record[name] if catalog[name]['type'] == 'date' else
                                           (record[name].date() if record[name] else False))
               for name in ids if name in catalog and catalog[name]['type'] in ('date', 'datetime')
               and DUE_NAME.search(name) and name not in covered and record[name]}
        facts = {'ev': dict(ids), 'state': state, 'final': bool(state and state in final_states), 'due_dates': due,
                 'steady': bool(state and state in STEADY_STATES.get(record._name, GENERIC_STEADY))}
        if form:
            since = self._jakh_ai_history(record, pack)
            # Without tracking history, the last change of the record stands in for the last status change.
            fallback = record.write_date or record.create_date
            facts['state_since'] = fields.Date.to_string(since or (fallback.date() if fallback else None))
            facts['activities'] = self._jakh_ai_activities(record, pack)
            facts['approval'] = self._jakh_ai_approval(record, pack)
        else:
            facts['state_since'] = fields.Date.to_string(record.write_date.date()) if record.write_date else None
            facts['activities'] = []
            facts['approval'] = None
        return facts

    def _jakh_ai_collect_form(self, record, pack, ctx):
        names = self._jakh_ai_view_fields(record._name, 'form')[:MAX_FIELDS]
        ids = pack.set_main(record, names)
        catalog = self._jakh_ai_catalog(record._name)
        tables = [name for name in self._jakh_ai_view_fields(record._name, 'form')
                  if catalog.get(name, {}).get('type') == 'one2many'][:MAX_TABLES]
        for name in tables:
            lines = record[name]
            comodel = catalog[name]['relation']
            columns = [column for column in self._jakh_ai_view_fields(comodel, 'list') if column != catalog[name].get('relation_field')]
            columns = [column for column in columns if self._jakh_ai_catalog(comodel).get(column, {}).get('type') not in ('one2many', 'many2many')]
            if columns and lines:
                pack.add_table(catalog[name].get('string') or name, lines[:MAX_ROWS], columns[:MAX_COLUMNS], total=len(lines))
        facts = self._jakh_ai_generic_facts(record, pack, ids)
        facts.update(self._jakh_ai_family_facts(record, pack, ids, form=True))
        facts['instruction_text'] = list(pack.flagged)
        results = C.run(record._name, facts, C.Context(ctx.today, facts.pop('policies', None), ctx.working_day))
        for item in results:
            item['record'] = record.id
        glance = self._jakh_ai_glance_form(record, pack, ids, catalog)
        return results, glance

    def _jakh_ai_collect_list(self, Model, domain, screen, pack, ctx, started):
        catalog = self._jakh_ai_catalog(Model._name)
        total = Model.search_count(domain)
        order = None
        if screen.get('order_by'):
            parts = []
            for term in screen['order_by'][:3]:
                if isinstance(term, dict) and catalog.get(term.get('name'), {}).get('store'):
                    parts.append('%s %s' % (term['name'], 'asc' if term.get('asc', True) else 'desc'))
            order = ', '.join(parts) or None
        records = Model.search(domain, limit=MAX_CHECKED, order=order)
        if screen.get('selected_ids'):
            records = Model.search(Domain(domain) & Domain('id', 'in', screen['selected_ids']), limit=MAX_CHECKED)
            total = len(records)
        columns = [name for name in self._jakh_ai_view_fields(Model._name, 'list')
                   if catalog[name]['type'] not in ('one2many', 'many2many')][:MAX_COLUMNS]
        if not columns:
            columns = [name for name, item in catalog.items() if item.get('store') and item['type'] in ('char', 'selection', 'date')][:MAX_COLUMNS]
        rows = pack.add_table(self.env._('Records on this screen'), records, columns, total=total) if columns else {}
        # Records grouped by status, amounts per currency (never summed across currencies).
        if 'state' in catalog and catalog['state'].get('store'):
            groups = []
            for row in Model.formatted_read_group(domain, groupby=['state'], aggregates=['__count'], limit=20):
                label = dict(catalog['state'].get('selection') or []).get(row.get('state'), row.get('state') or '')
                groups.append({'label': label, 'count': row['__count']})
            pack.add_aggregate(self.env._('Records by status'), groups)
        results, checked, exceptions = [], 0, []
        for record in records:
            if time.monotonic() - started > TIME_BUDGET:
                break
            row_id = rows.get(record.id)
            if not row_id:
                row_id = self._jakh_ai_exception_row(record, pack, columns, exceptions)
            ids = {name: row_id for name in catalog}
            facts = self._jakh_ai_generic_facts(record, pack, ids, form=False)
            try:
                facts.update(self._jakh_ai_family_facts(record, pack, ids, form=False))
            except (AccessError, MissingError, ValidationError, UserError):
                pass
            facts['instruction_text'] = []
            for item in C.run(Model._name, facts, C.Context(ctx.today, facts.pop('policies', None), ctx.working_day)):
                item['record'] = record.id
                results.append(item)
            checked += 1
        if checked < total:
            pack.unknowns.append(self.env._('Checked %(checked)s of %(total)s records.', checked=checked, total=total))
        glance = {'kind': 'list', 'records': total, 'checked': checked,
                  'by_status': pack.aggregates[0]['groups'] if pack.aggregates else []}
        return results, glance, {'records': total, 'checked': checked}

    def _jakh_ai_exception_row(self, record, pack, columns, exceptions):
        """A record beyond the first 50 rows: its own row in an "Exceptions" table (only when it hits)."""
        table = next((item for item in pack.tables if item['label'] == self.env._('Other checked records')), None)
        if table is None:
            pack.counter['t'] += 1
            table = {'id': 't%d' % pack.counter['t'], 'label': self.env._('Other checked records'), 'columns': [], 'rows': [],
                     'omitted': 0}
            pack.tables.append(table)
        row_id = '%s.%d' % (table['id'], len(table['rows']) + 1)
        title, trust = pack.title(record, row_id)
        if len(table['rows']) < MAX_EXCEPTIONS:
            table['rows'].append({'id': row_id, 'res_id': record.id, 'title': title, **({'trust': trust} if trust else {}), 'cells': {}})
        pack.index[row_id] = {'label': self.env._('Record'), 'value': title, 'model': record._name, 'res_id': record.id, 'field': ''}
        return row_id

    def _jakh_ai_glance_form(self, record, pack, ids, catalog):
        """The deterministic "at a glance" lines: the record, its status and its first key values."""
        lines = [{'label': self.env._('Record'), 'value': record.display_name, 'id': 'f0'}]
        if 'state' in ids:
            lines.append({'label': catalog['state'].get('string'), 'value': pack.index[ids['state']]['value'], 'id': ids['state']})
        # Technical fields are left out (the project form's hidden Currency, Real Cost, Estimated Cost and Sale Order
        # Amount Total): the engine ships no translation of their labels, so they read in English (15 November 2026).
        shown = [name for name in ids if getattr(record._fields.get(name), 'export_string_translation', True)]
        for name in shown[:12]:
            if name == 'state' or len(lines) >= 7:
                continue
            item = pack.index[ids[name]]
            if item['value'] not in ('', '0', 'no', REDACTED) and catalog[name]['type'] in ('many2one', 'date', 'monetary', 'selection', 'char'):
                lines.append({'label': item['label'], 'value': item['value'], 'id': ids[name]})
        return {'kind': 'form', 'lines': lines}

    # ------------------------------------------------------------ client actions

    def _jakh_ai_collect_client(self, screen, pack, ctx):
        family = screen['family']
        if family == 'approvals':
            rows = self._jakh_ai_inbox()
            facts_rows = []
            for row in rows[:MAX_ROWS]:
                amount = row.get('amount')
                display = '%s · %s · %s · %s %s' % (row.get('name'), row.get('type'), row.get('step'),
                                                     row.get('age_days'), self.env._('days'))
                fact = pack.add_fact(self.env._('Waiting for you') if row['box'] == 'waiting' else self.env._('Your submission'),
                                     display, raw=amount if amount not in (False, None) else None,
                                     currency=row.get('currency') if amount not in (False, None) else None,
                                     tax='not_stated' if amount not in (False, None) else None, untrusted=True)
                pack.index[fact].update(model=row['model'], res_id=row['id'])
                if row['box'] == 'waiting':
                    facts_rows.append({'overdue': row.get('overdue'), 'age_days': row.get('age_days') or 0, 'evidence': fact})
            results = C.approvals({'inbox': facts_rows}, ctx)
            glance = {'kind': 'list', 'records': len(facts_rows), 'checked': len(facts_rows),
                      'by_status': [{'label': self.env._('Waiting for you'), 'count': len([r for r in rows if r['box'] == 'waiting'])},
                                    {'label': self.env._('Your submissions'), 'count': len([r for r in rows if r['box'] == 'mine'])}]}
            return results, glance
        if family == 'project':
            return self._jakh_ai_collect_dashboard(screen, pack, ctx)
        return [], {'kind': 'help'}

    def _jakh_ai_collect_dashboard(self, screen, pack, ctx):
        """Role centre (KPIs, reminders with counts) and the first portfolio page, through the
        dashboard's own read helpers as the person."""
        results = []
        try:
            centre = self.env['jakh.dashboard'].get_role_centre(screen.get('period') or 'month') or {}
        except AccessError:
            centre = {}
        lines = []
        for kpi in (centre.get('kpis') or [])[:12]:
            fact = pack.add_fact(str(kpi.get('label') or ''), str(kpi.get('display') or kpi.get('value') or ''))
            lines.append({'label': kpi.get('label'), 'value': pack.index[fact]['value'], 'id': fact})
        for reminder in (centre.get('reminders') or [])[:20]:
            count = reminder.get('count') or 0
            pack.add_fact(str(reminder.get('label') or ''), str(count), raw=count)
        if 'jakh.construction.control' in self.env and any(self.env.user.has_group('jakh_core.' + role) for role in
                                                         ('group_manager', 'group_project_manager', 'group_finance')):
            try:
                portfolio = self.env['jakh.construction.control'].get_portfolio(project_limit=10)
            except (AccessError, UserError, ValidationError):
                portfolio = []
            for company in portfolio or []:
                for project in (company.get('projects') or [])[:10]:
                    label = '%s · %s' % (company.get('company') or '', project.get('name') or '')
                    pack.add_fact(label, '; '.join('%s: %s' % (key, project.get(key)) for key in
                                                    ('cpi_display', 'spi_display', 'forecast_margin_display', 'alerts')
                                                    if project.get(key) not in (None, False, '')), untrusted=True)
        return results, {'kind': 'dashboard', 'lines': lines}

    # ------------------------------------------------------------ family facts

    def _jakh_ai_family_facts(self, record, pack, ids, form=True):
        method = {
            'jakh.payment.certificate': self._jakh_ai_facts_ipc,
            'jakh.claim': self._jakh_ai_facts_claim,
            'jakh.change.event': self._jakh_ai_facts_change,
            'jakh.project.variation': self._jakh_ai_facts_variation,
            'jakh.purchase.request': self._jakh_ai_facts_pr,
            'purchase.order': self._jakh_ai_facts_po,
            'jakh.wbs': self._jakh_ai_facts_wbs,
            'project.project': self._jakh_ai_facts_project,
            'jakh.project.control.report': self._jakh_ai_facts_project,
            'jakh.assurance.case': self._jakh_ai_facts_case,
            'jakh.document.revision': self._jakh_ai_facts_revision,
            'jakh.bank.guarantee': self._jakh_ai_facts_guarantee,
            'jakh.site.diary': self._jakh_ai_facts_diary,
            'jakh.schedule.activity': self._jakh_ai_facts_activity,
            'jakh.project.schedule.progress': self._jakh_ai_facts_progress,
        }.get(record._name)
        if not method:
            return {}
        try:
            return method(record, pack, ids, form)
        except (AccessError, MissingError) as error:
            pack.unknowns.append(self.env._('Some linked records are not visible to your role.'))
            return {'family_error': type(error).__name__}

    def _readable(self, record, *names):
        catalog = self._jakh_ai_catalog(record._name)
        return all(name in catalog for name in names)

    def _money(self, pack, label, amount, currency, tax='tax_exclusive'):
        return {'raw': float(amount or 0.0), 'value': money_text(amount, currency), 'currency': currency.name, 'tax': tax,
                'label': label}

    def _jakh_ai_facts_ipc(self, cert, pack, ids, form):
        from odoo.addons.jakh_operations.services import certificate_amounts
        facts = {'state': cert.state, 'review_stage': cert.review_stage if self._readable(cert, 'review_stage') else None}
        contract = cert.contract_id
        facts['contract_state'] = contract.state if contract and self._readable(contract, 'state') else None
        facts['has_contract'] = bool(contract)
        financial = self.env.user.has_group('jakh_core.group_financial')
        currency = cert.currency_id
        Cert = self.env['jakh.payment.certificate']
        approved = Cert.search([('contract_id', '=', contract.id), ('state', 'in', ['approved', 'invoiced']), ('id', '!=', cert.id)],
                               order='approval_sequence') if contract else Cert
        if cert.state in ('draft', 'submitted') and form:
            limits = []
            for line in cert.line_ids:
                limits.append({'cumulative': line.cumulative_quantity,
                               'limit': line.contract_line_id._jakh_measurement_limit(cert.date), 'line': line})
            table = pack.add_table(self.env._('Measured quantities against the contract limit'),
                                   cert.line_ids, [name for name in ('contract_line_id', 'cumulative_quantity')
                                                   if name in self._jakh_ai_catalog('jakh.payment.certificate.line')])
            for item in limits:
                item['evidence'] = table.get(item.pop('line').id)
                pack.index.get(item['evidence'], {}).update(limit='%g' % item['limit'])
            facts['quantity_lines'] = limits
            if financial and self._readable(cert, 'other_deductions', 'deduction_reason') and contract:
                facts['dry_run'] = self._jakh_ai_ipc_dry_run(cert, contract, approved, certificate_amounts, currency, ids)
        if cert.state in ('approved', 'invoiced') and financial and self._readable(cert, 'period_gross', 'cumulative_gross', 'previous_gross'):
            problems = []
            if abs(cert.period_gross - (cert.cumulative_gross - cert.previous_gross)) > 0.01:
                problems.append('period')
            if abs(cert.net_before_tax - (cert.period_gross - cert.retention_amount - cert.recovery_amount - cert.other_deductions)) > 0.01:
                problems.append('net')
            earlier = approved.filtered(lambda row: row.approval_sequence < cert.approval_sequence)[-1:]
            if earlier and abs(earlier.cumulative_gross - cert.previous_gross) > 0.01:
                problems.append('previous_link')
            facts['integrity'] = {'problems': problems, 'evidence': [ids.get('period_gross'), ids.get('previous_gross')]}
            facts['period_gross'] = self._money(pack, 'period_gross', cert.period_gross, currency)
        facts['approved_at'] = fields.Datetime.to_string(cert.approved_at) if self._readable(cert, 'approved_at') and cert.approved_at else None
        if self._readable(cert, 'invoice_id'):
            facts['has_invoice'] = bool(cert.invoice_id)
        else:
            facts['invoice_visible'] = False
        reviews = self.env['jakh.certificate.review']
        if reviews.has_access('read'):
            cycle = cert.review_ids.filtered(lambda review: review.cycle == cert.review_cycle)
            last = cycle.sorted('reviewed_at')[-1:]
            facts['review_since'] = fields.Datetime.to_string(last.reviewed_at or cert.submitted_at) if (last or cert.submitted_at) else None
            required = bool(cert.independent_review_snapshot or (contract and contract.certificate_independent_review))
            facts['independent'] = {'required': required, 'same_person': independence_breaches(cert, cycle, pack),
                                    'evidence': [ids.get('review_ids')]}
        else:
            facts['review_since'] = fields.Datetime.to_string(cert.submitted_at) if self._readable(cert, 'submitted_at') and cert.submitted_at else None
            facts['independent'] = None
        if contract and form:
            names = [name for name in ('state', 'retention_percent', 'retention_cap', 'recovery_percent', 'advance_cap',
                                       'recovery_start_percent', 'recovery_complete_percent',
                                       'certificate_review_policy', 'certificate_independent_review')
                     if name in self._jakh_ai_catalog(contract._name)]
            ref, contract_ids = pack.add_related(self.env._('Contract'), contract, names)
            facts['ev'] = {**ids, 'contract_id': ids.get('contract_id', ref)}
        return facts

    def _jakh_ai_ipc_dry_run(self, cert, contract, approved, certificate_amounts, currency, ids):
        """services.certificate_amounts with exactly the inputs action_approve uses; nothing is written."""
        evidence = [ids.get('other_deductions'), ids.get('deduction_reason'), ids.get('date')]
        if contract.state != 'active':
            return {'refused': self.env._('Approval needs an active contract.'), 'evidence': evidence}
        if cert.state == 'draft':
            # Submission comes first and refuses earlier (commercial.action_submit and
            # certificate_completion.action_submit): every BOQ line present, variation lines linked to
            # approved owner variations of this contract, no unperformed scope omission.
            lines = [ids.get('line_ids'), ids.get('variation_line_ids')]
            if not cert.line_ids or set(cert.line_ids.contract_line_id.ids) != set(contract.line_ids.ids):
                return {'refused': self.env._('Include every BOQ line with its cumulative quantity, including unchanged quantities.'),
                        'evidence': lines}
            if any(line.variation_id.contract_id != contract or line.variation_id.state not in ('approved', 'certified')
                   for line in cert.variation_line_ids):
                return {'refused': self.env._('Certificate variation measurements must remain linked to approved owner variations.'),
                        'evidence': lines}
            if cert.variation_line_ids.filtered('variation_id.boq_scope_omission'):
                return {'refused': self.env._('Unperformed scope omissions reduce the BOQ quantity; they are not a second invoice deduction.'),
                        'evidence': lines}
        if approved and cert.date < max(approved.mapped('date')):
            return {'refused': self.env._('The certificate date is before the last approved certificate.'), 'evidence': evidence}
        if cert.other_deductions and (not cert.deduction_reason or not contract.deduction_account_id):
            return {'refused': self.env._('Other deductions need a documented reason and a finance-approved control account.'),
                    'evidence': evidence}
        previous = approved[-1:]
        prior_quantities = {line.contract_line_id.id: line.cumulative_quantity for line in previous.line_ids}
        prior_variations = {line.variation_id.id: line.cumulative_quantity for line in previous.variation_line_ids}
        try:
            totals = certificate_amounts([
                {'cumulative_quantity': line.cumulative_quantity, 'prior_quantity': prior_quantities.get(line.contract_line_id.id, 0),
                 'contract_quantity': line.contract_line_id._jakh_measurement_limit(cert.date), 'unit_price': line.contract_line_id.unit_price}
                for line in cert.line_ids] + [
                {'cumulative_quantity': line.cumulative_quantity, 'prior_quantity': prior_variations.get(line.variation_id.id, 0),
                 'contract_quantity': line.variation_id.quantity, 'unit_price': line.variation_id.unit_price,
                 'factor': -1 if line.variation_id.effect == 'omission' else 1}
                for line in cert.variation_line_ids], previous.cumulative_gross or 0,
                contract.retention_percent, contract.retention_cap, sum(approved.mapped('retention_amount')),
                contract.recovery_percent, contract._jakh_recoverable_advance_cap(), sum(approved.mapped('recovery_amount')),
                cert.other_deductions, currency.decimal_places, translate=self.env._,
                **contract._jakh_recovery_terms())
        except ValueError as error:
            return {'refused': str(error), 'evidence': evidence}
        amounts = {key: '%s (tax_exclusive)' % money_text(float(value), currency) for key, value in totals.items()}
        return {'amounts': amounts, 'evidence': evidence}

    def _jakh_ai_facts_claim(self, claim, pack, ids, form):
        due = claim._next_due() if claim.state not in ('agreed', 'determined', 'rejected', 'withdrawn') else False
        step = 'notice_due' if due and due == claim.notice_due and not claim.notice_date else ('detailed_due' if due else None)
        attachments = None
        if self.env['ir.attachment'].has_access('read'):
            attachments = self.env['ir.attachment'].search_count([('res_model', '=', claim._name), ('res_id', '=', claim.id)])
        return {'party': claim.party, 'next_due': fields.Date.to_string(due) if due else None, 'next_step': step,
                'final': claim.state in FINAL_STATES['jakh.claim'], 'change_event': bool(claim.change_event_id),
                'attachments': attachments}

    def _jakh_ai_facts_change(self, event, pack, ids, form):
        facts = {'state': event.state, 'basis': event.basis, 'scope': event.scope, 'date': fields.Date.to_string(event.date),
                 'has_claim': bool(event.claim_ids), 'time_requested': event.time_requested_days,
                 'time_granted': event.time_granted_days, 'priced': bool(event.variation_ids)}
        # Only owner variations put a price to the client; an in-scope or contingency change priced
        # with subcontract variations only has a cost, so its "margin" is not a price.
        owner = event.variation_ids.filtered(lambda row: row.variation_type == 'owner' and row.state != 'rejected')
        facts['owner_priced'] = bool(owner)
        if self._readable(event, 'margin', 'client_value'):
            facts['margin'] = self._money(pack, 'margin', event.margin, event.currency_id)
            facts['client_value'] = self._money(pack, 'client_value', event.client_value, event.currency_id)
        else:
            facts['margin'] = None
            facts['client_value'] = None
        return facts

    def _jakh_ai_facts_variation(self, variation, pack, ids, form):
        facts = {'state': variation.state, 'effect': variation.effect, 'variation_type': variation.variation_type,
                 'scope_omission': bool(variation.boq_scope_omission), 'has_contract': bool(variation.contract_id),
                 'approved_at': fields.Datetime.to_string(variation.approved_at) if variation.approved_at else None}
        if self._readable(variation, 'amount'):
            facts['amount'] = variation.amount
        if variation.contract_id and variation.variation_type == 'owner' and self._readable(variation, 'amount') \
                and self._readable(variation.contract_id.line_ids[:1] or self.env['jakh.project.contract.line'], 'unit_price'):
            contract = variation.contract_id
            value = sum(line.quantity * line.unit_price for line in contract.line_ids)
            others = self.env['jakh.project.variation'].search([('contract_id', '=', contract.id), ('variation_type', '=', 'owner'),
                                                                ('state', 'in', ('approved', 'certified'))])
            approved = sum(row.amount if row.effect == 'addition' else -row.amount for row in others)
            fact = pack.add_fact(self.env._('Approved owner variations on the contract'), money_text(approved, contract.currency_id),
                                 raw=approved, currency=contract.currency_id.name, tax='tax_exclusive')
            value_fact = pack.add_fact(self.env._('Contract value (BOQ)'), money_text(value, contract.currency_id), raw=value,
                                       currency=contract.currency_id.name, tax='tax_exclusive')
            facts['cumulative'] = {'approved': approved, 'contract_value': value, 'evidence': [fact, value_fact]}
        else:
            facts['cumulative'] = None
        return facts

    def _jakh_ai_facts_pr(self, request, pack, ids, form):
        facts = {'state': request.state, 'wbs_state': request.wbs_id.state if request.wbs_id else None,
                 'required_date': fields.Date.to_string(request.required_date) if request.required_date else None,
                 'approved_at': fields.Datetime.to_string(request.approved_at) if request.approved_at else None,
                 'budget': None}
        wbs = request.wbs_id
        if wbs and self.env.user.has_group('jakh_core.group_financial') and self._readable(request, 'cost_ids', 'reserved_amount') \
                and self._readable(wbs, 'control_budget'):
            currency = request.currency_id
            priced = {cost.line_id.id: cost for cost in request.cost_ids}
            unpriced = [line for line in request.line_ids if line.id not in priced]
            if unpriced or not request.line_ids:
                facts['budget'] = {'unpriced': len(unpriced) or 1}
            else:
                requested = sum(currency.round(cost.line_id.quantity * cost.unit_price) for cost in request.cost_ids)
                # As the approval itself: everything committed on the line, subcontracts and direct orders too.
                Entry = self.env['jakh.project.control.entry'].sudo()
                own = request.reserved_amount if request.state in ('approved', 'released') else 0
                remaining = wbs.control_budget - max(float(Entry._sum(wbs, ['commitment'])) - own, 0)
                requested_fact = pack.add_fact(self.env._('Requisition amount'), money_text(requested, currency), raw=requested,
                                               currency=currency.name, tax='tax_exclusive')
                remaining_fact = pack.add_fact(self.env._('WBS budget remaining without this requisition'),
                                               money_text(remaining, currency), raw=remaining, currency=currency.name, tax='tax_exclusive')
                facts['budget'] = {'requested': requested, 'remaining_without_this': remaining,
                                   'requested_fact': pack.index[requested_fact]['value'],
                                   'remaining_fact': pack.index[remaining_fact]['value'],
                                   'evidence': [requested_fact, remaining_fact, ids.get('wbs_id')]}
        return facts

    def _jakh_ai_facts_po(self, order, pack, ids, form):
        company = order.company_id
        lines = order.order_line.filtered(lambda line: not line.display_type)
        facts = {'state': order.state, 'date_order': fields.Datetime.to_string(order.date_order) if order.date_order else None,
                 'date_planned': fields.Datetime.to_string(order.date_planned) if order.date_planned else None,
                 'requires_wbs': company.jakh_require_wbs_on_purchases, 'lines_without_wbs': None}
        if self._readable(self.env['purchase.order.line'], 'jakh_wbs_id'):
            missing = lines.filtered(lambda line: not line.jakh_wbs_id)
            facts['lines_without_wbs'] = [ids.get('order_line') or 'f0' for _line in missing]
        # Delivery is about goods: service lines (crane hire, transport) are never received, and an
        # order without goods has no receipt at all (receipt_status stays empty).
        goods = lines.filtered(lambda line: line.product_id and line.product_id.type not in ('service', 'combo'))
        if order.state in ('purchase', 'done') and goods and self._readable(self.env['purchase.order.line'], 'qty_received', 'product_qty'):
            facts['received_in_full'] = all(line.qty_received >= line._jakh_expected_quantity() - 1e-6 for line in goods)
        else:
            facts['received_in_full'] = None
        financial = self.env.user.has_group('jakh_core.group_financial')
        if financial and self._readable(order, 'amount_untaxed'):
            direct = lines.filtered(lambda line: line.jakh_wbs_id and not line.jakh_request_line_id)
            by_wbs = {}
            for line in direct:
                by_wbs.setdefault(line.jakh_wbs_id, []).append(line)
            budget_lines = []
            confirmed = order.state in ('purchase', 'done')
            for wbs, wbs_lines in by_wbs.items():
                if not self._readable(wbs, 'control_remaining'):
                    budget_lines = None
                    break
                delta = sum(line.price_subtotal for line in wbs_lines)
                # Leave out this order's own commitment: confirmed lines are already in "committed".
                remaining = wbs.control_remaining + (delta if confirmed else 0.0)
                fact = pack.add_fact(self.env._('WBS remaining without this order: %s', wbs.display_name),
                                     money_text(remaining, order.company_id.currency_id), raw=remaining,
                                     currency=order.company_id.currency_id.name, tax='tax_exclusive', untrusted=True)
                budget_lines.append({'delta': delta, 'remaining_without_this': remaining, 'evidence': fact})
            facts['budget'] = None if budget_lines is None else {'lines': budget_lines, 'mode': company.jakh_budget_check}
            history = []
            for line in lines[:20]:
                if not line.product_id:
                    continue
                last = self.env['purchase.order.line'].search([
                    ('product_id', '=', line.product_id.id), ('order_id.state', 'in', ('purchase', 'done')),
                    ('order_id', '!=', order.id), ('company_id', '=', company.id)], order='date_order desc, id desc', limit=1)
                if last and last.price_unit:
                    fact = pack.add_fact(self.env._('Last purchase price: %s', line.product_id.display_name),
                                         money_text(last.price_unit, last.currency_id), raw=last.price_unit,
                                         currency=last.currency_id.name, tax='tax_exclusive', untrusted=True)
                    if last.currency_id == line.currency_id:
                        history.append({'price': line.price_unit, 'last': last.price_unit, 'evidence': fact})
            facts['price_history'] = history
            bills = order.invoice_ids.filtered(lambda move: move.invoice_date) if self._readable(order, 'invoice_ids') else None
            facts['bill_dates'] = None if bills is None else [fields.Date.to_string(move.invoice_date) for move in bills]
        else:
            facts['budget'] = None
            facts['price_history'] = None
            facts['bill_dates'] = None
        return facts

    def _jakh_ai_facts_wbs(self, wbs, pack, ids, form):
        facts = {'state': wbs.state, 'control': None, 'progress_percent': None, 'budget_lines': None}
        if wbs.jakh_is_summary:
            # A summary line (the preliminaries section, a BOQ group) is a draft forever by design: never released,
            # charged or forecast itself; its figures are its sub-lines' totals, each reviewed on its own.
            facts.update(summary=True, steady=True)
        if self._readable(wbs, 'control_budget', 'control_variance', 'control_remaining', 'control_committed', 'control_actual'):
            currency = wbs.currency_id
            forecast = self.env['jakh.project.forecast'].search_count([('wbs_id', '=', wbs.id), ('state', '=', 'approved')]) \
                if self.env['jakh.project.forecast'].has_access('read') else 0
            facts['control'] = {key: self._money(pack, key, wbs['control_' + key], currency) for key in
                                ('budget', 'variance', 'remaining', 'committed', 'actual', 'forecast')}
            facts['control']['forecast_approved'] = bool(forecast)
        Progress = self.env['jakh.project.schedule.progress']
        if Progress.has_access('read'):
            status = Progress.search([('wbs_id', '=', wbs.id), ('state', '=', 'accepted')], order='as_of_date desc, id desc', limit=1)
            facts['progress_percent'] = status.progress_percent if status else None
        if 'budget_line_ids' in self._jakh_ai_catalog(wbs._name):
            lines = wbs.budget_line_ids
            readable = self._readable(lines[:1] or self.env['jakh.wbs.budget.line'], 'over_budget')
            if readable:
                rows = pack.add_table(self.env._('Budget lines'), lines,
                                      [name for name in self._jakh_ai_view_fields('jakh.wbs.budget.line', 'list')][:MAX_COLUMNS]) if form else {}
                facts['budget_lines'] = [{'over_budget': line.over_budget, 'evidence': rows.get(line.id) or ids.get('budget_line_ids')}
                                         for line in lines]
        return facts

    def _jakh_ai_facts_project(self, record, pack, ids, form):
        project = record.project_id if record._name == 'jakh.project.control.report' else record
        facts = {'summary': None, 'alerts': None}
        Control = self.env['jakh.construction.control']
        try:
            summary = Control._summary(project, fields.Date.context_today(self))
        except AccessError:
            facts['summary_reason'] = 'not_visible'
            summary = None
        except (UserError, ValidationError):
            facts['summary_reason'] = 'missing'
            summary = None
        if summary is not None and form:
            currency = project.company_id.currency_id
            keep = {}
            for key, label, money in (
                    ('revised_budget', self.env._('Revised budget'), True), ('commitments', self.env._('Commitments'), True),
                    ('actual_cost', self.env._('Actual cost'), True), ('forecast_final_cost', self.env._('Forecast final cost'), True),
                    ('forecast_margin', self.env._('Forecast margin'), True), ('revised_revenue', self.env._('Revised contract value'), True),
                    ('certified_revenue', self.env._('Certified'), True), ('billed_revenue', self.env._('Billed'), True),
                    ('cost_performance_index', self.env._('CPI'), False), ('schedule_performance_index', self.env._('SPI'), False),
                    ('physical_percent', self.env._('Physical progress (%)'), False), ('unbilled_days', self.env._('Oldest unbilled (days)'), False),
                    ('matched_receipts', self.env._('Matched posted receipts'), True)):
                value = summary.get(key)
                if value is None:
                    continue
                if money:
                    keep[key] = pack.add_fact(label, money_text(value, currency), raw=value, currency=currency.name,
                                              tax=tax_basis('jakh.construction.control', key))
                else:
                    keep[key] = pack.add_fact(label, '%g' % value if isinstance(value, float) else str(value), raw=value)
            missing = summary.get('missing_progress_wbs') or []
            keep['missing_progress_wbs'] = pack.add_fact(self.env._('WBS lines without accepted progress'), str(len(missing)), raw=len(missing))
            keep['forecast_fallback_wbs'] = pack.add_fact(self.env._('Forecasts on budget fallback'),
                                                          str(summary.get('forecast_fallback_wbs') or 0),
                                                          raw=summary.get('forecast_fallback_wbs') or 0)
            facts['ev'] = {**ids, 'cpi': keep.get('cost_performance_index'), 'spi': keep.get('schedule_performance_index'),
                           'forecast_margin': keep.get('forecast_margin'), 'commitments': keep.get('commitments'),
                           'unbilled_days': keep.get('unbilled_days'), 'missing_progress_wbs': keep['missing_progress_wbs'],
                           'forecast_fallback_wbs': keep['forecast_fallback_wbs']}
        if summary is not None:
            facts['summary'] = {
                'cpi': summary.get('cost_performance_index'), 'spi': summary.get('schedule_performance_index'),
                'actual_cost': summary.get('actual_cost'), 'planned_value': summary.get('planned_value'),
                'revised_revenue': summary.get('revised_revenue'), 'forecast_margin': summary.get('forecast_margin'),
                'revised_budget': summary.get('revised_budget'), 'commitments': summary.get('commitments'),
                'missing_progress_wbs': len(summary.get('missing_progress_wbs') or []),
                'forecast_fallback_wbs': summary.get('forecast_fallback_wbs') or 0,
                'unbilled_days': summary.get('unbilled_days'),
            }
        Alert = self.env['jakh.project.threshold.alert']
        if Alert.has_access('read'):
            alerts = Alert.search([('project_id', '=', project.id), ('state', 'in', ('open', 'escalated'))], limit=20)
            facts['alerts'] = [{'state': alert.state, 'evidence': pack.add_fact(self.env._('Threshold alert'), alert.display_name, untrusted=True)}
                               for alert in alerts] if form else [{'state': alert.state, 'evidence': ids.get('name')} for alert in alerts]
        facts['policies'] = self._jakh_ai_policies(project)
        return facts

    def _jakh_ai_policies(self, project):
        Policy = self.env['jakh.project.threshold.policy']
        if not Policy.has_access('read'):
            return {}
        result = {}
        for policy in Policy.search([('project_id', '=', project.id), ('state', '=', 'active')], order='approved_at desc, id desc'):
            result.setdefault(policy.metric, {'threshold': policy.threshold, 'comparison': policy.comparison, 'name': policy.name})
        return result

    def _jakh_ai_facts_case(self, case, pack, ids, form):
        facts = {'state': case.state, 'severity': case.severity, 'kind': case.kind, 'is_overdue': case.is_overdue,
                 'due_date': fields.Date.to_string(case.due_date) if case.due_date else None,
                 'resolved_at': fields.Datetime.to_string(case.resolved_at) if case.resolved_at else None,
                 'final': case.state in ('closed', 'cancelled')}
        since = fields.Date.context_today(self) - timedelta(days=90)
        facts['similar_recent'] = self.env['jakh.assurance.case'].search_count([
            ('project_id', '=', case.project_id.id), ('kind', '=', case.kind), ('create_date', '>=', since)])
        return facts

    def _jakh_ai_facts_revision(self, revision, pack, ids, form):
        facts = {'state': revision.state, 'due_date': fields.Date.to_string(revision.due_date) if revision.due_date else None,
                 'pending_days': revision.pending_days, 'register_status': revision.register_status,
                 'issued_for_construction': revision.issued_for_construction, 'site_issue': None}
        if revision.register_status == 'superseded' and revision.issued_for_construction:
            # The issue on site is the latest approved revision issued for construction. Only when that
            # is this superseded revision, and the current revision is not issued for construction,
            # can someone act: issue the current revision for construction. Earlier IFC revisions are
            # history, locked with their revision, and never a finding.
            approved = revision.document_id.revision_ids.filtered(lambda row: row.state == 'approved')
            issued = approved.filtered('issued_for_construction').sorted(lambda row: (row.completed_at or fields.Datetime.now(), row.id))
            current = revision.document_id.current_revision_id
            facts['site_issue'] = {'is_site_issue': issued[-1:] == revision, 'current_issued': bool(current.issued_for_construction),
                                   'current': current.name or ''}
            if current and form:
                facts['site_issue']['evidence'] = pack.add_fact(self.env._('Current revision'), current.name or '', untrusted=True)
        return facts

    def _jakh_ai_facts_guarantee(self, guarantee, pack, ids, form):
        return {'state': guarantee.state, 'days_to_expiry': guarantee.days_to_expiry if guarantee.expiry_date else None}

    def _jakh_ai_facts_diary(self, diary, pack, ids, form):
        today = fields.Date.context_today(self)
        recent = self.env['jakh.site.diary'].search([('project_id', '=', diary.project_id.id),
                                                     ('date', '>=', today - timedelta(days=10))])
        facts = {'state': diary.state, 'date': fields.Date.to_string(diary.date) if diary.date else None,
                 'diary_dates': sorted({fields.Date.to_string(row.date) for row in recent}),
                 'has_delay': bool((diary.delays or '').strip()) or bool(diary.lost_hours)}
        Event = self.env['jakh.change.event']
        if facts['has_delay'] and diary.date:
            # A continuing delay is covered by the change event already open for it: an event received
            # in the week after the diary, or one still open that was received in the 60 days before.
            facts['change_events_after'] = Event.search_count([
                ('project_id', '=', diary.project_id.id), ('date', '<=', diary.date + timedelta(days=7)),
                '|', ('date', '>=', diary.date),
                '&', ('date', '>=', diary.date - timedelta(days=60)), ('state', 'not in', ('rejected', 'closed'))]) \
                if Event.has_access('read') else None
        return facts

    def _jakh_ai_facts_activity(self, activity, pack, ids, form):
        return {'status': activity.status, 'critical': activity.critical, 'finish_variance': activity.finish_variance,
                'total_float': activity.total_float}

    def _jakh_ai_facts_progress(self, progress, pack, ids, form):
        return {'state': progress.state, 'as_of_date': fields.Date.to_string(progress.as_of_date) if progress.as_of_date else None}


def history_allowed(name, catalog):
    """A tracked change is sent only for a field in the person's field catalogue (never a
    financial field they cannot see, a technical or a secret-looking one)."""
    return name in catalog and name not in TECHNICAL_FIELDS and not name.startswith(TECHNICAL_PREFIXES) \
        and not SECRET.search(name)


def history_value(pack, env, item, tracking, side):
    """One side of a tracked change as sent: a person as their token (a tracked responsible, buyer or
    driver), a bank account redacted, any other link by its title; plain values as tracked."""
    relation = item.get('relation') if item.get('type') == 'many2one' else None
    if relation in PERSONAL_MODELS:
        pack.redacted = True
        return REDACTED
    if relation in PEOPLE_MODELS + ('res.partner',):
        identifier = tracking['%s_value_integer' % side]
        record = env[relation].sudo().browse(identifier).exists() if identifier else None
        if not record:
            return ''
        if pack.is_person(record):
            return pack.person(record)
        return tracking_text(tracking, side)
    return tracking_text(tracking, side)


def tracking_text(tracking, side):
    for kind in ('char', 'text', 'integer', 'float', 'datetime'):
        value = tracking['%s_value_%s' % (side, kind)]
        if value not in (None, False, '') and not (kind in ('integer', 'float') and value == 0 and side == 'old'):
            return str(value)[:200]
    return ''


def independence_breaches(cert, cycle, pack):
    """The engine's own rule (certificate_completion._require_independent_acceptance), replayed over
    the current submission cycle in order: an "accepted" or "approved" step taken by the
    certificate's creator, its submitter or an earlier accepting reviewer. Creating and submitting
    the same certificate is the normal flow, never a breach."""
    excluded = {pack.person(cert.create_uid)}
    found = []
    for review in cycle.sorted(lambda row: (row.reviewed_at, row.id)):
        token = pack.person(review.reviewer_id)
        if review.decision in ('accepted', 'approved') and token in excluded:
            found.append('%s:%s:%s' % (review.stage, review.decision, token))
        if review.decision in ('submitted', 'accepted', 'approved'):
            excluded.add(token)
    return found


def sent_index(pack):
    """The evidence ids that are in the pack as sent: Claude may cite only these."""
    ids = set()
    if pack.main:
        ids.add('f0')
        ids.update(item['id'] for item in pack.main.get('fields', []))
    for item in pack.related:
        ids.add(item['id'])
        ids.update(field['id'] for field in item.get('fields', []))
    for table in pack.tables:
        ids.update(row['id'] for row in table['rows'])
    ids.update(item['id'] for item in pack.aggregates)
    ids.update(item['id'] for item in pack.history)
    return {key: value for key, value in pack.index.items() if key in ids}


def clean_facets(facets):
    """The search facets as Claude may read them: the labels of the screen's own filters and
    groupings, and the field names that were searched, never the searched values (a typed name
    or a picked person) and never the names of saved filters."""
    clean = []
    for facet in (facets if isinstance(facets, list) else [])[:20]:
        if not isinstance(facet, dict):
            continue
        kind = facet.get('type')
        if kind in ('filter', 'groupBy'):
            labels = [str(value)[:100] for value in (facet.get('values') or [])[:10] if isinstance(value, str)]
            if labels:
                clean.append({'kind': 'filter' if kind == 'filter' else 'group_by', 'labels': labels})
        elif kind == 'field':
            clean.append({'kind': 'search', 'field': str(facet.get('title') or '')[:100]})
        elif kind:
            clean.append({'kind': 'saved_filter'})
    return clean


def aggregate(results):
    """One result per check id (lists: counts per outcome, worst severity, the first 20 records)."""
    merged = {}
    for item in results:
        current = merged.get(item['id'])
        if current is None:
            current = merged[item['id']] = dict(item, counts={'hit': 0, 'clear': 0, 'not_evaluable': 0}, records=[])
            current['evidence_ids'] = []
        current['counts'][item['result']] += 1
        if item['result'] == 'hit':
            if current['result'] != 'hit' or C.SEVERITIES.index(item['severity']) < C.SEVERITIES.index(current['severity']):
                for key in ('severity', 'measured', 'threshold', 'source', 'policy', 'reason'):
                    current[key] = item[key]
            current['result'] = 'hit'
            if item.get('days_left') is not None and (current.get('days_left') is None or item['days_left'] < current['days_left']):
                current['days_left'] = item['days_left']
            if len(current['records']) < MAX_EXCEPTIONS and item.get('record'):
                current['records'].append(item['record'])
            for evidence in item['evidence_ids']:
                if evidence not in current['evidence_ids'] and len(current['evidence_ids']) < MAX_EXCEPTIONS:
                    current['evidence_ids'].append(evidence)
        elif current['result'] == 'not_evaluable' and item['result'] == 'clear':
            current.update(result='clear', reason=None, measured=item['measured'], threshold=item['threshold'], source=item['source'])
    for item in merged.values():
        item.pop('record', None)
        if sum(item['counts'].values()) == 1:
            item.pop('counts')
    return sorted(merged.values(), key=lambda item: (C.RESULTS.index(item['result']), C.SEVERITIES.index(item['severity']), item['id']))
