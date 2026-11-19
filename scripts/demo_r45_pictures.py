"""Pictures across the demonstration data (release R45, 18 November 2026).

The owner asked on 18 November 2026: "i want pictures for all employees and all products across the ERP, and anything
else that can take a picture", generated here, for the next release. The views of every installed app were surveyed
for records whose list, kanban or form shows a picture. In the demonstration database each of them gets a fitting
picture drawn by demo_r45_drawing.py (Pillow only: no download, no stock photo, no image service, no real face, no real
company's logo, no text, so English and Arabic pages show the same picture):

- employees (hr.employee) and the people linked to them or named like them: each employee's work contact, the named
  colleagues' accounts (staff.<designation>) and the View-as accounts of the same person, the other internal and
  portal accounts, and the contact people of clients, suppliers, subcontractors and consultants get an illustrated
  portrait. Site, plant and safety roles wear a hard hat (white for managers, engineers and surveyors, yellow for
  supervisors and foremen, blue for technical trades, green for safety staff, orange for operators and drivers) and a
  high-visibility vest. One person has one portrait everywhere: an employee's own account and work contact show the
  employee's face, as does any internal account of the same name (the View-as account); outside the company a person
  is known by name and organisation.
- clients, suppliers, subcontractors, consultants, banks and other organisations (top-level contacts that are not a
  person; the demonstration data stores them as plain contacts) get a simple fictional logo whose shape follows the
  trade (steel, cement and blocks, electrical, water, glass, timber, safety, banks, plant hire, transport...).
- products (product.template, and each variant of a product with several) get an illustration of the material, the
  plant hire or the service.
- the makes of the demonstration vehicles (fleet.vehicle.model.brand): a vehicle's kanban, list and form show its
  make's picture, so each fictional make shows the type of vehicle it supplies (pickup, staff bus, water tanker).
- the car makes the engine ships with real car makers' logos (fleet data): owner, 19 November 2026, "no car makers'
  trademarks; make and model stay as text". Each make whose picture is still exactly the engine's logo shows one
  neutral car badge instead (a make a customer gave its own picture keeps it).
- discussion channels and surveys without a picture get a simple mark and a site backdrop; a company without a logo
  gets a fictional one.

Never changed: any other picture that is already there (the companies' JAKH logo, the engine's own pictures of
expense categories, badges, payment methods, languages and portal cards); administrators', the platform owner's and
system accounts and their employee records; signatures on orders and deliveries, which are never invented. The
engine's generated initials placeholder (an SVG with one letter that the engine stores when an account is created)
is not a picture: it is replaced by the portrait (owner, 19 November 2026), and counted separately. Plant and equipment (maintenance.equipment,
including personal devices) has no picture field in this engine; vehicles and vehicle models show their make's.

As the platform owner (never superuser), demonstration database only, offline, no mail. Accounting and project-control
rows (every account_* and jakh_project_* table, project_project and project_task) are compared before and after and
must be byte-identical. Default rolls back. Recorded in jakh.sales_demo.r45_pictures.v1; a replay finds it and changes
nothing. verify() is read-only: every picture is still the one written (same digest), drawing it again gives the same
bytes, each is a small PNG, every person, product, organisation and make that shows a picture has one, no car
maker's logo is left, and each
manager's colleague reads the pictures of their team (My team) and the Directory with their own access.
"""
import hashlib
import json
import re
from unittest.mock import patch

from odoo.exceptions import UserError
from lxml import etree
from odoo.tools import SQL, BinaryBytes, file_open
from expand_sales_demo import financial_baseline
from extend_demo_readiness import require_demo
from seed_construction_demo import offline_only
import demo_r45_drawing as drawing

KEY = 'jakh.sales_demo.r45_pictures.v1'
FEATURE = 'pictures'
LANGUAGES = ('en_US', 'ar_001')
# (model, picture field) the phase writes, in the order it writes them.
FIELDS = (('hr.employee', 'image_1920'), ('res.partner', 'image_1920'), ('product.template', 'image_1920'),
          ('product.product', 'image_variant_1920'), ('fleet.vehicle.model.brand', 'image_128'), ('res.company', 'logo'),
          ('discuss.channel', 'image_128'), ('survey.survey', 'background_image'))
# Fields the engine keeps exactly as written (no resizing below 512 px): drawing again must give the stored bytes.
STORED_AS_DRAWN = {('hr.employee', 'image_1920'), ('res.partner', 'image_1920'), ('product.template', 'image_1920'),
                   ('product.product', 'image_variant_1920'), ('res.company', 'logo'), ('survey.survey', 'background_image')}
# The engine's own initials placeholder (base avatar.mixin._avatar_generate_svg): one escaped letter on a colour.
PLACEHOLDER = re.compile(
    rb'^<\?xml version="1\.0" encoding="UTF-8" \?><svg height="180" width="180" xmlns="http://www\.w3\.org/2000/svg" '
    rb'xmlns:xlink="http://www\.w3\.org/1999/xlink"><rect fill="[^"<>]{1,40}" height="180" width="180"/>'
    rb'<text fill="#ffffff" font-size="96" text-anchor="middle" x="90" y="125" font-family="sans-serif">[^<]{1,16}</text></svg>$')
# Accounts that are never given a fictional face: the platform's own (system, public, templates, administrator).
SYSTEM_ACCOUNTS = ('base.user_root', 'base.user_admin', 'base.public_user', 'base.default_user', 'base.template_portal_user_id')
PROTECTED_TABLES = ('project_project', 'project_task')
# The engine's car makes and the logo file each one is loaded with.
ENGINE_MAKES = 'fleet/data/fleet_cars_data.xml'
PROTECTED_PREFIXES = ('account_', 'jakh_project')

# ------------------------------------------------------------------ who wears what

SITE_DEPARTMENTS = ('Site', 'Plant', 'HSE')
SITE_WORDS = ('Site', 'Foreman', 'Supervisor', 'Operator', 'Driver', 'Mechanic', 'Electrician', 'Technician', 'Workshop',
              'Safety', 'HSE', 'Land Surveyor', 'Crane', 'Excavator', 'Rigger', 'Plant')
# Hard hat colours on UAE sites, first match wins.
HAT_WORDS = (('green', ('HSE', 'Safety', 'QA/QC')),
             ('blue', ('Mechanic', 'Electrician', 'MEP', 'Technician', 'Workshop')),
             ('yellow', ('Foreman', 'Supervisor')),
             ('orange', ('Operator', 'Driver', 'Rigger', 'Labourer', 'Helper')),
             ('white', ('Manager', 'Director', 'Engineer', 'Surveyor', 'Inspector')))
SENIOR_WORDS = ('Director', 'Chief')
# The fictional people's first names (the seed and R45's partners phase record no legal sex); anyone else is drawn
# without a beard or long hair.
FEMALE = frozenset((
    'Aisha', 'Alia', 'Amal', 'Amira', 'Anita', 'Anjali', 'Anna', 'Asma', 'Ayesha', 'Carla', 'Claire', 'Dana',
    'Deepa', 'Diana', 'Divya', 'Elena', 'Emma', 'Farah', 'Fatima', 'Grace', 'Hana', 'Hiba', 'Huda', 'Joanna',
    'Kavya', 'Lamia', 'Layla', 'Leena', 'Leila', 'Lina', 'Lubna', 'Maria', 'Mariam', 'Maryam', 'Maya', 'Meera',
    'Mona', 'Nadia', 'Nadine', 'Natalia', 'Noor', 'Nour', 'Noura', 'Priya', 'Rachel', 'Rania', 'Reem', 'Rekha',
    'Rosa', 'Salma', 'Sana', 'Sara', 'Sarah', 'Shabana', 'Shreya', 'Sneha', 'Sofia', 'Sophie', 'Sunita', 'Yasmin',
    'Zainab'))
MALE = frozenset((
    'Abdul', 'Abdullah', 'Adel', 'Adil', 'Ahmad', 'Ahmed', 'Ajay', 'Ali', 'Anil', 'Arif', 'Arjun', 'Babu', 'Bassam',
    'Bilal', 'David', 'Dinesh', 'Elias', 'Fadi', 'Faisal', 'Faris', 'Gareth', 'Gaurav', 'George', 'Hamad', 'Hamza',
    'Hani', 'Hassan', 'Hussain', 'Hussein', 'Ibrahim', 'Imad', 'Imran', 'Jamal', 'James', 'Joel', 'John', 'Jomon',
    'Joseph', 'Kamal', 'Kareem', 'Karim', 'Karthik', 'Kevin', 'Khalid', 'Khalifa', 'Lalith', 'Mahmoud', 'Majid',
    'Manoj', 'Marco', 'Mark', 'Martin', 'Mohammad', 'Mohammed', 'Mustafa', 'Nabil', 'Naveen', 'Neil', 'Omar', 'Paul',
    'Peter', 'Pradeep', 'Prakash', 'Rafiq', 'Rahul', 'Rajesh', 'Ramesh', 'Ranjit', 'Rashed', 'Rashid', 'Ravi',
    'Richard', 'Rizwan', 'Rohan', 'Ronnie', 'Saeed', 'Salem', 'Sami', 'Samir', 'Sanjay', 'Senthil', 'Sergei',
    'Shafiq', 'Stephen', 'Sunil', 'Suresh', 'Tarek', 'Tariq', 'Thomas', 'Tony', 'Victor', 'Vikram', 'Vinod',
    'Waleed', 'Wasim', 'Yousef', 'Youssef', 'Yousuf', 'Zaid', 'Ziad'))

# ------------------------------------------------------------------ organisations and their marks

ORGANISATION_WORDS = frozenset((
    'llc', 'ltd', 'limited', 'inc', 'company', 'group', 'holdings', 'trading', 'supplies', 'supply', 'bank', 'trust',
    'developments', 'development', 'properties', 'homes', 'healthcare', 'hospitality', 'investments', 'retail',
    'logistics', 'parks', 'engineering', 'consultants', 'consultancy', 'systems', 'contracting', 'contractors',
    'waterproofing', 'formwork', 'timber', 'wholesale', 'coatings', 'paints', 'factory', 'ceramics', 'tiles', 'joinery',
    'landscaping', 'piling', 'shoring', 'rental', 'leasing', 'workshop', 'insurance', 'steel', 'cement', 'glass',
    'aluminium', 'electrical', 'plumbing', 'mep', 'trucks', 'motors', 'coachworks', 'services', 'solutions', 'partners',
    'associates', 'authority', 'municipality', 'education', 'equipment', 'facade', 'façade', 'interiors', 'fleet', 'auto'))
# Logo shape by trade, first match wins (lower-case parts of the name).
MARK_WORDS = (
    ('beam', ('steel', 'rebar', 'metal')),
    ('brick', ('cement', 'concrete', 'block', 'brick', 'masonry')),
    ('bolt', ('electrical', 'electric', 'power', 'energy')),
    ('drop', ('plumbing', 'waterproof', 'water', 'mep')),
    ('grid', ('glass', 'aluminium', 'facade', 'façade', 'glazing', 'tiles', 'ceramics')),
    ('leaf', ('timber', 'wood', 'landscap', 'garden')),
    ('shield', ('safety', 'ppe', 'insurance', 'security')),
    ('peaks', ('education', 'school', 'academy', 'university')),
    ('columns', ('bank', 'investment', 'finance', 'trust', 'capital')),
    ('gear', ('piling', 'shoring', 'equipment', 'rental', 'machinery')),
    ('road', ('auto', 'fleet', 'leasing', 'logistics', 'transport', 'trucks', 'motors')),
    ('compass', ('consult', 'engineering', 'design', 'architect', 'survey')),
    ('house', ('homes', 'properties', 'property', 'villa')),
    ('tower', ('developments', 'holdings', 'tower', 'contracting', 'construction', 'building')),
    ('hexagon', ('healthcare', 'health', 'medical', 'clinic', 'retail', 'group')),
    ('sun', ('hospitality', 'hotel', 'resort')),
    ('arch', ('joinery', 'interiors', 'fit-out', 'bridge')),
    ('wave', ('paint', 'coating', 'marine', 'coast', 'harbour')),
)

# ------------------------------------------------------------------ products

# Illustration by what the product is, first match wins: the English name first, then its category.
PRODUCT_WORDS = (
    (('block',), 'blocks'), (('brick',), 'bricks'), (('rebar', 'reinforcement'), 'rebar'),
    (('ready-mix', 'readymix', 'concrete'), 'concrete'), (('cement', 'mortar', 'grout', 'plaster'), 'cement'),
    (('structural steel', 'steel beam', 'steel section'), 'beam'),
    (('survey', 'coordination', 'design', 'drawing', 'engineering'), 'drawing'),
    (('window',), 'window'), (('facade', 'façade', 'curtain wall'), 'facade'), (('glass', 'glazing', 'glazed'), 'glass'),
    (('door', 'joinery', 'carpentry'), 'door'), (('plywood', 'formwork', 'shuttering'), 'plywood'),
    (('timber', 'wood', 'lumber'), 'timber'), (('sand',), 'sand'), (('aggregate', 'gravel', 'crushed'), 'aggregate'),
    (('insulation',), 'insulation'), (('waterproof', 'membrane', 'bitumen'), 'membrane'),
    (('tile', 'ceramic', 'porcelain', 'marble', 'granite'), 'tiles'), (('paint', 'coating', 'primer'), 'paint'),
    (('pipe', 'duct'), 'pipe'), (('cable', 'wire'), 'cable'), (('light', 'lamp', 'luminaire'), 'light'),
    (('hvac', 'air condition', 'chiller', 'mep', 'mechanical'), 'hvac'), (('valve', 'fitting', 'elbow'), 'fitting'),
    (('filter', 'spare'), 'filter'), (('sanitary', 'basin', 'toilet'), 'sanitary'),
    (('switchgear', 'electrical', 'distribution board'), 'panel'), (('helmet', 'hard hat', 'ppe'), 'safety'),
    (('vest',), 'vest'), (('glove',), 'gloves'), (('boot',), 'boots'), (('barrier',), 'barrier'),
    (('fence', 'hoarding'), 'fence'), (('scaffold',), 'scaffold'), (('ladder',), 'ladder'),
    (('diesel', 'fuel', 'petrol', 'lubricant'), 'fuel'), (('excavator', 'dozer', 'loader', 'backhoe'), 'excavator'),
    (('crane',), 'crane'), (('generator',), 'generator'), (('mixer',), 'mixer'), (('piling', 'pile', 'shoring'), 'piling'),
    (('landscap', 'irrigation', 'planting', 'tree'), 'garden'),
    (('truck', 'transport', 'delivery', 'haulage', 'logistics'), 'truck'),
    (('permit', 'consult', 'insurance', 'document', 'report', 'certificate', 'licence', 'license'), 'document'),
    (('kit', 'tool', 'handle'), 'tools'), (('meal', 'food', 'lunch'), 'meal'),
    (('travel', 'accommodation', 'hotel', 'flight'), 'travel'), (('communication', 'phone', 'mobile'), 'phone'),
    (('gift',), 'gift'), (('mileage', 'vehicle'), 'car'), (('down payment', 'deposit', 'advance', 'retention'), 'money'),
    (('timesheet', 'hour', 'manpower', 'labour'), 'clock'), (('laptop', 'computer'), 'laptop'),
    (('furniture', 'desk', 'chair'), 'furniture'),
    (('measured', 'construction work', 'civil work', 'structure', 'fit-out', 'fit out'), 'building'),
    (('package', 'subcontract'), 'subcontract'),
)
# Vehicle type by the make's models, first match wins.
VEHICLE_WORDS = (('pickup', ('pickup', 'pick-up', 'double-cab')), ('bus', ('bus', 'coach')), ('tanker', ('tanker',)),
                 ('truck', ('truck', 'tipper', 'lorry', 'trailer', 'dumper')), ('van', ('van',)), ('plant', ('excavator', 'loader')))
CHANNEL_MARKS = (('shield', ('admin',)), ('tower', ('site', 'project')), ('compass', ('design', 'engineering')))


def first_match(text, rules, default):
    text = (text or '').lower()
    for result, words in rules:
        if any(word in text for word in words):
            return result
    return default

# ------------------------------------------------------------------ reading pictures


def content(value):
    """The bytes of a picture field's value (b'' when empty)."""
    return value.content if value else b''


def is_placeholder(data):
    return bool(data) and bool(PLACEHOLDER.match(data))


def lacks_picture(record, field, *, placeholder_counts_as_empty=False):
    data = content(record[field])
    return not data or (placeholder_counts_as_empty and is_placeholder(data))


def digest(records, field):
    """One SHA-256 over every (id, picture) pair: any picture replaced or removed changes it."""
    lines = sorted('%d:%s' % (record.id, hashlib.sha256(content(record[field])).hexdigest()) for record in records)
    return hashlib.sha256('\n'.join(lines).encode()).hexdigest()


def protected_digest(env):
    """A digest of every row of the accounting and project-control tables: they must stay byte-identical."""
    env.cr.execute(SQL("""SELECT table_name FROM information_schema.tables
                          WHERE table_schema = 'public' AND table_type = 'BASE TABLE'
                            AND (table_name = ANY(%s) OR table_name LIKE 'account\\_%%' OR table_name LIKE 'jakh\\_project%%')
                          ORDER BY table_name""", list(PROTECTED_TABLES)))
    tables = [row[0] for row in env.cr.fetchall()]
    result = {}
    for table in tables:
        env.cr.execute(SQL('SELECT count(*), md5(coalesce(string_agg(t::text, %s ORDER BY t::text), %s)) FROM %s t',
                           '\n', '', SQL.identifier(table)))
        result[table] = list(env.cr.fetchone())
    return result

# ------------------------------------------------------------------ what each record shows


def system_users(env):
    """Accounts never given a fictional face: the platform's own and every administrator."""
    Users = env['res.users'].sudo().with_context(active_test=False)
    fixed = Users.browse([user.id for user in (env.ref(xmlid, raise_if_not_found=False) for xmlid in SYSTEM_ACCOUNTS) if user])
    owners = env.ref('jakh_core.group_platform_owner', raise_if_not_found=False)
    admins = Users.search([('share', '=', False)]).filtered(
        lambda user: user._is_superuser() or user._is_admin() or user._is_system() or (owners and owners in user.all_group_ids))
    return fixed | admins


def gender_of(name, recorded=None):
    if recorded in ('male', 'female'):
        return recorded
    words = (name or '').replace('·', ' ').split()
    first = words[0] if words else ''
    return 'female' if first in FEMALE else 'male' if first in MALE else None


def hat_for(title, department=''):
    title = title or ''
    site = (department or '') in SITE_DEPARTMENTS or any(word in title for word in SITE_WORDS)
    if not site:
        return None
    for colour, words in HAT_WORDS:
        if any(word in title for word in words):
            return colour
    return 'yellow'


def person(seed, name, title='', department='', recorded=None):
    """The portrait of one person: (kind, arguments) for demo_r45_drawing."""
    title = title or ''
    grey = any(word in title for word in SENIOR_WORDS) and drawing.chooser('grey', seed).random() < 0.5
    return ('portrait', {'seed': seed, 'gender': gender_of(name, recorded), 'hat': hat_for(title, department), 'grey': grey})


def looks_like_organisation(partner):
    if partner.is_company or partner.child_ids:
        return True
    words = set(re.findall(r'[\w&-]+', (partner.with_context(lang='en_US').name or '').lower()))
    return bool(words & ORGANISATION_WORDS) or bool(partner.customer_rank or partner.supplier_rank)


def product_motif(template):
    english = template.with_context(lang='en_US')
    motif = first_match(english.name, [(motif, words) for words, motif in PRODUCT_WORDS], None)
    if not motif:
        motif = first_match(english.categ_id.complete_name, [(motif, words) for words, motif in PRODUCT_WORDS], None)
    return motif or ('service' if template.type == 'service' else 'box')


def engine_make_logos(env):
    """{car make id: the engine's logo bytes} for the makes the engine ships (read from its own data file). Read-only."""
    if 'fleet.vehicle.model.brand' not in env:
        return {}
    try:
        with file_open(ENGINE_MAKES, 'rb') as source:
            records = etree.parse(source).iter('record')
            logos = {}
            for record in records:
                field = record.find("field[@name='image_128']")
                if record.get('model') != 'fleet.vehicle.model.brand' or field is None or not field.get('file'):
                    continue
                make = env.ref('fleet.' + record.get('id'), raise_if_not_found=False)
                if make:
                    with file_open(field.get('file'), 'rb') as logo:
                        logos[make.id] = logo.read()
    except FileNotFoundError:
        return {}
    return logos


def is_engine_logo(record, field, logos):
    """True when a car make still shows exactly the logo the engine loaded for it (a car maker's trademark)."""
    return record._name == 'fleet.vehicle.model.brand' and record.id in logos and content(record[field]) == logos[record.id]


def draw(spec):
    kind, arguments = spec
    if kind == 'portrait':
        return drawing.portrait(arguments['seed'], gender=arguments['gender'], hat=arguments['hat'], grey=arguments['grey'])
    if kind == 'product':
        return drawing.product(arguments['motif'], arguments['seed'])
    if kind == 'logo':
        return drawing.logo(arguments['seed'], mark=arguments['mark'])
    if kind == 'vehicle':
        return drawing.vehicle(arguments['type'], arguments['seed'])
    if kind == 'scene':
        return drawing.scene(arguments['seed'])
    if kind == 'make':
        return drawing.make_icon()
    raise UserError('Pictures: unknown kind of picture %s.' % kind)


def plan(env):
    """Every record of the demonstration database that shows a picture, with the picture it should show:
    {(model, field): {record id: (kind, arguments)}}. Read-only."""
    companies = env['res.company'].sudo().search([])
    excluded = system_users(env)
    result = {key: {} for key in FIELDS}
    Employee = env['hr.employee'].sudo().with_context(active_test=True, lang='en_US')
    employees = Employee.search([('company_id', 'in', companies.ids)], order='name, id').filtered(
        lambda row: not (row.user_id and row.user_id in excluded))
    profiles, linked = {}, {}
    for employee in employees:
        recorded = employee.sex if 'sex' in employee._fields else None
        spec = person(employee.name, employee.name, employee.job_title or employee.job_id.name, employee.department_id.name, recorded)
        profiles.setdefault(employee.name, spec)
        result[('hr.employee', 'image_1920')][employee.id] = profiles[employee.name]
        if employee.user_id:
            linked.setdefault(employee.user_id.id, profiles[employee.name])   # the employee's own account: same face
    partners = result[('res.partner', 'image_1920')]
    company_partners = companies.mapped('partner_id')
    excluded_partners = excluded.mapped('partner_id')
    for employee in employees:
        if employee.work_contact_id and employee.work_contact_id not in excluded_partners | company_partners:
            partners[employee.work_contact_id.id] = profiles[employee.name]
    Users = env['res.users'].sudo().with_context(active_test=True, lang='en_US')
    users = Users.search([('company_ids', 'in', companies.ids)], order='login').filtered(lambda user: user not in excluded)
    for user in users:
        partner = user.partner_id
        if partner in company_partners or partner in excluded_partners:
            continue
        if not user.share:
            spec = linked.get(user.id) or profiles.get(user.name) or person(
                user.name, user.name, user.jakh_access_preset_id.name if 'jakh_access_preset_id' in user._fields else '')
            profiles.setdefault(user.name, spec)
            partners[partner.id] = spec
        else:
            organisation = partner.parent_id.with_context(lang='en_US').name or ''
            partners[partner.id] = person('%s · %s' % (partner.name, organisation), partner.name)
    Partner = env['res.partner'].sudo().with_context(active_test=True, lang='en_US')
    contacts = Partner.search(['|', ('company_id', '=', False), ('company_id', 'in', companies.ids), ('type', '=', 'contact')], order='id')
    for partner in contacts:
        if partner.id in partners or partner in company_partners or partner in excluded_partners:
            continue
        if partner.with_context(active_test=False).user_ids:
            continue   # an account the phase does not picture (system, inactive or another database's)
        if partner.parent_id or not looks_like_organisation(partner):
            organisation = partner.parent_id.name or ''
            seed = '%s · %s' % (partner.name, organisation) if organisation else partner.name
            partners[partner.id] = person(seed, partner.name)
        else:
            mark = first_match(partner.name, MARK_WORDS, None)
            partners[partner.id] = ('logo', {'seed': partner.name, 'mark': mark})
    Template = env['product.template'].sudo().with_context(active_test=True, lang='en_US')
    for template in Template.search(['|', ('company_id', '=', False), ('company_id', 'in', companies.ids)], order='id'):
        motif = product_motif(template)
        result[('product.template', 'image_1920')][template.id] = ('product', {'motif': motif, 'seed': template.name})
        if template.product_variant_count > 1:
            for variant in template.product_variant_ids:
                result[('product.product', 'image_variant_1920')][variant.id] = ('product', {'motif': motif, 'seed': variant.display_name})
    if 'fleet.vehicle' in env:
        vehicles = env['fleet.vehicle'].sudo().with_context(active_test=False).search([('company_id', 'in', companies.ids)])
        for brand in vehicles.mapped('model_id.brand_id').sorted('id'):
            models = vehicles.filtered(lambda vehicle: vehicle.model_id.brand_id == brand).mapped('model_id').sorted('id')
            kind = first_match(' '.join(models.with_context(lang='en_US').mapped('name')), VEHICLE_WORDS, 'car')
            result[('fleet.vehicle.model.brand', 'image_128')][brand.id] = ('vehicle', {'type': kind, 'seed': brand.name})
        for make_id in sorted(engine_make_logos(env)):
            result[('fleet.vehicle.model.brand', 'image_128')].setdefault(make_id, ('make', {}))
    for company in companies:
        result[('res.company', 'logo')][company.id] = ('logo', {'seed': company.name, 'mark': 'tower'})
    if 'discuss.channel' in env:
        for channel in env['discuss.channel'].sudo().search([('channel_type', '=', 'channel')], order='id'):
            mark = first_match(channel.with_context(lang='en_US').name, CHANNEL_MARKS, 'grid')
            result[('discuss.channel', 'image_128')][channel.id] = ('logo', {'seed': channel.name, 'mark': mark})
    if 'survey.survey' in env:
        for survey in env['survey.survey'].sudo().search([], order='id'):
            result[('survey.survey', 'background_image')][survey.id] = ('scene', {'seed': survey.with_context(lang='en_US').title})
    return result


def quiet(records):
    return records.with_context(tracking_disable=True, mail_notrack=True, mail_create_nolog=True, mail_auto_subscribe_no_notify=True)


def summary_of(planned):
    kinds = {}
    for specs in planned.values():
        for kind, _arguments in specs.values():
            kinds[kind] = kinds.get(kind, 0) + 1
    return kinds


def apply(env, planned):
    """Write the planned picture wherever the record has none (or only the engine's initials placeholder, or a car
    maker's logo the engine loaded)."""
    written, replaced, kept, largest = {}, {}, {}, 0
    logos = engine_make_logos(env)
    for model, field in FIELDS:
        specs = planned[(model, field)]
        records = env[model].sudo().with_context(active_test=False).browse(sorted(specs)).exists()
        placeholders = model in ('hr.employee', 'res.partner')
        todo = records.filtered(lambda record: lacks_picture(record, field, placeholder_counts_as_empty=placeholders)
                                or is_engine_logo(record, field, logos))
        replaced[model] = len(todo.filtered(lambda record: is_placeholder(content(record[field])) or is_engine_logo(record, field, logos)))
        kept[model] = len(records - todo)
        cache = {}
        for record in todo:
            spec = specs[record.id]
            key = json.dumps(spec, sort_keys=True)
            if key not in cache:
                cache[key] = draw(spec)
            data = cache[key]
            if len(data) > drawing.LIMIT:
                raise UserError('Pictures: a picture for %s %s is larger than 60 KB; nothing was changed.' % (model, record.id))
            largest = max(largest, len(data))
            quiet(record).write({field: BinaryBytes(data, filename='%s-%d.png' % (model.replace('.', '-'), record.id))})
        written[(model, field)] = todo
    env.flush_all()
    return written, replaced, kept, largest


def run(env, *, commit=False):
    params, manifest = require_demo(env)
    prior = params.get_str(KEY)
    if prior:
        result = json.loads(prior)
        emptied = {}
        for key, row in result['pictures'].items():
            model, field = key.split('/')
            records = env[model].sudo().with_context(active_test=False).browse(row['ids']).exists()
            gone = records.filtered(lambda record: lacks_picture(record, field, placeholder_counts_as_empty=True))
            if gone:
                emptied[key] = gone.ids
        if emptied:
            raise UserError('Pictures: pictures written by R45 were removed since (%s); inspect rather than repeat.' % emptied)
        return dict(result, already_present=True)
    env.flush_all()
    before = financial_baseline(env)
    protected_before = protected_digest(env)
    mail_before = set(env['mail.mail'].sudo().search([]).ids)
    messages_before = env['mail.message'].sudo().search_count([])
    with offline_only(), env.cr.savepoint(), patch.object(type(env['mail.thread']), '_notify_thread', return_value={}):
        planned = plan(env)
        written, replaced, kept, largest = apply(env, planned)
        if financial_baseline(env) != before or protected_digest(env) != protected_before:
            raise UserError('Pictures: accounting or project-control rows changed; the transaction is refused.')
        if set(env['mail.mail'].sudo().search([]).ids) != mail_before or env['mail.message'].sudo().search_count([]) != messages_before:
            raise UserError('Pictures: the phase queued mail or wrote a chatter message; the transaction is refused.')
        pictures = {}
        for (model, field), records in written.items():
            kinds = {}
            for record in records:
                kinds[planned[(model, field)][record.id][0]] = kinds.get(planned[(model, field)][record.id][0], 0) + 1
            pictures['%s/%s' % (model, field)] = {'records': len(records), 'ids': sorted(records.ids), 'kinds': kinds,
                                                   'digest': digest(records, field)}
        missing = still_missing(env, planned)
        if missing:
            raise UserError('Pictures: these records still show no picture: %s; the transaction is refused.' % missing)
        trademarks = makers_logos_left(env)
        if trademarks:
            raise UserError('Pictures: car makers\' logos are still shown on makes %s; the transaction is refused.' % trademarks)
        result = {'stage': FEATURE, 'companies': env['res.company'].sudo().search([]).mapped('name'), 'pictures': pictures,
                  'placeholders_replaced': {model: count for model, count in replaced.items() if count and model != 'fleet.vehicle.model.brand'},
                  'car_maker_logos_replaced': replaced.get('fleet.vehicle.model.brand', 0), 'car_maker_logos_left': 0,
                  'already_pictured_kept': {model: count for model, count in kept.items() if count},
                  'planned': summary_of(planned), 'largest_bytes': largest, 'size_limit_bytes': drawing.LIMIT,
                  'not_pictured': not_pictured(env), 'accounting_and_project_facts_unchanged': True,
                  'protected_tables_compared': len(protected_before), 'mail_queued': False, 'invitations_sent': False}
        params.set_str(KEY, json.dumps(result, sort_keys=True, default=str))
    if commit:
        env.cr.commit()
    else:
        env.cr.rollback()
        env.invalidate_all()
    return result


def still_missing(env, planned):
    """Planned records that still show no picture (the initials placeholder counts as none): {model/field: ids}."""
    missing = {}
    for (model, field), specs in planned.items():
        records = env[model].sudo().with_context(active_test=False).browse(sorted(specs)).exists()
        placeholders = model in ('hr.employee', 'res.partner')
        empty = records.filtered(lambda record: lacks_picture(record, field, placeholder_counts_as_empty=placeholders))
        if empty:
            missing['%s/%s' % (model, field)] = empty.ids[:20]
    return missing


def makers_logos_left(env):
    """Ids of car makes that still show the engine's car maker logo (must be none after the phase). Read-only."""
    logos = engine_make_logos(env)
    makes = env['fleet.vehicle.model.brand'].sudo().with_context(active_test=False).browse(sorted(logos)).exists() if logos else []
    return [make.id for make in makes if is_engine_logo(make, 'image_128', logos)]


def not_pictured(env):
    """What can show no picture in this engine, counted: plant and equipment, and vehicles (they show their make's)."""
    result = {}
    if 'maintenance.equipment' in env:
        Equipment = env['maintenance.equipment']
        result['maintenance.equipment'] = {'records': Equipment.sudo().search_count([]),
                                           'picture_field': any(field.type == 'binary' and field.name.startswith(('image', 'avatar'))
                                                                for field in Equipment._fields.values())}
    if 'fleet.vehicle' in env:
        result['fleet.vehicle'] = {'records': env['fleet.vehicle'].sudo().search_count([]), 'shows': 'its make (fleet.vehicle.model.brand)'}
    return result

# ------------------------------------------------------------------ verification (read-only)


def png_facts(data):
    """(width, height, chunk types) of a PNG, read from its header; never decodes pixels."""
    if data[:8] != b'\x89PNG\r\n\x1a\n':
        return None
    position, chunks, size = 8, [], None
    while position + 8 <= len(data):
        length = int.from_bytes(data[position:position + 4], 'big')
        kind = data[position + 4:position + 8].decode('latin-1')
        if kind == 'IHDR':
            size = (int.from_bytes(data[position + 8:position + 12], 'big'), int.from_bytes(data[position + 12:position + 16], 'big'))
        chunks.append(kind)
        position += 12 + length
    return size, chunks


def readers(env, codes):
    """The named colleagues (staff.<designation>) of these designations, as View as opens them."""
    from demo_r44_team import colleagues_of
    found = colleagues_of(env)
    return {code: found[code] for code in codes if code in found}


def team_pictures(env, user, lang, unpictured):
    """As ``user``, in ``lang``: My team's people and the pictures it links to, and the Directory's cards (the public
    employees the user may read), each read with the user's own access. ``unpictured``: the ids of administrators'
    own employee records, which keep no fictional face."""
    context = {'lang': lang, 'allowed_company_ids': [user.company_id.id], 'tz': user.tz or 'Asia/Dubai'}
    env.invalidate_all()
    data = env['jakh.my.team'].with_user(user).with_context(**context).get_data()
    Public = env['hr.employee.public'].with_user(user).with_context(**context)
    team = Public.browse([row['id'] for row in data['people'] if row['id'] not in unpictured])
    linked = all(row['avatar'] == '/web/image/hr.employee.public/%s/avatar_128' % row['id'] for row in data['people'])
    team_drawn = [is_png(content(row.avatar_128)) for row in team]
    directory = Public.search([('company_id', '=', user.company_id.id), ('id', 'not in', list(unpictured))])
    directory_drawn = [is_png(content(row.image_256)) for row in directory]
    return {'team': len(team), 'team_with_pictures': sum(team_drawn), 'links_to_avatar': linked,
            'directory': len(directory), 'directory_with_pictures': sum(directory_drawn)}


COUNTED_TABLES = ('ir_attachment', 'res_partner', 'hr_employee', 'product_template', 'mail_message', 'mail_mail')


def row_counts(env):
    """(rows, highest id, last write) of the tables a picture would touch: verification must leave them as they were."""
    result = {}
    for table in COUNTED_TABLES:
        env.cr.execute(SQL('SELECT count(*), coalesce(max(id), 0), max(write_date)::text FROM %s', SQL.identifier(table)))
        result[table] = list(env.cr.fetchone())
    return result


def is_png(data):
    return data[:8] == b'\x89PNG\r\n\x1a\n'


def verify(env):
    """Read-only: every picture R45 wrote is still there (same digest), drawing it again gives the same bytes, each is
    a small PNG without text chunks, nothing that shows a picture lacks one, the same person has the same portrait as
    an employee, a named colleague and a View-as account, and each manager position's colleague reads its team's and
    the Directory's pictures in English and Arabic with its own access. The caller rolls back."""
    params, _manifest = require_demo(env)
    if not params.get_str(KEY):
        raise UserError('Pictures: the demo phase has not been applied; verification never applies it.')
    recorded = json.loads(params.get_str(KEY))
    rows_before = row_counts(env)
    planned = plan(env)
    problems, redrawn, sizes = [], 0, []
    for key, row in recorded['pictures'].items():
        model, field = key.split('/')
        records = env[model].sudo().with_context(active_test=False).browse(row['ids']).exists()
        if len(records) != len(row['ids']):
            problems.append('%s: %d recorded records no longer exist' % (key, len(row['ids']) - len(records)))
        if digest(records, field) != row['digest']:
            problems.append('%s: a picture written by R45 was replaced or removed' % key)
        for record in records:
            data = content(record[field])
            facts = png_facts(data)
            if not facts or set(facts[1]) - {'IHDR', 'PLTE', 'tRNS', 'IDAT', 'IEND'}:
                problems.append('%s %d: not a plain PNG' % (key, record.id))
                continue
            if len(data) > drawing.LIMIT:
                problems.append('%s %d: %d bytes' % (key, record.id, len(data)))
            sizes.append(len(data))
            spec = planned[(model, field)].get(record.id)
            if (model, field) in STORED_AS_DRAWN and spec:
                if draw(spec) != data:
                    problems.append('%s %d: drawing it again gives other bytes' % (key, record.id))
                redrawn += 1
    if problems:
        raise UserError('Pictures: %s' % problems[:20])
    missing = still_missing(env, planned)
    if missing:
        raise UserError('Pictures: these records show no picture: %s' % missing)
    if makers_logos_left(env):
        raise UserError('Pictures: car makers\' logos are still shown on makes %s.' % makers_logos_left(env))
    # One person, one portrait: an employee, its work contact, its own account (a named colleague's) and any internal
    # account of the same name (the View-as account) show the same bytes.
    Employee = env['hr.employee'].sudo()
    Users = env['res.users'].sudo()
    same = 0
    for employee in Employee.browse(list(planned[('hr.employee', 'image_1920')])):
        faces = {content(employee.image_1920)}
        for partner in employee.work_contact_id | employee.user_id.partner_id:
            if partner.id in planned[('res.partner', 'image_1920')]:
                faces.add(content(partner.image_1920))
        for user in Users.search([('name', '=', employee.name), ('share', '=', False)]):
            if user.partner_id.id in planned[('res.partner', 'image_1920')]:
                faces.add(content(user.partner_id.image_1920))
        if len(faces) != 1:
            problems.append('%s has %d different portraits' % (employee.name, len(faces)))
        same += 1
    if problems:
        raise UserError('Pictures: %s' % problems[:20])
    from demo_r44_team import MANAGER_POSITIONS
    unpictured = set(Employee.with_context(active_test=False).search([('user_id', 'in', system_users(env).ids)]).ids)
    pages = {}
    for code, user in readers(env, MANAGER_POSITIONS + ('site_engineer',)).items():
        for lang in LANGUAGES:
            page = team_pictures(env, user, lang, unpictured)
            pages['%s/%s' % (code, lang)] = page
            if not page['links_to_avatar'] or page['team_with_pictures'] != page['team'] \
                    or page['directory_with_pictures'] != page['directory'] or not page['directory']:
                problems.append('%s (%s) does not read every picture: %s' % (code, lang, page))
    if problems:
        raise UserError('Pictures: %s' % problems[:20])
    replay = run(env)
    if replay.get('already_present') is not True:
        raise UserError('Pictures: the replay must change nothing.')
    env.flush_all()
    if row_counts(env) != rows_before:
        raise UserError('Pictures: verification wrote rows (%s, was %s).' % (row_counts(env), rows_before))
    return {'stage': FEATURE + '-verification', 'pictures': {key: row['records'] for key, row in recorded['pictures'].items()},
            'redrawn_identical': redrawn, 'largest_bytes': max(sizes) if sizes else 0, 'size_limit_bytes': drawing.LIMIT,
            'people_with_one_portrait': same, 'pages': pages, 'records_without_picture': 0, 'car_maker_logos_left': 0,
            'administrators_employees_without_picture': len(unpictured),
            'read_only_transaction': True, 'new_rows_created': 0, 'browser_acceptance_completed': False}
