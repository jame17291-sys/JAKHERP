"""Faults of people and plant found while filming the training lessons (1 January 2027)."""
from datetime import date

from odoo import Command, fields
from odoo.exceptions import AccessError
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user

from . import test_final_settlement as settlements  # the module: its own tests are not run again here
from .test_payroll_inputs import PayrollCase, YEAR, day


@tagged('post_install', '-at_install', 'jakh')
class TestFilmingFaultsPayroll(PayrollCase):
    def waiting(self, employee, kind, first):
        # Asked for by the worker: what a time off manager records for somebody is approved at once.
        self.types[kind].sudo().leave_validation_type = 'hr'
        employee.user_id = new_test_user(self.env, login='film.worker', groups='base.group_user,hr_holidays.group_hr_holidays_employee', company_id=self.company.id,
                                         company_ids=[Command.set(self.company.ids)], context={'no_reset_password': True})
        return self.env['hr.leave'].with_user(employee.user_id).with_context(tz='Asia/Dubai').create({
            'name': 'QA waiting', 'employee_id': employee.id, 'work_entry_type_id': self.types[kind].id,
            'request_date_from': first, 'request_date_to': first})

    def test_a_waiting_unpaid_leave_stops_the_payroll(self):
        worker = self.employee('Waiting')
        leave = self.waiting(worker, 'unpaid', day(5))
        self.assertIn(leave.state, ('confirm', 'validate1'))
        stops = self.review().stops
        self.assertEqual([(issue.employee, issue.record) for issue in stops if issue.record == leave], [(worker, leave)])
        leave.with_user(self.time_off).action_refuse()
        self.assertNotIn(leave, [issue.record for issue in self.review().stops])


@tagged('post_install', '-at_install', 'jakh')
class TestFilmingFaultsSettlement(PayrollCase):
    worker, settlement = settlements.TestFinalSettlement.worker, settlements.TestFinalSettlement.settlement

    def test_days_of_another_leave_type_are_named(self):
        worker = self.worker('Other leave', end=settlements.END)
        settlement = self.settlement(worker)
        self.assertFalse(settlement.other_leave)
        kind = self.env['hr.work.entry.type'].create({
            'name': 'QA legal leave', 'code': 'QAOTHER', 'requires_allocation': True, 'request_unit': 'day', 'company_id': self.company.id}
            if 'company_id' in self.env['hr.work.entry.type']._fields else
            {'name': 'QA legal leave', 'code': 'QAOTHER', 'requires_allocation': True, 'request_unit': 'day'})
        allocation = self.env['hr.leave.allocation'].with_user(self.time_off).create({
            'name': 'QA other', 'employee_id': worker.id, 'work_entry_type_id': kind.id, 'number_of_days': 30, 'date_from': date(YEAR, 1, 1)})
        if allocation.state != 'validate':
            allocation.action_approve()
        settlement.invalidate_recordset(['other_leave'])
        self.assertIn('QA legal leave', settlement.other_leave)
        self.assertIn('30', settlement.other_leave)


@tagged('post_install', '-at_install', 'jakh')
class TestFilmingFaultsRepairs(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.keeper = new_test_user(cls.env, login='film.stores', groups='jakh_core.group_storekeeper,stock.group_stock_user')
        cls.machine = cls.env['maintenance.equipment'].create({'name': 'Film loader'})
        cls.part = cls.env['product.product'].create({'name': 'Film filter', 'type': 'consu', 'is_storable': True})
        cls.request = cls.env['maintenance.request'].create({
            'name': 'Film leak', 'equipment_id': cls.machine.id, 'maintenance_type': 'corrective',
            'jakh_part_ids': [Command.create({'product_id': cls.part.id, 'quantity': 4})]})

    def test_stores_type_the_returned_quantity_on_the_request(self):
        line = self.request.jakh_part_ids
        request = self.request.with_user(self.keeper)
        self.assertFalse(request.has_access('write'))
        request.write({'jakh_part_ids': [Command.update(line.id, {'return_quantity': 1})]})
        self.assertEqual(line.return_quantity, 1)
        for values in ({'jakh_part_ids': [Command.update(line.id, {'quantity': 9})]},
                       {'jakh_part_ids': [Command.delete(line.id)]},
                       {'jakh_part_ids': [Command.create({'product_id': self.part.id, 'quantity': 1})]},
                       {'name': 'Changed'}, {'jakh_part_ids': [Command.update(line.id, {'return_quantity': 2})], 'name': 'Changed'}):
            with self.subTest(values=values), self.assertRaises(AccessError), self.cr.savepoint():
                request.write(values)
        other = self.env['maintenance.request'].create({
            'name': 'Another', 'jakh_part_ids': [Command.create({'product_id': self.part.id, 'quantity': 1})]})
        with self.assertRaises(AccessError), self.cr.savepoint():
            request.write({'jakh_part_ids': [Command.update(other.jakh_part_ids.id, {'return_quantity': 1})]})

    def test_repaired_frees_the_machine(self):
        unit = self.env['jakh.site.resource'].create({
            'name': 'Film loader', 'source_reference': 'FILM-L', 'equipment_id': self.machine.id})
        self.assertTrue(unit._jakh_booking_obstacle())
        repaired = self.env.ref('maintenance.stage_3')
        self.request.stage_id = repaired
        self.assertEqual((self.request.state, self.request.close_date), ('done', fields.Date.context_today(self.request)))
        self.assertFalse(unit._jakh_booking_obstacle())
        self.request.stage_id = self.env.ref('maintenance.stage_1')
        self.assertEqual(self.request.state, 'normal')
        self.assertTrue(unit._jakh_booking_obstacle())
