"""Thin demonstration screens filled with realistic examples (release R45, 18 November 2026).

The owner, 18 November 2026: "always display demo data". A read-only count of the R44 rehearsal copy found 94
screens with one or two records and 7 empty ones (the inventory in the hand-over). This phase brings the screens
it can fill safely to at least three realistic records in varied states, each through the model's own workflow
methods, as the named colleague (staff.<designation>) who does that work, in the sales-demo company:

- procurement: purchase agreements (blanket orders confirmed, a call for tenders in draft), vendor price lists,
  requests for quotation (one sent), and requisitions submitted and waiting for an order;
- sales and tenders: CRM tags, sales teams, activity plans, quotation templates, price lists, tender clarifications;
- projects: tags, roles and activity plans; commercial change events (priced, submitted, approved) and claims
  (notice given, detailed claim given, agreed);
- productivity and stores: UAE cities, Discuss categories and roles, canned responses, package types and storage
  categories; maintenance teams.

Never filled here (reasons in the hand-over): screens whose next step posts accounting or project-control rows
(fixed assets, salvage credits, landed costs, overhead allocation, hire-ins, fuel issues, write-offs, subcontract
cash documents, amendments and reversals, labour feeds, scrap and returns), records only the server or a portal
creates (scheduled report inbox, recording consents, audit events, subcontractor applications, write-downs), HR,
training, attendance, time off and fleet (the employee 360 session), budgets, expenses and CRM leads (R44), and a
paid external lead-mining service.

Names are fictional; translatable names get their Arabic. No approval is decided that would commit a budget: a
requisition stops at "Submitted", a change event's approval writes no cost (its variations are separate), a claim's
agreement is recorded on the claim only. As the platform owner (never superuser), demonstration database only,
offline, no mail and no notification. Accounting and project-control rows are compared before and after and must be
unchanged. Default rolls back. Recorded in KEY; a replay finds it and changes nothing. verify() is read-only: every
record is still there, every screen has at least MINIMUM records, nothing was mailed or notified, a replay changes
nothing.
"""
import datetime
import json
from unittest.mock import patch

from odoo import Command, fields
from odoo.exceptions import UserError
from odoo.tools import SQL
from expand_sales_demo import financial_baseline
from extend_demo_readiness import require_demo
from seed_construction_demo import offline_only
import uae_calendar
from odoo.addons.jakh_core import chatter_history as history

KEY = 'jakh.sales_demo.r45_screens.v1'
FEATURE = 'screens'
STAFF = 'staff.'
MINIMUM = 3
SETUP = 'Status at demo setup: %s'  # R44's wording (demo_r44_history.SETUP)


def colleague(env, code):
    user = env['res.users'].sudo().search([('login', '=', STAFF + code), ('share', '=', False), ('active', '=', True)], limit=1)
    if not user:
        raise UserError('Screens: the named colleague %s%s is missing.' % (STAFF, code))
    return user


def as_user(env, code, company, **context):
    user = colleague(env, code)
    return env(user=user, context=dict(env.context, allowed_company_ids=[company.id], lang='en_US', tz='Asia/Dubai',
                                       mail_create_nosubscribe=True, mail_activity_quick_update=True, **context))


def bilingual(record, arabic):
    """Write the Arabic name when the field is translatable (an English-only name stays as it is)."""
    if arabic and 'name' in record._fields and record._fields['name'].translate:
        record.with_context(lang='ar_001').write({'name': arabic})
    return record


def find_or_create(Model, domain, values, arabic=None, created=None):
    """The record named so (a record someone already made is reused, never duplicated)."""
    record = Model.with_context(active_test=False).search(domain, limit=1)
    if not record:
        record = bilingual(Model.create(values), arabic)
        if created is not None:
            created.append(record.id)
    return record


def working(day):
    return uae_calendar.working_day(day)


def ahead(today, days):
    day = today + datetime.timedelta(days=days)
    while not uae_calendar.is_working_day(day):
        day += datetime.timedelta(days=1)
    return day


def counts(env):
    env.flush_all()
    out = {}
    for table in ('mail_mail', 'mail_notification'):
        env.cr.execute(SQL('SELECT count(*) FROM %s', SQL.identifier(table)))
        out[table] = env.cr.fetchone()[0]
    return out


# --------------------------------------------------------------------------------------------- fillers
# Each filler returns {model: [created ids]}; the screens it fills are in SCREENS.

def config(env, company, today):
    owner = env(context=dict(env.context, allowed_company_ids=[company.id], lang='en_US'))
    out = {}

    def make(model, rows, domain_of, values_of):
        created = []
        for row in rows:
            find_or_create(owner[model], domain_of(row), values_of(row), arabic=row[1], created=created)
        out[model] = created

    make('crm.tag', [('Design and build', 'تصميم وتنفيذ', 2), ('Government', 'جهة حكومية', 4), ('Repeat client', 'عميل متكرر', 10),
                     ('Framework agreement', 'اتفاقية إطارية', 6)],
         lambda row: [('name', '=', row[0])], lambda row: {'name': row[0], 'color': row[2]})
    make('project.tags', [('Fit-out', 'تجهيز داخلي', 3), ('Residential', 'سكني', 2), ('Design and build', 'تصميم وتنفيذ', 4),
                          ('Defects period', 'فترة الصيانة والعيوب', 9)],
         lambda row: [('name', '=', row[0])], lambda row: {'name': row[0], 'color': row[2]})
    make('project.role', [('Site engineer', 'مهندس موقع', 1), ('Quantity surveyor', 'مساح كميات', 2), ('Safety officer', 'مسؤول السلامة', 3),
                          ('Document controller', 'مراقب الوثائق', 4)],
         lambda row: [('name', '=', row[0])], lambda row: {'name': row[0], 'sequence': 10 + row[2]})
    make('calendar.event.type', [('Client meeting', None, 1), ('Supplier meeting', None, 2), ('Site inspection', None, 3)],
         lambda row: [('name', '=', row[0])], lambda row: {'name': row[0], 'color': row[2]})
    uae = env.ref('base.ae')
    make('res.city', [('Abu Dhabi', 'أبوظبي', 'az'), ('Sharjah', 'الشارقة', 'sh'), ('Ajman', 'عجمان', 'aj'),
                      ('Ras Al Khaimah', 'رأس الخيمة', 'rk'), ('Fujairah', 'الفجيرة', 'fu'), ('Umm Al Quwain', 'أم القيوين', 'uq'),
                      ('Al Ain', 'العين', 'az')],
         lambda row: [('name', '=', row[0]), ('country_id', '=', uae.id)],
         lambda row: {'name': row[0], 'country_id': uae.id, 'state_id': env.ref('base.state_ae_%s' % row[2]).id})
    make('discuss.category', [('Projects', 'المشاريع', 1), ('Departments', 'الأقسام', 2), ('Site teams', 'فرق المواقع', 3)],
         lambda row: [('name', '=', row[0])], lambda row: {'name': row[0], 'sequence': row[2]})
    roles = [('Site safety', 'السلامة في الموقع', ['quality_hse', 'site_engineer']),
             ('Procurement desk', 'مكتب المشتريات', ['procurement', 'purchase_manager']),
             ('Document control', 'مراقبة الوثائق', ['document_controller']),
             ('Commercial team', 'الفريق التجاري', ['commercial_manager', 'quantity_surveyor'])]
    make('res.role', roles, lambda row: [('name', '=', row[0])],
         lambda row: {'name': row[0], 'user_ids': [Command.set([colleague(env, code).id for code in row[2]])]})
    responses = [('site', 'Thank you, the site team has the instruction and will confirm by the end of the day.'),
                 ('rfi', 'RFI received. We will answer within five working days, as the consultancy agreement requires.'),
                 ('po', 'The purchase order is confirmed; the supplier will deliver on the planned date.'),
                 ('pass', 'Site access passes are requested a week ahead through the client’s representative.')]
    created = []
    for source, text in responses:
        find_or_create(owner['mail.canned.response'], [('source', '=', source)],
                       {'source': source, 'substitution': text, 'is_shared': True}, created=created)
    out['mail.canned.response'] = created
    make('stock.package.type', [('Bulk bag — 1 t', None, (25, 1000, 'disposable')), ('Rebar bundle — 2 t', None, (0, 2000, 'reusable')),
                                ('Tile crate — 48 m²', None, (30, 1300, 'reusable'))],
         lambda row: [('name', '=', row[0]), ('company_id', '=', company.id)],
         lambda row: {'name': row[0], 'company_id': company.id, 'base_weight': row[2][0], 'max_weight': row[2][1],
                      'package_use': row[2][2]})
    make('stock.storage.category', [('Hazardous materials cage', None, (500, 'same')), ('Open rebar yard', None, (40000, 'mixed'))],
         lambda row: [('name', '=', row[0]), ('company_id', '=', company.id)],
         lambda row: {'name': row[0], 'company_id': company.id, 'max_weight': row[2][0], 'allow_new_product': row[2][1]})
    make('maintenance.team', [('Generators and pumps', 'المولدات والمضخات', ['plant_manager', 'maintenance_technician']),
                              ('Vehicle workshop', 'ورشة المركبات', ['workshop_supervisor', 'fleet_coordinator'])],
         lambda row: [('name', '=', row[0]), ('company_id', '=', company.id)],
         lambda row: {'name': row[0], 'company_id': company.id,
                      'member_ids': [Command.set([colleague(env, code).id for code in row[2]])]})
    return out


def sales(env, company, today):
    owner = env(context=dict(env.context, allowed_company_ids=[company.id], lang='en_US'))
    out = {}
    teams = []
    for name, arabic, leader, members in (
            ('Tenders — Dubai and Northern Emirates', 'المناقصات — دبي والإمارات الشمالية', 'tendering_manager', ['estimator', 'commercial_manager']),
            ('Fit-out and interiors', 'التجهيز الداخلي', 'commercial_manager', ['quantity_surveyor', 'estimator'])):
        find_or_create(owner['crm.team'], [('name', '=', name), ('company_id', '=', company.id)], {
            'name': name, 'company_id': company.id, 'user_id': colleague(env, leader).id, 'use_opportunities': True,
            'crm_team_member_ids': [Command.create({'user_id': colleague(env, code).id}) for code in members]},
            arabic=arabic, created=teams)
    out['crm.team'] = teams
    call, meeting, todo, email = (env.ref('mail.mail_activity_data_%s' % kind) for kind in ('call', 'meeting', 'todo', 'email'))
    plans = []
    for name, arabic, model, steps in (
            ('Tender kick-off', 'بدء المناقصة', 'crm.lead', [(meeting, 'Site visit with the client', 2), (todo, 'Send the tender clarifications', 5),
                                                           (todo, 'Pricing review with the estimator', 10)]),
            ('After the tender', 'بعد تقديم المناقصة', 'crm.lead', [(call, 'Follow up the submitted tender', 7), (email, 'Send the post-tender clarifications', 12)]),
            ('Material submittal', 'اعتماد المواد', 'project.task', [(todo, 'Collect the data sheets and samples', 2), (todo, 'Submit to the consultant', 4),
                                                                    (call, 'Follow up the consultant’s answer', 9)]),
            ('Handover', 'التسليم', 'project.project', [(meeting, 'Snagging walk with the client', 3), (todo, 'Close the snag list', 10),
                                                        (todo, 'Hand over the as-built drawings and manuals', 15)])):
        find_or_create(owner['mail.activity.plan'], [('name', '=', name), ('res_model', '=', model)], {
            'name': name, 'res_model': model, 'company_id': company.id,
            'template_ids': [Command.create({'activity_type_id': kind.id, 'summary': summary, 'responsible_type': 'on_demand',
                                             'delay_count': days, 'delay_unit': 'days', 'delay_from': 'after_plan_date'})
                             for kind, summary, days in steps]}, arabic=arabic, created=plans)
    out['mail.activity.plan'] = plans
    scope = env['product.product'].search([('company_id', '=', company.id), ('default_code', '=like', '%-SCOPE')], limit=1)
    templates = []
    for name, arabic, days, lines in (
            ('Fit-out works quotation', 'عرض سعر أعمال التجهيز الداخلي', 30, [('Partitions, ceilings and finishes', 1, 0), ('Joinery and doors', 1, 0),
                                                                              ('MEP alterations', 1, 0)]),
            ('Maintenance works quotation', 'عرض سعر أعمال الصيانة', 15, [('Repairs as listed in the survey', 1, 0), ('Access equipment and protection', 1, 0)])):
        if not scope:
            break
        find_or_create(owner['sale.order.template'], [('name', '=', name), ('company_id', '=', company.id)], {
            'name': name, 'company_id': company.id, 'number_of_days': days, 'template_type': 'quotation',
            'note': '<p>Prices exclude 5%% VAT. Valid for %d days. Payment against monthly applications, certified within 14 days.</p>' % days,
            'sale_order_template_line_ids': [Command.create({'product_id': scope.id, 'name': text, 'product_uom_qty': qty, 'price_unit': price})
                                             for text, qty, price in lines]}, arabic=arabic, created=templates)
    out['sale.order.template'] = templates
    pricelists = []
    for name, arabic, percent in (('Framework rates (AED)', 'أسعار الاتفاقية الإطارية (درهم)', 5.0),
                                  ('Small works (AED)', 'الأعمال الصغيرة (درهم)', -10.0)):
        find_or_create(owner['product.pricelist'], [('name', '=', name), ('company_id', '=', company.id)], {
            'name': name, 'company_id': company.id, 'currency_id': company.currency_id.id,
            'item_ids': [Command.create({'applied_on': '3_global', 'compute_price': 'discount', 'price_discount': percent})]},
            arabic=arabic, created=pricelists)
    out['product.pricelist'] = pricelists
    # Tender clarifications, as the estimator, on the open tenders.
    estimator = as_user(env, 'estimator', company)
    leads = env['crm.lead'].search([('company_id', '=', company.id), ('probability', '<', 100), ('probability', '>', 0)], order='id')
    questions = [
        ('ours', 'Please confirm whether the façade mock-up is included in the tender scope or will be paid as a provisional sum.',
         'The mock-up is included in the scope; see addendum A04, item 3.', 'A04', 'Section 08 44 13'),
        ('ours', 'The drawings show two finishes for the lobby floor. Which finish should we price?',
         '', '', 'Drawing A-301 rev C'),
        ('client', 'Notice: the tender submission date moves by one week to allow for the revised MEP drawings.',
         'Acknowledged; our programme and bond validity are adjusted.', 'A05', ''),
    ]
    created = []
    for index, (direction, question, answer, addendum, reference) in enumerate(questions):
        lead = leads[index % len(leads)] if leads else False
        if not lead:
            break
        number = 'TQ-R45-%02d' % (index + 1)
        day = working(today - datetime.timedelta(days=12 - 4 * index))
        find_or_create(estimator['jakh.tender.clarification'], [('number', '=', number), ('lead_id', '=', lead.id)], {
            'lead_id': lead.id, 'number': number, 'date': day, 'direction': direction, 'question': question,
            'response': answer, 'response_date': working(day + datetime.timedelta(days=3)) if answer else False,
            'addendum': addendum, 'spec_reference': reference}, created=created)
    out['jakh.tender.clarification'] = created
    return out


def commercial(env, company, today):
    """Change events and claims on the live projects, by the quantity surveyor and the commercial manager."""
    qs, commercial = as_user(env, 'quantity_surveyor', company), as_user(env, 'commercial_manager', company)
    projects = env['project.project'].search([('company_id', '=', company.id), ('jakh_project_contract_ids', '!=', False)], order='id') \
        if 'jakh_project_contract_ids' in env['project.project']._fields else env['jakh.project.contract'].search(
            [('company_id', '=', company.id)], order='id').mapped('project_id')
    projects = projects.filtered(lambda project: 'completed' not in project.name.lower())
    out = {'jakh.change.event': [], 'jakh.claim': []}
    if not projects:
        return out
    events = (
        ('Additional fire-rated doors to the plant rooms', 'engineer_instruction', '13.3.1', 'out', 42000, 61000, 0, 'priced'),
        ('Revised parapet detail after the wind study', 'drawing', '13.3.1', 'out', 18500, 26400, 5, 'submitted'),
        ('Client-requested upgrade of the lobby lighting', 'letter', '13.3.2', 'out', 31000, 44500, 0, 'approved'),
    )
    Event = qs['jakh.change.event']
    for index, (title, origin, basis, scope, cost, value, days, target) in enumerate(events):
        project = projects[index % len(projects)]
        event = Event.search([('title', '=', title), ('project_id', '=', project.id)], limit=1)
        if event:
            continue
        event = Event.create({'title': title, 'project_id': project.id, 'origin': origin, 'basis': basis, 'scope': scope,
                              'date': working(today - datetime.timedelta(days=30 - 8 * index)),
                              'description': '%s. Raised by the site team; pricing from the contract rates where they apply.' % title,
                              'rom_cost': cost, 'rom_revenue': value, 'time_requested_days': days})
        event.action_priced()
        if target in ('submitted', 'approved'):
            event.with_env(commercial).action_submit_to_client()
        if target == 'approved':
            event.with_env(commercial).action_client_approved()
        out['jakh.change.event'].append(event.id)
    claims = (
        ('Delayed access to the podium slab', 'notified', 120000, 14, None),
        ('Disruption from the late MEP drawings', 'submitted', 86500, 10, None),
        ('Additional dewatering during the basement works', 'agreed', 64000, 7, (52000, 5)),
    )
    Claim = qs['jakh.claim']
    for index, (title, target, amount, days, agreed) in enumerate(claims):
        project = projects[(index + 1) % len(projects)]
        if Claim.search([('title', '=', title), ('project_id', '=', project.id)], limit=1):
            continue
        aware = working(today - datetime.timedelta(days=40 - 9 * index))
        claim = Claim.create({'title': title, 'project_id': project.id, 'party': 'contractor', 'awareness_date': aware,
                              'amount_claimed': amount, 'eot_claimed_days': days, 'user_id': colleague(env, 'quantity_surveyor').id,
                              'note': 'Records: site diary entries, photographs and the correspondence log.'})
        claim.write({'notice_date': working(aware + datetime.timedelta(days=7))})
        if target in ('submitted', 'agreed'):
            claim.write({'detailed_date': working(aware + datetime.timedelta(days=21))})
        if agreed:
            claim.with_env(commercial).write({'state': 'agreed', 'amount_agreed': agreed[0], 'eot_granted_days': agreed[1]})
        out['jakh.claim'].append(claim.id)
    return out


def procurement(env, company, today):
    """Purchase agreements, vendor price lists, requests for quotation and requisitions waiting for an order."""
    buyer = as_user(env, 'purchase_manager', company)
    officer = as_user(env, 'procurement', company)
    Partner = env['res.partner'].with_context(active_test=False)

    def partner(name):
        return Partner.search([('company_id', '=', company.id), ('parent_id', '=', False), ('name', '=', name)], limit=1)

    def product(code):
        return env['product.product'].search([('company_id', '=', company.id), ('default_code', '=like', '%-' + code)], limit=1)
    out = {'purchase.requisition': [], 'product.supplierinfo': [], 'purchase.order': [], 'jakh.purchase.request': []}
    start = today.replace(month=1, day=1)
    end = today.replace(month=12, day=31)
    agreements = (
        ('Emirates Cement Supplies', 'blanket_order', [('MAT0', 1800, 279.0)], True, 'Annual ready-mix call-off, all Dubai sites'),
        ('Arabian Steel Rebar Trading', 'blanket_order', [('MAT1', 420, 2595.0)], True, 'Reinforcement steel framework, cut and bent to schedule'),
        ('Jebel Ali Blocks Factory', 'blanket_order', [('MAT2', 900, 402.0)], False, 'Blockwork supply for the villa projects'),
        ('Metro Tiles & Ceramics', 'purchase_template', [('MAT3', 6000, 66.5)], False, 'Call for tenders: porcelain tiles for the fit-out packages'),
    )
    Agreement = buyer['purchase.requisition']
    for vendor_name, kind, lines, confirm, reference in agreements:
        vendor = partner(vendor_name)
        lines = [(product(code), qty, price) for code, qty, price in lines]
        if not vendor or not all(row[0] for row in lines):
            continue
        if Agreement.search([('vendor_id', '=', vendor.id), ('reference', '=', reference)], limit=1):
            continue
        agreement = Agreement.create({
            'vendor_id': vendor.id, 'requisition_type': kind, 'reference': reference, 'company_id': company.id,
            'currency_id': company.currency_id.id, 'user_id': colleague(env, 'purchase_manager').id,
            'date_start': start if kind == 'blanket_order' else False, 'date_end': end if kind == 'blanket_order' else False,
            'line_ids': [Command.create({'product_id': item.id, 'product_qty': qty, 'price_unit': price}) for item, qty, price in lines]})
        if confirm:
            agreement.action_confirm()
        out['purchase.requisition'].append(agreement.id)
    prices = (
        ('Gulf Building Supplies Trading', 'MAT0', 283.0, 10, 2, 'GBS-C40'),
        ('Jebel Ali Blocks Factory', 'MAT2', 405.0, 20, 3, 'JAB-200H'),
        ('Metro Tiles & Ceramics', 'MAT3', 67.0, 200, 6, 'MT-P6060'),
        ('Safety First PPE Trading', 'BARRIER', 175.0, 10, 2, 'SF-BAR2'),
    )
    # Vendor price lists are maintained by the construction director (procurement may not create them).
    Info = as_user(env, 'director', company)['product.supplierinfo']
    barrier = env['product.product'].search([('company_id', '=', company.id), ('name', 'ilike', 'Pedestrian safety barrier')], limit=1)
    for vendor_name, code, price, minimum, delay, vendor_code in prices:
        vendor, item = partner(vendor_name), barrier if code == 'BARRIER' else product(code)
        if not vendor or not item or Info.search([('partner_id', '=', vendor.id), ('product_tmpl_id', '=', item.product_tmpl_id.id)], limit=1):
            continue
        out['product.supplierinfo'].append(Info.create({
            'partner_id': vendor.id, 'product_tmpl_id': item.product_tmpl_id.id, 'price': price, 'min_qty': minimum, 'delay': delay,
            'product_code': vendor_code, 'currency_id': company.currency_id.id, 'company_id': company.id}).id)
    # Requests for quotation for the central store (no project, so nothing is committed): one draft, one sent.
    Order = officer['purchase.order']
    rfqs = (('Safety First PPE Trading', [('BARRIER', 40, 175.0)], False, 'Stock for the central store: safety barriers'),
            ('Gulf Building Supplies Trading', [('MAT2', 60, 398.0)], True, 'Stock for the central store: blocks for small works'),
            ('Gulf Building Supplies Trading', [('MAT2', 20, 398.0)], False, 'Stock for the central store: blocks for maintenance works'))
    for vendor_name, lines, send, origin in rfqs:
        vendor = partner(vendor_name)
        lines = [(barrier if code == 'BARRIER' else product(code), qty, price) for code, qty, price in lines]
        if not vendor or not all(row[0] for row in lines) or Order.search([('partner_id', '=', vendor.id), ('origin', '=', origin)], limit=1):
            continue
        planned = datetime.datetime.combine(ahead(today, 10), datetime.time(4))  # 08:00 in Dubai
        # The company's 5% purchase VAT on every line (R43: no unbilled order line without VAT).
        vat = env['account.tax'].search([('company_id', '=', company.id), ('type_tax_use', '=', 'purchase'), ('amount', '=', 5),
                                         ('amount_type', '=', 'percent')], limit=1)
        order = Order.create({'partner_id': vendor.id, 'company_id': company.id, 'origin': origin,
                              'order_line': [Command.create({'product_id': item.id, 'product_qty': qty, 'price_unit': price,
                                                             'date_planned': planned, 'tax_ids': [Command.set(vat.ids)]})
                                             for item, qty, price in lines]})
        if send:
            # As the RFQ e-mail composer does (context mark_rfq_as_sent), logged as an internal note: nothing is sent.
            contact = vendor.child_ids.filtered('email')[:1] or vendor
            order.with_context(mark_rfq_as_sent=True).message_post(
                body='RFQ %s sent to %s; delivery to the central store requested.' % (order.name, contact.name),
                message_type='comment', subtype_xmlid='mail.mt_note', is_internal=True)
        out['purchase.order'].append(order.id)
    out['jakh.purchase.request'] = requisitions(env, company, today)
    return out


def requisitions(env, company, today):
    """Three requisitions raised by the site engineer, priced by procurement and submitted: waiting for approval."""
    technical, manager = as_user(env, 'site_engineer', company), as_user(env, 'project_manager', company)
    officer = as_user(env, 'procurement', company)
    Request = technical['jakh.purchase.request']

    def raiser(project):
        """The site engineer on a project they work on, else its project manager."""
        sample = env['jakh.purchase.request'].search([('project_id', '=', project.id)], limit=1)
        try:
            sample.with_env(technical).check_access('write')
            return technical
        except Exception:
            return manager
    template = env['jakh.purchase.request.line'].search([('company_id', '=', company.id), ('product_id.default_code', '=like', '%-MAT%'),
                                                         ('request_id.project_id.name', 'not ilike', 'completed')], order='id')
    wanted = (('Concrete for the level 3 slab', 'MAT0', 120, 283.0, 'Gulf Building Supplies Trading', 14),
              ('Rebar for the podium columns', 'MAT1', 18, 2620.0, 'Arabian Steel Rebar Trading', 10),
              ('Blocks for the internal partitions', 'MAT2', 85, 404.0, 'Jebel Ali Blocks Factory', 18))
    created = []
    for index, (name, code, quantity, price, vendor_name, days) in enumerate(wanted):
        if Request.search([('name', '=', name)], limit=1):
            continue
        source = template.filtered(lambda line: line.product_id.default_code.endswith(code))[-1:] or template[-1:]
        if not source:
            break
        vendor = env['res.partner'].search([('company_id', '=', company.id), ('name', '=', vendor_name), ('parent_id', '=', False)], limit=1)
        request = raiser(source.request_id.project_id)['jakh.purchase.request'].create({
            'name': name, 'project_id': source.request_id.project_id.id, 'wbs_id': source.request_id.wbs_id.id,
            'required_date': ahead(today, days), 'material_plan_reference': 'Approved BOQ and released WBS plan',
            'line_ids': [Command.create({'name': source.product_id.name, 'product_id': source.product_id.id, 'uom_id': source.uom_id.id,
                                         'quantity': quantity, 'contract_line_id': source.contract_line_id.id,
                                         'location_id': source.location_id.id, 'discipline_id': source.discipline_id.id})]})
        priced = request.with_env(officer)
        priced.write({'supplier_id': vendor.id})
        officer['jakh.purchase.request.cost'].create({'line_id': priced.line_ids.id, 'unit_price': price})
        request.action_submit()
        created.append(request.id)
    return created


FILLERS = (('configuration', config), ('sales', sales), ('commercial', commercial), ('procurement', procurement))
# Screen (menu path) -> (model, domain over the sales-demo company or shared records). A screen counts the records the
# Administrator sees with both demonstration companies active, as the inventory did.
SCREENS = {
    'Procurement/Purchasing/Orders/Purchase Agreements': ('purchase.requisition', []),
    'Procurement/Purchasing/Configuration/Vendor Pricelists': ('product.supplierinfo', []),
    'Procurement/Project requisitions (waiting)': ('jakh.purchase.request', [('state', 'in', ['submitted', 'approved'])]),
    'Procurement/Requests for Quotation': ('purchase.order', [('state', 'in', ['draft', 'sent', 'to approve'])]),
    'Sales & tenders/CRM & Opportunities/Configuration/Pipeline/Tags': ('crm.tag', []),
    'Sales & tenders/CRM & Opportunities/Configuration/Sales Teams': ('crm.team', []),
    'Sales & tenders/CRM & Opportunities/Configuration/Activities/Activity Plans': ('mail.activity.plan', [('res_model', '=', 'crm.lead')]),
    'Sales & tenders/Sales & Quotations/Configuration/Sales Orders/Templates': ('sale.order.template', []),
    'Sales & tenders/Sales & Quotations/Products/Pricelists': ('product.pricelist', []),
    'Sales & tenders/Tender & Estimating/Tender clarifications': ('jakh.tender.clarification', []),
    'Projects/Project register/Configuration/Tags': ('project.tags', []),
    'Projects/Project register/Configuration/Project Roles': ('project.role', []),
    'Projects/Project register/Configuration/Activity Plans': ('mail.activity.plan', [('res_model', 'in', ['project.project', 'project.task'])]),
    'Commercial/Change events': ('jakh.change.event', []),
    'Commercial/Claims': ('jakh.claim', []),
    'Productivity/Calendar/Configuration/Tags': ('calendar.event.type', []),
    'Productivity/Contacts/Configuration/Localization/Cities': ('res.city', []),
    'Productivity/Team Discussions/Configuration/Categories': ('discuss.category', []),
    'Productivity/Team Discussions/Configuration/Roles': ('res.role', []),
    'Productivity/Team Discussions/Configuration/Canned Responses': ('mail.canned.response', []),
    'Stores & Inventory/Inventory/Configuration/Delivery/Package Types': ('stock.package.type', []),
    'Stores & Inventory/Inventory/Configuration/Warehouse Management/Storage Categories': ('stock.storage.category', []),
    'Plant & Equipment/Maintenance/Configuration/Maintenance Teams': ('maintenance.team', []),
}


def screen_counts(env):
    out = {}
    for screen, (model, domain) in SCREENS.items():
        out[screen] = env[model].with_context(active_test=False).search_count(domain + ([('active', '=', True)] if 'active' in env[model]._fields else []))
    return out


def run(env, *, commit=False):
    params, manifest = require_demo(env)
    prior = params.get_str(KEY)
    if prior:
        return dict(json.loads(prior), already_present=True)
    company = env['res.company'].browse(manifest['company_id'])
    today = fields.Date.context_today(env['res.users'].with_context(tz='Asia/Dubai'))
    env.flush_all()
    before = financial_baseline(env)
    quiet_before = counts(env)
    counted_before = screen_counts(env)
    with offline_only(), env.cr.savepoint(), patch.object(type(env['mail.thread']), '_notify_thread', return_value={}):
        created = {}
        for name, filler in FILLERS:
            with env.cr.savepoint():
                for model, ids in filler(env, company, today).items():
                    created.setdefault(model, []).extend(ids)
        # R44's history on the documents made here: who moved each one to its status, and when, from the stored facts
        # (jakh_core/chatter_history.py), like every document R44 backfilled; a document waiting in My Approvals
        # shows its creation and its status change.
        history_entries = 0
        for model, ids in created.items():
            Model = env[model]
            state = Model._fields.get('state')
            if not ids or 'message_ids' not in Model._fields or not (state and state.store and state.type == 'selection'):
                continue
            records = Model.browse(ids)
            written = history.apply(records, history.plan(records), env.user, lambda record, label: SETUP % label)
            history_entries += sum(written.values())
        env.flush_all()
        if financial_baseline(env) != before:
            raise UserError('Screens: accounting or project-control facts changed; the transaction is refused.')
        if counts(env) != quiet_before:
            raise UserError('Screens: a message was mailed or notified; the transaction is refused.')
        env.invalidate_all()
        counted = screen_counts(env)
        thin = {screen: count for screen, count in counted.items() if count < MINIMUM}
        if thin:
            raise UserError('Screens: still fewer than %d records on %s' % (MINIMUM, thin))
        result = {'feature': FEATURE, 'company': company.name, 'today': str(today), 'created': created,
                  'history_entries': history_entries,
                  'screens': {screen: [counted_before[screen], counted[screen]] for screen in SCREENS},
                  'accounting_and_project_facts_unchanged': True, 'mail_queued': False, 'invitations_sent': False,
                  'notifications_sent': 0}
        params.set_str(KEY, json.dumps(result, sort_keys=True, default=str))
    if commit:
        env.cr.commit()
    else:
        env.cr.rollback()
        env.invalidate_all()
    return result


def verify(env):
    """Read-only (the caller rolls back): every record the phase made is still there, every screen has at least
    MINIMUM records, the waiting requisitions are still submitted, nothing was mailed or notified, a replay changes
    nothing."""
    params, _manifest = require_demo(env)
    prior = params.get_str(KEY)
    if not prior:
        raise UserError('Screens: the phase has not been applied; verification never applies it.')
    result = json.loads(prior)
    missing = {model: sorted(set(ids) - set(env[model].with_context(active_test=False).browse(ids).exists().ids))
               for model, ids in result['created'].items()}
    missing = {model: ids for model, ids in missing.items() if ids}
    if missing:
        raise UserError('Screens: records the phase made are missing: %s' % missing)
    counted = screen_counts(env)
    thin = {screen: count for screen, count in counted.items() if count < MINIMUM}
    if thin:
        raise UserError('Screens: fewer than %d records on %s' % (MINIMUM, thin))
    created_messages = env['mail.message'].sudo().search([('model', 'in', list(result['created'])), ('res_id', 'in', [
        ident for ids in result['created'].values() for ident in ids])])
    mailed = env['mail.mail'].sudo().search_count([('mail_message_id', 'in', created_messages.ids)])
    notified = env['mail.notification'].sudo().search_count([('mail_message_id', 'in', created_messages.ids)])
    if mailed or notified:
        raise UserError('Screens: %d messages were mailed and %d notified.' % (mailed, notified))
    replay = run(env)
    if replay.get('already_present') is not True:
        raise UserError('Screens: the replay must change nothing.')
    return {'feature': FEATURE + '-verification', 'screens': counted, 'thin_screens': 0, 'records_checked':
            sum(len(ids) for ids in result['created'].values()), 'mailed': 0, 'notified': 0,
            'read_only_transaction': True, 'new_rows_created': 0}
