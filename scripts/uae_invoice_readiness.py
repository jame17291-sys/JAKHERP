"""Offline screening of a normalized, domestic, standard-rated AED example.

Internal readiness profile only. No provider, XML, network or persistence.
MoF mandatory fields v1.1 §4.1. Unsupported cases require manual review.
"""
import hashlib
import json
import re
from datetime import date
from decimal import Decimal, ROUND_HALF_UP, localcontext

HEADER = 'number issued type currency flags due process specification payment'
PARTY = 'name endpoint scheme tax_id tax_scheme street city subdivision country'
TOTALS = 'line_sum net tax total due_amount'
BREAKDOWN = 'taxable tax category rate'
LINE = 'id qty unit net price gross_price base_qty category rate vat_aed total_aed name description'


def screen(document, previous=None):
    """Return field paths only. previous maps scoped document keys to SHA-256."""
    problems = []
    def fields(obj, keys, prefix=''):
        if not isinstance(obj, dict):
            problems.append(prefix.rstrip('.') or 'document')
            return {}
        for key in keys.split():
            if not isinstance(obj.get(key), str) or not obj[key].strip():
                problems.append(prefix + key)
        return obj

    def money(n):
        return n.quantize(Decimal('.01'), rounding=ROUND_HALF_UP)

    def number(obj, key, path='', places=2):
        v = obj.get(key)
        if not isinstance(v,str) or not re.fullmatch(r'[0-9]{1,14}(?:\.[0-9]{1,%d})?' % places, v):
            problems.append(path + key)
            return Decimal(0)
        return Decimal(v)

    def same(obj, key, expected, path=''):
        if number(obj, key, path) != expected:
            problems.append(path + key)

    d = fields(document, HEADER + ' ' + TOTALS)
    if d.get('currency') != 'AED' or d.get('flags') != '00000000':
        problems.append('scope.currency_or_flags')
    if d.get('type') == '381':
        fields(d,'original_number reason')
        if d.get('original_number') == d.get('number'):
            problems.append('original_number')
    elif d.get('type') != '380':
        problems.append('scope.type')
    try:
        if date.fromisoformat(d['due']) < date.fromisoformat(d['issued']):
            problems.append('due')
    except (KeyError,ValueError,TypeError):
        problems.append('dates')
    for who in ('seller','buyer'):
        party = fields(d.get(who), PARTY + (' registration registration_type' if who=='seller' else ''), who+'.')
        if party.get('country') != 'AE' or party.get('tax_scheme') != 'VAT':
            problems.append(who+'.scope')
        if not re.fullmatch('[0-9]{15}', str(party.get('tax_id',''))):
            problems.append(who+'.tax_id')
    group = fields(d.get('breakdown'), BREAKDOWN, 'breakdown.')
    lines = d.get('lines')
    if not isinstance(lines,list) or not lines:
        problems.append('lines')
        lines = []
    ids = set()
    net = tax = Decimal(0)
    with localcontext() as ctx:
        ctx.prec = 64
        for i, row in enumerate(lines):
            path = 'lines[%d].' % i
            row = fields(row, LINE, path)
            name = str(row.get('id','')).strip()
            if name in ids:
                problems.append(path+'id')
            ids.add(name)
            qty, price, base = (number(row,k,path,6) for k in ('qty','price','base_qty'))
            if not base or not qty or number(row,'gross_price',path,6) != price:
                problems.append(path+'scope.quantity_or_discount')
                continue
            if row.get('category') != 'S' or number(row,'rate',path) != 5:
                problems.append(path+'scope.tax')
            value = money(qty * price / base)
            vat = money(value * Decimal('.05'))
            same(row,'net',value,path)
            same(row,'vat_aed',vat,path)
            same(row,'total_aed',value+vat,path)
            net += value
            tax += vat
        if group.get('category') != 'S' or number(group,'rate','breakdown.') != 5:
            problems.append('breakdown.scope.tax')
        if money(net * Decimal('.05')) != tax:
            problems.append('scope.rounding_review')
        same(group,'taxable',net,'breakdown.')
        same(group,'tax',tax,'breakdown.')
        for key, amount in zip(TOTALS.split(), (net,net,tax,net+tax,net+tax)):
            same(d,key,amount)
    if problems:
        return {'issues':sorted(set(problems))}
    key = hashlib.sha256(json.dumps([d['seller']['tax_id'],d['type'],d['number'].strip()]).encode()).hexdigest()
    digest = hashlib.sha256(json.dumps(d,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
    if previous is not None and key in previous:
        problems.append('duplicate' if previous[key] == digest else 'conflicting_revision')
    return {'issues':problems,'key':key,'digest':digest}
