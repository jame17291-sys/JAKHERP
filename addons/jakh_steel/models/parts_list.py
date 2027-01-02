"""The steel parts list: every assembly and part from the drawing office's file, so that nobody types them.

A list belongs to one project. The file is read, checked and then issued to the workshop by a second person. Issuing makes one record for
each physical piece. A later revision replaces the list: pieces that did not change keep their progress, and pieces that changed after work
began are marked for a decision.
"""
import gzip
import hashlib
import json
import zipfile
from collections import defaultdict

from odoo import _, api, Command, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools import BinaryBytes
from odoo.addons.jakh_operations.models.procurement import lock_records

from ..lib import ifc, sections, table
from .access import APPROVERS, OFFICE, flow, in_flow, require
from .said import told

MOST_PIECES = 20000
STAGES = [('planned', 'To make'), ('cut', 'Cut'), ('made', 'Assembled and welded'), ('finished', 'Painted or galvanised'), ('passed', 'Quality passed'),
          ('loaded', 'On the truck'), ('site', 'On site'), ('erected', 'Erected')]


class PartsList(models.Model):
    _name = 'jakh.steel.list'
    _description = 'Steel parts list'
    _inherit = ['mail.thread', 'jakh.audit.mixin']
    _order = 'id desc'
    _check_company_auto = True

    name = fields.Char(string='Number', readonly=True, copy=False, default='/')
    title = fields.Char(string='What it covers', required=True, tracking=True)
    company_id = fields.Many2one('res.company', required=True, default=lambda self: self.env.company, index=True)
    project_id = fields.Many2one('project.project', string='Project', required=True, check_company=True, index=True, ondelete='restrict')
    revision = fields.Char(string='Revision', tracking=True)
    replaces_id = fields.Many2one('jakh.steel.list', string='Replaces', check_company=True, ondelete='restrict', copy=False,
                                  domain="[('project_id', '=', project_id), ('state', '=', 'issued')]",
                                  help='Choose the earlier list when this is a new revision. Pieces that did not change keep their progress.')
    source = fields.Binary(string='File from the drawing office', attachment=True, copy=False)
    source_name = fields.Char(copy=False)
    model_file = fields.Binary(string='3D model (IFC)', attachment=True, copy=False,
                               help='Needed only when the list came from Excel or CSV. An IFC file holds the list and the model together.')
    model_name = fields.Char(copy=False)
    shapes = fields.Binary(attachment=True, readonly=True, copy=False)
    has_model = fields.Boolean(readonly=True, copy=False, string='Has a 3D model')
    mark_ids = fields.One2many('jakh.steel.mark', 'list_id', string='Assemblies', copy=False)
    part_ids = fields.One2many('jakh.steel.part', 'list_id', string='Parts', readonly=True, copy=False)
    piece_ids = fields.One2many('jakh.steel.piece', 'list_id', string='Pieces', readonly=True, copy=False)
    steps_bom_id = fields.Many2one('mrp.bom', string='Operations like', check_company=True, ondelete='restrict',
                                   help='New bills of materials of these assemblies get the operations of this one, such as saw, weld and paint.')
    machine_file_ids = fields.One2many('jakh.steel.machine.file', 'list_id', string='Machine files', copy=False)
    state = fields.Selection([('draft', 'Draft'), ('issued', 'In the workshop'), ('replaced', 'Replaced'), ('cancelled', 'Cancelled')],
                             default='draft', required=True, readonly=True, copy=False, tracking=True, string='Status')
    found = fields.Json(readonly=True, copy=False)
    notes = fields.Text(compute='_compute_notes', string='To check')
    read_by = fields.Many2one('res.users', string='Read by', readonly=True, copy=False)
    issued_by = fields.Many2one('res.users', string='Issued by', readonly=True, copy=False)
    issued_on = fields.Datetime(string='Issued on', readonly=True, copy=False)
    mark_count = fields.Integer(compute='_compute_totals', store=True, string='Different assemblies')
    assembly_count = fields.Integer(compute='_compute_totals', store=True, string='Pieces to deliver')
    total_weight = fields.Float(compute='_compute_totals', store=True, digits=(16, 1), string='Weight (kg)')
    total_surface = fields.Float(compute='_compute_totals', store=True, digits=(16, 1), string='Surface (m²)')
    unweighed = fields.Integer(compute='_compute_totals', store=True, string='Parts without a weight')
    progress = fields.Float(compute='_compute_progress', string='Made (% of weight)')
    changed_count = fields.Integer(compute='_compute_progress', string='Pieces to decide after a revision')
    _inputs = {'title', 'company_id', 'project_id', 'revision', 'replaces_id', 'source', 'source_name', 'model_file', 'model_name', 'machine_upload', 'machine_upload_name',
               'steps_bom_id'}
    _jakh_audit_fields = ('title', 'revision', 'state', 'replaces_id')

    @api.model
    def _tell(self, notes):
        """The notes of a reading, in the language of whoever reads them now."""
        return '\n'.join(told({
            'blank': _('These rows have no quantity, so each counts as one: %(rows)s'),
            'parts': _('Mark %(mark)s: the pieces with this mark do not all have the same parts. Number the model again.'),
            'shape': _('%(count)s parts have a shape that cannot be shown here. They are in the list, but not in the 3D picture.'),
            'weight': _('The weight in the file differs from the section table for these parts: %(parts)s'),
            'uncounted': _('This file does not say how many pieces each assembly has, so each counts as one. If its quantities are for the whole project, add a column "Assembly quantity" with quantities for one assembly, or read an IFC file.'),
            'section': _('No weight is known for these sections. Enter it under Steel sections, then read the file again: %(sections)s'),
        }, notes))

    @api.depends('found')
    @api.depends_context('lang')
    def _compute_notes(self):
        for row in self:
            row.notes = self._tell(row.found) or False

    @api.depends('name', 'title', 'revision')
    def _compute_display_name(self):
        for row in self:
            row.display_name = ' · '.join(filter(None, (row.name if row.name != '/' else '', row.title, row.revision)))

    @api.depends('mark_ids.quantity', 'mark_ids.weight', 'mark_ids.surface', 'mark_ids.unweighed')
    def _compute_totals(self):
        for row in self:
            marks = row.mark_ids
            row.mark_count, row.assembly_count = len(marks), sum(marks.mapped('quantity'))
            row.total_weight = sum(mark.quantity * mark.weight for mark in marks)
            row.total_surface = sum(mark.quantity * mark.surface for mark in marks)
            row.unweighed = sum(marks.mapped('unweighed'))

    def _compute_progress(self):
        weight, made, changed = defaultdict(float), defaultdict(float), defaultdict(int)
        for source, stage, total in self.env['jakh.steel.piece'].sudo()._read_group(
                [('list_id', 'in', self.ids), ('state', '!=', 'cancelled')], ['list_id', 'stage'], ['weight:sum']):
            weight[source.id] += total
            made[source.id] += total if stage not in ('planned', 'cut') else 0
        for source, count in self.env['jakh.steel.piece'].sudo()._read_group([('list_id', 'in', self.ids), ('state', '=', 'changed')], ['list_id'], ['__count']):
            changed[source.id] = count
        for row in self:
            row.progress = 100 * made[row.id] / weight[row.id] if weight[row.id] else 0
            row.changed_count = changed[row.id]

    # ------------------------------------------------------------ records

    @api.model_create_multi
    def create(self, vals_list):
        require(self.env, OFFICE)
        if any(set(vals) - self._inputs - {'message_follower_ids'} for vals in vals_list) or any(
                'default_' + name in self.env.context for name in set(self._fields) - self._inputs):
            raise AccessError(_('The parts list is filled in from its file.'))
        rows = super().create(vals_list)
        for row in rows:
            row._check_replaced()
            flow(row).name = self.env['ir.sequence'].sudo().next_by_code('jakh.steel.list') or '/'
        return rows

    def write(self, vals):
        if in_flow(self):
            return super().write(vals)
        if set(vals) - self._inputs - {'message_follower_ids', 'message_ids'}:
            raise AccessError(_('The parts list is filled in from its file.'))
        if set(vals) & self._inputs:
            require(self.env, OFFICE)
            lock_records(self, touch=True)
            later = {'machine_upload', 'machine_upload_name', 'model_file', 'model_name', 'steps_bom_id'}
            if self.filtered(lambda row: row.state not in ('draft', 'issued') or row.state == 'issued' and set(vals) & self._inputs - later):
                raise UserError(_('This list is in the workshop. Make a new revision instead.'))
        result = super().write(vals)
        if {'replaces_id', 'project_id'} & set(vals):
            for row in self:
                row._check_replaced()
        return result

    def unlink(self):
        if self.filtered(lambda row: row.state != 'draft'):
            raise UserError(_('A list that went to the workshop is kept.'))
        return super().unlink()

    def _check_replaced(self):
        old = self.replaces_id
        if old and (old.project_id != self.project_id or old.state != 'issued' or old == self):
            raise UserError(_('Choose a list of this project that is in the workshop.'))

    def _step(self, states, names=OFFICE):
        self.ensure_one()
        require(self.env, names)
        self.check_access('write')
        lock_records(self, touch=True)
        if self.state not in states:
            raise UserError(_('This step does not fit the current stage. Refresh the page.'))

    # ------------------------------------------------------------ reading the file

    @api.model
    def _reasons(self):
        return {
            'heading': _('No heading row was found. The file needs columns for the mark, the profile and the length.'),
            'long': _('This file has too many rows. Export the project in parts.'),
            'mark': _('Row %(row)s has a part but no mark.'),
            'number': _('Row %(row)s: "%(value)s" is not a number.'),
            'quantity': _('Row %(row)s: the quantity "%(value)s" is not a whole number.'),
            'zero': _('Row %(row)s: the quantity of %(value)s is 0. Enter the right quantity, or delete the row.'),
            'profile': _('Row %(row)s: part %(value)s has no profile.'),
            'length': _('Row %(row)s: part %(value)s has no length.'),
            'twice': _('Row %(row)s: mark %(value)s is in the list twice.'),
            'unsure': _('Row %(row)s: mark %(value)s is out of date. Number the model again, then export the list.'),
            'empty': _('Assembly %(value)s has no parts.'),
            'nothing': _('The file holds no steel part.'),
            'big': _('This file is too large. Export the project in parts.'),
            'many': _('This model has too many parts. Export it in parts.'),
            'start': _('This is not a file that can be read here. Use Excel (.xlsx), CSV or IFC.'),
            'text': _('The model file is damaged. Export it again.'),
        }

    def action_read_file(self):
        """Fill the list from the file. What was read before from an earlier file is replaced."""
        self._step(('draft',))
        if not self.source:
            raise UserError(_('Choose the file from the drawing office first.'))
        found, shapes, notes = self._read_source(self.source.content)
        self._fill(found, notes)
        flow(self).write({'shapes': shapes, 'has_model': bool(shapes), 'found': notes or False, 'read_by': self.env.uid})
        self._message_log(body=_('The file was read: %(marks)s assemblies, %(weight)s kg.', marks=self.mark_count, weight=round(self.total_weight)))
        return True

    @api.model
    def _read_source(self, raw, marks=True):
        """({mark: assembly}, packed shapes or None, [coded notes]) of an Excel, CSV or IFC file. Before a tender is won, its model has no marks yet."""
        if len(raw) > ifc.MOST_BYTES:
            raise UserError(self._reasons()['big'])
        notes, shapes = [], None
        try:
            if raw[:200].lstrip(b'\xef\xbb\xbf \r\n').startswith(b'ISO-10303-21'):
                found, shapes = self._from_model(ifc.read(raw), notes, marks)
            elif raw[:4] == b'PK\x03\x04':
                try:
                    rows = table.rows_of_xlsx(raw)
                except (KeyError, OSError, ValueError, zipfile.BadZipFile) as error:
                    raise ifc.NotReadable('start') from error
                found = table.read(rows, marks)
            elif b'\0' in raw[:4000]:
                raise ifc.NotReadable('start')
            else:
                found = table.read(table.rows_of_csv(raw), marks)
        except table.Problem as problem:
            reason, row, value = problem.args
            raise UserError(self._reasons()[reason] % {'row': row, 'value': value}) from None
        except ifc.NotReadable as problem:
            raise UserError(self._reasons().get(problem.args[0], self._reasons()['text'])) from None
        blank = sorted({place for row in found.values() for place in row.get('blank', ())})
        if blank:
            notes.append(['blank', {'rows': ', '.join(map(str, blank[:30])) + (' …' if len(blank) > 30 else '')}])
        return found, shapes, notes

    def _from_model(self, model, notes, marks=True):
        """({mark: assembly} like a table gives, the packed shapes)"""
        if not marks:
            return {piece['guid']: dict(quantity=1, parts=[dict(part, quantity=1) for part in piece['parts']]) for piece in model['pieces']}, None
        if model['unnamed'] and model['loose']:
            raise UserError(_('This model holds loose parts and no assemblies. Number the model in the drawing program, then export it again with its assemblies.'))
        if model['unnamed']:
            raise UserError(_('%s pieces in the model have no assembly mark, or one that is out of date. Number the model in the drawing program, then export it again.', model['unnamed']))
        found, pieces = {}, defaultdict(list)
        for piece in model['pieces']:
            pieces[piece['mark']].append(piece)
        for mark, group in pieces.items():
            first = group[0]
            parts = {}
            for part in first['parts']:
                key = (part['mark'], part['profile'], part['grade'], part['length'], part['width'])
                line = parts.setdefault(key, dict(part, quantity=0, row=0))
                line['quantity'] += 1
            if len({tuple(sorted((part['profile'], part['grade']) for part in piece['parts'])) for piece in group}) > 1:
                notes.append(['parts', {'mark': mark}])
            found[mark] = dict(quantity=len(group), name=first['name'], phase=first['phase'], parts=list(parts.values()))
        if model['unread']:
            notes.append(['shape', {'count': model['unread']}])
        return found, self._pack(model)

    @api.model
    def _pack(self, model):
        """Shapes as the browser reads them: for each piece its id, mark, points and triangles."""
        pieces = []
        for piece in model['pieces']:
            points, faces = [], []
            for part in piece['parts']:
                start = len(points) // 3
                for point in part['points']:
                    points += point
                for face in part['faces']:
                    faces += [corner + start for corner in face]
            pieces.append([piece['guid'], piece['mark'], points, faces])
        return BinaryBytes(gzip.compress(json.dumps(pieces, separators=(',', ':')).encode(), 6))

    def _fill(self, found, notes):
        if sum(row['quantity'] for row in found.values()) > MOST_PIECES:
            raise UserError(_('One list holds up to %s pieces. Export the project in parts.', MOST_PIECES))
        Section = self.env['jakh.steel.section']
        book = Section._book(self.company_id)
        work, differs, values = flow(self), [], []
        work.mark_ids.unlink()
        for mark, row in found.items():
            lines = []
            for part in row['parts']:
                section = Section._look_up(book, part['profile'], part['grade'])
                weight, surface = section._weigh(part['profile'], part['length'], part['width'])
                if part['weight'] and weight and abs(part['weight'] - weight) > max(.03 * weight, .5) and sections.kind(part['profile']) == 'bar':
                    differs.append('%s (%s: %.1f / %.1f kg)' % (part['mark'], part['profile'], part['weight'], weight))
                lines.append(Command.create({
                    'name': part['mark'], 'profile': part['profile'], 'grade': (part['grade'] or '').strip().upper(), 'length_mm': part['length'],
                    'width_mm': part['width'], 'quantity': part['quantity'], 'weight': part['weight'] or weight, 'surface': surface}))
            values.append({'list_id': self.id, 'name': mark, 'title': row['name'], 'phase': row['phase'], 'quantity': row['quantity'], 'part_ids': lines})
        work.env['jakh.steel.mark'].create(values)
        if differs:
            notes.append(['weight', {'parts': ', '.join(differs[:20])}])
        if any(row.get('uncounted') for row in found.values()):
            notes.append(['uncounted', {}])
        unknown = sorted({part.profile for part in work.part_ids if not part.weight})
        if unknown:
            notes.append(['section', {'sections': ', '.join(unknown)}])

    def action_read_model(self):
        """Take the 3D picture from a separate model file. The list itself stays as it is."""
        self._step(('draft', 'issued'))
        if not self.model_file:
            raise UserError(_('Choose the 3D model file first.'))
        try:
            model = ifc.read(self.model_file.content)
        except ifc.NotReadable as problem:
            raise UserError(self._reasons().get(problem.args[0], self._reasons()['text'])) from None
        marks = set(self.mark_ids.mapped('name'))
        model['pieces'] = [piece for piece in model['pieces'] if piece['mark'] in marks]
        if not model['pieces']:
            raise UserError(_('No assembly mark in this model is in the list.'))
        flow(self).write({'shapes': self._pack(model), 'has_model': True})
        if self.state == 'issued':
            self._name_pieces()
        return True

    # ------------------------------------------------------------ to the workshop

    def action_issue(self):
        """A second person sends the list to the workshop. Every piece gets its own record and label."""
        self._step(('draft',), APPROVERS)
        if self.env.user == self.read_by:
            raise AccessError(_('Somebody else checks the list and sends it to the workshop.'))
        if not self.mark_ids:
            raise UserError(_('Read the file first.'))
        if self.unweighed:
            raise UserError(_('Some parts have no weight yet. Read the notes on this list.'))
        self._check_replaced()
        work, old = flow(self), flow(self.replaces_id)
        if old:
            lock_records(old, touch=True)
            if old.state != 'issued':
                raise UserError(_('Choose a list of this project that is in the workshop.'))
        taken = work.env['jakh.steel.mark'].search([('project_id', '=', self.project_id.id), ('list_id.state', '=', 'issued'), ('list_id', '!=', old.id),
                                                    ('name', 'in', self.mark_ids.mapped('name'))], limit=10)
        if taken:
            raise UserError(_('These marks are already in another list of this project: %s. Choose the list that this one replaces.',
                              ', '.join(taken.mapped('name'))))
        work.write({'state': 'issued', 'issued_by': self.env.uid, 'issued_on': fields.Datetime.now()})
        if old:
            old.state = 'replaced'
        work._make_pieces(old)
        work._name_pieces()
        work.machine_file_ids._judge()
        self._message_log(body=_('The list went to the workshop.'))
        return True

    def _make_pieces(self, old):
        """New pieces for this list. With an earlier list, the same mark keeps its pieces and their progress."""
        Piece = self.env['jakh.steel.piece']
        earlier = {mark.name: mark for mark in old.mark_ids}
        values = []
        for mark in self.mark_ids:
            before = earlier.pop(mark.name, None)
            kept = Piece
            if before:
                same = before.fingerprint == mark.fingerprint
                live = before.piece_ids.filtered(lambda piece: piece.state != 'cancelled').sorted(lambda piece: (piece.stage == 'planned', piece.number))
                begun = live.filtered(lambda piece: piece.stage != 'planned')
                mark.release_id = before.release_id if same else False
                kept = live[:mark.quantity] if same else begun
                extra = live - kept
                extra_begun = extra & begun
                kept.write({'mark_id': mark.id})
                if not same:
                    kept.write({'state': 'changed'})
                extra_begun.write({'mark_id': mark.id, 'state': 'changed'})
                (extra - extra_begun).write({'state': 'cancelled'})
                kept |= extra_begun
            number = max(kept.mapped('number'), default=0)
            for _index in range(max(mark.quantity - len(kept), 0)):
                number += 1
                values.append({'mark_id': mark.id, 'number': number})
        for mark in earlier.values():
            # Not in the new list at all. Work that began waits for a decision under the old list.
            for piece in mark.piece_ids.filtered(lambda piece: piece.state != 'cancelled'):
                piece.state = 'cancelled' if piece.stage == 'planned' else 'changed'
        Piece.create(values)

    def _name_pieces(self):
        """Tie each piece to its place in the 3D model: the first piece of a mark to the first place with that mark."""
        work = flow(self)
        if not work.has_model:
            return
        places = defaultdict(list)
        for guid, mark, _points, _faces in work._shapes():
            places[mark].append(guid)
        for mark in work.mark_ids:
            free = [guid for guid in places.get(mark.name, []) if guid not in set(mark.piece_ids.mapped('guid'))]
            known = set(places.get(mark.name, []))
            for piece in mark.piece_ids.filtered(lambda piece: piece.state != 'cancelled' and piece.guid not in known).sorted('number'):
                piece.guid = free.pop(0) if free else False

    def _shapes(self):
        return json.loads(gzip.decompress(self.shapes.content)) if self.shapes else []

    def action_new_revision(self):
        self._step(('issued',))
        new = self.create({'title': self.title, 'project_id': self.project_id.id, 'company_id': self.company_id.id, 'replaces_id': self.id})
        return {'type': 'ir.actions.act_window', 'res_model': self._name, 'res_id': new.id, 'views': [(False, 'form')], 'target': 'current'}

    def action_cancel(self):
        self._step(('draft', 'issued'), APPROVERS)
        work = flow(self)
        if work.piece_ids.filtered(lambda piece: piece.state != 'cancelled' and piece.stage != 'planned'):
            raise UserError(_('Work on this list has begun. Make a new revision instead.'))
        work.piece_ids.write({'state': 'cancelled'})
        work.state = 'cancelled'
        return True

    # ------------------------------------------------------------ from here

    def _open(self, model, title, **values):
        self.ensure_one()
        return dict({'type': 'ir.actions.act_window', 'name': title, 'res_model': model, 'views': [(False, 'list'), (False, 'form')],
                     'domain': [('list_id', '=', self.id)], 'target': 'current'}, **values)

    def action_pieces(self):
        return self._open('jakh.steel.piece', _('Steel pieces'), domain=[('list_id', '=', self.id), ('state', '!=', 'cancelled')])

    def action_changed(self):
        return self._open('jakh.steel.piece', _('Pieces to decide after a revision'), domain=[('list_id', '=', self.id), ('state', '=', 'changed')])

    def action_parts(self):
        return self._open('jakh.steel.part', _('Parts'))

    def action_scan(self):
        self.ensure_one()
        return {'type': 'ir.actions.client', 'tag': 'jakh_steel_scan', 'name': _('Scan steel')}

    def action_model(self):
        self.ensure_one()
        return {'type': 'ir.actions.client', 'tag': 'jakh_steel_model', 'name': _('3D progress'), 'context': {'default_project_id': self.project_id.id}}

    def action_cutting_plans(self):
        """One cutting plan for each section that has a stock material. The cutting plan then uses offcuts first."""
        self._step(('issued',))
        Section, Plan = self.env['jakh.steel.section'], self.env['jakh.fabrication.cutting']
        book, groups, missing = Section._book(self.company_id), defaultdict(lambda: defaultdict(int)), set()
        for part in self.part_ids:
            section = Section._look_up(book, part.profile, part.grade)
            if not section.product_id:
                missing.add(' '.join(filter(None, (part.profile, part.grade))))
                continue
            groups[section][(part.name, part.length_mm, part.width_mm if part.kind == 'sheet' else 0)] += part.quantity * part.mark_id.quantity
        if not groups:
            raise UserError(_('Choose the stock material of these sections first, under Steel sections: %s', ', '.join(sorted(missing))))
        marker = '%s · ' % self.name
        # Pressed again after another section got its stock material, it makes the plans that are missing and opens all of them.
        plans = Plan.search([('title', '=like', marker + '%'), ('company_id', '=', self.company_id.id), ('state', '!=', 'cancelled')])
        made = set(plans.mapped('title'))
        for section, parts in groups.items():
            title, kind = marker + section.display_name, section.kind
            if title in made:
                continue
            for index, chunk in enumerate(self._chunks(parts)):
                plans |= Plan.create({
                    'title': title + (' (%s)' % (index + 1) if index else ''), 'product_id': section.product_id.id, 'kind': kind, 'company_id': self.company_id.id,
                    'piece_ids': [Command.create({'name': name, 'length_mm': length, 'width_mm': width, 'quantity': count, 'may_turn': kind == 'sheet'})
                                  for (name, length, width), count in chunk],
                    'stock_ids': [Command.create({'length_mm': section.stock_length_mm, 'width_mm': section.stock_width_mm})] if section.stock_length_mm else []})
        if missing:
            self._message_log(body=_('No cutting plan was made for sections without a stock material: %s', ', '.join(sorted(missing))))
        return {'type': 'ir.actions.act_window', 'name': _('Cutting plans'), 'res_model': Plan._name, 'views': [(False, 'list'), (False, 'form')],
                'domain': [('id', 'in', plans.ids)]}

    @api.model
    def _chunks(self, parts, most=2000):
        """A cutting plan holds up to 2,000 pieces, so a long list becomes several plans."""
        chunk, count = [], 0
        for key, number in sorted(parts.items()):
            while number:
                take = min(number, most - count)
                chunk.append((key, take))
                number, count = number - take, count + take
                if count == most:
                    yield chunk
                    chunk, count = [], 0
        if chunk:
            yield chunk


class Mark(models.Model):
    _name = 'jakh.steel.mark'
    _description = 'Steel assembly'
    _order = 'name, id'
    _check_company_auto = True

    list_id = fields.Many2one('jakh.steel.list', string='Parts list', required=True, readonly=True, ondelete='cascade', index=True)
    company_id = fields.Many2one(related='list_id.company_id', store=True)
    project_id = fields.Many2one(related='list_id.project_id', store=True, index=True)
    state = fields.Selection(related='list_id.state', string='Status')
    name = fields.Char(string='Assembly mark', required=True, readonly=True, index=True)
    title = fields.Char(string='Name', readonly=True)
    phase = fields.Char(string='Phase', readonly=True)
    quantity = fields.Integer(string='Pieces', required=True, readonly=True)
    part_ids = fields.One2many('jakh.steel.part', 'mark_id', string='Parts of one piece', readonly=True)
    piece_ids = fields.One2many('jakh.steel.piece', 'mark_id', string='Pieces made', readonly=True)
    weight = fields.Float(compute='_compute_sums', store=True, digits=(16, 2), string='Weight of one (kg)')
    surface = fields.Float(compute='_compute_sums', store=True, digits=(16, 3), string='Surface of one (m²)')
    unweighed = fields.Integer(compute='_compute_sums', store=True)
    fingerprint = fields.Char(compute='_compute_sums', store=True)
    release_id = fields.Many2one('jakh.fabrication.release', string='Fabrication release', check_company=True, ondelete='restrict', index='btree_not_null',
                                 domain="[('project_id', '=', project_id), ('trade', '=', 'steel')]",
                                 help='The batch that makes this assembly. Its drawing, lots and inspections then belong to these pieces.')
    _quantity = models.Constraint('CHECK(quantity > 0)', 'Enter positive numbers.')
    _once = models.Constraint('UNIQUE(list_id, name)', 'This assembly is in the list already.')

    @api.depends('part_ids.weight', 'part_ids.surface', 'part_ids.quantity', 'part_ids.profile', 'part_ids.grade', 'part_ids.length_mm', 'part_ids.width_mm')
    def _compute_sums(self):
        for row in self:
            parts = row.part_ids
            row.weight = sum(part.weight * part.quantity for part in parts)
            row.surface = sum(part.surface * part.quantity for part in parts)
            row.unweighed = len(parts.filtered(lambda part: not part.weight))
            facts = sorted([part.name, part.profile, part.grade or '', round(part.length_mm, 1), round(part.width_mm, 1), part.quantity, round(part.weight, 1)]
                           for part in parts)
            row.fingerprint = hashlib.sha256(json.dumps(facts).encode()).hexdigest()

    @api.model_create_multi
    def create(self, vals_list):
        self._allowed()
        return super().create(vals_list)

    def write(self, vals):
        if not in_flow(self):
            require(self.env, OFFICE)
            if set(vals) != {'release_id'} or self.filtered(lambda row: row.list_id.state not in ('draft', 'issued')):
                raise AccessError(_('The parts list is filled in from its file.'))
            release = self.env['jakh.fabrication.release'].browse(vals['release_id'])
            release.check_access('read')
            if release and (release.trade != 'steel' or self.project_id - release.sudo().project_id):
                raise UserError(_('Choose a steel batch of this project.'))
        return super().write(vals)

    def unlink(self):
        self._allowed()
        return super().unlink()

    def _allowed(self):
        if not in_flow(self):
            raise AccessError(_('The parts list is filled in from its file.'))

    def action_make_bom(self):
        """A product and its bill of materials for each assembly, from the parts and their stock material."""
        require(self.env, OFFICE)
        self.check_access('read')
        self.env['mrp.bom'].check_access('create')
        Section, Bom = self.env['jakh.steel.section'], self.env['mrp.bom']
        unit, made = self.env.ref('uom.product_uom_unit'), Bom
        for mark in self:
            if mark.list_id.state != 'issued':
                raise UserError(_('Send the list to the workshop first.'))
            code = '%s / %s' % (mark.list_id.name, mark.name)
            if Bom.search_count([('code', '=', code), ('company_id', '=', mark.company_id.id)]):
                raise UserError(_('The bill of materials of %s exists already.', mark.name))
            book, lines = Section._book(mark.company_id), defaultdict(float)
            for part in mark.part_ids:
                product = Section._look_up(book, part.profile, part.grade).product_id
                if not product:
                    raise UserError(_('Choose the stock material of %s first, under Steel sections.', part.profile))
                lines[product] += part._stock_quantity(product) * part.quantity
            like = mark.list_id.steps_bom_id
            # The production manager makes bills of materials but no products of their own. This one is filled in from the checked list alone.
            product = self.env['product.product'].sudo().create({
                **({'categ_id': like.product_tmpl_id.categ_id.id} if like else {}),
                'name': ' '.join(filter(None, (mark.title, mark.name))), 'default_code': code, 'type': 'consu', 'is_storable': True, 'tracking': 'lot',
                'uom_id': unit.id, 'weight': mark.weight, 'company_id': mark.company_id.id}).sudo(False)
            made |= Bom.create({
                'product_tmpl_id': product.product_tmpl_id.id, 'product_id': product.id, 'code': code, 'uom_id': unit.id, 'product_qty': 1, 'type': 'normal',
                'company_id': mark.company_id.id,
                'bom_line_ids': [Command.create({'product_id': part.id, 'product_qty': part.uom_id.round(quantity, rounding_method='UP'), 'uom_id': part.uom_id.id})
                                 for part, quantity in lines.items()],
                'operation_ids': [Command.create(dict(step, bom_id=False)) for step in like.operation_ids.copy_data()]})
        return {'type': 'ir.actions.act_window', 'name': _('Bills of materials'), 'res_model': 'mrp.bom', 'views': [(False, 'list'), (False, 'form')],
                'domain': [('id', 'in', made.ids)]}


class Part(models.Model):
    _name = 'jakh.steel.part'
    _description = 'Steel part'
    _order = 'name, id'

    mark_id = fields.Many2one('jakh.steel.mark', string='Assembly', required=True, readonly=True, ondelete='cascade', index=True)
    list_id = fields.Many2one(related='mark_id.list_id', store=True, index=True)
    company_id = fields.Many2one(related='mark_id.company_id', store=True)
    project_id = fields.Many2one(related='mark_id.project_id', store=True)
    name = fields.Char(string='Part mark', required=True, readonly=True, index=True)
    profile = fields.Char(string='Section', required=True, readonly=True)
    grade = fields.Char(string='Steel grade', readonly=True)
    length_mm = fields.Float(string='Length (mm)', required=True, readonly=True, digits=(16, 1))
    width_mm = fields.Float(string='Width (mm)', readonly=True, digits=(16, 1))
    quantity = fields.Integer(string='In one assembly', required=True, readonly=True)
    total = fields.Integer(compute='_compute_total', store=True, string='Needed')
    weight = fields.Float(string='Weight of one (kg)', readonly=True, digits=(16, 3))
    surface = fields.Float(string='Surface of one (m²)', readonly=True, digits=(16, 4))
    kind = fields.Selection([('bar', 'Bar or profile'), ('sheet', 'Plate')], compute='_compute_kind', store=True, string='Kind')

    @api.depends('quantity', 'mark_id.quantity')
    def _compute_total(self):
        for row in self:
            row.total = row.quantity * row.mark_id.quantity

    @api.depends('profile')
    def _compute_kind(self):
        for row in self:
            row.kind = sections.kind(row.profile)

    def _stock_quantity(self, product):
        """What one part takes from the store, in the unit of its material: weight, length or area."""
        units = {'kg': (self.env.ref('uom.product_uom_kgm'), self.weight), 'mm': (self.env.ref('uom.product_uom_millimeter'), self.length_mm),
                 'm2': (self.env.ref('uom.product_uom_square_meter'), self.length_mm * self.width_mm / 1e6)}
        for key in ('kg', 'm2' if self.kind == 'sheet' else 'mm'):
            unit, quantity = units[key]
            if unit and unit._has_common_reference(product.uom_id):
                return unit._compute_quantity(quantity, product.uom_id, round=False)
        raise UserError(_('%s is kept in a unit that is neither weight, length nor area.', product.display_name))

    def _allowed(self):
        if not in_flow(self):
            raise AccessError(_('The parts list is filled in from its file.'))

    @api.model_create_multi
    def create(self, vals_list):
        self._allowed()
        return super().create(vals_list)

    def write(self, vals):
        self._allowed()
        return super().write(vals)

    def unlink(self):
        self._allowed()
        return super().unlink()
