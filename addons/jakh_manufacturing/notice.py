"""A supplier recalls a heat or lot: find everything made from it, hold it everywhere, and decide each lot once.

The stock history already says which units a lot went into, through sub-assemblies, repairs and new lot numbers.
The hold is worked out from that history each time, so units made or renumbered later are held too. A lot that was
declared safe, and whatever is made from it, is free again. Nothing is credited here: Finance links the supplier's
posted credit note.
"""
from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.addons.jakh_operations.models.procurement import lock_records, refuse_read_only
from .access import authorise, require_fabrication

MONEY = 'jakh_core.group_finance,jakh_core.group_auditor'
RAISERS = ['group_quality', 'group_manager']


class _Leaving:
    """In-process permission for recalled supplies to go back to the supplier or to scrap."""
    __slots__ = ()


_OUT = _Leaving()


class Notice(models.Model):
    _name = 'jakh.fabrication.notice'
    _inherit = ['mail.thread']
    _description = 'Supplier recall'
    _rec_name = 'reference'
    _order = 'id desc'
    _check_company_auto = True

    company_id = fields.Many2one('res.company', required=True, readonly=True, default=lambda self: self.env.company, string='Company')
    supplier_id = fields.Many2one('res.partner', required=True, ondelete='restrict', string='Supplier')
    reference = fields.Char(required=True, tracking=True, string="Supplier's notice")
    reason = fields.Char(required=True, string='What is wrong')
    lot_ids = fields.Many2many('stock.lot', 'jakh_fab_notice_lot_rel', 'notice_id', 'lot_id', check_company=True, string='Recalled lots')
    state = fields.Selection([('draft', 'Draft'), ('open', 'On hold'), ('closed', 'Closed'), ('cancelled', 'Cancelled')],
                             default='draft', required=True, readonly=True, tracking=True, string='Stage')
    line_ids = fields.One2many('jakh.fabrication.notice.line', 'notice_id', string='Affected lots')
    waiting = fields.Integer(compute='_count', compute_sudo=True, string='Lots to decide')
    hidden_lots = fields.Integer(compute='_count_hidden', string='Lots in projects you cannot open')
    raised_by = fields.Many2one('res.users', readonly=True, string='Hold raised by')
    raised_on = fields.Datetime(readonly=True, string='On hold since')
    conclusion = fields.Char(string='Conclusion')
    closed_by = fields.Many2one('res.users', readonly=True, string='Closed by')
    closed_on = fields.Datetime(readonly=True, string='Closed on')
    credit_ids = fields.Many2many('account.move', 'jakh_fab_notice_credit_rel', 'notice_id', 'move_id', check_company=True,
                                  groups=MONEY, string="Supplier's credit notes")
    choice_lots = fields.Many2many('stock.lot', compute='_choices', compute_sudo=True, string='Lots to choose from')

    @api.depends('supplier_id', 'company_id')
    def _choices(self):
        """Lots that this supplier delivered."""
        for row in self:
            row.choice_lots = row._delivered()

    def _delivered(self):
        if not self.supplier_id:
            return self.env['stock.lot']
        return self.env['stock.move.line'].sudo().search([
            ('state', '=', 'done'), ('lot_id', '!=', False), ('company_id', '=', self.company_id.id),
            ('location_id.usage', '=', 'supplier'),
            ('picking_id.partner_id.commercial_partner_id', '=', self.supplier_id.commercial_partner_id.id)]).lot_id

    @api.depends('line_ids.decision', 'state')
    def _count(self):
        for row in self:
            row.waiting = len(row.line_ids.filtered(lambda line: line.on_hold and not line.decision)) if row.state == 'open' else 0

    @api.depends_context('uid')
    @api.depends('line_ids')
    def _count_hidden(self):
        for row in self:
            row.hidden_lots = len(row.sudo().line_ids) - len(self.env['jakh.fabrication.notice.line'].search([('notice_id', 'in', row.ids)]))

    @staticmethod
    def _inputs():
        return {'supplier_id', 'reference', 'reason', 'lot_ids'}

    @api.model_create_multi
    def create(self, vals_list):
        refuse_read_only(self.env)
        require_fabrication(self.env, RAISERS)
        closed = set(self._fields) - self._inputs()
        if any(set(vals) - self._inputs() - {'company_id'} or vals.get('company_id', self.env.company.id) != self.env.company.id
               for vals in vals_list) or any('default_' + name in self.env.context for name in closed):
            raise AccessError(_('Supplier recalls are controlled by workflow.'))
        return super().create([dict(vals, company_id=self.env.company.id) for vals in vals_list])

    def write(self, vals):
        refuse_read_only(self.env)
        lock_records(self, touch=True)
        for row in self:
            if set(vals) == {'credit_ids'} and row.state in ('open', 'closed'):
                require_fabrication(self.env, ['group_finance'])
            elif row.state == 'draft' and set(vals) <= self._inputs() or row.state == 'open' and set(vals) == {'conclusion'}:
                require_fabrication(self.env, RAISERS)
            else:
                raise AccessError(_('Supplier recalls are controlled by workflow.'))
        result = super().write(vals)
        if 'credit_ids' in vals:
            for row in self.sudo():
                if any(move.move_type != 'in_refund' or move.state != 'posted'
                       or move.commercial_partner_id != row.supplier_id.commercial_partner_id for move in row.credit_ids):
                    raise UserError(_('Choose posted credit notes of this supplier.'))
        return result

    def unlink(self):
        raise AccessError(_('Supplier recalls are controlled by workflow.'))

    def _set(self, vals):
        return super().write(vals)

    def _made_from(self):
        """{notice id: lots} The recalled lots and everything made from them, stopping at lots declared safe."""
        found = {}
        if not self:
            return found
        self.env['stock.move.line'].flush_model(['lot_id', 'move_id', 'consume_line_ids'])
        self.env['stock.move'].flush_model(['production_id', 'unbuild_id', 'state'])
        self.env['jakh.fabrication.notice.line'].flush_model(['notice_id', 'lot_id', 'decision'])
        self.flush_model(['lot_ids'])
        self.env.cr.execute("""
            WITH RECURSIVE safe AS (
              SELECT notice_id, lot_id FROM jakh_fabrication_notice_line WHERE decision = 'clear' AND notice_id = ANY(%(ids)s)
            ), trace(notice_id, lot_id) AS (
              SELECT rel.notice_id, rel.lot_id FROM jakh_fab_notice_lot_rel rel
               WHERE rel.notice_id = ANY(%(ids)s)
                 AND NOT EXISTS (SELECT 1 FROM safe WHERE safe.notice_id = rel.notice_id AND safe.lot_id = rel.lot_id)
              UNION
              SELECT trace.notice_id, made.lot_id FROM trace
                JOIN stock_move_line used ON used.lot_id = trace.lot_id
                JOIN stock_move_line_consume_rel link ON link.produce_line_id = used.id
                JOIN stock_move_line made ON made.id = link.consume_line_id AND made.lot_id IS NOT NULL
                JOIN stock_move m ON m.id = made.move_id AND m.production_id IS NOT NULL AND m.unbuild_id IS NULL AND m.state = 'done'
               WHERE NOT EXISTS (SELECT 1 FROM safe WHERE safe.notice_id = trace.notice_id AND safe.lot_id = made.lot_id)
            ) SELECT notice_id, lot_id FROM trace""", dict(ids=self.ids))
        for notice, lot in self.env.cr.fetchall():
            found.setdefault(notice, []).append(lot)
        return {notice: self.env['stock.lot'].browse(lots) for notice, lots in found.items()}

    @api.model
    def _held_lots(self, lots):
        """Ids of these lots that carry recalled supplies. Asked on every movement, so it starts from the lots."""
        if not lots:
            return set()
        self.flush_model(['state', 'lot_ids'])
        self.env.cr.execute("SELECT 1 FROM jakh_fabrication_notice WHERE state IN ('open', 'closed') LIMIT 1")
        if not self.env.cr.fetchone():
            return set()
        self.env['stock.move.line'].flush_model(['lot_id', 'move_id', 'consume_line_ids'])
        self.env['stock.move'].flush_model(['production_id'])
        self.env.cr.execute("""
            WITH RECURSIVE source(lot_id) AS (
              SELECT UNNEST(%s)
              UNION
              SELECT used.lot_id FROM source
                JOIN stock_move_line made ON made.lot_id = source.lot_id
                JOIN stock_move m ON m.id = made.move_id AND m.production_id IS NOT NULL
                JOIN stock_move_line_consume_rel link ON link.consume_line_id = made.id
                JOIN stock_move_line used ON used.id = link.produce_line_id AND used.lot_id IS NOT NULL
            ) SELECT DISTINCT rel.notice_id FROM source
                JOIN jakh_fab_notice_lot_rel rel ON rel.lot_id = source.lot_id
                JOIN jakh_fabrication_notice notice ON notice.id = rel.notice_id AND notice.state IN ('open', 'closed')""", [lots.ids])
        notices = self.sudo().browse([row[0] for row in self.env.cr.fetchall()])
        return {lot for found in notices._made_from().values() for lot in found.ids} & set(lots.ids)

    def _trace(self):
        """Add a line for each lot that is held and has none yet."""
        self.ensure_one()
        lots = self._made_from().get(self.id, self.env['stock.lot']) - self.line_ids.lot_id
        self.env['jakh.fabrication.notice.line'].with_context(_fabrication_notice=_OUT).create([
            dict(notice_id=self.id, lot_id=lot.id, release_id=lot._made_in().id) for lot in lots.sorted('id')])
        return lots

    def _set_aside(self, lots):
        """Take the lots out of every plan. Orders then reserve other stock, and its components are checked again."""
        lines = self.env['stock.move.line'].search([('lot_id', 'in', lots.ids), ('state', 'not in', ('done', 'cancel'))])
        lines = lines.filtered(lambda line: line.location_id.usage in ('internal', 'transit')
                               and line.location_dest_id.usage != 'supplier')
        orders = lines.move_id.raw_material_production_id
        products = {order: lines.filtered(lambda line, order=order: line.move_id.raw_material_production_id == order).product_id for order in orders}
        for order in orders:
            order.qty_producing = 0
            order.move_raw_ids.filtered(lambda move: move.state not in ('done', 'cancel')).picked = False
        lines.move_id.picked = False
        lines.move_id._do_unreserve()
        for order, used in products.items():
            for batch in order._fabrication_releases():
                for product in used:
                    batch._repeat_component_check(product)

    def action_raise(self):
        self.ensure_one()
        refuse_read_only(self.env)
        require_fabrication(self.env, RAISERS)
        self.check_access('write')
        self = self.sudo()  # noqa: PLW0642
        lock_records(self, touch=True)
        if self.state == 'open':
            return True
        if self.state != 'draft' or self.company_id != self.env.company:
            raise UserError(_('Supplier recalls are controlled by workflow.'))
        if not self.lot_ids or self.lot_ids - self._delivered():
            raise UserError(_('Choose lots that this supplier delivered.'))
        self._set(dict(state='open', raised_by=self.env.uid, raised_on=fields.Datetime.now()))
        lots = self._trace()
        # A movement that is being posted now read the batch before this hold. Touching the batch makes it start again.
        lock_records((self.line_ids.release_id | self._batches_using(lots)).sorted('id'), touch=True)
        self._set_aside(lots)
        return True

    def _batches_using(self, lots):
        orders = self.env['stock.move.line'].search([
            ('lot_id', 'in', lots.ids), ('move_id.raw_material_production_id', '!=', False)]).move_id.raw_material_production_id
        return orders._fabrication_releases()

    def action_cancel(self):
        self.ensure_one()
        require_fabrication(self.env, RAISERS)
        refuse_read_only(self.env)
        self.check_access('write')
        lock_records(self, touch=True)
        if self.state != 'draft':
            raise UserError(_('Decide every lot and close this recall. A hold is not cancelled.'))
        return self._set(dict(state='cancelled'))

    def action_find(self):
        """Look again, for example after an order finished."""
        self.ensure_one()
        require_fabrication(self.env, RAISERS)
        refuse_read_only(self.env)
        self.check_access('write')
        notice = self.sudo()
        lock_records(notice, touch=True)
        if notice.state != 'open':
            raise UserError(_('Supplier recalls are controlled by workflow.'))
        notice._set_aside(notice._trace())
        return True

    def action_lots(self):
        self.ensure_one()
        self.check_access('read')
        return dict(type='ir.actions.act_window', name=_('Affected lots'), res_model='jakh.fabrication.notice.line', view_mode='list,form',
                    domain=[('notice_id', '=', self.id)], context=dict(search_default_waiting=1))

    def action_close(self):
        self.ensure_one()
        refuse_read_only(self.env)
        require_fabrication(self.env, ['group_manager'])
        self.check_access('write')
        self = self.sudo()  # noqa: PLW0642
        lock_records(self, touch=True)
        if self.state == 'closed':
            return True
        if self.state != 'open':
            raise UserError(_('Supplier recalls are controlled by workflow.'))
        if self.env.user == self.raised_by:
            raise AccessError(_('Another manager must close this recall.'))
        self._trace()
        self.env.invalidate_all()
        if self.waiting:
            raise UserError(_('%s lots still wait for a decision. Some may belong to projects you cannot open.', self.waiting))
        for line in self.line_ids.filtered(lambda line: line.decision == 'remove'):
            unit = line.product_id.uom_id
            if unit.compare(line.on_hand, 0) > 0:
                raise UserError(_('Lot %s is still in stock. Return it to the supplier or scrap it.', line.lot_id.name))
            if unit.compare(line.on_site, 0) > 0 and not (line.removal_reference or '').strip():
                raise UserError(_('Lot %s is still on site. Bring it back, or record its removal.', line.lot_id.name))
        if not (self.conclusion or '').strip():
            raise UserError(_('Record the conclusion.'))
        return self._set(dict(state='closed', closed_by=self.env.uid, closed_on=fields.Datetime.now()))


class NoticeLine(models.Model):
    _name = 'jakh.fabrication.notice.line'
    _description = 'Recalled lot'
    _rec_name = 'lot_id'
    _order = 'id'
    _check_company_auto = True

    notice_id = fields.Many2one('jakh.fabrication.notice', required=True, readonly=True, ondelete='restrict', index=True, string='Supplier recall')
    company_id = fields.Many2one(related='notice_id.company_id', store=True)
    state = fields.Selection(related='notice_id.state', string='Stage')
    lot_id = fields.Many2one('stock.lot', required=True, readonly=True, check_company=True, ondelete='restrict', index=True, string='Lot')
    product_id = fields.Many2one(related='lot_id.product_id', store=True, string='Product')
    uom_id = fields.Many2one(related='product_id.uom_id', string='Unit')
    release_id = fields.Many2one('jakh.fabrication.release', readonly=True, check_company=True, ondelete='restrict', index=True,
                                 string='Fabrication release')
    project_id = fields.Many2one(related='release_id.project_id', string='Project')
    on_hand = fields.Float(compute='_places', compute_sudo=True, digits=(16, 6), min_display_digits=2, string='In stock')
    on_site = fields.Float(compute='_places', compute_sudo=True, digits=(16, 6), min_display_digits=2, string='On site')
    evidence = fields.Char(string='Test or inspection record')
    removal_reference = fields.Char(string='Site removal record', help='Fill this when units were taken out and destroyed on site.')
    on_hold = fields.Boolean(compute='_hold', compute_sudo=True, string='On hold')
    decision = fields.Selection([('clear', 'Safe to use'), ('remove', 'Take out of use')], readonly=True, string='Decision')
    decided_by = fields.Many2one('res.users', readonly=True, string='Decided by')
    decided_on = fields.Datetime(readonly=True, string='Decided on')
    _once = models.Constraint('UNIQUE(notice_id, lot_id)', 'This lot is already listed.')

    @api.depends('notice_id.line_ids.decision', 'notice_id.state')
    def _hold(self):
        """A lot made from one that was declared safe needs no decision of its own."""
        found = self.notice_id._made_from()
        for row in self:
            row.on_hold = row.lot_id in found.get(row.notice_id.id, row.lot_id.browse())

    @api.depends('lot_id', 'decision')
    def _places(self):
        for row in self:
            quants = self.env['stock.quant'].search([
                ('lot_id', '=', row.lot_id.id), ('company_id', '=', row.company_id.id), ('location_id.usage', 'in', ('internal', 'transit'))])
            row.on_hand = sum(quants.mapped('quantity'))
            lines = self.env['stock.move.line'].search([
                ('lot_id', '=', row.lot_id.id), ('state', '=', 'done'), ('move_id.jakh_material_request_id', '!=', False)])
            row.on_site = sum(-line.quantity_product_uom if line.move_id.jakh_material_return_id else line.quantity_product_uom for line in lines)

    @api.model_create_multi
    def create(self, vals_list):
        if self.env.context.get('_fabrication_notice') is not _OUT:
            raise AccessError(_('Supplier recalls are controlled by workflow.'))
        return super().create(vals_list)

    def write(self, vals):
        refuse_read_only(self.env)
        lock_records(self.sudo().notice_id.sorted('id'), touch=True)
        for row in self:
            site = set(vals) == {'removal_reference'} and row.decision != 'clear'
            if row.state != 'open' or not (site or not row.decision and set(vals) <= {'evidence', 'removal_reference'}):
                raise AccessError(_('Supplier recalls are controlled by workflow.'))
            require_fabrication(self.env, ['group_quality', 'group_project_manager'] if site else ['group_quality'])
        return super().write(vals)

    def unlink(self):
        raise AccessError(_('Supplier recalls are controlled by workflow.'))

    def _set(self, vals):
        return super().write(vals)

    def _decide(self, decision):
        refuse_read_only(self.env)
        require_fabrication(self.env, ['group_quality'])
        self.check_access('write')
        rows = self.sudo()
        lock_records(rows.notice_id.sorted('id'), touch=True)
        lock_records(rows.release_id.sorted('id'), touch=True)
        for row in rows:
            if row.state != 'open':
                raise UserError(_('Supplier recalls are controlled by workflow.'))
            if not (row.evidence or '').strip():
                raise UserError(_('Record the test or inspection of lot %s first.', row.lot_id.name))
            if decision == 'clear':
                if self.env.user == row.notice_id.raised_by and not row.company_id.jakh_recall_raiser_decides:
                    raise AccessError(_('Another inspector must declare a recalled lot safe.'))
                if row.release_id:
                    row.release_id._refuse_author()
            if row.decision != decision:
                row._set(dict(decision=decision, decided_by=self.env.uid, decided_on=fields.Datetime.now()))
                row.notice_id.message_post(body=_('Lot %(lot)s: %(decision)s. %(evidence)s', lot=row.lot_id.name, evidence=row.evidence,
                                                  decision=dict(row._fields['decision']._description_selection(self.env))[decision]))
        if decision == 'remove':
            for notice in rows.notice_id:
                notice._set_aside(notice._made_from().get(notice.id, self.env['stock.lot']))
        return True

    def action_clear(self):
        return self._decide('clear')

    def action_remove(self):
        return self._decide('remove')


class NoticedLine(models.Model):
    _inherit = 'stock.move.line'

    @api.model
    def _held_fabrication_lots(self, lots):
        held = super()._held_fabrication_lots(lots)
        if self.env.context.get('_fabrication_leaving') is _OUT:
            return held
        return held | self.env['jakh.fabrication.notice']._held_lots(lots.browse([lot for lot in lots.ids if lot not in held]))

    def _held_on_leaving(self):
        """Recalled supplies may leave for good: back to the supplier, or as scrap. No other hold gives way."""
        gone = self.filtered(lambda line: line.location_dest_id.usage == 'supplier' or line.move_id.is_scrap and not line.move_id.is_inventory)
        kept = self - gone
        return (kept and super(NoticedLine, kept)._held_on_leaving()) or (
            gone and super(NoticedLine, gone.with_context(_fabrication_leaving=_OUT))._held_on_leaving())


class NoticedMove(models.Model):
    _inherit = 'stock.move'

    def _update_reserved_quantity_vals(self, need, location_id, lot_id=None, package_id=None, owner_id=None, strict=True):
        """A return to the supplier may pick the recalled lot that every other document must leave."""
        if self.location_dest_id.usage == 'supplier':
            self = self.with_context(_fabrication_leaving=_OUT)  # noqa: PLW0642
        return super()._update_reserved_quantity_vals(need, location_id, lot_id, package_id, owner_id, strict)


class NoticedInspection(models.Model):
    _inherit = 'jakh.fabrication.inspection'

    @api.model_create_multi
    def create(self, vals_list):
        lots = self.env['stock.lot'].sudo().browse([vals.get('lot_id') for vals in vals_list if vals.get('result') == 'pass' and vals.get('lot_id')])
        self.env['jakh.fabrication.notice']._refuse_held(lots)
        return super().create(vals_list)


class NoticedRelease(models.Model):
    _inherit = 'jakh.fabrication.release'

    notice_lines = fields.One2many('jakh.fabrication.notice.line', 'release_id', readonly=True, string='Supplier recalls')
    open_notices = fields.Char(compute='_open_notices', compute_sudo=True, string='Lots held by a supplier recall')

    @api.depends('notice_lines.decision')
    def _open_notices(self):
        for row in self:
            row.open_notices = ', '.join(sorted(set(row.notice_lines.filtered(
                lambda line: line.decision != 'clear' and line.state == 'open').lot_id.mapped('name')))) or False

    def action_release(self):
        batch = authorise(self, ['group_quality'])
        self.env['jakh.fabrication.notice']._refuse_held(batch.output_lots | batch._received().lot_id)
        return super().action_release()

    def action_accept(self):
        batch = authorise(self, ['group_project_manager'])
        if not batch.accepted_by:
            self.env['jakh.fabrication.notice']._refuse_held(batch.installations.lot_ids)
        return super().action_accept()


class NoticeCheck(models.Model):
    _inherit = 'jakh.fabrication.notice'

    @api.model
    def _refuse_held(self, lots):
        held = lots.browse(self._held_lots(lots))
        if held:
            raise UserError(_('Lot %s contains supplies that the supplier recalled. Decide the recall first.', ', '.join(held.sorted('id').mapped('name'))))
