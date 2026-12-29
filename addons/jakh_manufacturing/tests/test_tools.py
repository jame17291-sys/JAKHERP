"""Moulds, curing, cutting plans, labels and the workshop screen."""
from odoo import Command, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import Form, HttpCase, new_test_user, tagged
from .test_quality import QualityCase
from .test_trades import TradeCase


class ToolCase(QualityCase):
    def setUp(self):
        super().setUp()
        self.casting, self.crane = self.bom.operation_ids
        self.mould = self.tool('M-01')

    def tool(self, code, **values):
        return self.env['jakh.fabrication.tool'].with_user(self.production).create(dict({
            'code': code, 'name': 'Panel mould', 'units_per_use': 5, 'service_every': 4}, **values))

    def set_step(self, **values):
        """The recipe of the approved batch is frozen, so the test prepares it underneath."""
        with self.assertRaises(UserError), self.cr.savepoint():
            self.casting.write(values)
        models.BaseModel.write(self.casting, values)

    def works(self, quantity=10):
        return self.ordinary(quantity).workorder_ids.with_user(self.worker)

    def schedule(self, **values):
        plan = self.env['jakh.curing.plan'].with_user(self.technical).create(dict({
            'name': 'C40', 'reference': 'Mix C40, method statement 7', 'strip_hours': 16, 'cure_days': 7, 'lowest': 10, 'highest': 60, 'line_ids': [
                Command.create({'name': 'Before stripping', 'age_days': 0.5, 'needed_for': 'strip', 'minimum': 15}),
                Command.create({'name': '7 days', 'age_days': 7, 'needed_for': 'lift', 'minimum': 30}),
                Command.create({'name': '28 days', 'age_days': 28, 'needed_for': 'deliver', 'minimum': 40})]}, **values))
        self.set_step(curing_plan_id=plan.id)
        return plan

    def cast(self, quantity=5):
        casting, crane = self.works(quantity)
        casting.tool_id = self.mould
        casting.button_start()
        casting.button_finish()
        return casting, crane, casting.curing_ids

    def age(self, row, days):
        """As if it was cast some days ago."""
        row.sudo()._set(cast_at=fields.Datetime.subtract(fields.Datetime.now(), days=days))

    def result(self, test, strength, user=None):
        test = test.with_user(user or self.quality)
        test.write({'strength': strength, 'reference': 'LAB-%s' % test.id})
        test.action_record()


@tagged('post_install', '-at_install', 'jakh')
class TestMoulds(ToolCase):
    def test_uses_are_counted_and_a_service_is_needed(self):
        self.set_step(needs_tool=True)
        casting, crane = self.works()
        with self.assertRaises(UserError), self.cr.savepoint():
            casting.button_start()
        casting.tool_id = self.mould
        casting.button_start()
        casting.button_finish()
        self.assertEqual((self.mould.uses, self.mould.uses_left, self.mould.due), (2, 2, False))  # Ten units, five in one use.
        with self.assertRaises(UserError), self.cr.savepoint():
            casting.tool_id = False
        crane.button_start()
        crane.button_finish()
        self.assertEqual(self.mould.uses, 2)
        again = self.works()[0]
        again.tool_id = self.mould
        again.button_finish()  # Without a start.
        self.assertTrue(self.mould.due)
        self.assertIn(self.mould, self.env['jakh.fabrication.tool'].search([('due', '=', True)]))
        third = self.works()[0]
        third.tool_id = self.mould
        with self.assertRaises(UserError), self.cr.savepoint():
            third.button_start()
        # The service starts, and the count starts again.
        service = self.env['jakh.fabrication.tool.service'].browse(self.mould.action_service()['res_id']).with_user(self.production)
        self.assertEqual((self.mould.state, self.mould.action_service()['res_id']), ('service', service.id))
        with self.assertRaises(UserError), self.cr.savepoint():
            service.action_done()
        Form(service)
        service.work = 'New seals'
        service.action_done()
        self.assertEqual((self.mould.state, self.mould.uses, self.mould.uses_since, self.mould.due), ('ready', 4, 0, False))
        third.button_start()
        with self.assertRaises(UserError), self.cr.savepoint():
            self.mould.unlink()
        for user, action in ((self.worker, 'action_service'), (self.quality, 'action_retire')):
            with self.assertRaises(AccessError), self.cr.savepoint():
                getattr(self.mould.with_user(user), action)()
        for change in ({'uses': 0}, {'state': 'retired'}, {'opening_uses': 5}):
            with self.assertRaises((AccessError, UserError)), self.cr.savepoint():
                self.mould.write(dict(change, service_ids=[]) if 'uses' in change else change)

    def test_a_mould_fits_its_products_and_its_dates(self):
        other = self.tool('M-02', product_ids=[Command.set(self.fitting.ids)])
        casting = self.works()[0]
        casting.tool_id = other
        with self.assertRaises(UserError), self.cr.savepoint():
            casting.button_start()
        old = self.tool('M-03', service_every=0, service_days=30, acquired_on=fields.Date.subtract(fields.Date.today(), days=40), responsible_id=self.production.id)
        casting.tool_id = old
        self.assertTrue(old.due)
        with self.assertRaises(UserError), self.cr.savepoint():
            casting.button_start()
        old.stop_when_due = False
        casting.button_start()
        self.env['jakh.fabrication.tool']._cron_remind()
        self.env['jakh.fabrication.tool']._cron_remind()
        self.assertEqual((len(old.activity_ids), old.activity_ids.user_id), (1, self.production))
        self.mould.action_retire()
        self.assertEqual(self.mould.state, 'retired')
        self.mould.action_return_to_use()
        self.assertEqual(self.mould.state, 'ready')


@tagged('post_install', '-at_install', 'jakh')
class TestCuring(ToolCase):
    def test_a_unit_cures_and_its_tests_decide(self):
        plan = self.schedule()
        with self.assertRaises(AccessError), self.cr.savepoint():
            plan.with_user(self.production).cure_days = 1
        with self.assertRaises(ValidationError), self.cr.savepoint():
            plan.line_ids[0].minimum = 0
        casting, _crane, row = self.cast()
        self.assertEqual((row.plan_id, row.quantity, row.tool_id, len(row.test_ids), row.state), (plan, 5, self.mould, 3, 'curing'))
        self.assertTrue(self.mould.occupied)
        plan.strip_hours = 1  # A later change does not touch a unit that cures already.
        self.assertEqual(row.strip_hours, 16)
        first, seventh, last = row.test_ids.sorted('due_at')
        workshop = row.with_user(self.production)
        second = self.works(5)[0]
        second.tool_id = self.mould
        with self.assertRaises(UserError), self.cr.savepoint():
            second.button_start()  # The mould is not free.
        self.result(first, 18)
        with self.assertRaises(UserError), self.cr.savepoint():
            workshop.action_strip()  # Too early.
        self.age(row, 1)
        workshop.action_strip()
        self.assertFalse(self.mould.occupied)
        second.button_start()
        lab = seventh.with_user(self.quality)
        with self.assertRaises(UserError), self.cr.savepoint():
            lab.action_record()
        with self.assertRaises(AccessError), self.cr.savepoint():
            self.result(seventh, 50, self.production)
        self.result(seventh, 22)
        self.assertEqual((seventh.state, row.state), ('fail', 'failed'))
        with self.assertRaises(UserError), self.cr.savepoint():
            lab.strength = 60
        lab.action_repeat()
        repeat = row.test_ids - (first | seventh | last)
        self.assertEqual((repeat.previous_id, row.state), (seventh, 'curing'))
        self.result(repeat, 33)
        self.age(row, 30)
        with self.assertRaises(UserError), self.cr.savepoint():
            row.with_user(self.quality).action_close()
        self.result(last, 45)
        row.with_user(self.quality).action_close()
        self.assertEqual(row.state, 'done')
        with self.assertRaises(UserError), self.cr.savepoint():
            row.unlink()
        self.assertEqual(casting.curing_ids, row)

    def test_a_unit_leaves_only_with_its_strength(self):
        self.schedule()
        order = self.ordinary(5)
        lot = self.make(order, quantity=5)
        row = self.env['jakh.curing'].search([('production_id', '=', order.id)])
        self.assertEqual((len(row), row.lot_names), (1, lot.name))
        customer = self.env.ref('stock.stock_location_customers')
        with self.assertRaises(UserError), self.cr.savepoint():
            self.transfer(lot, 1, customer)
        self.transfer(lot, 1)  # Inside the yard is allowed.
        for test in row.test_ids:
            self.result(test, 50)
        self.transfer(lot, 1, customer)

    def test_the_inspector_waits_for_the_lifting_strength(self):
        self.schedule()
        self.supply(20, 10)
        lot = self.run_batch(10)[0]
        row = self.env['jakh.curing'].search([('production_id', '=', self.order.id)])
        self.assertEqual(row.project_id, self.project)
        Inspection = self.env['jakh.fabrication.inspection'].with_user(self.inspector)
        passed = dict(release_id=self.release.id, lot_id=lot.id, reference='QC-1', result='pass')
        with self.assertRaises(UserError), self.cr.savepoint():
            Inspection.create(passed)
        for test in row.test_ids.filtered(lambda test: test.needed_for != 'deliver'):
            self.result(test, 50)
        self.release.sudo()._set_change({'strength_ref': False, 'lift_ref': False, 'cast_at': False, 'cure_at': False})
        with self.assertRaises(UserError), self.cr.savepoint():
            Inspection.create(passed)  # Seven days of curing are not over.
        self.age(row, 8)
        Inspection.create(passed)
        self.assertEqual(self.release.cleared, 10)
        # The curing record gave its facts. The 28 day test is still open.
        lifting = row.test_ids.filtered(lambda test: test.needed_for == 'lift')
        self.assertEqual((self.release.lift_ref, self.release.cast_at, self.release.cure_at), (lifting.reference, row.cast_at, row.cure_until))

    def test_reminders_and_temperatures(self):
        self.schedule()
        row = self.cast()[2]
        Reading = self.env['jakh.curing.reading']
        cold = Reading.with_user(self.worker).create({'curing_id': row.id, 'temperature': 4})
        self.assertTrue(cold.outside)
        self.assertFalse(Reading.with_user(self.quality).create({'curing_id': row.id, 'temperature': 20}).outside)
        with self.assertRaises(AccessError), self.cr.savepoint():
            Reading.with_user(self.store).create({'curing_id': row.id, 'temperature': 20})
        self.age(row, 1)
        self.env['jakh.curing']._cron_remind()
        self.env['jakh.curing']._cron_remind()
        self.assertEqual(set(row.activity_ids.mapped('summary')), {self.env._('Strength test: %s', row.test_ids.sorted('due_at')[0].name)} | set())
        self.result(row.test_ids.sorted('due_at')[0], 20)
        self.assertFalse(row.activity_ids)
        self.env['jakh.curing']._cron_remind()
        self.assertIn(self.production, row.activity_ids.user_id)
        for user in (self.quality, self.production, self.technical):
            Form(row.with_user(user))
        with self.assertRaises(UserError), self.cr.savepoint():
            row.with_user(self.quality).action_cancel()

    def test_the_batch_gets_the_evidence(self):
        self.schedule(cure_days=1, line_ids=[Command.create({'name': 'Lifting', 'age_days': 0.5, 'needed_for': 'lift', 'minimum': 20})])
        self.supply(20, 10)
        self.checker.check_reference = 'IN-01'
        self.order.action_assign()
        self.checker.action_check()
        casting = self.order.workorder_ids[0].with_user(self.worker)
        casting.tool_id = self.mould
        casting.button_start()
        casting.button_finish()
        row = casting.curing_ids
        self.age(row, 3)
        self.result(row.test_ids, 25)
        row.with_user(self.production).action_strip()
        self.release.sudo()._set_change({'mould': 'Entered before'})
        row.with_user(self.quality).action_close()
        self.assertEqual((self.release.mould, self.release.strength_ref, self.release.lift_ref), ('Entered before', row.test_ids.reference, row.test_ids.reference))
        self.assertEqual((self.release.cast_at, self.release.cure_at), (row.cast_at, row.closed_at))


@tagged('post_install', '-at_install', 'jakh')
class TestCuttingPlans(TradeCase):
    def cut(self, **values):
        return self.env['jakh.fabrication.cutting'].with_user(self.approver).create(dict({
            'title': 'Frames', 'product_id': self.profile.id, 'units': 2, 'kerf_mm': 3, 'keep_mm': 400, 'piece_ids': [
                Command.create({'name': 'A', 'length_mm': 2000, 'quantity': 2}), Command.create({'name': 'B', 'length_mm': 900, 'quantity': 1})],
            'stock_ids': [Command.create({'length_mm': 6000})]}, **values))

    def test_from_the_list_to_the_saw(self):
        plan = self.cut(stock_ids=[Command.create({'length_mm': 6000}), Command.create({'length_mm': 2003, 'available': 1, 'is_offcut': True})])
        plan.action_calculate()
        self.assertEqual((plan.state, plan.missing, plan.new_count + plan.old_count), ('planned', False, len(plan.bar_ids)))
        self.assertEqual(sum(len(bar.cuts) for bar in plan.bar_ids), 6)
        self.assertAlmostEqual(plan.parts_total, 9800, 1)
        self.assertAlmostEqual(plan.stock_total, plan.parts_total + plan.kept_total + plan.loss_total, 3)
        self.assertIn('<svg', plan.drawing)
        # A change to the list makes the result old.
        plan.piece_ids[0].quantity = 3
        self.assertEqual((plan.state, len(plan.bar_ids)), ('draft', 0))
        plan.action_calculate()
        plan.action_release()
        for change in (lambda: plan.write({'units': 9}), lambda: plan.piece_ids[0].write({'length_mm': 1}), lambda: plan.stock_ids.unlink(), plan.unlink):
            with self.assertRaises(UserError), self.cr.savepoint():
                change()
        with self.assertRaises(AccessError), self.cr.savepoint():
            plan.bar_ids.write({'cuts': []})
        with self.assertRaises(AccessError), self.cr.savepoint():
            plan.state = 'done'
        plan.with_user(self.operator).action_cut()
        self.assertEqual((plan.state, plan.done_by), ('done', self.operator))
        Form(plan)
        with self.assertRaises(AccessError), self.cr.savepoint():
            self.cut().with_user(self.inspector).action_calculate()

    def test_marks_are_never_read_as_code(self):
        plan = self.cut(piece_ids=[Command.create({'name': '<script>x</script>', 'length_mm': 3000})])
        plan.action_calculate()
        self.assertNotIn('<script>', plan.drawing)

    def test_what_does_not_fit_stops_the_plan(self):
        plan = self.cut(stock_ids=[Command.create({'length_mm': 1000, 'available': 1})])
        plan.action_calculate()
        self.assertIn('4 ×', plan.missing)
        with self.assertRaises(UserError), self.cr.savepoint():
            plan.action_release()
        with self.assertRaises(UserError), self.cr.savepoint():
            self.cut(units=2000).action_calculate()

    def test_sheets(self):
        plan = self.cut(kind='sheet', trim_mm=5, piece_ids=[
            Command.create({'name': 'Door', 'length_mm': 2000, 'width_mm': 600, 'quantity': 2}),
            Command.create({'name': 'Shelf', 'length_mm': 580, 'width_mm': 400, 'quantity': 3, 'may_turn': True})],
            stock_ids=[Command.create({'length_mm': 2440, 'width_mm': 1220})])
        plan.action_calculate()
        self.assertFalse(plan.missing)
        self.assertAlmostEqual(plan.parts_total, 2 * (2 * 1.2 + 3 * .232), 3)
        self.assertLessEqual(plan.new_count, 3)

    def test_offcuts_come_from_stock(self):
        mm = self.env.ref('uom.product_uom_millimeter')
        bar = self.item('Profile 50', unit=mm)
        self.stocked(bar, 2500, 'OFF-1')
        plan = self.cut(product_id=bar.id)
        plan.action_load_offcuts()
        self.assertEqual((plan.stock_ids.lot_id.name, plan.stock_ids.filtered('is_offcut').length_mm), ('OFF-1', 2500))
        with self.assertRaises(UserError), self.cr.savepoint():
            plan.action_load_offcuts()
        plan.action_calculate()
        other = self.cut(product_id=bar.id)
        if plan.bar_ids.lot_id:
            with self.assertRaises(UserError), self.cr.savepoint():
                other.action_load_offcuts()

    def test_the_batch_gets_the_length_balance(self):
        frame = self.recipe(self.item('Frame', finished=True), 'FR-1', [(self.profile, 1, None)], [('Saw', 50, 5)])
        self.job('Frames', frame, 2, 2, trade='steel', specification='S275', width_mm=1000, height_mm=2000, depth_mm=50, mass_kg=20)
        self.start()
        plan = self.cut(release_id=self.release.id)
        plan.action_calculate()
        plan.action_release()
        plan.with_user(self.operator).action_cut()
        self.assertEqual(self.release.cut_ref, plan.name)
        self.assertAlmostEqual(self.release.stock_mm, self.release.parts_mm + self.release.remnant_mm + self.release.loss_mm, 3)

    def test_a_unit_outside_its_limit_needs_the_engineer(self):
        panel = self.recipe(self.item('Panel', finished=True), 'PN-1', [(self.profile, 1, None)], [('Cast', 50, 5)])
        self.job('Panels', panel, 2, 2, ({'name': 'Thickness', 'unit': 'mm', 'limit': 'min', 'lower': 150, 'source': 'T-101'},),
                 trade='precast', specification='C40', depth_mm=150, width_mm=1000, height_mm=2000)
        self.start()
        self.stocked(self.profile, 10, 'BAR-9')
        self.check(self.release, 'IN-9')
        lot = self.lot('PN-LOT')
        self.finish(self.order, lot, 4)
        self.evidence(self.checker)
        self.measure(lot, 147)
        decide = dict(release_id=self.release.id, lot_id=lot.id, reference='QC-9', result='pass')
        Inspection = self.env['jakh.fabrication.inspection'].with_user(self.inspector)
        with self.assertRaises(UserError), self.cr.savepoint():
            Inspection.create(decide)
        row = self.env['jakh.fabrication.concession'].with_user(self.inspector).create(dict(
            release_id=self.release.id, lot_id=lot.id, deviation='147 mm thick', reason='Checked by calculation'))
        with self.assertRaises(UserError), self.cr.savepoint():
            Inspection.create(decide)
        row.with_user(self.approver).action_approve()
        Inspection.create(decide)
        self.assertEqual(self.release.cleared, 4)


@tagged('post_install', '-at_install', 'jakh')
class TestWorkshopScreen(ToolCase):
    def setUp(self):
        super().setUp()
        self.screen = self.env['jakh.workshop.screen'].with_user(self.worker)

    def test_a_shift_at_the_screen(self):
        self.set_step(needs_tool=True, jakh_instructions='Oil the mould first')
        order = self.ordinary()
        casting = order.workorder_ids[0]
        self.point('operation', workcenter_ids=[Command.set(casting.workcenter_id.ids)], operator_checks=True, line_ids=[
            Command.create({'name': 'Cover', 'kind': 'minimum', 'minimum': 25, 'unit': 'mm'}), Command.create({'name': 'Clean', 'kind': 'yes_no'})])
        centre = casting.workcenter_id
        shown = self.screen.get_work(centre.id)
        self.assertEqual(shown['centre']['id'], centre.id)
        self.assertIn(casting.id, [row['id'] for row in shown['work']])
        details = self.screen.get_details(casting.id)
        self.assertEqual((details['instructions'], details['check']['state'], details['tools'][0]['id']), ('Oil the mould first', 'waiting', self.mould.id))
        with self.assertRaises(UserError), self.cr.savepoint():
            self.screen.run_step(casting.id, 'start')
        self.screen.run_step(casting.id, 'start', self.mould.id)
        details = self.screen.get_details(casting.id)
        self.assertTrue(details['mine'] and details['check']['mine'])
        cover, clean = details['check']['lines']
        answers = {str(cover['id']): {'value': '20'}, str(clean['id']): {'value': 'yes'}}
        check = details['check']['id']
        with self.assertRaises(UserError), self.cr.savepoint():
            self.screen.save_check(check, dict(answers, **{str(cover['id']): {'value': 'thick'}}), 'pass')
        with self.assertRaises(UserError), self.cr.savepoint():
            self.screen.run_step(casting.id, 'finish')
        failed = self.screen.save_check(check, answers, 'fail', {'cause': 'measure', 'note': '20 mm only'})
        self.assertEqual((failed['check']['state'], failed['check']['again'], failed['check']['earlier']), ('failed', True, '20 mm only'))
        cover, clean = failed['check']['lines']
        answers = {str(cover['id']): {'value': '30,5'}, str(clean['id']): {'value': 'yes'}}
        passed = self.screen.save_check(failed['check']['id'], answers, 'pass', {'correction': 'Spacers added'})
        self.assertEqual(passed['check']['state'], 'passed')
        self.screen.run_step(casting.id, 'pause')
        self.assertFalse(self.screen.get_details(casting.id)['mine'])
        self.screen.run_step(casting.id, 'start')
        self.screen.run_step(casting.id, 'finish')
        self.assertEqual((casting.state, self.mould.uses), ('done', 2))
        with self.assertRaises(UserError), self.cr.savepoint():
            self.screen.run_step(casting.id, 'finish')

    def test_labels_lead_to_the_work(self):
        order = self.ordinary()
        order.lot_producing_ids = self.new_lot('STD-Q')
        casting = order.workorder_ids[0]
        expected = {'centre': casting.workcenter_id.id, 'work': casting.id}
        for record in (order, order.lot_producing_ids, casting):
            self.assertEqual(self.screen.read_label(record._jakh_label_code()), expected)
        self.assertEqual(self.screen.read_label(order.name.lower()), expected)
        self.assertEqual(self.screen.read_label(casting.workcenter_id._jakh_label_code()), {'centre': casting.workcenter_id.id})
        self.assertEqual(self.screen.read_label('m-01')['tool'], self.mould.id)
        for text in ('', 'nothing', '/jakh/scan/user/1', 'https://example.com/jakh/scan/lot/0', self.stock._jakh_label_code()):
            with self.assertRaises(UserError), self.cr.savepoint():
                self.screen.read_label(text)

    def test_a_stop_is_reported(self):
        centre = self.casting.workcenter_id
        reason = self.screen.get_work(centre.id)['reasons'][0]['id']
        shown = self.screen.report_stop(centre.id, reason, 'Belt broke', 2)
        self.assertEqual(shown['stopped']['note'], 'Belt broke')
        with self.assertRaises(UserError), self.cr.savepoint():
            self.screen.run_step(self.ordinary().workorder_ids[0].id, 'start')

    def test_an_inspector_check_is_not_offered_to_the_operator(self):
        self.point('operation')
        casting = self.works()[0]
        self.screen.run_step(casting.id, 'start')
        check = self.screen.get_details(casting.id)['check']
        self.assertEqual((check['mine'], check['state']), (False, 'waiting'))
        with self.assertRaises(AccessError), self.cr.savepoint():
            self.screen.save_check(check['id'], {}, 'pass')
        with self.assertRaises(AccessError), self.cr.savepoint():
            self.env['jakh.workshop.screen'].with_user(self.finance).run_step(casting.id, 'finish')

    def test_everything_prints(self):
        self.schedule()
        order = self.ordinary(5)
        order.lot_producing_ids = self.new_lot('STD-P')
        Report = self.env['ir.actions.report']
        for name, record in (('lot_labels', order.lot_producing_ids), ('tool_labels', self.mould), ('centre_labels', self.casting.workcenter_id),
                             ('place_labels', self.stock), ('job_card', order)):
            html = Report._render_qweb_html('jakh_manufacturing.print_' + name, record.ids)[0].decode()
            self.assertIn('data:image/png;base64,', html)
        with self.assertRaises(UserError), self.cr.savepoint():
            self.release.action_print_labels()
        self.supply(20, 10)
        self.run_batch(10)
        html = Report._render_qweb_html('jakh_manufacturing.print_lot_labels', self.release._batch_lots().ids)[0].decode()
        self.assertIn('PC-10', html)
        self.assertEqual(self.release.action_print_labels()['report_name'], 'jakh_manufacturing.lot_label')


@tagged('post_install', '-at_install', 'jakh')
class TestMouldsArabic(TestMoulds):
    allow_inherited_tests_method = True
    language = 'ar_001'


@tagged('post_install', '-at_install', 'jakh')
class TestCuringArabic(TestCuring):
    allow_inherited_tests_method = True
    language = 'ar_001'


@tagged('post_install', '-at_install', 'jakh')
class TestWorkshopScreenArabic(TestWorkshopScreen):
    allow_inherited_tests_method = True
    language = 'ar_001'


@tagged('post_install', '-at_install', 'jakh')
class TestScanAddress(HttpCase):
    def test_a_label_opens_its_record_after_sign_in(self):
        place = self.env['stock.location'].search([('usage', '=', 'internal')], limit=1)
        address = '/jakh/scan/place/%s' % place.id
        # The first request builds the address table, which takes longer on a busy machine.
        self.assertIn('/web/login', self.url_open(address, allow_redirects=False, timeout=90).headers['Location'])
        # An own account: a customer's administrator never keeps the standard password.
        new_test_user(self.env, 'scan.keeper', groups='base.group_user,jakh_core.group_storekeeper', password='scan.keeper-synthetic-1')
        self.authenticate('scan.keeper', 'scan.keeper-synthetic-1')
        self.assertTrue(self.url_open(address, allow_redirects=False, timeout=90).headers['Location'].endswith('/odoo/stock.location/%s' % place.id))
        for wrong in ('/jakh/scan/place/999999999', '/jakh/scan/user/1'):
            self.assertEqual(self.url_open(wrong, allow_redirects=False, timeout=90).status_code, 404)
