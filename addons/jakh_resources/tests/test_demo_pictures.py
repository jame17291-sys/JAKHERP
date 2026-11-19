"""Demo pictures (R45, 18 November 2026): every person, organisation, product and vehicle make that shows a picture
gets one, drawn locally; nothing already pictured is replaced; administrators keep their own; accounting untouched.

Fresh synthetic database only. The demo phase's helpers (scripts/demo_r45_pictures.py: plan, apply, team_pictures)
run here on synthetic records; the whole phase (run/verify, demonstration database only) runs in the release's demo
phase on the copy of the live data.
"""
import importlib
import io
from pathlib import Path
import sys

from odoo import Command
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user
from odoo.tools import BinaryBytes

SCRIPTS = Path(__file__).resolve().parents[3] / 'scripts'


def phase():
    if str(SCRIPTS) not in sys.path:
        sys.path.insert(0, str(SCRIPTS))
    return importlib.import_module('demo_r45_pictures')


def picture(record, field='image_1920'):
    value = record[field]
    return value.content if value else b''


@tagged('post_install', '-at_install', 'jakh')
class TestDemoPictures(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        context = {'no_reset_password': True, 'mail_create_nolog': True, 'tracking_disable': True}
        cls.administrator = new_test_user(cls.env, login='qa.pictures.administrator', groups='base.group_system', context=context,
                                          company_id=cls.company.id, company_ids=[Command.set(cls.company.ids)])
        cls.director = cls.designation('director', 'qa.pictures.director')
        Department = cls.env['hr.department']
        site = Department.create({'name': 'Site', 'company_id': cls.company.id})
        office = Department.create({'name': 'HR & Admin', 'company_id': cls.company.id})
        Employee = cls.env['hr.employee'].with_context(tracking_disable=True)
        cls.boss = Employee.create({'name': 'Khalid Pictures', 'job_title': 'Operations Director', 'company_id': cls.company.id,
                                    'user_id': cls.director.id})
        cls.foreman = Employee.create({'name': 'Arif Pictures', 'job_title': 'General Foreman', 'department_id': site.id,
                                       'company_id': cls.company.id, 'parent_id': cls.boss.id})
        cls.officer = Employee.create({'name': 'Layla Pictures', 'job_title': 'HR Officer', 'department_id': office.id,
                                       'company_id': cls.company.id, 'parent_id': cls.boss.id})
        cls.chosen = phase().drawing.product('box', 'a picture someone chose')
        cls.officer.image_1920 = BinaryBytes(cls.chosen, filename='chosen.png')
        cls.admin_self = Employee.create({'name': 'QA Pictures Administrator', 'company_id': cls.company.id,
                                          'user_id': cls.administrator.id})
        # The same person's other account (as a View-as account is): same name, same face.
        cls.persona = new_test_user(cls.env, login='view-as.qa_pictures', groups='base.group_user', context=context, name='Khalid Pictures',
                                    company_id=cls.company.id, company_ids=[Command.set(cls.company.ids)])
        Partner = cls.env['res.partner'].with_context(tracking_disable=True)
        cls.supplier = Partner.create({'name': 'QA Steel Rebar Trading', 'supplier_rank': 1, 'company_id': cls.company.id})
        cls.contact = Partner.create({'name': 'Maya Pictures', 'parent_id': cls.supplier.id, 'company_id': cls.company.id})
        Template = cls.env['product.template'].with_context(tracking_disable=True)
        cls.concrete = Template.create({'name': 'QA Ready-mix concrete C40 (m³)', 'type': 'consu', 'company_id': cls.company.id})
        cls.pictured = Template.create({'name': 'QA pictured product', 'type': 'consu', 'company_id': cls.company.id,
                                        'image_1920': BinaryBytes(cls.chosen, filename='chosen.png')})
        brand = cls.env['fleet.vehicle.model.brand'].create({'name': 'QA Falcon Motors'})
        model = cls.env['fleet.vehicle.model'].create({'name': 'Double-cab pickup 4x4', 'brand_id': brand.id, 'vehicle_type': 'car'})
        cls.vehicle = cls.env['fleet.vehicle'].create({'model_id': model.id, 'license_plate': 'QA 48213', 'company_id': cls.company.id})
        cls.brand = brand
        # Car makes the engine ships with real car makers' logos; one was given its own picture by the customer.
        cls.engine_make = cls.env.ref('fleet.brand_audi', raise_if_not_found=False)
        cls.own_make = cls.env.ref('fleet.brand_bmw', raise_if_not_found=False)
        if cls.own_make:
            cls.own_make.image_128 = BinaryBytes(cls.chosen, filename='own-make.png')

    @classmethod
    def designation(cls, code, login):
        preset = cls.env['jakh.access.preset'].search([('code', '=', code)], limit=1)
        wizard = cls.env['jakh.access.setup'].with_user(cls.administrator).create({
            'preset_id': preset.id, 'company_ids': [Command.set(cls.company.ids)], 'company_id': cls.company.id,
            'project_scope': 'company', 'name': 'QA ' + login, 'login': login, 'email': False, 'designation': 'QA ' + code,
            'lang': 'en_US', 'reason': 'Synthetic demo pictures acceptance'})
        wizard.action_preview()
        wizard.action_apply()
        return wizard.target_user_id

    def apply(self):
        demo = phase()
        self.env.flush_all()
        protected = demo.protected_digest(self.env)
        moves = self.env['account.move'].search_count([])
        planned = demo.plan(self.env)
        written, replaced, kept, largest = demo.apply(self.env, planned)
        self.assertEqual(demo.protected_digest(self.env), protected, 'accounting and project control are byte-identical')
        self.assertEqual(self.env['account.move'].search_count([]), moves)
        self.assertLessEqual(largest, demo.drawing.LIMIT)
        return demo, planned, written, replaced, kept

    def test_people_get_one_portrait_each_and_chosen_pictures_stay(self):
        before_boss = picture(self.boss)
        before_admin = picture(self.admin_self)
        self.assertTrue(phase().is_placeholder(picture(self.director.partner_id)) or not picture(self.director.partner_id),
                        'a new account carries only the initials placeholder, or nothing')
        demo, planned, written, replaced, kept = self.apply()
        face = picture(self.boss)
        self.assertTrue(face.startswith(b'\x89PNG'), 'the employee has a drawn portrait')
        self.assertNotEqual(face, before_boss)
        self.assertEqual(picture(self.director.partner_id), face, "the employee's account shows the same portrait")
        self.assertEqual(picture(self.persona.partner_id), face, 'another account of the same person shows the same portrait')
        self.assertEqual(picture(self.foreman.work_contact_id), picture(self.foreman), 'the work contact shows the portrait')
        self.assertEqual(picture(self.officer), self.chosen, 'a picture someone chose is never replaced')
        self.assertEqual(picture(self.admin_self), before_admin, "an administrator's employee record gets no fictional face")
        self.assertFalse(picture(self.admin_self).startswith(b'\x89PNG'))
        self.assertNotIn(self.administrator.partner_id.id, planned[('res.partner', 'image_1920')])
        spec = planned[('hr.employee', 'image_1920')][self.foreman.id]
        self.assertEqual(spec[1]['hat'], 'yellow', 'a foreman wears a yellow hard hat')
        self.assertIsNone(planned[('hr.employee', 'image_1920')][self.officer.id][1]['hat'], 'office staff wear no hard hat')
        self.assertEqual(demo.draw(spec), picture(self.foreman), 'drawing it again gives the same bytes')
        self.assertEqual(demo.still_missing(self.env, planned), {})

    def test_organisations_products_and_vehicle_makes(self):
        demo, planned, written, replaced, kept = self.apply()
        self.assertEqual(planned[('res.partner', 'image_1920')][self.supplier.id], ('logo', {'seed': self.supplier.name, 'mark': 'beam'}))
        self.assertEqual(planned[('res.partner', 'image_1920')][self.contact.id][0], 'portrait', 'a contact person gets a portrait')
        self.assertTrue(picture(self.supplier).startswith(b'\x89PNG'))
        self.assertEqual(planned[('product.template', 'image_1920')][self.concrete.id][1]['motif'], 'concrete')
        self.assertTrue(picture(self.concrete).startswith(b'\x89PNG'))
        self.assertTrue(picture(self.concrete.product_variant_id).startswith(b'\x89PNG'), 'the variant shows its product picture')
        self.assertEqual(picture(self.pictured), self.chosen)
        self.assertEqual(planned[('fleet.vehicle.model.brand', 'image_128')][self.brand.id], ('vehicle', {'type': 'pickup', 'seed': 'QA Falcon Motors'}))
        self.assertTrue(picture(self.vehicle, 'image_128').startswith(b'\x89PNG'), "the vehicle shows its make's picture")
        self.assertGreaterEqual(kept['product.template'], 1)

    def test_no_car_makers_logo_is_left(self):
        if not self.engine_make:
            self.skipTest('The engine ships no car makes in this database')
        demo = phase()
        logos = demo.engine_make_logos(self.env)
        self.assertIn(self.engine_make.id, logos)
        self.assertEqual(picture(self.engine_make, 'image_128'), logos[self.engine_make.id], 'before: the car maker\'s logo')
        own_before = picture(self.own_make, 'image_128') if self.own_make else b''
        demo, planned, written, replaced, kept = self.apply()
        self.assertEqual(planned[('fleet.vehicle.model.brand', 'image_128')][self.engine_make.id], ('make', {}))
        neutral = picture(self.engine_make, 'image_128')
        self.assertTrue(neutral.startswith(b'\x89PNG'))
        self.assertNotEqual(neutral, logos[self.engine_make.id], 'no car maker\'s trademark')
        self.assertEqual(self.engine_make.name, 'Audi', 'the make stays as text')
        self.assertEqual(demo.makers_logos_left(self.env), [])
        if self.own_make:
            self.assertEqual(picture(self.own_make, 'image_128'), own_before, "a make's own picture is kept (stored at 128 px)")
            self.assertNotEqual(own_before, logos.get(self.own_make.id))
        self.assertEqual(planned[('fleet.vehicle.model.brand', 'image_128')][self.brand.id][0], 'vehicle',
                         "a demo vehicle's make keeps its vehicle-type badge")

    def test_my_team_and_directory_read_the_pictures_with_the_readers_access(self):
        demo, planned, written, replaced, kept = self.apply()
        unpictured = set(self.env['hr.employee'].with_context(active_test=False).search(
            [('user_id', 'in', demo.system_users(self.env).ids)]).ids)
        self.assertIn(self.admin_self.id, unpictured)
        languages = ['en_US'] + (['ar_001'] if self.env['res.lang']._lang_get('ar_001') else [])
        for lang in languages:
            page = demo.team_pictures(self.env, self.director, lang, unpictured)
            self.assertEqual(page['team'], 2, lang)
            self.assertEqual(page['team_with_pictures'], page['team'], lang)
            self.assertTrue(page['links_to_avatar'])
            self.assertEqual(page['directory_with_pictures'], page['directory'], lang)
