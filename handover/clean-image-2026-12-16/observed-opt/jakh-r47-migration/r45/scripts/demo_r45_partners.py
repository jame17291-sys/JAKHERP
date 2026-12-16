"""Presentable clients, suppliers, subcontractors, consultants and banks (release R45, 18 November 2026).

The owner, 18 November 2026: "vendor screen is empty, no examples, no filled data, no logs, no email history,
etc, make it presentable". The demonstration's organisations were seeded with a name and a country only: no
address, phone, email, tax number, payment terms, buyer, contact people, notes or history.

This phase, as the platform owner (never superuser), in the sales-demo company only, offline, with no mail,
no notification and no invitation, gives each organisation the seed created (PROFILES, by name) a complete
FICTIONAL profile:

- company type, a UAE address (a fictional unit in a named district), phone, email and website;
- a tax registration number (TRN) that is clearly fictional: ten zeros after "1" (never a real one);
- payment terms (sale for clients, purchase for the others), salesperson or buyer (a named colleague),
  purchase currency (AED) and the incoterm where goods are delivered;
- tags in English and Arabic, contact people with their job positions, internal notes and, for those who are
  paid, a bank account numbered "DEMO ..." at one of the demonstration's fictional banks;
- a believable history in the chatter, consistent with the records: prequalification or registration, the
  supplier's real purchase orders ("RFQ sent", "Quotation received" with the order's amount), the client's
  real tenders and projects, logged calls and meetings (done activities), "Email received" notes; one
  planned activity each; past and upcoming meetings in the calendar (the upcoming ones move with the
  demonstration calendar every night).

Emails and websites use the reserved ".example" domain; phone numbers are "+971 <area> 000 <nnnn>", which no
UAE subscriber number can be (a subscriber number never starts with 0). Names of people and organisations
are fictional. Only empty fields are filled: a value someone typed is never overwritten. Dates are UAE
working days (scripts/uae_calendar.py), in Dubai office hours, never in the future for something that
happened. Partner and contact pictures are written by the pictures phase (demo_r45_pictures), not here.

Accounting and project-control rows are compared before and after and must be unchanged; no mail is queued,
nobody is notified and no Discuss channel is created. Default rolls back. Recorded in KEY; a replay finds it
and changes nothing. verify() is read-only: every organisation of PROFILES has a complete profile, every
value written is still there, every contact detail is fictional, every history entry is by a named
colleague on a working day and was neither mailed nor notified, and a replay changes nothing.
"""
import datetime
import json
import re
from unittest.mock import patch

from odoo import Command
from odoo.exceptions import UserError
from odoo.tools import SQL
from expand_sales_demo import financial_baseline
from extend_demo_readiness import require_demo
from seed_construction_demo import offline_only
import uae_calendar

KEY = 'jakh.sales_demo.r45_partners.v1'
FEATURE = 'partners'
STAFF = 'staff.'
DUBAI_OFFSET = datetime.timedelta(hours=4)  # Asia/Dubai has no daylight saving
PHONE = re.compile(r'^\+971 [2-9] 000 \d{4}$')
TRN = re.compile(r'^1000000000\d{4}3$')
EMIRATES = {'DU': ('Dubai', 4), 'AZ': ('Abu Dhabi', 2), 'SH': ('Sharjah', 6), 'RK': ('Ras Al Khaimah', 7)}

# key: (English, Arabic). Existing tags are reused by their English name.
TAGS = {
    'client': ('Construction client', 'عميل مقاولات'), 'supplier': ('Supplier', 'مورد'),
    'subcontractor': ('Subcontractor', 'مقاول من الباطن'), 'consultant': ('Project consultant', 'استشاري المشروع'),
    'bank': ('Bank', 'بنك'), 'approved': ('Approved vendor', 'مورد معتمد'), 'prequalified': ('Prequalified', 'مؤهل مسبقاً'),
    'key': ('Key account', 'عميل رئيسي'), 'framework': ('Framework agreement', 'اتفاقية إطارية'),
    'concrete': ('Concrete', 'خرسانة'), 'steel': ('Steel', 'حديد'), 'blocks': ('Blockwork', 'طابوق'),
    'cement': ('Cement', 'إسمنت'), 'timber': ('Timber & formwork', 'أخشاب وقوالب'), 'electrical': ('Electrical', 'كهرباء'),
    'plumbing': ('Plumbing', 'سباكة'), 'paints': ('Paints & coatings', 'دهانات وطلاءات'),
    'glass': ('Glass & aluminium', 'زجاج وألمنيوم'), 'plant': ('Plant hire', 'تأجير معدات'),
    'ppe': ('PPE & safety', 'معدات الوقاية والسلامة'), 'tiles': ('Tiles & ceramics', 'بلاط وسيراميك'),
    'mep': ('MEP', 'أعمال كهروميكانيكية'), 'waterproofing': ('Waterproofing', 'عزل مائي'), 'facade': ('Façade', 'واجهات'),
    'landscaping': ('Landscaping', 'تنسيق حدائق'), 'joinery': ('Joinery', 'نجارة'), 'piling': ('Piling', 'خوازيق'),
    'fleet': ('Fleet services', 'خدمات الأسطول'), 'insurance': ('Insurance', 'تأمين'),
    'residential': ('Residential', 'سكني'), 'education': ('Education', 'تعليم'), 'logistics': ('Logistics', 'لوجستيات'),
    'retail': ('Retail', 'تجزئة'), 'healthcare': ('Healthcare', 'رعاية صحية'), 'hospitality': ('Hospitality', 'ضيافة'),
    'investment': ('Investment', 'استثمار'), 'engineering': ('Engineering', 'هندسة'),
}

# Payment terms by their English name (account module data).
TERMS = {'30': '30 Days', '45': '45 Days', 'eom': 'End of Following Month', '15': '15 Days', 'now': 'Immediate Payment'}


def P(role, slug, ref, emirate, street, area, tags, contacts, term=None, **extra):
    return dict(role=role, slug=slug, ref=ref, emirate=emirate, street=street, area=area, tags=tags,
                contacts=contacts, term=term, **extra)


# Organisation name -> profile. ``goods``: what a supplier sells or a subcontractor builds; ``lead``: working
# days from order to delivery; ``topic``: the latest email; ``incoterm``: delivered goods only.
PROFILES = {
    # Clients (salesperson: the commercial or tendering manager)
    'Crescent Bay Developments': P('client', 'crescentbay', 'CL-001', 'DU', 'Office 1204, Building 7', 'Business Bay',
        ['residential', 'key'], [('Hana Mubarak', 'Development Director'), ('Stephen Clarke', 'Project Director'),
                                 ('Joanna Mendes', 'Accounts Payable Officer')], '30', sales='commercial_manager'),
    'Sand Dune Properties': P('client', 'sanddune', 'CL-002', 'DU', 'Office 508, Building 2', 'Al Barsha 1',
        ['residential'], [('Faris Al Amiri', 'Asset Manager'), ('Leena Joseph', 'Contracts Administrator')], 'eom',
        sales='tendering_manager'),
    'Marina Gate Holdings': P('client', 'marinagate', 'CL-003', 'DU', 'Office 2101, Tower B', 'Dubai Marina',
        ['residential', 'key'], [('Tarek Nassar', 'Development Manager'), ('Meera Chandran', 'Finance Manager')], '30',
        sales='commercial_manager'),
    'Al Qudra Education Trust': P('client', 'alqudra-education', 'CL-004', 'DU', 'Office 14, Block C', 'Al Qudra',
        ['education'], [('Noura Al Falasi', 'Facilities Director'), ('Richard Hughes', 'Estates Manager')], '45',
        sales='commercial_manager'),
    'Harbour Logistics Parks': P('client', 'harbourlogistics', 'CL-005', 'DU', 'Warehouse 3, Plot 19',
        'Jebel Ali Industrial Area 1', ['logistics'], [('Vikram Bose', 'Development Manager'),
                                                       ('Alia Darwish', 'Procurement Lead')], '30', sales='commercial_manager'),
    'Oasis Retail Group': P('client', 'oasisretail', 'CL-006', 'SH', 'Office 610, Building 4', 'Al Majaz',
        ['retail'], [('Ziad Matar', 'Fit-out Manager'), ('Maria Santos', 'Accounts Payable Officer')], '45',
        sales='tendering_manager'),
    'Silver Palm Investments': P('client', 'silverpalm', 'CL-007', 'AZ', 'Office 902, Tower 2', 'Al Reem Island',
        ['investment', 'residential'], [('Saeed Al Ketbi', 'Investment Director'), ('Claire Bennett', 'Project Coordinator')],
        'eom', sales='tendering_manager'),
    'Emirates Hills Homes': P('client', 'emirateshillshomes', 'CL-008', 'DU', 'Office 305, Building 11', 'Al Sufouh',
        ['residential'], [('Mona Fawzi', "Owner's Representative"), ('Arjun Menon', 'Project Engineer')], 'eom',
        sales='tendering_manager'),
    'Creekside Healthcare': P('client', 'creeksidehealth', 'CL-009', 'DU', 'Office 112, Building 5', 'Dubai Healthcare City',
        ['healthcare'], [('Yasmin Sabbagh', 'Clinical Operations Director'), ('Paul Okafor', 'Facilities Manager')], '45',
        sales='commercial_manager'),
    'Desert Star Hospitality': P('client', 'desertstar', 'CL-010', 'RK', 'Office 401, Building 3', 'Al Hamra',
        ['hospitality'], [('Sami Rahal', 'Director of Engineering'), ('Elena Petrova', 'Purchasing Manager')], 'eom',
        sales='tendering_manager'),
    # Suppliers (buyer: the procurement officer or the purchase manager)
    'Gulf Building Supplies Trading': P('supplier', 'gulfbuildingsupplies', 'SU-001', 'DU', 'Warehouse 21, Street 16',
        'Al Quoz Industrial Area 3', ['concrete', 'approved', 'framework'],
        [('Sanjay Kapoor', 'Sales Manager'), ('Rashed Al Marri', 'Credit Controller')], '30', buyer='procurement',
        goods='concrete, blocks and general building materials', lead=2, incoterm='DAP',
        topic='revised price list from 1 December; ready-mix prices unchanged for orders confirmed this month.'),
    'Arabian Steel Rebar Trading': P('supplier', 'arabiansteelrebar', 'SU-002', 'DU', 'Yard 7, Street 5',
        'Jebel Ali Industrial Area 2', ['steel', 'approved'], [('Naveen Reddy', 'Key Account Manager'),
                                                              ('Omar Shaheen', 'Logistics Coordinator')], '45',
        buyer='purchase_manager', goods='reinforcement steel, cut and bent to schedule', lead=5, incoterm='DAP',
        topic='mill certificates for the last delivery and the cut-and-bend schedule for the next pour.'),
    'Jebel Ali Blocks Factory': P('supplier', 'jebelaliblocks', 'SU-003', 'DU', 'Plot 33, Street 8',
        'Jebel Ali Industrial Area 1', ['blocks', 'approved'], [('Abdullah Rashid', 'Factory Sales Manager'),
                                                               ('Joel Pereira', 'Dispatch Supervisor')], '30',
        buyer='procurement', goods='concrete blocks (hollow and solid)', lead=3, incoterm='DAP',
        topic='curing test results for batch 46 and the delivery slots for next week.'),
    'Emirates Cement Supplies': P('supplier', 'emiratescement', 'SU-004', 'SH', 'Warehouse 9, Street 12',
        'Industrial Area 13', ['cement', 'approved', 'framework'], [('Khalifa Al Dhaheri', 'Regional Sales Manager'),
                                                                    ('Anita George', 'Customer Service Officer')], '45',
        buyer='purchase_manager', goods='bagged and bulk cement', lead=2, incoterm='DAP',
        topic='quarterly rebate statement and the bulk tanker schedule for December.'),
    'Coastal Timber & Formwork': P('supplier', 'coastaltimber', 'SU-005', 'SH', 'Yard 4, Street 21', 'Al Sajaa Industrial Area',
        ['timber'], [('Martin Novak', 'Branch Manager'), ('Rafiq Islam', 'Sales Executive')], '30', buyer='procurement',
        goods='plywood, timber and formwork accessories', lead=3, incoterm='DAP',
        topic='plywood shuttering stock available for collection from the yard.'),
    'Delta Electrical Wholesale': P('supplier', 'deltaelectrical', 'SU-006', 'DU', 'Shop 6, Building 14',
        'Al Qusais Industrial Area 2', ['electrical'], [('Suresh Menon', 'Projects Sales Engineer'),
                                                        ('Hiba Younes', 'Quotations Coordinator')], '30',
        buyer='procurement', goods='cables, conduits and distribution boards', lead=4, incoterm='DAP',
        topic='authority-approved cable data sheets for the consultant submittal.'),
    'Falcon Plumbing Supplies': P('supplier', 'falconplumbing', 'SU-007', 'DU', 'Warehouse 15, Street 7',
        'Ras Al Khor Industrial Area 1', ['plumbing'], [('Tony Abraham', 'Sales Manager'),
                                                        ('Fadi Sleiman', 'Technical Support Engineer')], '30',
        buyer='procurement', goods='pipes, fittings and sanitary ware', lead=4, incoterm='DAP',
        topic='lead time for the imported mixers extended by one week.'),
    'Horizon Paints & Coatings': P('supplier', 'horizonpaints', 'SU-008', 'DU', 'Warehouse 2, Street 30',
        'Dubai Investments Park 1', ['paints'], [('Natalia Ivanova', 'Specification Manager'),
                                                 ('Rahul Bhatia', 'Area Sales Manager')], '30', buyer='procurement',
        goods='paints, primers and protective coatings', lead=3, incoterm='DAP',
        topic='colour samples for the show villa and the warranty letter template.'),
    'Prime Glass & Aluminium': P('supplier', 'primeglass', 'SU-009', 'AZ', 'Factory 11, Street 4', 'Mussafah Industrial Area',
        ['glass'], [('Yousuf Al Shamsi', 'Commercial Manager'), ('Liam O’Connor', 'Estimating Engineer')], '45',
        buyer='purchase_manager', goods='glazing units and aluminium sections', lead=15, incoterm='DAP',
        topic='shop drawings revision B for the podium glazing.'),
    'Al Wasl Equipment Rental': P('supplier', 'alwaslrental', 'SU-010', 'DU', 'Yard 18, Street 9', 'Al Quoz Industrial Area 4',
        ['plant'], [('Imad Haidar', 'Rental Manager'), ('Ronnie Castillo', 'Fleet Dispatcher')], 'eom', buyer='purchase_manager',
        goods='plant hire: excavators, loaders and generators', lead=1,
        meeting='Meeting with %s at their yard in Al Quoz: available fleet and inspection certificates reviewed.',
        topic='off-hire confirmation and the third-party inspection certificate for the telehandler.'),
    'Safety First PPE Trading': P('supplier', 'safetyfirstppe', 'SU-011', 'DU', 'Shop 3, Building 8', 'Deira',
        ['ppe'], [('Shabana Begum', 'Sales Coordinator'), ('George Mathai', 'Branch Manager')], '15', buyer='procurement',
        goods='personal protective equipment', lead=2, incoterm='DAP',
        topic='summer heat-stress kit prices and the size chart for the new coveralls.'),
    'Metro Tiles & Ceramics': P('supplier', 'metrotiles', 'SU-012', 'DU', 'Showroom 5, Building 2', 'Al Quoz Industrial Area 1',
        ['tiles'], [('Carla Rossi', 'Showroom Manager'), ('Jamal Odeh', 'Project Sales Executive')], '30', buyer='procurement',
        goods='porcelain tiles, adhesives and grout', lead=6, incoterm='DAP',
        topic='batch shade numbers for the remaining porcelain tiles.'),
    'Al Quoz Auto Workshop': P('supplier', 'alquozauto', 'SU-013', 'DU', 'Workshop 12, Street 18', 'Al Quoz Industrial Area 2',
        ['fleet'], [('Rajesh Nambiar', 'Service Advisor')], '30', buyer='purchase_manager',
        goods='vehicle servicing and repairs', lead=1, topic='service report and the next service due date for the pickups.',
        meeting='Visit to the workshop with %s: service bays, parts stock and turnaround times reviewed.',
        call='Call with %s: the pickup due for service can be booked in on Monday morning.'),
    'Sandstone Insurance': P('supplier', 'sandstone-insurance', 'SU-014', 'DU', 'Office 702, Building 1', 'Port Saeed',
        ['insurance'], [('Diana Shaw', 'Account Executive')], '30', buyer='purchase_manager',
        goods='motor and contractor’s all-risks insurance', lead=1,
        topic='renewal terms for the motor fleet policy.',
        meeting='Meeting with %s: renewal of the motor fleet and contractor\u2019s all-risks policies reviewed.',
        call='Call with %s: the claim for the damaged pickup windscreen was approved.'),
    'Dunes Fleet Leasing': P('supplier', 'dunesfleet', 'SU-015', 'DU', 'Office 210, Building 6', 'Al Garhoud',
        ['fleet'], [('Majid Al Hosani', 'Corporate Leasing Manager')], 'eom', buyer='purchase_manager',
        goods='leased pickups and staff buses', lead=5, topic='replacement vehicle offer for the bus due for its major service.',
        meeting='Meeting with %s: lease terms and the replacement vehicle policy reviewed.',
        call='Call with %s: a replacement pickup is available while the leased one is serviced.'),
    # Subcontractors (buyer: the subcontract manager)
    'Skyline MEP Contracting': P('subcontractor', 'skylinemep', 'SC-001', 'DU', 'Office 801, Building 9', 'Al Barsha Heights',
        ['mep', 'prequalified'], [('Hussein Jaber', 'Managing Director'), ('Pradeep Shetty', 'MEP Project Manager'),
                                  ('Ayesha Kamal', 'HSE Officer')], '30', buyer='subcontractor_manager',
        goods='MEP installation', lead=10, crew='24 technicians and 3 supervisors',
        topic='revised testing and commissioning programme for the villas.'),
    'BlueShield Waterproofing': P('subcontractor', 'blueshieldwp', 'SC-002', 'DU', 'Warehouse 6, Street 11',
        'Al Quoz Industrial Area 4', ['waterproofing', 'prequalified'], [('Marco Bianchi', 'Operations Manager')], '30',
        buyer='subcontractor_manager', goods='waterproofing', lead=5, crew='8 applicators and a foreman',
        topic='flood test record for the podium deck, ready for the consultant.'),
    'Apex Facade Systems': P('subcontractor', 'apexfacade', 'SC-003', 'DU', 'Factory 2, Street 15', 'Dubai Investments Park 2',
        ['facade', 'prequalified'], [('Gareth Evans', 'Projects Director'), ('Lina Shami', 'Design Coordinator')], '30',
        buyer='subcontractor_manager', goods='façade and glazing', lead=20, crew='12 installers and a crane crew',
        topic='revised method statement for the curtain wall installation.'),
    'Greenline Landscaping': P('subcontractor', 'greenline', 'SC-004', 'DU', 'Nursery Plot 4', 'Al Warsan 3',
        ['landscaping', 'prequalified'], [('Ahmad Sultan', 'General Manager'), ('Rosa Delgado', 'Irrigation Engineer')], '30',
        buyer='subcontractor_manager', goods='landscaping and irrigation', lead=7, crew='10 landscapers',
        topic='plant schedule and the irrigation shop drawings.'),
    'Precision Joinery': P('subcontractor', 'precisionjoinery', 'SC-005', 'SH', 'Workshop 8, Street 3', 'Industrial Area 15',
        ['joinery', 'prequalified'], [('Bassam Hijazi', 'Workshop Manager'), ('Neil Fraser', 'Project Manager')], '30',
        buyer='subcontractor_manager', goods='joinery (doors, wardrobes and kitchens)', lead=15, crew='6 fitters',
        topic='door hardware samples for approval and the delivery sequence by floor.'),
    'Titan Piling & Shoring': P('subcontractor', 'titanpiling', 'SC-006', 'AZ', 'Yard 12, Street 6', 'Mussafah Industrial Area',
        ['piling', 'prequalified'], [('Sergei Volkov', 'Geotechnical Engineer'), ('Adil Bashir', 'Site Manager')], '30',
        buyer='subcontractor_manager', goods='piling and shoring', lead=10, crew='a piling rig crew of 7',
        topic='pile integrity test results for grid C.'),
    # Consultants (contact: the technical engineer)
    'Al Noor Engineering Consultants': P('consultant', 'alnoor-engineering', 'CO-001', 'DU', 'Office 1502, Building 3',
        'Trade Centre 2', ['engineering'], [('Farah Al Zaabi', 'Project Director')], '30', owner='technical_engineer'),
    'Coastline MEP Consultants': P('consultant', 'coastline-mep', 'CO-002', 'DU', 'Office 604, Building 12', 'Al Barsha 1',
        ['engineering', 'mep'], [('Victor Lim', 'Lead MEP Engineer')], '30', owner='technical_engineer'),
    # Banks (contact: the chief financial officer)
    'Gulf Commercial Bank': P('bank', 'gulfcommercialbank', 'BK-001', 'DU', 'Branch office, Building 1', 'Al Karama',
        [], [('Nadine Sarkis', 'Relationship Manager'), ('Kiran Patel', 'Trade Finance Officer')], owner='cfo'),
    'Emirates Trade Bank': P('bank', 'emiratestradebank', 'BK-002', 'AZ', 'Branch office, Building 4', 'Al Khalidiyah',
        [], [('Hamad Al Blooshi', 'Corporate Banking Manager'), ('Sofia Marques', 'Guarantees Officer')], owner='cfo'),
}
# The supplier R43 renamed (demo_walkthrough_fixes); a database before R43 still has the seed's name.
ALIASES = {'Gulf Readymix Concrete': 'Gulf Building Supplies Trading'}
ROLE_TAG = {'client': 'client', 'supplier': 'supplier', 'subcontractor': 'subcontractor', 'consultant': 'consultant',
            'bank': 'bank'}
PAID = ('supplier', 'subcontractor', 'consultant')
BANK_FOR = {'supplier': 'Gulf Commercial Bank', 'subcontractor': 'Emirates Trade Bank', 'consultant': 'Gulf Commercial Bank'}
# Who writes each role's history, and who owns its planned activity.
OWNER = {'client': 'sales', 'supplier': 'buyer', 'subcontractor': 'buyer', 'consultant': 'owner', 'bank': 'owner'}


# --------------------------------------------------------------------------------------------- helpers

def today_in_dubai():
    return (datetime.datetime.utcnow() + DUBAI_OFFSET).date()


def at(day, hour, minute=0):
    """A Dubai office time on ``day``, as the naive UTC the database stores."""
    return datetime.datetime.combine(day, datetime.time(hour, minute)) - DUBAI_OFFSET


def past(today, days, hour, minute=0):
    """A working day ``days`` calendar days before ``today`` (or the working day before it), at that time."""
    return at(uae_calendar.working_day(today - datetime.timedelta(days=days)), hour, minute)


def ahead(today, days):
    """The first working day on or after ``days`` calendar days from ``today``."""
    day = today + datetime.timedelta(days=days)
    while not uae_calendar.is_working_day(day):
        day += datetime.timedelta(days=1)
    return day


def money(amount):
    return 'AED {:,.2f}'.format(amount)


def email_of(name, slug):
    local = re.sub(r'[^a-z]+', '.', name.lower().replace('’', '')).strip('.')
    return '%s@%s.example' % (local, slug)


def colleague(env, code):
    return env['res.users'].sudo().search([('login', '=', STAFF + code), ('share', '=', False), ('active', '=', True)], limit=1)


def organisations(env, company):
    """[(partner, name in PROFILES)] of the sales-demo company, in PROFILES order."""
    Partner = env['res.partner'].with_context(active_test=False)
    found = []
    for name in PROFILES:
        names = [name] + [old for old, new in ALIASES.items() if new == name]
        names += [value + ' (Demo)' for value in tuple(names) if not value.endswith(' (Demo)')]
        partner = Partner.search([('company_id', '=', company.id), ('parent_id', '=', False), ('name', 'in', names)],
                                 order='id', limit=1)
        if partner:
            found.append((partner, name))
    return found


def tag(env, key, created):
    english, arabic = TAGS[key]
    Category = env['res.partner.category'].with_context(active_test=False)
    record = Category.search([('name', '=', english)], limit=1)
    if not record:
        record = Category.with_context(lang='en_US').create({'name': english})
        record.with_context(lang='ar_001').write({'name': arabic})
        created.append(record.id)
    return record


# Accounting fields the engine re-saves after a partner's email, tax number, emirate or company type is written,
# with the value they would get: a partner's display name does not include those details, and the Saudi
# invoice type is empty outside Saudi Arabia. The phase proves each value is unchanged, then skips the re-save,
# so no accounting row is written (not even its "last updated" stamp).
# UNCHANGED: the compute leaves the stored value as it is.
UNCHANGED = object()
PREDICTED = {
    ('account.move', 'invoice_partner_display_name'):
        lambda move: move.partner_id.with_context(lang=move.env.lang).display_name if move.partner_id else UNCHANGED,
    ('account.move', 'l10n_sa_invoice_type'):
        lambda move: None if move.country_code != 'SA' or not move.is_sale_document() else 'unpredicted',
}
ACCOUNTING_MODELS = ('account.move', 'account.move.line', 'jakh.project.control.entry')


def keep_accounting_untouched(env):
    """Skip the engine's pending re-save of accounting rows when every value would stay the same; refuse
    anything else. Returns the number of accounting rows whose identical re-save was skipped."""
    skipped = 0
    for field, ids in list(env.transaction.tocompute.items()):
        if field.model_name not in ACCOUNTING_MODELS or not ids:
            continue
        records = env[field.model_name].browse(list(ids))
        predict = PREDICTED.get((field.model_name, field.name))
        if not predict:
            raise UserError('Partners: writing a partner would recompute %s.%s; the transaction is refused.'
                            % (field.model_name, field.name))
        env.cr.execute(SQL('SELECT id, %s FROM %s WHERE id = ANY(%s)', SQL.identifier(field.name),
                           SQL.identifier(records._table), records.ids))
        current = dict(env.cr.fetchall())
        for record in records:
            value = predict(record)
            if value is not UNCHANGED and (value or None) != (current.get(record.id) or None):
                raise UserError('Partners: writing a partner would change %s.%s of %s; the transaction is refused.'
                                % (field.model_name, field.name, record.id))
        env.remove_to_compute(field, records)
        skipped += len(records)
    return skipped


def link_tags(env, partner, tag_ids):
    """Link tags to a partner without re-saving its invoices and payments. Through the ORM, a partner's tags make
    the engine recompute the totals, due dates and payment states of all its invoices and payments, because a cash
    rounding rule may be limited to partner tags. With no cash rounding rule in the database, a tag cannot change
    any invoice, so the link is written in its relation table only; with a rule, the phase refuses."""
    if env['account.cash.rounding'].sudo().with_context(active_test=False).search_count([]):
        raise UserError('Partners: a cash rounding rule exists, so partner tags could change invoices; nothing was changed.')
    field = partner._fields['category_id']
    env.flush_all()
    for ident in tag_ids:
        env.cr.execute(SQL('INSERT INTO %s (%s, %s) VALUES (%s, %s) ON CONFLICT DO NOTHING', SQL.identifier(field.relation),
                           SQL.identifier(field.column1), SQL.identifier(field.column2), partner.id, ident))
    partner.invalidate_recordset(['category_id'])


def counts(env):
    """Rows that would show something was mailed, notified or opened in Discuss."""
    env.flush_all()
    out = {}
    for table in ('mail_mail', 'mail_notification', 'discuss_channel'):
        env.cr.execute(SQL('SELECT count(*) FROM %s', SQL.identifier(table)))
        out[table] = env.cr.fetchone()[0]
    return out


# --------------------------------------------------------------------------------------------- the profile

def numbering(index):
    """(phone serial, TRN) of the index-th organisation: fictional by construction."""
    return 100 + index, '1000000000%04d3' % (index + 1)


def planned_values(env, partner, name, profile, index, people, company):
    """{field: value} the organisation should have; only the empty ones are written."""
    city, area_code = EMIRATES[profile['emirate']]
    serial, trn = numbering(index)
    values = {
        'is_company': True, 'street': profile['street'], 'street2': profile['area'], 'city': city,
        'state_id': env.ref('base.state_ae_%s' % profile['emirate'].lower()).id, 'country_id': env.ref('base.ae').id,
        'phone': '+971 %d 000 %04d' % (area_code, serial), 'email': 'info@%s.example' % profile['slug'],
        'website': 'https://www.%s.example' % profile['slug'], 'vat': trn, 'ref': profile['ref'],
        'comment': note(profile, name),
    }
    terms = env['account.payment.term'].with_context(lang='en_US')
    term = profile['term'] and terms.search([('name', '=', TERMS[profile['term']]), ('company_id', 'in', [False, company.id])], limit=1)
    if profile['role'] == 'client':
        if term:
            values['property_payment_term_id'] = term.id
        if people.get(profile['sales']):
            values['user_id'] = people[profile['sales']].id
    elif profile['role'] in PAID:
        if term:
            values['property_supplier_payment_term_id'] = term.id
        if profile.get('buyer') and people.get(profile['buyer']):
            values['buyer_id'] = people[profile['buyer']].id
        if profile['role'] != 'consultant':
            values['property_purchase_currency_id'] = company.currency_id.id
        if profile.get('incoterm'):
            values['purchase_incoterm_id'] = env.ref('account.incoterm_%s' % profile['incoterm']).id
            values['purchase_incoterm_location'] = 'Project site, %s' % city
    return values


def note(profile, name):
    role = profile['role']
    if role == 'client':
        text = ('Construction client. Payment applications are submitted on the 25th of each month and certified within '
                '14 days. Site access passes are requested through the client’s representative a week ahead.')
    elif role == 'supplier':
        text = ('Approved supplier of %s. Delivers to sites within %d working day%s of a confirmed order; morning '
                'deliveries need 24 hours’ notice. Prices are reviewed every quarter.'
                % (profile['goods'], profile['lead'], '' if profile['lead'] == 1 else 's'))
    elif role == 'subcontractor':
        text = ('Prequalified subcontractor for %s. Trade licence, contractor’s all-risks and third-party insurance and '
                'the HSE plan are checked every year. Retention 10%%: half released at completion, half after the '
                'defects liability period.' % profile['goods'])
    elif role == 'consultant':
        text = ('Project consultant. Inspection requests need 24 hours’ notice; RFIs are answered within 5 working days '
                'under the consultancy agreement.')
    else:
        text = 'Issues the company’s performance bonds and advance payment guarantees. The facility is reviewed every year.'
    return '<p>%s</p>' % text


def empty(value):
    if hasattr(value, 'ids'):
        return not value
    return value in (False, None, '', '<p><br></p>')


def stored(partner, field):
    value = partner[field]
    return value.id if hasattr(value, 'ids') else value


# --------------------------------------------------------------------------------------------- history

def facts(env, partner, company, today):
    """What the history refers to: the partner's orders, tenders and projects, newest first."""
    orders = env['purchase.order'].search([('partner_id', '=', partner.id), ('company_id', '=', company.id),
                                           ('state', 'in', ['purchase', 'done']), ('date_order', '<', at(today, 0))],
                                          order='date_order desc', limit=2)
    leads = env['crm.lead'].with_context(active_test=False).search(
        [('partner_id', '=', partner.id), ('company_id', '=', company.id)], order='create_date desc, id desc', limit=1)
    projects = env['project.project'].search([('partner_id', '=', partner.id), ('company_id', '=', company.id)], order='id desc')
    return orders, leads, projects


def project_name(order):
    project = order.project_id if 'project_id' in order._fields else False
    return project.name if project else 'the central store'


def history(env, partner, name, profile, contact, people, company, today):
    """[(kind, utc time, author user, text)] of the organisation's past; kind: note, call or meeting."""
    role, first = profile['role'], contact.name
    author = people.get(profile.get(OWNER[role]) or '') or people.get(profile.get('buyer') or '')
    orders, leads, projects = facts(env, partner, company, today)
    out = []
    if role in ('supplier', 'subcontractor'):
        goods = profile['goods']
        out.append(('note', past(today, 210, 10, 5), people['procurement'] if role == 'supplier' else author,
                    'Prequalification approved: trade licence, VAT registration certificate and quality certificates '
                    'checked. Added to the approved vendor list for %s.' % goods if role == 'supplier' else
                    'Prequalification approved: trade licence, contractor’s all-risks and third-party insurance and '
                    'the HSE plan checked. Added to the subcontractor list for %s.' % goods))
        out.append(('meeting', past(today, 75, 10), author, profile['meeting'] % first if profile.get('meeting') else
                    'Meeting with %s at their premises in %s: reviewed delivery capacity and quality certificates for the '
                    'coming projects.' % (first, profile['area']) if role == 'supplier' else
                    'Pre-award meeting with %s: scope, programme, manpower and the HSE plan agreed.' % first))
        for order in reversed(orders):
            day = order.date_order.date() if order.date_order else today
            if role == 'supplier':
                out.append(('note', at(uae_calendar.working_day(day, back=3), 9, 30), author,
                            'RFQ %s sent to %s for %s, delivery to %s.' % (order.name, first, goods, project_name(order))))
                out.append(('note', at(uae_calendar.working_day(day, back=1), 14, 10), author,
                            'Quotation received from %s for %s: %s before VAT, valid for 30 days. Checked against the '
                            'last order price.' % (first, order.name, money(order.amount_untaxed))))
            else:
                out.append(('note', at(uae_calendar.working_day(day, back=8), 9, 30), author,
                            'Enquiry for the %s package sent to %s with the drawings and the bill of quantities.' % (goods, first)))
                out.append(('note', at(uae_calendar.working_day(day, back=2), 14, 10), author,
                            'Tender received from %s for %s: %s before VAT. Technical review passed; recommended for '
                            'award.' % (first, order.name, money(order.amount_untaxed))))
        if not orders:
            out.append(('note', past(today, 25, 9, 30), author,
                        'RFQ sent to %s for %s: price enquiry for the coming quarter.' % (first, goods)))
            out.append(('note', past(today, 22, 14, 10), author,
                        'Quotation received from %s for %s, valid for 30 days. Added to the price comparison sheet.' % (first, goods)))
        out.append(('call', past(today, 35, 11, 20), author, profile['call'] % first if profile.get('call') else
                    'Call with %s: confirmed a delivery lead time of %d working day%s and the agreed payment terms.'
                    % (first, profile['lead'], '' if profile['lead'] == 1 else 's') if role == 'supplier' else
                    'Call with %s: %s confirmed for next week.' % (first, profile['crew'])))
    elif role == 'client':
        out.append(('note', past(today, 300, 10, 5), people['ar_clerk'],
                    'Client registered: trade licence and TRN checked by Finance; credit check satisfactory.'))
        for lead in leads:
            # A few days after the tender arrived, never today or later.
            received = min(filter(None, [lead.create_date, lead.date_open])).date()
            day = min(received + datetime.timedelta(days=3), today - datetime.timedelta(days=1))
            out.append(('meeting', at(uae_calendar.working_day(day), 10), people['tendering_manager'],
                        'Tender kick-off meeting with %s for %s: scope, programme and submission date agreed.' % (first, lead.name)))
        project = projects[:1].name
        if project:
            out.append(('call', past(today, 20, 12, 15), author,
                        'Call with %s about the monthly payment application for %s: submission on the 25th agreed.' % (first, project)))
        else:
            out.append(('call', past(today, 20, 12, 15), author,
                        'Call with %s: next tender invitations and the pre-qualification update discussed.' % first))
    elif role == 'consultant':
        out.append(('note', past(today, 250, 10, 5), author,
                    'Consultancy agreement on file: site supervision, inspections and RFI responses within 5 working days.'))
        out.append(('meeting', past(today, 45, 8, 30), author,
                    'Site inspection walk with %s: inspection requests for the next two weeks agreed.' % first))
        out.append(('call', past(today, 15, 11, 40), author, 'Call with %s: two open RFIs to be answered this week.' % first))
    else:
        out.append(('note', past(today, 330, 10, 5), author,
                    'Facility letter renewed: performance bond and advance payment guarantee lines.'))
        out.append(('meeting', past(today, 60, 11), author,
                    'Annual review with %s: guarantee lines and charges confirmed for next year.' % first))
        out.append(('call', past(today, 14, 9, 45), author,
                    'Call with %s: a performance bond for the next award can be issued within 3 working days.' % first))
    topic = profile.get('topic') or {
        'client': 'site access passes for next month approved; gate 2 opens at 07:00.',
        'consultant': 'inspection report for the blockwork signed off.',
        'bank': 'monthly account statement and the guarantee register.'}[role]
    out.append(('note', past(today, 6 if role == 'client' else 9, 15, 40), author,
                'Email received from %s (%s): %s' % (first, contact.email, topic)))
    return sorted(out, key=lambda row: row[1])


def meetings(partner, profile, contact, people, company, today, projects):
    """[(name, start utc, stop utc, organiser, attendees, location, upcoming)] calendar meetings."""
    role, out = profile['role'], []
    owner = people.get(profile.get(OWNER[role]) or '') or people.get(profile.get('buyer') or '')
    place = '%s, %s' % (profile['area'], EMIRATES[profile['emirate']][0])
    if role == 'client':
        start = past(today, 30, 10)
        out.append(('Quarterly review — %s' % partner.name, start, start + datetime.timedelta(hours=1), owner,
                    [contact, owner], place, False))
        project = projects[:1].name or partner.name
        day = ahead(today, 6)
        out.append(('Monthly progress meeting — %s' % project, at(day, 10), at(day, 11), owner,
                    [contact, owner, people['project_manager']], 'Site office, %s' % project, True))
    elif role == 'consultant':
        day = ahead(today, 3)
        out.append(('Site inspection walk — %s' % partner.name, at(day, 8, 30), at(day, 10), owner,
                    [contact, owner, people['site_engineer']], 'Site office', True))
    else:
        start = past(today, 75, 10)
        out.append(('Meeting with %s' % partner.name, start, start + datetime.timedelta(hours=1), owner, [contact, owner],
                    place, False))
    return out


# Calendar tags of the meetings (calendar.event.type names are not translatable in the engine).
MEETING_TAGS = {'client': 'Client meeting', 'consultant': 'Site inspection', 'supplier': 'Supplier meeting',
                'subcontractor': 'Supplier meeting', 'bank': 'Client meeting'}


def meeting_tag(env, role, created):
    Type = env['calendar.event.type']
    name = MEETING_TAGS[role]
    record = Type.search([('name', '=', name)], limit=1)
    if not record:
        record = Type.create({'name': name, 'color': {'Client meeting': 1, 'Supplier meeting': 2, 'Site inspection': 3}[name]})
        created.append(record.id)
    return record


def activity_for(profile, people, today):
    role = profile['role']
    owner = people.get(profile.get(OWNER[role]) or '') or people.get(profile.get('buyer') or '')
    plan = {'supplier': ('mail.mail_activity_data_call', 4, 'Confirm next month’s delivery schedule'),
            'subcontractor': ('mail.mail_activity_data_call', 4, 'Confirm manpower and the look-ahead programme'),
            'client': ('mail.mail_activity_data_email', 5, 'Send the monthly progress report'),
            'consultant': ('mail.mail_activity_data_todo', 3, 'Close out the open RFIs'),
            'bank': ('mail.mail_activity_data_todo', 7, 'Send the audited accounts for the facility review')}[role]
    return plan[0], ahead(today, plan[1]), plan[2], owner


# --------------------------------------------------------------------------------------------- run

def people_of(env):
    codes = {'procurement', 'purchase_manager', 'subcontractor_manager', 'commercial_manager', 'tendering_manager',
             'project_manager', 'technical_engineer', 'site_engineer', 'cfo', 'ar_clerk'}
    people = {code: colleague(env, code) for code in codes}
    missing = sorted(code for code, user in people.items() if not user)
    if missing:
        raise UserError('Partners: the named colleagues are missing: %s' % ', '.join(missing))
    return people


def post(partner, kind, when, author, text, types):
    values = dict(body=text, author_id=author.partner_id.id, date=when, is_internal=True)
    if kind == 'note':
        values.update(message_type='comment', subtype_xmlid='mail.mt_note')
    else:
        values.update(message_type='notification', subtype_xmlid='mail.mt_activities', mail_activity_type_id=types[kind].id)
    return partner.with_context(lang='en_US').message_post(**values)


def run(env, *, commit=False):
    params, manifest = require_demo(env)
    prior = params.get_str(KEY)
    recorded = json.loads(prior) if prior else {}
    if prior and recorded.get('profile_match_version') == 2:
        return dict(recorded, already_present=True)
    company = env['res.company'].browse(manifest['company_id'])
    today = today_in_dubai()
    people = people_of(env)
    types = {'call': env.ref('mail.mail_activity_data_call'), 'meeting': env.ref('mail.mail_activity_data_meeting')}
    env.flush_all()
    before = financial_baseline(env)
    quiet_before = counts(env)
    context = dict(tracking_disable=True, mail_create_nosubscribe=True, mail_activity_quick_update=True,
                   mail_notrack=True, dont_notify=True, no_mail_to_attendees=True, lang='en_US')
    Attendee = type(env['calendar.attendee'])
    with offline_only(), env.cr.savepoint(), patch.object(type(env['mail.thread']), '_notify_thread', return_value={}), \
            patch.object(Attendee, '_send_invitation_emails', return_value=None):
        tags_created, calendar_tags = list(recorded.get('tags_created', [])), []
        rows = list(recorded.get('organisations', []))
        resaves_skipped = recorded.get('identical_accounting_resaves_skipped', 0)
        recorded_ids = {row['partner'] for row in rows}
        for index, (partner, name) in enumerate(organisations(env, company)):
            if partner.id in recorded_ids:
                continue
            profile = PROFILES[name]
            partner = partner.with_company(company).with_context(**context)
            # 1. The profile: only empty fields are written.
            planned = planned_values(env, partner, name, profile, index, people, company)
            written = {field: value for field, value in planned.items() if empty(partner[field])}
            if written:
                partner.write(written)
                resaves_skipped += keep_accounting_untouched(env)
                # The partner's own derived fields (e-invoicing routing from the TRN) are computed now, in this quiet
                # context, so no tracking entry claims someone changed them today.
                partner.env.flush_all()
                written = {field: stored(partner, field) for field in written}
            wanted = [tag(env, ROLE_TAG[profile['role']], tags_created)] + [tag(env, key, tags_created) for key in profile['tags']]
            links = [record.id for record in wanted if record not in partner.category_id]
            if links:
                link_tags(env, partner, links)
            # 2. Contact people (a contact of the same name is never duplicated).
            serial = numbering(index)[0]
            area_code = EMIRATES[profile['emirate']][1]
            contacts, existing = [], partner.child_ids.with_context(active_test=False)
            creator = people.get(profile.get(OWNER[profile['role']]) or '') or env.user
            Partner = env['res.partner'].with_context(**context)
            if Partner.with_user(creator).has_access('create'):
                Partner = Partner.with_user(creator)
            for position, (person, function) in enumerate(profile['contacts']):
                if existing.filtered(lambda row: row.name == person):
                    continue
                contacts.append(Partner.create({
                    'name': person, 'parent_id': partner.id, 'type': 'contact', 'function': function,
                    'company_id': company.id, 'email': email_of(person, profile['slug']),
                    'phone': '+971 %d 000 %04d' % (area_code, 5000 + serial * 10 + position), 'lang': 'en_US'}).id)
            partner.invalidate_recordset(['child_ids'])
            people_here = partner.child_ids.filtered(lambda row: row.type == 'contact' and row.email and row.email.endswith('.example'))
            contact = people_here[:1] or partner
            # 3. A fictional bank account for those who are paid.
            bank = False
            if profile['role'] in PAID and not env['res.partner.bank'].search_count([('partner_id', '=', partner.id)]):
                bank = env['res.partner.bank'].with_context(**context).create({
                    'partner_id': partner.id, 'account_number': 'DEMO 0000 %04d %04d' % (serial, index + 1),
                    'bank_name': BANK_FOR[profile['role']], 'company_id': company.id, 'allow_out_payment': False}).id
            # 4. History, meetings and one planned activity.
            messages = [post(partner, kind, when, author, text, types).id
                        for kind, when, author, text in history(env, partner, name, profile, contact, people, company, today)]
            _orders, _leads, projects = facts(env, partner, company, today)
            events = []
            for title, start, stop, organiser, attendees, place, upcoming in meetings(partner, profile, contact, people,
                                                                                    company, today, projects):
                event = env['calendar.event'].with_context(**context).create({
                    'name': title, 'start': start, 'stop': stop, 'user_id': organiser.id, 'location': place,
                    'partner_ids': [Command.set([row.partner_id.id if row._name == 'res.users' else row.id for row in attendees])],
                    'categ_ids': [Command.set(meeting_tag(env, profile['role'], calendar_tags).ids)],
                    'description': '<p>%s</p>' % ('With %s (%s).' % (contact.name, partner.name))})
                events.append({'id': event.id, 'upcoming': upcoming})
            kind, deadline, summary, owner = activity_for(profile, people, today)
            activity = partner.with_context(**context).activity_schedule(kind, date_deadline=deadline, summary=summary,
                                                                         user_id=owner.id)
            rows.append({'partner': partner.id, 'name': partner.name, 'role': profile['role'], 'written': {
                field: (value if not isinstance(value, datetime.date) else str(value)) for field, value in written.items()},
                'tags': sorted(record.id for record in wanted), 'contacts': contacts, 'bank_account': bank,
                'messages': messages, 'events': events, 'activity': activity.id})
        upcoming = env['calendar.event'].browse([event['id'] for row in rows for event in row['events'] if event['upcoming']])
        if upcoming:
            env['jakh.demo.calendar']._register_records(upcoming, ['start', 'stop'])
        env.flush_all()
        after = financial_baseline(env)
        if after != before:
            raise UserError('Partners: accounting or project-control facts changed; the transaction is refused: %s'
                            % baseline_changes(before, after))
        if counts(env) != quiet_before:
            raise UserError('Partners: a message was mailed or notified, or a Discuss channel opened; the transaction is refused.')
        result = {'feature': FEATURE, 'profile_match_version': 2, 'company': company.name, 'today': str(today), 'organisations': rows,
                  'tags_created': tags_created, 'calendar_tags_created': calendar_tags, 'contacts_created': sum(len(row['contacts']) for row in rows),
                  'history_entries': sum(len(row['messages']) for row in rows),
                  'meetings': sum(len(row['events']) for row in rows), 'upcoming_meetings_registered': len(upcoming),
                  'not_in_profiles': not_profiled(env, company), 'identical_accounting_resaves_skipped': resaves_skipped,
                  'accounting_and_project_facts_unchanged': True,
                  'mail_queued': False, 'invitations_sent': False, 'notifications_sent': 0}
        params.set_str(KEY, json.dumps(result, sort_keys=True, default=str))
    if commit:
        env.cr.commit()
    else:
        env.cr.rollback()
        env.invalidate_all()
    return result


def baseline_changes(before, after):
    """The first rows and columns that differ between two financial baselines (for the refusal message)."""
    out = []
    for table, rows in before.items():
        new = sorted(set(after[table]) - set(rows))
        if new:
            out.append('%s: %d new rows' % (table, len(new)))
        for ident, old in rows.items():
            current = after[table].get(ident)
            if current != old:
                out.append('%s/%s: %s' % (table, ident, sorted(key for key in old if not current or old[key] != current.get(key))))
            if len(out) > 8:
                return out
    return out


def not_profiled(env, company):
    """Clients and suppliers of the company this phase has no profile for (reported, never changed)."""
    known = {partner.id for partner, _name in organisations(env, company)}
    others = env['res.partner'].search([('company_id', '=', company.id), ('parent_id', '=', False),
                                        '|', ('supplier_rank', '>', 0), ('customer_rank', '>', 0)])
    return sorted(partner.name for partner in others if partner.id not in known)


# --------------------------------------------------------------------------------------------- verify

def missing_parts(env, partner, profile, company):
    """What a presentable profile of this organisation still lacks."""
    partner = partner.with_company(company)
    need = ['is_company', 'street', 'city', 'state_id', 'phone', 'email', 'website', 'vat', 'comment']
    lacking = [field for field in need if empty(partner[field])]
    if not partner.category_id:
        lacking.append('tags')
    contacts = partner.child_ids.filtered(lambda row: row.type == 'contact' and row.function)
    if not contacts:
        lacking.append('contact people')
    if profile['role'] == 'client' and (not partner.property_payment_term_id or not partner.user_id):
        lacking.append('payment terms or salesperson')
    if profile['role'] in PAID and not partner.property_supplier_payment_term_id:
        lacking.append('payment terms')
    if profile['role'] in ('supplier', 'subcontractor') and not partner.buyer_id:
        lacking.append('buyer')
    if env['mail.message'].search_count([('model', '=', 'res.partner'), ('res_id', '=', partner.id),
                                         ('message_type', 'in', ['comment', 'notification']),
                                         ('author_id.user_ids.login', '=like', STAFF + '%')]) < 3:
        lacking.append('history')
    return lacking


def fictional(partner):
    """Contact details that are not fictional by construction (empty list when all are)."""
    wrong = []
    for row in partner | partner.child_ids:
        if row.email and not reserved_email(row.email):
            wrong.append('%s email' % row.name)
        if row.phone and not PHONE.match(row.phone):
            wrong.append('%s phone' % row.name)
    if partner.website and not re.match(r'^https://www\.[a-z0-9-]+\.example$', partner.website):
        wrong.append('%s website' % partner.name)
    if partner.vat and not TRN.match(partner.vat):
        wrong.append('%s TRN' % partner.name)
    return wrong


def reserved_email(address):
    """An address on a domain reserved for examples (RFC 2606): *.example or example.com."""
    domain = address.rsplit('@', 1)[-1].lower()
    return domain.endswith('.example') or domain == 'example.com' or domain.endswith('.example.com')


def verify(env):
    """Read-only (the caller rolls back): see the module docstring."""
    params, manifest = require_demo(env)
    prior = params.get_str(KEY)
    if not prior:
        raise UserError('Partners: the phase has not been applied; verification never applies it.')
    result = json.loads(prior)
    company = env['res.company'].browse(manifest['company_id'])
    found = organisations(env, company)
    incomplete, changed, unfaithful = {}, [], []
    for partner, name in found:
        lacking = missing_parts(env, partner, PROFILES[name], company)
        if lacking:
            incomplete[partner.name] = lacking
        unfaithful += fictional(partner)
    expected_ids = {row['partner'] for row in result['organisations']}
    if not expected_ids or {partner.id for partner, _name in found} != expected_ids or incomplete:
        raise UserError('Partners: organisations without a complete profile: %s (found %d of %d recorded)'
                        % (incomplete, len(found), len(expected_ids)))
    if unfaithful:
        raise UserError('Partners: contact details that are not fictional: %s' % unfaithful[:20])
    Partner = env['res.partner'].with_company(company).with_context(active_test=False)
    message_ids, event_ids = [], []
    for row in result['organisations']:
        partner = Partner.browse(row['partner']).exists()
        if not partner:
            changed.append('%s removed' % row['name'])
            continue
        for field, value in row['written'].items():
            if stored(partner, field) != value and not (field == 'comment' and value in (partner.comment or '')):
                changed.append('%s.%s' % (row['name'], field))
        message_ids += row['messages']
        event_ids += [event['id'] for event in row['events']]
    if changed:
        raise UserError('Partners: values the phase wrote have changed: %s' % changed[:20])
    messages = env['mail.message'].sudo().browse(message_ids).exists()
    wrong = [message.id for message in messages
             if not (message.author_id.user_ids[:1].login or '').startswith(STAFF) or not message.is_internal
             or not uae_calendar.is_working_day((message.date + DUBAI_OFFSET).date())
             or (message.date + DUBAI_OFFSET).date() > fields_date(result['today'])]
    if len(messages) != len(message_ids) or wrong:
        raise UserError('Partners: history entries missing (%d of %d) or not by a colleague on a working day: %s'
                        % (len(messages), len(message_ids), wrong[:20]))
    mailed = env['mail.mail'].sudo().search_count([('mail_message_id', 'in', messages.ids)])
    notified = env['mail.notification'].sudo().search_count([('mail_message_id', 'in', messages.ids)])
    if mailed or notified:
        raise UserError('Partners: %d history entries were mailed and %d notified.' % (mailed, notified))
    events = env['calendar.event'].sudo().with_context(active_test=False).browse(event_ids).exists()
    registered = set((env['jakh.demo.calendar']._registered().get('calendar.event') or {}).get('ids') or [])
    upcoming = [event['id'] for row in result['organisations'] for event in row['events'] if event['upcoming']]
    if len(events) != len(event_ids) or not set(upcoming) <= registered:
        raise UserError('Partners: meetings missing, or upcoming meetings not kept current by the demonstration calendar.')
    replay = run(env)
    if replay.get('already_present') is not True:
        raise UserError('Partners: the replay must change nothing.')
    return {'feature': FEATURE + '-verification', 'organisations': len(found), 'complete_profiles': len(found), 'seed_profiles_absent': len(PROFILES) - len(found),
            'history_entries_checked': len(messages), 'meetings_checked': len(events), 'not_fictional': 0,
            'mailed': 0, 'notified': 0, 'not_in_profiles': not_profiled(env, company),
            'read_only_transaction': True, 'new_rows_created': 0}


def fields_date(text):
    return datetime.date.fromisoformat(text)
