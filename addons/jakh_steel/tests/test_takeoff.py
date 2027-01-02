from odoo import Command
from odoo.exceptions import UserError
from odoo.tests import tagged
from odoo.tests.common import new_test_user
from odoo.tools import BinaryBytes

from . import samples
from .common import SteelCase


@tagged('post_install', '-at_install', 'jakh')
class TestTakeoff(SteelCase):
    def setUp(self):
        super().setUp()
        self.estimator = new_test_user(self.env, login='steel.estimator', groups='jakh_core.group_estimator')
        env = self.env(user=self.estimator.id)
        self.tonne = self.env.ref('uom.product_uom_ton')
        self.study = env['jakh.estimate'].create({
            'title': 'Made-up hangar', 'partner_id': self.env['res.partner'].create({'name': 'Made-up client'}).id,
            'line_ids': [Command.create({'code': 'S1', 'name': 'Structural steel', 'quantity': 1, 'uom_id': self.tonne.id})]})
        self.line = self.study.line_ids
        self.prices = env['jakh.steel.price'].create([
            {'name': 'All steel', 'steel_price': 3000, 'waste_percent': 5, 'hours': 20, 'hour_cost': 40, 'paint_price': 25, 'transport_price': 100, 'erection_price': 600},
            {'name': 'HEA', 'profile': 'HEA', 'steel_price': 3500, 'waste_percent': 0, 'hours': 10, 'hour_cost': 40}])
        self.takeoff = env['jakh.steel.takeoff'].create({'estimate_id': self.study.id, 'line_id': self.line.id})

    def test_from_the_file_to_the_price_of_the_line(self):
        self.takeoff.source = BinaryBytes(samples.CSV.encode())
        self.takeoff.action_read_file()
        rows = {(row.profile, row.length_mm): row.quantity for row in self.takeoff.row_ids}
        self.assertEqual(rows, {('HEA200', 6000): 2, ('HEB200', 4000): 1, ('PL10*200', 300): 9})
        self.takeoff.action_price()
        hea, rest = 12 * 42.3, 4 * 61.3 + 9 * 4.71
        surface = 4 * self.env['jakh.steel.section'].new({'name': 'HEB200'}).metre_surface + 9 * 2 * .3 * .2
        cost = hea * 3.5 + hea / 1000 * 400 + rest * 3 * 1.05 + rest / 1000 * (800 + 100 + 600) + surface * 25
        self.assertAlmostEqual(self.line.quantity, (hea + rest) / 1000, 4)
        self.assertAlmostEqual(self.takeoff.cost, cost, 1)
        self.assertAlmostEqual(self.line.cost_amount, cost, 0)
        # Priced again, it replaces its own resources and leaves the one typed by hand.
        self.line.write({'resource_ids': [Command.create({'name': 'Bolts', 'quantity': 1, 'unit_cost': 50})]})
        count = len(self.line.resource_ids)
        self.takeoff.action_price()
        self.assertEqual(len(self.line.resource_ids), count)

    def test_a_row_without_a_quantity_is_named(self):
        self.takeoff.source = BinaryBytes(samples.CSV.replace(';p1;1;', ';p1;;').encode())
        self.assertIn(': 4', self.takeoff.action_read_file()['params']['message'])
        self.assertEqual(len(self.takeoff.row_ids), 3)

    def test_a_tender_model_needs_no_marks(self):
        self.takeoff.source = BinaryBytes(samples.model(marks=False))
        self.takeoff.action_read_file()
        self.assertEqual({row.profile: row.quantity for row in self.takeoff.row_ids}, {'HEA200': 2, 'HEB200': 1, 'PL10*200': 9})

    def test_the_closest_price_wins(self):
        special = self.prices[0].copy({'name': 'Heavy S460', 'grade': 's460', 'weight_from': 100})
        prices = self.prices | special
        self.assertEqual(prices._match('IPE300', 'S355', 42), self.prices[0])
        self.assertEqual(prices._match('HEA200', 'S460', 42), self.prices[1])
        self.assertEqual(prices._match('HEB300', 'S460', 117), special)

    def test_what_stops_it(self):
        self.refuse(self.takeoff.action_price, UserError)
        self.takeoff.row_ids = [Command.create({'profile': 'ZS175*1.5', 'length_mm': 1000})]
        self.assertEqual(self.takeoff.unpriced, 'ZS175*1.5')
        self.refuse(self.takeoff.action_price, UserError)
        self.takeoff.row_ids.own_weight = 4.4
        self.takeoff.allowance_percent = 10
        self.assertAlmostEqual(self.takeoff.weight, 4.84, 2)
        self.takeoff.action_price()
        self.study.action_submit()
        self.refuse(self.takeoff.action_price, UserError)
        self.refuse(lambda: self.takeoff.row_ids.write({'quantity': 4}), UserError)
        self.refuse(lambda: self.takeoff.write({'allowance_percent': 4}), UserError)

    def test_a_line_in_another_unit_keeps_its_quantity(self):
        self.line.write({'uom_id': self.env.ref('uom.product_uom_unit').id, 'quantity': 4})
        self.takeoff.row_ids = [Command.create({'profile': 'hea 200', 'length_mm': 1000, 'quantity': 10})]
        self.takeoff.action_price()
        self.assertEqual(self.line.quantity, 4)
        self.assertAlmostEqual(self.line.cost_amount, 423 * 3.5 + .423 * 400, 0)
