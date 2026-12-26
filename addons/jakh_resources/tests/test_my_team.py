"""My team (R44, 18 November 2026): a manager's people, read with the manager's own access.

Fresh synthetic database only. Designations are applied through Manage Employee Access, as for real staff. The
demo phase's helpers (scripts/demo_r44_team.py) run here on synthetic records; the whole phase runs in the
release's demo phase on the copy of the live data.
"""
import os
import importlib
import json
from pathlib import Path
import sys
from unittest.mock import patch

from dateutil.relativedelta import relativedelta

from odoo import Command, fields
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user

# Native tests run from the clean runtime, which has no scripts/ folder: native_staging.py names the
# repository's scripts in JAKH_SOURCE_SCRIPTS; a source checkout still finds them beside addons/.
SCRIPTS = Path(os.environ.get('JAKH_SOURCE_SCRIPTS') or Path(__file__).resolve().parents[3] / 'scripts')


def phase():
    if str(SCRIPTS) not in sys.path:
        sys.path.insert(0, str(SCRIPTS))
    return importlib.import_module('demo_r44_team')


@tagged('post_install', '-at_install', 'jakh')
class TestMyTeam(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        context = {'no_reset_password': True, 'mail_create_nolog': True, 'tracking_disable': True}
        cls.administrator = new_test_user(cls.env, login='qa.team.administrator', groups='base.group_system', context=context,
                                          company_id=cls.company.id, company_ids=[Command.set(cls.company.ids)])
        cls.director = cls.designation('director', 'qa.team.director')
        cls.hr = cls.designation('hr_manager', 'qa.team.hr')
        cls.engineer = cls.designation('site_engineer', 'qa.team.engineer')
        Employee = cls.env['hr.employee'].with_context(tracking_disable=True)
        cls.boss = Employee.create({'name': 'QA Team Director', 'company_id': cls.company.id, 'user_id': cls.director.id})
        cls.lead = Employee.create({'name': 'QA Team Lead', 'company_id': cls.company.id, 'parent_id': cls.boss.id,
                                    'expense_manager_id': cls.director.id})
        cls.member = Employee.create({'name': 'QA Team Member', 'company_id': cls.company.id, 'parent_id': cls.boss.id,
                                      'user_id': cls.engineer.id, 'expense_manager_id': cls.director.id})
        cls.crew = Employee.create({'name': 'QA Team Crew', 'company_id': cls.company.id, 'parent_id': cls.lead.id})
        cls.hr_self = Employee.create({'name': 'QA Team HR', 'company_id': cls.company.id, 'user_id': cls.hr.id})
        cls.clerk = Employee.create({'name': 'QA Team Clerk', 'company_id': cls.company.id, 'parent_id': cls.hr_self.id})
        cls.outsider = Employee.create({'name': 'QA Team Outsider', 'company_id': cls.company.id})
        cls.kind = cls.env['hr.work.entry.type'].search([
            ('requires_allocation', '=', False), ('time_off_selectable', '=', True), ('leave_validation_type', '!=', 'no_validation'),
            ('country_id', 'in', [False, cls.company.country_id.id])], limit=1)
        if cls.kind.leave_validation_type not in ('manager', 'both'):
            cls.kind.leave_validation_type = 'manager'   # the employee's time off approver decides
        day = fields.Date.today() + relativedelta(days=10)
        while day.weekday() > 4:
            day += relativedelta(days=1)
        cls.day = day
        cls.request = cls.env['hr.leave'].with_user(cls.engineer).create({
            'name': 'QA team request', 'employee_id': cls.member.id, 'work_entry_type_id': cls.kind.id,
            'request_date_from': day, 'request_date_to': day})
        # The second level's time off has no approver: the director may not read it.
        cls.hidden_leave = cls.env['hr.leave'].create({
            'name': 'QA crew request', 'employee_id': cls.crew.id, 'work_entry_type_id': cls.kind.id,
            'request_date_from': day + relativedelta(days=7), 'request_date_to': day + relativedelta(days=7)})
        product = cls.env['product.product'].search([('can_be_expensed', '=', True), ('default_code', '=', 'EXP_GEN')], limit=1) \
            or cls.env['product.product'].create({'name': 'QA expense', 'can_be_expensed': True, 'type': 'service'})
        Expense = cls.env['hr.expense'].with_context(tracking_disable=True)
        cls.claim = Expense.create({'name': 'QA taxi to site', 'employee_id': cls.member.id, 'product_id': product.id,
                                    'total_amount_currency': 85, 'payment_mode': 'own_account', 'company_id': cls.company.id})
        with patch.object(type(cls.env['hr.expense']), '_send_submitted_expenses_mail', lambda self: None):
            cls.claim.with_user(cls.engineer).action_submit()
        cls.crew_claim = Expense.create({'name': 'QA crew meal', 'employee_id': cls.crew.id, 'product_id': product.id,
                                         'total_amount_currency': 40, 'payment_mode': 'own_account', 'company_id': cls.company.id})
        cls.outsider_claim = Expense.create({'name': 'QA outsider parking', 'employee_id': cls.outsider.id, 'product_id': product.id,
                                             'total_amount_currency': 20, 'payment_mode': 'own_account', 'company_id': cls.company.id})
        cls.devices = cls.env['maintenance.equipment.category'].create({'name': 'QA personal devices', 'jakh_device': True,
                                                                        'company_id': cls.company.id})
        cls.laptop = cls.env['maintenance.equipment'].create({
            'name': 'QA laptop LT-1', 'category_id': cls.devices.id, 'company_id': cls.company.id,
            'equipment_assign_to': 'employee', 'employee_id': cls.member.id, 'assign_date': fields.Date.today()})
        cls.crane = cls.env['maintenance.equipment'].create({'name': 'QA crane', 'company_id': cls.company.id})

    @classmethod
    def designation(cls, code, login):
        preset = cls.env['jakh.access.preset'].search([('code', '=', code)], limit=1)
        wizard = cls.env['jakh.access.setup'].with_user(cls.administrator).create({
            'preset_id': preset.id, 'company_ids': [Command.set(cls.company.ids)], 'company_id': cls.company.id,
            'project_scope': 'company', 'name': 'QA ' + login, 'login': login, 'email': False, 'designation': 'QA ' + code,
            'lang': 'en_US', 'reason': 'Synthetic My team acceptance'})
        wizard.action_preview()
        wizard.action_apply()
        return wizard.target_user_id

    def page(self, user, lang='en_US'):
        self.env.invalidate_all()
        return self.env['jakh.my.team'].with_user(user).with_context(lang=lang, allowed_company_ids=self.company.ids).get_data()

    def assert_readable(self, user, data):
        """Least privilege: every person and record the page returned is one the user may read."""
        self.assertTrue(phase().unreadable(self.env, user, data, {'allowed_company_ids': self.company.ids}) == [])
        for person in data['people']:
            for section in person['sections']:
                for rows in section['records']:
                    Model = self.env[rows['model']].with_user(user)
                    self.assertEqual(Model.browse(rows['ids'])._filtered_access('read').ids, rows['ids'], (person['name'], rows['model']))

    def section(self, data, name, key):
        person = next(person for person in data['people'] if person['name'] == name)
        return next((section for section in person['sections'] if section['key'] == key), None)

    def test_direct_and_second_level_reports_with_the_managers_own_access(self):
        data = self.page(self.director)
        self.assertEqual(data['manager']['name'], 'QA Team Director')
        levels = {person['name']: person['level'] for person in data['people']}
        self.assertEqual(levels, {'QA Team Lead': 1, 'QA Team Member': 1, 'QA Team Crew': 2})
        self.assertEqual((data['totals']['direct'], data['totals']['second']), (2, 1))
        self.assertEqual(data['people'][-1]['manager'], 'QA Team Lead', 'the second level shows whom they report to')
        # Time off and expenses the director approves; the waiting ones open by themselves.
        time_off = self.section(data, 'QA Team Member', 'time_off')
        self.assertEqual((time_off['attention'], time_off['records'][0]['ids']), (1, self.request.ids))
        self.assertEqual(time_off['open_waiting']['domain'], [('id', 'in', self.request.ids)])
        self.assertEqual(time_off['open']['action'], 'hr_holidays.hr_leave_action_action_approve_department')
        expenses = self.section(data, 'QA Team Member', 'expenses')
        self.assertEqual((expenses['attention'], expenses['records'][0]['ids']), (1, self.claim.ids))
        self.assertEqual((data['totals']['time_off_waiting'], data['totals']['expenses_waiting']), (1, 1))
        # The second level shows exactly what the native rules let the director read: nobody named him their time off
        # approver, so not their time off; expense claims as far as his expense rights reach.
        self.assertIsNone(self.section(data, 'QA Team Crew', 'time_off'))
        self.assertNotIn(self.hidden_leave, self.env['hr.leave'].with_user(self.director).search([]))
        for name, employee in (('QA Team Crew', self.crew), ('QA Team Lead', self.lead)):
            readable = self.env['hr.expense'].with_user(self.director).search([('employee_id', '=', employee.id)])
            section = self.section(data, name, 'expenses')
            self.assertEqual(set(section['records'][0]['ids']) if section else set(), set(readable.ids), name)
        self.assertNotIn('QA Team Outsider', {person['name'] for person in data['people']})
        equipment = self.section(data, 'QA Team Member', 'equipment')
        self.assertEqual((equipment['summary'], data['totals']['equipment']), ('QA laptop LT-1', 1))
        # Contracts stay with HR: a line manager has no contract part.
        self.assertNotIn('contracts', {part['key'] for part in data['parts']})
        self.assertFalse(any(section['key'] == 'contracts' for person in data['people'] for section in person['sections']))
        self.assertEqual(data['people'][0]['profile']['model'], 'hr.employee.public')
        self.assert_readable(self.director, data)
        arabic = self.page(self.director, 'ar_001')
        self.assertEqual([person['id'] for person in arabic['people']], [person['id'] for person in data['people']])
        self.assert_readable(self.director, arabic)
        json.dumps(data)  # the page's answer is plain JSON

    def test_hr_sees_contracts_and_never_pay(self):
        self.clerk.sudo().version_id.write({'wage': 12345.0})
        data = self.page(self.hr)
        self.assertEqual([person['name'] for person in data['people']], ['QA Team Clerk'])
        contract = self.section(data, 'QA Team Clerk', 'contracts')
        self.assertTrue(contract)
        self.assertEqual(contract['records'][0]['model'], 'hr.version')
        self.assertNotIn('12,345', json.dumps(data))
        self.assertNotIn('12345', json.dumps(data))
        self.assertEqual(data['people'][0]['profile']['model'], 'hr.employee')
        self.assert_readable(self.hr, data)

    def test_people_without_a_team_and_the_role_centre_tile(self):
        self.assertFalse(self.page(self.engineer)['people'])
        nobody = new_test_user(self.env, login='qa.team.nobody', groups='base.group_user', company_id=self.company.id,
                               company_ids=[Command.set(self.company.ids)])
        alone = self.page(nobody)
        self.assertFalse(alone['manager'])
        self.assertIn('no employee record', alone['notice'])
        Dashboard = self.env['jakh.dashboard']
        reports = Dashboard.with_user(self.director).with_context(allowed_company_ids=self.company.ids).get_role_centre()['reports']
        self.assertEqual(reports[0], {'label': (
            'فريقي'
            if self.env.lang == 'ar_001' else
            'My team'), 'action': 'jakh_resources.action_my_team'})
        self.assertEqual(len([report for report in reports if report['action'] == 'jakh_resources.action_my_team']), 1)
        engineer = Dashboard.with_user(self.engineer).with_context(allowed_company_ids=self.company.ids).get_role_centre()
        self.assertNotIn('jakh_resources.action_my_team', {report['action'] for report in (engineer or {}).get('reports', [])})
        action = self.env.ref('jakh_resources.action_my_team')
        self.assertEqual((action.tag, action.path), ('jakh_my_team', 'my-team'))
        # Reached from the role centre; no menu opens it.
        self.assertFalse(self.env['ir.ui.menu'].sudo().search_count([('action', '=', 'ir.actions.client,%d' % action.id)]))

    def test_expenses_smart_button_counts_only_readable_claims(self):
        Public = self.env['hr.employee.public']
        self.assertEqual(Public.with_user(self.director).browse(self.member.id).jakh_expense_count, 1)
        # Whatever the reader's own expense rights reach, and nothing more.
        for employee in (self.crew, self.outsider):
            self.assertEqual(Public.with_user(self.director).browse(employee.id).jakh_expense_count,
                             self.env['hr.expense'].with_user(self.director).search_count([('employee_id', '=', employee.id)]))
        self.assertEqual(Public.with_user(self.engineer).browse(self.crew.id).jakh_expense_count, 0)
        self.assertEqual(Public.with_user(self.engineer).browse(self.outsider.id).jakh_expense_count, 0, 'not theirs to read')
        self.assertEqual(Public.with_user(self.engineer).browse(self.member.id).jakh_expense_count, 1, 'their own claim')
        self.assertEqual(self.env['hr.employee'].with_user(self.hr).browse(self.crew.id).jakh_expense_count, 0)
        action = Public.with_user(self.director).browse(self.member.id).action_jakh_open_expenses()
        self.assertEqual((action['res_model'], action['domain']), ('hr.expense', [('employee_id', '=', self.member.id)]))
        self.assertEqual(self.env['hr.expense'].with_user(self.director).search(action['domain']), self.claim)
        for model, user in (('hr.employee', self.hr), ('hr.employee.public', self.director)):
            arch = self.env[model].with_user(user).get_view(view_type='form')['arch']
            self.assertIn('action_jakh_open_expenses', arch, model)

    def test_plant_figure_leaves_personal_devices_out(self):
        plant = self.designation('plant_manager', 'qa.team.plant')
        centre = self.env['jakh.dashboard'].with_user(plant).with_context(allowed_company_ids=self.company.ids)._jakh_role_centre_plant('month')
        figure = next(kpi for kpi in centre['kpis'] if kpi and kpi['key'] == 'equipment')
        listed = self.env['maintenance.equipment'].with_user(plant).search(figure['domain'])
        self.assertIn(self.crane, listed, 'equipment without a category is plant')
        self.assertNotIn(self.laptop, listed)
        self.assertEqual(figure['value'], len(listed))
        type_of_device = self.env['maintenance.equipment.category'].create({'name': 'QA phones', 'jakh_parent_id': self.devices.id,
                                                                            'company_id': self.company.id})
        phone = self.env['maintenance.equipment'].create({'name': 'QA phone', 'category_id': type_of_device.id, 'company_id': self.company.id})
        self.assertNotIn(phone, self.env['maintenance.equipment'].search(
            self.env['jakh.dashboard'].with_user(plant)._jakh_plant_equipment()), 'a type of a device category is a device')

    def test_demo_phase_helpers_move_the_team_to_the_named_colleague(self):
        demo = phase()
        context = {'no_reset_password': True, 'mail_create_nolog': True}
        persona = new_test_user(self.env, login='view-as.qa_team', groups='base.group_user', context=context,
                                company_id=self.company.id, company_ids=[Command.set(self.company.ids)])
        persona.sudo().write({'jakh_view_as_demo': True})
        colleague = new_test_user(self.env, login='staff.qa_team', groups='base.group_user', context=context,
                                  company_id=self.company.id, company_ids=[Command.set(self.company.ids)])
        Employee = self.env['hr.employee']
        head = Employee.create({'name': demo.HEADS[0], 'company_id': self.company.id, 'user_id': persona.id})
        worker = Employee.create({'name': 'QA Team Worker', 'company_id': self.company.id, 'parent_id': head.id})
        self.assertEqual(worker.leave_manager_id, persona)
        self.assertTrue(persona.has_group('hr_holidays.group_hr_holidays_responsible'))
        moved = demo.relink(self.env, self.company, {'qa_team': persona}, {'qa_team': colleague})
        self.assertEqual(moved, {demo.HEADS[0]: 'staff.qa_team'})
        self.assertEqual(head.user_id, colleague)
        approvals = demo.approvers(self.env, self.company, {'qa_team': persona}, {'qa_team': colleague})
        self.assertEqual(approvals['leave_manager_id'], 1)
        self.assertEqual(worker.leave_manager_id, colleague)
        # The engine moves the approver group with the approval: nobody gains access the View-as account lacked.
        self.assertTrue(colleague.has_group('hr_holidays.group_hr_holidays_responsible'))
        self.assertFalse(persona.has_group('hr_holidays.group_hr_holidays_responsible'))
        # The heads report to the director's colleague, who then approves their expenses; the team gets its manager.
        director = new_test_user(self.env, login='staff.qa_director', groups='base.group_user', context=context,
                                 company_id=self.company.id, company_ids=[Command.set(self.company.ids)])
        top = Employee.create({'name': 'QA Team Top', 'company_id': self.company.id, 'user_id': director.id})
        org = demo.structure(self.env, self.company, {demo.DIRECTOR: director})
        self.assertEqual(org['heads_reporting_to_director'], [demo.HEADS[0]])
        self.assertEqual((head.parent_id, head.expense_manager_id, worker.expense_manager_id), (top, director, colleague))
        data = self.page(director)
        self.assertEqual({person['name']: person['level'] for person in data['people']}, {demo.HEADS[0]: 1, 'QA Team Worker': 2})
        self.assertEqual(demo.unreadable(self.env, director, data, {'allowed_company_ids': self.company.ids}), [])
        # A record the reader may not read is reported.
        data['people'][0]['sections'] = [{'key': 'expenses', 'records': [{'model': 'hr.expense', 'ids': self.outsider_claim.ids}]}]
        self.assertTrue(demo.unreadable(self.env, director, data, {'allowed_company_ids': self.company.ids}))

    def test_demo_phase_devices_and_claims_never_touch_accounting(self):
        demo = phase()
        before = self.env['account.move'].search_count([])
        figure = demo.plant_kpi(self.env, self.company, {'plant_manager': self.designation('plant_manager', 'qa.team.plant2')})
        # The golden has already used the public demonstration serial range.
        devices = {k: (en, ar, 'QA' + tag, model) for k, (en, ar, tag, model) in demo.DEVICES.items()}
        with patch.object(demo, 'DEVICES', devices):
            issued = demo.devices(self.env, self.company)
        self.assertTrue(issued['laptop'] + issued['radio'] + issued['tablet'])
        category = self.env['maintenance.equipment.category'].search([('company_id', '=', self.company.id), ('jakh_device', '=', True)])
        self.assertEqual(category.mapped('name'), ['QA personal devices'], 'an existing device category is reused')
        self.assertEqual(self.env['maintenance.equipment'].search_count([('category_id', '=', category.id), ('employee_id', '=', False)]), 0)
        plant = self.env['res.users'].search([('login', '=', 'qa.team.plant2')])
        self.assertEqual(demo.plant_kpi(self.env, self.company, {'plant_manager': plant}), figure, 'devices are not plant')
        with patch.object(type(self.env['mail.thread']), '_notify_thread', return_value={}), \
                patch.object(type(self.env['hr.expense']), '_create_move', lambda self: None), \
                patch.object(type(self.env['hr.expense']), '_send_submitted_expenses_mail', lambda self: None):
            stages = demo.expense_claims(self.env, self.company, {'director': self.director, 'hr_manager': self.hr})
        # The director's two direct reports with him as approver: one submitted, one approved; never a journal entry.
        self.assertEqual(stages['submitted'] + stages['approved'], 2)
        claims = self.env['hr.expense'].search([('company_id', '=', self.company.id),
                                               ('name', 'in', [claim[0] for claim in demo.CLAIMS])])
        self.assertEqual(set(claims.mapped('state')), {'submitted', 'approved'})
        self.assertFalse(claims.account_move_id)
        self.assertEqual(claims.filtered(lambda claim: claim.state == 'approved').manager_id, self.director)
        self.assertEqual(self.env['account.move'].search_count([]), before)
