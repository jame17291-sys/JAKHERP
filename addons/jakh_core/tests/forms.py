"""Open a form the way the browser does: its view for this person, then every field that view shows."""
from lxml import etree


def shown(model, node, deep=True):
    """The fields of a view and, for a list inside a form, the fields of that list."""
    fields = {}
    for child in node.iterchildren('*'):
        if child.tag != 'field':
            fields.update(shown(model, child, deep))
        elif child.get('name') in model._fields:
            field = model._fields[child.get('name')]
            if field.type == 'many2one':
                fields[field.name] = {'fields': {'display_name': {}}}
            elif field.type in ('one2many', 'many2many') and deep:
                rows = {name: spec for view in child for name, spec in shown(model.env[field.comodel_name], view, False).items()}
                fields[field.name] = {'fields': rows} if rows else {}
            else:
                fields[field.name] = {}
    return fields


def open_form(record, user):
    """What the form shows this person, read fresh. Refused with an AccessError when any part of it is refused."""
    record = record.with_user(user)
    record.env.invalidate_all()
    spec = shown(record, etree.fromstring(record.get_view(view_type='form')['arch']))
    return record.web_read(spec)[0] if record else record.onchange({}, [], spec)['value']
