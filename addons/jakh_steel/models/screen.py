"""The scanning screen and the 3D picture. They add no rights: each scan is the piece's own step, with all its checks."""
import re

from odoo import _, api, models
from odoo.exceptions import AccessError, UserError
from odoo.addons.jakh_manufacturing.labels import read_code
from odoo.addons.jakh_manufacturing.screen import OPEN

from .access import DISPATCH, SITE, require

MODES = ('work', 'out', 'in', 'up')


class SteelScreen(models.AbstractModel):
    _name = 'jakh.steel.screen'
    _description = 'Steel scanning and 3D progress'

    # ------------------------------------------------------------ scanning

    @api.model
    def _modes(self):
        names = {'work': (['group_production', 'group_manager'], True), 'out': (DISPATCH, False), 'in': (SITE, False), 'up': (['group_project_manager', 'group_manager'], False)}
        allowed = []
        for mode in MODES:
            try:
                require(self.env, names[mode][0], workshop=names[mode][1])
                allowed.append(mode)
            except AccessError:
                continue
        return allowed

    @api.model
    def get_start(self, load_id=False):
        steps = dict(self.env['jakh.steel.piece']._fields['stage']._description_selection(self.env))
        loads = self.env['jakh.steel.load']
        if loads.has_access('read'):  # The people at the machines see no trucks.
            loads = loads.search([('company_id', '=', self.env.company.id), ('state', 'in', ('draft', 'loading', 'left', 'arrived'))], order='id desc', limit=80)
            loads = loads.filtered(lambda row: row.state != 'arrived' or row.problem_count or row.id == load_id)
        return {
            'modes': self._modes(), 'steps': [{'key': key, 'name': steps[key]} for key in ('cut', 'made', 'finished')],
            'loads': [{'id': row.id, 'name': ' · '.join(filter(None, (row.name, row.project_id.display_name, row.truck))), 'state': row.state} for row in loads],
        }

    @api.model
    def get_load(self, load_id):
        load = self.env['jakh.steel.load'].browse(load_id).exists()
        if not load:
            return False
        load.check_access('read')
        return {
            'id': load.id, 'name': load.name, 'project': load.project_id.display_name, 'truck': load.truck or '', 'state': load.state,
            'state_name': dict(load._fields['state']._description_selection(self.env))[load.state],
            'loaded': load.loaded_count, 'received': load.arrived_count, 'count': load.piece_count, 'kg': round(load.loaded_kg), 'limit': round(load.limit_kg),
            'lines': [{'id': line.piece_id.id, 'name': line.piece_id.name, 'title': line.title or '', 'weight': round(line.weight, 1), 'loaded': bool(line.loaded_on),
                       'received': bool(line.received_on), 'condition': line.condition or ''} for line in load.line_ids],
        }

    @api.model
    def _find(self, code, load=None):
        """The piece behind a label or a typed name such as B12/3."""
        code = (code or '').strip()
        record = read_code(self.env, code)
        if record and record._name == 'jakh.steel.load':
            return record
        if record and record._name == 'jakh.steel.piece':
            return record
        if record or not re.search(r'/\d+$', code):
            raise UserError(_('Scan the label of a steel piece, or type its number, for example B12/3.'))
        found = self._named(code, load)
        if len(found) > 1:
            raise UserError(_('More than one project has a piece %s. Scan its label.', code))
        if not found:
            raise UserError(_('This label is not known here, or you may not open it.'))
        return found

    @api.model
    def _named(self, code, load=None):
        domain = [('name', '=ilike', code.replace('\\', '\\\\').replace('%', r'\%').replace('_', r'\_')), ('company_id', '=', self.env.company.id),
                  ('state', '!=', 'cancelled')]
        if load:
            domain.append(('project_id', '=', load.project_id.id))
        return self.env['jakh.steel.piece'].search(domain, limit=2)

    @api.model
    def scan(self, mode, code, step=False, load_id=False, condition='good', note=''):
        """One scan. It answers what happened and how the truck stands."""
        if mode not in MODES:
            raise UserError(_('Choose what you are doing first.'))
        load = self.env['jakh.steel.load'].browse(load_id).exists() if load_id else self.env['jakh.steel.load']
        if load:
            load.check_access('read')
        piece = self._find(code, load)
        if piece._name == 'jakh.steel.load':
            return {'load': self.get_load(piece.id), 'mode': 'in' if piece.state in ('left', 'arrived') else 'out'}
        if mode in ('out', 'in') and not load:
            raise UserError(_('Choose the truck loading list first, or scan its label.'))
        if mode == 'work':
            piece.action_step(step)
        elif mode == 'out':
            load.scan_out(piece)
        elif mode == 'in':
            load.scan_in(piece, condition, note)
        else:
            piece.action_erected()
        return {'load': self.get_load(load.id) if load else False, 'piece': {
            'id': piece.id, 'name': piece.name, 'title': piece.mark_id.title or '', 'weight': round(piece.weight, 1), 'project': piece.project_id.display_name,
            'stage': piece._stage_name(piece.stage)}}

    @api.model
    def take_off(self, load_id, piece_id):
        load = self.env['jakh.steel.load'].browse(load_id).exists()
        load.unscan(self.env['jakh.steel.piece'].browse(piece_id).exists())
        return self.get_load(load_id)

    @api.model
    def load_step(self, load_id, step):
        load = self.env['jakh.steel.load'].browse(load_id).exists()
        if step not in ('leave', 'arrived'):
            raise UserError(_('This step does not fit the current stage. Refresh the page.'))
        getattr(load, 'action_' + step)()
        return self.get_load(load_id)

    # ------------------------------------------------------------ 3D picture

    @api.model
    def get_model(self, project_id=False):
        """Each piece of the project with its stage, and where its shapes are read from."""
        Lists = self.env['jakh.steel.list']
        domain = [('state', '=', 'issued'), ('company_id', '=', self.env.company.id)]
        projects = Lists.search(domain + [('has_model', '=', True)]).project_id.sorted('display_name')
        project = projects.filtered(lambda row: row.id == project_id) or projects[:1]
        lists = Lists.search(domain + [('project_id', '=', project.id)]) if project else Lists
        labels = self.env['jakh.steel.piece']._fields['stage']._description_selection(self.env)
        pieces = self.env['jakh.steel.piece'].search_read(
            [('list_id', 'in', lists.ids), ('state', '!=', 'cancelled')], ['name', 'guid', 'stage', 'state', 'weight', 'phase'], order='id', load=None) if lists else []
        return {
            'projects': [{'id': row.id, 'name': row.display_name} for row in projects],
            'project': {'id': project.id, 'name': project.display_name} if project else False,
            'stages': [{'key': key, 'name': name} for key, name in labels],
            'pieces': pieces, 'sources': ['/jakh/steel/model/%s' % row.id for row in lists.filtered('has_model')],
            'phases': sorted({piece['phase'] for piece in pieces if piece['phase']}),
        }


class WorkshopScreen(models.AbstractModel):
    _inherit = 'jakh.workshop.screen'

    @api.model
    def _steel_files(self, work):
        """Machine files of the parts that this order makes."""
        batch = work.sudo().production_id._fabrication_releases()[:1]
        marks = self.env['jakh.steel.mark'].search([('release_id', '=', batch.id), ('list_id.state', '=', 'issued')]) if batch else self.env['jakh.steel.mark']
        files = self.env['jakh.steel.machine.file']
        for source, rows in marks.grouped('list_id').items():
            files |= files.search([('list_id', '=', source.id), ('name', 'in', rows.part_ids.mapped('name'))])
        return files

    @api.model
    def get_details(self, work_id):
        details = super().get_details(work_id)
        files = self._steel_files(self._find(work_id))
        return dict(details, machine_files=[{'id': row.id, 'name': row.name, 'profile': row.profile or '', 'length': '%g' % row.length_mm, 'count': row.needed,
                                             'fits': row.fits, 'problem': row.problem or ''} for row in files])

    @api.model
    def read_label(self, text):
        """The label of a steel piece leads to the next open operation of the batch that makes it."""
        record, word = read_code(self.env, text), (text or '').strip()
        if not record and re.search(r'/\d+$', word) and not self.env['mrp.production'].search_count([('name', '=ilike', word)], limit=1):
            record = self.env['jakh.steel.screen']._named(word)
        if record and record._name == 'jakh.steel.piece':
            if len(record) > 1:
                raise UserError(_('More than one project has a piece %s. Scan its label.', word))
            orders = record.sudo().release_id.orders.filtered(lambda order: order.state in ('confirmed', 'progress', 'to_close'))
            work = orders.workorder_ids.filtered(lambda row: row.state in OPEN).sorted(lambda row: (row.sequence, row.id))[:1]
            if not work:
                raise UserError(_('No open operation belongs to this label.'))
            return {'centre': work.workcenter_id.id, 'work': work.id}
        return super().read_label(text)

    @api.model
    def take_machine_files(self, work_id):
        """Hand the files that fit to the machine, and say who took them."""
        return self._steel_files(self._find(work_id)).filtered('fits').action_take()['url']
