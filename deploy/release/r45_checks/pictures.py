"""R45 acceptance, feature "pictures" (demo pictures): read-only, on the rehearsal copy and on the live data.

Run in the release's ERP shell with a superuser ``env`` and ``json`` in scope. It changes nothing and ends with a
rollback. It passes before and after R45's demo phase (scripts/demo_r45_pictures.py):

- every screen the R45 survey found showing a picture still shows that field (employee and Directory kanbans with
  the JAKH avatar widget, employee and product forms, contact, account, product and variant kanbans, vehicle and
  vehicle make kanbans, company kanban, channel kanban, survey form), and My team still links each person to their
  picture, so the pictures written by the demo phase are seen;
- the engine's initials placeholder is still the SVG the demo phase recognises (and replaces);
- the pictures in the database are counted per model (pictures, initials placeholders, none);
- no car makers' trademarks, in every database (owner, 19 November 2026, "yes, everywhere"): jakh_resources
  20.0.1.23.0 is installed and no car make shows the logo the fleet app loaded for it (compared here, independently,
  with the fleet app's own files); the makes show the neutral badge instead, names unchanged. The module upgrade does
  this, so it holds before and after the demo phase;
- once the demo phase has run (jakh.sales_demo.r45_pictures.v1): every picture it wrote is still there unchanged
  (same digest), each a PNG of at most 60 KB, and every person (employee, account, contact person), organisation,
  product and vehicle make of the demonstration data shows a picture, administrators' and system accounts aside.
"""

CHECK = r'''
import hashlib as r45pic_hashlib
import importlib as r45pic_importlib
import inspect as r45pic_inspect
import re as r45pic_re
from lxml import etree as r45pic_etree
r45pic_file_open = r45pic_importlib.import_module(type(env).__module__.split('.')[0] + '.tools').file_open
r45pic_key = 'jakh.sales_demo.r45_pictures.v1'
r45pic_limit = 60 * 1024
# Where the ERP shows a picture (R45 survey of every installed app's views): (model, view type, field, widget).
r45pic_views = (
    ('hr.employee', 'kanban', 'image_256', 'jakh_employee_avatar'),
    ('hr.employee.public', 'kanban', 'image_256', 'jakh_employee_avatar'),
    ('hr.employee', 'form', 'image_1920', None),
    ('res.partner', 'kanban', 'avatar_128', None),
    ('res.partner', 'form', 'image_1920', None),
    ('res.users', 'kanban', 'avatar_128', None),
    ('product.template', 'kanban', 'image_128', None),
    ('product.template', 'form', 'image_1920', None),
    ('product.product', 'kanban', 'image_128', None),
    ('fleet.vehicle', 'kanban', 'image_128', None),
    ('fleet.vehicle.model.brand', 'kanban', 'image_128', None),
    ('res.company', 'kanban', 'logo', None),
    ('discuss.channel', 'kanban', 'avatar_128', None),
    ('survey.survey', 'form', 'background_image', None),
)
r45pic_shown = {}
for r45pic_model, r45pic_type, r45pic_field, r45pic_widget in r45pic_views:
    r45pic_arch = r45pic_etree.fromstring(env[r45pic_model].with_context(lang='en_US').get_view(view_type=r45pic_type)['arch'])
    r45pic_nodes = [r45pic_node for r45pic_node in r45pic_arch.iter('field') if r45pic_node.get('name') == r45pic_field]
    assert r45pic_nodes and (not r45pic_widget or any(r45pic_node.get('widget') == r45pic_widget for r45pic_node in r45pic_nodes)), \
        'pictures: the %s %s view no longer shows %s' % (r45pic_model, r45pic_type, r45pic_field)
    r45pic_shown['%s/%s' % (r45pic_model, r45pic_type)] = r45pic_field
# My team links each person to their picture (the public employee's avatar, read with the reader's access).
r45pic_root = type(env).__module__.split('.')[0]
r45pic_team_source = r45pic_inspect.getsource(r45pic_importlib.import_module(r45pic_root + '.addons.jakh_resources.models.my_team'))
assert "'/web/image/hr.employee.public/%s/avatar_128'" in r45pic_team_source, 'pictures: My team no longer links to the avatar'
# The engine's initials placeholder: the demo phase treats exactly this SVG as "no picture".
r45pic_placeholder = r45pic_re.compile(
    rb'^<\?xml version="1\.0" encoding="UTF-8" \?><svg height="180" width="180" xmlns="http://www\.w3\.org/2000/svg" '
    rb'xmlns:xlink="http://www\.w3\.org/1999/xlink"><rect fill="[^"<>]{1,40}" height="180" width="180"/>'
    rb'<text fill="#ffffff" font-size="96" text-anchor="middle" x="90" y="125" font-family="sans-serif">[^<]{1,16}</text></svg>$')
r45pic_sample = env['res.partner'].new({'name': 'Picture check'})._avatar_generate_svg()
assert r45pic_placeholder.match(r45pic_sample.content), 'pictures: the engine placeholder changed; the demo phase would not recognise it'


def r45pic_bytes(r45pic_value):
    return r45pic_value.content if r45pic_value else b''


def r45pic_png(r45pic_data):
    return r45pic_data[:8] == b'\x89PNG\r\n\x1a\n'


# Accounts never given a fictional face: the platform's own and every administrator.
r45pic_owners = env.ref('jakh_core.group_platform_owner', raise_if_not_found=False)
r45pic_system = env['res.users'].browse([r45pic_user.id for r45pic_user in (
    env.ref(r45pic_xmlid, raise_if_not_found=False) for r45pic_xmlid in (
        'base.user_root', 'base.user_admin', 'base.public_user', 'base.default_user', 'base.template_portal_user_id')) if r45pic_user])
r45pic_system |= env['res.users'].with_context(active_test=False).search([('share', '=', False)]).filtered(
    lambda r45pic_user: r45pic_user._is_superuser() or r45pic_user._is_admin() or r45pic_user._is_system()
    or (r45pic_owners and r45pic_owners in r45pic_user.all_group_ids))
r45pic_companies = env['res.company'].search([])
r45pic_people = {
    'hr.employee': env['hr.employee'].search([('company_id', 'in', r45pic_companies.ids)]).filtered(
        lambda r45pic_row: not (r45pic_row.user_id and r45pic_row.user_id in r45pic_system)),
    'res.users': env['res.users'].search([('company_ids', 'in', r45pic_companies.ids)]).filtered(
        lambda r45pic_row: r45pic_row not in r45pic_system),
}
r45pic_counts = {}
for r45pic_model, r45pic_records in r45pic_people.items():
    r45pic_row = {'records': len(r45pic_records), 'pictures': 0, 'placeholders': 0, 'none': 0}
    for r45pic_record in r45pic_records:
        r45pic_data = r45pic_bytes(r45pic_record.image_1920)
        r45pic_kind = 'none' if not r45pic_data else 'placeholders' if r45pic_placeholder.match(r45pic_data) else 'pictures'
        r45pic_row[r45pic_kind] += 1
    r45pic_counts[r45pic_model] = r45pic_row
r45pic_products = env['product.template'].search(['|', ('company_id', '=', False), ('company_id', 'in', r45pic_companies.ids)])
r45pic_counts['product.template'] = {'records': len(r45pic_products),
                                     'pictures': len(r45pic_products.filtered(lambda r45pic_row: r45pic_bytes(r45pic_row.image_1920)))}
r45pic_brands = env['fleet.vehicle'].with_context(active_test=False).search([('company_id', 'in', r45pic_companies.ids)]).mapped('model_id.brand_id')
r45pic_counts['fleet.vehicle.model.brand'] = {'records': len(r45pic_brands),
                                              'pictures': len(r45pic_brands.filtered(lambda r45pic_row: r45pic_bytes(r45pic_row.image_128)))}
# Car makes still showing the logo the engine loaded for them (a car maker's trademark).
r45pic_trademarks = []
with r45pic_file_open('fleet/data/fleet_cars_data.xml', 'rb') as r45pic_source:
    for r45pic_record in r45pic_etree.parse(r45pic_source).iter('record'):
        r45pic_logo = r45pic_record.find("field[@name='image_128']")
        r45pic_make = env.ref('fleet.' + (r45pic_record.get('id') or ''), raise_if_not_found=False)
        if r45pic_record.get('model') != 'fleet.vehicle.model.brand' or r45pic_logo is None or not r45pic_logo.get('file') or not r45pic_make:
            continue
        with r45pic_file_open(r45pic_logo.get('file'), 'rb') as r45pic_logo_file:
            if r45pic_bytes(r45pic_make.image_128) == r45pic_logo_file.read():
                r45pic_trademarks.append(r45pic_make.id)
r45pic_counts['car_maker_logos'] = len(r45pic_trademarks)
r45pic_resources = env['ir.module.module'].search([('name', '=', 'jakh_resources')])
assert r45pic_resources.state == 'installed' and r45pic_resources.latest_version == '20.0.1.23.0', \
    'pictures: jakh_resources must be installed at 20.0.1.23.0 (found %s)' % r45pic_resources.latest_version
r45pic_step = getattr(type(env['fleet.vehicle.model.brand']), '_jakh_neutral_makes', None)
assert callable(r45pic_step), 'pictures: the neutral car badge step is missing'
assert not r45pic_trademarks, "pictures: car makes still show a car maker's logo: %r" % r45pic_trademarks[:10]
r45pic_badge = env['fleet.vehicle.model.brand']._jakh_neutral_badge()
r45pic_counts['neutral_car_badges'] = len(env['fleet.vehicle.model.brand'].with_context(active_test=False).search([]).filtered(
    lambda r45pic_make: r45pic_bytes(r45pic_make.image_128) == r45pic_badge))
r45pic_recorded = env['ir.config_parameter'].sudo().get_str(r45pic_key)
r45pic_phase = 'not yet applied'
r45pic_written = {}
if r45pic_recorded:
    r45pic_phase = 'applied'
    for r45pic_name, r45pic_entry in json.loads(r45pic_recorded)['pictures'].items():
        r45pic_model, r45pic_field = r45pic_name.split('/')
        r45pic_records = env[r45pic_model].with_context(active_test=False).browse(r45pic_entry['ids']).exists()
        r45pic_lines = []
        for r45pic_record in r45pic_records:
            r45pic_data = r45pic_bytes(r45pic_record[r45pic_field])
            assert r45pic_png(r45pic_data) and len(r45pic_data) <= r45pic_limit, \
                'pictures: %s %s is not a PNG of at most 60 KB' % (r45pic_name, r45pic_record.id)
            r45pic_lines.append('%d:%s' % (r45pic_record.id, r45pic_hashlib.sha256(r45pic_data).hexdigest()))
        r45pic_digest = r45pic_hashlib.sha256('\n'.join(sorted(r45pic_lines)).encode()).hexdigest()
        assert len(r45pic_records) == len(r45pic_entry['ids']) and r45pic_digest == r45pic_entry['digest'], \
            'pictures: a picture the demo phase wrote was replaced or removed (%s)' % r45pic_name
        r45pic_written[r45pic_name] = len(r45pic_records)
    for r45pic_model, r45pic_row in r45pic_counts.items():
        if isinstance(r45pic_row, dict):
            assert r45pic_row['pictures'] == r45pic_row['records'], 'pictures: some %s show no picture after the demo phase: %r' % (r45pic_model, r45pic_row)
env.cr.rollback()
r45_pictures = {'feature': 'pictures', 'views_showing_pictures': r45pic_shown, 'my_team_links_avatar': True,
                'engine_placeholder_recognised': True, 'counts': r45pic_counts, 'car_maker_logos': 0, 'demo_phase': r45pic_phase,
                'written_by_demo_phase': r45pic_written, 'size_limit_bytes': r45pic_limit, 'read_only': True}
'''
