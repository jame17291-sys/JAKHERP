"""One posted invoice or credit note as Wafeq's e-invoice request. No Odoo import, no network.

The caller hands over plain values. ``build`` returns the request and a list of problems; with any problem the
request is None, so nothing half right can be sent. A problem is (code, line label or ''): the screen words live
with the caller, where they can be translated.

Two rules carry the weight:
- The provider works out the totals itself. They are worked out here the same way first and must equal the
  posted ones to the fils, or the document is refused.
- A minus line is never sent. An invoice made from a payment certificate goes out as one line with the amount payable
  now: the work less retention and the advance recovered (Ministry guidelines version 2.1, 10.4 scenario 5, 17.1.1 and
  17.2). Retention is invoiced when it is released, and the advance was invoiced when it was asked for. A deduction
  without VAT, such as delay damages, only lowers what the customer pays, so it stays off the e-invoice.
"""
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
import hashlib
import json
import re

CENT = Decimal('0.01')
# Odoo's state codes of the emirates, and the codes the UAE format uses.
EMIRATES = {'AZ': 'AUH', 'DU': 'DXB', 'SH': 'SHJ', 'AJ': 'AJM', 'UQ': 'UAQ', 'RK': 'RAK', 'FU': 'FUJ'}
REGISTRATION_TYPES = ('TL', 'CL', 'EID', 'PAS', 'CD')
CREDIT_REASONS = ('DL8.61.1.A', 'DL8.61.1.B', 'DL8.61.1.C', 'DL8.61.1.D', 'DL8.61.1.E')
EXEMPT_REASONS = ('DL8.46.1', 'DL8.46.2', 'DL8.46.3', 'DL8.46.4')
RATES = {'S': Decimal(5), 'Z': Decimal(0), 'E': Decimal(0), 'O': Decimal(0)}
CONTINUOUS_SUPPLY = '00001000'
TRN = re.compile(r'1[0-9]{12}03')
TIN = re.compile(r'1[0-9]{9}')


def dec(value):
    """A float as the number a person reads: 0.1 is 0.1, not 0.1000000000000000055."""
    return value if isinstance(value, Decimal) else Decimal(repr(value) if isinstance(value, float) else str(value or 0))


def cents(value):
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def number(value):
    value = value.normalize()
    return int(value) if value == value.to_integral_value() else float(value)


def text(value, limit):
    return ' '.join(str(value or '').split())[:limit]


def tin_of(party):
    """The 10-digit tax identification number: the first 10 digits of a TRN, or the one entered."""
    vat = re.sub(r'[\s-]', '', party.get('vat') or '')
    if TRN.fullmatch(vat):
        return vat[:10]
    tin = re.sub(r'\s', '', party.get('tin') or '')
    return tin if TIN.fullmatch(tin) else ''


def _customer(party, problems):
    def problem(code):
        problems.append((code, ''))
    if not party.get('is_company'):
        problem('customer_private')
    if party.get('country') != 'AE':
        problem('customer_abroad')
    vat = re.sub(r'[\s-]', '', party.get('vat') or '')
    if vat and not TRN.fullmatch(vat):
        problem('customer_trn')
    if party.get('tin') and not TIN.fullmatch(re.sub(r'\s', '', party['tin'])):
        problem('customer_tin')
    for key in ('name', 'street', 'city'):
        if not text(party.get(key), 10):
            problem('customer_' + key)
    emirate = EMIRATES.get(party.get('state') or '')
    if not emirate and party.get('country') == 'AE':
        problem('customer_emirate')
    result = {'name': text(party.get('name'), 512),
              'address': {'street': text(party.get('street'), 256), 'city': text(party.get('city'), 128), 'country': 'AE',
                          'country_subentity': emirate}}
    tin = tin_of(party)
    if tin:
        result['id'] = '0235:' + tin
    if TRN.fullmatch(vat):
        result['vat_number'] = vat
    kind, registration = party.get('registration_type'), text(party.get('registration_number'), 128)
    if registration and kind in REGISTRATION_TYPES:
        legal = {'type': kind, 'id': registration}
        if kind == 'TL':
            if text(party.get('registration_authority'), 256):
                legal['authority'] = text(party['registration_authority'], 256)
            else:
                problem('customer_authority')
        elif kind == 'PAS':
            if re.fullmatch('[A-Z]{2}', party.get('registration_country') or ''):
                legal['issuing_country'] = party['registration_country']
            else:
                problem('customer_passport_country')
        result['legal_registration'] = legal
    if not (tin or registration and kind in REGISTRATION_TYPES):
        problem('customer_identity')
    return result


def _line(line, label, problems):
    quantity, price, discount = dec(line.get('quantity')), dec(line.get('unit_price')), dec(line.get('discount'))
    if quantity * price < 0:
        problems.append(('minus_line', label))
        return None
    if quantity == 0 or price == 0:
        problems.append(('empty_line', label))
        return None
    if not 0 <= discount < 100:
        problems.append(('discount', label))
        return None
    quantity, price = abs(quantity), abs(price)
    category = line.get('tax_category') or ''
    if category not in RATES or dec(line.get('tax_percent')) != RATES[category]:
        problems.append(('tax', label))
        return None
    if not text(line.get('description'), 10):
        problems.append(('description', label))
        return None
    result = {'description': text(line['description'], 1024), 'quantity': number(quantity), 'unit_price': number(price),
              'unit_code': text(line.get('unit_code'), 8) or 'C62', 'tax_category': category,
              'tax_percent': number(RATES[category])}
    if category == 'E':
        if line.get('exempt_reason') not in EXEMPT_REASONS:
            problems.append(('exempt_reason', label))
        result['tax_exemption_reason_code'] = line.get('exempt_reason')
    amount = quantity * price
    if discount:
        off = cents(amount * discount / 100)
        if off:
            result['discounts'] = [{'amount': number(off), 'reason': 'Discount'}]
        amount -= off
    return result, category, cents(amount)


def _payable(lines, label, problems):
    """(one line with the amount payable, deductions left out) of a certificate's lines. Each line has a ``role``:
    work, held (retention or advance recovered) or deduction."""
    def problem(code, line=None):
        problems.append((code, text(line.get('description'), 60) if line else ''))

    def vat(line):
        return line.get('tax_category') or '', dec(line.get('tax_percent')), line.get('exempt_reason') or ''
    work = [line for line in lines if line.get('role') == 'work']
    if len(work) != 1:
        problem('certificate_lines')
        return [], Decimal(0)
    payable, left_out = dec(work[0].get('quantity')) * dec(work[0].get('unit_price')), Decimal(0)
    for line in lines:
        amount = dec(line.get('quantity')) * dec(line.get('unit_price'))
        if line.get('role') == 'held':
            if vat(line) != vat(work[0]):
                problem('held_vat', line)
            payable += amount
        elif line.get('role') == 'deduction':
            if not line.get('untaxed'):
                problem('deduction_vat', line)
            left_out -= amount
        elif line is not work[0]:
            problem('minus_line' if amount < 0 else 'certificate_lines', line)
    if payable <= 0:
        problem('nothing_payable')
    return [{**work[0], 'description': label, 'quantity': 1, 'unit_price': payable, 'discount': 0}], left_out


def build(document):
    """(request, problems) of a plain invoice or credit note. ``certificate`` names the payment certificate it is for;
    ``release`` marks a retention release; ``advances`` are the advance invoices that a certificate recovers from."""
    problems = []

    def problem(code):
        problems.append((code, ''))
    credit = document.get('kind') == 'credit_note'
    if not credit and document.get('kind') != 'invoice':
        raise ValueError('Unknown document kind')
    if not TRN.fullmatch(re.sub(r'[\s-]', '', document.get('seller_vat') or '')):
        problem('seller_trn')
    for key in ('number', 'source_id'):
        if not document.get(key) or len(document[key]) > 64:
            problem(key)
    if not isinstance(document.get('issue_date'), date):
        problem('issue_date')
    customer = _customer(document.get('customer') or {}, problems)
    lines, groups, count, plain, left_out = [], {}, 0, document.get('lines') or [], Decimal(0)
    if document.get('certificate') and plain:
        plain, left_out = _payable(plain, 'Progress payment under certificate ' + document['certificate'], problems)
        if any(code in ('certificate_lines', 'nothing_payable', 'minus_line') for code, _label in problems):
            return None, problems
    if document.get('release') and any(line.get('untaxed') for line in plain):
        problem('release_without_vat')
        return None, problems
    for count, line in enumerate(plain, 1):
        if found := _line(line, text(line.get('description'), 60) or str(count), problems):
            value, category, amount = found
            lines.append(value)
            groups[category] = groups.get(category, Decimal(0)) + amount
    if not count:
        problem('no_lines')
    if count > 1000:
        problem('too_many_lines')
    if not problems:
        net = sum(groups.values(), Decimal(0))
        tax = sum((cents(amount * RATES[category] / 100) for category, amount in groups.items()), Decimal(0))
        posted = [cents(dec(document.get(key)) + extra) for key, extra in (('net', left_out), ('tax', 0), ('total', left_out))]
        if posted != [net, tax, net + tax]:
            problem('totals')
    request = {'issue_date': str(document.get('issue_date')), 'source_id': document.get('source_id'), 'customer': customer,
               'line_items': lines, 'currency': document.get('currency')}
    if document.get('currency') != 'AED':
        rate = dec(document.get('rate')).quantize(Decimal('0.000001'), rounding=ROUND_HALF_UP)
        if rate <= 0 or not re.fullmatch('[A-Z]{3}', document.get('currency') or ''):
            problem('currency')
        request['currency_exchange_rate'] = format(rate.normalize(), 'f')
    if document.get('continuous_supply'):
        request['transaction_type_code'] = CONTINUOUS_SUPPLY
    if text(document.get('buyer_reference'), 128):
        request['buyer_reference'] = text(document['buyer_reference'], 128)
    if text(document.get('contract_reference'), 200):
        request['contract_reference'] = text(document['contract_reference'], 200)
    if credit:
        request['credit_note_number'] = document.get('number')
        if document.get('reason') not in CREDIT_REASONS:
            problem('credit_reason')
        request['credit_note_reason_code'] = document.get('reason')
        original = document.get('original') or {}
        if original.get('document_id'):
            request.update(previous_invoice_source='ap', previous_document_id=original['document_id'])
        elif original.get('number'):
            request.update(previous_invoice_source='external', previous_invoice_number=text(original['number'], 64))
            if original.get('issue_date'):
                request['previous_invoice_issue_date'] = str(original['issue_date'])
        else:
            problem('credit_original')
    else:
        request['invoice_number'] = document.get('number')
        if not isinstance(document.get('due_date'), date):
            problem('due_date')
        request['due_date'] = str(document.get('due_date'))
        if document.get('advances'):
            request['preceding_invoices'] = [{'invoice_number': text(row['number'], 64), 'issue_date': str(row['issue_date'])}
                                             for row in document['advances'][:100]]
        elif document.get('advance_recovered'):
            problem('advance_invoice')
    return (None if problems else request), problems


def canonical(request):
    """The exact bytes that are sent and kept."""
    return json.dumps(request, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def fingerprint(body):
    return hashlib.sha256(body).hexdigest()
