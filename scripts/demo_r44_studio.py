"""Studio visibly works in the demonstration (release R44, 18 November 2026).

The owner asked "study the studio again, can it be improved? does it work correctly?". On the live R43 demo
Studio held one never-published form design, no custom screen and one disabled rule, so nothing showed it
working. This phase, through Studio's own controlled actions as the platform owner (never superuser), in the
sales-demo company only, offline and without mail:

- Form Designer publishes "Site access notes" (Arabic "ملاحظات الوصول إلى الموقع") on projects: a text
  custom field with help text in both languages, in its own Studio tab, shown in project lists and searchable.
  Four Sandstone Contracting LLC projects receive fictional notes (the custom field only; the project's own
  values are never written). A design that already exists for projects keeps its unpublished draft.
- Screen Builder publishes "Toolbox talks" ("محادثات السلامة") under Quality, HSE & Specifications: statuses
  Planned, Delivered and Closed, numbers TBT-0001…, a calendar on the talk date, list columns, and its form
  fields (talk date, project, presenter, attendees, topic area, signed attendance sheet) from Form Designer.
  Quality & HSE and project managers add and change talks; directors, planners, technical engineers and the
  read-only auditor open them. Four fictional talks are recorded by the Quality & HSE colleague
  (staff.quality_hse) when that account exists.

Accounting and project-control facts are compared before and after and must be unchanged; no mail is
queued. Default rolls back. Recorded in jakh.sales_demo.r44_studio.v1; a replay finds it and changes nothing.
verify() is read-only and ends with a replay.
"""
import json
from datetime import timedelta
from unittest.mock import patch

from odoo import fields
from odoo.exceptions import UserError
from expand_sales_demo import financial_baseline
from extend_demo_readiness import require_demo
from seed_construction_demo import offline_only

KEY = 'jakh.sales_demo.r44_studio.v1'
PROJECT_MODEL = 'project.project'
FIELD_ID = 'r44_site_access'
TAB_ID = 'tab_r44_site_access'
SCREEN_LABEL = 'Toolbox talks'
QHSE_LOGIN = 'staff.quality_hse'
# Fictional notes for the sales demo's projects (no real site, person or contact).
NOTES = (
    'Gate 2 only before 07:00; deliveries booked a day ahead with the site office.',
    'Escort needed beyond the hoarding; hard hats, vests and safety boots at the gate.',
    'Crane lift days close the east access road; check the weekly lift plan.',
    'Night works need the client permit; noise limits apply after 22:00.',
)
TALKS = (
    ('Working at height on scaffolds', 'height', 18, 'closed', 21),
    ('Hot work permits and fire watch', 'fire', 12, 'closed', 14),
    ('Manual handling of blockwork', 'handling', 15, 'delivered', 7),
    ('Heat stress and hydration', 'health', 0, 'planned', -3),
)


def project_layout(existing):
    """The project design's layout with the Site access tab (kept when it is already there)."""
    layout = json.loads(json.dumps(existing))
    if any(tab['id'] == TAB_ID for tab in layout['tabs']):
        return layout
    if len(layout['tabs']) >= 10:
        raise UserError('The project form design already uses ten tabs; nothing was changed.')
    layout['tabs'].append({'id': TAB_ID, 'label': 'Site access', 'label_ar': 'الوصول إلى الموقع', 'sections': [{
        'id': 'section_r44_site_access', 'label': 'Access arrangements', 'label_ar': 'ترتيبات الوصول', 'fields': [{
            'id': FIELD_ID, 'label': 'Site access notes', 'label_ar': 'ملاحظات الوصول إلى الموقع', 'type': 'char',
            'visibility': 'internal', 'in_list': True, 'in_search': True,
            'help': 'Gates, hours, permits and escorts for people and deliveries arriving at site.',
            'help_ar': 'البوابات والأوقات والتصاريح والمرافقة للأشخاص والتوريدات القادمة إلى الموقع.'}]}]})
    return layout


def publish_project_field(env):
    """Publish the Site access notes field; a design that already exists keeps its unpublished draft."""
    Designs = env['jakh.designer.design']
    design = Designs.create_design(PROJECT_MODEL)
    record = Designs.browse(design['id'])
    pending = Designs._draft_pending(record) or (not record.published_revision_id and any(
        section['fields'] for tab in record.draft_layout['tabs'] for section in tab['sections']))
    old_draft = json.loads(json.dumps(record.draft_layout))
    # What is live now (nothing when the form was never published), plus the Site access tab.
    base = record.published_revision_id.layout if record.published_revision_id else {'schema': 1, 'tabs': []}
    saved = Designs.save_draft(design['id'], design['version'], project_layout(base))
    published = Designs.publish_design(design['id'], saved['version'], True, True)
    if pending:
        # The administrator's own unpublished work stays a draft, with the published tab added.
        published = Designs.save_draft(design['id'], published['version'], project_layout(old_draft))
    return design['id'], pending


def screen_fields(screen_model):
    return [{'id': 'talk_date', 'label': 'Talk date', 'label_ar': 'تاريخ المحادثة', 'type': 'date', 'visibility': 'internal',
             'require_if': 'always'},
            {'id': 'project', 'label': 'Project', 'label_ar': 'المشروع', 'type': 'many2one', 'target': 'project.project',
             'visibility': 'internal'},
            {'id': 'presenter', 'label': 'Presenter', 'label_ar': 'مقدّم المحادثة', 'type': 'many2one', 'target': 'res.users',
             'visibility': 'internal'},
            {'id': 'attendees', 'label': 'Attendees', 'label_ar': 'عدد الحضور', 'type': 'integer', 'visibility': 'internal',
             'help': 'Workers who signed the attendance sheet.', 'help_ar': 'العمال الذين وقّعوا ورقة الحضور.'},
            {'id': 'topic', 'label': 'Topic area', 'label_ar': 'مجال الموضوع', 'type': 'selection', 'visibility': 'internal',
             'default': 'height', 'options': [
                 {'value': 'height', 'label': 'Work at height', 'label_ar': 'العمل على ارتفاع'},
                 {'value': 'fire', 'label': 'Fire and hot work', 'label_ar': 'الحريق والأعمال الساخنة'},
                 {'value': 'handling', 'label': 'Manual handling', 'label_ar': 'المناولة اليدوية'},
                 {'value': 'health', 'label': 'Health and welfare', 'label_ar': 'الصحة والرفاه'}]},
            {'id': 'sheet', 'label': 'Signed attendance sheet', 'label_ar': 'ورقة الحضور الموقّعة', 'type': 'binary',
             'visibility': 'internal'}]


def publish_screen(env):
    Screens = env['jakh.designer.screen']
    Designs = env['jakh.designer.design']
    screen = Screens.create_screen(SCREEN_LABEL)
    definition = dict(screen['definition'], label_ar='محادثات السلامة', title_label='Topic', title_label_ar='الموضوع',
                      menu='assurance', readers=['manager', 'project_manager', 'technical', 'quality', 'planner', 'auditor'],
                      editors=['project_manager', 'quality'], numbering={'prefix': 'TBT-'},
                      stages=[{'value': 'planned', 'label': 'Planned', 'label_ar': 'مخطط لها'},
                              {'value': 'delivered', 'label': 'Delivered', 'label_ar': 'أُلقيت'},
                              {'value': 'closed', 'label': 'Closed', 'label_ar': 'مغلقة'}])
    saved = Screens.save_screen(screen['id'], screen['version'], definition)
    published = Screens.publish_screen(screen['id'], saved['version'], True)
    design = Designs.create_design(published['model'])
    layout = design['layout']
    layout['tabs'][0].update(label='Talk details', label_ar='تفاصيل المحادثة')
    layout['tabs'][0]['sections'][0].update(label='Delivery', label_ar='الإلقاء', fields=screen_fields(published['model']))
    saved_design = Designs.save_draft(design['id'], design['version'], layout)
    Designs.publish_design(design['id'], saved_design['version'], True, True)
    current = Screens.browse(screen['id'])._payload()
    final = dict(current['definition'], columns=['talk_date', 'project', 'presenter', 'attendees'], calendar='talk_date')
    saved = Screens.save_screen(screen['id'], current['version'], final)
    published = Screens.publish_screen(screen['id'], saved['version'], True)
    return published, design['id']


def record_talks(env, screen, design_id, company):
    """Four fictional talks, recorded by the Quality & HSE colleague when that account exists."""
    author = env['res.users'].sudo().search([('login', '=', QHSE_LOGIN), ('share', '=', False)], limit=1)
    Talks = env[screen['model']]
    if author and author.has_group('jakh_core.group_quality') and company in author.company_ids:
        Talks = Talks.with_user(author)
    Talks = Talks.with_context(allowed_company_ids=[company.id], default_x_company_id=company.id)
    projects = env['project.project'].search([('company_id', '=', company.id), ('name', '!=', 'Internal')], limit=4, order='id')
    presenter = env['res.users'].sudo().search([('login', '=', 'staff.site_engineer'), ('share', '=', False)], limit=1) or author
    today = fields.Date.context_today(env['res.users'])
    prefix = 'x_jakh_d%d_' % design_id
    talks = env[screen['model']]
    for index, (title, topic, attendees, stage, days_ago) in enumerate(TALKS):
        values = {'x_name': title, prefix + 'talk_date': today - timedelta(days=days_ago), prefix + 'topic': topic,
                  prefix + 'attendees': attendees, 'x_stage': stage}
        if projects:
            values[prefix + 'project'] = projects[index % len(projects)].id
        if presenter:
            values[prefix + 'presenter'] = presenter.id
        talks |= Talks.create(values)
    return talks, author


def run(env, *, commit=False):
    params, manifest = require_demo(env)
    prior = params.get_str(KEY)
    if prior:
        result = json.loads(prior)
        screen = env['jakh.designer.screen'].browse(result['screen_id']).exists()
        talks = env[result['screen_model']].with_context(active_test=False).browse(result['talk_ids']).exists() \
            if result['screen_model'] in env else []
        if not screen or len(talks) != len(result['talk_ids']):
            raise UserError('A saved Studio example is missing; review rather than reseed.')
        return dict(result, already_present=True)
    company = env['res.company'].browse(manifest['company_id'])
    env.flush_all()
    before = financial_baseline(env)
    mail_before = set(env['mail.mail'].sudo().search([]).ids)
    with offline_only(), env.cr.savepoint(), patch.object(type(env['mail.thread']), '_notify_thread', return_value={}):
        design_id, kept_draft = publish_project_field(env)
        field = 'x_jakh_d%d_%s' % (design_id, FIELD_ID)
        projects = env['project.project'].search([('company_id', '=', company.id), ('name', '!=', 'Internal')], limit=len(NOTES), order='id')
        noted = {}
        for project, note in zip(projects, NOTES):
            if not project[field]:
                project.write({field: note})   # the custom field only
                noted[project.name] = note
        screen, screen_design = publish_screen(env)
        talks, author = record_talks(env, screen, screen_design, company)
        env.flush_all()
        if financial_baseline(env) != before:
            raise UserError('Accounting or project-control facts changed; the transaction is refused.')
        if set(env['mail.mail'].sudo().search([]).ids) != mail_before:
            raise UserError('The Studio phase queued mail; the transaction is refused.')
        result = {'stage': 'demo-r44-studio', 'company': company.name, 'project_design_id': design_id, 'project_field': field,
                  'project_draft_kept': kept_draft, 'projects_noted': sorted(noted), 'screen_id': screen['id'],
                  'screen_model': screen['model'], 'screen_design_id': screen_design, 'talk_ids': talks.ids,
                  'talk_numbers': talks.mapped('x_number'), 'talks_recorded_by': author.login if author else env.user.login,
                  'accounting_and_project_facts_unchanged': True, 'mail_queued': False, 'invitations_sent': False}
        params.set_str(KEY, json.dumps(result, sort_keys=True, default=str))
    if commit:
        env.cr.commit()
    else:
        env.cr.rollback()
        env.invalidate_all()
    return result


def verify(env):
    """Read-only: the project field published with its Arabic label and notes, the Toolbox talks screen with its
    menu, statuses, numbers, calendar and talks in both languages, Studio's landing page counting them, and a
    replay that changes nothing. The caller rolls back."""
    params, manifest = require_demo(env)
    if not params.get_str(KEY):
        raise UserError('The Studio phase has not been applied; verification never applies it.')
    result = json.loads(params.get_str(KEY))
    company = env['res.company'].browse(manifest['company_id'])
    field = env['ir.model.fields'].search([('model', '=', PROJECT_MODEL), ('name', '=', result['project_field'])])
    labels = {lang: field.with_context(lang=lang).field_description for lang in ('en_US', 'ar_001')}
    if labels != {'en_US': 'Site access notes', 'ar_001': 'ملاحظات الوصول إلى الموقع'}:
        raise UserError('The project field is not labelled in both languages: %s' % labels)
    design = env['jakh.designer.design'].browse(result['project_design_id'])
    if not design.published_revision_id.view_id.active:
        raise UserError('The project form design is not published.')
    noted = env['project.project'].search_count([('company_id', '=', company.id), (result['project_field'], '!=', False)])
    if noted < 3:
        raise UserError('Fewer than three projects show site access notes.')
    listing = env['project.project'].get_views([(False, 'list')])['views']['list']['arch']
    if result['project_field'] not in listing:
        raise UserError('Project lists do not show the site access notes.')
    screen = env['jakh.designer.screen'].browse(result['screen_id'])
    if not screen.model_id or screen.hidden or not screen.menu_id.active:
        raise UserError('The Toolbox talks screen is not published with its menu.')
    Talks = env[result['screen_model']].with_context(allowed_company_ids=[company.id])
    talks = Talks.search([('x_company_id', '=', company.id)])
    if len(talks) < 4 or not all(number and number.startswith('TBT-') for number in talks.mapped('x_number')):
        raise UserError('The toolbox talks are missing or not numbered.')
    stages = {lang: dict(Talks.with_context(lang=lang).fields_get(['x_stage'])['x_stage']['selection']) for lang in ('en_US', 'ar_001')}
    if stages['ar_001'].get('closed') != 'مغلقة' or stages['en_US'].get('closed') != 'Closed':
        raise UserError('The talk statuses are not in both languages.')
    names = {lang: screen.menu_id.with_context(lang=lang).name for lang in ('en_US', 'ar_001')}
    if names != {'en_US': SCREEN_LABEL, 'ar_001': 'محادثات السلامة'}:
        raise UserError('The Toolbox talks menu is not named in both languages: %s' % names)
    views = Talks.get_views([(False, 'kanban'), (False, 'calendar')])['views']
    if 'x_stage' not in views['kanban']['arch'] or 'talk_date' not in views['calendar']['arch']:
        raise UserError('The talks have no status columns or no calendar.')
    overview = env['jakh.designer.design'].studio_overview()
    if overview['forms_published'] < 1 or overview['screens_published'] < 1 or overview['screen_records'] < 4:
        raise UserError('Studio\'s landing page does not count the examples: %s' % overview)
    # The replay finds the phase and creates nothing: counted around it, not assumed.
    every_talk = Talks.with_context(active_test=False)
    rows_before = (every_talk.search_count([]), env['jakh.designer.screen'].search_count([]), noted)
    replay = run(env)
    if replay.get('already_present') is not True:
        raise UserError('The Studio replay must change nothing.')
    env.invalidate_all()
    rows_after = (every_talk.search_count([]), env['jakh.designer.screen'].search_count([]),
                  env['project.project'].search_count([('company_id', '=', company.id), (result['project_field'], '!=', False)]))
    if rows_after != rows_before:
        raise UserError('The Studio replay changed records: %s -> %s' % (rows_before, rows_after))
    return {'stage': 'demo-r44-studio-verification', 'new_rows_created': 0, 'project_field_labels': labels, 'projects_noted': noted,
            'talks': len(talks), 'talk_numbers': sorted(talks.mapped('x_number')), 'statuses': stages, 'menu': names,
            'overview': overview, 'read_only_transaction': True, 'browser_acceptance_completed': False}
