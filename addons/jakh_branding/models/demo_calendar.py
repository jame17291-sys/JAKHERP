"""The demonstration database's dates stay current (demo walkthrough, 17 November 2026).

The demo was seeded on fixed days and the nightly reset restores the same golden copy every night, so its
open work aged: tasks due "in two days" became overdue a week later and stayed that way. The calendar keeps
an anchor: the day the open items' dates were written for. Every night, after the golden copy is back
(jakh.demo.reset._apply_state), the open items' look-ahead dates move forward by the whole weeks since the
anchor, so a task due in two days stays due within the coming week and keeps its weekday (no deadline moves
onto the UAE weekend). The golden copy itself is never changed: each night starts again from its anchor.

Only open items move, and only their look-ahead dates (OPEN_DATES): task and activity deadlines, tender and
quotation deadlines, expected arrivals and transfers not yet received, open requests, inspections, document
reviews, RFIs and submittals. History never moves: accounting, payments, approvals, receipts, posted or done
records, chatter, portal access end dates. The dates are moved in SQL, so no tracking message, write date or
notification appears. Demonstration databases only (jakh_branding.demonstration_database); a failure is
reported to the reset and never stops it.

Registered records (R44, 18 November 2026): a demo phase may register open records by ID whose dates should
move with the open items although no rule above selects them (RECORDS, {model: {'fields': [...], 'ids': [...]}}),
such as the demonstration delegation whose stand-in decides a waiting approval step: its first and last day
move together, so it stays active as the weeks pass. Other records of the same model (an administrator's own
delegation, for instance) never move.
"""
import datetime
import json
import logging

import pytz

from odoo import api, fields, models
from odoo.tools import SQL

_logger = logging.getLogger(__name__)

PARAMETER = 'jakh_branding.demo_calendar'
RECORDS = 'jakh_branding.demo_calendar_records'
DEMONSTRATION = 'jakh_branding.demonstration_database'
TIMEZONE = 'Asia/Dubai'
WEEK = 7
PO_OPEN = ['draft', 'sent', 'to approve', 'purchase']
REQUEST_OPEN = ['draft', 'submitted', 'approved']
CURING_OPEN = [('state', 'in', ['curing', 'failed'])]
# (model, date field, domain): the open items whose date looks ahead. A model or field that is not
# installed is skipped.
OPEN_DATES = (
    ('project.task', 'date_deadline', [('state', 'not in', ['1_done', '1_canceled'])]),
    ('mail.activity', 'date_deadline', []),
    ('crm.lead', 'date_deadline', [('probability', '<', 100)]),
    ('crm.lead', 'jakh_submission_deadline', [('probability', '<', 100), ('jakh_tender_status', 'in', ['invitation', 'estimating'])]),
    ('crm.lead', 'jakh_bond_expiry', [('probability', '<', 100), ('jakh_tender_status', 'in', ['invitation', 'estimating', 'submitted'])]),
    ('sale.order', 'validity_date', [('state', 'in', ['draft', 'sent'])]),
    ('purchase.order', 'date_planned', [('state', 'in', PO_OPEN), ('receipt_status', '!=', 'full')]),
    ('purchase.order.line', 'date_planned', [('order_id.state', 'in', PO_OPEN), ('order_id.receipt_status', '!=', 'full')]),
    ('stock.picking', 'scheduled_date', [('state', 'not in', ['done', 'cancel'])]),
    ('stock.picking', 'date_deadline', [('state', 'not in', ['done', 'cancel'])]),
    ('stock.move', 'date', [('state', 'not in', ['done', 'cancel'])]),
    ('stock.move', 'date_deadline', [('state', 'not in', ['done', 'cancel'])]),
    ('jakh.assurance.case', 'due_date', [('state', 'in', ['draft', 'submitted', 'in_progress'])]),
    ('jakh.document.revision', 'due_date', [('state', 'in', ['draft', 'submitted'])]),
    ('jakh.rfi', 'due_date', [('state', 'in', ['draft', 'submitted'])]),
    ('jakh.submittal', 'due_date', [('state', 'in', ['draft', 'submitted'])]),
    ('jakh.material.request', 'required_date', [('state', 'in', REQUEST_OPEN)]),
    ('jakh.purchase.request', 'required_date', [('state', 'in', REQUEST_OPEN)]),
    ('jakh.equipment.request', 'required_date', [('state', 'in', REQUEST_OPEN)]),
    # Quality and the workshop (29 December 2026). Work in hand moves with its start, so a unit cast yesterday stays
    # cast this week and a running operation does not collect weeks of time.
    ('jakh.quality.check', 'due_at', [('state', '=', 'waiting')]),
    ('jakh.quality.rejection', 'due_date', [('state', '!=', 'done')]),
    ('jakh.quality.gauge', 'calibrated_on', []),
    ('jakh.quality.gauge', 'valid_until', []),
    ('mrp.production', 'date_start', [('state', 'not in', ['done', 'cancel'])]),
    ('mrp.production', 'date_finished', [('state', 'not in', ['done', 'cancel'])]),
    ('mrp.production', 'date_deadline', [('state', 'not in', ['done', 'cancel'])]),
    ('mrp.workorder', 'date_start', [('state', 'not in', ['done', 'cancel'])]),
    ('mrp.workorder', 'date_finished', [('state', 'not in', ['done', 'cancel'])]),
    ('mrp.workcenter.productivity', 'date_start', [('date_end', '=', False)]),
    ('jakh.fabrication.custody', 'due_on', [('state', '=', 'out')]),
    ('jakh.fabrication.waste', 'permit_until', []),
    ('jakh.curing', 'cast_at', CURING_OPEN),
    ('jakh.curing', 'strip_from', CURING_OPEN),
    ('jakh.curing', 'cure_until', CURING_OPEN),
    ('jakh.curing', 'next_test', []),
    ('jakh.curing.test', 'due_at', [('curing_id.state', 'in', ['curing', 'failed'])]),
    ('jakh.curing.test', 'due_at', [('state', '=', 'waiting')]),
    ('jakh.curing.test', 'tested_at', [('curing_id.state', 'in', ['curing', 'failed'])]),
    ('jakh.curing.reading', 'at', [('curing_id.state', 'in', ['curing', 'failed'])]),
    ('jakh.steel.load', 'planned_on', [('state', 'in', ['draft', 'loading', 'left'])]),
    ('jakh.steel.load', 'left_on', [('state', '=', 'left')]),
)


def whole_weeks(anchor, today):
    """Days to move dates written for ``anchor`` so they read as of ``today``: whole weeks only."""
    return max((today - anchor).days, 0) // WEEK * WEEK


class DemoCalendar(models.AbstractModel):
    _name = 'jakh.demo.calendar'
    _description = 'Open demonstration dates kept current'

    @api.model
    def _today(self):
        return datetime.datetime.now(pytz.timezone(TIMEZONE)).date()

    @api.model
    def _state(self):
        return json.loads(self.env['ir.config_parameter'].sudo().get_str(PARAMETER) or '{}')

    @api.model
    def _open_items(self):
        """{(model, field): records} of the open items whose dates move."""
        items = {}
        for model, field_name, domain in OPEN_DATES:
            if model not in self.env:
                continue
            Model = self.env[model].sudo().with_context(active_test=True)
            field = Model._fields.get(field_name)
            if not field or not field.store or field.type not in ('date', 'datetime'):
                continue
            if any(term[0].split('.')[0] not in Model._fields for term in domain):
                continue
            key, records = (model, field_name), Model.search(domain + [(field_name, '!=', False)])
            items[key] = (items[key] | records) if key in items else records
        for model, spec in self._registered().items():
            if model not in self.env:
                continue
            Model = self.env[model].sudo().with_context(active_test=False)
            records = Model.browse(spec.get('ids') or []).exists()
            for field_name in spec.get('fields') or []:
                field = Model._fields.get(field_name)
                if not records or not field or not field.store or field.type not in ('date', 'datetime'):
                    continue
                key = (model, field_name)
                items[key] = (items[key] | records) if key in items else records
        return items

    @api.model
    def _registered(self):
        """{model: {'fields': [date fields], 'ids': [IDs]}}: the open records demo phases registered."""
        return json.loads(self.env['ir.config_parameter'].sudo().get_str(RECORDS) or '{}')

    @api.model
    def _register_records(self, records, field_names):
        """Register ``records``: their dates ``field_names`` move with the open items from now on. Idempotent."""
        registered = self._registered()
        entry = registered.setdefault(records._name, {'fields': [], 'ids': []})
        entry['fields'] = sorted(set(entry['fields']) | set(field_names))
        entry['ids'] = sorted(set(entry['ids']) | set(records.ids))
        self.env['ir.config_parameter'].sudo().set_str(RECORDS, json.dumps(registered, sort_keys=True))
        return registered

    @api.model
    def _move(self, days):
        """Move every open item's look-ahead date by ``days``. Returns the number of records per date."""
        counts = {}
        self.env.flush_all()
        for (model, field_name), records in self._open_items().items():
            if not records:
                continue
            Model = self.env[model]
            column = SQL.identifier(field_name)
            later = (SQL('%s + %s', column, days) if Model._fields[field_name].type == 'date'
                     else SQL('%s + make_interval(days => %s)', column, days))
            self.env.cr.execute(SQL('UPDATE %s SET %s = %s WHERE id = ANY(%s)', SQL.identifier(Model._table), column, later, records.ids))
            counts['%s.%s' % (model, field_name)] = len(records)
        self.env.invalidate_all()
        return counts

    @api.model
    def _keep_current(self, today=None):
        """Move the open dates by the whole weeks since the anchor and move the anchor with them."""
        params = self.env['ir.config_parameter'].sudo()
        if not params.get_bool(DEMONSTRATION):
            return {'rolled': False, 'reason': 'not a demonstration database'}
        state = self._state()
        if not state.get('anchor'):
            return {'rolled': False, 'reason': 'no anchor'}
        today = today or self._today()
        anchor = fields.Date.to_date(state['anchor'])
        days = whole_weeks(anchor, today)
        if not days:
            return {'rolled': False, 'anchor': str(anchor), 'days': 0}
        records = self._move(days)
        state = {**state, 'anchor': str(anchor + datetime.timedelta(days=days)),
                 'rolled_days': state.get('rolled_days', 0) + days, 'last_rolled_on': str(today)}
        params.set_str(PARAMETER, json.dumps(state, sort_keys=True))
        return {'rolled': True, 'days': days, 'anchor': state['anchor'], 'records': records}

    @api.model
    def _start(self, written_for, today=None):
        """First use: the open dates were written for the day ``written_for``. Record it as the anchor and
        bring the dates up to today (whole weeks). Refused when an anchor exists: the calendar moves only
        from its own anchor."""
        if self._state().get('anchor'):
            raise ValueError('The demonstration calendar already has an anchor')
        self.env['ir.config_parameter'].sudo().set_str(PARAMETER, json.dumps(
            {'anchor': str(fields.Date.to_date(written_for)), 'rolled_days': 0, 'started': str(today or self._today())}, sort_keys=True))
        return self._keep_current(today)

    @api.model
    def _after_restore(self):
        """The nightly reset's call, after the golden copy is back. Never raises: the accounts the reset
        restores matter more than the dates."""
        try:
            with self.env.cr.savepoint():
                return self._keep_current()
        except Exception as error:  # noqa: BLE001 - reported in the reset's result, never stops it
            _logger.exception('Demonstration dates were not moved')
            self.env.invalidate_all()
            return {'rolled': False, 'error': type(error).__name__}
