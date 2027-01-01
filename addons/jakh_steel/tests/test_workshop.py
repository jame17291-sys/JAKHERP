from odoo import Command
from odoo.exceptions import AccessError, UserError
from odoo.tests import HttpCase, tagged
from odoo.tools import BinaryBytes

from . import samples
from .common import SteelBatchCase, SteelCase

BEAM = b'Mark,Qty,Profile,Length,Grade\nB1,2,HEA200,6000,S355\n'


@tagged('post_install', '-at_install', 'jakh')
class TestPieces(SteelCase):
    def setUp(self):
        super().setUp()
        self.beam, self.second, self.column = self.issue(self.read_list(self.project))
        self.screen = self.env['jakh.steel.screen']

    def test_scans_follow_the_work(self):
        screen = self.screen.with_user(self.cutter)
        self.assertEqual(screen.get_start()['modes'], ['work'])
        label = self.beam._jakh_label_code()
        self.assertIn('/jakh/scan/steel/%s' % self.beam.id, label)
        found = screen.scan('work', label, 'cut')
        self.assertEqual((found['piece']['name'], self.beam.stage), ('B1/1', 'cut'))
        self.refuse(lambda: screen.scan('work', label, 'cut'), UserError)
        screen.scan('work', 'b1/1', 'made')  # Typed by hand.
        self.refuse(lambda: screen.scan('work', 'B1/9', 'made'), UserError)
        self.refuse(lambda: screen.scan('work', 'B1%', 'made'), UserError)
        self.refuse(lambda: screen.scan('work', label, 'passed'), UserError)
        self.refuse(lambda: screen.scan('up', label), AccessError)
        self.refuse(self.beam.with_user(self.cutter).action_pass, AccessError)
        self.beam.with_user(self.quality).action_pass()
        self.assertEqual(self.beam.step_ids.sorted('id').mapped('user_id'), self.cutter | self.quality)
        self.refuse(lambda: screen.scan('work', label, 'finished'), UserError)
        self.assertAlmostEqual(self.beam.list_id.progress, 100 * self.beam.weight / sum((self.beam | self.second | self.column).mapped('weight')), 3)

    def test_whoever_worked_on_it_does_not_pass_it(self):
        self.quality.group_ids |= self.env.ref('mrp.group_mrp_user')
        self.beam.with_user(self.quality).action_step('made')
        self.refuse(self.beam.with_user(self.quality).action_pass, AccessError)

    def test_a_wrong_scan_is_corrected_and_stays_in_the_history(self):
        self.beam.with_user(self.cutter).action_step('made')
        self.refuse(self.beam.with_user(self.cutter).action_back, AccessError)
        self.beam.with_user(self.head).action_back()
        self.assertEqual((self.beam.stage, len(self.beam.step_ids)), ('planned', 2))
        self.refuse(lambda: self.beam.step_ids.sudo().unlink(), AccessError)

    def test_labels_print(self):
        action = (self.beam | self.second).with_user(self.cutter).action_print_labels()
        html = self.env['ir.actions.report']._render_qweb_html(action['report_name'], (self.beam | self.second).ids)[0].decode()
        self.assertIn('B1/2', html)
        self.assertEqual(html.count('data:image/png'), 2)


@tagged('post_install', '-at_install', 'jakh')
class TestBatchPieces(SteelBatchCase):
    def pieces(self):
        found = self.read_list(self.project, BEAM)
        found.mark_ids.release_id = self.release.sudo(False)
        return self.issue(found)

    def test_the_lot_decision_is_the_piece_decision(self):
        pieces = self.pieces()
        self.make_beams()
        pieces.with_user(self.cutter).action_step('made')
        self.refuse(pieces.with_user(self.quality).action_pass, UserError)  # No lot yet.
        self.refuse(lambda: pieces.with_user(self.head).write({'lot_id': self.steel_heat.id}), UserError)
        pieces.with_user(self.head).write({'lot_id': self.beams.id})
        pieces.invalidate_recordset()  # The drawing office opens the piece too, and reads no lots.
        self.assertEqual(pieces[0].with_user(self.office).web_read({'lot_choice_ids': {}, 'lot_id': {'fields': {'display_name': {}}}})[0]['lot_id']['display_name'], 'BEAMS-1')
        self.refuse(pieces.with_user(self.quality).action_pass, UserError)  # Its inspection is open.
        self.accepted()
        self.decide(self.beams, 'pass', 'QC-1')
        pieces.with_user(self.quality).action_pass()
        self.assertEqual(set(pieces.mapped('stage')), {'passed'})

    def test_the_operator_gets_the_drawing_and_the_machine_files(self):
        pieces = self.pieces()
        source = pieces.list_id
        source.write({'machine_upload': BinaryBytes(samples.dstv('B1')), 'machine_upload_name': 'B1.nc1'})
        source.action_add_machine_files()
        screen = self.env['jakh.workshop.screen'].with_user(self.cutter)
        work = self.order.workorder_ids[0]
        shown = screen.get_details(work.id)
        self.assertEqual([(row['name'], row['count'], row['fits']) for row in shown['machine_files']], [('B1', 2, True)])
        self.assertIn(str(source.machine_file_ids.id), screen.take_machine_files(work.id))
        self.assertEqual(source.machine_file_ids.taken_by, self.cutter)
        self.assertEqual([(row['name'], row['kind']) for row in shown['drawing_files']], [('R1.txt', 'file')])
        self.assertEqual(shown['drawing_notice'], '')
        for text in (pieces[0]._jakh_label_code(), ' b1/2 ', self.order.name):
            self.assertEqual(screen.read_label(text)['work'], work.id)
        self.refuse(lambda: screen.read_label('B1/9'), UserError)


@tagged('post_install', '-at_install', 'jakh')
class TestSteelDownloads(SteelCase, HttpCase):
    def test_only_people_of_the_project_get_the_files(self):
        found = self.read_list(self.project, samples.model(), 'frame.ifc')
        found.write({'machine_upload': BinaryBytes(samples.dstv()), 'machine_upload_name': 'p1.nc1'})
        found.action_add_machine_files()
        pieces, files = self.issue(found), found.machine_file_ids.sudo()
        for user in (self.cutter, self.store):
            user.password = user.login
        self.authenticate(self.cutter.login, self.cutter.login)
        answer = self.url_open('/jakh/steel/model/%s' % found.id)
        self.assertEqual((answer.status_code, len(answer.json())), (200, 3))
        answer = self.url_open('/jakh/steel/machine-files?ids=%s' % files.id)
        self.assertEqual((answer.content, answer.headers['Content-Disposition'].split(';')[0]), (samples.dstv(), 'attachment'))
        self.assertEqual(found.machine_file_ids.taken_by, self.cutter)
        answer = self.url_open('/jakh/scan/steel/%s' % pieces[0].id, allow_redirects=False)
        self.assertIn('/odoo/jakh.steel.piece/%s' % pieces[0].id, answer.headers['Location'])
        self.assertEqual(self.url_open('/jakh/steel/model/999999').status_code, 404)
        self.project.write({'privacy_visibility': 'followers', 'message_partner_ids': [Command.clear()]})
        self.assertEqual(self.url_open('/jakh/steel/model/%s' % found.id).status_code, 404)
        self.assertEqual(self.url_open('/jakh/steel/machine-files?ids=%s' % files.id).status_code, 404)
