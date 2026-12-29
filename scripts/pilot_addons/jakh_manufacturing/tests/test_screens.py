"""The newer screens, saved with the values a browser sends, by people with the ERP's own designations."""
from odoo import fields
from odoo.exceptions import AccessError
from odoo.tests import Form, tagged
from .test_designations import DesignationCase
from .test_trades import PrecastCase


@tagged('post_install', '-at_install', 'jakh')
class TestScreens(PrecastCase, DesignationCase):

    def setUp(self):
        super().setUp()
        self.maker, self.quality = self.staff('production_manager'), self.staff('quality_hse')
        self.director, self.worker = self.staff('director'), self.staff('production_operator')

    def open(self, user, action):
        row = self.env[action['res_model']].with_user(user).with_context(**action.get('context', {}))
        return Form(row.browse(action['res_id']) if action.get('res_id') else row)

    def test_recipe_batch_and_repair_from_their_screens(self):
        heavy = self.item('Lifting anchor 7.5 t', 70, stock=40)
        with Form(self.walls.with_user(self.maker), 'mrp.mrp_bom_form_view') as form:
            self.assertEqual(form.bom_line_ids.edit(0).fabrication_bom_id, self.cages)
            with form.fabrication_alternate_ids.new() as row:
                row.bom_line_id = self.walls.bom_line_ids.filtered(lambda line: line.product_id == self.anchor)
                row.product_id = heavy
                row.note = 'RFI-31'
        batch = self.job('Precast walls', self.walls, 6, 4, trade='precast', specification='C40/50', depth_mm=200,
                         width_mm=3000, height_mm=2400).with_user(self.maker)
        batch.action_plan_part()
        with Form(batch) as form:
            with form.share_ids.edit(1) as row:
                self.assertEqual((row.approved, row.others, row.quantity), (4, 0, 4))
                row.quantity = 0
            with form.criteria.new() as row:
                row.name, row.unit, row.lower, row.source = 'Cube strength', 'MPa', 40, 'Clause 2.3'
        self.assertEqual((batch.batch_quantity, batch.criteria.lower), (6, 40))
        batch.action_submit()
        self.order = self.env['mrp.production'].browse(batch.with_user(self.director).action_approve()['res_id'])
        checker = batch.with_user(self.quality)
        self.stocked(self.concrete, 8.64, 'TRUCK-1')

        action = batch.action_parts()
        part = self.env['jakh.fabrication.part'].with_user(self.quality).search(action['domain'])
        with Form(part) as form:
            form.check_reference = 'IN-CG'
        part.production_id.sudo().action_assign()
        part.action_check()
        self.finish(part.sudo().production_id, self.lot('CG-1', self.wall_cage), 6)

        form = self.open(self.maker, batch.action_alternate())
        self.assertEqual(form.production_id, self.order)
        form.alternate_id, form.quantity, form.reason = batch.sudo().bom_id.fabrication_alternate_ids, 4, 'Short delivery'
        form.save()
        self.assertEqual(batch.substitutions.quantity, 4)

        with Form(checker) as form:
            form.check_reference = 'IN-W'
        self.order.action_assign()
        checker.action_check()
        lot = self.lot('W1-1')
        self.finish(self.order, lot, 6)
        self.record_cast(lot)
        measured = self.env['jakh.fabrication.measurement'].with_user(self.quality).with_context(
            **checker.action_measurements()['context'])
        form = Form(measured, 'jakh_manufacturing.measurement_form')
        form.lot_id, form.criterion_id, form.value, form.reference = lot, batch.criteria, 45, 'CUBE-1'
        self.assertTrue(form.save().accepted)

        form = self.open(self.quality, checker.action_inspect())
        form.lot_id, form.reference, form.result = lot, 'QC-1', 'rework'
        form.save()
        self.assertEqual(batch.to_rework, 1)
        form = self.open(self.quality, checker.action_rework())
        self.assertEqual(form.lot_id, lot)
        form.defect, form.cause, form.method = 'Chipped edge', 'handling', 'MS-PC-11'
        form.severity, form.due_date = 'medium', fields.Date.today()
        with form.step_ids.new() as row:
            row.name, row.workcenter_id, row.minutes = 'Patch', self.walls.operation_ids[1].workcenter_id, 30
        mortar = self.item('Repair mortar', 12, stock=5)
        with form.material_ids.new() as row:
            row.product_id, row.quantity = mortar, 1
        work = form.save()
        order = self.env['mrp.production'].browse(work.with_user(self.director).action_approve()['res_id'])
        self.assertEqual((work.state, work.quantity, work.case_id.state), ('approved', 6, 'in_progress'))
        with Form(work) as form:
            form.check_reference = 'IN-RW'
        order.action_assign()
        work.action_check()
        with Form(work.case_id.with_user(self.quality)) as form:
            self.assertEqual((form.fabrication_release_id, form.fabrication_lot_id), (batch, lot))
        # Everybody who may follow the batch can open its new pages.
        for code in ('auditor', 'cfo', 'storekeeper', 'planner', 'site_engineer', 'technical_engineer', 'procurement'):
            with self.subTest(designation=code):
                user = self.staff(code)
                for row in (batch, work, part, self.release.demand_id):
                    Form(row.with_user(user))

    def record_cast(self, lot):
        self.inspector, keep = self.quality, self.inspector
        self.cast_record(lot, 30, 'MX-1')
        self.inspector = keep

    def test_a_stoppage_from_the_workshop_floor(self):
        centre = self.walls.operation_ids[0].workcenter_id
        self.walls_job()
        self.start()
        self.release.with_user(self.maker).action_schedule()
        form = Form(self.env['jakh.fabrication.stoppage'].with_user(self.worker))
        form.workcenter_id, form.note = centre, 'Hydraulic leak'
        form.loss_id = self.env['mrp.workcenter.productivity.loss'].search(
            [('manual', '=', True), ('loss_type', '=', 'availability')], limit=1)
        form.expected_end = fields.Datetime.add(fields.Datetime.now(), days=30)
        stoppage = form.save()
        self.assertEqual(stoppage.reported_by, self.worker)
        Form(stoppage)
        self.assertEqual(self.release.interrupted, 1)
        row = stoppage.with_user(self.maker)
        self.assertEqual(row.affected, self.release)
        row.action_move()
        self.assertEqual(self.release.interrupted, 0)
        with Form(row) as form:
            form.expected_end = fields.Datetime.add(fields.Datetime.now(), days=31)
        action = self.env.ref('jakh_manufacturing.action_capacity')
        planner = self.staff('planner')
        for user in (self.maker, planner, self.director):
            result = action.with_user(user).run()
            rows = self.env[result['res_model']].with_user(user).search(result['domain'])
            self.assertTrue(rows.filtered(lambda line: line.workcenter_id == centre and line.stopped))
        for user in (self.worker, self.quality):
            with self.assertRaises(AccessError):
                action.with_user(user).run()
        self.refuse(stoppage.action_end, AccessError)
        row.action_end()
        self.assertTrue(row.ended_on)


@tagged('post_install', '-at_install', 'jakh')
class TestScreensArabic(TestScreens):
    language = 'ar_001'
    allow_inherited_tests_method = True
