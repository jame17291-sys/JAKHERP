"""Demobilisation and final closure (1 November 2026, plan M4; design 2.3 closeout row and 2.4; owner decisions 8 and 9).
Fresh synthetic database only.

"Start demobilisation" on a mobilisation plan lists everything still on the site from the project's records: the
machines booked to it, its hire-ins, the items lent to it and its store's stock. Each line follows its record (on a
transfer, off-hire requested, gone); the return transfer takes the machines and items back to the yard; the plan's
removal items are raised; and the plan is demobilised only once the site is cleared and its demobilisation tasks are
done. Final closure of the project waits for the same: returnable items still on site, a transfer still open or a
demobilisation task still to do keep the final account from being approved. A site store is one project's own: it is
left or changed only once empty, never the plant yard's warehouse, and nothing is scrapped from it (what was wasted is
charged to the project on a material request). Lines name a labour crew only to those who read labour bookings. The
mobilisation reports (plan M6: status, assets by source and cost, demobilisation returns) read the same plans and site
records. The clock is frozen on 2 November 2026."""
from datetime import date, datetime, time, timedelta

from freezegun import freeze_time

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user
from odoo.tools.safe_eval import safe_eval


def dubai(day, hour=0):
    """A UAE wall-clock moment as the naive UTC datetime Odoo stores."""
    return datetime.combine(day, time(hour)) - timedelta(hours=4)


@freeze_time('2026-11-02 06:00:00')
@tagged('post_install', '-at_install', 'jakh')
class TestDemobilisation(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, lang=cls.env.user.lang))
        cls.company = cls.env.company
        context = {'no_reset_password': True, 'mail_create_nolog': True, 'tracking_disable': True}
        companies = {'company_id': cls.company.id, 'company_ids': [Command.set(cls.company.ids)]}
        user = lambda login, groups: new_test_user(cls.env, login='qa.demob.' + login, groups=groups, context=context, **companies)
        cls.director = user('director', 'jakh_core.group_manager')
        cls.finance = user('finance', 'jakh_core.group_finance')
        cls.controller = user('controller', 'jakh_core.group_finance')
        cls.pm = user('pm', 'jakh_core.group_project_manager')
        cls.planner = user('planner', 'jakh_core.group_planner')
        cls.plant = user('plant', 'jakh_core.group_plant')
        cls.plant_two = user('plant.two', 'jakh_core.group_plant')
        cls.buyer = user('buyer', 'jakh_core.group_procurement')
        cls.engineer = user('engineer', 'jakh_core.group_technical')
        cls.commercial = user('commercial', 'jakh_core.group_commercial')
        cls.quality = user('quality', 'jakh_core.group_quality')
        cls.calendar = cls.env['resource.calendar'].create({
            'name': 'QA demobilisation site week', 'company_id': cls.company.id,
            'attendance_ids': [Command.clear()] + [Command.create({'dayofweek': str(day), 'duration_hours': 8, 'hour_from': 0, 'hour_to': 0})
                                                   for day in range(6)]})
        Account = cls.env['account.account']
        accounts = [Command.set(cls.company.ids)]
        cls.cost = Account.create({'name': 'QA demob plant cost', 'code': 'QDM901', 'account_type': 'expense_direct_cost', 'company_ids': accounts})
        cls.recovery = Account.create({'name': 'QA demob plant recovered', 'code': 'QDM902', 'account_type': 'expense', 'company_ids': accounts})
        cls.inventory = Account.create({'name': 'QA demob inventory', 'code': 'QDM903', 'account_type': 'asset_current', 'company_ids': accounts})
        cls.receivable = Account.create({'name': 'QA demob receivables', 'code': 'QDM904', 'account_type': 'asset_receivable', 'reconcile': True,
                                         'company_ids': accounts})
        cls.income = Account.create({'name': 'QA demob revenue', 'code': 'QDM905', 'account_type': 'income', 'company_ids': accounts})
        cls.liquidity = Account.create({'name': 'QA demob bank', 'code': 'QDM906', 'account_type': 'asset_cash', 'company_ids': accounts})
        cls.journal = cls.env['account.journal'].create({'name': 'QA demob charges', 'code': 'QDMJ', 'type': 'general',
                                                         'company_id': cls.company.id})
        stock_journal = cls.env['account.journal'].create({'name': 'QA demob valuation', 'code': 'QDMV', 'type': 'general',
                                                           'company_id': cls.company.id})
        cls.sales = cls.env['account.journal'].create({'name': 'QA demob sales', 'code': 'QDMS', 'type': 'sale', 'company_id': cls.company.id,
                                                       'default_account_id': cls.income.id})
        cls.bank = cls.env['account.journal'].create({'name': 'QA demob bank', 'code': 'QDMB', 'type': 'bank', 'company_id': cls.company.id,
                                                      'default_account_id': cls.liquidity.id})
        cls.method = cls.bank.inbound_payment_method_line_ids.filtered(lambda row: row.code == 'manual')[:1]
        cls.method.payment_account_id = cls.liquidity
        plan = cls.env['account.analytic.plan'].create({'name': 'QA demob departments'})
        centre = cls.env['account.analytic.account'].create({'name': 'QA demob plant department', 'plan_id': plan.id,
                                                             'company_id': cls.company.id})
        cls.warehouse = cls.env['stock.warehouse'].search([('company_id', '=', cls.company.id)], limit=1)
        cls.yard = cls.warehouse.lot_stock_id
        cls.company.write({'resource_calendar_id': cls.calendar.id, 'tz': 'Asia/Dubai', 'jakh_budget_check': 'block',
                           'jakh_plant_month_26_days': False, 'jakh_capex_threshold': 0, 'jakh_equipment_fast_limit': 0,
                           'jakh_hire_reminder_days': 3, 'account_stock_journal_id': stock_journal.id,
                           'account_stock_valuation_id': cls.inventory.id, 'jakh_plant_analytic_account_id': centre.id,
                           'jakh_plant_yard_location_id': cls.yard.id})
        valuation = {'property_valuation': 'real_time', 'property_cost_method': 'standard',
                     'property_stock_valuation_account_id': cls.inventory.id, 'property_account_expense_categ_id': cls.cost.id}
        Category = cls.env['product.category']
        scaffold = Category.create({'name': 'QA demob scaffold', 'jakh_tracking_class': 'returnable', 'jakh_cost_type': 'equipment', **valuation})
        consumables = Category.create({'name': 'QA demob consumables', 'jakh_tracking_class': 'consumable', **valuation})
        hire = Category.create({'name': 'QA demob plant hire', 'jakh_tracking_class': 'service', 'jakh_cost_type': 'equipment'})
        Product = cls.env['product.product']
        cls.tube = Product.create({'name': 'QA demob scaffold tube', 'type': 'consu', 'is_storable': True, 'standard_price': 50,
                                   'categ_id': scaffold.id})
        cls.cement = Product.create({'name': 'QA demob cement bag', 'type': 'consu', 'is_storable': True, 'standard_price': 20,
                                     'categ_id': consumables.id})
        cls.skip_removal = Product.create({'name': 'QA demob skip removal', 'type': 'service', 'categ_id': consumables.id})
        cls.generator_hire = Product.create({'name': 'QA demob generator hire', 'type': 'service', 'categ_id': hire.id})
        cls.env['stock.quant']._update_available_quantity(cls.tube, cls.yard, 100)
        cls.supplier = cls.env['res.partner'].create({'name': 'QA demob generator hirers'})
        cls.client = cls.env['res.partner'].create({'name': 'QA demob client', 'property_account_receivable_id': cls.receivable.id})
        cls.excavators = cls.env.ref('jakh_resources.equipment_type_excavators')
        cls.generators = cls.env.ref('jakh_resources.equipment_type_generators')
        cls.digger = cls.machine('QA demob excavator')
        cls.digger_two = cls.machine('QA demob second excavator')
        rate = cls.env['jakh.equipment.rate'].with_user(cls.finance).create({'basis': 'day', 'unit_rate': 500, 'date_from': date(2026, 7, 1),
                                                                             'category_id': cls.excavators.id})
        rate.action_submit()
        rate.with_user(cls.controller).action_approve()
        cls.project = cls.site('QA demob villa', 'QA-DMB')
        cls.frame = cls.project.jakh_wbs_ids.filtered(lambda line: not line.jakh_is_prelims)
        cls.prelims = cls.project.jakh_wbs_ids.filtered('jakh_is_prelims')

    @classmethod
    def machine(cls, name):
        equipment = cls.env['maintenance.equipment'].create({'name': name, 'category_id': cls.excavators.id, 'company_id': cls.company.id})
        cls.env['jakh.site.resource'].create({
            'name': name, 'kind': 'plant', 'equipment_id': equipment.id, 'source_reference': 'QA-DMB-' + name.upper().replace(' ', '-'),
            'cost_journal_id': cls.journal.id, 'expense_account_id': cls.cost.id, 'clearing_account_id': cls.recovery.id})
        return equipment

    @classmethod
    def site(cls, name, code):
        """A project managed by the project manager, with a released frame line and a preliminaries line, and its store."""
        project = cls.env['project.project'].with_user(cls.director).create({
            'name': name, 'company_id': cls.company.id, 'privacy_visibility': 'employees', 'user_id': cls.pm.id})
        Wbs = cls.env['jakh.wbs'].with_user(cls.director)
        frame = Wbs.create({'name': name + ' frame', 'code': code + '-F', 'project_id': project.id, 'budget_amount': 900000})
        prelims = Wbs.create({'name': name + ' establishment', 'code': code + '-P', 'project_id': project.id, 'budget_amount': 900000,
                              'jakh_is_prelims': True, 'prelims_heading': 'site_establishment', 'prelims_charge_type': 'time_related'})
        (frame | prelims).action_release()
        project.with_user(cls.pm).action_jakh_create_store()
        project.with_user(cls.director).jakh_returnable_wbs_id = prelims
        return project

    # Helpers.

    def consent(self, transfer):
        """Submitted by the plant team; the projects' manager and another plant user consent."""
        transfer.with_user(self.plant).action_submit()
        if transfer.from_project_id:
            transfer.with_user(self.pm).action_release()
        if transfer.to_project_id:
            transfer.with_user(self.pm).action_accept()
        transfer.with_user(self.plant_two).action_plant_approve()
        return transfer

    def move(self, transfer, out, arrive):
        transfer.with_user(self.plant).write({'dispatched_at': out})
        transfer.with_user(self.plant).action_dispatch()
        transfer.with_user(self.plant).write({'received_at': arrive})
        transfer.with_user(self.plant).action_receive()
        return transfer

    def lend(self, project, quantity):
        """Lend scaffold tubes from the yard to ``project``, received on 1 October 2026."""
        loan = self.env['jakh.equipment.transfer'].with_user(self.plant).create({
            'to_project_id': project.id, 'planned_at': dubai(date(2026, 10, 1), 8), 'transport_mode': 'supplier',
            'line_ids': [Command.create({'product_id': self.tube.id, 'quantity': quantity})]})
        return self.move(self.consent(loan), dubai(date(2026, 10, 1), 8), dubai(date(2026, 10, 1), 12))

    def book(self, equipment, start, end, allocate=True):
        booking = self.env['jakh.resource.assignment'].with_user(self.director).create({
            'name': 'QA demob booking ' + equipment.name, 'resource_id': equipment.jakh_resource_ids.id, 'project_id': self.project.id,
            'wbs_id': self.frame.id, 'start_at': start, 'end_at': end, 'site_reference': 'QA plot'})
        if allocate:
            booking.action_approve()
        return booking

    def hire_in(self):
        """A generator hired for the project from 15 October to 30 November 2026, on hire from 15 October."""
        requisition = self.env['jakh.purchase.request'].with_user(self.pm).create({
            'name': 'QA demob generator', 'project_id': self.project.id, 'wbs_id': self.frame.id, 'required_date': date(2026, 10, 15),
            'material_plan_reference': 'QA power plan', 'supplier_id': self.supplier.id,
            'line_ids': [Command.create({'name': 'QA 100 kVA generator', 'product_id': self.generator_hire.id,
                                         'uom_id': self.generator_hire.uom_id.id, 'jakh_acquisition': 'hire', 'hire_units': 1,
                                         'hire_from': date(2026, 10, 15), 'hire_to': date(2026, 11, 30), 'hire_rate_basis': 'day'})]})
        for line in requisition.line_ids:
            self.env['jakh.purchase.request.cost'].with_user(self.buyer).create({'line_id': line.id, 'unit_price': 200})
        requisition.with_user(self.buyer).action_submit()
        requisition.with_user(self.director).action_approve()
        requisition.with_user(self.buyer).action_release()
        requisition.sudo().purchase_order_id.with_user(self.buyer).button_confirm()
        hire = requisition.sudo().purchase_order_id.order_line.jakh_hire_order_id
        hire.with_user(self.plant).write({'on_hire_at': dubai(date(2026, 10, 15), 8), 'equipment_category_id': self.generators.id})
        hire.with_user(self.plant).action_on_hire()
        return hire

    def plan(self, project, tasks=('QA site handed back',), removal=False):
        """An approved mobilisation plan of ``project`` with demobilisation tasks, and removal items when asked."""
        plan = self.env['jakh.mobilisation.plan'].with_user(self.pm).create({
            'project_id': project.id, 'mobilisation_date': date(2026, 10, 1), 'duration_months': 6,
            'wbs_id': project.jakh_wbs_ids.filtered('jakh_is_prelims').id})
        for name in tasks:
            self.env['jakh.mobilisation.task'].with_user(self.pm).create({'plan_id': plan.id, 'stage': 'demobilisation', 'name': name})
        if removal:
            for name, product in (('QA skip taken away', self.skip_removal), ('QA transport back to the yard', False)):
                self.env['jakh.mobilisation.item'].with_user(self.pm).create({
                    'plan_id': plan.id, 'name': name, 'product_id': product.id if product else False, 'charge_type': 'removal',
                    'prelims_heading': 'site_establishment', 'wbs_id': plan.wbs_id.id, 'unit_cost': 900})
        plan.action_submit()
        plan.with_user(self.director).action_approve()
        return plan

    def lines(self, plan):
        lines = plan.sudo().demob_line_ids
        lines.invalidate_recordset()
        return {(line.kind, line.name): line for line in lines}

    def route(self, record):
        return self.env['jakh.approval.request'].sudo().search([('res_model', '=', record._name), ('res_id', '=', record.id)],
                                                                order='id desc', limit=1)

    # Tests.

    def test_start_demobilisation_lists_every_open_item(self):
        self.lend(self.project, 40)
        store = self.project.jakh_warehouse_id.lot_stock_id
        self.env['stock.quant']._update_available_quantity(self.cement, store, 25)
        digger = self.book(self.digger, dubai(date(2026, 10, 1), 7), dubai(date(2027, 3, 31), 18))
        draft = self.book(self.digger_two, dubai(date(2026, 12, 1), 7), dubai(date(2027, 1, 31), 18), allocate=False)
        hire = self.hire_in()
        unit = hire.sudo().resource_ids
        self.assertEqual(len(unit), 1)
        plan = self.plan(self.project, removal=True)
        # Demobilisation starts from a plan whose requests are raised: the project's manager or a Director starts it.
        with self.assertRaisesRegex(UserError, (
            'قيد التعبئة أو مكتملة التعبئة'
            if self.env.lang == 'ar_001' else
            'mobilising or mobilised')), self.cr.savepoint():
            plan.action_start_demobilisation()
        plan.action_create_requests()
        self.assertEqual(plan.state, 'mobilising')
        with self.assertRaises(AccessError), self.cr.savepoint():
            plan.with_user(self.planner).action_start_demobilisation()
        plan.action_start_demobilisation()
        self.assertEqual((plan.state, plan.demobilisation_started_by), ('demobilising', self.pm))
        lines = self.lines(plan)
        # Every machine booked, the hire-in, the items lent and the store's stock; the hired unit's booking goes with its hire-in.
        self.assertEqual(set(lines), {('booking', self.digger.jakh_resource_ids.display_name),
                                      ('booking', self.digger_two.jakh_resource_ids.display_name),
                                      ('hire', '%s · %s' % (hire.name, self.generator_hire.display_name)),
                                      ('returnable', self.tube.display_name), ('stock', self.cement.display_name)})
        self.assertNotIn(unit, plan.sudo().demob_line_ids.assignment_id.resource_id)
        self.assertEqual({line.status for line in lines.values()}, {'open'})
        tubes = lines['returnable', self.tube.display_name]
        self.assertEqual((tubes.quantity, tubes.remaining_quantity, tubes.status_detail), (40, 40, ('40 الوحدات في الموقع' if self.env.lang == 'ar_001' else '40 Units on site')))
        self.assertEqual(lines['stock', self.cement.display_name].status_detail, (
            '25 الوحدات في مخزن الموقع'
            if self.env.lang == 'ar_001' else
            '25 Units in the site store'))
        self.assertEqual(lines['booking', self.digger.jakh_resource_ids.display_name].sudo().assignment_id, digger)
        # Removal items are raised now: the skip's removal on a draft requisition needed today; the transport, which
        # names no product, is left to procurement or the return transfer's haulage, as the plan's history says.
        skip = plan.item_ids.filtered(lambda item: item.name == 'QA skip taken away')
        requisition = skip.sudo().purchase_line_id.request_id
        self.assertEqual((requisition.state, requisition.required_date, skip.status), ('draft', date(2026, 11, 2), 'requested'))
        self.assertIn((
            'لم يُحدد منتج لـ QA transport back to the yard'
            if self.env.lang == 'ar_001' else
            'No product is named for QA transport back to the yard'), ' '.join(plan.message_ids.mapped('body')))
        # Checking again lists nothing twice; the site is not cleared.
        plan.action_refresh_demobilisation()
        self.assertEqual(len(plan.sudo().demob_line_ids), 5)
        with self.assertRaisesRegex(UserError, (
            'لم يُخلَ الموقع بعد: مخزن الموقع: 25 الوحدات'
            if self.env.lang == 'ar_001' else
            'The site is not cleared yet: Site store: 25 Units')), self.cr.savepoint():
            plan.action_mark_demobilised()
        # The return transfer takes the excavator and the tubes back to the yard; the draft booking and the hired unit stay.
        with self.assertRaises(AccessError), self.cr.savepoint():
            plan.with_user(self.planner).action_prepare_return_transfer()
        transfer = self.env['jakh.equipment.transfer'].browse(plan.with_user(self.plant).action_prepare_return_transfer()['res_id'])
        self.assertEqual((transfer.from_project_id, transfer.to_project_id, transfer.state, transfer.transport_charge_to),
                         (self.project, self.env['project.project'], 'draft', 'releasing'))
        self.assertEqual(transfer.line_ids.equipment_id, self.digger)
        items = transfer.line_ids.filtered('product_id')
        self.assertEqual((items.product_id, items.quantity), (self.tube, 40))
        with self.assertRaisesRegex(UserError, ('لا توجد آلة أو مادة' if self.env.lang == 'ar_001' else 'No machine or item')), self.cr.savepoint():
            plan.with_user(self.plant).action_prepare_return_transfer()
        lines = self.lines(plan)
        self.assertEqual((lines['returnable', self.tube.display_name].status, lines['returnable', self.tube.display_name].transfer_id),
                         ('under_way', transfer))
        self.assertEqual(lines['booking', self.digger.jakh_resource_ids.display_name].status, 'under_way')
        transfer.with_user(self.plant).write({'transport_mode': 'supplier'})
        self.move(self.consent(transfer), dubai(date(2026, 11, 2), 8), dubai(date(2026, 11, 2), 9))
        lines = self.lines(plan)
        self.assertEqual(lines['booking', self.digger.jakh_resource_ids.display_name].status, 'done', 'Dispatch ends and completes its booking')
        self.assertEqual(digger.state, 'completed')
        self.assertEqual((lines['returnable', self.tube.display_name].status, lines['returnable', self.tube.display_name].status_detail),
                         ('done', ('لم يبقَ شيء في الموقع' if self.env.lang == 'ar_001' else 'Nothing left on the site')))
        # The plant team off-hires the generator and records its collection; Finance closes it.
        self.assertEqual(lines['hire', '%s · %s' % (hire.name, self.generator_hire.display_name)].status, 'open')
        hire.with_user(self.plant).write({'off_hire_at': dubai(date(2026, 11, 1), 8), 'off_hire_reference': 'QA-OFF-7'})
        hire.with_user(self.plant).action_request_off_hire()
        hire.with_user(self.plant).write({'collected_at': dubai(date(2026, 11, 1), 12)})
        hire.with_user(self.plant).action_collect()
        lines = self.lines(plan)
        self.assertEqual(lines['hire', '%s · %s' % (hire.name, self.generator_hire.display_name)].status, 'under_way')
        hire.with_user(self.finance).write({'close_reason': 'QA supplier waived the October days'})
        hire.with_user(self.finance).action_close()
        draft.with_user(self.director).action_cancel()
        # Stores move the cement to the yard.
        self.env['stock.quant']._update_available_quantity(self.cement, store, -25)
        self.env['stock.quant']._update_available_quantity(self.cement, self.yard, 25)
        lines = self.lines(plan)
        self.assertEqual({line.status for line in lines.values()}, {'done'})
        # The demobilisation task and the removal requisition are still to do.
        with self.assertRaisesRegex(UserError, (
            'مهمة تسريح في %s: QA site handed back'
            if self.env.lang == 'ar_001' else
            'Demobilisation task of %s: QA site handed back') % plan.name), self.cr.savepoint():
            plan.action_mark_demobilised()
        plan.task_ids.with_user(self.pm).action_mark_done()
        with self.assertRaisesRegex(UserError, (
            'بنود إزالة لم تُنفّذ بعد: QA skip taken away'
            if self.env.lang == 'ar_001' else
            'Removal items not fulfilled yet: QA skip taken away')), self.cr.savepoint():
            plan.action_mark_demobilised()
        requisition.with_user(self.director).action_cancel()
        with self.assertRaises(AccessError), self.cr.savepoint():
            plan.with_user(self.planner).action_mark_demobilised()
        plan.action_mark_demobilised()
        self.assertEqual((plan.state, plan.demobilised_by), ('demobilised', self.pm))
        # Its lines are listed by the plan only.
        with self.assertRaises(AccessError), self.cr.savepoint():
            plan.sudo().demob_line_ids[:1].with_user(self.director).write({'quantity': 1})
        with self.assertRaises(AccessError), self.cr.savepoint():
            self.env['jakh.demobilisation.line'].with_user(self.director).create({'plan_id': plan.id, 'kind': 'stock'})
        self.assertTrue(plan.with_user(self.plant).demob_line_ids)
        self.assertTrue(self.env['jakh.audit.event'].search_count([('resource_model', '=', plan._name), ('resource_id', '=', plan.id),
                                                                   ('operation', '=', 'mobilisation_plan.demobilisation')]))

    def test_final_closure_waits_for_returnable_items_on_site(self):
        project = self.site('QA demob closing site', 'QA-DMC')
        frame = project.jakh_wbs_ids.filtered(lambda line: not line.jakh_is_prelims)
        contract = self.env['jakh.project.contract'].with_user(self.director).create({
            'name': 'QA demob closing contract', 'project_id': project.id, 'partner_id': self.client.id, 'journal_id': self.sales.id,
            'income_account_id': self.income.id,
            'line_ids': [Command.create({'name': 'Complete scope', 'code': 'QA-DMC-BOQ', 'wbs_id': frame.id, 'quantity': 10,
                                         'unit_price': 100, 'uom_id': self.env.ref('uom.product_uom_unit').id})]})
        contract.action_activate()
        certificate = self.env['jakh.payment.certificate'].with_user(self.director).create({'name': 'QA final certificate',
                                                                                            'contract_id': contract.id})
        certificate.action_prepare_lines()
        certificate.line_ids.write({'cumulative_quantity': 10})
        certificate.action_submit()
        certificate.action_approve()
        certificate.action_create_invoice()
        certificate.invoice_id.action_post()
        wizard = self.env['account.payment.register'].with_user(self.director).with_context(
            active_model='account.move', active_ids=certificate.invoice_id.ids).create({
                'journal_id': self.bank.id, 'payment_method_line_id': self.method.id, 'payment_date': fields.Date.today()})
        wizard._create_payments()
        self.lend(project, 30)
        plan = self.plan(project)
        final = self.env['jakh.project.final.account'].with_user(self.director).create({
            'name': 'QA demob final account', 'contract_id': contract.id, 'reason': 'QA scope complete and settled.'})
        final.action_submit()
        # Returnable items still on site keep the project from closing, and so does the demobilisation task still to do.
        left = project._jakh_open_on_site()
        self.assertEqual([item['kind'] for item in left], ['returnable', 'task'])
        with self.assertRaisesRegex(UserError, (
            'أخلِ الموقع قبل الإغلاق النهائي: المواد القابلة للإرجاع في الموقع: 30 الوحدات من QA demob scaffold tube; مهمة تسريح في %s: QA site handed back'
            if self.env.lang == 'ar_001' else
            'Clear the site before final closure: Returnable items on site: 30 Units of QA demob scaffold tube; Demobilisation task of %s: QA site handed back') % plan.name), self.cr.savepoint():
            final.action_approve()
        back = self.env['jakh.equipment.transfer'].with_user(self.plant).create({
            'from_project_id': project.id, 'planned_at': dubai(date(2026, 11, 2), 8), 'transport_mode': 'supplier',
            'line_ids': [Command.create({'product_id': self.tube.id, 'quantity': 30})]})
        self.consent(back)
        back.with_user(self.plant).write({'dispatched_at': dubai(date(2026, 11, 2), 8)})
        back.with_user(self.plant).action_dispatch()
        plan.task_ids.with_user(self.pm).action_mark_done()
        # In transit, the items are off the site but the transfer is still open.
        with self.assertRaisesRegex(UserError, (
            'أخلِ الموقع قبل الإغلاق النهائي: النقل %s: قيد النقل'
            if self.env.lang == 'ar_001' else
            'Clear the site before final closure: Transfer %s: In transit') % back.name), self.cr.savepoint():
            final.action_approve()
        back.with_user(self.plant).write({'received_at': dubai(date(2026, 11, 2), 9)})
        back.with_user(self.plant).action_receive()
        self.assertFalse(project._jakh_open_on_site())
        final.action_approve()
        final.action_close()
        self.assertEqual((final.state, contract.state), ('closed', 'closed'))
        self.assertTrue(project.jakh_workflow_closed)

    def test_store_stock_and_allocated_bookings_are_named_at_closure(self):
        store = self.project.jakh_warehouse_id.lot_stock_id
        self.env['stock.quant']._update_available_quantity(self.cement, store, 12)
        booking = self.book(self.digger, dubai(date(2026, 10, 1), 7), dubai(date(2027, 3, 31), 18))
        hire = self.hire_in()
        left = self.project._jakh_open_on_site()
        self.assertEqual([item['kind'] for item in left], ['stock', 'booking', 'hire'])
        self.assertEqual(left[0]['label'], (
            'مخزن الموقع: 12 الوحدات من QA demob cement bag'
            if self.env.lang == 'ar_001' else
            'Site store: 12 Units of QA demob cement bag'))
        self.assertEqual(left[1]['record'], booking)
        self.assertIn((
            'موزع، ينتهي في 2027-03-31 18:00'
            if self.env.lang == 'ar_001' else
            'Allocated, ending 2027-03-31 18:00'), left[1]['label'])
        self.assertEqual(left[2]['label'], (
            'الاستئجار الخارجي %s من QA demob generator hirers: قيد الاستئجار'
            if self.env.lang == 'ar_001' else
            'Hire-in %s of QA demob generator hirers: On hire') % hire.name)
        # Items lent to the project are not store stock: the store's own stock and its returnable items are told apart.
        self.lend(self.project, 5)
        kinds = [item['kind'] for item in self.project._jakh_open_on_site()]
        self.assertEqual(kinds, ['stock', 'returnable', 'booking', 'hire'])

    def test_a_site_store_is_one_projects_own(self):
        store = self.project.jakh_warehouse_id
        Quant = self.env['stock.quant']
        Quant._update_available_quantity(self.cement, store.lot_stock_id, 25)
        # Its project does not leave it, or move to another store, while it holds stock: that stock would be left behind.
        empty = self.env['stock.warehouse'].create({'name': 'QA demob empty store', 'code': 'QDME', 'company_id': self.company.id})
        for value in (False, empty.id):
            with self.subTest(store=value), self.assertRaisesRegex(UserError, ('يحوي مخزونًا' if self.env.lang == 'ar_001' else 'still holds stock')), self.cr.savepoint():
                self.project.with_user(self.director).write({'jakh_warehouse_id': value})
        # Another project never takes it, and no site store is the plant yard's warehouse, nor the yard in a site store.
        other = self.env['project.project'].with_user(self.director).create({
            'name': 'QA demob neighbour', 'company_id': self.company.id, 'privacy_visibility': 'employees', 'user_id': self.pm.id})
        with self.assertRaisesRegex(ValidationError, (
            'لكل مشروع مخزن موقعه الخاص'
            if self.env.lang == 'ar_001' else
            'each project has its own site store')), self.cr.savepoint():
            other.with_user(self.director).write({'jakh_warehouse_id': store.id})
        with self.assertRaisesRegex(ValidationError, ('ساحة المعدات' if self.env.lang == 'ar_001' else 'holds the plant yard')), self.cr.savepoint():
            other.with_user(self.director).write({'jakh_warehouse_id': self.warehouse.id})
        with self.assertRaisesRegex(ValidationError, ('خارج مخازن مواقع المشاريع' if self.env.lang == 'ar_001' else 'outside every project')), self.cr.savepoint():
            self.company.write({'jakh_plant_yard_location_id': store.lot_stock_id.id})
        # Nothing is scrapped from it, nor from the items lent to the project: the project would never carry that cost.
        for location in (store.lot_stock_id, self.project.jakh_returnable_location_id):
            scrap = self.env['stock.move'].create({
                'product_id': self.cement.id, 'product_uom_qty': 5, 'uom_id': self.cement.uom_id.id, 'company_id': self.company.id,
                'location_id': location.id, 'location_dest_id': self.company.scrap_location_id.id})
            with self.subTest(location=location.name), self.assertRaisesRegex(UserError, 'لا يُتلف' if self.env.lang == 'ar_001' else 'not scrapped|Nothing is scrapped'), \
                    self.cr.savepoint():
                scrap._action_scrap()
        # What was wasted is charged to the project on a material request, from its demobilisation line.
        plan = self.plan(self.project)
        plan.action_create_requests()
        plan.action_start_demobilisation()
        line = self.lines(plan)['stock', self.cement.display_name]
        with self.assertRaises(AccessError), self.cr.savepoint():
            line.with_user(self.plant).action_charge_to_project()
        context = line.with_user(self.pm).action_charge_to_project()['context']
        self.assertEqual((context['default_project_id'], context['default_product_id'], context['default_quantity'],
                          context['default_source_location_id']), (self.project.id, self.cement.id, 25, store.lot_stock_id.id))
        consumption = self.env['stock.location'].create({'name': 'QA demob wasted on site', 'usage': 'inventory', 'company_id': self.company.id})
        demand = self.env['jakh.material.request'].with_user(self.pm).with_context(context).create({
            'wbs_id': self.prelims.id, 'consumption_location_id': consumption.id})
        self.assertEqual((demand.project_id, demand.product_id, demand.quantity, demand.source_location_id, demand.state),
                         (self.project, self.cement, 25, store.lot_stock_id, 'draft'))
        # An older store two projects share: items lent to one are never the other's store stock, and either may leave it.
        self.env.cr.execute('UPDATE project_project SET jakh_warehouse_id = %s WHERE id = %s', [store.id, other.id])
        other.invalidate_recordset(['jakh_warehouse_id'])
        Quant._update_available_quantity(self.tube, other._jakh_returnable_location(), 6)
        self.assertEqual([item['label'] for item in self.project._jakh_open_on_site() if item['kind'] in ('stock', 'returnable')],
                         [(
            'مخزن الموقع: 25 الوحدات من QA demob cement bag'
            if self.env.lang == 'ar_001' else
            'Site store: 25 Units of QA demob cement bag')])
        self.assertEqual([(item['kind'], item['quantity']) for item in other._jakh_open_on_site()], [('stock', 25), ('returnable', 6)])
        other.with_user(self.director).write({'jakh_warehouse_id': False})
        self.assertFalse(other.jakh_warehouse_id)
        # Once empty, the project may move to another store.
        Quant._update_available_quantity(self.cement, store.lot_stock_id, -25)
        self.project.with_user(self.director).write({'jakh_warehouse_id': empty.id})
        self.assertEqual(self.project.jakh_warehouse_id, empty)

    def test_labour_crews_are_named_only_to_their_readers(self):
        crew = self.env['jakh.site.resource'].create({'name': 'QA demob shuttering crew', 'kind': 'labour', 'source_reference': 'QA-DMB-CREW'})
        crew_booking = self.env['jakh.resource.assignment'].with_user(self.director).create({
            'name': 'QA demob crew booking', 'resource_id': crew.id, 'project_id': self.project.id, 'wbs_id': self.frame.id,
            'start_at': dubai(date(2026, 10, 1), 7), 'end_at': dubai(date(2026, 12, 31), 18), 'site_reference': 'QA plot'})
        crew_booking.action_approve()
        self.book(self.digger, dubai(date(2026, 10, 1), 7), dubai(date(2027, 3, 31), 18))
        self.env['stock.quant']._update_available_quantity(self.cement, self.project.jakh_warehouse_id.lot_stock_id, 4)
        plan = self.plan(self.project)
        plan.action_create_requests()
        plan.action_start_demobilisation()
        lines = plan.sudo().demob_line_ids
        crew_line = lines.filtered(lambda line: line.sudo().assignment_id == crew_booking)
        self.assertTrue(crew_line.labour)
        Line = self.env['jakh.demobilisation.line']
        visible = lambda user: Line.with_user(user).search([('plan_id', '=', plan.id)])
        self.assertEqual(visible(self.pm), lines)
        self.assertEqual(visible(self.director), lines)
        # The plant team reads plant bookings only; commercial staff and Quality / HSE read no booking: items and stock only.
        self.assertEqual(visible(self.plant), lines - crew_line)
        for user in (self.commercial, self.quality):
            with self.subTest(user=user.login):
                self.assertEqual(visible(user), lines.filtered(lambda line: line.kind in ('returnable', 'stock')))
                self.assertTrue(plan.with_user(user).demob_line_ids)
        with self.assertRaises(AccessError), self.cr.savepoint():
            crew_line.with_user(self.plant).action_open()
        self.assertNotIn(crew.display_name, plan.with_user(self.plant).demob_line_ids.mapped('name'))

    def test_the_return_transfer_lists_each_machine_once_in_the_plans_company(self):
        # The excavator is booked to the project twice, back to back.
        first = self.book(self.digger, dubai(date(2026, 10, 1), 7), dubai(date(2026, 12, 31), 18))
        second = self.book(self.digger, dubai(date(2027, 1, 1), 7), dubai(date(2027, 3, 31), 18))
        plan = self.plan(self.project)
        plan.action_create_requests()
        plan.action_start_demobilisation()
        self.assertEqual(plan.sudo().demob_line_ids.assignment_id, first | second)
        # A Director working in another company prepares it: the transfer is the plan's company's, the machine listed once.
        sister = self.env['res.company'].create({'name': 'QA demob sister company'})
        self.director.write({'company_ids': [Command.link(sister.id)]})
        action = plan.with_user(self.director).with_context(allowed_company_ids=[sister.id, self.company.id],
                                                             default_company_id=sister.id).action_prepare_return_transfer()
        transfer = self.env['jakh.equipment.transfer'].browse(action['res_id'])
        self.assertEqual((transfer.company_id, transfer.line_ids.equipment_id, len(transfer.line_ids)), (self.company, self.digger, 1))
        transfer.with_user(self.plant).write({'transport_mode': 'supplier'})
        transfer.with_user(self.plant).action_submit()
        self.assertEqual(transfer.state, 'submitted')

    def test_removal_machines_are_requested_at_demobilisation(self):
        plan = self.env['jakh.mobilisation.plan'].with_user(self.pm).create({
            'project_id': self.project.id, 'mobilisation_date': date(2026, 10, 1), 'duration_months': 6, 'wbs_id': self.prelims.id})
        low_bed = self.env['jakh.mobilisation.item'].with_user(self.pm).create({
            'plan_id': plan.id, 'name': 'QA low-bed taking the cabins away', 'charge_type': 'removal', 'quantity': 1,
            'equipment_category_id': self.env.ref('jakh_resources.equipment_type_low_beds').id, 'prelims_heading': 'site_establishment',
            'wbs_id': self.prelims.id, 'unit_cost': 900})
        self.assertEqual(low_bed.kind, 'machine')
        plan.action_submit()
        plan.with_user(self.director).action_approve()
        plan.action_create_requests()
        self.assertEqual(low_bed.status, 'later')
        self.assertFalse(low_bed.sudo().request_line_id)
        plan.action_start_demobilisation()
        # One equipment request from demobilisation day for a month, submitted with its need approved on the plan.
        line = low_bed.sudo().request_line_id
        request = line.request_id
        self.assertEqual((request.origin, request.mobilisation_plan_id, request.state, request.required_date),
                         ('mobilisation', plan, 'submitted', date(2026, 11, 2)))
        self.assertEqual((line.equipment_category_id, line.date_from, line.date_to, line.wbs_id),
                         (self.env.ref('jakh_resources.equipment_type_low_beds'), date(2026, 11, 2), date(2026, 12, 1), self.prelims))
        self.assertIn((
            'التسريح وإخلاء الموقع لخطة'
            if self.env.lang == 'ar_001' else
            'Demobilisation of mobilisation plan'), request.reason)
        # Its progress is read anew (a computed field without dependencies keeps its value within one transaction).
        low_bed.invalidate_recordset(['status'])
        self.assertEqual(low_bed.status, 'requested')
        route = self.route(request)
        self.assertEqual(route.decision_ids.filtered(lambda decision: decision.decision == 'skipped').step_name, ('مراجعة مدير المشروع' if self.env.lang == 'ar_001' else 'Project manager review'))
        self.assertEqual(route.step_id.name, ('تحديد مصادر الآليات' if self.env.lang == 'ar_001' else 'Plant sourcing'))
        self.assertTrue(request._jakh_need_reviewed())
        # It waits: the plan is not demobilised until it is fulfilled or cancelled.
        with self.assertRaisesRegex(UserError, (
            'بنود إزالة لم تُنفّذ بعد: QA low-bed taking the cabins away'
            if self.env.lang == 'ar_001' else
            'Removal items not fulfilled yet: QA low-bed taking the cabins away')), self.cr.savepoint():
            plan.action_mark_demobilised()

    def test_mobilisation_reports_follow_the_plan_and_the_site(self):
        """Plan M6: Mobilisation status (M01), Mobilisation assets by source and cost (M02) and Demobilisation returns,
        off-hire and write-offs (M04) read the plan and the site's own records, and reach the people they are for."""
        self.lend(self.project, 40)
        hire = self.hire_in()
        plan = self.env['jakh.mobilisation.plan'].with_user(self.pm).create({
            'project_id': self.project.id, 'mobilisation_date': date(2026, 10, 1), 'duration_months': 6, 'wbs_id': self.prelims.id})
        Item = self.env['jakh.mobilisation.item'].with_user(self.pm)
        common = {'plan_id': plan.id, 'prelims_heading': 'site_establishment', 'wbs_id': self.prelims.id}
        excavator = Item.create({**common, 'name': 'QA excavator', 'equipment_category_id': self.excavators.id, 'unit_cost': 1000})
        cement = Item.create({**common, 'name': 'QA cement', 'product_id': self.cement.id, 'quantity': 10, 'charge_type': 'fixed',
                              'unit_cost': 20})
        skip = Item.create({**common, 'name': 'QA skip taken away', 'product_id': self.skip_removal.id, 'charge_type': 'removal',
                            'unit_cost': 900})
        self.env['jakh.mobilisation.task'].with_user(self.pm).create({'plan_id': plan.id, 'stage': 'pre_mobilisation', 'name': 'QA permit'})
        plan.action_submit()
        plan.with_user(self.director).action_approve()
        # M01: where the plan stands, with its tasks to do and the items not fulfilled (the removal item waits).
        status = self.env.ref('jakh_workflow.action_mobilisation_status')
        Plan = self.env['jakh.mobilisation.plan'].with_user(self.pm)
        self.assertIn(plan, Plan.search(safe_eval(status.domain)))
        self.assertEqual((plan.task_open_count, plan.item_open_count), (1, 2))
        self.assertTrue(Plan.get_views([(self.ref('jakh_workflow.mobilisation_status_kanban'), 'kanban')])['views']['kanban']['arch'])
        plan.action_create_requests()
        # M02: each item, where it comes from and its estimated internal cost, which adds up to the plan's.
        Asset = self.env['jakh.mobilisation.asset'].with_user(self.pm)
        rows = {row.item_id: row for row in Asset.search([('plan_id', '=', plan.id)])}
        self.assertEqual(set(rows), {excavator, cement, skip})
        self.assertEqual((rows[excavator].kind, rows[excavator].source, rows[excavator].status), ('machine', 'not_sourced', 'requested'))
        self.assertEqual((rows[cement].kind, rows[cement].source, rows[cement].status), ('purchase', 'site_purchase', 'requested'))
        self.assertEqual((rows[skip].charge_type, rows[skip].status), ('removal', 'later'))
        self.assertEqual([rows[item].estimated_cost for item in (excavator, cement, skip)], [6000, 200, 900])
        self.assertEqual(sum(row.estimated_cost for row in rows.values()), plan.estimated_cost)
        (excavator | cement | skip).invalidate_recordset(['status', 'chosen_source'])
        self.assertEqual([rows[item].status for item in (excavator, cement, skip)], [item.status for item in (excavator, cement, skip)])
        # The plant team reads what comes from where, never its cost (decision 2).
        plant_rows = self.env['jakh.mobilisation.asset'].with_user(self.plant).search([('plan_id', '=', plan.id)])
        self.assertEqual(len(plant_rows), 3)
        self.assertNotIn('estimated_cost', self.env['jakh.mobilisation.asset'].with_user(self.plant).fields_get())
        # M04: off hire before demobilisation, two tubes lost, and thirty back to the yard once demobilisation started.
        hire.with_user(self.plant).write({'off_hire_at': dubai(date(2026, 11, 1), 8), 'off_hire_reference': 'QA-OFF-9'})
        hire.with_user(self.plant).action_request_off_hire()
        writeoff = self.env['jakh.returnable.writeoff'].with_user(self.plant).create({
            'project_id': self.project.id, 'wbs_id': self.prelims.id, 'product_id': self.tube.id, 'quantity': 2, 'kind': 'lost',
            'reason': 'QA tubes missing at the stock count'})
        writeoff.action_submit()
        plan.action_start_demobilisation()
        back = self.consent(self.env['jakh.equipment.transfer'].with_user(self.plant).create({
            'from_project_id': self.project.id, 'planned_at': fields.Datetime.now(), 'transport_mode': 'supplier',
            'line_ids': [Command.create({'product_id': self.tube.id, 'quantity': 30})]}))
        back.with_user(self.plant).action_dispatch()
        back.with_user(self.plant).action_receive()
        Returns = self.env['jakh.demobilisation.return'].with_user(self.pm)
        rows = {row.kind: row for row in Returns.search([('project_id', '=', self.project.id)])}
        self.assertEqual(set(rows), {'transfer', 'off_hire', 'lost'}, 'The tubes lent to the site arrived; they did not leave it')
        self.assertEqual((rows['transfer'].product_id, rows['transfer'].quantity, rows['transfer'].status, rows['transfer'].transfer_id),
                         (self.tube, 30, 'received', back))
        self.assertFalse(rows['transfer'].destination_project_id, 'Back to the plant yard')
        self.assertEqual((rows['transfer'].plan_id, rows['transfer'].at_demobilisation), (plan, True))
        self.assertEqual((rows['off_hire'].hire_order_id, rows['off_hire'].partner_id, rows['off_hire'].status, rows['off_hire'].quantity),
                         (hire, self.supplier, 'off_hire_requested', 1))
        self.assertEqual((rows['off_hire'].date, rows['off_hire'].at_demobilisation), (date(2026, 11, 1), False))
        self.assertEqual((rows['lost'].writeoff_id, rows['lost'].quantity, rows['lost'].status), (writeoff, 2, 'to_approve'))
        # Stores read it (quantities only); commercial staff do not.
        store = new_test_user(self.env, login='qa.demob.store', groups='jakh_core.group_storekeeper',
                              context={'no_reset_password': True, 'mail_create_nolog': True})
        self.assertEqual(len(self.env['jakh.demobilisation.return'].with_user(store).search([('project_id', '=', self.project.id)])), 3)
        with self.assertRaises(AccessError), self.cr.savepoint():
            self.env['jakh.demobilisation.return'].with_user(self.commercial).search([])
        # The three reports are live in the catalogue, in Projects & Budgets › Mobilisation, and reach their audiences.
        for code, menu in (('M01', 'menu_mobilisation_status'), ('M02', 'menu_mobilisation_assets'), ('M04', 'menu_demobilisation_returns')):
            entry = self.env['jakh.report.catalogue'].search([('code', '=', code)])
            self.assertEqual((entry.status, entry.home_menu_id), ('standard', self.env.ref('jakh_workflow.' + menu)))
            self.assertEqual(entry.home_menu_id.parent_id, self.env.ref('jakh_workflow.menu_mobilisation'))
        administrator = new_test_user(self.env, login='qa.demob.administrator', groups='base.group_system',
                                      context={'no_reset_password': True, 'mail_create_nolog': True})

        def hub(code):
            preset = self.env['jakh.access.preset'].search([('code', '=', code)], limit=1)
            login = 'qa.demob.hub.' + code
            wizard = self.env['jakh.access.setup'].with_user(administrator).create({
                'preset_id': preset.id, 'company_ids': [Command.set(self.company.ids)], 'company_id': self.company.id, 'name': login,
                'login': login, 'project_scope': 'company', 'designation': code, 'lang': 'en_US', 'reason': 'Synthetic report acceptance'})
            wizard.action_preview()
            wizard.action_apply()
            person = wizard.target_user_id or self.env['res.users'].search([('login', '=', login)], limit=1)
            return {entry['code'] for section in self.env['jakh.report.catalogue'].with_user(person).get_catalogue()
                    for entry in section['entries']}
        self.assertLessEqual({'M01', 'M02', 'M04'}, hub('project_manager'))
        self.assertLessEqual({'M01', 'M02', 'M04'}, hub('plant_manager'))
        storekeeper = hub('storekeeper')
        self.assertIn('M04', storekeeper)
        self.assertFalse({'M01', 'M02', 'M03'} & storekeeper)

    def test_site_stock_sent_to_yard_is_in_demobilisation_returns(self):
        source = self.project.jakh_warehouse_id.lot_stock_id
        yard = self.env['stock.warehouse'].search([
            ('company_id', '=', self.company.id), ('id', '!=', self.project.jakh_warehouse_id.id),
        ], order='id', limit=1)
        self.assertTrue(yard, 'The test requires a separate yard in the project company')
        destination = yard.lot_stock_id
        move = self.env['stock.move'].create({
            'product_id': self.cement.id, 'product_uom_qty': 3, 'uom_id': self.cement.uom_id.id,
            'location_id': source.id, 'location_dest_id': destination.id, 'company_id': self.company.id})
        move._action_confirm()
        move.write({'quantity': 3, 'picked': True})
        move._action_done()
        rows = self.env['jakh.demobilisation.return'].with_user(self.pm).search([
            ('project_id', '=', self.project.id), ('kind', '=', 'store_transfer'), ('product_id', '=', self.cement.id)])
        self.assertEqual(sum(rows.mapped('quantity')), 3)
        self.assertTrue(all(row.status == 'received' for row in rows))
