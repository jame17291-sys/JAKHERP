"""Append-only finished-lot decisions. Unreviewed output stays on hold."""
from odoo import Command, api, fields, models, _
from odoo.exceptions import AccessError, UserError
from odoo.addons.jakh_operations.models.procurement import require_role, refuse_read_only, lock_records
from .access import authorise


class Inspection(models.Model):
    _name = 'jakh.fabrication.inspection'
    _description = 'Finished lot inspection'
    _order = 'id desc'
    _check_company_auto = True
    _rec_name = 'reference'

    release_id = fields.Many2one('jakh.fabrication.release', required=True, ondelete='restrict',
                                 check_company=True, string='Fabrication release')
    company_id = fields.Many2one(related='release_id.company_id', store=True)
    lot_id = fields.Many2one('stock.lot', required=True, check_company=True, ondelete='restrict',
                             string='Output lot')
    reference = fields.Char(required=True, string='Inspection evidence')
    quantity = fields.Float(readonly=True, string='Inspected quantity')
    result = fields.Selection([('hold','Hold'), ('rework','Rework'), ('reject','Reject'),
                               ('pass','Release')], required=True, string='Disposition')
    previous_id = fields.Many2one('jakh.fabrication.inspection', readonly=True, ondelete='restrict',
                                  string='Previous decision')
    correction = fields.Char(string='Rework evidence')
    _reference_once = models.Constraint('UNIQUE(release_id,lot_id,reference)',
                                        'Use a new inspection reference.')

    @api.model_create_multi
    def create(self, vals_list):
        refuse_read_only(self.env)
        require_role(self.env, ['group_quality'])
        records = self.browse()
        for vals in vals_list:
            allowed = {'release_id','lot_id','reference','result','correction'}
            if (not {'release_id','lot_id','reference','result'} <= set(vals)
                    or set(vals)-allowed or any('default_'+k in self.env.context for k in set(self._fields)-allowed)):
                raise AccessError(_('Inspection history is read-only.'))
            row = authorise(self.env['jakh.fabrication.release'].browse(vals.get('release_id')), ['group_quality'])
            row._check_stage(row._open_stage())
            if self.env.user in row._engineers():
                raise AccessError(_('An independent inspector is required.'))
            if not (row.checked_by or row.revisions):
                raise UserError(_('Check the components of this batch first.'))
            lot = self.env['stock.lot'].browse(vals.get('lot_id'))
            lot.check_access('read')
            lot = lot.sudo()
            # Each approved quantity is complete before its lots are judged. Another open
            # quantity, such as a replacement, does not delay this decision.
            holder, qty = row, 0
            for source, orders, _quantity in row._unit_buckets():
                found = orders._fabrication_lots().get(lot, 0)
                if found and all(m.state == 'done' for m in orders):
                    holder, qty = source, found
            # After release, only replacement units are still to be judged.
            replaced = holder._name == 'jakh.fabrication.replacement'
            if not qty or row.state == 'released' and not replaced or not (vals.get('reference') or '').strip():
                raise UserError(_('Select a completed output lot and supply inspection evidence.'))
            if replaced:
                holder._check_inspector()
            if vals.get('result') == 'pass':
                row._require_evidence(holder, lot)
            previous = self.sudo().search([('release_id','=',row.id),('lot_id','=',lot.id)],limit=1)
            if previous.result in ('pass','reject'):
                raise UserError(_('This lot already has a final decision.'))
            reworked = previous.result == 'rework' and previous._check_rework(self.env.user)
            if previous.result == 'rework' and vals.get('result') not in (('reject', 'rework') if reworked else ('reject',)) and (
                    vals.get('result') != 'pass' or not (vals.get('correction') or '').strip()):
                raise UserError(_('Record the completed rework before releasing this lot.'))
            records |= super().create(dict(vals,previous_id=previous.id,quantity=qty,
                                           reference=vals['reference'].strip()))
        return records

    def write(self, vals):
        raise AccessError(_('Inspection history is read-only.'))

    def unlink(self):
        raise AccessError(_('Inspection history is read-only.'))


class Release(models.Model):
    _inherit = 'jakh.fabrication.release'

    inspections = fields.One2many('jakh.fabrication.inspection','release_id',readonly=True,
                                  string='Lot decisions')
    cleared = fields.Float(compute='_quantities', compute_sudo=True, string='Released units')
    rejected = fields.Float(compute='_quantities', compute_sudo=True, string='Rejected units')
    pending = fields.Float(compute='_quantities', compute_sudo=True, string='Pending inspection')

    @api.depends('inspections.result','inspections.quantity','batch_quantity','state')
    def _quantities(self):
        for row in self:
            row.cleared = sum(d.quantity for d in row.inspections if d.result=='pass')
            if row.state == 'released' and not row._batch_decisions():
                row.cleared += row.batch_quantity
            row.rejected = sum(d.quantity for d in row.inspections if d.result=='reject')
            row.pending = row.batch_quantity-row.cleared-row.rejected

    def _batch_decisions(self):
        """Decisions on the original quantity. A batch may also be released as a whole, without any."""
        return self.inspections

    def action_inspect(self):
        self = authorise(self, ['group_quality'])  # noqa: PLW0642
        self._check_stage(self._open_stage())
        return dict(type='ir.actions.act_window', res_model='jakh.fabrication.inspection',
                    views=[(False,'form')],target='new',context={'default_release_id':self.id})

    def action_release(self):
        self = authorise(self, ['group_quality'])  # noqa: PLW0642
        self._check_stage('work')
        if self.inspections and self.demand_id.uom_id.compare(self.cleared,self.batch_quantity):
            raise UserError(_('Resolve all lot holds and rejected quantities first.'))
        return super().action_release()


class Installation(models.Model):
    _name = 'jakh.fabrication.installation'
    _description = 'Fabrication installation'
    _rec_name = 'reference'
    _check_company_auto = True

    release_id = fields.Many2one('jakh.fabrication.release', required=True, check_company=True,
                                 ondelete='restrict', string='Fabrication release')
    company_id = fields.Many2one(related='release_id.company_id',store=True)
    issue_id = fields.Many2one('jakh.material.request', required=True, check_company=True,
                               ondelete='restrict', string='Issued demand')
    location_id = fields.Many2one(related='issue_id.location_id',string='Site location')
    quantity = fields.Float(related='issue_id.quantity',string='Installed quantity')
    reference = fields.Char(required=True, string='Installation inspection')
    move_ids = fields.Many2many('stock.move', readonly=True, string='Issued movements')
    lot_ids = fields.Many2many(
        'stock.lot',readonly=True,string='Installed lots')
    _once = models.Constraint('UNIQUE(issue_id)', 'Installation already recorded.')

    @api.model_create_multi
    def create(self,vals_list):
        refuse_read_only(self.env)
        require_role(self.env,['group_project_manager'])
        values = []
        for vals in vals_list:
            if set(vals) != {'release_id','issue_id','reference'} or any(
                    'default_'+key in self.env.context for key in set(self._fields)-set(vals)):
                raise AccessError(_('Inspection history is read-only.'))
            row = authorise(self.env['jakh.fabrication.release'].browse(vals['release_id']), ['group_project_manager'])
            row._check_stage('released')
            issue = self.env['jakh.material.request'].browse(vals['issue_id'])
            issue.check_access('read')
            issue = issue.sudo()
            if (self.env.user in (row.inspected_by,row.approved_by) or row.accepted_by
                    or issue not in row.issues or not (vals['reference'] or '').strip()):
                raise UserError(_('Record site inspection after all allocated issues are complete.'))
            moves = row._installation_moves(issue)
            values.append(dict(vals, move_ids=[Command.set(moves.ids)],
                               lot_ids=[Command.set(moves.move_line_ids.lot_id.ids)]))
        return super().create(values)

    def write(self,vals):
        raise AccessError(_('Inspection history is read-only.'))

    def unlink(self):
        raise AccessError(_('Inspection history is read-only.'))


class InstalledRelease(models.Model):
    _inherit = 'jakh.fabrication.release'

    installations = fields.One2many('jakh.fabrication.installation','release_id',
                                    string='Site installations',readonly=True)

    def _installation_moves(self,issue):
        self.ensure_one()
        lock_records(issue, budget=True)
        moves = issue.picking_ids.move_ids.filtered(lambda m:m.state=='done' and not m.jakh_material_return_id)
        lots = self._site_lots()
        if (issue.state!='done' or issue.product_id!=self.bom_id.product_id or not moves
                or issue.uom_id.compare(issue.issued_quantity,issue.quantity)
                or issue.contract_line_id not in self._demands().contract_line_id
                or any(line.lot_id not in lots for line in moves.move_line_ids)):
            raise UserError(_('Record site inspection after all allocated issues are complete.'))
        return moves

    def action_installation(self):
        self = authorise(self, ['group_project_manager'])  # noqa: PLW0642
        self._check_stage('released')
        return dict(type='ir.actions.act_window',res_model='jakh.fabrication.installation',
                    views=[(False,'form')],target='new',context={'default_release_id':self.id})

    def action_accept(self):
        self = authorise(self, ['group_project_manager'])  # noqa: PLW0642
        self._check_stage('released')
        if self.accepted_by:
            return True
        if set(self.installations.issue_id.ids)!=set(self.issues.ids) or any(
                i.create_uid == self.env.user or i.move_ids != self._installation_moves(i.issue_id)
                for i in self.installations):
            raise UserError(_('Verify every installation independently before acceptance.'))
        return super().action_accept()


class FabricationIssue(models.Model):
    _inherit = 'stock.move'

    def _action_done(self, cancel_backorder=False):
        pending = self.filtered(lambda m: m.state not in ('done', 'cancel') and m.jakh_material_request_id)
        if pending:
            self._check_fabrication_lots(pending)
        return super()._action_done(cancel_backorder=cancel_backorder)

    def _check_fabrication_lots(self, pending):
        # A warehouse user's project visibility cannot determine whether a hold applies.
        # This denial-only query neither returns other projects nor posts stock.
        from odoo.tools import SQL
        issues = pending.jakh_material_request_id
        releases = self.env['jakh.fabrication.release']
        releases.flush_model(['issues', 'production_id', 'state', 'recalled'])
        self.env['jakh.fabrication.transfer'].flush_model()
        self.env['jakh.fabrication.installation'].flush_model(['issue_id'])
        self.env['mrp.production'].flush_model(['production_group_id'])
        self.env['stock.move.line'].flush_model(['lot_id', 'move_id', 'quantity'])
        self.flush_model(['state', 'production_id', 'product_id', 'jakh_material_request_id', 'jakh_material_return_id'])
        field = releases._fields['issues']
        self.env.cr.execute(SQL("SELECT %s FROM %s WHERE %s=ANY(%s)",
                                SQL.identifier(field.column2), SQL.identifier(field.relation),
                                SQL.identifier(field.column2), issues.ids))
        controlled = issues.browse([row[0] for row in self.env.cr.fetchall()])
        if not controlled:
            return
        lock_records(controlled, budget=True)
        self.env.cr.execute(SQL("""
            SELECT 1 FROM stock_move m
              JOIN %s link ON link.%s=m.jakh_material_request_id
              JOIN jakh_fabrication_release r ON r.id=link.%s
              LEFT JOIN mrp_production root ON root.id=r.production_id
              LEFT JOIN stock_move_line l ON l.move_id=m.id AND l.quantity>0
             WHERE m.id=ANY(%s) AND (r.state!='released' OR (r.recalled AND m.jakh_material_return_id IS NULL) OR
                   EXISTS (SELECT 1 FROM jakh_fabrication_installation i
                            WHERE i.issue_id=m.jakh_material_request_id)
                   OR NOT EXISTS (
                       SELECT 1 FROM mrp_production p
                       JOIN stock_move output ON output.production_id=p.id
                       JOIN stock_move_line line ON line.move_id=output.id
                       WHERE p.production_group_id=root.production_group_id
                         AND output.state='done' AND output.product_id=root.product_id
                         AND m.product_id=root.product_id AND line.lot_id=l.lot_id AND line.quantity>0)
                   AND NOT EXISTS (
                       SELECT 1 FROM jakh_fabrication_transfer shared
                        WHERE shared.release_id=r.id AND shared.lot_id=l.lot_id AND shared.kind='units'
                          AND shared.state='approved' AND shared.checked_by IS NOT NULL))
             LIMIT 1
        """, SQL.identifier(field.relation), SQL.identifier(field.column2), SQL.identifier(field.column1), pending.ids))
        if self.env.cr.fetchone():
            raise UserError(_('Use this order’s released lot before installation is recorded.'))
        leaving = pending.sudo().filtered(lambda move: move.jakh_material_request_id in controlled and not move.jakh_material_return_id)
        for batch in releases.sudo().search([('issues', 'in', leaving.jakh_material_request_id.ids)]):
            batch._check_site_quantities(leaving.filtered(lambda move, batch=batch: move.jakh_material_request_id in batch.issues))
