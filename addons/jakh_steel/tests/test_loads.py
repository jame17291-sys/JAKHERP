from odoo import Command
from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged

from .common import SteelCase


@tagged('post_install', '-at_install', 'jakh')
class TestLoads(SteelCase):
    def setUp(self):
        super().setUp()
        self.pieces = self.issue(self.read_list(self.project))
        self.beam, self.second, self.column = self.pieces
        self.load = self.env['jakh.steel.load'].with_user(self.store).create({'project_id': self.project.id, 'truck': 'TRUCK-1'})
        self.out, self.into = self.env['jakh.steel.screen'].with_user(self.store), self.env['jakh.steel.screen'].with_user(self.site_manager)

    def scan_out(self, piece, load=None):
        return self.out.scan('out', piece._jakh_label_code(), load_id=(load or self.load).id)['load']

    def scan_in(self, piece, **values):
        return self.into.scan('in', piece._jakh_label_code(), load_id=self.load.id, **values)['load']

    def test_out_of_the_workshop_and_in_at_the_site(self):
        self.refuse(lambda: self.scan_out(self.beam), UserError)  # Quality has not passed it.
        self.to_quality(self.pieces)
        self.load.action_add_ready()
        self.assertEqual(len(self.load.line_ids), 3)
        shown = self.scan_out(self.beam)
        self.assertEqual((shown['loaded'], shown['count'], self.load.state, self.beam.stage), (1, 3, 'loading', 'loaded'))
        self.refuse(lambda: self.scan_out(self.beam), UserError)
        self.scan_out(self.second)
        self.refuse(lambda: self.scan_in(self.beam), UserError)  # It is still at the workshop.
        self.refuse(lambda: self.load.with_user(self.cutter).action_leave(), AccessError)
        self.load.action_leave()
        self.assertEqual(self.load.line_ids.piece_id, self.beam | self.second)  # The column was not loaded, and it is free again.
        self.assertEqual(self.column.stage, 'passed')
        self.refuse(lambda: self.load.write({'truck': 'X'}), UserError)
        self.refuse(lambda: self.scan_in(self.column), UserError)
        self.assertEqual(self.scan_in(self.beam)['received'], 1)
        self.assertEqual(self.scan_in(self.second)['state'], 'arrived')  # The last piece closes the list.
        self.beam.with_user(self.site_manager).action_erected()
        self.assertEqual((self.beam.stage, self.load.problem_count), ('erected', 0))

    def test_missing_and_damaged_pieces_wait_for_a_decision(self):
        self.to_quality(self.pieces)
        for piece in self.pieces:
            self.scan_out(piece)
        self.load.action_leave()
        self.refuse(lambda: self.scan_in(self.beam, condition='damaged'), UserError)
        self.scan_in(self.beam, condition='damaged', note='Bent flange')
        self.load.with_user(self.site_manager).action_arrived()
        self.assertEqual((self.load.state, self.load.problem_count), ('arrived', 3))
        self.assertEqual((self.beam.state, self.beam.problem, self.second.state), ('hold', 'Bent flange', 'hold'))
        self.assertEqual(self.second.problem, 'Missing from %s' % self.load.name)
        self.env['res.lang']._activate_lang('ar_001')
        self.assertEqual(self.second.with_context(lang='ar_001').problem, 'مفقودة من %s' % self.load.name)
        self.refuse(self.beam.with_user(self.site_manager).action_erected, UserError)
        self.scan_in(self.second)  # It turned up later.
        self.assertEqual((self.second.state, self.second.stage), ('live', 'site'))
        self.beam.with_user(self.store).action_return()
        self.assertEqual((self.beam.stage, self.beam.state), ('cut', 'live'))
        self.column.with_user(self.head).action_drop()
        fresh = self.column.list_id.piece_ids.filtered(lambda piece: piece.name == 'C1/2')
        self.assertEqual((self.column.state, fresh.stage), ('cancelled', 'planned'))

    def test_the_truck_has_a_limit(self):
        self.to_quality(self.pieces)
        self.load.limit_kg = 300
        self.load.action_add_ready()
        self.assertEqual(len(self.load.line_ids), 1)
        self.scan_out(self.beam)
        with self.assertRaisesRegex(UserError, '300'), self.cr.savepoint():
            self.scan_out(self.second)
        self.out.take_off(self.load.id, self.beam.id)
        self.assertEqual((self.beam.stage, len(self.load.line_ids)), ('passed', 0))

    def test_one_piece_is_on_one_truck(self):
        self.to_quality(self.beam)
        self.scan_out(self.beam)
        other = self.load.create({'project_id': self.project.id})
        self.refuse(lambda: self.scan_out(self.beam, other), UserError)
        self.load.action_cancel()
        self.assertEqual((self.beam.stage, self.load.state), ('passed', 'cancelled'))
        self.scan_out(self.beam, other)
        self.refuse(other.action_leave, UserError)  # It has no truck number.
        project = self.project.copy({'name': 'Another'})
        self.refuse(lambda: self.load.create({'project_id': project.id, 'line_ids': [Command.create({'piece_id': self.beam.id})]}), UserError)
        self.refuse(lambda: other.line_ids.write({'received_on': '2027-01-01'}), AccessError)
        self.refuse(other.line_ids.unlink, UserError)

    def test_a_label_opens_its_list_and_the_sheet_prints(self):
        self.to_quality(self.beam)
        self.scan_out(self.beam)
        found = self.out.scan('work', self.load._jakh_label_code())
        self.assertEqual((found['mode'], found['load']['id']), ('out', self.load.id))
        html = self.env['ir.actions.report']._render_qweb_html('jakh_steel.load_sheet', self.load.ids)[0].decode()
        for word in (self.load.name, 'TRUCK-1', 'B1/1'):
            self.assertIn(word, html)
