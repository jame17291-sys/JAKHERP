"""One Manufacturing area, its planning board and its material plan."""
from datetime import timedelta

from lxml import etree

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged
from ..menus import STANDARD_MENUS, restore_menus
from .test_method import TestMethods as _Methods
from .test_quality import QualityCase


class PlanningCase(QualityCase):
    def setUp(self):
        super().setUp()
        self.planner = self.staff('planner')
        self.day = self.env['jakh.workshop.board']._today()

    def refuse(self, call, error=UserError):
        with self.assertRaises(error), self.cr.savepoint():
            call()


@tagged('post_install', '-at_install', 'jakh')
class TestBoard(PlanningCase):
    def setUp(self):
        super().setUp()
        self.cast, self.lift = self.order.workorder_ids.sorted('sequence')
        for centre in (self.cast | self.lift).workcenter_id:
            calendar = self.env['resource.calendar'].create({'name': 'Every day', 'attendance_ids': [Command.clear(), *(
                Command.create({'dayofweek': str(day), 'hour_from': 0, 'hour_to': 24}) for day in range(7))]})
            centre.resource_calendar_id = calendar

    def board(self, user=None, days=7):
        return self.env['jakh.workshop.board'].with_user(user or self.production).get_board(False, days)

    def days(self, count):
        return fields.Date.to_string(self.day + timedelta(days=count))

    def waiting(self, user=None):
        return [row['order_id'] for row in self.board(user)['waiting']]

    def test_an_order_gets_a_time_and_moves(self):
        board = self.env['jakh.workshop.board'].with_user(self.production)
        self.assertIn(self.order.id, self.waiting())
        self.refuse(lambda: board.plan_order(self.order.id, self.days(-1)))
        board.plan_order(self.order.id, self.days(1))
        self.assertNotIn(self.order.id, self.waiting())
        self.assertGreaterEqual(self.cast.date_start, board._stored(board._midnight(self.day + timedelta(days=1))))
        self.assertGreaterEqual(self.lift.date_start, self.cast.date_finished)
        self.refuse(lambda: board.plan_order(self.order.id, self.days(1)))
        jobs = {job['id']: job for job in self.board()['jobs']}
        self.assertEqual((jobs[self.cast.id]['name'], jobs[self.cast.id]['movable'], jobs[self.cast.id]['project']),
                         (self.cast.name, True, self.project.display_name))
        # The first operation goes two days later, and the second one follows it by itself.
        board.move_operation(self.cast.id, self.cast.workcenter_id.id, self.days(3))
        self.assertGreaterEqual(self.cast.date_start, board._stored(board._midnight(self.day + timedelta(days=3))))
        self.assertGreaterEqual(self.lift.date_start, self.cast.date_finished)
        # An operation cannot start before the work it waits for, and not at a work centre that cannot do it.
        self.refuse(lambda: board.move_operation(self.lift.id, self.lift.workcenter_id.id, self.days(1)))
        self.refuse(lambda: board.move_operation(self.cast.id, self.lift.workcenter_id.id, self.days(3)))
        self.cast.workcenter_id.alternative_workcenter_ids = self.lift.workcenter_id
        board.move_operation(self.cast.id, self.lift.workcenter_id.id, self.days(4))
        self.assertEqual(self.cast.workcenter_id, self.lift.workcenter_id)
        self.assertFalse((self.cast | self.lift).filtered('has_conflicts'))
        board.take_off(self.order.id)
        self.assertFalse((self.cast | self.lift).leave_id)
        self.assertIn(self.order.id, self.waiting())

    def test_running_work_keeps_its_place(self):
        self.supply(20, 10)
        board = self.env['jakh.workshop.board'].with_user(self.production)
        board.plan_order(self.order.id, self.days(0))
        self.checker.check_reference = 'IN-01'
        self.order.action_assign()
        self.checker.action_check()
        self.cast.with_user(self.operator).button_start()
        job = next(row for row in self.board()['jobs'] if row['id'] == self.cast.id)
        self.assertEqual((job['running'], job['movable']), (True, False))
        self.refuse(lambda: board.move_operation(self.cast.id, self.cast.workcenter_id.id, self.days(2)))
        self.refuse(lambda: board.take_off(self.order.id))
        with self.assertRaisesRegex(UserError, 'has started'), self.env.cr.savepoint():
            self.order.with_user(self.production).button_unplan()
        board.move_operation(self.lift.id, self.lift.workcenter_id.id, self.days(3))
        self.assertEqual(self.cast.state, 'progress')
        overview = self.env['jakh.dashboard'].with_user(self.production).get_manufacturing()
        row = next(row for row in overview['centres'] if row['id'] == self.cast.workcenter_id.id)
        self.assertIn(self.cast.name, row['now'])

    def test_who_reads_and_who_plans(self):
        self.env['jakh.workshop.board'].with_user(self.production).plan_order(self.order.id, self.days(1))
        read = self.board(self.planner)
        self.assertFalse(read['can_plan'])
        self.assertFalse([job for job in read['jobs'] if job['movable']])
        board = self.env['jakh.workshop.board'].with_user(self.planner)
        self.refuse(lambda: board.plan_order(self.order.id, self.days(1)), AccessError)
        self.refuse(lambda: board.move_operation(self.cast.id, self.cast.workcenter_id.id, self.days(2)), AccessError)
        self.refuse(board.plan_waiting, AccessError)
        for user in (self.worker, self.quality, self.store):
            self.refuse(lambda user=user: self.board(user), AccessError)
            self.assertFalse(self.env['jakh.dashboard'].with_user(user).get_manufacturing()['centres'])

    def test_another_projects_work_has_no_name(self):
        self.env['jakh.workshop.board'].with_user(self.production).plan_order(self.order.id, self.days(1))
        self.project.sudo().privacy_visibility = 'followers'
        self.project.sudo().message_unsubscribe(self.planner.partner_id.ids)
        self.env.invalidate_all()
        reads = bool(self.project.with_user(self.planner).search([('id', '=', self.project.id)]))
        job = next(row for row in self.board(self.planner)['jobs'] if row['id'] == self.cast.id)
        self.assertEqual(job['named'], reads)
        if not reads:
            self.assertFalse({'order', 'product', 'project', 'mark'} & set(job))

    def test_every_waiting_order_and_every_lost_slot_gets_a_time(self):
        other = self.ordinary()
        board = self.env['jakh.workshop.board'].with_user(self.production)
        board.plan_waiting()
        self.assertFalse({self.order.id, other.id} & set(self.waiting()))
        both = (self.order | other).workorder_ids
        self.assertFalse(both.filtered('has_conflicts'))
        self.env['jakh.fabrication.stoppage'].with_user(self.worker).create({
            'workcenter_id': self.cast.workcenter_id.id, 'loss_id': self.env.ref('mrp.block_reason1').id, 'note': 'Hose burst',
            'expected_end': fields.Datetime.now() + timedelta(days=2)})
        self.assertTrue(self.board()['moved'])
        self.assertTrue(next(row for row in self.board()['centres'] if row['id'] == self.cast.workcenter_id.id)['stopped'])
        board.move_lost()
        self.assertFalse(self.board()['moved'])
        self.assertFalse(both.filtered('has_conflicts'))
        self.assertEqual(len(self.board(days=14)['days']), 14)


@tagged('post_install', '-at_install', 'jakh')
class TestMaterialPlan(PlanningCase):
    approve_design, site_demand = _Methods.approve_design, _Methods.site_demand

    def setUp(self):
        super().setUp()
        self.kerb = self.env['product.product'].create({
            'name': 'Kerb', 'type': 'consu', 'is_storable': True, 'categ_id': self.panel.categ_id.id, 'lst_price': 90})
        self.stone = self.env['product.product'].create({'name': 'Kerb stone', 'type': 'consu', 'is_storable': True, 'categ_id': self.profile.categ_id.id})
        self.design = self.env['mrp.bom'].create({
            'product_tmpl_id': self.kerb.product_tmpl_id.id, 'product_id': self.kerb.id, 'product_qty': 1, 'code': 'KERB',
            'bom_line_ids': [Command.create({'product_id': self.stone.id, 'product_qty': 2})]})

    def need(self, product, user=None):
        plan = self.env['jakh.material.need'].with_user(user or self.production)
        return plan.search(plan.action_open()['domain']).filtered(lambda row: row.product_id == product)

    def test_a_site_demand_is_asked_for_on_its_own_document(self):
        self.approve_design('order')
        demand = self.site_demand(6)
        row = self.need(self.kerb)
        self.assertEqual((row.state, row.needed, row.to_order, row.source, row.advice), ('short', 6, 6, 'make', 'project'))
        self.assertEqual(row.short_on, demand.required_date)
        line = row.line_ids.filtered(lambda line: line.kind == 'site')
        self.assertEqual((line.project_id, line.balance, line.short), (self.project, -6, True))
        action = self.need(self.kerb, self.env_manager.user).action_open_need()
        self.assertEqual((action['res_model'], action['res_id']), ('jakh.material.request', demand.id))
        # The stone is needed as soon as somebody starts that order, and it is no firm need before.
        self.assertEqual((self.need(self.stone).unapproved, self.need(self.stone).to_order), (12, 0))
        demand.with_user(self.production).action_make()
        self.assertEqual(self.need(self.kerb).state, 'ok')
        stone = self.need(self.stone)
        self.assertEqual((stone.needed, stone.to_order, stone.source, stone.advice), (12, 12, 'buy', 'buy'))

    def test_the_store_makes_and_buys_what_it_misses(self):
        self.approve_design('stock', jakh_minimum=5, jakh_maximum=20)
        row = self.need(self.kerb)
        self.assertEqual((row.state, row.minimum, row.to_order, row.advice), ('short', 5, 5, 'make'))
        self.refuse(self.need(self.kerb, self.store).action_make, AccessError)
        order = self.env['mrp.production'].browse(row.action_make()['res_id'])
        self.assertEqual((order.product_qty, order.state), (5, 'confirmed'))
        self.refuse(row.action_make)
        self.assertEqual(self.need(self.kerb).state, 'ok')
        buyer = self.staff('procurement')
        stone = self.need(self.stone, buyer)
        self.assertEqual((stone.to_order, stone.advice), (10, 'buy'))
        self.refuse(stone.action_buy)
        self.stone.seller_ids = [Command.create({'partner_id': self.env['res.partner'].create({'name': 'Quarry'}).id, 'delay': 4, 'price': 3})]
        stone = self.need(self.stone, buyer)
        self.assertEqual((stone.lead_days, stone.overdue, stone.order_by), (4, True, stone.short_on - timedelta(days=4)))
        self.refuse(self.need(self.stone).action_buy, AccessError)
        bought = self.env['purchase.order'].browse(stone.action_buy()['res_id'])
        self.assertEqual((bought.state, bought.order_line.product_qty, bought.order_line.price_unit), ('draft', 10, 3))
        asked = self.need(self.stone, buyer)
        self.assertEqual((asked.state, asked.asked, asked.short, asked.to_order), ('asked', 10, 10, 0))
        bought.sudo().order_line.date_planned = fields.Datetime.now() + timedelta(days=9)
        bought.sudo().button_confirm()
        late = self.need(self.stone, buyer)
        self.assertEqual((late.state, late.incoming, late.to_order), ('late', 10, 0))

    def test_what_waits_for_approval_is_not_missing_yet(self):
        demand = self.env_manager['jakh.material.request'].create({
            'name': 'Kerbs', 'project_id': self.project.id, 'wbs_id': self.boq.wbs_id.id, 'contract_line_id': self.boq.id,
            'location_id': self.locations[0].id, 'product_id': self.kerb.id, 'quantity': 4, 'source_location_id': self.stock.id,
            'consumption_location_id': self.site.id, 'reason': 'Entrance'})
        self.assertFalse(self.need(self.kerb))
        demand.action_submit()
        row = self.need(self.kerb)
        self.assertEqual((row.state, row.unapproved, row.to_order), ('ok', 4, 0))

    def test_held_goods_do_not_count(self):
        self.approve_design('order')
        self.site_demand(6)
        self.quants._update_available_quantity(self.kerb, self.warehouse._jakh_quality_place('quarantine'), 6)
        self.assertEqual(self.need(self.kerb).to_order, 6)
        self.quants._update_available_quantity(self.kerb, self.warehouse._jakh_quality_place('inspection'), 6)
        row = self.need(self.kerb)
        self.assertEqual((row.state, row.on_hand, row.incoming), ('ok', 0, 6))

    def test_who_reads_the_plan(self):
        self.approve_design('stock', jakh_minimum=5, jakh_maximum=20)
        mine = self.need(self.kerb)
        for user in (self.planner, self.store, self.staff('procurement'), self.staff('purchase_manager'), self.staff('inventory_manager')):
            self.assertTrue(self.need(self.kerb, user))
            self.assertFalse(self.env['jakh.material.need'].with_user(user).search([('id', '=', mine.id)]))
        for user in (self.worker, self.quality):
            self.refuse(lambda user=user: self.need(self.kerb, user), AccessError)
        self.refuse(lambda: self.env['jakh.material.need'].with_user(self.production).create({}), AccessError)
        self.refuse(lambda: self.env['jakh.material.need.line'].with_user(self.production).create({'need_id': mine.id}), AccessError)


@tagged('post_install', '-at_install', 'jakh')
class TestManufacturingArea(QualityCase):
    def area(self, user):
        menus = self.env['ir.ui.menu'].with_user(user).load_menus(False)
        root = next((menu for menu in menus.values() if menu.get('xmlid') == 'mrp.menu_mrp_root'), None)
        return root and {menus[child]['xmlid']: {menus[leaf]['xmlid'] for leaf in menus[child]['children']} for child in root['children']}

    def test_every_workshop_screen_is_in_one_area(self):
        root = self.env.ref('mrp.menu_mrp_root')
        ours = self.env['ir.model.data'].search([('module', '=', 'jakh_manufacturing'), ('model', '=', 'ir.ui.menu')])
        for menu in self.env['ir.ui.menu'].with_context(active_test=False).browse(ours.mapped('res_id')):
            self.assertTrue(menu.parent_path.startswith(root.parent_path), menu.complete_name)
        self.assertEqual(root.action, self.env.ref('jakh_manufacturing.action_area_manufacturing'))

    def test_each_role_sees_its_own_screens(self):
        manager = self.area(self.production)
        self.assertIn('jakh_manufacturing.menu_board', manager['mrp.mrp_planning_menu_root'])
        self.assertIn('jakh_manufacturing.menu_material_plan', manager['mrp.mrp_planning_menu_root'])
        self.assertIn('mrp.menu_mrp_workorder_todo', manager['jakh_manufacturing.menu_workshop'])
        self.assertNotIn('jakh_manufacturing.menu_cost_section', manager)
        self.assertIn('jakh_manufacturing.menu_screen', self.area(self.worker)['jakh_manufacturing.menu_workshop'])
        self.assertIn('jakh_manufacturing.menu_costs', self.area(self.finance)['jakh_manufacturing.menu_cost_section'])
        self.assertIn('jakh_manufacturing.menu_board', self.area(self.staff('planner'))['mrp.mrp_planning_menu_root'])
        self.assertIn('jakh_manufacturing.menu_material_plan', self.area(self.store)['mrp.mrp_planning_menu_root'])
        self.assertFalse(self.area(self.staff('hr_manager')))

    def test_the_first_page_shows_each_desk_its_own_steps(self):
        steps = lambda user: set(self.env['jakh.dashboard'].with_user(user)._steps_of_reader())
        self.assertIn('to_replace', steps(self.production))
        self.assertIn('to_inspect', steps(self.quality))
        self.assertFalse({'review', 'designs', 'loss'} & steps(self.quality))
        self.assertEqual(steps(self.store) & {'review', 'tests', 'away'}, {'away'})
        self.assertIn('loss', steps(self.finance))

    def test_orders_and_designs_open_without_the_work_on_them(self):
        """Work orders show from the start, and a planner or storekeeper may not read them: the page is left out, the order opens."""
        for user in (self.staff('planner'), self.store, self.quality, self.finance, self.staff('project_manager')):
            for model, page in (('mrp.production', 'operations'), ('mrp.bom', 'operations')):
                Model = self.env[model].with_user(user)
                if not Model.has_access('read'):
                    continue
                arch = etree.fromstring(Model.get_view(False, 'form')['arch'])
                self.assertEqual(arch.find(".//page[@name='%s']" % page).get('invisible'), 'True', user.login)
                names = [node.get('name') for node in arch.iter('field') if next(node.iterancestors('field'), None) is None]
                Model.search([], limit=1).read(names, load='web')
        arch = etree.fromstring(self.env['mrp.production'].with_user(self.production).get_view(False, 'form')['arch'])
        self.assertNotEqual(arch.find(".//page[@name='operations']").get('invisible'), 'True')
        # A reader gets no button that would only refuse; the workshop keeps them all.
        produce = lambda user: {node.get('invisible') for node in etree.fromstring(
            self.env['mrp.production'].with_user(user).get_view(False, 'form')['arch']).iter('button') if node.get('name') == 'button_mark_done'}
        self.assertEqual(produce(self.store), {'True'})
        self.assertNotIn('True', produce(self.production))

    def test_operations_are_on_from_the_start(self):
        """Work orders, work centres and by-products need no setting. The screens open, the rights stay as they were."""
        for name in ('mrp.group_mrp_routings', 'mrp.group_mrp_byproducts'):
            self.assertTrue(self.worker.has_group(name))
        self.assertFalse(self.staff('hr_manager').has_group('mrp.group_mrp_user'))

    def test_removal_gives_the_standard_menus_back(self):
        restore_menus(self.env)
        for xmlid, (_here, standard) in STANDARD_MENUS.items():
            menu = self.env.ref(xmlid)
            self.assertEqual((menu.parent_id, menu.sequence), (self.env.ref(standard[0]) if standard[0] else menu.browse(), standard[1]))
