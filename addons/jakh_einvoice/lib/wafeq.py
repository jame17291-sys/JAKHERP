"""Wafeq's UAE e-invoicing service over HTTPS. No Odoo import.

Written from Wafeq's public developer guide as read on 1 January 2027. Every answer becomes one ``Answer``,
so the caller never looks at a status code:

  accepted   the provider has the document; ``document_id`` names it. It may still fail on the way to the buyer.
  refused    nothing was accepted. Correct the invoice, then send it as a new attempt with a new key.
  retry      no lasting answer (time-out, busy, lookup down). Send the same bytes with the same key again.
  reconcile  the provider may hold the document. Look for it before anything else is sent.
  setup      the key, the permission or the subscription stops every document. Nothing is wrong with this one.

Resending the same bytes with the same key is always safe: the provider answers from its record of that key.
Only the test system can be reached: a live key is refused before any connection is opened.
"""
from collections import namedtuple
import json
import re

BASE_URL = 'https://api.wafeq.com/ae/v1'
TEST_KEY = re.compile(r'pk_test_[\x21-\x7e]{8,200}')
LIVE_PREFIX = 'pk_live_'
TIMEOUT = (5, 30)
MAX_ANSWER = 2 * 1024 * 1024
PATHS = {'invoice': '/invoices', 'credit_note': '/credit-notes'}
ACCEPTED = ('delivered', 'queued', 'reporting_only', 'failed')
SETUP_CODES = ('subscription_required', 'wallet_insufficient_funds', 'grant_not_active', 'insufficient_scope', 'incomplete_profile',
               'missing_supplier')
RECONCILE_CODES = ('idempotency_unconfirmed', 'document_already_submitted', 'idempotency_key_reused')
RETRY_CODES = ('smp_unavailable', 'billing_status_unavailable', 'idempotency_unavailable', 'queued_delivery_unavailable',
               'reporting_only_unavailable', 'idempotency_in_progress')

Answer = namedtuple('Answer', 'kind code message document_id data')


class KeyRefused(ValueError):
    """The key is not one of the test system's."""


def check_key(key):
    if not isinstance(key, str) or not TEST_KEY.fullmatch(key):
        raise KeyRefused('live' if isinstance(key, str) and key.startswith(LIVE_PREFIX) else 'format')
    return key


def _answer(kind, code='', message='', document_id='', data=None):
    return Answer(kind, str(code or '')[:80], ' '.join(str(message or '').split())[:500], document_id or '', data or {})


def read_submission(status, body):
    """The Answer to a submission, or to a lookup of its receipt."""
    data = body if isinstance(body, dict) else {}
    detail = data.get('detail')
    code = detail.get('code', '') if isinstance(detail, dict) else ''
    message = detail.get('message', '') if isinstance(detail, dict) else detail if isinstance(detail, str) else ''
    if status in (200, 202):
        state = data.get('status') or ''
        if state in ACCEPTED and data.get('document_id'):
            return _answer('accepted', state, data.get('error'), data['document_id'], data)
        if state in RETRY_CODES:
            return _answer('retry', state, data.get('error'))
        if state in SETUP_CODES:
            return _answer('setup', state, data.get('error'))
        if data.get('success') is False and state and state not in ACCEPTED:
            rules = [' '.join(filter(None, (str(row.get('code') or ''), str(row.get('message') or ''))))
                     for row in data.get('validation_errors') or [] if isinstance(row, dict)]
            return _answer('refused', state, '; '.join(rules) or data.get('error'), data=data)
        return _answer('reconcile', 'unreadable_answer')
    if code in RETRY_CODES or status in (408, 425, 429) or status >= 500 or 300 <= status < 400:
        return _answer('retry', code or 'http_%d' % status, message)
    if code in RECONCILE_CODES:
        return _answer('reconcile', code, message)
    if status in (401, 402, 403) or code in SETUP_CODES:
        return _answer('setup', code or 'http_%d' % status, message)
    if status == 422 and isinstance(detail, list):
        rows = ['%s: %s' % ('.'.join(str(part) for part in row.get('loc') or []), row.get('msg')) for row in detail if isinstance(row, dict)]
        return _answer('refused', 'request_fields', '; '.join(rows[:10]))
    if status == 409:
        return _answer('reconcile', code or 'http_409', message)
    return _answer('refused', code or 'http_%d' % status, message)


class Wafeq:
    """``session`` is a requests.Session, or anything with its ``request`` method."""

    def __init__(self, key, taxpayer_id, grant_id='', session=None, base_url=BASE_URL):
        self._key = check_key(key)
        if not re.fullmatch(r'txpay_[A-Za-z0-9_-]{1,120}', taxpayer_id or ''):
            raise ValueError('taxpayer')
        if grant_id and not re.fullmatch(r'tgr_[A-Za-z0-9_-]{1,120}', grant_id):
            raise ValueError('grant')
        self._taxpayer, self._grant, self._base = taxpayer_id, grant_id, base_url
        if session is None:
            import requests
            session = requests.Session()
        self._session = session

    def __repr__(self):
        return 'Wafeq(test)'

    def _call(self, method, path, body=None, key='', params=None, wait=False):
        """(status, decoded body); status 0 when there was no answer at all."""
        headers = {'Authorization': 'Api-Key ' + self._key, 'x-ae-taxpayer-id': self._taxpayer, 'Accept': 'application/json'}
        if self._grant:
            headers['x-ae-grant-id'] = self._grant
        if key:
            headers['Idempotency-Key'] = key
        if body is not None:
            headers['Content-Type'] = 'application/json'
        if wait:
            headers['Prefer'] = 'respond-async'
        try:
            reply = self._session.request(method, self._base + path, data=body, headers=headers, params=params, timeout=TIMEOUT,
                                          allow_redirects=False, stream=True)
            try:
                content = reply.raw.read(MAX_ANSWER + 1, decode_content=True)
            finally:
                reply.close()
        except Exception:       # noqa: BLE001 - whatever broke, the outcome is the same: no answer. Never log the request.
            return 0, None
        if len(content) > MAX_ANSWER:
            return reply.status_code, None
        try:
            return reply.status_code, json.loads(content or b'null')
        except ValueError:
            return reply.status_code, None

    def check(self, kind, body):
        """Ask the provider to check a document. Nothing is kept, delivered or reported."""
        status, data = self._call('POST', PATHS[kind] + '/validate', body)
        if not status:
            return _answer('retry', 'no_answer')
        if status == 200 and isinstance(data, dict) and isinstance(data.get('valid'), bool):
            rows = [' '.join(filter(None, (str(row.get('code') or ''), str(row.get('message') or ''))))
                    for row in data.get('errors') or [] if isinstance(row, dict)]
            return _answer('accepted' if data['valid'] else 'refused', data.get('route'), '; '.join(rows), data=data)
        return read_submission(status, data) if status != 200 else _answer('retry', 'unreadable_answer')

    def submit(self, kind, body, key):
        status, data = self._call('POST', PATHS[kind], body, key=key, wait=True)
        return read_submission(status, data) if status else _answer('retry', 'no_answer')

    def receipt(self, key):
        """What the provider recorded for a key. Sends no document."""
        status, data = self._call('GET', '/submissions/receipt', key=key)
        if not status:
            return _answer('retry', 'no_answer')
        if status == 404:
            return _answer('retry', 'no_receipt')
        return read_submission(status, data)

    def find(self, kind, source_id, issue_date):
        """Look for a document by our own reference among those of its date. (found Answer or None, whether the whole
        list was read): only a whole list proves that a document is not there."""
        offset = 0
        while offset < 10000:
            status, data = self._call('GET', PATHS[kind], params={'direction': 'outbound', 'date_from': issue_date,
                                                                 'date_to': issue_date, 'limit': 200, 'offset': offset})
            if status != 200 or not isinstance(data, dict) or not isinstance(data.get('items'), list):
                return None, False
            for row in data['items']:
                if isinstance(row, dict) and row.get('source_id') == source_id and row.get('id'):
                    return _answer('accepted', row.get('status'), '', row['id'], row), True
            offset += 200
            if offset >= int(data.get('total') or 0):
                return None, True
        return None, False

    def status(self, document_id):
        """(delivery status, tax authority status, reason), or None without an answer."""
        if not re.fullmatch(r'[A-Za-z0-9_-]{1,80}', document_id or ''):
            raise ValueError('document')
        status, data = self._call('GET', '/invoices/' + document_id)
        if status != 200 or not isinstance(data, dict) or data.get('id') != document_id:
            return None
        return (str(data.get('delivery_status') or '')[:40], str(data.get('tdd_status') or '')[:40],
                ' '.join(filter(None, (data.get('delivery_reason_code'), data.get('delivery_reason_text'))))[:500])
