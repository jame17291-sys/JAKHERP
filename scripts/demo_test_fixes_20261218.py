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
- finding 11: contracts with advance recovery and no recovery taxes take their contract's taxes, so new
  certificates charge VAT on the amount after recovery. Posted invoices keep what they say.

As the platform owner (never superuser), demonstration database and sales-demo company only, offline, no
mail. Accounting facts are compared before and after: only the due dates of open invoices and bills may
change. Default rolls back. Recorded in jakh.sales_demo.demo_test_fixes_20261218.v1; a replay changes nothing.
"""
from datetime import timedelta
import json
from unittest.mock import patch

from odoo import Command, fields
from odoo.exceptions import UserError
from odoo.tools import SQL
from customer_product import rename_uae_taxes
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
    keep = env.user | env.ref('base.user_admin') | env.ref('base.user_root')
    archived = {}
    for model, domain in LEFTOVERS:
        if model not in env or 'active' not in env[model]._fields:
            continue
        records = env[model].sudo().search(domain)
        if model == 'res.users':
            records -= keep
        if records:
            records.write({'active': False})
            archived.setdefault(model, []).extend(records.ids)
    return archived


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
        contract.recovery_tax_ids = contract.tax_ids
    return missing.ids


def people(env, company):
    """The admin opens the demo company (finding 47); internal users without a time zone get Dubai's (finding 35)."""
    admins = (env.user | env.ref('base.user_admin')).filtered(lambda user: company in user.company_ids and user.company_id != company)
    admins.sudo().write({'company_id': company.id})
    zoneless = env['res.users'].sudo().search([('share', '=', False), ('tz', '=', False), ('company_ids', 'in', company.ids)])
    zoneless.write({'tz': DUBAI})
    return {'default_company': admins.ids, 'time_zone': len(zoneless)}


def open_items(env, company):
    """The posted invoices and bills not yet paid, and their unreconciled receivable or payable lines."""
    moves = env['account.move'].sudo().search([('company_id', '=', company.id), ('state', '=', 'posted'),
                                               ('move_type', 'in', ['out_invoice', 'in_invoice']),
                                               ('payment_state', 'in', ['not_paid', 'partial'])])
    lines = moves.line_ids.filtered(lambda line: line.account_type in ('asset_receivable', 'liability_payable')
                                    and not line.reconciled and line.date_maturity)
    return moves, lines


def due_dates(env, company, today=None):
    """Open invoices and bills fall due the whole weeks from the latest invoice date to today later (decision 7).
    Written in SQL like the demonstration calendar, so nothing is tracked or recomputed."""
    today = today or fields.Date.context_today(env['account.move'])
    env.cr.execute(SQL("SELECT max(invoice_date) FROM account_move WHERE company_id = %s AND state = 'posted' "
                       "AND move_type IN ('out_invoice', 'in_invoice')", company.id))
    latest = env.cr.fetchone()[0]
    if not latest:
        return {'days': 0, 'moves': 0, 'lines': 0}
    days = max((today - latest).days, 0) // 7 * 7
    moves, lines = open_items(env, company)
    if days and moves:
        env.flush_all()
        env.cr.execute(SQL('UPDATE account_move SET invoice_date_due = invoice_date_due + %s WHERE id = ANY(%s) '
                           'AND invoice_date_due IS NOT NULL', days, moves.ids))
        if lines:
            env.cr.execute(SQL('UPDATE account_move_line SET date_maturity = date_maturity + %s WHERE id = ANY(%s)', days, lines.ids))
        env.invalidate_all()
    return {'days': days, 'latest_invoice_date': str(latest), 'moves': len(moves) if days else 0, 'lines': len(lines) if days else 0}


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
    prior = params.get_str(KEY)
    if prior:
        return dict(json.loads(prior), already_present=True)
    company = env['res.company'].browse(manifest['company_id'])
    env.flush_all()
    before = financial_baseline(env)
    mail_before = set(env['mail.mail'].sudo().search([]).ids)
    with offline_only(), env.cr.savepoint(), patch.object(type(env['mail.thread']), '_notify_thread', return_value={}):
        result = {'stage': 'demo-test-fixes-20261218',
                  'company_settings': company_settings(env, company),
                  'uae_taxes_renamed': rename_uae_taxes(env),
                  'recovery_taxes': recovery_taxes(env, company),
                  'approval_rules': approval_rules(env, company),
                  'leftovers_archived': archive_leftovers(env),
                  'journals_renamed': journals(env, company),
                  'people': people(env, company),
                  'due_dates': due_dates(env, company, today)}
        env.flush_all()
        changed = facts_changed(before, financial_baseline(env))
        if changed:
            raise UserError('Accounting or project-control facts changed (%s); the transaction is refused.' % changed)
        if set(env['mail.mail'].sudo().search([]).ids) != mail_before:
            raise UserError('The demo test fixes queued mail; the transaction is refused.')
        result.update({'accounting_facts_unchanged_but_due_dates': True, 'mail_queued': False, 'records_deleted': 0})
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
    company = env['res.company'].browse(manifest['company_id'])
    wrong = [name for name, value in COMPANY_SETTINGS.items() if name in company._fields and company[name] != value]
    if wrong or not company.vat:
        raise UserError('Demo company settings are not as decided: %s' % (wrong or ['vat']))
    Rule = env['jakh.approval.rule'].sudo()
    for document in RULE_DOCUMENTS:
        if document in env and Rule.search_count([('document_model', '=', document), ('company_id', '=', company.id)]) != 3:
            raise UserError('%s does not have its three amount bands.' % document)
    left = {model: env[model].sudo().search_count(domain) for model, domain in LEFTOVERS
            if model in env and 'active' in env[model]._fields}
    if any(left.values()):
        raise UserError('Test or training leftovers are still active: %s' % {k: v for k, v in left.items() if v})
    replay = run(env)
    if replay.get('already_present') is not True:
        raise UserError('The demo test fixes replay must change nothing.')
    return {'stage': 'demo-test-fixes-20261218-verification', 'rules': 9, 'leftovers_active': 0,
            'read_only_transaction': True, 'new_rows_created': 0}
