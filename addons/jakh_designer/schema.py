"""Bounded declarative form extensions; no expressions or executable user input.

This module deliberately has no Odoo imports so the trust boundary can also be
tested without a running database. XML is always generated with an XML writer.
"""
from datetime import date
import json
import math
import re
from xml.etree import ElementTree as ET

FIELD_TYPES = frozenset({'char', 'text', 'boolean', 'integer', 'float', 'date', 'datetime',
                         'selection', 'many2one', 'monetary'})
VISIBILITY = {'internal': 'base.group_user', 'financial': 'jakh_core.group_financial'}
IDENTIFIER = re.compile(r'^[a-z][a-z0-9_]{0,23}$')
# A dropdown carries its choices, a link the record type it points at; nothing else is extra.
EXTRA_KEYS = {'selection': {'options'}, 'many2one': {'target'}}
CHOICE = re.compile(r'^[a-z][a-z0-9_]{0,29}$')
MAX_CHOICES = 30
# The only record types a link field may point at (the Designer also checks each is installed
# and readable). An amount uses the form's own currency field.
LINK_TARGETS = ('res.partner', 'res.users', 'project.project', 'product.product', 'jakh.wbs',
                'jakh.cost.code', 'jakh.project.location')
# Show and require conditions: structured only, never an expression typed by a person. A
# condition refers to another field of the same layout or to the form's own status ('state',
# which the Designer checks the form shows), and becomes a view expression built here.
CONDITION_KEYS = ('show_if', 'require_if')
STATE = 'state'
OPERATORS = {
    'selection': ('=', '!=', 'set', 'not_set'), 'char': ('=', '!=', 'set', 'not_set'),
    'date': ('=', '!=', 'set', 'not_set'), 'many2one': ('set', 'not_set'), 'boolean': ('=',),
    'integer': ('=', '!='), 'float': ('=', '!='), 'monetary': ('=', '!='), STATE: ('=', '!='),
}
STATE_VALUE = re.compile(r'^[a-z][a-z0-9_]{0,63}$')


def _keys(value, expected):
    if not isinstance(value, dict) or set(value) != set(expected):
        raise ValueError('The layout contains unsupported properties.')


def _text(value):
    if not isinstance(value, str) or not value.strip() or len(value) > 100:
        raise ValueError('Labels must contain 1 to 100 characters.')
    if any(ord(char) < 32 for char in value):
        raise ValueError('Labels cannot contain control characters.')
    return value.strip()


def _options(value):
    if not isinstance(value, list) or not 1 <= len(value) <= MAX_CHOICES:
        raise ValueError('A dropdown needs between 1 and 30 choices.')
    seen, result = set(), []
    for option in value:
        _keys(option, {'value', 'label'})
        key = option['value']
        if not isinstance(key, str) or not CHOICE.fullmatch(key) or key in seen:
            raise ValueError('Every choice needs a unique, valid value.')
        seen.add(key)
        result.append({'value': key, 'label': _text(option['label'])})
    return result


def _condition(raw, own, items):
    """A detached, checked condition of field `own` on another field of `items` or the status."""
    if not isinstance(raw, dict) or not {'field', 'operator'} <= set(raw) <= {'field', 'operator', 'value'}:
        raise ValueError('A condition is {"field", "operator"} with a "value" for = and !=.')
    name, operator = raw['field'], raw['operator']
    if name == STATE:
        kind = STATE
    else:
        target = items.get(name) if isinstance(name, str) else None
        if not target or name == own['id']:
            raise ValueError('A condition must refer to another field of this layout or to the status.')
        if target['visibility'] == 'financial' and own['visibility'] != 'financial':
            raise ValueError('A field everyone sees cannot depend on a financial-only field.')
        kind = target['type']
    if kind not in OPERATORS or operator not in OPERATORS[kind]:
        raise ValueError('This condition does not suit that field.')
    if operator in ('set', 'not_set'):
        if 'value' in raw:
            raise ValueError('"is set" and "is empty" take no value.')
        return {'field': name, 'operator': operator}
    if 'value' not in raw:
        raise ValueError('= and != need a value.')
    value = raw['value']
    if kind == 'selection':
        valid = value in {option['value'] for option in items[name]['options']}
    elif kind == 'boolean':
        valid = isinstance(value, bool)
    elif kind == 'char':
        # No quotes or backslashes: the literal must read the same to every expression evaluator.
        valid = (isinstance(value, str) and bool(value.strip()) and len(value) <= 100
                 and not any(ord(char) < 32 or char in '\'"\\' for char in value))
    elif kind == 'integer':
        valid = type(value) is int and abs(value) < 2 ** 31
    elif kind in ('float', 'monetary'):
        valid = type(value) in (int, float) and math.isfinite(value) and abs(value) < 1e15
    elif kind == 'date':
        try:
            valid = isinstance(value, str) and date.fromisoformat(value).isoformat() == value
        except ValueError:
            valid = False
    else:   # the status: its values are checked against the form by the Designer
        valid = isinstance(value, str) and bool(STATE_VALUE.fullmatch(value))
    if not valid:
        raise ValueError('The condition value does not suit that field.')
    return {'field': name, 'operator': operator, 'value': value}


def condition_expression(design_id, condition):
    """The view expression of a checked condition: field names from validated ids, values as literals."""
    name = STATE if condition['field'] == STATE else field_name(design_id, condition['field'])
    if condition['operator'] == 'set':
        return name
    if condition['operator'] == 'not_set':
        return 'not ' + name
    return '%s %s %r' % (name, '==' if condition['operator'] == '=' else '!=', condition['value'])


def validate_layout(value):
    """Return a detached canonical layout, rejecting even unused unknown keys."""
    try:
        encoded = json.dumps(value, ensure_ascii=False, allow_nan=False)
    except (TypeError, ValueError, RecursionError) as error:
        raise ValueError('The layout must be finite JSON.') from error
    if len(encoded.encode('utf-8')) > 65536:
        raise ValueError('The layout exceeds 64 KiB.')
    _keys(value, {'schema', 'tabs'})
    if type(value['schema']) is not int or value['schema'] != 1:
        raise ValueError('Unsupported layout schema.')
    if not isinstance(value['tabs'], list) or not 1 <= len(value['tabs']) <= 10:
        raise ValueError('Use between 1 and 10 tabs.')
    seen, section_count, field_count = set(), 0, 0
    pending = []

    def identity(node):
        key = node['id']
        if not isinstance(key, str) or not IDENTIFIER.fullmatch(key) or key in seen:
            raise ValueError('Every item needs a unique, valid identifier.')
        seen.add(key)
        return key

    tabs = []
    for tab in value['tabs']:
        _keys(tab, {'id', 'label', 'sections'})
        result = {'id': identity(tab), 'label': _text(tab['label']), 'sections': []}
        if not isinstance(tab['sections'], list) or not 1 <= len(tab['sections']) <= 20:
            raise ValueError('Every tab needs between 1 and 20 sections.')
        for section in tab['sections']:
            _keys(section, {'id', 'label', 'fields'})
            section_count += 1
            target = {'id': identity(section), 'label': _text(section['label']), 'fields': []}
            if not isinstance(section['fields'], list):
                raise ValueError('Section fields must be a list.')
            for field in section['fields']:
                kind = field.get('type') if isinstance(field, dict) else None
                if isinstance(field, dict):
                    conditions = {key: field[key] for key in CONDITION_KEYS if key in field}
                    field = {key: item for key, item in field.items() if key not in CONDITION_KEYS}
                _keys(field, {'id', 'label', 'type', 'visibility'} | EXTRA_KEYS.get(kind if isinstance(kind, str) else '', set()))
                field_count += 1
                if field['type'] not in FIELD_TYPES or field['visibility'] not in VISIBILITY:
                    raise ValueError('Unsupported field type or visibility.')
                item = {'id': identity(field), 'label': _text(field['label']),
                        'type': field['type'], 'visibility': field['visibility']}
                if kind == 'selection':
                    item['options'] = _options(field['options'])
                elif kind == 'many2one':
                    if field['target'] not in LINK_TARGETS:
                        raise ValueError('A link field can point only at a supported record type.')
                    item['target'] = field['target']
                pending.append((item, conditions))
                target['fields'].append(item)
            result['sections'].append(target)
        tabs.append(result)
    if section_count > 30 or field_count > 80:
        raise ValueError('Use at most 30 sections and 80 fields.')
    # Conditions are checked once every field is known; they may refer to a later field.
    items = {item['id']: item for item, _conditions in pending}
    for item, conditions in pending:
        if 'show_if' in conditions:
            item['show_if'] = _condition(conditions['show_if'], item, items)
        if 'require_if' in conditions:
            item['require_if'] = 'always' if conditions['require_if'] == 'always' else _condition(conditions['require_if'], item, items)
    return {'schema': 1, 'tabs': tabs}


def iter_fields(layout):
    for tab in layout['tabs']:
        for section in tab['sections']:
            yield from section['fields']


def field_name(design_id, item_id):
    if type(design_id) is not int or design_id < 1 or not IDENTIFIER.fullmatch(item_id):
        raise ValueError('Invalid field identity.')
    name = f'x_jakh_d{design_id}_{item_id}'
    if len(name) > 63:
        raise ValueError('Field identifier is too long.')
    return name


def inherited_arch(design_id, layout):
    layout = validate_layout(layout)
    root = ET.Element('data')
    target = ET.SubElement(root, 'xpath', {'expr': '/form/sheet', 'position': 'inside'})
    notebook = ET.SubElement(target, 'notebook', {'name': f'jakh_designer_{design_id}'})
    for tab in layout['tabs']:
        page = ET.SubElement(notebook, 'page', {'name': f'jakh_designer_{design_id}_{tab["id"]}', 'string': tab['label']})
        for section in tab['sections']:
            group = ET.SubElement(page, 'group', {'name': f'jakh_designer_{design_id}_{section["id"]}', 'string': section['label']})
            for item in section['fields']:
                attributes = {'name': field_name(design_id, item['id']), 'string': item['label'],
                              'groups': VISIBILITY[item['visibility']]}
                if item['type'] == 'many2one':
                    attributes['options'] = "{'no_create': True}"   # choose existing records only
                if 'show_if' in item:
                    attributes['invisible'] = 'not (%s)' % condition_expression(design_id, item['show_if'])
                if item.get('require_if') == 'always':
                    attributes['required'] = 'True'
                elif 'require_if' in item:
                    attributes['required'] = condition_expression(design_id, item['require_if'])
                ET.SubElement(group, 'field', attributes)
    return ET.tostring(root, encoding='unicode')


def export_xml(design_id, name, model, base_xmlid, layout, registered_fields):
    """Portable metadata only: field definitions followed by one inherited view."""
    layout = validate_layout(layout)
    root = ET.Element('odoo')
    data = ET.SubElement(root, 'data')
    # Retain all fields, including ones removed from the current layout, so an
    # export never implies deleting stored values or changing field identities.
    for key, spec in sorted(registered_fields.items()):
        record = ET.SubElement(data, 'record', {'id': f'field_{design_id}_{key}', 'model': 'ir.model.fields'})
        values = {'name': field_name(design_id, key), 'model': model, 'field_description': spec['label'],
                  'ttype': spec['type'], 'state': 'manual'}
        if spec['type'] == 'selection':
            values['selection'] = repr([(option['value'], option['label']) for option in spec['options']])
        elif spec['type'] == 'many2one':
            values.update(relation=spec['target'], on_delete='set null')
        elif spec['type'] == 'monetary':
            values['currency_field'] = spec['currency_field']
        for key_, value in values.items():
            ET.SubElement(record, 'field', {'name': key_}).text = value
        ET.SubElement(record, 'field', {'name': 'copied', 'eval': 'False'})
        ET.SubElement(record, 'field', {'name': 'model_id', 'search': repr([('model', '=', model)])})
        ET.SubElement(record, 'field', {'name': 'groups', 'eval':
            "[(6, 0, [ref(%r)])]" % VISIBILITY[spec['visibility']]})
    record = ET.SubElement(data, 'record', {'id': f'view_jakh_designer_{design_id}', 'model': 'ir.ui.view'})
    for key, value in {'name': name, 'model': model, 'mode': 'extension', 'priority': '99'}.items():
        ET.SubElement(record, 'field', {'name': key}).text = value
    ET.SubElement(record, 'field', {'name': 'inherit_id', 'ref': base_xmlid})
    arch = ET.SubElement(record, 'field', {'name': 'arch', 'type': 'xml'})
    arch.append(ET.fromstring(inherited_arch(design_id, layout)))
    ET.indent(root)
    return '<?xml version="1.0" encoding="utf-8"?>\n' + ET.tostring(root, encoding='unicode')
