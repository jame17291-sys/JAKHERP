"""A workshop with its next two weeks planned, for the planning board, the material plan and the first page of Manufacturing (1 January 2027).

Bollards, gates and kerbs are booked at the work centres; the last orders wait for the presenter to plan them. Three parts of the
bollard show the three things the material plan can say: a tube that nobody has asked for, anchor plates that come too late, and caps
that were asked for and not ordered yet. Two of the bollard orders can start: their parts are in the store.

A script of its own: the workshop examples run once, so a demonstration that has them would never get these. As the platform owner
(never superuser), demonstration database and company only, offline, no mail. Earlier accounting and project-control rows are compared
and must be unchanged. Default rolls back. verify() is read-only.
"""
import json
from datetime import timedelta

from odoo import Command, fields
from odoo.exceptions import UserError
from demo_people_and_contracts import quiet
from demo_workshop import WORKSHOP_PEOPLE, Workshop
from expand_sales_demo import financial_baseline
from extend_demo_readiness import require_demo

KEY = 'jakh.sales_demo.planning.v1'
PEOPLE = ('technical_engineer', 'purchase_manager', 'storekeeper', 'quality_hse', 'director')
# Product, units, and the first day it may start, counted from today. None: left without a time.
ORDERS = (('WP-BOLLARD', 12, 0), ('WP-GATE', 4, 0), ('WP-KERB', 40, 1), ('WP-BOLLARD', 16, 1), ('WP-GATE', 6, 3), ('WP-KERB', 60, 4),
          ('WP-BOLLARD', 24, 6), ('WP-GATE', 5, 7), ('WP-BOLLARD', 20, None), ('WP-KERB', 80, None))


def fail(message):
    raise UserError('Planning examples: %s' % message)


class Planning(Workshop):
    def __init__(self, env, manifest):
        self.env, self.company = env, env['res.company'].browse(manifest['company_id'])
        self.real_today = fields.Date.context_today(env.user)
        self.people = {code: self._person(code) for code in PEOPLE}
        self.people.update({code: self._workshop_person(code, *WORKSHOP_PEOPLE[code]) for code in ('production_manager', 'production_operator')})
        self.store = env['stock.warehouse'].search([('company_id', '=', self.company.id)], limit=1).lot_stock_id
        self.records = {}

    def product(self, code):
        found = self.env['product.product'].search([('default_code', '=', code), ('company_id', '=', self.company.id)])
        if len(found) != 1:
            fail('the workshop product %s is missing. Add the workshop examples first.' % code)
        return found

    def centre(self, code):
        return self.env['mrp.workcenter'].search([('code', '=', code), ('company_id', '=', self.company.id)], limit=1)

    def parts(self):
        """The bollard, its three parts and their suppliers."""
        supplier = self.env['res.partner'].create({
            'name': 'Coral Coast Street Furniture Parts', 'is_company': True, 'company_id': self.company.id, 'country_id': self.env.ref('base.ae').id,
            'supplier_rank': 1})
        mix, kerb = self.product('WS-MIX'), self.product('WP-KERB')
        make = lambda name, code, price, like, **values: self.env['product.product'].create(dict({
            'name': name, 'default_code': code, 'type': 'consu', 'is_storable': True, 'company_id': self.company.id, 'categ_id': like.categ_id.id,
            'standard_price': price, 'uom_id': mix.uom_id.id, 'purchase_method': 'receive', 'taxes_id': [Command.clear()],
            'supplier_taxes_id': [Command.clear()]}, **values))
        bought = lambda days, price: {'seller_ids': [Command.create({'partner_id': supplier.id, 'delay': days, 'price': price})]}
        self.tube = make('Galvanised bollard tube 114 mm, 1.2 m', 'WS-BTUBE', 74, mix, **bought(6, 74))
        self.plate = make('Anchor plate 200 × 200 mm', 'WS-BPLATE', 21, mix, **bought(10, 21))
        self.cap = make('Bollard cap, stainless', 'WS-BCAP', 16, mix, **bought(4, 16))
        self.bollard = make('Precast bollard 1.0 m', 'WP-BOLLARD', 0, kerb, tracking='lot', list_price=390)
        step = lambda name, code, minutes, sequence: Command.create({
            'name': name, 'workcenter_id': self.centre(code).id, 'time_mode': 'manual', 'time_cycle_manual': minutes, 'cost_mode': 'actual',
            'sequence': sequence})
        bom = self.env['mrp.bom'].create({
            'product_id': self.bollard.id, 'product_tmpl_id': self.bollard.product_tmpl_id.id, 'code': 'BOLLARD-R1', 'product_qty': 1, 'type': 'normal',
            'company_id': self.company.id, 'bom_line_ids': [Command.create({'product_id': part.id, 'product_qty': quantity}) for part, quantity in (
                (mix, 0.5), (self.tube, 1), (self.plate, 1), (self.cap, 1))],
            'operation_ids': [step('Cast the bollards', 'CAST', 15, 1), step('Finish and fit the cap', 'FIN', 10, 2)]})
        self.design(bom, 'order', 'BL-100 rev 1')
        self.keep('bollard', self.bollard | self.tube | self.plate | self.cap)
        self.supplier = supplier

    def purchase(self, product, quantity, days, confirm=True):
        order = self.by('purchase_manager')['purchase.order'].create({'partner_id': self.supplier.id, 'order_line': [Command.create({
            'product_id': product.id, 'product_qty': quantity, 'price_unit': product.standard_price, 'tax_ids': [Command.clear()],
            'date_planned': fields.Datetime.now() + timedelta(days=days)})]})
        if confirm:
            order.button_confirm()
            if order.state != 'purchase':
                fail('the order %s was not confirmed.' % order.name)
        return order

    def materials(self):
        """Enough for the first two bollard orders. Then one part each: not asked for, too late, and asked for."""
        for product, quantity in ((self.tube, 30), (self.plate, 30), (self.cap, 30)):
            with self.on(6):
                order = self.purchase(product, quantity, 2)
            with self.on(4):
                self.arrive(self.act('storekeeper', order.picking_ids).move_ids, quantity, None)
        self.keep('late_delivery', self.purchase(self.plate, 50, 20))
        self.keep('asked', self.purchase(self.cap, 50, 5, confirm=False))

    def orders_and_times(self):
        """New orders, and the work that already waited in the workshop, booked on the planning board."""
        board = self.by('production_manager')['jakh.workshop.board']
        today = board._today()  # The workshop's own day: until 4 in the morning in Dubai it is still yesterday in world time.
        day = lambda count: fields.Date.to_string(today + timedelta(days=count))
        for row in board.get_board(False, 7)['waiting'][:3]:
            board.plan_order(row['order_id'], day(0))
        made = self.env['mrp.production']
        for code, quantity, start in ORDERS:
            product = self.product(code)
            order = self.by('production_manager')['mrp.production'].create({
                'product_id': product.id, 'product_qty': quantity, 'bom_id': self.env['mrp.bom'].search([('product_id', '=', product.id)], limit=1).id,
                'date_start': fields.Datetime.now() + timedelta(days=8 if start is None else start),
                'date_deadline': fields.Datetime.now() + timedelta(days=12 if start is None else start + 6)})
            order.action_confirm()
            if start is not None:
                board.plan_order(order.id, day(start))
            made |= order.with_env(self.env)
        made.action_assign()
        self.keep('orders', made)

    def offcuts(self):
        """Handrail posts are cut from full bars. What is left of each bar goes back to the store with its own number."""
        tube, rest, kerb = self.product('WS-RHS'), self.product('WS-OFF'), self.product('WP-KERB')
        post = self.env['product.product'].create({
            'name': 'Handrail post 1.1 m', 'default_code': 'WP-RAIL', 'type': 'consu', 'is_storable': True, 'company_id': self.company.id,
            'categ_id': kerb.categ_id.id, 'uom_id': kerb.uom_id.id, 'tracking': 'lot', 'list_price': 95, 'taxes_id': [Command.clear()],
            'supplier_taxes_id': [Command.clear()]})
        bom = self.env['mrp.bom'].create({
            'product_id': post.id, 'product_tmpl_id': post.product_tmpl_id.id, 'code': 'RAIL-R1', 'product_qty': 4, 'type': 'normal',
            'company_id': self.company.id, 'bom_line_ids': [Command.create({'product_id': tube.id, 'product_qty': 1})],
            'byproduct_ids': [Command.create({'product_id': rest.id, 'product_qty': 1580, 'cost_share': 5})],
            'operation_ids': [Command.create({'name': 'Cut the posts to length', 'workcenter_id': self.centre('SAW').id, 'time_mode': 'manual',
                                              'time_cycle_manual': 12, 'cost_mode': 'actual'})]})
        self.design(bom, 'order', 'HP-110 rev 1')
        lots = self.env['stock.lot']
        for number in (1, 2):
            with self.on(6 - number):
                order = self.by('production_manager')['mrp.production'].create({'product_id': post.id, 'product_qty': 4, 'bom_id': bom.id})
                order.action_confirm()
                order.action_assign()
                self.operate(order)
                order.write({'lot_producing_ids': [Command.set(self.lot(post, 'RAIL-%02d' % number).ids)], 'qty_producing': 4})
                order._set_qty_producing()
                left = self.env['stock.lot'].create({'name': 'OFF-%03d' % number, 'product_id': rest.id, 'company_id': self.company.id})
                order.move_byproduct_ids.move_line_ids.lot_id = left
                order.button_mark_done()
                if order.state != 'done':
                    fail('the order %s for handrail posts was not completed.' % order.name)
                lots |= left
        self.keep('offcuts', lots)

    def run(self):
        for step in (self.parts, self.materials, self.offcuts, self.orders_and_times):
            step()
            self.env.flush_all()
            print('PLANNING', step.__name__, flush=True)
        return self.records


def shown(env, records):
    """What the three screens say, read as the platform owner."""
    board, plan = env['jakh.workshop.board'].get_board(False, 14), env['jakh.material.need']
    codes = {row.product_id.default_code: row.state for row in plan.search(plan.action_open()['domain'])}
    return {'booked': len(board['jobs']), 'waiting': len(board['waiting']), 'parts': {code: codes.get(code) for code in ('WS-BTUBE', 'WS-BPLATE', 'WS-BCAP')}}


def wrong(env, records):
    seen = shown(env, records)
    expected = {'WS-BTUBE': 'short', 'WS-BPLATE': 'late', 'WS-BCAP': 'asked'}
    return [] if seen['booked'] >= 12 and seen['waiting'] >= 2 and seen['parts'] == expected else seen


def run(env, *, commit=False):
    params, manifest = require_demo(env)
    prior = params.get_str(KEY)
    if prior:
        return dict(json.loads(prior), already_present=True)
    env['jakh.demo.calendar'].sudo()._keep_current()
    env.flush_all()
    before, mail_before = financial_baseline(env), env['mail.mail'].sudo().search_count([])
    with quiet(env):
        records = Planning(env, manifest).run()
        env.flush_all()
        after = financial_baseline(env)
        changed = [(table, ident) for table, rows in before.items() for ident, row in rows.items() if after[table].get(ident) != row]
        if changed:
            fail('earlier accounting or project-control rows changed (%s); the transaction is refused.' % changed[:3])
        if env['mail.mail'].sudo().search_count([]) != mail_before:
            fail('mail was queued; the transaction is refused.')
        if wrong(env, records):
            fail('the screens are not as described: %s' % wrong(env, records))
        result = {'stage': 'planning', 'records': records, 'earlier_accounting_and_project_rows_unchanged': True, 'mail_queued': False}
        params.set_str(KEY, json.dumps(result, sort_keys=True))
    if commit:
        env.cr.commit()
    else:
        env.cr.rollback()
        env.invalidate_all()
    return result


def verify(env):
    """Every record is still there and a replay changes nothing. The plan itself moves with the days, so it is not compared."""
    params, _manifest = require_demo(env)
    if not params.get_str(KEY):
        fail('they have not been applied; verification never applies them.')
    applied = run(env)
    gone = [key for key, row in applied['records'].items() if len(env[row['model']].browse(row['ids']).exists()) != len(row['ids'])]
    if applied.get('already_present') is not True or gone:
        fail('these examples are missing: %s' % gone)
    return {'stage': 'planning-verification', 'examples': len(applied['records']), 'read_only_transaction': True}
