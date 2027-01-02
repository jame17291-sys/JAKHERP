import io
import json
import gzip
import zipfile

from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged
from odoo.tools import BinaryBytes

from . import samples
from .common import SteelCase


@tagged('post_install', '-at_install', 'jakh')
class TestPartsList(SteelCase):
    def test_a_table_becomes_assemblies_parts_and_pieces(self):
        found = self.read_list(self.project)
        self.assertEqual((found.mark_count, found.assembly_count, found.unweighed), (2, 3, 0))
        # B1: 6 m HEA200 and 4 plates. C1: 4 m HEB200 and 1 plate.
        self.assertAlmostEqual(found.total_weight, 2 * (6 * 42.3 + 4 * 4.71) + 4 * 61.3 + 4.71, 1)
        self.assertEqual(sum(found.part_ids.filtered(lambda part: part.name == 'p2').mapped('total')), 9)
        self.assertFalse(found.piece_ids)
        self.refuse(found.action_issue, AccessError)  # Whoever read the file does not send it.
        pieces = self.issue(found)
        self.assertEqual(pieces.mapped('name'), ['B1/1', 'B1/2', 'C1/1'])
        self.assertEqual((found.state, found.issued_by), ('issued', self.head))
        self.refuse(lambda: found.write({'title': 'Other'}), UserError)
        self.refuse(lambda: found.mark_ids.write({'quantity': 9}), AccessError)
        self.refuse(lambda: found.part_ids.with_user(self.head).write({'length_mm': 9}), AccessError)
        self.refuse(lambda: pieces.with_user(self.head).write({'stage': 'passed'}), AccessError)
        self.refuse(found.with_user(self.head).unlink, UserError)

    def test_a_quantity_is_never_guessed_in_silence(self):
        with self.assertRaisesRegex(UserError, 'Row 4.*p1 is 0'), self.cr.savepoint():
            self.read_list(self.project, samples.CSV.replace(';p1;1;', ';p1;0;').encode())
        found = self.read_list(self.project, samples.CSV.replace(';p1;1;', ';p1;;').encode())
        self.assertIn('no quantity, so each counts as one: 4', found.notes)
        self.env['res.lang']._activate_lang('ar_001')
        self.assertRegex(found.with_context(lang='ar_001').notes, '^هذه الصفوف بلا كمية.*: 4$')

    def test_a_model_holds_the_list_and_the_shapes(self):
        found = self.read_list(self.project, samples.model(), 'frame.ifc')
        table = self.read_list(self.project)
        self.assertEqual(found.mark_ids.mapped('fingerprint'), table.mark_ids.mapped('fingerprint'))
        self.assertTrue(found.has_model)
        pieces = self.issue(found)
        self.assertEqual(len(set(pieces.mapped('guid'))), 3)
        self.assertEqual(pieces.mapped('phase'), ['1', '1', '1'])
        shapes = json.loads(gzip.decompress(found.sudo().shapes.content))
        self.assertEqual({shape[0] for shape in shapes}, set(pieces.mapped('guid')))
        screen = self.env['jakh.steel.screen'].with_user(self.cutter).get_model(self.project.id)
        self.assertEqual((screen['project']['id'], len(screen['pieces']), len(screen['sources'])), (self.project.id, 3, 1))
        self.refuse(lambda: self.read_list(self.project, samples.model(marks=False), 'x.ifc'), UserError)

    def test_a_table_takes_its_picture_from_a_separate_model(self):
        found = self.read_list(self.project)
        pieces = self.issue(found)
        self.assertFalse(any(pieces.mapped('guid')))
        found.model_file = BinaryBytes(samples.model())
        found.action_read_model()
        self.assertTrue(all(pieces.mapped('guid')))

    def test_the_messages_name_the_problem(self):
        for raw, words in ((b'a,b\n1,2\n', 'heading row'), (b'Mark,Qty,Profile,Length\nB1,1,IPE300,abc\n', 'Row 2'), (b'\0\1\2', 'cannot be read|Use Excel'), (b'PK\3\4xx', 'Use Excel')):
            with self.assertRaisesRegex(UserError, words), self.cr.savepoint():
                self.read_list(self.project, raw)

    def test_what_drawing_programs_really_send(self):
        found = self.read_list(self.project, b'Assembly,Part,Qty,Profile,Length\nB1,p1,18,IPE300,5500\n')
        self.assertIn('each counts as one', found.notes)
        loose = samples.model(marks=False).replace(b'IFCELEMENTASSEMBLY', b'IFCGROUPOFTHINGS')
        for raw, word in ((loose, 'loose parts'), (samples.model().replace(b"'C1'", b"'C1(?)'"), 'out of date'),
                          (b'Mark,Qty,Profile,Length\nB1(?),1,IPE300,5500\n', 'out of date')):
            with self.assertRaisesRegex(UserError, word):
                self.read_list(self.project, raw)

    def test_a_section_without_a_weight_waits(self):
        raw = b'Mark,Qty,Profile,Length\nZ1,1,ZS175*1.5,1000\n'
        found = self.read_list(self.project, raw)
        self.assertIn('ZS175*1.5', found.notes)
        self.refuse(found.with_user(self.head).action_issue, UserError)
        self.env['jakh.steel.section'].with_user(self.office).create({'name': 'zs 175x1,5', 'own_weight': 4.416})
        found.action_read_file()
        self.assertAlmostEqual(found.total_weight, 4.4, 1)
        self.issue(found)

    def test_a_revision_keeps_progress_and_stops_what_changed(self):
        first = self.read_list(self.project)
        beam, second, column = self.issue(first)
        (beam | column).with_user(self.cutter).action_step('cut')
        # C1 gets longer, B1 stays, and one more B1 is needed.
        raw = samples.CSV.replace('C1;;1', 'C1;;1').replace('HEB 200;S355;4000', 'HEB 200;S355;4500').replace('B1;;2', 'B1;;3').encode()
        self.refuse(lambda: self.read_list(self.project, raw).with_user(self.head).action_issue(), UserError)  # The marks are in the first list.
        new = first.browse(first.action_new_revision()['res_id'])
        self.assertEqual(new.replaces_id, first)
        new.source = BinaryBytes(raw)
        new.action_read_file()
        pieces = self.issue(new)
        self.assertEqual((first.state, pieces.mapped('name')), ('replaced', ['B1/1', 'B1/2', 'B1/3', 'C1/1']))
        self.assertEqual((beam.list_id, beam.stage, beam.state), (new, 'cut', 'live'))
        self.assertEqual(second.list_id, new)
        self.assertEqual((column.list_id, column.state, new.changed_count), (new, 'changed', 1))
        self.refuse(lambda: column.with_user(self.cutter).action_step('made'), UserError)
        self.refuse(column.with_user(self.cutter).action_keep, AccessError)
        column.with_user(self.head).action_drop()
        fresh = new.piece_ids.filtered(lambda piece: piece.mark_id.name == 'C1' and piece.state == 'live')
        self.assertEqual((column.state, fresh.name, fresh.stage), ('cancelled', 'C1/2', 'planned'))

    def test_fewer_pieces_and_removed_marks(self):
        first = self.read_list(self.project)
        beam, second, column = self.issue(first)
        column.with_user(self.cutter).action_step('cut')
        new = self.read_list(self.project, b'Mark,Qty,Profile,Length\nD1,1,IPE300,3000\n', replaces_id=first.id)
        pieces = self.issue(new)
        self.assertEqual(pieces.mapped('name'), ['D1/1'])
        self.assertEqual((beam.state, second.state, column.state), ('cancelled', 'cancelled', 'changed'))
        self.refuse(column.with_user(self.head).action_keep, UserError)
        column.with_user(self.head).action_drop()
        self.assertEqual(column.state, 'cancelled')

    def test_cutting_plans_and_bills_of_materials(self):
        found = self.read_list(self.project)
        self.issue(found)
        self.refuse(found.action_cutting_plans, UserError)  # No stock material is named yet.
        mm, kg = self.env.ref('uom.product_uom_millimeter'), self.env.ref('uom.product_uom_kgm')
        bars, sheet = self.env['product.product'].create([{'name': name, 'type': 'consu', 'is_storable': True, 'uom_id': unit.id} for name, unit in (('HEA200', mm), ('Plate 10', kg))])
        sections = self.env['jakh.steel.section'].with_user(self.office).create([
            {'name': 'HEA200', 'product_id': bars.id}, {'name': 'PL10*200', 'product_id': sheet.id, 'stock_length_mm': 6000, 'stock_width_mm': 2000}])
        self.assertEqual(sections.mapped('kind'), ['bar', 'sheet'])
        plans = self.env['jakh.fabrication.cutting'].search(found.with_user(self.head).action_cutting_plans()['domain'])
        self.assertEqual({plan.kind: sum(plan.piece_ids.mapped('quantity')) for plan in plans}, {'bar': 2, 'sheet': 9})
        plans.with_user(self.head).filtered(lambda plan: plan.kind == 'bar').action_calculate()
        self.assertEqual(plans.filtered(lambda plan: plan.kind == 'bar').new_count, 2)  # Two beams of 6 m and the saw cut need two bars of 12 m.
        self.assertEqual(self.env['jakh.fabrication.cutting'].search(found.with_user(self.head).action_cutting_plans()['domain']), plans)
        self.refuse(found.mark_ids[:1].with_user(self.head).action_make_bom, AccessError)
        self.head.group_ids |= self.env.ref('mrp.group_mrp_manager')
        beam = found.mark_ids.filtered(lambda mark: mark.name == 'B1').with_user(self.head)
        bom = self.env['mrp.bom'].search(beam.action_make_bom()['domain'])
        self.assertEqual({line.product_id: round(line.product_qty, 2) for line in bom.bom_line_ids}, {bars: 6000, sheet: 18.84})
        self.assertEqual((bom.product_id.tracking, round(bom.product_id.weight, 1)), ('lot', 272.6))
        self.assertFalse(bom.operation_ids)
        self.refuse(beam.action_make_bom, UserError)
        self.refuse(found.mark_ids.filtered(lambda mark: mark.name == 'C1').with_user(self.head).action_make_bom, UserError)

    def test_long_lists_become_several_cutting_plans(self):
        chunks = list(self.env['jakh.steel.list']._chunks({('a', 1, 0): 2500, ('b', 1, 0): 10}))
        self.assertEqual([sum(count for _key, count in chunk) for chunk in chunks], [2000, 510])


@tagged('post_install', '-at_install', 'jakh')
class TestMachineFiles(SteelCase):
    def add(self, found, raw, name):
        found.write({'machine_upload': BinaryBytes(raw), 'machine_upload_name': name})
        found.action_add_machine_files()
        return found.machine_file_ids

    def pack(self, **files):
        raw = io.BytesIO()
        with zipfile.ZipFile(raw, 'w') as target:
            for name, body in files.items():
                target.writestr('export/' + name.replace('_', '.'), body)
        return raw.getvalue()

    def test_files_are_checked_handed_out_and_recorded(self):
        found = self.read_list(self.project)
        files = self.add(found, self.pack(p1_nc1=samples.dstv(), p3_nc1=samples.dstv('p3', 'HEB200', length=3990), x9_nc1=samples.dstv('x9'), bad_nc1=b'junk', read_txt=b'hi'), 'nc.zip')
        good, short, stray = (files.filtered(lambda row, name=name: row.name == name) for name in ('p1', 'p3', 'x9'))
        self.assertEqual((good.fits, good.needed, good.holes), (True, 2, 2))
        self.assertEqual(short.problem, 'Length 3990 mm, in the list 4000 mm')
        self.env['res.lang']._activate_lang('ar_001')
        arabic = short.with_context(lang='ar_001').problem  # Each person reads it in their own language.
        self.assertIn('3990', arabic)
        self.assertNotIn('Length', arabic)
        self.assertFalse(stray.fits)
        self.assertEqual((found.file_count, found.misfit_count, found.without_file), (3, 2, 1))
        self.refuse(good.with_user(self.cutter).action_take, UserError)  # The list is not in the workshop yet.
        self.issue(found)
        self.refuse(files.with_user(self.cutter).action_take, UserError)
        action = found.with_user(self.cutter).action_take_files()
        self.assertEqual(action['url'], '/jakh/steel/machine-files?ids=%s' % good.id)
        self.assertEqual(good.taken_by, self.cutter)
        self.assertEqual(good.content.content, samples.dstv())  # Byte for byte as the office sent it.
        # A corrected file takes the place of the wrong one, also while the list is in the workshop.
        self.add(found, samples.dstv('p3', 'HE 200 B', length=4000, quantity=1), 'p3.nc')
        self.assertTrue(short.fits)
        new = self.read_list(self.project, samples.CSV.replace('6000', '6100').encode(), replaces_id=found.id)
        self.issue(new)
        self.refuse(good.with_user(self.cutter).action_take, UserError)

    def test_refused_uploads(self):
        found = self.read_list(self.project)
        for raw, name in ((b'junk', 'a.nc1'), (self.pack(read_txt=b'hi'), 'a.zip'), (b'PK\3\4junk', 'a.zip')):
            self.refuse(lambda raw=raw, name=name: self.add(found, raw, name), UserError)
        self.refuse(lambda: found.machine_file_ids.create({'list_id': found.id, 'name': 'p1', 'filename': 'x', 'content': BinaryBytes(b'x')}), AccessError)
