"""No real person's name reaches Claude, and no bank account number either: collected through the
real collector, as people with the rights that show those records."""
import json

from odoo import Command
from odoo.tests import tagged
from odoo.tests.common import new_test_user

from ..lib.registry import resolve
from ..models.collect import REDACTED, Pack, Rollback, history_value
from .common import CONTEXT, AiCase


@tagged('post_install', '-at_install', 'jakh')
class TestAiPeople(AiCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        companies = {'company_id': cls.company.id, 'company_ids': [Command.set(cls.company.ids)]}
        cls.finance = new_test_user(cls.env, login='qa.ai.finance', groups='jakh_core.group_finance', context=CONTEXT, **companies)
        cls.employee = cls.env['hr.employee'].create({'name': 'Huda Saleh Al Mansoori', 'company_id': cls.company.id})

    def collect(self, user, screen):
        Collector = self.env['jakh.ai.pack'].with_user(user)
        clean = Collector._jakh_ai_screen(screen)
        holder = {}
        try:
            with self.env.cr.savepoint():
                holder.update(Collector.with_context(allowed_company_ids=clean['company_ids'])._jakh_ai_collect(clean))
                raise Rollback()
        except Rollback:
            pass
        return holder

    def sent(self, holder):
        """Everything Claude would read from the collection: the pack, the checks and the title."""
        return (json.dumps(holder['pack'], ensure_ascii=False) + json.dumps(holder['checks'], ensure_ascii=False, default=str)
                + json.dumps(holder.get('title'), ensure_ascii=False))

    def test_a_partner_bank_account_number_never_reaches_the_pack(self):
        """The reviewer's suspicion, checked on a real database: the partner form shows its bank accounts
        to invoicing roles, and a bank account's display name is its account number. Before the fix the
        number was the title of the "Banks" table row."""
        number = 'AE07' + '0331' + '2345678901234567'
        partner = self.env['res.partner'].create({'name': 'QA AI Steel Trading LLC', 'is_company': True,
                                                  'bank_ids': [Command.create({'account_number': number})]})
        holder = self.collect(self.finance, self.form_screen(partner))
        self.assertNotIn(number, self.sent(holder))
        self.assertNotIn(number[-10:], self.sent(holder))
        self.assertNotIn(number, json.dumps(holder['index'], ensure_ascii=False))
        self.assertFalse([table for table in holder['pack'].get('tables', []) if table['label'] in ('Banks', 'Bank Accounts')])
        self.assertIn('Personal data was not sent.', holder['hidden'])

    def test_the_employee_directory_is_a_help_screen(self):
        self.assertEqual(resolve(self.env, 'window', model='hr.employee.public'), 'help')
        self.assertEqual(resolve(self.env, 'window', model='hr.employee'), 'help')
        self.consent(self.manager)
        Review = self.env['jakh.ai.review'].with_user(self.manager)
        before = Review.sudo().search_count([])
        result = Review.request_review(self.list_screen('hr.employee.public'))
        self.assertEqual(result['state'], 'help')
        self.assertEqual(Review.sudo().search_count([]), before, 'Nothing collected, nothing sent')
        # Finding 21 (18 December 2026): one message, which does not claim the screen has no records.
        self.assertNotIn('purpose', result)
        self.assertIn('does not read this screen', result['message'])

    def test_a_vehicle_driver_is_a_pseudonym(self):
        if 'fleet.vehicle' not in self.env:
            self.skipTest('fleet is not installed')
        driver = self.employee.work_contact_id
        self.assertTrue(driver, 'An employee has a work contact')
        brand = self.env['fleet.vehicle.model.brand'].create({'name': 'QA AI Trucks'})
        model = self.env['fleet.vehicle.model'].create({'name': 'Tipper 8x4', 'brand_id': brand.id})
        vehicle = self.env['fleet.vehicle'].create({'model_id': model.id, 'license_plate': 'QA-AI-7', 'driver_id': driver.id,
                                                    'company_id': self.company.id})
        fleet_user = new_test_user(self.env, login='qa.ai.fleet', groups='fleet.fleet_group_manager,jakh_core.group_manager',
                                   context=CONTEXT, company_id=self.company.id, company_ids=[Command.set(self.company.ids)])
        holder = self.collect(fleet_user, self.form_screen(vehicle))
        text = self.sent(holder)
        self.assertNotIn('Huda', text)
        self.assertNotIn('Mansoori', text)
        fields_ = {field['field']: field for field in holder['pack']['main']['fields']}
        self.assertIn('driver_id', fields_)
        token = fields_['driver_id']['value']
        self.assertTrue(token.startswith('person_'))
        self.assertIn('Huda Saleh', holder['names'][token], 'Mapped back on the server for the person who asked')
        # The same person keeps one token whichever record names them.
        if 'driver_employee_id' in fields_ and fields_['driver_employee_id']['value']:
            self.assertEqual(fields_['driver_employee_id']['value'], token)

    def test_a_company_contact_person_and_a_lead_contact_name_are_pseudonyms(self):
        company = self.env['res.partner'].create({'name': 'QA AI Gulf Towers LLC', 'is_company': True})
        contact = self.env['res.partner'].create({'name': 'Omar Haddad', 'parent_id': company.id, 'type': 'contact'})
        holder = self.collect(self.manager, self.form_screen(contact))
        self.assertNotIn('Omar', self.sent(holder))
        self.assertTrue(holder['pack']['main']['title'].startswith('person_'), 'The record of a person is titled by their token')
        self.assertTrue(holder['title']['text'].startswith('person_'), 'So is the screen title Claude reads')
        holder = self.collect(self.manager, self.form_screen(company))
        self.assertNotIn('Omar', self.sent(holder), 'Neither as a row of the company\'s contacts')
        self.assertIn('QA AI Gulf Towers LLC', self.sent(holder), 'An organisation keeps its name, marked untrusted')
        self.assertEqual(holder['pack']['main'].get('trust'), 'untrusted')
        if 'crm.lead' in self.env:
            sales = new_test_user(self.env, login='qa.ai.sales', groups='sales_team.group_sale_salesman,jakh_core.group_manager',
                                  context=CONTEXT, company_id=self.company.id, company_ids=[Command.set(self.company.ids)])
            lead = self.env['crm.lead'].with_user(sales).create({'name': 'QA AI tower podium', 'contact_name': 'Mariam Al Zaabi',
                                                                 'partner_name': 'QA AI Developer LLC'})
            holder = self.collect(sales, self.form_screen(lead))
            self.assertNotIn('Mariam', self.sent(holder))
            fields_ = {field['field']: field for field in holder['pack']['main']['fields']}
            if 'contact_name' in fields_:
                self.assertTrue(fields_['contact_name']['value'].startswith('person_'))

    def test_one_person_one_token_and_tracked_people_are_pseudonyms(self):
        pack = Pack(self.env, {})
        token = pack.person(self.manager)
        self.assertEqual(pack.person(self.manager.partner_id), token, 'User and contact are one person')
        self.assertEqual(pack.person(self.employee), pack.person(self.employee.work_contact_id))
        tracking = {'old_value_integer': self.manager.id, 'new_value_integer': self.admin.id,
                    'old_value_char': self.manager.name, 'new_value_char': self.admin.name}
        item = {'type': 'many2one', 'relation': 'res.users'}
        self.assertEqual(history_value(pack, self.env, item, tracking, 'old'), token)
        self.assertTrue(history_value(pack, self.env, item, tracking, 'new').startswith('person_'))
        driver = {'type': 'many2one', 'relation': 'res.partner'}
        tracking = {'old_value_integer': self.employee.work_contact_id.id, 'new_value_integer': 0,
                    'old_value_char': self.employee.name, 'new_value_char': ''}
        self.assertEqual(history_value(pack, self.env, driver, tracking, 'old'), pack.person(self.employee))
        bank = {'type': 'many2one', 'relation': 'res.partner.bank'}
        self.assertEqual(history_value(pack, self.env, bank, {'old_value_integer': 1}, 'old'), REDACTED)

    def test_the_panel_shows_names_and_plain_words_for_check_details(self):
        """Claude reads codes and pseudonyms; the person reads labels and names (31 October 2026)."""
        Review = self.env['jakh.ai.review']
        check = {'id': 'ipc.independent_review', 'result': 'hit', 'severity': 'low', 'source': 'contract',
                 'measured': {'policy': 'not_required', 'same_person_steps': ['technical:accepted:person_2']}}
        row = Review._jakh_ai_display_checks([check], {}, {'person_2': 'Huda Saleh Al Mansoori'})[0]
        self.assertEqual(row['label'], 'Independent review of the certificate', 'The check keeps its own title')
        self.assertEqual(row['measured'], {'Contract policy': 'Independent review not required',
                                           'Steps taken by the same person': ['Technical review: Review accepted by Huda Saleh Al Mansoori']})
        self.env['res.lang']._activate_lang('ar_001')
        arabic = Review.with_context(lang='ar_001')._jakh_ai_display_checks([check], {}, {'person_2': 'Huda Saleh Al Mansoori'})[0]
        self.assertNotIn('person_2', json.dumps(arabic['measured'], ensure_ascii=False))
        self.assertNotIn('not_required', json.dumps(arabic['measured'], ensure_ascii=False))
