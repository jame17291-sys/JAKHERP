"""Demo data fixes from the walkthrough findings 15 and 16 (release R45, 19 November 2026).

- Walkthrough 15, Procurement > Requests for Quotation showed "Days to Order" -155.66. The engine's figure is the
  average time from creating a purchase order to approving it. The demonstration's confirmed orders were created when
  it was seeded (18 November 2026) but carry their real, earlier approval dates, so most were "approved" months before
  they were created. jakh_operations now leaves such orders out of the average (an imported history does the same);
  this phase gives the demonstration's orders a creation date before their approval: one to four days before (by
  order), the way a buyer prepares an order before it is approved. The order's creation entry in its history (written
  by R44's history phase at the creation time, by the order's creator) moves with it, so the history still reads
  "created, then approved" and R44's history replay still finds its entries.
- Walkthrough 16, some contact names end in "(Demo)" ("Silver Palm Investments (Demo)", "Titan Piling & Shoring
  (Demo)") and others not. The suffix is removed from every contact of the demonstration database, never from the
  two demonstration companies themselves (or a contact that is a company's own record), and from the employees'
  earlier employers on their resumes (R44's team phase wrote "Dunebridge Construction (Demo)" and three others). A
  contact whose name without the suffix is already taken by another contact of the same company keeps its name and
  is reported.

As the platform owner (never superuser), demonstration database and sales-demo company only, offline, no mail.
Creation dates and history dates are written in SQL so no tracking message claims that someone changed an order;
names through the ORM, so every stored display name follows. Accounting and project-control facts are compared before
and after: only the stored partner display name of the renamed contacts' documents may change, and only to the new
name. Default rolls back. Recorded in jakh.sales_demo.r45_walkthrough.v1; a replay finds it and changes nothing.
verify() is read-only: no confirmed order approved before it was created, Days to Order a figure that is not negative,
every order's creation entry at its creation time, no "(Demo)" contact or resume line left, then a replay.
"""
from datetime import timedelta
import json
from unittest.mock import patch

from odoo.exceptions import UserError
from odoo.tools import SQL
from expand_sales_demo import financial_baseline
from extend_demo_readiness import require_demo
from seed_construction_demo import offline_only

KEY = 'jakh.sales_demo.r45_walkthrough.v1'
STAGE = 'r45-walkthrough'
SUFFIX = ' (Demo)'
LEAD_DAYS = 4  # an order is created one to LEAD_DAYS days before its approval


def fail(message):
    raise UserError('R45 walkthrough fixes: %s' % message)


def lead_days(order_id):
    """One to four days, by order, so the average is a realistic few days and no two neighbours look copied."""
    return 1 + order_id % LEAD_DAYS


def plain_name(name):
    return name[:-len(SUFFIX)] if name and name.endswith(SUFFIX) else name


def same_time(left, right):
    return bool(left and right) and abs((left - right).total_seconds()) < 1


def orders_to_date(env, company):
    """The company's confirmed orders whose approval comes before their creation."""
    return env['purchase.order'].sudo().search([('company_id', '=', company.id), ('state', 'in', ('purchase', 'done')),
                                                ('date_approve', '!=', False)]).filtered(
        lambda order: order.create_date and order.date_approve < order.create_date)


def creation_entries(env, order):
    """The order's creation entries: by its creator, at its creation time."""
    return env['mail.message'].sudo().search([('model', '=', 'purchase.order'), ('res_id', '=', order.id),
                                              ('author_id', '=', order.create_uid.partner_id.id)]).filtered(
        lambda message: same_time(message.date, order.create_date))


def date_orders(env, company):
    moved = []
    for order in orders_to_date(env, company):
        created = order.date_approve - timedelta(days=lead_days(order.id))
        entries = creation_entries(env, order)
        env.cr.execute(SQL('UPDATE purchase_order SET create_date = %s WHERE id = %s', created, order.id))
        if entries:
            env.cr.execute(SQL('UPDATE mail_message SET date = %s WHERE id IN %s', created, tuple(entries.ids)))
        moved.append({'order': order.name, 'created': str(created), 'history_entries': len(entries)})
    env['purchase.order'].invalidate_model(['create_date'])
    env['mail.message'].invalidate_model(['date'])
    return moved


def demo_partners(env):
    """Contacts whose name ends in "(Demo)", never a company's own record."""
    company_partners = env['res.company'].sudo().with_context(active_test=False).search([]).partner_id
    return env['res.partner'].sudo().with_context(active_test=False).search(
        [('name', '=like', '%' + SUFFIX)]) - company_partners


def rename_partners(env):
    renamed, kept = [], []
    Partner = env['res.partner'].sudo().with_context(active_test=False)
    for partner in demo_partners(env):
        new = plain_name(partner.name)
        taken = Partner.search_count([('id', '!=', partner.id), ('name', '=', new), ('company_id', '=', partner.company_id.id)])
        if taken:
            kept.append(partner.name)
            continue
        renamed.append({'id': partner.id, 'from': partner.name, 'to': new})
        partner.write({'name': new})
    return renamed, kept


def rename_resume_lines(env):
    lines = env['hr.resume.line'].sudo().search([('name', 'like', SUFFIX)]) if 'hr.resume.line' in env else []
    count = 0
    for line in lines:
        line.write({'name': line.name.replace(SUFFIX, '')})
        count += 1
    return count


def facts_changed(before, after, renamed):
    """Accounting and project-control rows unchanged, except the stored display name of a renamed contact's documents,
    which must now be its new name. Returns the changed move ids or a reason."""
    names = {row['to'] for row in renamed}
    partner_ids = {row['id'] for row in renamed}
    moves = set()
    for table, rows in before.items():
        if set(rows) != set(after[table]):
            return 'rows were added or removed in %s' % table
        for ident, old in rows.items():
            new = after[table][ident]
            if new == old:
                continue
            changed = {key for key in old if old[key] != new.get(key)}
            if (table == 'account_move' and changed <= {'invoice_partner_display_name', 'write_date', 'write_uid'}
                    and (old.get('partner_id') in partner_ids or old.get('commercial_partner_id') in partner_ids)
                    and any(name in (new['invoice_partner_display_name'] or '') for name in names)):
                moves.add(ident)
                continue
            return '%s %s changed: %s' % (table, ident, sorted(changed))
    return moves


def days_to_order(env):
    return env['purchase.order'].retrieve_dashboard()['global']['days_to_order']


def run(env, *, commit=False):
    params, manifest = require_demo(env)
    prior = params.get_str(KEY)
    if prior:
        result = json.loads(prior)
        return dict(result, already_present=True)
    company = env['res.company'].browse(manifest['company_id'])
    env.flush_all()
    before = financial_baseline(env)
    mail_before = set(env['mail.mail'].sudo().search([]).ids)
    with offline_only(), env.cr.savepoint(), patch.object(type(env['mail.thread']), '_notify_thread', return_value={}):
        moved = date_orders(env, company)
        renamed, kept = rename_partners(env)
        resume_lines = rename_resume_lines(env)
        env.flush_all()
        moves = facts_changed(before, financial_baseline(env), renamed)
        if isinstance(moves, str):
            fail('accounting or project-control facts changed (%s); the transaction is refused.' % moves)
        if set(env['mail.mail'].sudo().search([]).ids) != mail_before:
            fail('mail was queued; the transaction is refused.')
        figure = days_to_order(env)
        if figure is not False and float(figure) < 0:
            fail('Days to Order is still negative (%s).' % figure)
        result = {'stage': STAGE, 'orders_dated': len(moved), 'orders': moved, 'days_to_order': figure,
                  'partners_renamed': len(renamed), 'partners': renamed, 'partners_kept': kept,
                  'resume_lines_renamed': resume_lines, 'documents_display_name': len(moves),
                  'accounting_and_project_facts_unchanged': True, 'mail_queued': False}
        params.set_str(KEY, json.dumps(result, sort_keys=True, default=str))
    if commit:
        env.cr.commit()
    else:
        env.cr.rollback()
        env.invalidate_all()
    return result


def verify(env):
    """Read-only: no confirmed order approved before it was created and each creation entry at its creation time;
    Days to Order not negative; no "(Demo)" contact or resume line; a replay that changes nothing. The caller rolls back."""
    params, manifest = require_demo(env)
    if not params.get_str(KEY):
        fail('the fixes have not been applied; verification never applies them.')
    company = env['res.company'].browse(manifest['company_id'])
    early = orders_to_date(env, company)
    if early:
        fail('%d confirmed orders are still approved before they were created.' % len(early))
    recorded = json.loads(params.get_str(KEY))
    names = {row['order'] for row in recorded['orders'] if row['history_entries']}
    orders = env['purchase.order'].sudo().search([('name', 'in', sorted(names)), ('company_id', '=', company.id)])
    missing = orders.filtered(lambda order: not creation_entries(env, order))
    if missing:
        fail('orders without a creation entry at their creation time: %s' % missing.mapped('name'))
    figure = days_to_order(env)
    if figure is not False and float(figure) < 0:
        fail('Days to Order is negative (%s).' % figure)
    left = demo_partners(env).filtered(lambda partner: partner.name not in recorded['partners_kept'])
    if left:
        fail('contacts still end in "(Demo)": %s' % left.mapped('name')[:10])
    if 'hr.resume.line' in env and env['hr.resume.line'].sudo().search_count([('name', 'like', SUFFIX)]):
        fail('resume lines still name "(Demo)" employers.')
    renamed_ids = {row['id'] for row in recorded['partners']}
    touched = env['res.company'].sudo().with_context(active_test=False).search([]).partner_id.filtered(
        lambda partner: partner.id in renamed_ids)
    if touched:
        fail('a company\'s own contact was renamed: %s' % touched.mapped('name'))
    replay = run(env)
    if replay.get('already_present') is not True:
        fail('a replay must change nothing.')
    return {'stage': STAGE + '-verification', 'orders_approved_before_creation': 0, 'days_to_order': figure,
            'demo_suffix_contacts_left': 0, 'kept_because_taken': recorded['partners_kept'],
            'read_only_transaction': True, 'new_rows_created': 0, 'browser_acceptance_completed': False}
