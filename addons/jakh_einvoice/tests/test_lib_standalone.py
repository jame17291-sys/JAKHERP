"""The mapping and the provider connection, without Odoo: a made-up Wafeq answers on this computer over real HTTP.

Every name, number and key here is made up. Nothing leaves the computer.
"""
from contextlib import contextmanager
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import importlib.util
import json
from pathlib import Path
import threading
import unittest
from urllib.parse import parse_qs, urlsplit

LIB = Path(__file__).resolve().parents[1] / 'lib'


def load(name):
    spec = importlib.util.spec_from_file_location('jakh_einvoice_lib_' + name, LIB / (name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


D, W = load('document'), load('wafeq')
KEY = 'pk_test_' + 'x' * 24


def customer(**values):
    return {'is_company': True, 'name': 'Sample Developments LLC', 'vat': '100000000100003', 'street': 'Sample Street 1',
            'city': 'Dubai', 'state': 'DU', 'country': 'AE', **values}


def invoice(**values):
    return {'kind': 'invoice', 'number': 'INV/2027/00001', 'source_id': 'sample-1', 'issue_date': date(2027, 1, 1),
            'due_date': date(2027, 1, 31), 'currency': 'AED', 'seller_vat': '100000000200003', 'customer': customer(),
            'lines': [{'description': 'Blockwork', 'quantity': 3.0, 'unit_price': 125.5, 'discount': 0.0, 'unit_code': 'MTK',
                       'tax_category': 'S', 'tax_percent': 5.0}],
            'net': 376.5, 'tax': 18.83, 'total': 395.33, **values}


def line(**values):
    return {**invoice()['lines'][0], **values}


class Mapping(unittest.TestCase):
    def codes(self, **values):
        request, problems = D.build(invoice(**values))
        self.assertEqual(request is None, bool(problems))
        return [code for code, _label in problems]

    def test_a_plain_invoice(self):
        request, problems = D.build(invoice())
        self.assertEqual(problems, [])
        self.assertEqual(request['customer']['id'], '0235:1000000001')
        self.assertEqual(request['customer']['address']['country_subentity'], 'DXB')
        self.assertEqual(request['line_items'], [{'description': 'Blockwork', 'quantity': 3, 'unit_price': 125.5, 'unit_code': 'MTK',
                                                  'tax_category': 'S', 'tax_percent': 5}])
        self.assertEqual((request['issue_date'], request['due_date']), ('2027-01-01', '2027-01-31'))
        for name in ('paid_amount', 'prepaid_amount', 'currency_exchange_rate', 'transaction_type_code'):
            self.assertNotIn(name, request)

    def test_half_a_fils_rounds_up_and_a_wrong_total_is_refused(self):
        self.assertEqual(self.codes(), [])
        self.assertEqual(self.codes(tax=18.82, total=395.32), ['totals'])

    def test_discount_and_mixed_vat(self):
        lines = [line(quantity=2, unit_price=99.99, discount=12.5), line(unit_price=10, quantity=1, tax_category='Z', tax_percent=0)]
        request, problems = D.build(invoice(lines=lines, net=184.98, tax=8.75, total=193.73))
        self.assertEqual(problems, [])
        self.assertEqual(request['line_items'][0]['discounts'], [{'amount': 25, 'reason': 'Discount'}])

    def test_minus_lines_and_certificates_wait(self):
        minus = [line(), line(description='Retention control', quantity=1, unit_price=-37.65)]
        self.assertEqual(self.codes(lines=minus), ['minus_line'])
        self.assertEqual(D.build(invoice(lines=minus))[1], [('minus_line', 'Retention control')])
        self.assertEqual(self.codes(waits_for_method=True), ['certificate_method'])

    def test_a_minus_price_with_a_minus_quantity_is_positive(self):
        self.assertEqual(self.codes(lines=[line(quantity=-3, unit_price=-125.5)]), [])

    def test_what_is_missing_is_named(self):
        for values, code in (({'name': ''}, 'customer_name'), ({'street': ''}, 'customer_street'), ({'city': ' '}, 'customer_city'),
                             ({'state': ''}, 'customer_emirate'), ({'vat': '12'}, 'customer_trn'), ({'is_company': False}, 'customer_private'),
                             ({'tin': '12'}, 'customer_tin'), ({'vat': ''}, 'customer_identity')):
            with self.subTest(code=code):
                self.assertIn(code, self.codes(customer=customer(**values)))
        self.assertIn('customer_abroad', self.codes(customer=customer(country='SA')))
        self.assertEqual(self.codes(seller_vat=''), ['seller_trn'])
        self.assertEqual(self.codes(lines=[]), ['no_lines'])
        self.assertEqual(self.codes(due_date=False), ['due_date'])

    def test_a_customer_without_vat_is_named_by_its_licence(self):
        licence = {'vat': '', 'registration_type': 'TL', 'registration_number': 'CN-1'}
        self.assertEqual(self.codes(customer=customer(**licence)), ['customer_authority'])
        request, _problems = D.build(invoice(customer=customer(**licence, registration_authority='Sample Authority')))
        self.assertEqual(request['customer']['legal_registration'], {'type': 'TL', 'id': 'CN-1', 'authority': 'Sample Authority'})
        self.assertNotIn('id', request['customer'])

    def test_vat_is_never_guessed(self):
        for values in ({'tax_category': ''}, {'tax_percent': 0}, {'tax_category': 'Z'}, {'tax_category': 'AE', 'tax_percent': 0}):
            with self.subTest(**values):
                self.assertEqual(self.codes(lines=[line(**values)]), ['tax'])
        self.assertIn('exempt_reason', self.codes(lines=[line(tax_category='E', tax_percent=0)]))

    def test_credit_note(self):
        note = {'kind': 'credit_note', 'number': 'RINV/1', 'due_date': None}
        self.assertEqual(self.codes(**note), ['credit_reason', 'credit_original'])
        request, problems = D.build(invoice(**note, reason='DL8.61.1.C', original={'document_id': 'inv_1', 'number': 'INV/1'}))
        self.assertEqual(problems, [])
        self.assertEqual((request['previous_invoice_source'], request['previous_document_id']), ('ap', 'inv_1'))
        self.assertNotIn('previous_invoice_number', request)
        self.assertNotIn('due_date', request)
        request, _problems = D.build(invoice(**note, reason='DL8.61.1.C', original={'number': 'INV/1', 'issue_date': date(2026, 12, 1)}))
        self.assertEqual((request['previous_invoice_source'], request['previous_invoice_number'], request['previous_invoice_issue_date']),
                         ('external', 'INV/1', '2026-12-01'))

    def test_foreign_currency_states_its_rate(self):
        request, problems = D.build(invoice(currency='USD', rate=3.6725))
        self.assertEqual((problems, request['currency_exchange_rate']), ([], '3.6725'))
        self.assertEqual(self.codes(currency='USD', rate=0), ['currency'])

    def test_the_kept_bytes_do_not_depend_on_order(self):
        request, _problems = D.build(invoice())
        self.assertEqual(D.canonical(request), D.canonical(dict(reversed(request.items()))))
        self.assertEqual(len(D.fingerprint(D.canonical(request))), 64)


class FakeWafeq(BaseHTTPRequestHandler):
    """The part of the developer guide JAKH relies on: the same key gives the same answer, a key with other bytes is
    refused, an invoice number is used once."""
    protocol_version = 'HTTP/1.1'

    def log_message(self, *_args):
        pass

    def answer(self, status, body, **headers):
        content = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(status)
        self.send_header('Content-Length', str(len(content)))
        for name, value in headers.items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(content)

    def do_GET(self):
        store, url = self.server.store, urlsplit(self.path)
        store['seen'].append((self.command, url.path, dict(self.headers)))
        if store['script']:
            return self.answer(*store['script'].pop(0))
        if url.path == '/submissions/receipt':
            found = store['receipts'].get(self.headers['Idempotency-Key'])
            return self.answer(*(found[1:] if found else (404, {'detail': 'None'})))
        if url.path == '/invoices':
            query = parse_qs(url.query)
            rows = [row for row in store['documents'].values() if query['date_from'][0] <= row['issue_date'] <= query['date_to'][0]]
            offset = int(query['offset'][0])
            return self.answer(200, {'items': rows[offset:offset + int(query['limit'][0])], 'total': len(rows)})
        found = store['documents'].get(url.path.rsplit('/', 1)[1])
        return self.answer(200, found) if found else self.answer(404, {'detail': 'Not found'})

    def do_POST(self):
        store = self.server.store
        body = self.rfile.read(int(self.headers['Content-Length']))
        store['seen'].append((self.command, self.path, dict(self.headers)))
        if store['script']:
            return self.answer(*store['script'].pop(0))
        data, key = json.loads(body), self.headers['Idempotency-Key']
        if self.path.endswith('/validate'):
            return self.answer(200, {'valid': True, 'route': 'delivery', 'errors': []})
        if key in store['receipts']:
            kept = store['receipts'][key]
            return self.answer(*kept[1:]) if kept[0] == body else self.answer(409, {'detail': {'code': 'idempotency_key_reused'}})
        number = data.get('invoice_number') or data.get('credit_note_number')
        if number in store['numbers']:
            reply = (200, {'success': False, 'status': 'duplicate_number', 'error': 'Number already used'})
        else:
            document = 'inv_%020d' % (len(store['documents']) + 1)
            store['numbers'].add(number)
            store['documents'][document] = {'id': document, 'source_id': data['source_id'], 'issue_date': data['issue_date'],
                                            'status': 'delivered', 'delivery_status': 'delivered_confirmed', 'tdd_status': 'not_reported'}
            reply = (202, {'success': True, 'status': 'queued', 'document_id': document})
        store['receipts'][key] = (body, *reply)
        if store['drop']:           # the document was taken, the answer never arrived
            store['drop'] -= 1
            self.close_connection = True
            return self.connection.close()
        return self.answer(*reply)


@contextmanager
def fake():
    server = ThreadingHTTPServer(('127.0.0.1', 0), FakeWafeq)
    server.store = {'seen': [], 'script': [], 'receipts': {}, 'documents': {}, 'numbers': set(), 'drop': 0}
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        yield server.store, W.Wafeq(KEY, 'txpay_sample', 'tgr_sample', base_url='http://127.0.0.1:%d' % server.server_port)
    finally:
        server.shutdown()
        server.server_close()


class Connection(unittest.TestCase):
    body = D.canonical(D.build(invoice())[0])

    def test_only_a_test_key_is_accepted_and_it_is_never_shown(self):
        for key in ('pk_live_' + 'x' * 24, '', None, 'pk_test_short', KEY + '\n'):
            with self.subTest(key=key), self.assertRaises(W.KeyRefused):
                W.Wafeq(key, 'txpay_sample')
        self.assertNotIn(KEY, repr(W.Wafeq(KEY, 'txpay_sample')))

    def test_sent_once_with_its_key(self):
        with fake() as (store, wafeq):
            first, again = wafeq.submit('invoice', self.body, 'k1'), wafeq.submit('invoice', self.body, 'k1')
            self.assertEqual((first.kind, first.code), ('accepted', 'queued'))
            self.assertEqual(first.document_id, again.document_id)
            self.assertEqual(len(store['documents']), 1)
            headers = store['seen'][0][2]
            self.assertEqual((headers['Authorization'], headers['x-ae-taxpayer-id'], headers['x-ae-grant-id'], headers['Prefer']),
                             ('Api-Key ' + KEY, 'txpay_sample', 'tgr_sample', 'respond-async'))

    def test_a_lost_answer_does_not_send_twice(self):
        with fake() as (store, wafeq):
            store['drop'] = 1
            self.assertEqual(wafeq.submit('invoice', self.body, 'k1').kind, 'retry')
            self.assertEqual(wafeq.receipt('k1').kind, 'accepted')
            self.assertEqual(wafeq.submit('invoice', self.body, 'k1').kind, 'accepted')
            self.assertEqual(len(store['documents']), 1)

    def test_other_bytes_under_the_same_key_are_looked_into(self):
        with fake() as (_store, wafeq):
            wafeq.submit('invoice', self.body, 'k1')
            other = D.canonical(D.build(invoice(number='INV/2'))[0])
            self.assertEqual(wafeq.submit('invoice', other, 'k1')[:2], ('reconcile', 'idempotency_key_reused'))

    def test_a_used_number_is_refused(self):
        with fake() as (_store, wafeq):
            wafeq.submit('invoice', self.body, 'k1')
            self.assertEqual(wafeq.submit('invoice', self.body, 'k2')[:2], ('refused', 'duplicate_number'))

    def test_every_answer_has_one_meaning(self):
        cases = (
            (200, {'success': False, 'status': 'validation_failed', 'validation_errors': [{'code': 'SCH:x', 'message': 'm'}]}, 'refused'),
            (200, {'success': False, 'status': 'smp_unavailable'}, 'retry'), (200, {'success': False, 'status': 'incomplete_profile'}, 'setup'),
            (200, {'success': False, 'status': 'failed', 'document_id': 'inv_9', 'error': 'e'}, 'accepted'),
            (200, {'success': True}, 'reconcile'), (200, b'<html>', 'reconcile'), (202, [], 'reconcile'),
            (401, {'detail': 'no'}, 'setup'), (402, {'detail': {'code': 'subscription_required'}}, 'setup'),
            (403, {'detail': {'code': 'grant_not_active'}}, 'setup'), (409, {'detail': {'code': 'idempotency_in_progress'}}, 'retry'),
            (409, {'detail': {'code': 'idempotency_unconfirmed'}}, 'reconcile'), (409, {}, 'reconcile'),
            (422, {'detail': [{'loc': ['body', 'customer'], 'msg': 'bad', 'type': 't'}]}, 'refused'),
            (422, {'detail': {'code': 'document_type_mismatch'}}, 'refused'), (429, {'error': 'Rate limit exceeded'}, 'retry'),
            (500, b'', 'retry'), (503, {'detail': {'code': 'billing_status_unavailable'}}, 'retry'))
        with fake() as (store, wafeq):
            for status, body, kind in cases:
                with self.subTest(status=status, body=body):
                    store['script'] = [(status, body)]
                    self.assertEqual(wafeq.submit('invoice', self.body, 'k').kind, kind)

    def test_a_redirect_is_not_followed(self):
        with fake() as (store, wafeq):
            store['script'] = [(302, {})]
            self.assertEqual(wafeq.submit('invoice', self.body, 'k')[:2], ('retry', 'http_302'))
            self.assertEqual(len(store['seen']), 1)

    def test_check_keeps_nothing(self):
        with fake() as (store, wafeq):
            self.assertEqual(wafeq.check('invoice', self.body)[:2], ('accepted', 'delivery'))
            self.assertFalse(store['documents'])
            store['script'] = [(200, {'valid': False, 'errors': [{'code': 'SCH:ibr-1', 'message': 'wrong'}]})]
            self.assertEqual(wafeq.check('invoice', self.body).message, 'SCH:ibr-1 wrong')

    def test_find_and_status(self):
        with fake() as (store, wafeq):
            document = wafeq.submit('invoice', self.body, 'k1').document_id
            self.assertEqual(wafeq.find('invoice', 'sample-1', '2027-01-01')[0].document_id, document)
            self.assertEqual(wafeq.find('invoice', 'sample-2', '2027-01-01'), (None, True))
            store['script'] = [(500, {})]
            self.assertEqual(wafeq.find('invoice', 'sample-1', '2027-01-01'), (None, False))
            self.assertEqual(wafeq.status(document), ('delivered_confirmed', 'not_reported', ''))
            store['script'] = [(503, {})]
            self.assertIsNone(wafeq.status(document))

    def test_no_connection_is_a_retry(self):
        nowhere = W.Wafeq(KEY, 'txpay_sample', base_url='http://127.0.0.1:1')
        self.assertEqual(nowhere.submit('invoice', self.body, 'k')[:2], ('retry', 'no_answer'))


if __name__ == '__main__':
    unittest.main()
