"""Truck loading lists: which piece left the workshop on which truck, and whether it arrived.

Pieces are scanned onto the truck and scanned again at the site. What did not arrive, or arrived damaged, is on hold until somebody decides.
The list moves no stock. The site issue of the batch stays the stock record.
"""
from odoo import _, api, Command, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.addons.jakh_operations.models.procurement import lock_records
from odoo.addons.jakh_manufacturing.labels import KINDS

from .access import DISPATCH, SITE, flow, in_flow, require

KINDS['load'] = 'jakh.steel.load'


class Load(models.Model):
    _name = 'jakh.steel.load'
    _description = 'Truck loading list'
    _inherit = ['mail.thread', 'jakh.audit.mixin', 'jakh.labelled']
    _order = 'id desc'
    _check_company_auto = True

    name = fields.Char(string='Number', readonly=True, copy=False, default='/')
    company_id = fields.Many2one('res.company', required=True, default=lambda self: self.env.company, index=True)
    project_id = fields.Many2one('project.project', string='Project', required=True, check_company=True, ondelete='restrict', index=True)
    planned_on = fields.Date(string='Planned for')
    truck = fields.Char(string='Truck number')
    driver = fields.Char(string='Driver')
    limit_kg = fields.Float(string='The truck may carry (kg)', digits=(16, 0), help='Zero: no limit is checked.')
    place = fields.Char(string='Deliver to', help='Gate, zone or crane position at the site.')
    line_ids = fields.One2many('jakh.steel.load.line', 'load_id', string='Pieces', copy=False)
    state = fields.Selection([('draft', 'Planned'), ('loading', 'Loading'), ('left', 'On the road'), ('arrived', 'Arrived'), ('cancelled', 'Cancelled')],
                             default='draft', required=True, readonly=True, copy=False, tracking=True, string='Status')
    piece_count = fields.Integer(compute='_compute_sums', store=True, string='Pieces on the list')
    loaded_count = fields.Integer(compute='_compute_sums', store=True, string='Loaded')
    arrived_count = fields.Integer(compute='_compute_sums', store=True, string='Received')
    planned_kg = fields.Float(compute='_compute_sums', store=True, digits=(16, 1), string='Planned weight (kg)')
    loaded_kg = fields.Float(compute='_compute_sums', store=True, digits=(16, 1), string='Loaded weight (kg)')
    problem_count = fields.Integer(compute='_compute_sums', store=True, string='Missing or damaged')
    left_by = fields.Many2one('res.users', string='Sent by', readonly=True, copy=False)
    left_on = fields.Datetime(string='Left on', readonly=True, copy=False)
    arrived_by = fields.Many2one('res.users', string='Received by', readonly=True, copy=False)
    arrived_on = fields.Datetime(string='Received on', readonly=True, copy=False)
    _limit = models.Constraint('CHECK(limit_kg >= 0)', 'Enter positive numbers.')
    _inputs = {'company_id', 'project_id', 'planned_on', 'truck', 'driver', 'limit_kg', 'place', 'line_ids'}
    _jakh_audit_fields = ('truck', 'driver', 'state', 'limit_kg')

    @api.depends('line_ids.loaded_on', 'line_ids.received_on', 'line_ids.condition', 'line_ids.weight')
    def _compute_sums(self):
        for row in self:
            lines = row.line_ids
            loaded = lines.filtered('loaded_on')
            row.piece_count, row.loaded_count, row.arrived_count = len(lines), len(loaded), len(lines.filtered('received_on'))
            row.planned_kg, row.loaded_kg = sum(lines.mapped('weight')), sum(loaded.mapped('weight'))
            row.problem_count = len(lines.filtered(lambda line: line.condition in ('damaged', 'missing')))

    @api.model_create_multi
    def create(self, vals_list):
        require(self.env, DISPATCH)
        if any(set(vals) - self._inputs - {'message_follower_ids'} for vals in vals_list) or any(
                'default_' + name in self.env.context for name in set(self._fields) - self._inputs):
            raise AccessError(_('Scan the pieces to load or receive them.'))
        rows = super().create(vals_list)
        for row in rows:
            flow(row).name = self.env['ir.sequence'].sudo().next_by_code('jakh.steel.load') or '/'
        return rows

    def write(self, vals):
        if not in_flow(self):
            if set(vals) - self._inputs - {'message_follower_ids', 'message_ids'}:
                raise AccessError(_('Scan the pieces to load or receive them.'))
            if set(vals) & self._inputs:
                require(self.env, DISPATCH)
                lock_records(self, touch=True)
                if self.filtered(lambda row: row.state not in ('draft', 'loading')):
                    raise UserError(_('This truck has left. Its list stays as it is.'))
                if 'project_id' in vals and self.line_ids.filtered(lambda line: line.project_id.id != vals['project_id']):
                    raise UserError(_('Take the pieces off the list before you change the project.'))
        return super().write(vals)

    def unlink(self):
        if self.filtered(lambda row: row.state != 'draft' or row.loaded_count):
            raise UserError(_('A list that was loaded is kept. Cancel it instead.'))
        return super().unlink()

    def _step(self, states, names):
        self.ensure_one()
        require(self.env, names)
        self.check_access('read')
        lock_records(self.sudo(), touch=True)
        if self.state not in states:
            raise UserError(_('This step does not fit the current stage. Refresh the page.'))

    # ------------------------------------------------------------ the workshop side

    def action_add_ready(self):
        """Put the pieces of this project that passed quality on the list, oldest first, as far as the truck can carry them."""
        self._step(('draft', 'loading'), DISPATCH)
        room = self.limit_kg - self.planned_kg if self.limit_kg else None
        chosen = []
        for piece in self.env['jakh.steel.piece'].search([('project_id', '=', self.project_id.id), ('stage', '=', 'passed'), ('state', '=', 'live')],
                                                         order='phase, stage_on, id'):
            if piece.sudo()._open_line():
                continue
            if room is not None:
                if piece.weight > room:
                    continue
                room -= piece.weight
            chosen.append(Command.create({'piece_id': piece.id}))
        if not chosen:
            raise UserError(_('No other piece of this project is ready and fits on this truck.'))
        self.write({'line_ids': chosen})
        return True

    def scan_out(self, piece):
        """Load one piece. A ready piece that was not planned is added."""
        self._step(('draft', 'loading'), DISPATCH)
        line = self.sudo().line_ids.filtered(lambda row: row.piece_id == piece)
        if line.loaded_on:
            raise UserError(_('%s is on this truck already.', piece.name))
        if not line:
            line = self.env['jakh.steel.load.line'].create({'load_id': self.id, 'piece_id': piece.id}).sudo()
        line._check_piece()
        if self.limit_kg and self.loaded_kg + piece.weight > self.limit_kg:
            raise UserError(_('%(piece)s is too heavy for this truck: %(total)s kg of %(limit)s kg.', piece=piece.name,
                              total='%g' % round(self.loaded_kg + piece.weight), limit='%g' % self.limit_kg))
        flow(line).write({'loaded_by': self.env.uid, 'loaded_on': fields.Datetime.now()})
        flow(piece).with_user(self.env.user)._move('loaded', self.name)
        if self.state == 'draft':
            flow(self).state = 'loading'
        return line

    def unscan(self, piece):
        """Take a piece off the truck before it leaves."""
        self._step(('draft', 'loading'), DISPATCH)
        line = self.sudo().line_ids.filtered(lambda row: row.piece_id == piece)
        if not line:
            raise UserError(_('%s is not on this list.', piece.name))
        if line.loaded_on:
            flow(piece).with_user(self.env.user)._move('passed', _('Taken off %s', self.name))
        flow(line).unlink()
        return True

    def action_leave(self):
        """The truck leaves with what was scanned. Planned pieces that were not loaded are free for the next truck."""
        self._step(('loading',), DISPATCH)
        if not self.truck:
            raise UserError(_('Enter the truck number first.'))
        work = flow(self)
        rest = work.line_ids.filtered(lambda line: not line.loaded_on)
        if rest:
            self._message_log(body=_('Not loaded: %s', ', '.join(rest.piece_id.mapped('name'))))
            rest.unlink()
        if not work.line_ids:
            raise UserError(_('Scan the pieces onto the truck first.'))
        work.write({'state': 'left', 'left_by': self.env.uid, 'left_on': fields.Datetime.now()})
        return True

    def action_cancel(self):
        self._step(('draft', 'loading'), DISPATCH)
        for line in self.line_ids.filtered('loaded_on'):
            self.unscan(line.piece_id)
        work = flow(self)
        work.line_ids.unlink()
        work.state = 'cancelled'
        return True

    # ------------------------------------------------------------ the site side

    def scan_in(self, piece, condition='good', note=''):
        """Receive one piece at the site, good or damaged."""
        self._step(('left', 'arrived'), SITE)
        line = self.sudo().line_ids.filtered(lambda row: row.piece_id == piece)
        if not line:
            raise UserError(_('%s is not on this truck. Keep it aside and ask the workshop.', piece.name))
        if line.received_on:
            raise UserError(_('%s was received already.', piece.name))
        if condition not in ('good', 'damaged') or condition == 'damaged' and not (note or '').strip():
            raise UserError(_('Say what is damaged.'))
        late = line.condition == 'missing'
        flow(line).write({'received_by': self.env.uid, 'received_on': fields.Datetime.now(), 'condition': condition, 'note': note or line.note})
        work = flow(piece)
        work.with_user(self.env.user)._move('site', self.name)
        if condition == 'damaged':
            work.write({'state': 'hold', 'found': [['typed', {'text': note.strip()}]]})
        elif late:
            work.write({'state': 'live', 'found': False})
        if self.state == 'left' and all(row.received_on for row in self.sudo().line_ids):
            self._finish()
        return line

    def action_arrived(self):
        """The truck is empty. Pieces that nobody scanned are missing, and they are on hold until they turn up or are made again."""
        self._step(('left',), SITE)
        missing = flow(self).line_ids.filtered(lambda line: not line.received_on)
        missing.write({'condition': 'missing'})
        missing.piece_id.write({'state': 'hold', 'found': [['missing', {'truck': self.name}]]})
        self._finish()
        if missing:
            self._message_log(body=_('Missing at the site: %s', ', '.join(missing.piece_id.mapped('name'))))
        return True

    def _finish(self):
        flow(self).write({'state': 'arrived', 'arrived_by': self.env.uid, 'arrived_on': fields.Datetime.now()})

    def action_scan(self):
        self.ensure_one()
        return {'type': 'ir.actions.client', 'tag': 'jakh_steel_scan', 'name': _('Scan steel'),
                'context': {'default_mode': 'in' if self.state in ('left', 'arrived') else 'out', 'default_load_id': self.id}}


class LoadLine(models.Model):
    _name = 'jakh.steel.load.line'
    _description = 'Piece on a truck'
    _order = 'id'

    load_id = fields.Many2one('jakh.steel.load', string='Truck loading list', required=True, ondelete='cascade', index=True)
    company_id = fields.Many2one(related='load_id.company_id', store=True)
    project_id = fields.Many2one(related='load_id.project_id', store=True)
    state = fields.Selection(related='load_id.state', string='Status of the truck')
    piece_id = fields.Many2one('jakh.steel.piece', string='Piece', required=True, ondelete='restrict', index=True,
                               domain="[('project_id', '=', parent.project_id), ('stage', '=', 'passed'), ('state', '=', 'live')]")
    title = fields.Char(related='piece_id.mark_id.title', string='Name')
    weight = fields.Float(related='piece_id.weight', store=True, string='Weight (kg)')
    loaded_by = fields.Many2one('res.users', string='Loaded by', readonly=True)
    loaded_on = fields.Datetime(string='Loaded on', readonly=True)
    received_by = fields.Many2one('res.users', string='Received by', readonly=True)
    received_on = fields.Datetime(string='Received on', readonly=True)
    condition = fields.Selection([('good', 'Good'), ('damaged', 'Damaged'), ('missing', 'Missing')], string='On arrival', readonly=True)
    note = fields.Char(string='Remarks', readonly=True)
    _once = models.Constraint('UNIQUE(load_id, piece_id)', 'This piece is on the list already.')

    def _check_piece(self):
        for row in self.sudo():
            piece = row.piece_id
            lock_records(piece, touch=True)
            piece._usable()
            if piece.project_id != row.load_id.project_id:
                raise UserError(_('%(piece)s belongs to another project: %(project)s', piece=piece.name, project=piece.project_id.display_name))
            if piece.stage != 'passed':
                raise UserError(_('%(piece)s is at "%(stage)s". Only pieces that passed quality go on a truck.', piece=piece.name, stage=piece._stage_name(piece.stage)))
            other = piece._open_line() - row
            if other:
                raise UserError(_('%(piece)s is on %(load)s already.', piece=piece.name, load=other[:1].load_id.name))

    @api.model_create_multi
    def create(self, vals_list):
        if not in_flow(self):
            require(self.env, DISPATCH)
            if any(set(vals) - {'load_id', 'piece_id'} for vals in vals_list):
                raise AccessError(_('Scan the pieces to load or receive them.'))
        rows = super().create(vals_list)
        for row in rows:
            if row.sudo().load_id.state not in ('draft', 'loading'):
                raise UserError(_('This truck has left. Its list stays as it is.'))
        rows._check_piece()
        return rows

    def write(self, vals):
        if not in_flow(self):
            raise AccessError(_('Scan the pieces to load or receive them.'))
        return super().write(vals)

    def unlink(self):
        if not in_flow(self):
            require(self.env, DISPATCH)
            if self.filtered('loaded_on'):
                raise UserError(_('Scan the piece off the truck first.'))
            if self.sudo().load_id.filtered(lambda row: row.state not in ('draft', 'loading')):
                raise UserError(_('This truck has left. Its list stays as it is.'))
        return super().unlink()


class LoadedPiece(models.Model):
    _inherit = 'jakh.steel.piece'

    def _open_line(self):
        return self.load_line_ids.filtered(lambda line: line.load_id.state in ('draft', 'loading', 'left'))
