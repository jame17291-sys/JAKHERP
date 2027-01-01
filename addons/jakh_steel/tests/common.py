"""A made-up steel project: the office reads the list, another person issues it, and the workshop, Quality, stores and site do their part."""
from odoo import Command
from odoo.addons.jakh_manufacturing.tests.test_trades import TradeCase
from odoo.tests import TransactionCase
from odoo.tests.common import new_test_user
from odoo.tools import BinaryBytes

from . import samples


class SteelUsers:
    def make_users(self):
        def user(login, groups):
            return new_test_user(self.env, login='steel.' + login, groups=groups)
        self.office, self.head = user('office', 'jakh_core.group_technical'), user('head', 'jakh_core.group_manager')
        self.cutter, self.quality = user('cutter', 'mrp.group_mrp_user'), user('quality', 'jakh_core.group_quality')
        self.store, self.site_manager = user('store', 'jakh_core.group_storekeeper'), user('site', 'jakh_core.group_project_manager')

    def refuse(self, work, error=Exception):
        with self.assertRaises(error), self.cr.savepoint():
            work()

    def read_list(self, project, raw=None, name='list.csv', **values):
        found = self.env['jakh.steel.list'].with_user(self.office).create(dict(
            {'title': 'Frame', 'project_id': project.id, 'source': BinaryBytes(raw or samples.CSV.encode()), 'source_name': name}, **values))
        found.action_read_file()
        return found

    def issue(self, parts_list):
        parts_list.with_user(self.head).action_issue()
        return parts_list.piece_ids.sorted(lambda piece: (piece.mark_id.name, piece.number))

    def to_quality(self, pieces):
        pieces.with_user(self.cutter).action_step('made')
        pieces.with_user(self.quality).action_pass()


class SteelCase(SteelUsers, TransactionCase):
    def setUp(self):
        super().setUp()
        self.make_users()
        self.project = self.env['project.project'].create({'name': 'Made-up hangar', 'company_id': self.env.company.id, 'privacy_visibility': 'employees'})


class SteelBatchCase(SteelUsers, TradeCase):
    """A steel batch that made two beams in one lot, from one heat that needs a certificate."""

    def setUp(self):
        super().setUp()
        self.make_users()
        mm = self.env.ref('uom.product_uom_millimeter')
        self.section = self.item('HEA 200', 0.1, unit=mm)
        self.section.needs_certificate = True
        self.stocked(self.section, 24000, 'HEAT-7')
        self.steel_heat = self.env['stock.lot'].search([('name', '=', 'HEAT-7'), ('product_id', '=', self.section.id)])
        beam = self.item('Beam B1', finished=True)
        recipe = self.recipe(beam, 'B1-A', [(self.section, 6000, None)], [('Saw', 60, 15), ('Weld', 110, 60)])
        self.job('Steel frame', recipe, 2, 0, trade='steel', specification='HEA200, S355', mass_kg=272, width_mm=200, height_mm=6000)
        self.start()

    def make_beams(self):
        self.check(self.release, 'IN-1')
        self.beams = self.lot('BEAMS-1')
        self.finish(self.order, self.beams, 2)
        self.checker.write(dict(process_ref='WS-1', cut_ref='CUT-1', stock_mm=12000, parts_mm=12000, remnant_mm=0, loss_mm=0, finish_ref='DFT-1'))

    def certificate(self, **values):
        return self.env['jakh.steel.certificate'].with_user(self.store).create(dict(
            {'name': 'MC-1', 'heats': 'HEAT-7', 'file': BinaryBytes(PDF), 'filename': 'mc.pdf', 'lot_ids': [Command.set(self.steel_heat.ids)]}, **values))

    def accepted(self, **values):
        found = self.certificate(**values)
        found.with_user(self.quality).action_accept()
        return found


def blank_pdf():
    import io
    from PIL import Image
    raw = io.BytesIO()
    Image.new('RGB', (60, 80), 'white').save(raw, 'PDF')
    return raw.getvalue()


PDF = blank_pdf()
