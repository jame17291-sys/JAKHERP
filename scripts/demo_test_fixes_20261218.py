"""Demo data fixes from the demo test of the c7d6f177 release (18 December 2026), with the owner's decisions.

The demo test (Claude Doc "JAKH demo test, c7d6f177 release") found 54 issues. The code fixes are in the
modules; this phase changes the demonstration data, with what the owner decided on 18 December 2026:

- decision 3: certificates need a different person at each stage by default for customers
  (scripts/customer_product.py), but not in the demo, where one presenter shows the whole route. The demo
  company asks for a cost estimate before a variation is submitted (finding 17) and for a WBS line on every
  purchase-order line (finding 15).
- decision 4: Sandstone Contracting LLC gets a sample 15-digit TRN, and its printouts say that the TRN is a
  sample (finding 1).
- decision 5: the test and training leftovers are archived, never deleted: the "DEMO ONLY [JD2]" users and
  projects, the "Sandstone Training" users, the fictional training reviewer and presenter, the training
  project with its correspondence, the "Training example" maintenance card and the approval rule "Delegation
  walkthrough review" (finding 29). The Fit-Out company stays as a normal second company. The admin's default
  company becomes Sandstone Contracting LLC (finding 47).
- decision 6: approval rules by amount for purchase requisitions, supplier certificates and variations: up to
  AED 50,000 the project manager, from 50,000 to 250,000 the commercial manager, above 250,000 the director
  (finding 30). Each document's last step must be a group that holds its own approval rights (jakh_core
  ApprovalRule._check_final_step), so where the band's approver does not hold them, Finance signs off after
  them (below 250,000) and the director approves above it.
- decision 7, the part that is safe in data: open customer invoices and supplier bills are due a number of
  whole weeks later, the weeks from the latest invoice date to today, so the newest are current and the
  older ones age as before (finding 20). Posted accounting dates, numbers and amounts never move.
- findings 34, 35, 45: UAE taxes read "VAT 5% (Dubai)"; internal users without a time zone get Dubai time;
  the journals "Fictional labour cost walkthrough" and "Fictional WIP policy review" get plain names.
- sample records the tests of 17 and 18 December found wrong (added 2 January 2027, when this phase joined the release):
  a site receipt names the supplier of its order; open machine services are due around today; site defects and site
  risks belong to the site engineer and the project manager instead of one person for all; every employee has a
  sample work phone and email; the standard "Welcome" to-do cards are archived.
- finding 11: contracts with advance recovery and no recovery taxes take their contract's taxes, so new
  certificates charge VAT on the amount after recovery. Posted invoices keep what they say.

As the platform owner (never superuser), demonstration database and sales-demo company only, offline, no
mail. Accounting facts are compared before and after: only the due dates of open invoices and bills may
change. A step that cannot run is undone and named, and the next release tries it again. deploy/release/demo_release.py runs it last, and refuses any change to an account but its ACCOUNT_CHANGES. Default rolls back. Recorded in jakh.sales_demo.demo_test_fixes_20261218.v1; a replay changes nothing.
"""
import datetime
import json
import re
from unittest.mock import patch

from odoo import Command, fields
from odoo.exceptions import UserError
from odoo.tools import SQL
from customer_product import rename_uae_taxes
from demo_steps import run_steps, to_do
from expand_sales_demo import financial_baseline
from extend_demo_readiness import require_demo
from seed_construction_demo import offline_only

KEY = 'jakh.sales_demo.demo_test_fixes_20261218.v1'
DUBAI = 'Asia/Dubai'
# A sample UAE TRN: 15 digits, starting 100 like a real one, never issued to anyone.
DEMO_TRN = '100999999900003'
TRN_NOTE = 'Demonstration company: the TRN shown is a sample, not a real tax registration.'
COMPANY_SETTINGS = {'jakh_certificate_independent_default': False, 'jakh_variation_cost_required': True,
                    'jakh_require_wbs_on_purchases': True}
JOURNALS = {'Fictional labour cost walkthrough': 'Labour cost allocation', 'Fictional WIP policy review': 'WIP adjustments'}
# (model, domain): leftovers to archive. Searched in every company: the JD2 records sit in the Fit-Out company.
LEFTOVERS = (
    ('res.users', [('name', '=like', 'DEMO ONLY [JD2]%')]),
    ('res.users', [('login', '=like', '%invalid.test')]),
    ('res.users', [('name', '=like', 'Sandstone Training%')]),
    ('res.users', [('name', '=', 'Fictional glazing training reviewer')]),
    ('hr.employee', [('name', '=', 'Fictional demonstration presenter')]),
    ('project.project', [('name', '=like', 'DEMO ONLY [JD2]%')]),
    ('project.project', [('name', '=like', 'Sandstone Document Control Training%')]),
    ('maintenance.request', [('name', '=ilike', 'Training example%')]),
    ('maintenance.equipment', [('name', '=ilike', 'Training example%')]),
    ('jakh.approval.rule', [('name', '=', 'Delegation walkthrough review')]),
)
PROJECT_MANAGER, COMMERCIAL = 'jakh_core.group_project_manager', 'jakh_core.group_commercial_reviewer'
FINANCE, DIRECTOR = 'jakh_core.group_finance', 'jakh_core.group_manager'
SMALL, LARGE = 50000, 250000
RULE_DOCUMENTS = {'jakh.purchase.request': 'Purchase requisitions', 'jakh.subcontract.payment.certificate': 'Supplier certificates',
                  'jakh.project.variation': 'Variations'}


def bands(document):
    """[(name, amount_min, amount_max, [(step name, kind, group xmlid)])] for one document."""
    if document == 'jakh.purchase.request':
        small = [('Project manager approval', 'group', PROJECT_MANAGER)]
    else:
        small = [('Project manager approval', 'project_manager', False), ('Finance sign-off', 'group', FINANCE)]
    label = RULE_DOCUMENTS[document]
    return [
        ('%s up to AED 50,000' % label, 0, SMALL, small),
        ('%s from AED 50,000 to 250,000' % label, SMALL + 0.01, LARGE,
         [('Commercial manager approval', 'group', COMMERCIAL), ('Finance sign-off', 'group', FINANCE)]),
        ('%s over AED 250,000' % label, LARGE + 0.01, 0,
         [('Commercial manager review', 'group', COMMERCIAL), ('Director approval', 'group', DIRECTOR)]),
    ]


def approval_rules(env, company):
    """Archive the company's active rules for the three documents and add the amount bands. In the demo one
    presenter shows the whole route, so the submitter may approve (decision 3)."""
    Rule = env['jakh.approval.rule'].sudo()
    archived, created = [], []
    for sequence, document in enumerate(RULE_DOCUMENTS, start=1):
        if document not in env:
            continue
        old = Rule.search([('document_model', '=', document), ('company_id', '=', company.id)])
        old.write({'active': False})
        archived += old.ids
        for band, (name, low, high, steps) in enumerate(bands(document), start=1):
            created.append(Rule.create({
                'name': name, 'document_model': document, 'company_id': company.id, 'sequence': sequence * 10 + band,
                'amount_min': low, 'amount_max': high, 'separate_submitter': False,
                'step_ids': [Command.create({'name': step, 'sequence': index, 'approver_kind': kind, 'due_days': 2,
                                             'group_id': env.ref(group).id if group else False})
                             for index, (step, kind, group) in enumerate(steps, start=1)]}).id)
    return {'archived': archived, 'created': created}


def company_settings(env, company):
    values = {name: value for name, value in COMPANY_SETTINGS.items() if name in company._fields}
    if not company.vat:
        values['vat'] = DEMO_TRN
    footer = company.report_footer or ''
    if TRN_NOTE not in str(footer):
        values['report_footer'] = '%s<p>%s</p>' % (footer, TRN_NOTE) if footer else '<p>%s</p>' % TRN_NOTE
    company.sudo().write(values)
    return sorted(values)


def archive_leftovers(env):
    """Archive, never delete; the people running the demo and the administrator are never touched."""
    archived = {}
    for records in leftovers(env):
        records.write({'active': False})
        archived.setdefault(records._name, []).extend(records.ids)
    return archived


def leftovers(env):
    """The leftovers that are still active, by kind."""
    keep = env.user | env.ref('base.user_admin') | env.ref('base.user_root')
    for model, domain in LEFTOVERS:
        if model in env and 'active' in env[model]._fields:
            records = env[model].sudo().search(domain)
            if model == 'res.users':
                records -= keep
            if records:
                yield records


def journals(env, company):
    renamed = []
    for old, new in JOURNALS.items():
        journal = env['account.journal'].sudo().search([('company_id', '=', company.id), ('name', '=', old)])
        if journal:
            journal.write({'name': new})
            renamed += journal.ids
    return renamed


def recovery_taxes(env, company):
    """Contracts that recover an advance and name no recovery taxes take their own taxes (finding 11)."""
    contracts = env['jakh.project.contract'].sudo().search([('company_id', '=', company.id), ('recovery_percent', '>', 0)])
    missing = contracts.filtered(lambda contract: contract.tax_ids and not contract.recovery_tax_ids)
    for contract in missing:
        if contract.state == 'draft':
            contract.recovery_tax_ids = contract.tax_ids
            continue
        # The product keeps the finance terms of an active contract. This sample was entered without them, so they are added below it.
        for tax in contract.tax_ids:
            env.cr.execute('INSERT INTO jakh_contract_recovery_tax_rel (jakh_project_contract_id, account_tax_id) VALUES (%s, %s)', [contract.id, tax.id])
        contract.invalidate_recordset(['recovery_tax_ids'])
    return missing.ids


def people(env, company):
    """The admin opens the demo company (finding 47); internal users without a time zone get Dubai's (finding 35)."""
    admins = env.ref('base.user_admin').filtered(lambda user: company in user.company_ids and user.company_id != company)
    admins.sudo().write({'company_id': company.id})
    zoneless = env['res.users'].sudo().search([('share', '=', False), ('tz', '=', False), ('company_ids', 'in', company.ids)])
    zoneless.write({'tz': DUBAI})
    return {'default_company': admins.ids, 'time_zone': len(zoneless)}


def open_items(env, company, kind):
    """The posted invoices or bills not yet paid, and their unreconciled receivable or payable lines."""
    moves = env['account.move'].sudo().search([('company_id', '=', company.id), ('state', '=', 'posted'),
                                               ('move_type', '=', kind),
                                               ('payment_state', 'in', ['not_paid', 'partial'])])
    lines = moves.line_ids.filtered(lambda line: line.account_type in ('asset_receivable', 'liability_payable')
                                    and not line.reconciled and line.date_maturity)
    return moves, lines


def due_dates(env, company, today=None):
    """Open invoices and bills fall due the whole weeks from the latest invoice date to today later (decision 7).
    Invoices and bills each count from their own latest: bills written since did not make the invoices current.
    Written in SQL like the demonstration calendar, so nothing is tracked or recomputed."""
    today = today or fields.Date.context_today(env['account.move'])
    moved = {}
    env.flush_all()
    for kind in ('out_invoice', 'in_invoice'):
        env.cr.execute(SQL("SELECT max(invoice_date) FROM account_move WHERE company_id = %s AND state = 'posted' "
                           "AND move_type = %s", company.id, kind))
        latest = env.cr.fetchone()[0]
        days = max((today - latest).days, 0) // 7 * 7 if latest else 0
        moves, lines = open_items(env, company, kind)
        if days and moves:
            env.cr.execute(SQL('UPDATE account_move SET invoice_date_due = invoice_date_due + %s WHERE id = ANY(%s) '
                               'AND invoice_date_due IS NOT NULL', days, moves.ids))
            env.cr.execute(SQL('UPDATE account_move_line SET date_maturity = date_maturity + %s WHERE id = ANY(%s)', days, lines.ids))
        moved[kind] = {'days': days, 'moves': len(moves) if days else 0}
    env.invalidate_all()
    return moved


def site_receipts(env, company):
    """A site receipt keeps the supplier's name of its day. The sample supplier was renamed later, and its orders with it."""
    renamed = []
    for receipt in env['jakh.site.receipt'].sudo().search([('company_id', '=', company.id), ('picking_id.partner_id', '!=', False)]):
        name = receipt.picking_id.partner_id.commercial_partner_id.name
        if receipt.supplier_name and receipt.supplier_name != name:
            env.cr.execute(SQL('UPDATE jakh_site_receipt SET supplier_name = %s WHERE id = %s', name, receipt.id))
            renamed.append(receipt.id)
    env.invalidate_all()
    return renamed


def services(env, company, today=None):
    """Open requests of the workshop are about today: new ones due over the next four weeks, work in progress reported
    in the last week. The nightly calendar keeps them there."""
    today = today or fields.Date.context_today(env['maintenance.request'])
    requests = env['maintenance.request'].sudo().search([
        ('company_id', '=', company.id), ('state', 'not in', ['done', 'cancelled']), ('schedule_date', '!=', False)], order='id')
    first = env.ref('maintenance.stage_0', raise_if_not_found=False)
    changed = []
    for index, request in enumerate(requests):
        if request.schedule_date.date() >= today - datetime.timedelta(days=14):
            continue
        new = request.stage_id == first
        day = today + datetime.timedelta(days=1 + index * 5 % 28 if new else -1 - index % 3)
        moment = datetime.datetime.combine(day, request.schedule_date.time())
        length = request.schedule_end and request.schedule_end - request.schedule_date
        env.cr.execute(SQL('UPDATE maintenance_request SET schedule_date = %s, schedule_end = %s, jakh_reported_on = %s WHERE id = %s',
                           moment, moment + length if length else None, today - datetime.timedelta(days=1 + index % 6), request.id))
        changed.append(request.id)
    env.invalidate_all()
    if changed:
        env['jakh.demo.calendar'].sudo()._register_records(requests.browse(changed), ['schedule_date', 'schedule_end', 'jakh_reported_on'])
    return changed


def owners_of_cases(env, company):
    """Open and closed site matters had one owner for everything: defects go to the site engineer, risks and permits to
    the project manager, quality keeps the rest."""
    Users = env['res.users'].sudo()
    moved = {}
    for login, kinds in (('staff.site_engineer', ['snag']), ('staff.project_manager', ['risk', 'permit'])):
        user = Users.search([('login', '=', login), ('company_ids', 'in', company.ids)], limit=1)
        cases = env['jakh.assurance.case'].sudo().search([('company_id', '=', company.id), ('kind', 'in', kinds)])
        if user and cases and len(cases.responsible_id) == 1 and cases.responsible_id != user:
            env.cr.execute(SQL('UPDATE jakh_assurance_case SET responsible_id = %s WHERE id = ANY(%s)', user.id, cases.ids))
            moved[login] = len(cases)
    env.invalidate_all()
    return moved


def contact_details(env, company):
    """A sample work email (example.com never delivers) and a phone number of the style the sample companies have."""
    filled = 0
    for employee in env['hr.employee'].sudo().search([('company_id', '=', company.id)], order='id'):
        values = {}
        if not employee.work_email:
            values['work_email'] = '%s@example.com' % '.'.join(re.sub(r'[^a-z ]', '', employee.name.lower()).split())
        if not employee.work_phone:
            values['work_phone'] = '+971 4 000 %04d' % (2000 + employee.id % 8000)
        if values:
            employee.write(values)
            filled += 1
    return filled


def welcome_cards(env):
    """The engine's own "Welcome ...!" card in everybody's to-do list."""
    cards = env['project.task'].sudo().search([('project_id', '=', False), ('name', '=like', 'Welcome %!')])
    cards.write({'active': False})
    return len(cards)


DUE_COLUMNS = {'account_move': {'invoice_date_due'}, 'account_move_line': {'date_maturity'}}


def facts_changed(before, after):
    """None when only due dates changed; otherwise the first other change."""
    for table, rows in before.items():
        if set(rows) != set(after[table]):
            return '%s rows added or removed' % table
        allowed = DUE_COLUMNS.get(table, set())
        for ident, old in rows.items():
            new = after[table][ident]
            changed = {key for key in old if old[key] != new.get(key)}
            if changed - allowed:
                return '%s %s changed: %s' % (table, ident, sorted(changed - allowed))
    return None


def run(env, *, commit=False, today=None):
    params, manifest = require_demo(env)
    prior = json.loads(params.get_str(KEY) or '{}')
    if prior and not prior.get('skipped'):
        return dict(prior, already_present=True)
    company = env['res.company'].browse(manifest['company_id'])
    env['jakh.demo.calendar'].sudo()._keep_current()  # the dates written below count from the calendar's own day
    env.flush_all()
    before = financial_baseline(env)
    mail_before = set(env['mail.mail'].sudo().search([]).ids)
    done = {name: value for name, value in prior.items() if name != 'skipped'}

    def part(function, *arguments):
        def step():
            done[function.__name__] = function(env, *arguments)
        step.__name__ = function.__name__
        return step

    def check():
        changed = facts_changed(before, financial_baseline(env))
        if changed:
            raise UserError('Accounting or project-control facts changed: %s.' % changed)
        if set(env['mail.mail'].sudo().search([]).ids) != mail_before:
            raise UserError('The demo test fixes queued mail.')
    groups = [(part(function, *arguments),) for function, *arguments in (
        (company_settings, company), (rename_uae_taxes,), (recovery_taxes, company), (approval_rules, company), (archive_leftovers,),
        (journals, company), (people, company), (due_dates, company, today), (site_receipts, company), (services, company, today),
        (owners_of_cases, company), (contact_details, company), (welcome_cards,))]
    with offline_only(), env.cr.savepoint(), patch.object(type(env['mail.thread']), '_notify_thread', return_value={}):
        skipped = run_steps(env, 'tidy', to_do(prior, groups), done, check)
        check()
        result = dict(done, stage='demo-test-fixes-20261218', skipped=skipped, accounting_facts_unchanged_but_due_dates=True,
                      mail_queued=False, records_deleted=0)
        params.set_str(KEY, json.dumps(result, sort_keys=True, default=str))
    if commit:
        env.cr.commit()
    else:
        env.cr.rollback()
        env.invalidate_all()
    return result


def verify(env):
    """Read-only: settings, TRN, the bands, no active leftovers, and a replay that changes nothing."""
    params, manifest = require_demo(env)
    if not params.get_str(KEY):
        raise UserError('The demo test fixes have not been applied; verification never applies them.')
    skipped = json.loads(params.get_str(KEY)).get('skipped')
    if skipped:
        return {'stage': 'demo-test-fixes-20261218-verification', 'skipped': skipped, 'read_only_transaction': True}
    company = env['res.company'].browse(manifest['company_id'])
    wrong = [name for name, value in COMPANY_SETTINGS.items() if name in company._fields and company[name] != value]
    if wrong or not company.vat:
        raise UserError('Demo company settings are not as decided: %s' % (wrong or ['vat']))
    Rule = env['jakh.approval.rule'].sudo()
    for document in RULE_DOCUMENTS:
        if document in env and Rule.search_count([('document_model', '=', document), ('company_id', '=', company.id)]) != 3:
            raise UserError('%s does not have its three amount bands.' % document)
    left = {records._name: len(records) for records in leftovers(env)}
    if left:
        raise UserError('Test or training leftovers are still active: %s' % left)
    replay = run(env)
    if replay.get('already_present') is not True:
        raise UserError('The demo test fixes replay must change nothing.')
    return {'stage': 'demo-test-fixes-20261218-verification', 'rules': 9, 'leftovers_active': 0,
            'read_only_transaction': True, 'new_rows_created': 0}
