"""Examples for quality and the workshop on the demonstration database (30 December 2026).

Everything the walkthrough needs on the new screens: quality control points, measuring tools, checks at the receiving
deck with every way a rejection can end (credit note, replacement, accepted with the engineer's approval, corrected,
recycled, thrown away, still waiting), the three ways to produce (one design for one project, make to order, make to
stock), moulds with their services, curing with strength tests, cutting plans, operation checks on the workshop
screen, rejected batch units, waste transfers and the figures that follow from them (first-time pass rate, cost of
poor quality).

One new fictional project of the demonstration company carries the project work, so no earlier project changes its
figures. Every step is the normal action of the person whose job it is; nothing is written past a rule. Strengths,
limits, service intervals and times are made-up examples, not engineering advice, and the records say so.

As the platform owner (never superuser), demonstration database and company only, offline, no mail. Earlier accounting
and project-control rows are compared and must be unchanged; the new project adds its own. Default rolls back.
Recorded in KEY; a replay finds it and changes nothing. verify() is read-only.
"""
import json
from contextlib import contextmanager
from datetime import datetime, timedelta
from io import BytesIO
from unittest.mock import patch

from freezegun import freeze_time
from odoo import Command, fields
from odoo.exceptions import UserError
from expand_sales_demo import financial_baseline
from extend_demo_readiness import require_demo
from seed_construction_demo import offline_only
from uae_calendar import working_moment

KEY = 'jakh.sales_demo.workshop.v1'
PROJECT = 'Silver Palm Boundary Walls and Gates'
EXAMPLE = 'Example value for the demonstration. The responsible engineer gives the real one.'
# The two workshop designations are newer than the other demonstration people.
# Key: the name and the designation. The second project manager records installations, because the
# person who accepts the batch on site must be somebody else.
WORKSHOP_PEOPLE = {'production_manager': ('Bilal Nasser', 'production_manager'),
                   'production_operator': ('Sunil Fernando', 'production_operator'),
                   'site_project_manager': ('Rashid Karim', 'project_manager')}
PEOPLE = ('director', 'project_manager', 'procurement', 'purchase_manager', 'storekeeper', 'quality_hse', 'technical_engineer',
          'cfo', 'accountant', 'site_engineer')
# Each screen of the walkthrough and the fewest records it must show.
SCREENS = {
    'jakh.quality.point': 5, 'jakh.quality.gauge': 4, 'jakh.quality.check': 12, 'jakh.quality.rejection': 8, 'jakh.quality.recovery': 2,
    'jakh.quality.cost': 3, 'jakh.fabrication.release': 3, 'jakh.fabrication.inspection': 2, 'jakh.fabrication.concession': 1,
    'jakh.fabrication.scrap': 1, 'jakh.fabrication.tool': 4, 'jakh.fabrication.tool.use': 2, 'jakh.fabrication.tool.service': 2,
    'jakh.fabrication.rework': 1, 'jakh.fabrication.replacement': 1, 'jakh.fabrication.relabel': 1, 'jakh.fabrication.custody': 1,
    'jakh.fabrication.notice': 1, 'jakh.fabrication.part': 1, 'jakh.fabrication.alternate': 1, 'jakh.fabrication.transfer': 1,
    'jakh.fabrication.revision': 1, 'jakh.fabrication.reversal': 1, 'jakh.fabrication.loss': 1, 'jakh.fabrication.adjustment': 1,
    'jakh.fabrication.installation': 1, 'jakh.fabrication.stoppage': 2, 'jakh.project.stock': 1, 'jakh.project.stock.release': 1,
    'jakh.curing.plan': 2, 'jakh.curing': 3, 'jakh.curing.test': 6, 'jakh.fabrication.cutting': 3, 'jakh.fabrication.waste': 3,
}


def fail(message):
    raise UserError('Workshop examples: %s' % message)


def picture(text):
    """A drawn stand-in for a site photo. It says that it is an example."""
    from PIL import Image, ImageDraw
    image = Image.new('RGB', (960, 640), '#d9d4c8')
    draw = ImageDraw.Draw(image)
    draw.rectangle((90, 130, 870, 510), fill='#a8a49b', outline='#6f6b63', width=6)
    draw.line((250, 130, 330, 260, 290, 360, 400, 510), fill='#4a4640', width=7)
    draw.text((100, 40), text, fill='#2f2b26', font_size=34)
    draw.text((100, 560), 'Example picture for the demonstration', fill='#2f2b26', font_size=26)
    stream = BytesIO()
    image.save(stream, 'PNG')
    return stream.getvalue()


class Workshop:
    def __init__(self, env, manifest):
        self.env, self.company = env, env['res.company'].browse(manifest['company_id'])
        self.real_today = fields.Date.context_today(env.user)
        self.people = {code: self._person(code) for code in PEOPLE}
        self.people.update({code: self._workshop_person(code, *who) for code, who in WORKSHOP_PEOPLE.items()})
        self.warehouse = env['stock.warehouse'].search([('company_id', '=', self.company.id)], limit=1)
        self.store = self.warehouse.lot_stock_id
        self.unit = env.ref('uom.product_uom_unit')
        self.records = {}

    # ------------------------------------------------------------ helpers

    def _person(self, code):
        Users = self.env['res.users'].sudo()
        preset = self.env['jakh.access.preset'].sudo().search([('code', '=', code)], limit=1)
        user = self.env['jakh.view.as']._colleague(preset) or Users.search([('login', '=', 'view-as.' + code)])
        if len(user) != 1 or self.company not in user.company_ids:
            fail('the demonstration person for "%s" is missing.' % code)
        return user

    def _workshop_person(self, code, name, designation):
        login = 'view-as.' + code
        user = self.env['res.users'].with_context(active_test=False).search([('login', '=', login)])
        if user and not user.jakh_view_as_demo:
            fail('the login %s belongs to a real account.' % login)
        preset = self.env['jakh.access.preset'].search([('code', '=', designation), ('available', '=', True)])
        if not preset:
            fail('the designation "%s" is not available.' % designation)
        if user.active and user.jakh_access_preset_id == preset and self.company in user.company_ids:
            return user
        if user and not user.active:
            user.active = True
        setup = self.env['jakh.access.setup'].create({
            'target_user_id': user.id or False, 'name': name, 'login': login, 'designation': preset.name, 'preset_id': preset.id,
            'project_scope': 'company', 'company_ids': [Command.set((user.company_ids | self.company).ids)], 'company_id': self.company.id,
            'lang': self.env.user.lang or 'en_US', 'reason': 'Workshop demonstration user'})
        setup.action_preview()
        setup.action_apply()
        setup.target_user_id.write({'jakh_view_as_demo': True, 'notification_type': 'inbox', 'tz': 'Asia/Dubai'})
        return setup.target_user_id

    def by(self, code):
        """The environment of one person, in the demonstration company only."""
        return self.env(user=self.people[code], context=dict(self.env.context, allowed_company_ids=[self.company.id]))

    def act(self, code, record):
        return record.with_env(self.by(code))

    @contextmanager
    def on(self, days_ago, hour=6, after=None):
        """Work as on that day. Hours are UTC, so 6 is ten in the morning in Dubai. `after`: when the ERP first allows it."""
        moment = working_moment(self.real_today, days_ago, hour, after)
        with freeze_time(min(moment, datetime.utcnow().replace(microsecond=0))):
            yield

    def keep(self, key, record):
        if not record:
            fail('nothing was recorded for "%s".' % key)
        self.records[key] = {'model': record._name, 'ids': record.ids}
        return record

    def file(self, code, name, text=None):
        """A picture that the person adds to a new record."""
        return [Command.create({'name': name, 'raw': picture(text or name.rsplit('.', 1)[0])})]

    def account(self, code, name, kind):
        found = self.env['account.account'].search([('code', '=', code), ('company_ids', 'in', self.company.ids)], limit=1)
        return found or self.env['account.account'].with_context(skip_auto_account_journal_creation=True).create({
            'code': code, 'name': name, 'account_type': kind, 'company_ids': [Command.set(self.company.ids)]})

    # ------------------------------------------------------------ setting up

    def setup(self):
        env, company = self.env, self.company
        self.expense = self.account('500191', 'Workshop material and labour', 'expense_direct_cost')
        self.loss = self.account('500192', 'Scrap and rejected goods', 'expense')
        self.progress = self.account('121191', 'Workshop work in progress', 'asset_current')
        scrap = company.scrap_location_id
        if not scrap.valuation_account_id:
            scrap.valuation_account_id = self.loss
        inventory = company.account_stock_valuation_id
        materials, products = env['product.category'].create([{
            'name': name, 'property_cost_method': 'average', 'property_valuation': 'real_time',
            'property_stock_valuation_account_id': inventory.id, 'property_account_expense_categ_id': self.expense.id}
            for name in ('Workshop materials', 'Workshop products')])
        mm = env.ref('uom.product_uom_millimeter')

        def product(name, code, price, category=materials, tracking='lot', unit=None, **values):
            return env['product.product'].create(dict({
                'name': name, 'default_code': code, 'type': 'consu', 'is_storable': True, 'company_id': company.id, 'categ_id': category.id,
                'standard_price': price, 'tracking': tracking, 'uom_id': (unit or self.unit).id, 'purchase_method': 'receive',
                'taxes_id': [Command.clear()], 'supplier_taxes_id': [Command.clear()]}, **values))
        self.mesh = product('Reinforcement mesh A252 sheet', 'WS-MESH', 95)
        self.insert = product('Lifting insert 2.5 t', 'WS-INS', 28)
        self.mix = product('Precast concrete C40 (bag mix, unit)', 'WS-MIX', 120, tracking=False)
        self.tube = product('Steel hollow section 50×50×3 (6 m bar)', 'WS-RHS', 165)
        self.offcut = product('Steel hollow section 50×50×3 offcut (mm)', 'WS-OFF', 0.02, unit=mm)
        self.hinge = product('Heavy gate hinge', 'WS-HNG', 42, tracking=False)
        self.plywood = product('Shutter plywood 18 mm, 2.44 × 1.22 m', 'WS-PLY', 88)
        self.dowel = product('Stainless dowel 12 × 200', 'WS-DOW', 18)
        self.mortar = product('Structural repair mortar (bag)', 'WS-MOR', 65)
        self.tube_4 = product('Steel hollow section 50×50×4 (6 m bar)', 'WS-RHS4', 205)
        self.rubble = product('Crushed concrete for backfill (kg)', 'WS-RUB', 0, tracking=False)
        self.panel = product('Precast boundary wall panel 3.0 × 2.0 m', 'WP-PANEL', 0, products)
        self.gate = product('Steel pedestrian gate 1.2 × 2.1 m', 'WP-GATE', 0, products, list_price=2400)
        self.frame = product('Steel gate frame for project', 'WP-FRAME', 0, products)
        self.post = product('Welded gate post with hinges', 'WP-POST', 0, products)
        self.coping = product('Precast wall coping 1.0 m', 'WP-COPING', 0, products)
        self.kerb = product('Precast kerb 900 mm', 'WP-KERB', 0, products, list_price=65)
        self.cover = product('Precast manhole cover 700 mm', 'WP-COVER', 0, products, list_price=310)
        place = self.panel.with_company(company).property_stock_production
        if not place.valuation_account_id:
            place.valuation_account_id = self.progress
        self.warehouse.int_type_id.active = True
        self.site = env['stock.location'].search([('usage', '=', 'inventory'), ('company_id', '=', company.id), ('valuation_account_id', '!=', False),
                                                  ('id', '!=', scrap.id), ('id', '!=', place.id)], limit=1)
        if not self.site:
            self.site = env['stock.location'].create({'name': 'Project consumption', 'usage': 'inventory', 'company_id': company.id,
                                                      'valuation_account_id': self.expense.id})
        # Good units go to their own rack after the check, without anyone choosing it.
        racks = env['stock.location'].create([{'name': name, 'location_id': self.store.id, 'usage': 'internal'}
                                              for name in ('Precast yard', 'Metal rack')])
        env['stock.putaway.rule'].create([{'product_id': row.id, 'location_in_id': self.store.id, 'location_out_id': rack.id}
                                          for row, rack in ((self.kerb, racks[0]), (self.cover, racks[0]), (self.gate, racks[1]))])
        Partner = env['res.partner']
        self.supplier, self.fixings, self.carrier, self.coater, self.buyer = Partner.create([
            {'name': name, 'is_company': True, 'company_id': company.id, 'country_id': env.ref('base.ae').id, **extra} for name, extra in (
                ('Falcon Bay Steel Supplies', {'supplier_rank': 1}), ('Lagoon Fixings Trading', {'supplier_rank': 1}),
                ('Desert Loop Waste Services', {'supplier_rank': 1}), ('Blue Harbour Coatings', {'supplier_rank': 1}), ('Creek View Landscaping', {'customer_rank': 1}))])
        self.centres = env['mrp.workcenter'].create([
            {'name': name, 'code': code, 'costs_hour': rate, 'expense_account_id': self.expense.id, 'company_id': company.id}
            for name, code, rate in (('Casting bed', 'CAST', 140), ('Finishing and crane', 'FIN', 90), ('Saw', 'SAW', 75), ('Welding bay', 'WELD', 110))])
        self.keep('work_centres', self.centres)

    def tools(self):
        """Moulds and tools, one of them due for a service, and the schedules that concrete cures by."""
        make = self.by('production_manager')['jakh.fabrication.tool'].create
        days = lambda count: self.real_today - timedelta(days=count)
        keeper = self.people['production_manager'].id
        self.wall_mould, spare, self.kerb_mould, jig, spreader = make([
            {'code': 'M-01', 'name': 'Wall panel steel mould 3.0 × 2.0 m', 'kind': 'mould', 'product_ids': [Command.set(self.panel.ids)], 'units_per_use': 2,
             'service_every': 40, 'life': 600, 'opening_uses': 24, 'acquired_on': days(420), 'place': 'Casting hall, bay 1', 'responsible_id': keeper, 'note': EXAMPLE},
            # Free, so that the next panel can be cast while the last ones still cure in the first mould.
            {'code': 'M-03', 'name': 'Wall panel steel mould 3.0 × 2.0 m, second', 'kind': 'mould', 'product_ids': [Command.set(self.panel.ids)],
             'units_per_use': 2, 'service_every': 40, 'life': 600, 'acquired_on': days(20), 'place': 'Casting hall, bay 1', 'responsible_id': keeper, 'note': EXAMPLE},
            {'code': 'M-02', 'name': 'Kerb battery mould, 10 units', 'kind': 'mould', 'product_ids': [Command.set((self.kerb | self.cover).ids)], 'units_per_use': 10,
             'service_every': 60, 'life': 900, 'opening_uses': 58, 'acquired_on': days(300), 'place': 'Casting hall, bay 2', 'responsible_id': keeper,
             'stop_when_due': False, 'note': EXAMPLE},
            {'code': 'J-01', 'name': 'Gate welding jig', 'kind': 'jig', 'product_ids': [Command.set((self.gate | self.frame).ids)], 'service_days': 180,
             'acquired_on': days(120), 'place': 'Welding bay', 'responsible_id': keeper, 'note': EXAMPLE},
            {'code': 'L-01', 'name': 'Panel lifting beam 5 t', 'kind': 'lifting', 'service_days': 90, 'acquired_on': days(200),
             'place': 'Crane bay', 'responsible_id': keeper, 'note': EXAMPLE}])
        self.keep('tools', self.wall_mould | spare | self.kerb_mould | jig | spreader)
        self.jig = jig
        with self.on(45):
            service = self.by('production_manager')['jakh.fabrication.tool.service'].browse(jig.action_service()['res_id'])
            service.write({'work': 'Clamps replaced and the jig measured against the drawing.'})
            service.action_done()
        with self.on(1):
            self.by('production_manager')['jakh.fabrication.tool.service'].browse(spreader.action_service()['res_id']).work = 'Sent for its load test.'
        plan = self.by('technical_engineer')['jakh.curing.plan'].create
        common = {'lowest': 10, 'highest': 60, 'instructions': 'Keep the units covered and damp. ' + EXAMPLE}
        self.wall_curing, self.kerb_curing = plan([
            dict(common, name='Wall panels C40', reference='Mix C40-P, method statement MS-07 (example)', strip_hours=16, cure_days=7, line_ids=[
                Command.create({'name': 'Before the mould is opened', 'age_days': 1, 'needed_for': 'strip', 'minimum': 15, 'specimens': 2}),
                Command.create({'name': 'Before lifting', 'age_days': 3, 'needed_for': 'lift', 'minimum': 25, 'specimens': 3}),
                Command.create({'name': '28 days', 'age_days': 28, 'needed_for': 'record', 'minimum': 40, 'specimens': 3})]),
            dict(common, name='Kerbs C35', reference='Mix C35-K, method statement MS-08 (example)', strip_hours=12, cure_days=3, line_ids=[
                Command.create({'name': 'Before delivery', 'age_days': 3, 'needed_for': 'deliver', 'minimum': 28, 'specimens': 3})])])
        self.keep('curing_plans', self.wall_curing | self.kerb_curing)

    def recipes(self):
        cast, finish, saw, weld = self.centres
        step = lambda name, centre, minutes, **values: Command.create(dict(
            name=name, workcenter_id=centre.id, time_mode='manual', time_cycle_manual=minutes, cost_mode='actual', **values))
        part = lambda product, quantity: Command.create({'product_id': product.id, 'product_qty': quantity})

        def recipe(product, code, parts, steps):
            return self.env['mrp.bom'].create({
                'product_id': product.id, 'product_tmpl_id': product.product_tmpl_id.id, 'code': code, 'product_qty': 1, 'type': 'normal',
                'company_id': self.company.id, 'bom_line_ids': parts, 'operation_ids': steps})
        mould = 'Clean and oil the mould. Set the mesh on its spacers, fix the inserts, then cast and vibrate. Take the test specimens.'
        welding = 'Clamp the frame in the jig. Weld as shown on the drawing, grind the corners and measure both diagonals.'
        self.panel_bom = recipe(self.panel, 'PANEL-R1', [part(self.mix, 2), part(self.mesh, 1), part(self.insert, 2)], [
            step('Cast the panel', cast, 45, sequence=1, needs_tool=True, curing_plan_id=self.wall_curing.id, jakh_instructions=mould),
            step('Finish and mark', finish, 20, sequence=2)])
        self.kerb_bom = recipe(self.kerb, 'KERB-R1', [part(self.mix, 0.25)], [
            step('Cast the kerbs', cast, 3, sequence=1, needs_tool=True, curing_plan_id=self.kerb_curing.id, jakh_instructions=mould)])
        self.cover_bom = recipe(self.cover, 'COVER-R1', [part(self.mix, 1), part(self.mesh, 0.25)], [step('Cast the covers', cast, 12, sequence=1)])
        self.gate_bom = recipe(self.gate, 'GATE-R1', [part(self.tube, 2), part(self.hinge, 2)], [
            step('Cut to length', saw, 15, sequence=1), step('Weld the frame', weld, 60, sequence=2, needs_tool=True, jakh_instructions=welding)])
        self.coping_bom = recipe(self.coping, 'COPING-R1', [part(self.mix, 0.5), part(self.dowel, 2)], [step('Cast the copings', finish, 10, sequence=1)])
        # The hinge posts are welded first, as a part of the same batch.
        post_bom = recipe(self.post, 'POST-R1', [part(self.tube, 0.5), part(self.hinge, 2)], [step('Weld the hinges', weld, 25, sequence=1)])
        self.frame_bom = recipe(self.frame, 'FRAME-R1', [part(self.tube, 2.5), Command.create({
            'product_id': self.post.id, 'product_qty': 1, 'fabrication_bom_id': post_bom.id})], [
            step('Cut to length', saw, 20, sequence=1), step('Weld the frame', weld, 75, sequence=2, needs_tool=True, jakh_instructions=welding)])
        self.keep('alternate', self.by('production_manager')['jakh.fabrication.alternate'].create({
            'bom_id': self.frame_bom.id, 'bom_line_id': self.frame_bom.bom_line_ids.filtered(lambda line: line.product_id == self.tube).id,
            'product_id': self.tube_4.id, 'ratio': 1, 'note': 'Heavier section, accepted by the engineer. ' + EXAMPLE}))

    def points(self):
        """Who checks what, and with which measuring tool."""
        quality = self.by('quality_hse')
        inspector = self.people['quality_hse'].id
        self.calliper, self.tape, hammer, old = quality['jakh.quality.gauge'].create([
            {'name': name, 'serial': serial, 'kept_by': inspector, 'calibrated_on': self.real_today - timedelta(days=since), 'certificate': certificate,
             'valid_until': self.real_today + timedelta(days=until), 'laboratory': 'Example calibration laboratory'}
            for name, serial, since, until, certificate in (
                ('Digital calliper 300 mm', 'CAL-0147', 90, 275, 'EX-2107'), ('Steel tape 10 m, class I', 'TAP-0032', 60, 305, 'EX-2188'),
                ('Rebound hammer', 'RH-0009', 345, 20, 'EX-1650'), ('Welding gauge', 'WG-0011', 380, -15, 'EX-1504'))])
        self.keep('gauges', self.calliper | self.tape | hammer | old)
        Point = quality['jakh.quality.point']
        shared = {'responsible_id': inspector}
        line = lambda name, kind='yes_no', **values: Command.create(dict(name=name, kind=kind, **values))
        everything = Point.search([('stage', '=', 'receipt'), ('product_ids', '=', False), ('category_ids', '=', False), ('partner_ids', '=', False)], limit=1)
        everything = everything or Point.create(dict(shared, name='All goods received', stage='receipt', sequence=90, line_ids=[
            line('The goods match the order and the delivery note'), line('No visible damage')]))
        steel = Point.create(dict(shared, name='Steel sections received', stage='receipt', product_ids=[Command.set(self.tube.ids)],
                                  instructions='Compare the heat number with the mill certificate and measure one bar of each bundle.', line_ids=[
            line('Mill certificate received and heat number matches'),
            line('Wall thickness', 'between', minimum=2.8, maximum=3.2, unit='mm', gauge_required=True, clause='Example limit, drawing GT-01')]))
        casting = Point.create(dict(shared, name='Before the concrete is poured', stage='operation', workcenter_ids=[Command.set(self.centres[0].ids)],
                                    instructions='Check before the first unit is cast.', photo_required=False, line_ids=[
            line('Concrete cover to the mesh', 'minimum', minimum=25, unit='mm', gauge_required=True, clause='Example limit, drawing WP-101'),
            line('Lifting inserts fixed as shown on the drawing')]))
        welding = Point.create(dict(shared, name='Welded frame', stage='operation', workcenter_ids=[Command.set(self.centres[3].ids)], operator_checks=True,
                                    photo_required=False, line_ids=[
            line('Difference between the diagonals', 'maximum', maximum=3, unit='mm', clause='Example limit, drawing GT-01'),
            line('Welds complete and ground flush')]))
        finished = Point.create(dict(shared, name='Finished precast units', stage='finished', product_ids=[Command.set((self.kerb | self.cover | self.gate).ids)],
                                     line_ids=[line('Edges and faces without cracks'), line('Marked with the lot number')]))
        self.keep('points', everything | steel | casting | welding | finished)
        self.finished_point = finished

    # ------------------------------------------------------------ goods from the supplier

    def buy(self, product, quantity, price, lot, wbs=None, bill=False):
        order = self.by('purchase_manager')['purchase.order'].create({
            'partner_id': (self.fixings if product in self.hinge | self.dowel | self.insert else self.supplier).id, 'order_line': [Command.create({
                'product_id': product.id, 'product_qty': quantity, 'price_unit': price, 'tax_ids': [Command.clear()],
                **({'jakh_wbs_id': wbs.id} if wbs else {})})]})
        order.button_confirm()
        order = order.with_env(self.env)
        if order.state != 'purchase':
            fail('the order %s was not confirmed.' % order.name)
        picking = self.act('storekeeper', order.picking_ids)
        self.arrive(picking.move_ids, quantity, lot)
        if bill:
            order.action_create_invoice()
            move = self.act('cfo', order.invoice_ids)
            move.write({'invoice_date': fields.Date.today(), 'invoice_date_due': fields.Date.today() + timedelta(days=45)})
            move.action_post()
        return order

    def lot(self, product, name):
        Lot = self.env['stock.lot']
        return Lot.search([('product_id', '=', product.id), ('name', '=', name)], limit=1) or Lot.create({'product_id': product.id, 'name': name})

    def arrive(self, moves, quantity, lot):
        moves.write({'quantity': quantity, 'picked': True})
        if lot and moves.product_id.tracking:
            moves.move_line_ids.write({'lot_id': self.lot(moves.product_id, lot).id})
        moves.picking_id.with_context(skip_backorder=True, picking_ids_not_to_create_backorder=[])._action_done()

    def checks(self, domain):
        return self.by('quality_hse')['jakh.quality.check'].search(domain + [('state', '=', 'waiting')], order='id')

    def order_check(self, order):
        return self.checks([('picking_id', 'in', order.picking_ids.ids)])

    def answer(self, check, values=None, reject=0, cause='damaged', note='', person='quality_hse', gauge=None, correction=''):
        """Fill in every question, then finish the check."""
        check = self.act(person, check)
        for line in check.line_ids:
            facts = {}
            if line.kind == 'yes_no':
                facts['answer'] = 'yes'
            else:
                usual = {'minimum': line.minimum + 3, 'maximum': line.maximum / 2}.get(line.kind, (line.minimum + line.maximum) / 2)
                facts.update(value=(values or {}).get(line.name, usual), measured=True)
            if line.gauge_required:
                facts['gauge_id'] = (gauge or self.calliper).id
            line.write(facts)
        facts = {}
        if correction:
            facts['correction'] = correction
        if reject or note:
            facts.update(cause=cause, note=note)
        if reject:
            facts.update(rejected_quantity=reject, evidence_ids=self.file(person, 'Rejected goods.png', note))
        if facts:
            check.write(facts)
        check.action_complete()
        return check

    def decide(self, row, decision, reason, approver, proposer='quality_hse'):
        row = self.act(proposer, row)
        row.write({'decision': decision, 'decision_reason': reason})
        row.action_propose()
        self.act(approver, row).action_approve()
        return row

    def send_back(self, row, note):
        row = self.act('storekeeper', row)
        row.delivery_reference = note
        row.action_send_back()

    def receiving(self):
        """Goods for the workshop, and every way in which a rejection can end."""
        with self.on(40):
            for product, quantity, price, lot in ((self.mix, 260, 120, None), (self.mesh, 60, 95, 'MESH-2411'), (self.insert, 90, 28, 'INS-0881'), (self.hinge, 60, 42, None),
                                                   (self.mortar, 10, 65, 'MOR-0415')):
                self.answer(self.order_check(self.buy(product, quantity, price, lot, bill=True)))
            self.answer(self.order_check(self.buy(self.tube, 60, 165, 'HEAT-7731', bill=True)), {'Wall thickness': 3.02})
        rejected = {}
        with self.on(34):
            order = self.buy(self.tube, 30, 165, 'HEAT-7802', bill=True)
            rejected['credit'] = self.answer(self.order_check(order), {'Wall thickness': 3.0}, 6, 'damaged', 'Six bars bent in transport').rejection_ids
        with self.on(33):
            self.decide(rejected['credit'], 'credit', 'The supplier agreed to a credit note.', 'purchase_manager')
            self.send_back(rejected['credit'], 'DN-RET-041')
        with self.on(31):
            self.act('accountant', rejected['credit']).action_prepare_credit()
            note = self.act('accountant', rejected['credit'].sudo().credit_ids)
            note.invoice_date = fields.Date.today()
            note.action_post()
        with self.on(27):
            order = self.buy(self.insert, 40, 28, 'INS-0902', bill=True)
            rejected['replace'] = self.answer(self.order_check(order), None, 10, 'wrong', 'Ten inserts are the 1.3 t type').rejection_ids
            self.decide(rejected['replace'], 'replace', 'The right inserts are in the supplier\'s stock.', 'purchase_manager')
            self.send_back(rejected['replace'], 'DN-RET-044')
        with self.on(23):
            picking = self.act('storekeeper', rejected['replace'].sudo().replacement_picking_id)
            self.arrive(picking.move_ids, 10, 'INS-0911')
            self.answer(self.checks([('picking_id', '=', picking.id)]))
        with self.on(20):
            order = self.buy(self.mesh, 20, 95, 'MESH-2437')
            rejected['concession'] = self.answer(self.order_check(order), None, 4, 'measure', 'Four sheets are 20 mm short on one side').rejection_ids
            self.decide(rejected['concession'], 'concession', 'The laps are long enough for the wall panels.', 'technical_engineer')
        with self.on(16):
            order = self.buy(self.tube, 24, 165, 'HEAT-7846', bill=True)
            rejected['scrap'] = self.answer(self.order_check(order), {'Wall thickness': 2.95}, 2, 'damaged', 'Two bars crushed by the forklift in our yard').rejection_ids
            self.decide(rejected['scrap'], 'scrap', 'Our own damage. It cannot be repaired.', 'cfo')
        # The third rejection of the same bars from this supplier: a pattern, so a corrective action.
        with self.on(5):
            order = self.buy(self.tube, 20, 165, 'HEAT-7893', bill=True)
            rejected['return'] = self.answer(self.order_check(order), {'Wall thickness': 2.9}, 5, 'damaged', 'Five bars bent, same loading as last time').rejection_ids
            self.decide(rejected['return'], 'credit', 'Same damage again. The supplier takes them back.', 'purchase_manager')
        with self.on(2):
            rejected['open'] = self.answer(self.order_check(self.buy(self.hinge, 30, 42, None)), None, 8, 'specification', 'Coating peels off on eight hinges').rejection_ids
        with self.on(1):
            row = self.answer(self.order_check(self.buy(self.mesh, 15, 95, 'MESH-2460')), None, 3, 'measure', 'Three sheets have the wrong spacing').rejection_ids
            row = self.act('quality_hse', row)
            row.write({'decision': 'credit', 'decision_reason': 'Not usable for the panels.'})
            row.action_propose()
            rejected['proposed'] = row
        with self.on(0, 5):
            self.keep('waiting_receipt', self.order_check(self.buy(self.insert, 50, 28, 'INS-0954')))
            self.keep('waiting_steel', self.order_check(self.buy(self.tube, 12, 165, 'HEAT-7920')))
        for key, row in rejected.items():
            self.keep('rejection_' + key, row)
        self.rejected = rejected

    # ------------------------------------------------------------ the project

    def project_work(self):
        director = self.by('director')
        with self.on(45):
            project = director['project.project'].create({
                'name': PROJECT, 'company_id': self.company.id, 'user_id': self.people['project_manager'].id, 'privacy_visibility': 'employees',
                'date_start': fields.Date.today(), 'date': self.real_today + timedelta(days=90)})
            if not project.account_id:
                project.sudo().account_id = self.env['account.analytic.account'].sudo().create({
                    'name': PROJECT, 'company_id': self.company.id, 'plan_id': self.env['account.analytic.plan'].sudo().search([], limit=1).id})
            wbs = director['jakh.wbs'].create([{'name': name, 'code': code, 'project_id': project.id, 'budget_amount': budget}
                                               for name, code, budget in (('Precast boundary walls', 'WALL', 46000), ('Steel gates and frames', 'GATE', 18000))])
            wbs.action_release()
            places = director['jakh.project.location'].create([{'name': name, 'code': code, 'project_id': project.id}
                                                               for name, code in (('North boundary', 'NORTH'), ('South boundary', 'SOUTH'))])
            sales = self.env['account.journal'].search([('company_id', '=', self.company.id), ('type', '=', 'sale')], limit=1)
            contract = director['jakh.project.contract'].create({
                'name': PROJECT, 'project_id': project.id, 'partner_id': self.buyer.id, 'journal_id': sales.id, 'income_account_id': sales.default_account_id.id,
                'line_ids': [Command.create({'code': code, 'name': name, 'wbs_id': row.id, 'quantity': quantity, 'unit_price': price, 'uom_id': self.unit.id})
                             for code, name, row, quantity, price in (
                                 ('W-01', 'Precast boundary wall panels', wbs[0], 24, 2100), ('W-02', 'Precast kerbs along the wall', wbs[0], 60, 85),
                                 ('G-01', 'Steel gate frames', wbs[1], 8, 2900), ('W-03', 'Precast wall copings', wbs[0], 18, 190))]})
            contract.action_activate()
        self.project, self.contract, self.wbs, self.places = project, contract, wbs, places
        self.keep('project', project)

    def request(self, line, quantities, budget):
        director = self.by('director')
        plan = director['jakh.boq.location.budget'].create({
            'name': line.name + ', north and south boundary', 'contract_line_id': line.id, 'reason': 'Units for each boundary', 'line_ids': [
                Command.create({'location_id': place.id, 'quantity': quantity, 'budget_amount': quantity * budget})
                for place, quantity in zip(self.places, quantities) if quantity]})
        plan.action_submit()
        plan.action_approve()
        return director['jakh.fabrication.demand'].browse(plan.action_fabrication_demand()['res_id'])

    def drawing(self, code, name, wbs, document=None, number='R1'):
        writer = self.by('technical_engineer')
        document = document or writer['jakh.document'].create({
            'name': name, 'code': code, 'project_id': self.project.id, 'wbs_id': wbs.id, 'kind': 'drawing'})
        revision = writer['jakh.document.revision'].create({
            'name': number, 'document_id': document.id, 'summary': 'Issued for the workshop', 'due_date': fields.Date.today(),
            'reviewer_id': self.people['director'].id, 'issued_for_construction': True})
        writer['ir.attachment'].create({'name': code + '.png', 'raw': picture(code + ' ' + name), 'res_model': revision._name, 'res_id': revision.id})
        revision.action_submit()
        self.act('director', revision).action_approve()
        return revision

    def batch_draft(self, demand, recipe, revision, shares, criteria=(), **values):
        maker = self.by('production_manager')
        batch = maker['jakh.fabrication.release'].create(dict({
            'demand_id': demand.id, 'consumption_id': self.site.id, 'bom_id': recipe.id, 'revision_id': revision.id}, **values))
        # Several batches make one request. Each one says how many units it makes for which boundary.
        batch.action_plan_part()
        for share in batch.share_ids:
            share.quantity = shares[self.places.ids.index(share.location_id.id)]
        maker['jakh.fabrication.criterion'].create([dict(row, release_id=batch.id) for row in criteria])
        return batch

    def batch(self, *args, **values):
        batch = self.batch_draft(*args, **values)
        batch.action_submit()
        return batch

    def approve(self, batch):
        return self.env['mrp.production'].browse(self.act('director', batch).action_approve()['res_id'])

    def components(self, batch, order, reference):
        order.action_assign()
        checker = self.act('quality_hse', batch)
        checker.check_reference = reference
        checker.action_check()

    def operate(self, order, tool=None, stop_before=None, wrong=None):
        """The operator does each step. The operation's own quality check is answered on the way."""
        for work in self.act('production_operator', order.workorder_ids.filtered(lambda row: row.state not in ('done', 'cancel')).sorted('id')):
            if stop_before and work.workcenter_id == stop_before:
                return
            if work.needs_tool:
                work.tool_id = tool
            work.button_start()
            for check in work.sudo().quality_check_ids.filtered(lambda row: row.state == 'waiting'):
                person = 'production_operator' if check.point_id.operator_checks else 'quality_hse'
                if wrong:
                    self.answer(check, wrong[0], person=person, cause='measure', note=wrong[1], gauge=self.tape)
                    check, wrong = work.sudo().quality_check_ids.filtered(lambda row: row.state == 'waiting'), None
                    self.answer(check, person=person, gauge=self.tape, correction='Corrected and measured again')
                else:
                    self.answer(check, person=person, gauge=self.tape)
            work.button_finish()

    def finish(self, order, lots, tool=None, **values):
        """Complete the order in one or more lots."""
        order.action_assign()
        self.operate(order, tool, **values)
        maker = self.act('production_manager', order)
        done = self.env['mrp.production']
        for index, (name, quantity) in enumerate(lots, 1):
            maker.write({'lot_producing_ids': [Command.set(self.lot(maker.product_id, name).ids)], 'qty_producing': quantity})
            maker._set_qty_producing()
            action = maker.button_mark_done()
            if index < len(lots):
                self.by('production_manager')[action['res_model']].with_context(**action['context']).create({}).action_backorder()
            if maker.state != 'done':
                fail('the order %s was not completed.' % maker.name)
            done |= maker
            if index < len(lots):
                maker = maker.production_group_id.production_ids.filtered(lambda row: row.state not in ('done', 'cancel'))
        return done

    def strengths(self, rows, values):
        """The laboratory's results, in the order of their dates."""
        for row in rows:
            for test, strength in zip(row.test_ids.filtered(lambda item: item.state == 'waiting').sorted('due_at'), values):
                test = self.act('quality_hse', test)
                test.write({'strength': strength, 'reference': 'LAB-EX-%04d' % test.id})
                test.action_record()

    def panels(self):
        """One design for one project, from the request to the site, with two panels that fail."""
        wall = self.contract.line_ids.sorted('id')[0]
        criteria = [{'name': 'Thickness', 'unit': 'mm', 'limit': 'range', 'lower': 147, 'upper': 153, 'source': 'WP-101, example limit'}]
        facts = {'trade': 'precast', 'specification': 'C40', 'depth_mm': 150, 'width_mm': 3000, 'height_mm': 2000}
        with self.on(30):
            drawing = self.drawing('WP-101', 'Boundary wall panel', self.wbs[0])
            request = self.request(wall, (14, 10), 900)
            batch = self.batch(request, self.panel_bom, drawing, (6, 4), criteria, mark='WP-A', **facts)
            order = self.approve(batch)
            self.components(batch, order, 'IN-WP-A')
            orders = self.finish(order, (('WP-A-01', 8), ('WP-A-02', 2)), self.wall_mould, wrong=({'Concrete cover to the mesh': 18}, 'Only 18 mm of cover at the lower edge'))
        curing = self.env['jakh.curing'].search([('production_id', 'in', orders.ids)])
        with self.on(28, after=curing.strip_from):
            self.strengths(curing, (17.5,))
            self.act('production_manager', curing).action_strip()
        with self.on(26):
            self.strengths(curing, (29.0,))
        quality = self.by('quality_hse')
        good, bad = self.lot(self.panel, 'WP-A-01'), self.lot(self.panel, 'WP-A-02')
        with self.on(22):
            self.act('quality_hse', batch).write({'process_ref': 'QA-WP-A', 'mix_batch': 'MX-1107'})
            for lot, value in ((good, 150.5), (bad, 146)):
                quality['jakh.fabrication.measurement'].create({
                    'release_id': batch.id, 'lot_id': lot.id, 'criterion_id': batch.criteria.id, 'value': value, 'reference': 'QC-M-' + lot.name})
            inspect = quality['jakh.fabrication.inspection'].create
            inspect({'release_id': batch.id, 'lot_id': good.id, 'result': 'pass', 'reference': 'QC-WP-A-01'})
            failed = inspect({'release_id': batch.id, 'lot_id': bad.id, 'result': 'reject', 'reference': 'QC-WP-A-02'})
        with self.on(19):
            loss = quality['jakh.fabrication.scrap'].create({
                'release_id': batch.id, 'kind': 'reject', 'inspection_id': failed.id, 'route': 'dismantle', 'cause': 'workmanship',
                'note': 'Too thin at one edge. The inserts and the mesh can be used again.'})
            money = self.act('accountant', loss)
            money.charge = 'project'
            money.action_post()
            recovery = self.act('storekeeper', loss.recovery_ids)
            recovery.line_ids.filtered(lambda line: line.product_id == self.insert).quantity = 3
            recovery.action_done()
        self.keep('panel_batch', batch)
        self.keep('panel_scrap', loss)
        with self.on(18):
            instead = quality['jakh.fabrication.replacement'].create({
                'inspection_id': failed.id, 'cause': 'workmanship', 'reason': 'Two panels were too thin and were taken apart.'})
            self.act('director', instead).action_approve()
        self.keep('replacement', instead)
        self.repaired_panels(request, drawing, criteria, facts)
        with self.on(3):
            self.strengths(curing, (43.5,))
            self.act('quality_hse', curing).action_close()
        # A panel that is a little off, and the engineer who has to say whether it may stay.
        with self.on(12):
            third = self.batch(request, self.panel_bom, drawing, (4, 0), criteria, mark='WP-C', **facts)
            order = self.approve(third)
            self.components(third, order, 'IN-WP-C')
            done = self.finish(order, (('WP-C-01', 4),), self.wall_mould)
        curing = self.env['jakh.curing'].search([('production_id', 'in', done.ids)])
        with self.on(10, after=curing.strip_from):
            self.strengths(curing, (16.2,))
            self.act('production_manager', curing).action_strip()
        with self.on(8):
            self.strengths(curing, (21.0,))  # Too weak for lifting, so it is tested again.
            test = self.act('quality_hse', curing.test_ids.filtered(lambda item: item.state == 'fail'))
            test.action_repeat()
        lot = self.lot(self.panel, 'WP-C-01')
        self.keep('concession', self.by('production_manager')['jakh.fabrication.concession'].create({
            'release_id': third.id, 'lot_id': lot.id, 'deviation': 'Four panels are 146 mm thick; the drawing allows 147 mm.',
            'reason': 'The panels stand between two columns and carry no load.'}))
        self.keep('panel_batch_waiting', third)
        # The next batch: cast yesterday, its first strength test is due today, and the mould is still occupied.
        with self.on(6):
            second = self.batch(request, self.panel_bom, drawing, (4, 2), criteria, mark='WP-B', **facts)
            order = self.approve(second)
            self.components(second, order, 'IN-WP-B')
        with self.on(1, 5):
            self.operate(order, self.wall_mould, stop_before=self.centres[1])
        self.keep('panel_batch_running', second)
        row = self.env['jakh.curing'].search([('production_id', '=', order.id)])
        for hours, temperature in ((2, 24), (9, 41), (16, 8)):
            at = row.cast_at + timedelta(hours=hours)
            if at <= fields.Datetime.now():
                self.by('production_operator')['jakh.curing.reading'].create({'curing_id': row.id, 'at': at, 'temperature': temperature,
                                                                              'note': 'The cover was blown off in the night.' if temperature == 8 else False})

    def repaired_panels(self, request, drawing, criteria, facts):
        """One panel gets its own number, so that it can be repaired while the others are painted by a subcontractor."""
        quality = self.by('quality_hse')
        with self.on(17):
            batch = self.batch(request, self.panel_bom, drawing, (0, 4), criteria, mark='WP-D', **facts)
            order = self.approve(batch)
            self.components(batch, order, 'IN-WP-D')
            done = self.finish(order, (('WP-D-01', 4),), self.wall_mould)
        curing = self.env['jakh.curing'].search([('production_id', 'in', done.ids)])
        with self.on(15, after=curing.strip_from):
            self.strengths(curing, (18.1,))
            self.act('production_manager', curing).action_strip()
        with self.on(13):
            self.strengths(curing, (27.4,))
            whole = self.lot(self.panel, 'WP-D-01')
            split = quality['jakh.fabrication.relabel'].create({
                'release_id': batch.id, 'kind': 'split', 'lot_id': whole.id, 'reason': 'One panel has honeycombing at an insert.', 'reference': 'TAG-WP-D',
                'line_ids': [Command.create({'name': 'WP-D-02', 'quantity': 1})]})
            split.action_post()
            chipped = split.line_ids.lot_id
        with self.on(10):
            self.act('quality_hse', batch).write({'process_ref': 'QA-WP-D', 'mix_batch': 'MX-1131'})
            quality['jakh.fabrication.measurement'].create({
                'release_id': batch.id, 'lot_id': chipped.id, 'criterion_id': batch.criteria.id, 'value': 150, 'reference': 'QC-M-WP-D-02'})
            decision = quality['jakh.fabrication.inspection'].create({
                'release_id': batch.id, 'lot_id': chipped.id, 'result': 'rework', 'reference': 'QC-WP-D-02'})
            repair = self.by('production_manager')['jakh.fabrication.rework'].create({
                'inspection_id': decision.id, 'defect': 'Honeycombing at a lifting insert', 'cause': 'workmanship', 'method': 'MS-REP-04 (example)',
                'due_date': fields.Date.today() + timedelta(days=5), 'severity': 'medium',
                'material_ids': [Command.create({'product_id': self.mortar.id, 'quantity': 1})],
                'step_ids': [Command.create({'name': 'Cut back and fill', 'minutes': 60, 'workcenter_id': self.centres[1].id})]})
            order = self.env['mrp.production'].browse(self.act('director', repair).action_approve()['res_id'])
            order.action_assign()
            checker = self.act('quality_hse', repair)
            checker.check_reference = 'IN-REP-01'
            checker.action_check()
            maker = self.act('production_manager', order)
            maker.qty_producing = 1
            maker._set_qty_producing()
            for work in self.act('production_operator', order.workorder_ids):
                work.duration = 70
                work.button_finish()
            maker.button_mark_done()
        with self.on(9):
            away = self.by('storekeeper')['jakh.fabrication.custody'].create({
                'release_id': batch.id, 'partner_id': self.coater.id, 'work': 'Protective coating', 'kind': 'units', 'product_id': self.panel.id,
                'lot_id': whole.id, 'quantity': 3, 'reference': 'DN-COAT-07', 'due_on': fields.Date.today() + timedelta(days=5)})
            away.action_send()
        with self.on(4):
            away.write({'back_quantity': 2, 'back_reference': 'CW-118'})
            away.action_receive()
        self.keep('new_numbers', split)
        self.keep('rework', repair)
        self.keep('subcontract_work', away)
        # The supplier of the mortar recalls one lot. Everything made with it is found and held.
        with self.on(2):
            notice = quality['jakh.fabrication.notice'].create({
                'supplier_id': self.supplier.id, 'reference': 'SR-0415', 'reason': 'The supplier reports a low bond strength for this lot.',
                'lot_ids': [Command.set(self.lot(self.mortar, 'MOR-0415').ids)]})
            notice.action_raise()
        self.keep('recall', notice)

    def copings(self):
        """A small item from the first unit to the site, units given to another batch, and production taken back."""
        line = self.contract.line_ids.sorted('id')[3]
        facts = {'trade': 'precast', 'specification': 'C35', 'depth_mm': 80, 'width_mm': 1000, 'height_mm': 300}
        quality = self.by('quality_hse')
        with self.on(29):
            bought = self.buy(self.dowel, 40, 18, 'DOW-311')
            self.answer(self.order_check(bought))

        def make(mark, shares, day):
            with self.on(day):
                batch = self.batch(request, self.coping_bom, drawing, shares, mark=mark, **facts)
                order = self.approve(batch)
                self.components(batch, order, 'IN-' + mark)
            return batch, order

        def build(batch, order, day):
            with self.on(day, 7):
                self.finish(order, ((batch.mark + '-01', order.product_qty),))
            return self.lot(self.coping, batch.mark + '-01')

        def release(batch, lot, day):
            with self.on(day):
                now = fields.Datetime.now()
                self.act('quality_hse', batch).write({
                    'process_ref': 'QA-' + batch.mark, 'mix_batch': 'MX-1120', 'mould': 'Timber mould T-4', 'strength_ref': 'LAB-EX-' + batch.mark,
                    'lift_ref': 'LFT-EX-' + batch.mark, 'cast_at': now - timedelta(days=4), 'cure_at': now - timedelta(hours=1)})
                quality['jakh.fabrication.inspection'].create({'release_id': batch.id, 'lot_id': lot.id, 'result': 'pass', 'reference': 'QC-' + batch.mark})
                self.act('quality_hse', batch).evidence = 'All copings measured and marked.'
                self.act('quality_hse', batch).action_release()
        with self.on(28):
            drawing = self.drawing('CP-101', 'Wall coping', self.wbs[0])
            request = self.request(line, (12, 6), 90)
        first, order = make('CP-A', (8, 0), 28)
        lot = build(first, order, 28)
        release(first, lot, 22)
        with self.on(20):
            self.act('director', first).action_site()
            for issue in first.issues:
                issue = self.act('director', issue)
                issue.action_submit()
                issue.action_approve()
                picking = self.by('storekeeper')['stock.picking'].browse(self.act('storekeeper', issue).action_prepare_issue()['res_id'])
                picking.move_ids.picked = True
                picking.button_validate()
        with self.on(15):
            for issue in first.issues:
                self.by('site_project_manager')['jakh.fabrication.installation'].create({
                    'release_id': first.id, 'issue_id': issue.id, 'reference': 'WIR-CP-A'})
            receiver = self.act('project_manager', first)
            receiver.acceptance = 'Site acceptance CP-A'
            receiver.action_accept()
        second, order = make('CP-B', (4, 2), 14)
        release(second, build(second, order, 14), 8)
        third = self.batch_draft(request, self.coping_bom, drawing, (0, 4), mark='CP-C', **facts)
        with self.on(7):
            shared = self.by('production_manager')['jakh.fabrication.transfer'].create({
                'release_id': third.id, 'kind': 'units', 'lot_id': self.lot(self.coping, 'CP-B-01').id, 'quantity': 2,
                'reason': 'The south boundary is ahead of the plan.'})
            self.act('director', shared).action_approve()
        with self.on(6):
            third.action_submit()
            order = self.approve(third)
            self.components(third, order, 'IN-CP-C')
        lot = build(third, order, 6)
        with self.on(5):
            back = self.by('production_manager')['jakh.fabrication.reversal'].create({
                'release_id': third.id, 'production_id': order.id, 'reason': 'dismantled', 'cause': 'workmanship', 'note': 'The dowels are on the wrong side.'})
            money = self.act('cfo', back)
            money.write({'charge': 'company', 'decision_note': 'Our own mistake.'})
            money.action_post()
        self.keep('coping_batches', first | second | third)
        self.keep('shared_units', shared)
        self.keep('reversal', back)
        # The bill for the dowels is higher than the order. Finance prepares the correction of the cost that was posted.
        with self.on(3):
            bought.action_create_invoice()
            bill = self.act('cfo', bought.invoice_ids)
            bill.write({'invoice_date': fields.Date.today(), 'invoice_date_due': fields.Date.today() + timedelta(days=45)})
            bill.invoice_line_ids.price_unit = 21
            bill.action_post()
            correction = self.by('accountant')['jakh.fabrication.adjustment'].create({
                'release_id': first.id, 'reason': 'The dowels were billed above the order price.'})
        self.keep('cost_correction', correction)

    def stops(self):
        """Two stoppages that are over, so that nothing blocks the walkthrough."""
        screen = self.by('production_operator')['jakh.workshop.screen']
        broken = self.env.ref('mrp.block_reason1')
        for centre, day, note, hours in ((self.centres[3], 11, 'The wire feeder of the welding machine jammed', 3), (self.centres[0], 4, 'The vibrator was being repaired', 2)):
            with self.on(day):
                screen.report_stop(centre.id, broken.id, note, hours)
            with self.on(day, 6 + hours):
                stop = self.by('production_manager')['jakh.fabrication.stoppage'].search([('workcenter_id', '=', centre.id), ('ended_on', '=', False)])
                stop.action_end()
                self.keep('stoppage_' + centre.code, stop)

    def kept_stock(self):
        """Material that was bought for one project, and another project that asks for some of it."""
        self.company.jakh_keep_project_stock = True
        with self.on(6):
            order = self.buy(self.mesh, 30, 95, 'MESH-2455', wbs=self.wbs[0])
            self.answer(self.order_check(order))
        other = self.env['jakh.wbs'].search([('company_id', '=', self.company.id), ('project_id', '!=', self.project.id), ('state', '=', 'released')], limit=1).project_id
        ask = self.by('storekeeper')['jakh.project.stock.release'].create({
            'from_project_id': self.project.id, 'to_project_id': other.id, 'product_id': self.mesh.id, 'lot_id': self.lot(self.mesh, 'MESH-2455').id,
            'location_id': self.store.id, 'quantity': 8, 'reason': 'The slab is poured on Thursday and the next delivery comes a week later.'})
        ask.action_submit()
        self.keep('stock_release', ask)

    def frames(self):
        """Steel frames for the project, with their cutting plan."""
        line = self.contract.line_ids.sorted('id')[2]
        pieces = [Command.create({'name': name, 'length_mm': length, 'quantity': quantity})
                  for name, length, quantity in (('Post', 2200, 2), ('Rail', 1200, 3), ('Brace', 1650, 1))]
        plan = lambda **values: self.by('production_manager')['jakh.fabrication.cutting'].create(dict(
            {'product_id': self.tube.id, 'kerf_mm': 3, 'keep_mm': 400, 'piece_ids': pieces, 'stock_ids': [Command.create({'length_mm': 6000})]}, **values))
        with self.on(7):
            drawing = self.drawing('GT-01', 'Steel gate frame', self.wbs[1])
            request = self.request(line, (4, 4), 1500)
            batch = self.batch(request, self.frame_bom, drawing, (3, 1), [
                {'name': 'Difference between the diagonals', 'unit': 'mm', 'limit': 'max', 'upper': 3, 'source': 'GT-01, example limit'}],
                trade='steel', mark='GF-A', specification='S275', width_mm=1200, height_mm=2100, depth_mm=50, mass_kg=48)
            self.approve(batch)
        # The engineer changes the drawing before anything is cut: a new revision of the same batch.
        with self.on(6):
            maker, boss = self.act('production_manager', batch), self.act('director', batch)
            maker.change_reason = 'The posts are 100 mm longer on the revised drawing.'
            maker.action_request_change()
            boss.action_accept_change()
            drawing = self.drawing('GT-01', 'Steel gate frame', self.wbs[1], drawing.document_id, 'R2')
            maker.write({'revision_id': drawing.id, 'height_mm': 2200})
            maker.action_submit()
            self.approve(batch)
            maker.action_parts()
            cutting = plan(title='Gate frames GF-A', units=4, release_id=batch.id)
            cutting.action_calculate()
            cutting.action_release()
        with self.on(5, 8):
            self.act('production_operator', cutting).action_cut()
        waiting = self.batch(request, self.frame_bom, drawing, (1, 3), [
            {'name': 'Difference between the diagonals', 'unit': 'mm', 'limit': 'max', 'upper': 3, 'source': 'GT-01, example limit'}],
            trade='steel', mark='GF-B', specification='S275', width_mm=1200, height_mm=2200, depth_mm=50, mass_kg=48)
        ready = plan(title='Stock gates for next week', units=6)
        ready.action_calculate()
        ready.action_release()
        boards = plan(title='Plywood shutter boards', product_id=self.plywood.id, kind='sheet', trim_mm=5, units=2, piece_ids=[
            Command.create({'name': 'Side', 'length_mm': 2000, 'width_mm': 300, 'quantity': 2}),
            Command.create({'name': 'End', 'length_mm': 580, 'width_mm': 300, 'quantity': 2, 'may_turn': True})],
            stock_ids=[Command.create({'length_mm': 2440, 'width_mm': 1220})])
        boards.action_calculate()
        self.keep('cutting', cutting | ready | boards)
        self.keep('frame_batches', batch | waiting)

    # ------------------------------------------------------------ make to order and make to stock

    def design(self, bom, method, reference, approve=True, **values):
        design = self.act('production_manager', bom)
        design.write(dict({'jakh_method': method, 'design_reference': reference}, **values))
        design.action_submit_design()
        if approve:
            self.act('technical_engineer', design).action_approve_design()

    def orders(self, product):
        return self.env['mrp.production'].search([('product_id', '=', product.id), ('state', 'not in', ('done', 'cancel'))], order='id')

    def standard_products(self):
        with self.on(25):
            self.design(self.kerb_bom, 'stock', 'KB-900 rev 2', jakh_minimum=20, jakh_maximum=60, jakh_warehouse_id=self.warehouse.id)
            rule = self.env['stock.warehouse.orderpoint'].search([('product_id', '=', self.kerb.id)])
            rule._procure_orderpoint_confirm(company_id=self.company)
            done = self.finish(self.orders(self.kerb), (('KB-0101', 60),), self.kerb_mould)
        curing = self.env['jakh.curing'].search([('production_id', 'in', done.ids)])
        with self.on(21, after=curing.cure_until):
            self.strengths(curing, (31.5,))
            self.act('production_manager', curing).action_strip()
            self.act('quality_hse', curing).action_close()
            rows = self.answer(self.checks([('production_id', 'in', done.ids)]), None, 6, 'damaged', 'Six kerbs with broken corners').rejection_ids
            split = self.act('quality_hse', rows)
            split.split_quantity = 4
            broken = self.env['jakh.quality.rejection'].browse(split.action_split()['res_id'])
        with self.on(18):
            self.decide(rows, 'rework', 'Small corners can be repaired.', 'technical_engineer')
            repair = self.act('production_manager', rows)
            repair.correction = 'Corners filled and rubbed down'
            repair.action_corrected()
            self.answer(rows.recheck_ids)
            self.decide(broken, 'recycle', 'Broken through. The crusher takes them.', 'cfo')
            recovery = self.act('storekeeper', broken.recovery_ids)
            recovery.write({'line_ids': [Command.create({'product_id': self.rubble.id, 'quantity': 180})]})
            recovery.action_done()
        self.keep('rejection_rework', rows)
        self.keep('rejection_recycle', broken)
        # A sale starts its own order, and the delivery waits for the finished check.
        with self.on(9):
            self.design(self.gate_bom, 'order', 'GT-20 rev 1')
            sale = self.sell(self.gate, 3)
            done = self.finish(self.orders(self.gate), (('GT-0301', 3),), self.jig, wrong=({'Difference between the diagonals': 5}, 'Diagonals 5 mm apart'))
        with self.on(8):
            self.answer(self.checks([('production_id', 'in', done.ids)]))
        self.keep('sale_ready', sale)
        with self.on(2):
            self.keep('sale_running', self.sell(self.gate, 5))
            order = self.orders(self.gate)
            order.action_assign()
            self.operate(order, self.jig, stop_before=self.centres[3])
        self.keep('order_running', order)
        # The first gate is in the jig and the operator paused. Its check waits on the workshop screen and in the workshop checks.
        with self.on(1, 5):
            work = self.act('production_operator', order.workorder_ids.filtered(lambda row: row.workcenter_id == self.centres[3]))
            work.tool_id = self.jig
            work.button_start()
        with self.on(1, 6):
            work.button_pending()
        self.keep('operation_running', work)
        # A site asks for kerbs, and what the store misses is made.
        with self.on(4):
            line = self.contract.line_ids.sorted('id')[1]
            demand = self.by('project_manager')['jakh.material.request'].create({
                'name': 'Kerbs for the north boundary', 'project_id': self.project.id, 'wbs_id': line.wbs_id.id, 'contract_line_id': line.id,
                'location_id': self.places[0].id, 'product_id': self.kerb.id, 'quantity': 60, 'source_location_id': self.store.id,
                'consumption_location_id': self.site.id, 'reason': 'Starts next week'})
            demand.action_submit()
            self.act('director', demand).action_approve()
            order = self.env['mrp.production'].browse(self.act('production_manager', demand).action_make()['res_id'])
        self.keep('site_demand', demand)
        self.keep('demand_order', order)
        with self.on(1):
            self.design(self.cover_bom, 'stock', 'MC-700 rev 1', approve=False, jakh_minimum=5, jakh_maximum=20, jakh_warehouse_id=self.warehouse.id)
        self.keep('designs', self.kerb_bom | self.gate_bom | self.cover_bom)

    def sell(self, product, quantity):
        sale = self.env['sale.order'].create({'partner_id': self.buyer.id, 'order_line': [
            Command.create({'product_id': product.id, 'product_uom_qty': quantity, 'price_unit': product.list_price, 'tax_ids': [Command.clear()]})]})
        sale.action_confirm()
        return sale

    # ------------------------------------------------------------ after the failures

    def follow_up(self):
        store = self.by('storekeeper')['jakh.fabrication.waste']
        permit = {'permit': 'EX-WASTE-118', 'permit_until': self.real_today + timedelta(days=200)}
        waste = store.browse()
        with self.on(14):
            waste |= store.create(dict(permit, stream='steel', route='recycle', mass_kg=52, carrier_id=self.carrier.id, destination='Example recycling yard',
                                       manifest='WTN-0231', rejection_ids=[Command.set(self.rejected['scrap'].ids)]))
            waste.action_dispatch()
        with self.on(13):
            self.by('storekeeper')['ir.attachment'].create({'name': 'WTN-0231.png', 'raw': picture('Signed transfer note WTN-0231'),
                                                            'res_model': waste._name, 'res_id': waste.id})
            self.act('quality_hse', waste).action_close()
        with self.on(4):
            second = store.create(dict(permit, stream='concrete', route='recycle', mass_kg=1840, carrier_id=self.carrier.id, project_id=self.project.id,
                                       destination='Example crushing plant', manifest='WTN-0244', scrap_ids=[Command.set(self.records['panel_scrap']['ids'])]))
            second.action_dispatch()
        third = store.create(dict(permit, stream='timber', route='landfill', mass_kg=310, carrier_id=self.carrier.id, manifest='WTN-0251', note='Old shutter boards'))
        self.keep('waste', waste | second | third)
        case = self.by('quality_hse')['jakh.assurance.case'].create({
            'name': 'Bent steel bars from the same supplier', 'kind': 'corrective', 'project_id': self.project.id, 'severity': 'medium',
            'responsible_id': self.people['quality_hse'].id, 'due_date': self.real_today + timedelta(days=10),
            'description': 'Three deliveries of the same bars had bent or crushed pieces. The supplier is asked to load them on timbers and to send photos.'})
        self.act('quality_hse', self.rejected['return']).case_id = case
        self.keep('corrective', case)

    def run(self):
        for step in (self.setup, self.tools, self.recipes, self.points, self.receiving, self.project_work, self.panels, self.copings, self.frames,
                     self.standard_products, self.stops, self.kept_stock, self.follow_up):
            step()
            self.env.flush_all()
            print('WORKSHOP', step.__name__, flush=True)
        return self.records


def shown(env):
    """How many records each screen of the walkthrough shows the platform owner."""
    env.flush_all()
    return {model: env[model].search_count([]) for model in SCREENS}


def run(env, *, commit=False):
    params, manifest = require_demo(env)
    prior = params.get_str(KEY)
    if prior:
        return dict(json.loads(prior), already_present=True)
    # The nightly reset moves open dates forward from the week they were written for. Bring that week up to today first,
    # so the examples, which are written for today, do not move a second time.
    if 'jakh.demo.calendar' in env:
        env['jakh.demo.calendar'].sudo()._keep_current()
    env.flush_all()
    before = financial_baseline(env)
    mail_before = set(env['mail.mail'].sudo().search([]).ids)
    with offline_only(), env.cr.savepoint(), patch.object(type(env['mail.thread']), '_notify_thread', return_value={}):
        records = Workshop(env, manifest).run()
        env.flush_all()
        after = financial_baseline(env)
        changed = [(table, ident) for table, rows in before.items() for ident, row in rows.items() if after[table].get(ident) != row]
        if changed:
            fail('earlier accounting or project-control rows changed (%s); the transaction is refused.' % changed[:3])
        if set(env['mail.mail'].sudo().search([]).ids) != mail_before:
            fail('mail was queued; the transaction is refused.')
        counts = shown(env)
        short = {model: count for model, count in counts.items() if count < SCREENS[model]}
        if short:
            fail('these screens have too few examples: %s' % short)
        result = {'stage': 'workshop', 'records': records, 'screens': counts,
                  'rows_added': {table: len(after[table]) - len(rows) for table, rows in before.items()},
                  'earlier_accounting_and_project_rows_unchanged': True, 'mail_queued': False}
        params.set_str(KEY, json.dumps(result, sort_keys=True, default=str))
    if commit:
        env.cr.commit()
    else:
        env.cr.rollback()
        env.invalidate_all()
    return result


def verify(env):
    """Read-only: every example is still there, each screen has enough of them, and a replay changes nothing."""
    params, _manifest = require_demo(env)
    if not params.get_str(KEY):
        fail('they have not been applied; verification never applies them.')
    applied = json.loads(params.get_str(KEY))
    for key, row in applied['records'].items():
        if len(env[row['model']].with_context(active_test=False).browse(row['ids']).exists()) != len(row['ids']):
            fail('the example "%s" is missing.' % key)
    counts = shown(env)
    short = {model: count for model, count in counts.items() if count < SCREENS[model]}
    if short:
        fail('these screens have too few examples: %s' % short)
    if run(env).get('already_present') is not True or shown(env) != counts:
        fail('a replay must change nothing.')
    return {'stage': 'workshop-verification', 'examples': len(applied['records']), 'screens': counts, 'read_only_transaction': True}
