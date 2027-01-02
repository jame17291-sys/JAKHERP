"""Every designation finds the steel screens of its own work in its menu, and each one opens."""
from odoo.addons.jakh_core.models.workspace import STEEL_MENUS
from odoo.addons.jakh_manufacturing.tests.test_designations import DesignationCase
from odoo.tests import tagged
from odoo.tools import BinaryBytes

from . import samples

OWN = 'jakh_steel.menu_'
EVERYTHING = {OWN + name for name in 'steel scan lists marks pieces machine_files loads model certificates sections'.split()}
ESTIMATING = {OWN + 'takeoffs', OWN + 'prices'}
TASKS = {  # What each person does with steel, as the guide tells it. These must never go missing again.
    'technical_engineer': 'lists marks pieces machine_files sections model', 'quality_hse': 'pieces certificates', 'storekeeper': 'scan loads certificates',
    'project_manager': 'scan loads pieces model', 'production_manager': 'scan lists machine_files loads', 'production_operator': 'scan pieces machine_files',
    'procurement': 'certificates', 'planner': 'lists pieces', 'site_engineer': 'loads pieces', 'estimator': 'takeoffs prices', 'quantity_surveyor': 'takeoffs',
    'tendering_manager': 'takeoffs prices'}


@tagged('post_install', '-at_install', 'jakh')
class TestMenus(DesignationCase):
    def seen(self, user):
        """The menu as the browser gets it, after rights and the workspace of the designation."""
        rows = self.env['ir.ui.menu'].with_user(user).load_menus(False)
        return {row['xmlid']: self.env['ir.ui.menu'].browse(key) for key, row in rows.items() if isinstance(key, int) and (row['xmlid'] or '').startswith(OWN)}

    def test_each_designation_sees_and_opens_its_screens(self):
        for preset in self.env['jakh.access.preset'].search([('code', '!=', False)]).filtered('available'):
            with self.subTest(designation=preset.code):
                user = self.staff(preset.code)
                seen = self.seen(user)
                missing = {OWN + name for name in TASKS.get(preset.code, '').split()} - set(seen)
                self.assertFalse(missing)
                self.assertFalse({*STEEL_MENUS.get(preset.code, ())} - set(seen), 'listed for a designation without the rights')
                self.assertLessEqual(set(seen), EVERYTHING | ESTIMATING)
                if set(seen) & EVERYTHING:
                    self.assertIn(OWN + 'steel', seen)
                for menu in seen.values():
                    action = menu.sudo().action
                    if action and action._name == 'ir.actions.act_window':
                        Model = self.env[action.res_model].with_user(user)
                        Model.check_access('read')
                        Model.get_views([(False, kind) for kind in action.view_mode.split(',')])
                        Model.search([], limit=1)
                if OWN + 'scan' in seen:
                    self.assertTrue(self.env['jakh.steel.screen'].with_user(user).get_start()['modes'], 'a scan screen with nothing to scan')
                if OWN + 'model' in seen:
                    self.env['jakh.steel.screen'].with_user(user).get_model()

    def test_designations_carry_a_piece_from_the_file_to_the_building(self):
        engineer, director, operator, quality, store, site = (self.staff(code) for code in (
            'technical_engineer', 'director', 'production_operator', 'quality_hse', 'storekeeper', 'project_manager'))
        self.release.project_id.sudo().user_id = site
        steel = self.env['jakh.steel.list'].with_user(engineer).create(
            {'title': 'Frame', 'project_id': self.release.project_id.id, 'source': BinaryBytes(samples.CSV.encode()), 'source_name': 'list.csv'})
        steel.action_read_file()
        steel.with_user(director).action_issue()
        metre = self.env.ref('uom.product_uom_millimeter')
        bars = self.env['product.product'].create([{'name': name, 'type': 'consu', 'is_storable': True, 'uom_id': metre.id} for name in ('Column bar', 'Plate')])
        bars[1].uom_id = self.env.ref('uom.product_uom_kgm').id
        self.env['jakh.steel.section'].with_user(engineer).create([{'name': 'HEB200', 'product_id': bars[0].id}, {'name': 'PL10*200', 'product_id': bars[1].id}])
        column = steel.mark_ids.filtered(lambda mark: mark.name == 'C1').with_user(self.staff('production_manager'))
        self.assertEqual(len(self.env['mrp.bom'].search(column.action_make_bom()['domain']).bom_line_ids), 2)
        screen = self.env['jakh.steel.screen']
        screen.with_user(operator).scan('work', 'B1/1', 'made')
        self.env['jakh.steel.piece'].with_user(quality).search([('name', '=', 'B1/1')]).action_pass()
        load = self.env['jakh.steel.load'].with_user(store).create({'project_id': steel.project_id.id, 'truck': 'T-1'})
        screen.with_user(store).scan('out', 'B1/1', load_id=load.id)
        load.action_leave()
        screen.with_user(site).scan('in', 'B1/1', load_id=load.id)
        screen.with_user(site).scan('up', 'B1/1')
        self.assertEqual(steel.sudo().piece_ids.filtered(lambda piece: piece.name == 'B1/1').stage, 'erected')
