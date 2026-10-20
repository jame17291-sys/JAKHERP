"""Bounded declarative form extensions; no expressions or executable user input.

This module deliberately has no Odoo imports so the trust boundary can also be
tested without a running database. XML is always generated with an XML writer.
"""
import json
import re
from xml.etree import ElementTree as ET

FIELD_TYPES = frozenset({'char', 'text', 'boolean', 'integer', 'float', 'date', 'datetime'})
VISIBILITY = {'internal': 'base.group_user', 'financial': 'jakh_core.group_financial'}
IDENTIFIER = re.compile(r'^[a-z][a-z0-9_]{0,23}$')


def _keys(value, expected):
    if not isinstance(value, dict) or set(value) != set(expected):
        raise ValueError('The layout contains unsupported properties.')


def _text(value):
    if not isinstance(value, str) or not value.strip() or len(value) > 100:
        raise ValueError('Labels must contain 1 to 100 characters.')
    if any(ord(char) < 32 for char in value):
        raise ValueError('Labels cannot contain control characters.')
    return value.strip()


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
                _keys(field, {'id', 'label', 'type', 'visibility'})
                field_count += 1
                if field['type'] not in FIELD_TYPES or field['visibility'] not in VISIBILITY:
                    raise ValueError('Unsupported field type or visibility.')
                target['fields'].append({'id': identity(field), 'label': _text(field['label']),
                                         'type': field['type'], 'visibility': field['visibility']})
            result['sections'].append(target)
        tabs.append(result)
    if section_count > 30 or field_count > 80:
        raise ValueError('Use at most 30 sections and 80 fields.')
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
                ET.SubElement(group, 'field', {'name': field_name(design_id, item['id']),
                    'string': item['label'], 'groups': VISIBILITY[item['visibility']]})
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
