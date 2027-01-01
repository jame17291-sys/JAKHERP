"""Two orders that did not arrive in full, for the screens of "Close the rest of the order" (30 December 2026).

Cement: the rest is closed, so its money is free again and the order stays on record. Blocks: the stores answered "No
backorder" and purchasing still has to decide. That one is left open for the presenter and for the guide.

A script of its own: the workshop and people examples run once, so a demonstration that has them would never get these.
As the platform owner (never superuser), demonstration database and company only, offline, no mail. Earlier accounting
and project-control rows are compared and must be unchanged. Default rolls back. verify() is read-only.
"""
import json

from odoo import Command, fields
from odoo.exceptions import UserError
from demo_people_and_contracts import quiet
from demo_workshop import Workshop
from expand_sales_demo import financial_baseline
from extend_demo_readiness import require_demo

KEY = 'jakh.sales_demo.order_closing.v1'
PROJECT = 'Marina Gate'
PEOPLE = ('director', 'project_manager', 'procurement', 'storekeeper')


def fail(message):
    raise UserError('Order closing examples: %s' % message)


class Orders(Workshop):
    def __init__(self, env, manifest):       # the workshop people are not needed here
        self.env, self.company = env, env['res.company'].browse(manifest['company_id'])
        self.real_today = fields.Date.context_today(env.user)
        self.people = {code: self._person(code) for code in PEOPLE}
        self.unit = env.ref('uom.product_uom_unit')
        self.records = {}

    def package(self, amount):
        """The work package of the sample project with the most budget left."""
        Entry = self.env['jakh.project.control.entry'].sudo()
        rows = self.env['jakh.wbs'].search([('company_id', '=', self.company.id), ('state', '=', 'released'), ('project_id.name', 'like', PROJECT)])
        room = {row: float(Entry._effective_budget(row) - Entry._sum(row, ['commitment'])) for row in rows}
        best = max(rows, key=room.get, default=rows)
        if not best or room[best] < amount:
            fail('no work package of the sample project has budget left.')
        return best

    def short(self, key, name, code, ordered, arrived, price, days):
        """Requested, approved, ordered and received in part; the storekeeper answers "No backorder"."""
        product = self.env['product.product'].create({
            'name': name, 'default_code': code, 'type': 'consu', 'is_storable': True, 'company_id': self.company.id, 'standard_price': price,
            'uom_id': self.unit.id, 'purchase_method': 'receive', 'taxes_id': [Command.clear()], 'supplier_taxes_id': [Command.clear()]})
        with self.on(days):
            package = self.package(ordered * price)
            request = self.by('project_manager')['jakh.purchase.request'].create({
                'name': '%s for the podium' % name, 'material_plan_reference': 'Podium blockwork', 'project_id': package.project_id.id,
                'wbs_id': package.id, 'required_date': fields.Date.today(), 'supplier_id': self.supplier.id, 'line_ids': [Command.create({
                    'name': name, 'product_id': product.id, 'uom_id': self.unit.id, 'quantity': ordered})]})
            self.by('procurement')['jakh.purchase.request.cost'].create({'line_id': request.line_ids.id, 'unit_price': price})
            request.action_submit()
            self.act('director', request).action_approve()
            self.act('procurement', request).action_release()
            order = self.act('procurement', request).purchase_order_id
            order.button_confirm()
        with self.on(days - 1):
            receipt = self.act('storekeeper', order.picking_ids)
            receipt.move_ids.write({'quantity': arrived, 'picked': True})
            receipt.with_context(skip_backorder=True, picking_ids_not_to_backorder=receipt.ids).button_validate()
        if not order.jakh_rest_waiting:
            fail('the order %s does not wait for its rest to be closed.' % order.name)
        return self.keep(key, order)

    def run(self):
        self.supplier = self.env['res.partner'].create({
            'name': 'Amber Dune Building Materials', 'is_company': True, 'company_id': self.company.id, 'country_id': self.env.ref('base.ae').id,
            'supplier_rank': 1})
        closed = self.short('closed_order', 'Portland cement 50 kg (bag)', 'OC-CEM', 400, 340, 16, 9)
        with self.on(7):
            closed._jakh_close_rest(closed._jakh_rest_lines(), 'The supplier has no more stock this month.')
        self.short('waiting_order', 'Hollow block 200 mm', 'OC-BLK', 1200, 900, 3, 3)
        return self.records


def wrong(env, records):
    """What the two orders no longer show."""
    closed, waiting = (env['purchase.order'].browse(records[key]['ids']).exists() for key in ('closed_order', 'waiting_order'))
    return [] if closed.jakh_has_closed and not closed.jakh_can_close_rest and waiting.jakh_rest_waiting else [closed.name, waiting.name]


def run(env, *, commit=False):
    params, manifest = require_demo(env)
    prior = params.get_str(KEY)
    if prior:
        return dict(json.loads(prior), already_present=True)
    env['jakh.demo.calendar'].sudo()._keep_current()
    env.flush_all()
    before, mail_before = financial_baseline(env), env['mail.mail'].sudo().search_count([])
    with quiet(env):
        records = Orders(env, manifest).run()
        env.flush_all()
        after = financial_baseline(env)
        changed = [(table, ident) for table, rows in before.items() for ident, row in rows.items() if after[table].get(ident) != row]
        if changed:
            fail('earlier accounting or project-control rows changed (%s); the transaction is refused.' % changed[:3])
        if env['mail.mail'].sudo().search_count([]) != mail_before:
            fail('mail was queued; the transaction is refused.')
        if wrong(env, records):
            fail('the orders are not as described: %s' % wrong(env, records))
        result = {'stage': 'order-closing', 'records': records, 'earlier_accounting_and_project_rows_unchanged': True, 'mail_queued': False}
        params.set_str(KEY, json.dumps(result, sort_keys=True))
    if commit:
        env.cr.commit()
    else:
        env.cr.rollback()
        env.invalidate_all()
    return result


def verify(env):
    params, _manifest = require_demo(env)
    if not params.get_str(KEY):
        fail('they have not been applied; verification never applies them.')
    applied = run(env)
    if applied.get('already_present') is not True or wrong(env, applied['records']):
        fail('the orders are not as described.')
    return {'stage': 'order-closing-verification', 'examples': len(applied['records']), 'read_only_transaction': True}
