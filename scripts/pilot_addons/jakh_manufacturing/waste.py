"""Waste that leaves the workshop: what, how much, who took it, where it went and the evidence.

Weights and routes are recorded facts, not a statement of legal compliance. Haulage bills and
scrap sales stay in accounting. Finance links the posted line, once, and nothing is posted here.
"""
import math
from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.addons.jakh_operations.models.procurement import lock_records, refuse_read_only
from .access import authorise, require_fabrication
from .scrap import MONEY


HANDLERS = ['group_storekeeper', 'group_production', 'group_quality', 'group_manager']
FACTS = {'project_id', 'date', 'stream', 'route', 'mass_kg', 'carrier_id', 'destination', 'manifest', 'permit', 'permit_until',
         'note', 'scrap_ids'}
LINKS = {'sale_line_id', 'bill_line_id'}


class Waste(models.Model):
    _name = 'jakh.fabrication.waste'
    _inherit = ['mail.thread']
    _description = 'Waste transfer'
    _rec_name = 'manifest'
    _order = 'date desc, id desc'
    _check_company_auto = True

    company_id = fields.Many2one('res.company', required=True, readonly=True, default=lambda self: self.env.company)
    project_id = fields.Many2one('project.project', check_company=True, ondelete='restrict', string='Project')
    date = fields.Date(required=True, default=fields.Date.context_today, string='Collected on')
    stream = fields.Selection([('steel', 'Steel'), ('aluminium', 'Aluminium'), ('concrete', 'Concrete'), ('timber', 'Timber'),
                               ('services', 'Cables and pipes'), ('packaging', 'Packaging'), ('general', 'Mixed general waste'),
                               ('hazardous', 'Hazardous waste')], required=True, tracking=True, string='Waste type')
    route = fields.Selection([('reuse', 'Reused'), ('recycle', 'Recycled'), ('sale', 'Sold as scrap'),
                              ('supplier', 'Returned to supplier'), ('landfill', 'Landfill'),
                              ('treatment', 'Licensed treatment')], required=True, tracking=True, string='Where it goes')
    mass_kg = fields.Float(required=True, digits=(16, 3), min_display_digits=2, tracking=True, string='Net weight (kg)')
    diverted_kg = fields.Float(compute='_diverted', store=True, digits=(16, 3), min_display_digits=2,
                               string='Kept out of landfill (kg)')
    carrier_id = fields.Many2one('res.partner', required=True, check_company=True, ondelete='restrict', tracking=True,
                                 string='Collected by')
    destination = fields.Char(string='Destination')
    manifest = fields.Char(required=True, tracking=True, string='Transfer note number')
    permit = fields.Char(string='Carrier permit reference')
    permit_until = fields.Date(string='Permit valid until')
    note = fields.Char(string='Remarks')
    scrap_ids = fields.Many2many('jakh.fabrication.scrap', 'jakh_fab_waste_scrap_rel', 'waste_id', 'scrap_id',
                                 check_company=True, string='Scrap records')
    state = fields.Selection([('draft', 'Preparing'), ('dispatched', 'Collected'), ('closed', 'Closed'),
                              ('cancelled', 'Cancelled')], default='draft', required=True, readonly=True, tracking=True, string='Stage')
    dispatched_by = fields.Many2one('res.users', readonly=True, string='Handed over by')
    closed_by = fields.Many2one('res.users', readonly=True, string='Checked by')
    currency_id = fields.Many2one(related='company_id.currency_id')
    sale_line_id = fields.Many2one('account.move.line', check_company=True, ondelete='restrict', copy=False,
                                   string='Scrap sale invoice line', groups=MONEY)
    bill_line_id = fields.Many2one('account.move.line', check_company=True, ondelete='restrict', copy=False,
                                   string='Haulage bill line', groups=MONEY)
    sale_amount = fields.Monetary(compute='_amounts', compute_sudo=True, groups=MONEY, string='Scrap sale')
    haulage_cost = fields.Monetary(compute='_amounts', compute_sudo=True, groups=MONEY, string='Haulage cost')

    _weight = models.Constraint('CHECK(mass_kg > 0)', 'Enter the net weight.')
    _one_note = models.UniqueIndex("(company_id, carrier_id, lower(manifest)) WHERE state != 'cancelled'",
                                   'This transfer note is already recorded for this carrier.')
    _one_sale = models.UniqueIndex('(sale_line_id) WHERE sale_line_id IS NOT NULL',
                                   'This accounting line is already linked to a waste transfer.')
    _one_bill = models.UniqueIndex('(bill_line_id) WHERE bill_line_id IS NOT NULL',
                                   'This accounting line is already linked to a waste transfer.')

    @api.depends('route', 'mass_kg')
    def _diverted(self):
        for row in self:
            row.diverted_kg = 0 if row.route in ('landfill', 'treatment') else row.mass_kg

    @api.depends('sale_line_id.balance', 'bill_line_id.balance')
    def _amounts(self):
        for row in self:
            row.sale_amount, row.haulage_cost = -row.sale_line_id.balance, row.bill_line_id.balance

    @api.model_create_multi
    def create(self, vals_list):
        refuse_read_only(self.env)
        require_fabrication(self.env, HANDLERS)
        for vals in vals_list:
            if set(vals) - FACTS or any('default_' + name in self.env.context for name in set(self._fields) - FACTS):
                raise AccessError(_('Waste transfers are controlled by workflow.'))
            vals['manifest'] = (vals.get('manifest') or '').strip()
            self._check_weight(vals.get('mass_kg'))
            self._check_note(self.env.company, vals.get('carrier_id'), vals['manifest'])
        rows = super().create(vals_list)
        for row in rows:
            row._check_content()
        return rows

    @api.model
    def _check_weight(self, mass):
        if not isinstance(mass, (int, float)) or not math.isfinite(mass) or mass <= 0:
            raise UserError(_('Enter the net weight.'))

    @api.model
    def _check_note(self, company, carrier, manifest, but=False):
        """The database refuses a repeat as well. This only says so in plain words."""
        exact = (manifest or '').replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_')
        if exact and self.sudo().search_count([
                ('id', '!=', but), ('state', '!=', 'cancelled'), ('company_id', '=', company.id),
                ('carrier_id', '=', carrier), ('manifest', '=ilike', exact)], limit=1):
            raise UserError(_('This transfer note is already recorded for this carrier.'))

    def _check_content(self):
        row = self.sudo()
        if row.company_id not in self.env.companies or row.project_id and row.project_id.company_id != row.company_id:
            raise UserError(_('Choose a project in the active company.'))
        if not row.manifest:
            raise UserError(_('Enter the transfer note number.'))
        if row.stream == 'hazardous' and (row.route != 'treatment' or not (row.permit or '').strip() or not row.permit_until):
            raise UserError(_('Send hazardous waste to licensed treatment and record the carrier permit with its expiry date.'))
        if row.permit_until and row.permit_until < row.date:
            raise UserError(_('The carrier permit expired on %s. Record a valid permit first.', fields.Date.to_string(row.permit_until)))
        if row.scrap_ids:
            self.scrap_ids.check_access('read')
            # Two transfers cannot claim the same scrap. The second waits here, then sees the first.
            lock_records(row.scrap_ids, touch=True)
            if any(item.state != 'posted' or row.project_id and item.project_id != row.project_id
                   or item.waste_ids.filtered(lambda other: other != row and other.state != 'cancelled') for item in row.scrap_ids):
                raise UserError(_('Choose scrapped items of this project that are not on another transfer.'))

    @api.onchange('carrier_id')
    def _known_permit(self):
        """The permit this carrier showed last time, if it is still valid."""
        for row in self.filtered('carrier_id'):
            last = self.search([('carrier_id', '=', row.carrier_id.id), ('permit_until', '>=', row.date)], order='permit_until desc', limit=1)
            row.permit, row.permit_until = last.permit or row.permit, last.permit_until or row.permit_until

    def _set(self, vals):
        return super().write(vals)

    def write(self, vals):
        refuse_read_only(self.env)
        lock_records(self, touch=True)
        names = set(vals)
        for row in self:
            if names and names <= LINKS and row.state != 'cancelled':
                require_fabrication(self.env, ['group_finance'])
            elif names <= FACTS and row.state == 'draft':
                require_fabrication(self.env, HANDLERS)
            else:
                raise AccessError(_('Waste transfers are controlled by workflow.'))
        if 'mass_kg' in vals:
            self._check_weight(vals['mass_kg'])
        if 'manifest' in vals:
            vals = dict(vals, manifest=(vals['manifest'] or '').strip())
        for row in self:
            if names & {'manifest', 'carrier_id'}:
                self._check_note(row.company_id, vals.get('carrier_id', row.carrier_id.id),
                                 vals.get('manifest', row.manifest), but=row.id)
            row._check_links(vals)
        result = super().write(vals)
        for row in self:
            if names & LINKS:
                row._check_accounting()
            if names & FACTS:
                row._check_content()
        return result

    def unlink(self):
        raise AccessError(_('Waste transfers are controlled by workflow.'))

    def _check_accounting(self):
        """A posted line for the same company and carrier, used once."""
        row = self.sudo()
        for name, kind in (('sale_line_id', 'out_invoice'), ('bill_line_id', 'in_invoice')):
            line = row[name]
            if not line:
                continue
            if (line.parent_state != 'posted' or line.move_id.move_type != kind or line.display_type != 'product'
                    or line.company_id != row.company_id
                    or line.partner_id.commercial_partner_id != row.carrier_id.commercial_partner_id
                    or kind == 'out_invoice' and row.route != 'sale'):
                raise UserError(_('Choose a posted line for this carrier. Sales need the route "Sold as scrap".'))

    def _check_links(self, vals):
        """One accounting line belongs to one transfer. Two people linking it at once are taken in turn."""
        for name in LINKS & set(vals):
            line = self.env['account.move.line'].browse(vals[name] or []).exists()
            if line:
                lock_records(line, budget=True)
                if self.sudo().search_count([('id', '!=', self.id), (name, '=', line.id)], limit=1):
                    raise UserError(_('This accounting line is already linked to a waste transfer.'))

    def action_dispatch(self):
        self = authorise(self, HANDLERS)  # noqa: PLW0642
        lock_records(self, touch=True)
        if self.state != 'draft':
            raise UserError(_('This transfer has already been handed over.'))
        self._check_content()
        return self._set(dict(state='dispatched', dispatched_by=self.env.uid))

    def action_close(self):
        self = authorise(self, ['group_quality'])  # noqa: PLW0642
        lock_records(self, touch=True)
        if self.state != 'dispatched':
            raise UserError(_('Hand over the waste before closing its transfer.'))
        if self.env.user in (self.create_uid, self.dispatched_by):
            raise AccessError(_('A different person must check this transfer.'))
        if not self.env['ir.attachment'].search_count([('res_model', '=', self._name), ('res_id', '=', self.id)], limit=1):
            raise UserError(_('Attach the signed transfer note or weighbridge ticket.'))
        return self._set(dict(state='closed', closed_by=self.env.uid))

    def action_cancel(self):
        self = authorise(self, ['group_quality', 'group_manager'])  # noqa: PLW0642
        lock_records(self, touch=True)
        if self.state not in ('draft', 'dispatched') or self.sale_line_id or self.bill_line_id:
            raise UserError(_('A closed or invoiced transfer stays on record.'))
        return self._set(dict(state='cancelled'))
