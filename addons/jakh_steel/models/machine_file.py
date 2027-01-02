"""Cutting files for the machines, checked against the parts list before anybody cuts from them."""
import io
import re
import zipfile

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools import BinaryBytes

from ..lib import nc, sections
from .access import OFFICE, flow, in_flow, require
from .said import told

MOST_FILES, MOST_UNPACKED = 5000, 100 * 1024 * 1024


class MachineFile(models.Model):
    _name = 'jakh.steel.machine.file'
    _description = 'Machine file of a steel part'
    _order = 'name, id'

    list_id = fields.Many2one('jakh.steel.list', string='Parts list', required=True, readonly=True, ondelete='cascade', index=True)
    company_id = fields.Many2one(related='list_id.company_id', store=True)
    project_id = fields.Many2one(related='list_id.project_id', store=True)
    name = fields.Char(string='Part mark', required=True, readonly=True, index=True)
    filename = fields.Char(string='File', required=True, readonly=True)
    content = fields.Binary(string='Contents', attachment=True, required=True, readonly=True)
    profile = fields.Char(string='Section', readonly=True)
    grade = fields.Char(string='Steel grade', readonly=True)
    length_mm = fields.Float(string='Length (mm)', readonly=True, digits=(16, 1))
    quantity = fields.Integer(string='Quantity in the file', readonly=True)
    holes = fields.Integer(string='Holes', readonly=True)
    needed = fields.Integer(string='Needed', readonly=True)
    fits = fields.Boolean(string='Fits the list', readonly=True)
    found = fields.Json(readonly=True)
    problem = fields.Char(compute='_compute_problem', string='Why it does not fit')
    taken_by = fields.Many2one('res.users', string='Last taken by', readonly=True)
    taken_on = fields.Datetime(string='Last taken on', readonly=True)
    _once = models.Constraint('UNIQUE(list_id, name)', 'This part has a machine file already.')

    @api.depends('found')
    @api.depends_context('lang')
    def _compute_problem(self):
        sentences = {
            'absent': _('This mark is not in the parts list'),
            'length': _('Length %(file)s mm, in the list %(list)s mm'),
            'section': _('Section %(file)s, in the list %(list)s'),
            'grade': _('Grade %(file)s, in the list %(list)s'),
        }
        for row in self:
            row.problem = ' · '.join(told(sentences, row.found)) or False

    def _allowed(self):
        if not in_flow(self):
            raise AccessError(_('Add machine files with the button on the parts list.'))

    @api.model_create_multi
    def create(self, vals_list):
        self._allowed()
        return super().create(vals_list)

    def write(self, vals):
        self._allowed()
        return super().write(vals)

    def unlink(self):
        if not in_flow(self):
            require(self.env, OFFICE)
        return super().unlink()

    def _judge(self):
        """Compare each file with the part of the same mark. A file that does not fit is never handed out."""
        for source, rows in self.grouped('list_id').items():
            parts = {}
            for part in source.part_ids:
                parts.setdefault(part.name, []).append(part)
            for row in rows:
                same = parts.get(row.name, [])
                problems = []
                if not same:
                    problems.append(['absent', {}])
                else:
                    part = same[0]
                    if abs(part.length_mm - row.length_mm) > 1:
                        problems.append(['length', {'file': '%g' % row.length_mm, 'list': '%g' % part.length_mm}])
                    if sections.kind(part.profile) == 'bar' and sections.normalise(row.profile) != part.profile:
                        problems.append(['section', {'file': row.profile, 'list': part.profile}])
                    if part.grade and row.grade and part.grade.replace(' ', '') != row.grade.upper().replace(' ', ''):
                        problems.append(['grade', {'file': row.grade, 'list': part.grade}])
                row.write({'needed': sum(part.total for part in same), 'fits': not problems, 'found': problems or False})

    def _pack(self):
        """The files as they came from the drawing office, in one zip. Each name holds its part mark once."""
        target = io.BytesIO()
        with zipfile.ZipFile(target, 'w', zipfile.ZIP_DEFLATED) as pack:
            for row in self:
                pack.writestr(re.sub(r'[^\w.\- ()]', '_', row.filename), row.content.content)
        return target.getvalue()

    def _hand_out(self):
        """Check that these files may go to a machine, and record who took them."""
        require(self.env, OFFICE, workshop=True)
        self.check_access('read')
        if not self:
            raise UserError(_('No machine file fits this work.'))
        if self.sudo().filtered(lambda row: row.list_id.state != 'issued'):
            raise UserError(_('This list is not in the workshop, or a newer one replaced it. Do not cut from it.'))
        wrong = self.filtered(lambda row: not row.fits)
        if wrong:
            raise UserError(_('These files do not fit the parts list: %s', ', '.join(wrong[:10].mapped('name'))))
        flow(self).write({'taken_by': self.env.uid, 'taken_on': fields.Datetime.now()})

    def action_take(self):
        """Download these files for the machine."""
        self._hand_out()
        return {'type': 'ir.actions.act_url', 'url': '/jakh/steel/machine-files?ids=%s' % ','.join(map(str, self.ids)), 'target': 'download'}


class PartsListFiles(models.Model):
    _inherit = 'jakh.steel.list'

    machine_upload = fields.Binary(string='Machine files (.nc, .nc1 or a zip of them)', attachment=False, copy=False)
    machine_upload_name = fields.Char(copy=False)
    file_count = fields.Integer(compute='_compute_files', string='Files read')
    misfit_count = fields.Integer(compute='_compute_files', string='Files that do not fit')
    without_file = fields.Integer(compute='_compute_files', string='Parts without a machine file')

    @api.depends('machine_file_ids.fits', 'part_ids')
    def _compute_files(self):
        for row in self:
            files = row.machine_file_ids
            row.file_count, row.misfit_count = len(files), len(files.filtered(lambda item: not item.fits))
            row.without_file = len(set(row.part_ids.mapped('name')) - set(files.mapped('name'))) if files else 0

    def action_add_machine_files(self):
        """Read the files, tie them to their parts and say which do not fit. A newer file for a part replaces the earlier one."""
        self._step(('draft', 'issued'))
        if not self.machine_upload:
            raise UserError(_('Choose the machine files first.'))
        found, refused = self._unpack(self.machine_upload.content, self.machine_upload_name or 'file.nc1')
        work = flow(self)
        known = {row.name: row for row in work.machine_file_ids}
        read = 0
        for filename, raw in found:
            try:
                head = nc.read(raw)
            except nc.NotReadable:
                refused.append(filename)
                continue
            read += 1
            values = {'name': head['mark'], 'filename': filename, 'content': BinaryBytes(raw), 'profile': head['profile'], 'grade': head['grade'],
                      'length_mm': head['length'], 'quantity': head['quantity'], 'holes': head['holes'], 'taken_by': False, 'taken_on': False}
            if head['mark'] in known:
                known[head['mark']].write(values)
            else:
                known[head['mark']] = work.env['jakh.steel.machine.file'].create(dict(values, list_id=self.id))
        if not read:
            raise UserError(_('No file here is a machine file in the DSTV form (.nc or .nc1).'))
        work.write({'machine_upload': False, 'machine_upload_name': False})
        work.machine_file_ids._judge()
        if refused:
            self._message_log(body=_('These files could not be read and were left out: %s', ', '.join(refused[:30])))
        return self._open('jakh.steel.machine.file', _('Machine files'))

    def _unpack(self, raw, filename):
        """([(name, bytes)], [names left out])"""
        if raw[:4] != b'PK\x03\x04':
            return [(filename, raw)], []
        found, refused, size = [], [], 0
        try:
            with zipfile.ZipFile(io.BytesIO(raw)) as pack:
                members = [item for item in pack.infolist() if not item.is_dir()]
                if len(members) > MOST_FILES:
                    raise UserError(_('This zip holds too many files. Divide it.'))
                for item in members:
                    name = item.filename.replace('\\', '/').rsplit('/', 1)[-1]
                    if not re.search(r'\.nc1?$', name, re.I) or item.filename.startswith('__MACOSX'):
                        refused.append(name)
                        continue
                    size += item.file_size
                    if item.file_size > nc.MOST or size > MOST_UNPACKED:
                        raise UserError(_('This zip is too large. Divide it.'))
                    found.append((name, pack.read(item)))
        except (zipfile.BadZipFile, RuntimeError, NotImplementedError) as error:
            raise UserError(_('This zip cannot be opened. Make it again, without a password.')) from error
        if not found:
            raise UserError(_('No file here is a machine file in the DSTV form (.nc or .nc1).'))
        return found, refused

    def action_machine_files(self):
        return self._open('jakh.steel.machine.file', _('Machine files'))

    def action_take_files(self):
        """Every file of this list that fits."""
        self.ensure_one()
        return self.machine_file_ids.filtered('fits').action_take()
