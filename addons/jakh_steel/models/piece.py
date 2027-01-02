"""One physical steel piece, from the parts list to its place in the building.

The people at the machines scan a piece when they finish a step. Quality passes it, a truck loading list takes it to the site, and the site
team marks it erected. Nothing here moves stock: the production order and the site issue still do that.
"""
from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.addons.jakh_operations.models.procurement import lock_records
from odoo.addons.jakh_manufacturing.labels import KINDS

from .access import APPROVERS, DISPATCH, OFFICE, flow, in_flow, require
from .parts_list import STAGES
from .said import told

KINDS['steel'] = 'jakh.steel.piece'
ORDER = [key for key, _label in STAGES]
WORKSHOP_STEPS = ('cut', 'made', 'finished')


class Piece(models.Model):
    _name = 'jakh.steel.piece'
    _description = 'Steel piece'
    _inherit = ['jakh.labelled']
    _order = 'mark_id, number, id'
    _check_company_auto = True

    mark_id = fields.Many2one('jakh.steel.mark', string='Assembly', required=True, readonly=True, ondelete='restrict', index=True)
    list_id = fields.Many2one(related='mark_id.list_id', store=True, index=True)
    company_id = fields.Many2one(related='mark_id.company_id', store=True)
    project_id = fields.Many2one(related='mark_id.project_id', store=True, index=True)
    phase = fields.Char(related='mark_id.phase', store=True)
    number = fields.Integer(string='No.', required=True, readonly=True)
    name = fields.Char(compute='_compute_name', store=True, string='Piece', index=True)
    weight = fields.Float(related='mark_id.weight', store=True, string='Weight (kg)')
    guid = fields.Char(string='Place in the 3D model', readonly=True, index='btree_not_null')
    stage = fields.Selection(STAGES, default='planned', required=True, readonly=True, index=True, string='Stage')
    stage_on = fields.Datetime(string='Since', readonly=True)
    state = fields.Selection([('live', 'Current'), ('changed', 'Changed after work began'), ('hold', 'Damaged or missing'), ('cancelled', 'Cancelled')],
                             default='live', required=True, readonly=True, index=True, string='Status')
    found = fields.Json(readonly=True)
    problem = fields.Char(compute='_compute_problem', string='What is wrong')
    release_id = fields.Many2one(related='mark_id.release_id', store=True, string='Fabrication release')
    lot_id = fields.Many2one('stock.lot', string='Finished lot', check_company=True, ondelete='restrict', index='btree_not_null',
                             help='The lot number of the production order that made this piece. Its mill certificates follow from it.')
    lot_choice_ids = fields.Many2many('stock.lot', compute='_compute_lot_choices', compute_sudo=True, string='Lots to choose from')
    step_ids = fields.One2many('jakh.steel.step', 'piece_id', string='History', readonly=True)
    load_line_ids = fields.One2many('jakh.steel.load.line', 'piece_id', string='Truck loading lists', readonly=True)
    _once = models.Constraint('UNIQUE(mark_id, number)', 'This piece number is used already.')

    @api.depends('mark_id.name', 'number')
    def _compute_name(self):
        for row in self:
            row.name = '%s/%s' % (row.mark_id.name, row.number)

    @api.depends('found')
    @api.depends_context('lang')
    def _compute_problem(self):
        sentences = {'missing': _('Missing from %(truck)s')}
        for row in self:
            row.problem = ' · '.join(told(sentences, row.found)) or False

    @api.depends('release_id')
    def _compute_lot_choices(self):
        for row in self:
            row.lot_choice_ids = row.release_id._batch_lots() if row.release_id else False

    @api.model_create_multi
    def create(self, vals_list):
        if not in_flow(self):
            raise AccessError(_('Pieces are made when the parts list goes to the workshop.'))
        return super().create(vals_list)

    def write(self, vals):
        if not in_flow(self):
            require(self.env, OFFICE + ['group_quality'])
            if set(vals) != {'lot_id'}:
                raise AccessError(_('Scan the piece to record a step.'))
            for row in self:
                if ORDER.index(row.stage) >= ORDER.index('passed'):
                    raise UserError(_('%s passed quality with its lot. The lot stays as it is.', row.name))
                lots = row.sudo().release_id._batch_lots() if row.sudo().release_id else row.env['stock.lot']
                if vals['lot_id'] and vals['lot_id'] not in lots.ids:
                    raise UserError(_('Choose a lot of the batch that makes this piece.'))
        return super().write(vals)

    def unlink(self):
        if not in_flow(self):
            raise AccessError(_('Pieces are made when the parts list goes to the workshop.'))
        return super().unlink()

    # ------------------------------------------------------------ steps

    def _move(self, stage, note=False):
        """Record the step with who and when. The caller was checked before."""
        now = fields.Datetime.now()
        work = flow(self)
        work.env['jakh.steel.step'].create([
            {'piece_id': row.id, 'before': row.stage, 'stage': stage, 'user_id': self.env.uid, 'done_on': now, 'note': note} for row in work])
        work.write({'stage': stage, 'stage_on': now})

    def _usable(self):
        """Every piece may go on: it is in the current list, and nothing about it waits for a decision."""
        for row in self.sudo():
            if row.state == 'cancelled':
                raise UserError(_('%s is no longer in the parts list. Do not use it.', row.name))
            if row.state == 'changed':
                raise UserError(_('The drawing of %s changed after work began. The office decides first.', row.name))
            if row.state == 'hold':
                raise UserError(_('%(piece)s is on hold: %(reason)s', piece=row.name, reason=row.problem or ''))

    def action_step(self, stage):
        """A step in the workshop. Steps may be skipped, because not every piece is welded or painted, but never repeated or taken back here."""
        require(self.env, ['group_production', 'group_manager'], workshop=True)
        self.check_access('read')
        if stage not in WORKSHOP_STEPS:
            raise UserError(_('Choose the step that is finished.'))
        lock_records(self.sudo(), touch=True)
        self._usable()
        for row in self:
            if ORDER.index(row.stage) >= ORDER.index('passed'):
                raise UserError(_('%s passed quality already.', row.name))
            if ORDER.index(row.stage) >= ORDER.index(stage):
                raise UserError(_('%(piece)s is at "%(stage)s" already.', piece=row.name, stage=row._stage_name(row.stage)))
        self._move(stage)
        return True

    def action_cut(self):
        return self.action_step('cut')

    def action_made(self):
        return self.action_step('made')

    def action_finished(self):
        return self.action_step('finished')

    def _stage_name(self, stage):
        return dict(self._fields['stage']._description_selection(self.env))[stage]

    def action_pass(self):
        """Quality passes the piece. With a fabrication batch, the decision on its lot is the decision on the piece."""
        require(self.env, ['group_quality'])
        self.check_access('read')
        lock_records(self.sudo(), touch=True)
        self._usable()
        for row in self.sudo():
            if row.stage not in ('made', 'finished', 'cut'):
                raise UserError(_('%(piece)s is at "%(stage)s". It cannot pass quality now.', piece=row.name, stage=row._stage_name(row.stage)))
            if self.env.user in row.step_ids.user_id:
                raise AccessError(_('Somebody who did not work on %s checks it.', row.name))
            release = row.release_id
            if release:
                if not row.lot_id:
                    raise UserError(_('Choose the finished lot of %s first.', row.name))
                decided = release.inspections.filtered(lambda item, lot=row.lot_id: item.lot_id == lot).sorted('id')[-1:]
                if decided.result != 'pass' and not (release.state == 'released' and not release.inspections):
                    raise UserError(_('Lot %(lot)s of %(piece)s has not passed its inspection yet.', lot=row.lot_id.name, piece=row.name))
                if row.env['jakh.fabrication.notice']._held_lots(row.lot_id):
                    raise UserError(_('Lot %s holds steel that its supplier recalled.', row.lot_id.name))
                count = self.sudo().search_count([('lot_id', '=', row.lot_id.id), ('state', '!=', 'cancelled')])
                made = sum(release.orders._fabrication_lots().get(lot, 0) for lot in row.lot_id)
                if made and count > made:
                    raise UserError(_('Lot %(lot)s has %(made)s units, but %(count)s pieces name it.', lot=row.lot_id.name, made='%g' % made, count=count))
        self._move('passed')
        return True

    def action_erected(self):
        require(self.env, ['group_project_manager', 'group_manager'])
        self.check_access('read')
        lock_records(self.sudo(), touch=True)
        self._usable()
        if self.filtered(lambda row: row.stage != 'site'):
            raise UserError(_('Receive the piece at the site first.'))
        self._move('erected')
        return True

    def action_back(self):
        """Correct a wrong scan: the piece returns to the step before. Only the office and Quality do this, and the history keeps both."""
        require(self.env, APPROVERS + ['group_quality', 'group_production'])
        self.check_access('read')
        lock_records(self.sudo(), touch=True)
        for row in self.sudo():
            if row.stage not in (*WORKSHOP_STEPS, 'passed', 'erected'):
                raise UserError(_('Correct this step on the truck loading list.'))
            if row.stage in ('passed', 'erected'):
                require(self.env, ['group_quality'] if row.stage == 'passed' else ['group_project_manager', 'group_manager'])
            if row.stage == 'passed' and row.load_line_ids.filtered(lambda line: line.load_id.state in ('draft', 'loading')):
                raise UserError(_('%s is on a truck loading list. Take it off first.', row.name))
            last = row.step_ids.filtered(lambda step, now=row.stage: step.stage == now and step.before != now).sorted('id')[-1:]
            row.with_user(self.env.user)._move(last.before or 'planned', _('Corrected'))
        return True

    def action_return(self):
        """A piece that came back from a truck or the site is repaired in the workshop. It passes quality again before it leaves again."""
        require(self.env, DISPATCH + ['group_quality'])
        self.check_access('read')
        lock_records(self.sudo(), touch=True)
        for row in self.sudo():
            if row.stage not in ('loaded', 'site') or row.state not in ('live', 'hold') or row._open_line():
                raise UserError(_('%s is not back from a truck or a site.', row.name))
        self._move('cut', _('Back in the workshop'))
        flow(self).write({'state': 'live', 'found': False})
        return True

    def action_keep(self):
        """The office checked a changed piece against the new drawing and uses it as it is or after repair."""
        return self._decide('live')

    def action_drop(self):
        """The piece does not fit the new drawing. It leaves the list, and a new one is made when the list needs it."""
        return self._decide('cancelled')

    def _decide(self, state):
        require(self.env, APPROVERS)
        self.check_access('read')
        lock_records(self.sudo(), touch=True)
        work = flow(self)
        if work.filtered(lambda row: row.state not in ('changed', 'hold')):
            raise UserError(_('Nothing waits for a decision on this piece.'))
        for row in work:
            if state == 'live' and row.list_id.state != 'issued':
                raise UserError(_('The assembly of %s is not in the new list. It can only be dropped.', row.name))
        work.write({'state': state, 'found': False})
        for row in work:
            row.env['jakh.steel.step'].create({'piece_id': row.id, 'before': row.stage, 'stage': row.stage, 'user_id': self.env.uid, 'done_on': fields.Datetime.now(),
                                               'note': _('Kept after a check') if state == 'live' else _('Dropped')})
        for mark in work.mark_id.filtered(lambda row: row.list_id.state == 'issued'):
            pieces = mark.piece_ids
            short = mark.quantity - len(pieces.filtered(lambda piece: piece.state != 'cancelled'))
            first = max(pieces.mapped('number'), default=0)
            pieces.create([{'mark_id': mark.id, 'number': first + index} for index in range(1, short + 1)])
            mark.list_id._name_pieces()
        return True

    def action_print_labels(self):
        self.check_access('read')
        return self.env.ref('jakh_steel.print_piece_labels').report_action(self.filtered(lambda row: row.state != 'cancelled'))


class Step(models.Model):
    _name = 'jakh.steel.step'
    _description = 'Step of a steel piece'
    _order = 'id desc'

    piece_id = fields.Many2one('jakh.steel.piece', string='Piece', required=True, readonly=True, ondelete='cascade', index=True)
    company_id = fields.Many2one(related='piece_id.company_id', store=True)
    before = fields.Selection(STAGES, string='From', readonly=True)
    stage = fields.Selection(STAGES, string='To', required=True, readonly=True)
    user_id = fields.Many2one('res.users', string='By', required=True, readonly=True)
    done_on = fields.Datetime(string='When', required=True, readonly=True)
    note = fields.Char(string='Remarks', readonly=True)

    def _allowed(self):
        if not in_flow(self):
            raise AccessError(_('The history of a piece is read-only.'))

    @api.model_create_multi
    def create(self, vals_list):
        self._allowed()
        return super().create(vals_list)

    def write(self, vals):
        raise AccessError(_('The history of a piece is read-only.'))

    def unlink(self):
        raise AccessError(_('The history of a piece is read-only.'))
