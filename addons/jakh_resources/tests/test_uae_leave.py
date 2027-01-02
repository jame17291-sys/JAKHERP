"""UAE private-sector leave types (R44, 18 November 2026).

Federal Decree-Law No. 33 of 2021 (articles 29 to 33) and the UAE Government portal for Hajj and Umrah: the types and
their English/Arabic names, the annual leave accrual plans, the sick-leave pay stages, product data that only adds
(never renames or remaps a database's own types) and the demo phase's helpers (scripts/demo_r44_leave.py) on
synthetic records. Fresh synthetic database only.
"""
import os
from datetime import date
import importlib
from pathlib import Path
import sys
from xml.etree import ElementTree

from freezegun import freeze_time

from odoo.exceptions import ValidationError
from odoo.modules.module import get_module_path
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user
from odoo.tools.convert import convert_file
from odoo.tools.translate import PoFileReader

from ..models.time_off import service_year_start, sick_leave_stages

# Native tests run from the clean runtime, which has no scripts/ folder: native_staging.py names the
# repository's scripts in JAKH_SOURCE_SCRIPTS; a source checkout still finds them beside addons/.
SCRIPTS = Path(os.environ.get('JAKH_SOURCE_SCRIPTS') or Path(__file__).resolve().parents[3] / 'scripts')
RULES = {
    # xmlid: (code, count days as, requires an allocation, employees request it, pay rate, unpaid, time off approval)
    'uae_leave_annual': ('AE-ANNUAL', 'calendar', True, False, 1.0, False, 'both'),
    'uae_leave_sick_full': ('AE-SICK-FULL', 'calendar', False, False, 1.0, False, 'hr'),
    'uae_leave_sick_half': ('AE-SICK-HALF', 'calendar', False, False, 0.5, False, 'hr'),
    'uae_leave_sick_unpaid': ('AE-SICK-UNPAID', 'calendar', False, False, 0.0, True, 'hr'),
    'uae_leave_maternity_full': ('AE-MAT-FULL', 'calendar', False, False, 1.0, False, 'hr'),
    'uae_leave_maternity_half': ('AE-MAT-HALF', 'calendar', False, False, 0.5, False, 'hr'),
    'uae_leave_maternity_unpaid': ('AE-MAT-UNPAID', 'calendar', False, False, 0.0, True, 'hr'),
    'uae_leave_parental': ('AE-PARENTAL', 'working', True, True, 1.0, False, 'hr'),
    'uae_leave_bereavement': ('AE-BEREAVEMENT', 'calendar', True, True, 1.0, False, 'hr'),
    'uae_leave_study': ('AE-STUDY', 'working', True, True, 1.0, False, 'hr'),
    'uae_leave_hajj_umrah': ('AE-HAJJ-UMRAH', 'calendar', True, True, 0.0, True, 'hr'),
    'uae_leave_national_service': ('AE-NATIONAL-SERVICE', 'calendar', True, True, 1.0, False, 'hr'),
    'uae_leave_unpaid': ('AE-UNPAID', 'working', False, False, 0.0, True, 'both'),
}
PLANS = ('uae_annual_leave_plan', 'uae_annual_leave_plan_first_year')


def phase():
    if str(SCRIPTS) not in sys.path:
        sys.path.insert(0, str(SCRIPTS))
    return importlib.import_module('demo_r44_leave')


@tagged('post_install', '-at_install', 'jakh')
class TestUaeLeave(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env['res.company'].create({
            'name': 'QA UAE leave company', 'country_id': cls.env.ref('base.ae').id,
        })
        cls.env = cls.env(context={**cls.env.context, 'allowed_company_ids': [cls.company.id]})
        cls.types = {name: cls.env.ref('jakh_resources.' + name) for name in RULES}
        context = {'no_reset_password': True, 'mail_create_nolog': True, 'tracking_disable': True}
        cls.hr = new_test_user(cls.env, login='qa.uae.leave.hr', groups='base.group_user,hr_holidays.group_hr_holidays_manager',
                               context=context, company_id=cls.company.id)
        cls.worker = new_test_user(cls.env, login='qa.uae.leave.worker', groups='base.group_user,hr_holidays.group_hr_holidays_employee', context=context,
                                   company_id=cls.company.id)
        cls.employee = cls.env['hr.employee'].create({'name': 'QA UAE Site Engineer', 'company_id': cls.company.id,
                                                      'user_id': cls.worker.id, 'tz': 'Asia/Dubai',
                                                      'date_version': date(2023, 3, 1), 'contract_date_start': date(2023, 3, 1)})

    def test_leave_cards_check_attachment_visibility_and_count(self):
        for actor in (self.hr, self.worker):
            for view in ('hr_leave_view_kanban', 'hr_leave_view_kanban_my'):
                view_id = self.env.ref('hr_holidays.' + view).id
                result = self.env['hr.leave'].with_user(actor).get_view(view_id, 'kanban')
                arch = ElementTree.fromstring(result['arch'])
                self.assertIsNotNone(arch.find("./field[@name='attachment_is_visible']"))
                buttons = arch.findall(".//button[@name='action_documents']")
                self.assertEqual(len(buttons), 2)
                for button in buttons:
                    self.assertEqual(button.get('t-if'),
                                     'record.attachment_is_visible.raw_value and record.supported_attachment_ids_count.raw_value > 0')

    def test_replaced_kinds_leave_the_choices_only_while_nobody_used_them(self):
        Kinds = self.env['hr.work.entry.type']
        legal = self.env.ref('hr_work_entry.uae_work_entry_type_legal_leave')
        sick = self.env.ref('hr_work_entry.uae_work_entry_type_sick_leave')
        (legal | sick).time_off_selectable = True
        self.env['hr.leave.accrual.plan'].create({'name': 'QA older plan', 'work_entry_type_id': legal.id})
        for model in ('hr.leave', 'hr.leave.allocation'):
            self.assertFalse(self.env[model].with_context(active_test=False).search_count([('work_entry_type_id', '=', sick.id)]), 'free kind')
        Kinds._jakh_hide_replaced_kinds()
        self.assertEqual((legal.time_off_selectable, sick.time_off_selectable), (True, False))

    def test_types_rules_and_arabic(self):
        po = {}
        with open(get_module_path('jakh_resources') + '/i18n/ar.po', 'rb') as stream:
            for entry in PoFileReader(stream):
                if entry['value']:
                    po[(entry['type'], entry['name'], entry.get('imd_name'))] = entry['value']
        arabic = self.env['res.lang']._get_data(code='ar_001').active
        for name, rule in RULES.items():
            with self.subTest(name=name):
                kind = self.types[name]
                self.assertEqual((kind.code, kind.count_days_as, kind.requires_allocation, kind.employee_requests,
                                  kind.amount_rate, kind.unpaid, kind.leave_validation_type), rule)
                self.assertEqual((kind.country_id.code, kind.count_as, kind.active, kind.time_off_selectable), ('AE', 'absence', True, True))
                # Article 29(7): public holidays within annual leave form part of it; the law is silent elsewhere.
                self.assertEqual(kind.include_public_holidays_in_duration, name == 'uae_leave_annual')
                for field in ('name', 'description'):
                    translated = [value for (kind_, model_field, imd), value in po.items()
                                  if kind_ == 'model' and model_field == 'hr.work.entry.type,' + field and imd == name]
                    self.assertTrue(translated and any('؀' <= char <= 'ۿ' for char in translated[0]),
                                    'Arabic %s missing for %s' % (field, name))
                if arabic:
                    self.assertNotEqual(kind.with_context(lang='ar_001').name, kind.with_context(lang='en_US').name)
                self.assertNotIn('Odoo', kind.with_context(lang='en_US').description)
        annual = self.types['uae_leave_annual'].description
        figures = ('30 يومًا', 'يومان عن كل شهر', 'المادة 29(7)') if self.env.lang == 'ar_001' else (
            '30 days', '2 days for each month', 'Article 29(7)')
        for figure in figures:
            self.assertIn(figure, annual)
        self.assertIn((
            '10 أيام عمل'
            if self.env.lang == 'ar_001' else
            '10 working days'), self.types['uae_leave_study'].description)
        self.assertIn((
            '5 أيام عمل'
            if self.env.lang == 'ar_001' else
            '5 working days'), self.types['uae_leave_parental'].description)
        for plan in PLANS:
            self.assertTrue([value for (kind_, model_field, imd), value in po.items()
                             if model_field == 'hr.leave.accrual.plan,name' and imd == plan])

    def test_pickers_offer_uae_types(self):
        """The employee requests the event entitlements in My Allocations (the original complaint offered only
        compensatory time off) and the sick, maternity and unpaid leave directly; HR allocates annual leave."""
        requested = {self.types[name] for name in ('uae_leave_parental', 'uae_leave_bereavement', 'uae_leave_study',
                                                   'uae_leave_hajj_umrah', 'uae_leave_national_service')}
        free = {self.types[name] for name in RULES if not RULES[name][2]}
        allocation = self.env['hr.leave.allocation'].with_user(self.worker).new({'employee_id': self.employee.id})
        leave = self.env['hr.leave'].with_user(self.worker).new({'employee_id': self.employee.id})
        self.assertLessEqual(requested, set(allocation.allowed_work_entry_type_ids._origin))
        self.assertNotIn(self.types['uae_leave_annual'], allocation.allowed_work_entry_type_ids._origin)
        self.assertLessEqual(free, set(leave.allowed_work_entry_type_ids._origin))
        managed = self.env['hr.leave.allocation'].with_user(self.hr).new({'employee_id': self.employee.id})
        self.assertIn(self.types['uae_leave_annual'], managed.allowed_work_entry_type_ids._origin)
        # An employee's request for parental leave: HR approves the allocation, then the days are taken.
        request = self.env['hr.leave.allocation'].with_user(self.worker).create({
            'name': 'QA birth', 'employee_id': self.employee.id, 'work_entry_type_id': self.types['uae_leave_parental'].id,
            'number_of_days': 5, 'date_from': date(2026, 3, 2), 'date_to': date(2026, 9, 1)})
        self.assertEqual(request.state, 'confirm')
        request.with_user(self.hr).action_approve()
        self.assertEqual(request.state, 'validate')

    def test_annual_leave_accrual_plans(self):
        Allocation = self.env['hr.leave.allocation'].with_user(self.hr)
        annual = self.types['uae_leave_annual']
        joiner = self.env['hr.employee'].create({'name': 'QA UAE New Joiner', 'company_id': self.company.id})
        with freeze_time('2025-01-01'):
            staff = Allocation.create({'name': 'QA year', 'employee_id': self.employee.id, 'work_entry_type_id': annual.id,
                                       'accrual_plan_id': self.env.ref('jakh_resources.uae_annual_leave_plan').id,
                                       'number_of_days': 0, 'date_from': date(2025, 1, 1)})
            staff.action_approve()
        with freeze_time('2025-03-01'):
            new = Allocation.create({'name': 'QA joiner', 'employee_id': joiner.id, 'work_entry_type_id': annual.id,
                                     'accrual_plan_id': self.env.ref('jakh_resources.uae_annual_leave_plan_first_year').id,
                                     'number_of_days': 0, 'date_from': date(2025, 3, 1)})
            new.action_approve()
        expected = [('2025-02-01', 2.5, 0), ('2025-07-02', 15, 8), ('2025-12-31', 27.5, 18),
                    # 1 January: a full year of 30 days, carried over whole (nothing lost at the leave year's end).
                    ('2026-01-01', 30, 20), ('2026-02-02', 32.5, 22),
                    # The joiner's first anniversary: 12 months at 2 days, then 2.5 days a month.
                    ('2026-03-02', 35, 24), ('2026-04-02', 37.5, 26.5)]
        for day, staff_days, joiner_days in expected:
            with freeze_time(day):
                (staff | new).sudo()._update_accrual()
                (staff | new).invalidate_recordset()
                self.assertEqual((staff.number_of_days, new.number_of_days), (staff_days, joiner_days), day)
        # Annual leave counts calendar days, public holidays within it included (Article 29(7)).
        holiday = self.env['resource.calendar.leaves'].create({
            'name': 'QA National Day', 'company_id': self.company.id, 'calendar_id': False,
            'date_from': '2026-11-30 20:00:00', 'date_to': '2026-12-02 19:59:59'})
        self.assertTrue(holiday)
        leave = self.env['hr.leave'].with_user(self.hr).create({
            'name': 'QA week', 'employee_id': self.employee.id, 'work_entry_type_id': annual.id,
            'request_date_from': date(2026, 11, 30), 'request_date_to': date(2026, 12, 6)})
        self.assertEqual(leave.number_of_days, 7)
        # Sick leave also counts calendar days, but the law does not fold public holidays into it.
        other = self.env['hr.employee'].create({'name': 'QA UAE Foreman', 'company_id': self.company.id, 'tz': 'Asia/Dubai'})
        ill = self.env['hr.leave'].with_user(self.hr).create({
            'name': 'QA ill', 'employee_id': other.id, 'work_entry_type_id': self.types['uae_leave_sick_full'].id,
            'request_date_from': date(2026, 11, 30), 'request_date_to': date(2026, 12, 6)})
        self.assertEqual(ill.number_of_days, 5)

    def test_sick_leave_stages(self):
        self.assertEqual(sick_leave_stages(0, 10), {'full': 10, 'half': 0, 'unpaid': 0, 'beyond': 0})
        self.assertEqual(sick_leave_stages(12, 6), {'full': 3, 'half': 3, 'unpaid': 0, 'beyond': 0})
        self.assertEqual(sick_leave_stages(40, 10), {'full': 0, 'half': 5, 'unpaid': 5, 'beyond': 0})
        self.assertEqual(sick_leave_stages(85, 10), {'full': 0, 'half': 0, 'unpaid': 5, 'beyond': 5})
        self.assertEqual(service_year_start(date(2023, 3, 1), date(2026, 2, 28)), date(2025, 3, 1))
        self.assertEqual(service_year_start(date(2023, 3, 1), date(2026, 3, 1)), date(2026, 3, 1))
        self.assertEqual(service_year_start(False, date(2026, 7, 4)), date(2026, 1, 1))
        Leave = self.env['hr.leave'].with_user(self.hr).with_context(tz='Asia/Dubai')
        full, half = self.types['uae_leave_sick_full'], self.types['uae_leave_sick_half']
        # Last service year (before 1 March 2026) does not count; this one already holds 12 days with full pay.
        for first, last in ((date(2026, 2, 2), date(2026, 2, 11)), (date(2026, 4, 6), date(2026, 4, 17))):
            leave = Leave.create({'name': 'QA sick', 'employee_id': self.employee.id, 'work_entry_type_id': full.id,
                                  'request_date_from': first, 'request_date_to': last})
            while leave.state != 'validate':
                leave.action_approve()
        request = Leave.create({'name': 'QA sick again', 'employee_id': self.employee.id, 'work_entry_type_id': half.id,
                                'request_date_from': date(2026, 6, 1), 'request_date_to': date(2026, 6, 6)})
        self.assertEqual(request.number_of_days, 6)
        note = request.with_context(lang='en_US').jakh_sick_pay_stages
        self.assertIn('before this request: 12.', note)
        self.assertIn('Days of this request: 3 with full pay, 3 with half pay, 0 without pay.', note)
        self.assertIn('Record each pay stage with its own sick leave type.', note)
        self.assertIn('Article 31', note)
        # The employee sees the same guidance on their own request; other types show none.
        own = self.env['hr.leave'].with_user(self.worker).browse(request.id)
        self.assertIn('before this request: 12.', own.jakh_sick_pay_stages)
        other = Leave.new({'employee_id': self.employee.id, 'work_entry_type_id': self.types['uae_leave_annual'].id,
                           'request_date_from': date(2026, 6, 1), 'request_date_to': date(2026, 6, 1)})
        self.assertFalse(other.jakh_sick_pay_stages)

    def test_product_data_only_adds(self):
        """The data file adds its own records and keeps a database's changes: no engine record is written, nothing is
        renamed or remapped, and the version has no migration that touches time off."""
        path = get_module_path('jakh_resources') + '/data/uae_leave_types.xml'
        tree = ElementTree.parse(path)
        self.assertFalse(tree.findall('.//function') + tree.findall('.//delete'))
        for data in tree.findall('.//data'):
            self.assertEqual(data.get('noupdate'), '1')
        for record in tree.findall('.//record'):
            self.assertNotIn('.', record.get('id'))
        self.assertFalse(Path(get_module_path('jakh_resources'), 'migrations', '20.0.1.22.0').exists())
        legal = self.env['hr.work.entry.type'].search([('code', '=', '016.00'), ('country_id.code', '=', 'AE')], limit=1)
        annual = self.types['uae_leave_annual']
        leave_on_engine_type = self.env['hr.leave.allocation'].create({
            'name': 'QA customer history', 'employee_id': self.employee.id, 'work_entry_type_id': legal.id,
            'number_of_days': 3, 'date_from': date(2026, 1, 1)})
        legal.name = 'QA company annual leave'
        # This regression also runs on populated synthetic upgrade copies. A
        # used type must retain native protection against duration changes.
        used = self.env['hr.leave'].search_count([('work_entry_type_id', '=', annual.id),
            ('state', 'in', ('validate', 'validate1', 'confirm'))], limit=1)
        if used:
            with self.assertRaises(ValidationError), self.env.cr.savepoint():
                annual.write({'count_days_as': 'working'})
            annual.write({'name': 'QA our annual leave'})
        else:
            annual.write({'name': 'QA our annual leave', 'count_days_as': 'working'})
        original_count = annual.count_days_as
        convert_file(self.env, 'jakh_resources', 'data/uae_leave_types.xml', {}, mode='update')
        self.env.invalidate_all()
        self.assertEqual((legal.name, annual.name, annual.count_days_as), ('QA company annual leave', 'QA our annual leave', original_count))
        self.assertEqual(leave_on_engine_type.work_entry_type_id, legal)

    def test_demo_helpers_on_synthetic_records(self):
        phase_ = phase()
        env = self.env
        legal = env['hr.work.entry.type'].search([('code', '=', '016.00'), ('country_id.code', '=', 'AE')], limit=1)
        generic = env['hr.work.entry.type'].search([('code', '=', '016.00'), ('country_id', '=', False)], limit=1)
        sick = env['hr.work.entry.type'].search([('code', '=', '013.00'), ('country_id.code', '=', 'AE')], limit=1)
        other = env['hr.employee'].create({'name': 'QA Foreman', 'company_id': self.company.id, 'tz': 'Asia/Dubai'})
        Allocation = env['hr.leave.allocation'].with_user(self.hr)
        Leave = env['hr.leave'].with_user(self.hr).with_context(tz='Asia/Dubai')
        for employee, kind in ((self.employee, legal), (other, legal), (other, generic)):
            allocation = Allocation.create({'name': 'QA annual', 'employee_id': employee.id, 'work_entry_type_id': kind.id,
                                            'number_of_days': 30 if kind == legal else 5, 'date_from': date(2026, 1, 1),
                                            'date_to': date(2026, 12, 31)})
            if allocation.state != 'validate':
                allocation.action_approve()
        taken = Leave.create({'name': 'QA holiday', 'employee_id': self.employee.id, 'work_entry_type_id': legal.id,
                              'request_date_from': date(2026, 7, 6), 'request_date_to': date(2026, 7, 10)})
        while taken.state != 'validate':
            taken.action_approve()
        pending = Leave.with_user(self.worker).create({'name': 'QA request', 'employee_id': self.employee.id,
            'work_entry_type_id': legal.id, 'request_date_from': date(2026, 12, 14), 'request_date_to': date(2026, 12, 15)})
        ill = Leave.create({'name': 'QA ill', 'employee_id': other.id, 'work_entry_type_id': sick.id,
                            'request_date_from': date(2026, 5, 4), 'request_date_to': date(2026, 5, 5)})
        while ill.state != 'validate':
            ill.action_approve()
        days = {taken: taken.number_of_days, pending: pending.number_of_days, ill: ill.number_of_days}
        dates = [date(2025, 12, 31), date(2026, 11, 18)]
        moving = phase_.groups(env)
        by_code = {code: (old, new) for code, old, new in moving}
        self.assertEqual(by_code['016.00'], (legal | generic, self.types['uae_leave_annual']))
        before = phase_.snapshot(env, moving, dates)
        moved = phase_.move(env, moving)
        after = phase_.snapshot(env, moving, dates, after=True)
        self.assertEqual(before, after)
        self.assertTrue(after['016.00']['balances'][str(self.employee.id)])
        self.assertIn(taken.id, moved['hr.leave'])
        self.assertEqual(taken.work_entry_type_id, self.types['uae_leave_annual'])
        self.assertEqual(ill.work_entry_type_id, self.types['uae_leave_sick_full'])
        self.assertEqual({leave: leave.number_of_days for leave in days}, days)
        self.assertEqual((pending.state, taken.state, taken.name), ('confirm', 'validate', 'QA holiday'))
        entries = env['resource.calendar.leaves'].sudo().search([('holiday_id', '=', taken.id)])
        self.assertTrue(entries)
        self.assertEqual(entries.work_entry_type_id, self.types['uae_leave_annual'], "the leave's calendar entries follow it")
        old = env['hr.work.entry.type'].union(old for old, _new in by_code.values())
        self.assertFalse({field: number for field, number in phase_.references(env, old).items()
                          if field.split('.work_entry_type_id')[0] in ('hr.leave', 'hr.leave.allocation')})
        self.assertFalse(phase_.sick_outside_full_pay(env, self.types['uae_leave_sick_full']))
        # Hidden from the pickers, kept with their records; only the UAE types and compensatory time off offered.
        keep = phase_.offered_set(env)
        # Exercise a visible legacy picker even if the copied R45 already hid it.
        legal.time_off_selectable = True
        hidden = phase_.hide(env, keep)
        self.assertTrue(any('016.00' in row for row in hidden))
        self.assertTrue(legal.active and not legal.time_off_selectable and all(keep.mapped('time_off_selectable')))
        for user in (self.hr, self.worker):
            pickers = phase_.offered(env, user, self.employee, self.company)
            self.assertFalse(pickers['time_off'] - keep, user.login)
            self.assertFalse(pickers['allocation'] - keep, user.login)
        # Example dates: public holidays extend calendar-day leave; working days skip weekends and holidays.
        holidays = {date(2026, 12, 1), date(2026, 12, 2)}
        self.assertEqual(phase_._calendar_days(date(2026, 11, 30), 3, holidays), (date(2026, 11, 30), date(2026, 12, 4)))
        self.assertEqual(phase_._working_day(date(2026, 11, 28), holidays), date(2026, 11, 30))
        # A sick leave past the first 15 days of its service year is never moved onto the full-pay type.
        long_ill = Leave.create({'name': 'QA long', 'employee_id': other.id, 'work_entry_type_id': self.types['uae_leave_sick_full'].id,
                                 'request_date_from': date(2026, 6, 1), 'request_date_to': date(2026, 6, 20)})
        self.assertEqual(phase_.sick_outside_full_pay(env, self.types['uae_leave_sick_full']), [long_ill.id])
