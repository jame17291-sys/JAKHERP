"""No car makers' trademarks (R45, owner decision of 19 November 2026: "Yes, everywhere").

The fleet app loads car makes with the car makers' logos; every database shows one neutral car badge instead, on
install and on every update of jakh_resources (data/fleet_make_data.xml). Make and model names stay as text; a make
given its own picture keeps it; the web server never serves a car maker's logo for a make or a vehicle.
"""
import io

from PIL import Image

from odoo import Command
from odoo.tests import HttpCase, TransactionCase, tagged
from odoo.tests.common import new_test_user
from odoo.tools import BinaryBytes, convert_file


def picture(record, field='image_128'):
    value = record[field]
    return value.content if value else b''


@tagged('post_install', '-at_install', 'jakh')
class TestNeutralCarMakes(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Makes = cls.env['fleet.vehicle.model.brand']
        cls.logos = cls.Makes._jakh_maker_logos()
        cls.badge = cls.Makes._jakh_neutral_badge()

    def test_installed_database_shows_no_maker_logo(self):
        self.assertGreaterEqual(len(self.logos), 60, "the fleet app's car makes are read from its own data file")
        self.assertFalse(self.Makes._jakh_makes_showing_maker_logos(), 'no make shows a car maker\'s logo after install')
        audi = self.env.ref('fleet.brand_audi')
        self.assertEqual(picture(audi), self.badge, 'the neutral badge')
        self.assertEqual(audi.name, 'Audi', 'the make stays as text')
        self.assertTrue(self.badge.startswith(b'\x89PNG') and len(self.badge) < 8 * 1024)
        self.assertNotIn(self.badge, set(self.logos.values()))

    def test_upgrade_replaces_maker_logos_and_keeps_own_pictures(self):
        """As an existing database's upgrade (or an update of the fleet app, which updates this module too)."""
        toyota, bmw, volvo = (self.env.ref('fleet.brand_%s' % name) for name in ('toyota', 'bmw', 'volvo'))
        for make in (toyota, bmw):
            make.image_128 = BinaryBytes(self.logos[make.id], filename='maker.png')   # as the fleet app loads it
        volvo.image_128 = BinaryBytes(self._own_picture(), filename='own.png')        # a customer's own picture
        own_picture = picture(volvo)
        self.assertEqual(set(self.Makes._jakh_makes_showing_maker_logos().ids), {toyota.id, bmw.id})
        convert_file(self.env, 'jakh_resources', 'data/fleet_make_data.xml', {}, mode='update', noupdate=False)
        self.assertEqual((picture(toyota), picture(bmw)), (self.badge, self.badge))
        self.assertEqual(picture(volvo), own_picture, "a make's own picture is kept")
        self.assertEqual((toyota.name, bmw.name, volvo.name), ('Toyota', 'BMW', 'Volvo'))
        self.assertFalse(self.Makes._jakh_makes_showing_maker_logos())
        self.assertEqual(self.Makes._jakh_neutral_makes(), 0, 'running it again changes nothing')

    def _own_picture(self):
        out = io.BytesIO()
        Image.new('RGB', (64, 64), '#2E6DA4').save(out, 'PNG')
        return out.getvalue()


@tagged('post_install', '-at_install', 'jakh')
class TestNeutralCarMakesServed(HttpCase):
    def test_no_maker_logo_is_served_for_makes_or_vehicles(self):
        Makes = self.env['fleet.vehicle.model.brand']
        logos, badge = Makes._jakh_maker_logos(), Makes._jakh_neutral_badge()
        company = self.env.company
        new_test_user(self.env, login='qa.fleet.reader', groups='base.group_user,fleet.fleet_group_user',
                      context={'no_reset_password': True}, company_id=company.id, company_ids=[Command.set(company.ids)])
        toyota = self.env.ref('fleet.brand_toyota')
        model = self.env['fleet.vehicle.model'].create({'name': 'QA Hilux', 'brand_id': toyota.id})
        vehicle = self.env['fleet.vehicle'].create({'model_id': model.id, 'license_plate': 'QA 1', 'company_id': company.id})
        self.authenticate('qa.fleet.reader', 'qa.fleet.reader')
        served = {}
        for make_id in sorted(logos):
            response = self.url_open('/web/image/fleet.vehicle.model.brand/%d/image_128' % make_id)
            self.assertEqual(response.status_code, 200)
            served[make_id] = response.content
        self.assertFalse([make_id for make_id, data in served.items() if data in set(logos.values())], "a car maker's logo was served")
        self.assertEqual(set(served.values()), {badge})
        for path in ('/web/image/fleet.vehicle/%d/image_128' % vehicle.id, '/web/image/fleet.vehicle.model/%d/image_128' % model.id):
            response = self.url_open(path)
            self.assertEqual((response.status_code, response.content), (200, badge), path)
