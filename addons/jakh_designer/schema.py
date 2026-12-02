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
                         'selection', 'many2one', 'monetary', 'binary'})
VISIBILITY = {'internal': 'base.group_user', 'financial': 'jakh_core.group_financial'}
IDENTIFIER = re.compile(r'^[a-z][a-z0-9_]{0,23}$')
# A dropdown carries its choices, a link the record type it points at; nothing else is extra.
EXTRA_KEYS = {'selection': {'options'}, 'many2one': {'target'}}
# Optional on every field (R44): an Arabic label, help text in both languages, a default value,
# "show in lists" and "add to search filters".
FIELD_OPTIONAL = {'label_ar', 'help', 'help_ar', 'default', 'in_list', 'in_search'}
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
# A default value suits these types only (dates and links depend on when and where a record is made).
DEFAULT_TYPES = frozenset({'char', 'text', 'boolean', 'integer', 'float', 'monetary', 'selection'})
# Lists and search filters: everything but files; long text is searchable but never a list column.
LIST_TYPES = FIELD_TYPES - {'binary', 'text'}
SEARCH_TYPES = FIELD_TYPES - {'binary'}
# The name of a field or tab of the original form a section is placed next to or inside, or an
# existing field renamed or hidden. The Designer checks it against the form itself.
NAME = re.compile(r'^[a-z_][a-z0-9_]{0,62}$')
MAX_EXISTING = 40

# The reviewed JAKH roles a custom screen or a field of an original form can be limited to.
SCREEN_GROUPS = ('everyone', 'manager', 'project_manager', 'technical', 'quality', 'estimator',
                 'commercial', 'commercial_reviewer', 'planner', 'procurement', 'storekeeper', 'plant',
                 'document_controller', 'finance', 'auditor')
ACCESS_GROUPS = {'everyone': 'base.group_user', 'manager': 'jakh_core.group_manager',
                 'project_manager': 'jakh_core.group_project_manager', 'technical': 'jakh_core.group_technical',
                 'quality': 'jakh_core.group_quality', 'estimator': 'jakh_core.group_estimator',
                 'commercial': 'jakh_core.group_commercial', 'commercial_reviewer': 'jakh_core.group_commercial_reviewer',
                 'planner': 'jakh_core.group_planner', 'procurement': 'jakh_core.group_procurement',
                 'storekeeper': 'jakh_core.group_storekeeper', 'plant': 'jakh_core.group_plant',
                 'document_controller': 'jakh_core.group_document_controller',
                 'finance': 'jakh_core.group_finance', 'auditor': 'jakh_core.group_auditor'}
assert set(ACCESS_GROUPS) == set(SCREEN_GROUPS)
SYSTEM_GROUP = 'base.group_system'


def _keys(value, expected, optional=()):
    if not isinstance(value, dict) or not set(expected) <= set(value) <= set(expected) | set(optional):
        raise ValueError('The layout contains unsupported properties.')


def _plain(value):
    """Characters an XML document and every expression evaluator read the same way."""
    return not any(ord(char) < 32 or 0xD800 <= ord(char) <= 0xDFFF or char in '￾￿' for char in value)


def _text(value, limit=100):
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise ValueError('Labels must contain 1 to %d characters.' % limit)
    if not _plain(value):
        raise ValueError('Labels cannot contain control characters.')
    return value.strip()


def _optional_texts(source, target, keys, limit=100):
    """Copy the optional texts (an Arabic label, help) that are present; an empty one is left out."""
    for key in keys:
        if key in source and source[key] not in (None, ''):
            target[key] = _text(source[key], limit)


def _options(value):
    if not isinstance(value, list) or not 1 <= len(value) <= MAX_CHOICES:
        raise ValueError('A dropdown needs between 1 and 30 choices.')
    seen, result = set(), []
    for option in value:
        _keys(option, {'value', 'label'}, {'label_ar'})
        key = option['value']
        if not isinstance(key, str) or not CHOICE.fullmatch(key) or key in seen:
            raise ValueError('Every choice needs a unique, valid value.')
        seen.add(key)
        choice = {'value': key, 'label': _text(option['label'])}
        _optional_texts(option, choice, ('label_ar',))
        result.append(choice)
    return result


def _default(item, value):
    """A typed default value that suits the field."""
    kind = item['type']
    if kind not in DEFAULT_TYPES:
        raise ValueError('Only text, numbers, checkboxes and dropdowns take a default value.')
    if kind in ('char', 'text'):
        return _text(value, 100 if kind == 'char' else 500)
    if kind == 'boolean':
        valid = isinstance(value, bool)
    elif kind == 'integer':
        valid = type(value) is int and abs(value) < 2 ** 31
    elif kind == 'selection':
        valid = value in {option['value'] for option in item['options']}
    else:
        valid = type(value) in (int, float) and math.isfinite(value) and abs(value) < 1e15
    if not valid:
        raise ValueError('The default value does not suit that field.')
    return value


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
        # Arabic text keeps its direction marks and joiners (R44): they are written as they are.
        valid = (isinstance(value, str) and bool(value.strip()) and len(value) <= 100
                 and _plain(value) and not any(char in '\'"\\' for char in value))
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


def literal(value):
    """A view-expression literal. Text is written as it is between single quotes, never with
    escapes: the web client's expression reader decodes \\u escapes only in u'' strings, so a
    right-to-left mark or a zero-width joiner written by repr() never matched (R44). Validation
    keeps quotes, backslashes and control characters out of text values."""
    if isinstance(value, str):
        if not _plain(value) or any(char in '\'"\\' for char in value):
            raise ValueError('The condition value does not suit that field.')
        return "'%s'" % value
    return repr(value)


def condition_expression(design_id, condition):
    """The view expression of a checked condition: field names from validated ids, values as literals."""
    name = STATE if condition['field'] == STATE else field_name(design_id, condition['field'])
    if condition['operator'] == 'set':
        return name
    if condition['operator'] == 'not_set':
        return 'not ' + name
    return '%s %s %s' % (name, '==' if condition['operator'] == '=' else '!=', literal(condition['value']))


def show_cycle(items):
    """The ids of fields shown only when each other is filled in (a cycle of "Show: only when"
    conditions): none of them would ever show. Empty when there is no cycle."""
    edges = {key: item['show_if']['field'] for key, item in items.items()
             if isinstance(item.get('show_if'), dict) and item['show_if']['field'] in items}
    for start in edges:
        path, node = [], start
        while node in edges and node not in path:
            path.append(node)
            node = edges[node]
        if node in path:
            return path[path.index(node):]
    return []


def _existing(value):
    """Renamed or hidden fields of the original form: [{name, label?, label_ar?, hide?, roles?}]."""
    if not isinstance(value, list) or len(value) > MAX_EXISTING:
        raise ValueError('Rename or hide at most 40 original fields.')
    seen, result = set(), []
    for entry in value:
        _keys(entry, {'name'}, {'label', 'label_ar', 'hide', 'roles'})
        name = entry['name']
        if not isinstance(name, str) or not NAME.fullmatch(name) or name in seen:
            raise ValueError('Choose each original field once.')
        seen.add(name)
        item = {'name': name}
        _optional_texts(entry, item, ('label', 'label_ar'))
        if 'label_ar' in item and 'label' not in item:
            raise ValueError('Give an original field its English label before its Arabic one.')
        if entry.get('hide') not in (None, False, True):
            raise ValueError('Hide is yes or no.')
        if entry.get('hide'):
            item['hide'] = True
        if entry.get('roles'):
            roles = entry['roles']
            if (not isinstance(roles, list) or len(set(roles)) != len(roles)
                    or any(key not in SCREEN_GROUPS or key == 'everyone' for key in roles)):
                raise ValueError('Choose the roles from the list, each once.')
            if item.get('hide'):
                raise ValueError('A hidden field is not shown to anyone; choose roles or hide it.')
            item['roles'] = [key for key in SCREEN_GROUPS if key in roles]
        if len(item) == 1:
            raise ValueError('Rename, hide or limit each original field you list.')
        result.append(item)
    return result


def _place(value):
    if not isinstance(value, dict) or len(value) != 1 or next(iter(value)) not in ('page', 'after'):
        raise ValueError('Place a section inside an original tab or after an original field.')
    key, name = next(iter(value.items()))
    if not isinstance(name, str) or not NAME.fullmatch(name):
        raise ValueError('Place a section inside an original tab or after an original field.')
    return {key: name}


def validate_layout(value):
    """Return a detached canonical layout, rejecting even unused unknown keys."""
    try:
        encoded = json.dumps(value, ensure_ascii=False, allow_nan=False)
    except (TypeError, ValueError, RecursionError) as error:
        raise ValueError('The layout must be finite JSON.') from error
    if len(encoded.encode('utf-8')) > 65536:
        raise ValueError('The layout exceeds 64 KiB.')
    _keys(value, {'schema', 'tabs'}, {'existing'})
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
        _keys(tab, {'id', 'label', 'sections'}, {'label_ar'})
        result = {'id': identity(tab), 'label': _text(tab['label']), 'sections': []}
        _optional_texts(tab, result, ('label_ar',))
        if not isinstance(tab['sections'], list) or not 1 <= len(tab['sections']) <= 20:
            raise ValueError('Every tab needs between 1 and 20 sections.')
        for section in tab['sections']:
            _keys(section, {'id', 'label', 'fields'}, {'label_ar', 'place'})
            section_count += 1
            target = {'id': identity(section), 'label': _text(section['label']), 'fields': []}
            _optional_texts(section, target, ('label_ar',))
            if section.get('place'):
                target['place'] = _place(section['place'])
            if not isinstance(section['fields'], list):
                raise ValueError('Section fields must be a list.')
            for field in section['fields']:
                kind = field.get('type') if isinstance(field, dict) else None
                if isinstance(field, dict):
                    conditions = {key: field[key] for key in CONDITION_KEYS if key in field}
                    field = {key: item for key, item in field.items() if key not in CONDITION_KEYS}
                _keys(field, {'id', 'label', 'type', 'visibility'} | EXTRA_KEYS.get(kind if isinstance(kind, str) else '', set()),
                      FIELD_OPTIONAL)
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
                _optional_texts(field, item, ('label_ar',))
                _optional_texts(field, item, ('help', 'help_ar'), 300)
                if field.get('default') not in (None, ''):
                    item['default'] = _default(item, field['default'])
                for flag, allowed in (('in_list', LIST_TYPES), ('in_search', SEARCH_TYPES)):
                    if field.get(flag) not in (None, False, True):
                        raise ValueError('Lists and search filters are yes or no.')
                    if field.get(flag):
                        if kind not in allowed:
                            raise ValueError('Files are never list columns or filters, and long text is not a list column.')
                        item[flag] = True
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
    cycle = show_cycle(items)
    if cycle:
        raise ValueError('These fields are shown only when each other is filled in, so none of them would ever '
                         'show: %s. Remove one of their "Show: only when" conditions.', ', '.join(items[key]['label'] for key in cycle))
    canonical = {'schema': 1, 'tabs': tabs}
    if value.get('existing'):
        canonical['existing'] = _existing(value['existing'])
    return canonical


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


def filename_field(design_id, item_id):
    """The hidden companion that keeps a file field's file name."""
    return field_name(design_id, item_id) + '_fname'


def original_field_xpath(name):
    """The original form's own field (never one inside a line list) with this checked name."""
    if not NAME.fullmatch(name):
        raise ValueError('Invalid original field.')
    return "//field[@name='%s'][not(ancestor::field)]" % name


def _field_node(parent, design_id, item, company_field, company_links, published):
    """One custom field of the layout; `published` (preview only) is the set of field ids that exist."""
    if published is not None and item['id'] not in published:
        node = ET.SubElement(parent, 'div', {'colspan': '2', 'class': 'o_jd_preview_new text-muted fst-italic'})
        node.text = item['label']
        return
    attributes = {'name': field_name(design_id, item['id']), 'string': item['label'],
                  'groups': VISIBILITY[item['visibility']]}
    if item['type'] == 'many2one':
        attributes['options'] = "{'no_create': True}"   # choose existing records only
        if company_field and item['target'] in company_links:
            # Records of the form's own company or shared ones only (R44: links had no company check).
            attributes['domain'] = "[('company_id', 'in', [%s, False])]" % company_field
    elif item['type'] == 'binary':
        attributes['filename'] = filename_field(design_id, item['id'])
        ET.SubElement(parent, 'field', {'name': attributes['filename'], 'invisible': 'True',
                                        'groups': VISIBILITY[item['visibility']]})
    known = (lambda key: key == STATE or published is None or key in published)
    if 'show_if' in item and known(item['show_if']['field']):
        attributes['invisible'] = 'not (%s)' % condition_expression(design_id, item['show_if'])
    if item.get('require_if') == 'always':
        attributes['required'] = 'True'
    elif 'require_if' in item and known(item['require_if']['field']):
        attributes['required'] = condition_expression(design_id, item['require_if'])
    ET.SubElement(parent, 'field', attributes)


def inherited_arch(design_id, layout, company_field=None, company_links=(), published=None):
    """The form extension: tabs of the Studio area at the end of the sheet, sections placed inside an
    original tab or after an original field, and original fields renamed, hidden or limited to roles.
    `company_field` and `company_links` limit links to the record's company; `published` (preview
    only) shows unpublished fields as placeholders."""
    layout = validate_layout(layout)
    root = ET.Element('data')
    placed = []
    notebook = None
    for tab in layout['tabs']:
        page = None
        for section in tab['sections']:
            if section.get('place'):
                placed.append(section)
                continue
            if notebook is None:
                target = ET.SubElement(root, 'xpath', {'expr': '/form/sheet', 'position': 'inside'})
                notebook = ET.SubElement(target, 'notebook', {'name': f'jakh_designer_{design_id}'})
            if page is None:
                page = ET.SubElement(notebook, 'page', {'name': f'jakh_designer_{design_id}_{tab["id"]}', 'string': tab['label']})
            group = ET.SubElement(page, 'group', {'name': f'jakh_designer_{design_id}_{section["id"]}', 'string': section['label']})
            for item in section['fields']:
                _field_node(group, design_id, item, company_field, company_links, published)
    # Sections after the same original field share one position, in the layout's order.
    after = {}
    for section in placed:
        if 'page' in section['place']:
            name = section['place']['page']
            if not NAME.fullmatch(name):
                raise ValueError('Invalid original tab.')
            target = ET.SubElement(root, 'xpath', {'expr': "//page[@name='%s']" % name, 'position': 'inside'})
            group = ET.SubElement(target, 'group', {'name': f'jakh_designer_{design_id}_{section["id"]}', 'string': section['label']})
            for item in section['fields']:
                _field_node(group, design_id, item, company_field, company_links, published)
        else:
            name = section['place']['after']
            if name not in after:
                after[name] = ET.SubElement(root, 'xpath', {'expr': original_field_xpath(name), 'position': 'after'})
            for item in section['fields']:
                _field_node(after[name], design_id, item, company_field, company_links, published)
    for entry in layout.get('existing', []):
        target = ET.SubElement(root, 'xpath', {'expr': original_field_xpath(entry['name']), 'position': 'attributes'})
        if entry.get('label'):
            ET.SubElement(target, 'attribute', {'name': 'string'}).text = entry['label']
        if entry.get('hide'):
            ET.SubElement(target, 'attribute', {'name': 'invisible'}).text = 'True'
        if entry.get('roles'):
            groups = [ACCESS_GROUPS[key] for key in entry['roles']] + [SYSTEM_GROUP]
            ET.SubElement(target, 'attribute', {'name': 'groups'}).text = ','.join(groups)
    if not len(root):
        # Nothing to add or change: an empty extension still targets the sheet.
        ET.SubElement(root, 'xpath', {'expr': '/form/sheet', 'position': 'inside'})
    return ET.tostring(root, encoding='unicode')


def list_arch(design_id, layout):
    """Columns appended to the form's lists for fields marked "show in lists" (None when none is)."""
    items = [item for item in iter_fields(validate_layout(layout)) if item.get('in_list')]
    if not items:
        return None
    root = ET.Element('data')
    target = ET.SubElement(root, 'xpath', {'expr': '/list', 'position': 'inside'})
    for item in items:
        ET.SubElement(target, 'field', {'name': field_name(design_id, item['id']), 'optional': 'show',
                                        'groups': VISIBILITY[item['visibility']]})
    return ET.tostring(root, encoding='unicode')


def _search_nodes(parent, name, item, groups):
    kind = item['type']
    if kind == 'boolean':
        ET.SubElement(parent, 'filter', {'name': 'jakh_' + name, 'string': item['label'],
                                         'domain': "[('%s', '=', True)]" % name, 'groups': groups})
    elif kind in ('date', 'datetime'):
        ET.SubElement(parent, 'filter', {'name': 'jakh_' + name, 'string': item['label'], 'date': name, 'groups': groups})
    else:
        ET.SubElement(parent, 'field', {'name': name, 'groups': groups})


def search_arch(design_id, layout):
    """Search fields and filters added for fields marked "add to search filters" (None when none is)."""
    items = [item for item in iter_fields(validate_layout(layout)) if item.get('in_search')]
    if not items:
        return None
    root = ET.Element('data')
    target = ET.SubElement(root, 'xpath', {'expr': '/search', 'position': 'inside'})
    for item in items:
        _search_nodes(target, field_name(design_id, item['id']), item, VISIBILITY[item['visibility']])
    return ET.tostring(root, encoding='unicode')


def arch_terms(layout):
    """{English label: Arabic label} of the texts a published form extension writes into its view."""
    layout = validate_layout(layout)
    terms = {}
    for tab in layout['tabs']:
        for node in [tab, *tab['sections'], *(item for section in tab['sections'] for item in section['fields'])]:
            if node.get('label_ar'):
                terms[node['label']] = node['label_ar']
    for entry in layout.get('existing', []):
        if entry.get('label_ar'):
            terms[entry['label']] = entry['label_ar']
    return terms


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
        if spec.get('help'):
            values['help'] = spec['help']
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


# Custom screens: a new record type with its own list, form and menu. Its form fields are added
# in Form Designer like any supported form; a screen definition holds only the rest, chosen
# from these lists (the Designer maps each key to a reviewed menu or access group).
# Menus that open no screen of their own, so a child never hides a direct link.
SCREEN_MENUS = ('custom', 'assurance', 'estimates', 'reports')
READ_ONLY_GROUPS = frozenset({'auditor'})
MAX_COLUMNS = 8
MAX_STAGES = 12
PREFIX = re.compile(r'^[A-Z0-9][A-Z0-9/-]{0,9}$')
SCREEN_OPTIONAL = {'label_ar', 'title_label_ar', 'stages', 'numbering', 'calendar'}
SCREEN_SEARCH_TYPES = SEARCH_TYPES


def _group_keys(value, minimum):
    if not isinstance(value, list) or not minimum <= len(value) <= len(SCREEN_GROUPS) or len(set(value)) != len(value):
        raise ValueError('Choose the access groups from the list, each once.')
    if any(not isinstance(key, str) or key not in SCREEN_GROUPS for key in value):
        raise ValueError('Choose the access groups from the list, each once.')
    return [key for key in SCREEN_GROUPS if key in value]


def _stages(value):
    if not isinstance(value, list) or len(value) > MAX_STAGES:
        raise ValueError('A screen has up to 12 statuses.')
    seen, result = set(), []
    for stage in value:
        _keys(stage, {'value', 'label'}, {'label_ar'})
        if not isinstance(stage['value'], str) or not CHOICE.fullmatch(stage['value']) or stage['value'] in seen:
            raise ValueError('Every status needs a unique, valid value.')
        seen.add(stage['value'])
        item = {'value': stage['value'], 'label': _text(stage['label'])}
        _optional_texts(stage, item, ('label_ar',))
        result.append(item)
    return result


def validate_screen(value, columns_available=None, date_fields=None):
    """Return a detached canonical screen definition. `columns_available` are the published
    form field ids a list may show (None: not checked yet, before the first publication);
    `date_fields` the published date fields a calendar may use (None: not checked)."""
    _keys(value, {'schema', 'label', 'title_label', 'menu', 'readers', 'editors', 'columns'}, SCREEN_OPTIONAL)
    if type(value['schema']) is not int or value['schema'] != 1:
        raise ValueError('Unsupported screen schema.')
    if value['menu'] not in SCREEN_MENUS:
        raise ValueError('Choose a menu from the list.')
    readers, editors = _group_keys(value['readers'], 1), _group_keys(value['editors'], 1)
    if not set(editors) <= set(readers):
        raise ValueError('Everyone who can add and change records must also be able to open the screen.')
    if set(editors) & READ_ONLY_GROUPS:
        raise ValueError('The read-only auditor role cannot add or change records.')
    columns = value['columns']
    if (not isinstance(columns, list) or len(columns) > MAX_COLUMNS or len(set(columns)) != len(columns)
            or any(not isinstance(key, str) or not IDENTIFIER.fullmatch(key) for key in columns)):
        raise ValueError('Choose up to 8 different list columns.')
    if columns_available is not None and not set(columns) <= set(columns_available):
        raise ValueError('A list column must be a published field of this screen\'s form.')
    result = {'schema': 1, 'label': _text(value['label']), 'title_label': _text(value['title_label']),
              'menu': value['menu'], 'readers': readers, 'editors': editors, 'columns': list(columns)}
    _optional_texts(value, result, ('label_ar', 'title_label_ar'))
    if value.get('stages'):
        result['stages'] = _stages(value['stages'])
    if value.get('numbering'):
        numbering = value['numbering']
        _keys(numbering, {'prefix'})
        if not isinstance(numbering['prefix'], str) or not PREFIX.fullmatch(numbering['prefix']):
            raise ValueError('A number prefix is 1 to 10 capital letters, digits, "/" or "-", such as TBT-.')
        result['numbering'] = {'prefix': numbering['prefix']}
    if value.get('calendar'):
        key = value['calendar']
        if not isinstance(key, str) or not IDENTIFIER.fullmatch(key) or (date_fields is not None and key not in date_fields):
            raise ValueError('A calendar uses a published date field of this screen\'s form.')
        result['calendar'] = key
    return result


def screen_model(screen_id):
    if type(screen_id) is not int or screen_id < 1:
        raise ValueError('Invalid screen identity.')
    return f'x_jakh_s{screen_id}'


SCREEN_WORDS = {'archived': 'Archived', 'status': 'Status'}


def screen_arches(screen_id, definition, design_id=None, registered_fields=None, archived_label='Archived', words=None):
    """The screen's own form, list, search, kanban and (with a date field) calendar views. The form
    has a sheet for Form Designer to extend; list columns are published Form Designer fields with
    their access groups; every published field can be searched (R44)."""
    registered_fields = registered_fields or {}
    words = {**SCREEN_WORDS, 'archived': archived_label, **(words or {})}
    dates = [key for key, spec in registered_fields.items() if spec.get('type') in ('date', 'datetime')] if design_id else []
    definition = validate_screen(definition, list(registered_fields) if design_id else [], dates if design_id else [])
    stages, numbering = definition.get('stages'), definition.get('numbering')
    form = ET.Element('form', {'string': definition['label']})
    if stages:
        header = ET.SubElement(form, 'header')
        ET.SubElement(header, 'field', {'name': 'x_stage', 'widget': 'statusbar', 'options': "{'clickable': '1'}"})
    sheet = ET.SubElement(form, 'sheet')
    title = ET.SubElement(sheet, 'div', {'class': 'oe_title'})
    if numbering:
        ET.SubElement(ET.SubElement(title, 'div', {'class': 'text-muted'}), 'field', {'name': 'x_number', 'readonly': 'True'})
    ET.SubElement(title, 'label', {'for': 'x_name'})
    ET.SubElement(ET.SubElement(title, 'h1'), 'field', {'name': 'x_name'})
    main = ET.SubElement(sheet, 'group', {'name': f'jakh_screen_{screen_id}_main'})
    ET.SubElement(main, 'field', {'name': 'x_company_id', 'groups': 'base.group_multi_company',
                                  'options': "{'no_create': True}"})
    ET.SubElement(main, 'field', {'name': 'x_active', 'invisible': 'True'})
    ET.SubElement(form, 'chatter')
    listing = ET.Element('list', {'string': definition['label']})
    if numbering:
        ET.SubElement(listing, 'field', {'name': 'x_number'})
    ET.SubElement(listing, 'field', {'name': 'x_name'})
    for key in definition['columns']:
        ET.SubElement(listing, 'field', {'name': field_name(design_id, key),
                                         'groups': VISIBILITY[registered_fields[key]['visibility']]})
    if stages:
        ET.SubElement(listing, 'field', {'name': 'x_stage', 'widget': 'badge'})
    ET.SubElement(listing, 'field', {'name': 'x_company_id', 'groups': 'base.group_multi_company'})
    search = ET.Element('search', {'string': definition['label']})
    ET.SubElement(search, 'field', {'name': 'x_name'})
    if numbering:
        ET.SubElement(search, 'field', {'name': 'x_number'})
    for key, spec in registered_fields.items() if design_id else ():
        if spec.get('type') in SCREEN_SEARCH_TYPES:
            _search_nodes(search, field_name(design_id, key), spec, VISIBILITY[spec['visibility']])
    if stages:
        ET.SubElement(search, 'field', {'name': 'x_stage'})
    ET.SubElement(search, 'filter', {'name': 'archived', 'string': words['archived'], 'domain': "[('x_active', '=', False)]"})
    if stages:
        group = ET.SubElement(search, 'group')
        ET.SubElement(group, 'filter', {'name': 'group_stage', 'string': words['status'], 'context': "{'group_by': 'x_stage'}"})
    kanban = ET.Element('kanban', {'string': definition['label'], 'quick_create': 'false'})
    if stages:
        kanban.set('default_group_by', 'x_stage')
    card = ET.SubElement(ET.SubElement(kanban, 'templates'), 't', {'t-name': 'card'})
    if numbering:
        ET.SubElement(card, 'field', {'name': 'x_number', 'class': 'text-muted small'})
    ET.SubElement(card, 'field', {'name': 'x_name', 'class': 'fw-bold fs-5'})
    for key in definition['columns'][:3]:
        ET.SubElement(card, 'field', {'name': field_name(design_id, key),
                                      'groups': VISIBILITY[registered_fields[key]['visibility']]})
    arches = {name: ET.tostring(node, encoding='unicode') for name, node in
              (('form', form), ('list', listing), ('search', search), ('kanban', kanban))}
    if definition.get('calendar'):
        key = definition['calendar']
        calendar = ET.Element('calendar', {'string': definition['label'], 'date_start': field_name(design_id, key),
                                           'mode': 'month', 'quick_create': '0'})
        ET.SubElement(calendar, 'field', {'name': 'x_name'})
        arches['calendar'] = ET.tostring(calendar, encoding='unicode')
    return arches
