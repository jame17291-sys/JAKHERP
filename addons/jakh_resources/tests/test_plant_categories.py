"""Equipment categories and types, capabilities, default accounts and the machine on plant facts
(31 October 2026). Fresh synthetic database only."""
import re

from dateutil.relativedelta import relativedelta

from odoo import Command, fields
from odoo.exceptions import AccessError, ValidationError
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user
from odoo.tools import mute_logger


@tagged('post_install', '-at_install', 'jakh')
class TestPlantCategories(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        context = {'no_reset_password': True, 'mail_create_nolog': True, 'tracking_disable': True}
        companies = {'company_id': cls.company.id, 'company_ids': [Command.set(cls.company.ids)]}
        cls.manager = new_test_user(cls.env, login='qa.plantcat.director', groups='jakh_core.group_manager', context=context, **companies)
        cls.finance = new_test_user(cls.env, login='qa.plantcat.finance', groups='jakh_core.group_finance', context=context, **companies)
        cls.equipment_manager = new_test_user(cls.env, login='qa.plantcat.equipment', groups='maintenance.group_equipment_manager',
                                              context=context, **companies)
        Account = cls.env['account.account']
        cls.plant_cost = Account.create({'name': 'QA plant hire cost', 'code': 'QPC901', 'account_type': 'expense_direct_cost',
                                         'company_ids': [Command.set(cls.company.ids)]})
        cls.plant_recovery = Account.create({'name': 'QA plant hire recovered', 'code': 'QPC902', 'account_type': 'expense',
                                             'company_ids': [Command.set(cls.company.ids)]})
        cls.own_cost = Account.create({'name': 'QA crane own cost', 'code': 'QPC903', 'account_type': 'expense_direct_cost',
                                       'company_ids': [Command.set(cls.company.ids)]})
        cls.receivable = Account.create({'name': 'QA plant receivable', 'code': 'QPC904', 'account_type': 'asset_receivable',
                                         'reconcile': True, 'company_ids': [Command.set(cls.company.ids)]})
        cls.journal = cls.env['account.journal'].create({'name': 'QA plant hire', 'code': 'QPCJ', 'type': 'general',
                                                         'company_id': cls.company.id})
        # Plant cost recovered on an expense account is credited to the plant cost centre (plan E3, critique 27).
        plan = cls.env['account.analytic.plan'].create({'name': 'QA plant categories departments'})
        cls.company.jakh_plant_analytic_account_id = cls.env['account.analytic.account'].create(
            {'name': 'QA plant categories plant department', 'plan_id': plan.id, 'company_id': cls.company.id})
        cls.project = cls.env['project.project'].create({'name': 'QA Plant categories site', 'company_id': cls.company.id,
                                                         'privacy_visibility': 'employees'})
        cls.wbs = cls.env['jakh.wbs'].create({'name': 'QA site set-up', 'code': 'QA-PLC-1', 'project_id': cls.project.id})
        cls.wbs.with_user(cls.manager).action_release()

    def test_resources_declares_the_modules_it_uses(self):
        module = self.env.ref('base.module_jakh_resources')
        depends = set(module.dependencies_id.mapped('name'))
        for name in ('stock_maintenance', 'hr_skills', 'hr_maintenance'):
            self.assertIn(name, depends)
            self.assertEqual(self.env['ir.module.module'].search([('name', '=', name)]).state, 'installed')

    def test_seeded_categories_exist_in_english_and_arabic(self):
        self.env['res.lang']._activate_lang('ar_001')
        self.env['ir.module.module'].search([('name', 'in', ('jakh_operations', 'jakh_resources'))])._update_translations(['ar_001'])
        arabic = re.compile('[؀-ۿ]')
        lifting = self.env.ref('jakh_resources.equipment_category_lifting')
        cranes = self.env.ref('jakh_resources.equipment_type_mobile_cranes')
        self.assertEqual(lifting.with_context(lang='en_US').name, 'Lifting and material handling')
        self.assertEqual(lifting.with_context(lang='ar_001').name, 'معدات الرفع والمناولة')
        self.assertEqual(cranes.jakh_parent_id, lifting)
        self.assertEqual((cranes._jakh_tracking_class(), cranes._jakh_cost_type()), ('heavy_plant', 'equipment'))
        self.assertFalse(lifting.company_id, 'Seeded categories are shared by every company')
        self.assertEqual(cranes._jakh_capabilities().mapped('unit'), ['طن', 'م'] if self.env.lang == 'ar_001' else ['t', 'm'])
        self.assertEqual(cranes._jakh_capabilities()[:1].with_context(lang='ar_001').unit, 'طن')
        cabins = self.env.ref('jakh_resources.equipment_type_cabins')
        self.assertEqual((cabins._jakh_tracking_class(), cabins._jakh_cost_type()), ('temporary_facility', 'preliminaries'))
        self.assertEqual(self.env.ref('jakh_resources.equipment_type_plate_compactors')._jakh_tracking_class(), 'light_plant')
        seeded = self.env['maintenance.equipment.category'].browse(
            self.env['ir.model.data'].search([('module', '=', 'jakh_resources'), ('model', '=', 'maintenance.equipment.category')]).mapped('res_id'))
        categories, types = seeded.filtered(lambda row: not row.jakh_parent_id), seeded.filtered('jakh_parent_id')
        self.assertEqual(len(categories), 16)
        self.assertGreater(len(types), 60)
        self.assertFalse(types.jakh_type_ids, 'Two levels only')
        for category in categories:
            self.assertTrue(category.jakh_tracking_class and category.jakh_cost_type, category.name)
        for row in seeded:
            self.assertRegex(row.with_context(lang='ar_001').name, arabic, row.name)
            self.assertNotEqual(row.with_context(lang='ar_001').name, row.with_context(lang='en_US').name)
        # Product categories for site stores, with how they are tracked and costed.
        ppe = self.env.ref('jakh_operations.product_category_ppe')
        self.assertEqual((ppe.jakh_tracking_class, ppe.jakh_cost_type), ('consumable', 'preliminaries'))
        self.assertEqual(ppe.with_context(lang='ar_001').name, 'معدات الوقاية الشخصية')
        products = self.env['product.category'].search([('parent_id', '=', self.env.ref('jakh_operations.product_category_site_supplies').id)])
        self.assertEqual(len(products), 14)
        self.assertEqual(set(products.mapped('jakh_tracking_class')), {'consumable', 'quantity_tool', 'returnable', 'service'})
        for row in products | products.parent_id:
            self.assertRegex(row.with_context(lang='ar_001').name, arabic, row.name)

    def test_categories_have_two_levels(self):
        Category = self.env['maintenance.equipment.category'].with_user(self.equipment_manager)
        earthworks = Category.create({'name': 'QA earthworks', 'jakh_tracking_class': 'heavy_plant'})
        diggers = Category.create({'name': 'QA diggers', 'jakh_parent_id': earthworks.id})
        self.assertEqual(earthworks.jakh_type_ids, diggers)
        self.assertEqual(diggers._jakh_tracking_class(), 'heavy_plant')
        self.assertEqual(diggers._jakh_cost_type(), False)
        with self.assertRaises(ValidationError), self.cr.savepoint():
            Category.create({'name': 'QA mini diggers', 'jakh_parent_id': diggers.id})
        with self.assertRaises(ValidationError), self.cr.savepoint():
            earthworks.write({'jakh_parent_id': self.env.ref('jakh_resources.equipment_category_lifting').id})
        with self.assertRaises(ValidationError), self.cr.savepoint():
            earthworks.write({'jakh_parent_id': earthworks.id})

    def test_only_finance_sets_the_default_accounts(self):
        facilities = self.env.ref('jakh_resources.equipment_category_facilities')
        self.assertNotIn('jakh_expense_account_id', facilities.with_user(self.equipment_manager).fields_get())
        with self.assertRaises(AccessError), self.cr.savepoint():
            facilities.with_user(self.equipment_manager).write({'jakh_expense_account_id': self.plant_cost.id})
        facilities.with_user(self.finance).write({'jakh_expense_account_id': self.plant_cost.id,
                                                  'jakh_recovery_account_id': self.plant_recovery.id})
        self.assertEqual(facilities.jakh_expense_account_id, self.plant_cost)
        with self.assertRaises(AccessError), self.cr.savepoint():
            facilities.with_user(self.finance).write({'name': 'Renamed by finance'})
        with self.assertRaises(ValidationError), self.cr.savepoint():
            facilities.with_user(self.finance).write({'jakh_recovery_account_id': self.receivable.id})
        with self.assertRaises(ValidationError), self.cr.savepoint():
            facilities.with_user(self.finance).write({'jakh_recovery_account_id': self.plant_cost.id})
        facilities.with_user(self.equipment_manager).write({'jakh_skill_ids': [Command.clear()]})

    def test_capabilities_describe_a_unit_of_the_type(self):
        cranes = self.env.ref('jakh_resources.equipment_type_mobile_cranes')
        capacity = self.env.ref('jakh_resources.capability_lifting_capacity')
        output = self.env.ref('jakh_resources.capability_generators_output')
        crane = self.env['maintenance.equipment'].with_user(self.equipment_manager).create({'name': 'QA 60 t mobile crane', 'category_id': cranes.id})
        self.assertEqual(crane.jakh_tracking_class, 'heavy_plant')
        self.assertIn(capacity, crane.jakh_capability_option_ids)
        crane.write({'jakh_capability_value_ids': [Command.create({'capability_id': capacity.id, 'value': 60})]})
        self.assertEqual((crane.jakh_capability_value_ids.value, crane.jakh_capability_value_ids.unit), (60, 'طن' if self.env.lang == 'ar_001' else 't'))
        Value = self.env['jakh.equipment.capability.value'].with_user(self.equipment_manager)
        with self.assertRaises(ValidationError), self.cr.savepoint():
            Value.create({'equipment_id': crane.id, 'capability_id': output.id, 'value': 100})
        with self.assertRaises(ValidationError), self.cr.savepoint():
            Value.create({'equipment_id': crane.id, 'capability_id': self.env.ref('jakh_resources.capability_lifting_reach').id, 'value': -1})
        with self.assertRaises(Exception), self.cr.savepoint(), mute_logger('odoo.sql_db'):
            Value.create({'equipment_id': crane.id, 'capability_id': capacity.id, 'value': 50})
        with self.assertRaises(ValidationError), self.cr.savepoint():
            capacity.write({'category_id': self.env.ref('jakh_resources.equipment_category_power').id})
        # Recorded values keep their meaning: the unit stays, and the machine or its type cannot move to
        # a category that does not have the capability.
        with self.assertRaises(ValidationError), self.cr.savepoint():
            capacity.with_user(self.equipment_manager).write({'unit': 'kg'})
        capacity.with_user(self.equipment_manager).with_context(lang='en_US').write({'unit': 't', 'name': 'Rated lifting capacity'})
        with self.assertRaises(ValidationError), self.cr.savepoint():
            crane.write({'category_id': self.env.ref('jakh_resources.equipment_type_excavators').id})
        with self.assertRaises(ValidationError), self.cr.savepoint():
            cranes.with_user(self.equipment_manager).write({'jakh_parent_id': self.env.ref('jakh_resources.equipment_category_earthmoving').id})
        crane.write({'category_id': self.env.ref('jakh_resources.equipment_type_crawler_cranes').id})
        self.assertEqual(crane.jakh_capability_value_ids.value, 60)
        unused = self.env['jakh.equipment.capability'].with_user(self.equipment_manager).create(
            {'category_id': cranes.id, 'name': 'QA jib length', 'unit': 'm'})
        unused.write({'unit': 'ft'})
        # Operator licences of the category apply to its types.
        skill_type = self.env['hr.skill.type'].create({'name': 'QA lifting licences', 'skill_ids': [Command.create({'name': 'QA crane operator card'})],
                                                       'skill_level_ids': [Command.create({'name': 'Holder', 'level_progress': 100})]})
        cranes.jakh_parent_id.with_user(self.equipment_manager).write({'jakh_skill_ids': [Command.set(skill_type.skill_ids.ids)]})
        self.assertEqual(cranes._jakh_skills(), skill_type.skill_ids)
        # Everyone reads capabilities; only equipment managers change them.
        employee = new_test_user(self.env, login='qa.plantcat.employee', groups='base.group_user')
        self.assertEqual(crane.with_user(employee).jakh_capability_value_ids.value, 60)
        with self.assertRaises(AccessError), self.cr.savepoint():
            crane.jakh_capability_value_ids.with_user(employee).write({'value': 70})

    def booking(self, entry, days, hours, cost):
        start = fields.Datetime.now().replace(microsecond=0) - relativedelta(days=days)
        row = self.env['jakh.resource.assignment'].with_user(self.manager).create({
            'name': 'QA booking %s' % entry.name, 'resource_id': entry.id, 'project_id': self.project.id, 'wbs_id': self.wbs.id,
            'start_at': start, 'end_at': start + relativedelta(days=1), 'site_reference': 'QA compound', 'capacity_percent': 100})
        row.action_approve()
        row.write({'actual_hours': hours, 'actual_cost': cost, 'actual_cost_reason': 'QA agreed charge', 'completion_reference': 'QA log ' + entry.name})
        row.action_prepare_actual()
        return row.actual_feed_id

    def test_plant_charges_take_the_category_terms_and_name_the_machine(self):
        facilities = self.env.ref('jakh_resources.equipment_category_facilities')
        facilities.with_user(self.finance).write({'jakh_expense_account_id': self.plant_cost.id,
                                                  'jakh_recovery_account_id': self.plant_recovery.id})
        Equipment = self.env['maintenance.equipment']
        cabin = Equipment.create({'name': 'QA site office cabin', 'serial_no': 'QA-CAB-1',
                                  'category_id': self.env.ref('jakh_resources.equipment_type_cabins').id})
        crane = Equipment.create({'name': 'QA crane own accounts', 'serial_no': 'QA-CRN-1',
                                  'category_id': self.env.ref('jakh_resources.equipment_type_mobile_cranes').id})
        Register = self.env['jakh.site.resource']
        cabin_entry = Register.create({'name': cabin.name, 'source_reference': 'QA-CAB-1', 'equipment_id': cabin.id,
                                       'cost_journal_id': self.journal.id})
        crane_entry = Register.create({'name': crane.name, 'source_reference': 'QA-CRN-1', 'equipment_id': crane.id,
                                       'cost_journal_id': self.journal.id, 'expense_account_id': self.own_cost.id,
                                       'clearing_account_id': self.plant_recovery.id})
        # The cabin's entry has no accounts: its category's defaults are used, and its cost is preliminaries.
        feed = self.booking(cabin_entry, 3, 8, 240)
        self.assertEqual((feed.cost_type, feed.journal_id, feed.expense_account_id, feed.offset_account_id),
                         ('preliminaries', self.journal, self.plant_cost, self.plant_recovery))
        # The plant register entry's own accounts win over the category's.
        crane_feed = self.booking(crane_entry, 5, 4, 800)
        self.assertEqual((crane_feed.cost_type, crane_feed.expense_account_id), ('equipment', self.own_cost))
        (feed | crane_feed).with_user(self.manager).action_accept()
        Entry = self.env['jakh.project.control.entry']
        fact = Entry.search([('source_model', '=', feed._name), ('source_id', '=', feed.id)])
        self.assertEqual((fact.equipment_id, fact.cost_type, fact.cost_source, fact.amount),
                         (cabin, 'preliminaries', 'internal_hire', 240))
        crane_fact = Entry.search([('source_model', '=', feed._name), ('source_id', '=', crane_feed.id)])
        self.assertEqual((crane_fact.equipment_id, crane_fact.cost_type), (crane, 'equipment'))
        self.assertEqual(Entry.search([('equipment_id', '=', crane.id)]), crane_fact)
        # A correction is charged to its original fact's machine. One accepted before 31 October 2026
        # names none, and neither does its correction, so the machine's totals do not go negative.
        self.env.cr.execute('UPDATE jakh_project_control_entry SET equipment_id = NULL, cost_source = NULL WHERE id = %s', [crane_fact.id])
        crane_fact.invalidate_recordset(['equipment_id', 'cost_source'])
        corrections = self.env['jakh.project.actual.feed']
        for original, reference in ((feed, 'QA-CAB-1-C'), (crane_feed, 'QA-CRN-1-C')):
            correction = self.env['jakh.project.actual.feed'].with_user(self.manager).create({
                'name': 'QA correction ' + original.name, 'source_system': 'plant', 'actual_type': 'plant', 'cost_type': False,
                'external_id': reference, 'source_reference': reference, 'project_id': self.project.id, 'wbs_id': self.wbs.id,
                'work_date': original.work_date, 'resource_reference': original.resource_reference, 'quantity': 1, 'amount': 10,
                'journal_id': original.journal_id.id, 'expense_account_id': original.expense_account_id.id,
                'offset_account_id': original.offset_account_id.id, 'effect': 'credit', 'correction_of_id': original.id,
                'correction_reason': 'QA hour charged twice.'})
            correction.action_submit(); correction.action_accept()
            corrections |= correction
        credits = Entry.search([('source_model', '=', feed._name), ('source_id', 'in', corrections.ids)], order='id')
        self.assertEqual([(fact.equipment_id, fact.cost_type, fact.cost_source, fact.amount) for fact in credits],
                         [(cabin, 'preliminaries', 'internal_hire', -10), (Equipment, 'equipment', False, -10)])
        self.assertEqual(Entry.search([('equipment_id', '=', crane.id)]), self.env['jakh.project.control.entry'])
        # Facts may also name a machine directly; one of another company is refused.
        values = dict(name='QA cabin transport', company=self.company, project=self.project, wbs=self.wbs, entry_type='commitment',
                      amount=50, source_model=self.project._name, source_id=self.project.id, source_key='qa-plant-categories:transport',
                      cost_source='transport', dimensions={'equipment_id': cabin})
        transport = Entry.with_user(self.manager)._record(**values)
        self.assertEqual((transport.equipment_id, transport.cost_source), (cabin, 'transport'))
        with self.assertRaises(ValidationError), self.cr.savepoint():
            Entry.with_user(self.manager)._record(**{**values, 'dimensions': {'equipment_id': crane}})
        other = self.env['res.company'].create({'name': 'QA sister company'})
        elsewhere = Equipment.create({'name': 'QA sister crane', 'company_id': other.id})
        with self.assertRaises(ValidationError), self.cr.savepoint():
            Entry.with_user(self.manager)._record(**{**values, 'source_key': 'qa-plant-categories:other',
                                                     'dimensions': {'equipment_id': elsewhere}})
