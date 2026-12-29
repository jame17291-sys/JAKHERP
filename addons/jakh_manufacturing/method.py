"""How a product is made (29 December 2026).

Engineer to order: one design for one project, approved with its fabrication batch. Make to order: a standard design that is made when
a customer order or a site needs it. Make to stock: a standard design that the workshop keeps on the shelf between two levels.

A standard design is approved once by a second person and is then frozen. A change needs a new approval. Products whose bill of
materials names no method keep working as before.
"""
from markupsafe import escape

from odoo import _, api, Command, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.fields import Domain
from odoo.tools import SQL
from odoo.addons.jakh_operations.models.procurement import form_action, lock_records, refuse_read_only
from .access import _LINK, authorise, require_fabrication

STANDARD = ('order', 'stock')
METHODS = [('project', 'Engineer to order: one design for one project'), ('order', 'Make to order: a standard product, made when it is needed'),
           ('stock', 'Make to stock: a standard product, kept on the shelf')]
_DESIGN = object()  # In-process only: a step of the approval itself.
PLANNERS = ['group_production', 'group_technical', 'group_manager']


class Design(models.Model):
    _name = 'mrp.bom'
    _inherit = ['mrp.bom', 'mail.activity.mixin']

    jakh_method = fields.Selection(METHODS, string='How it is made', index=True, tracking=True)
    design_state = fields.Selection([('draft', 'Being prepared'), ('review', 'Waiting for approval'), ('approved', 'Approved')], default='draft',
                                    required=True, readonly=True, copy=False, tracking=True, string='Standard design')
    design_reference = fields.Char(string='Drawing or data sheet', help='The document and revision that this standard product is made to.')
    design_submitted_by = fields.Many2one('res.users', readonly=True, copy=False, string='Submitted by')
    design_approved_by = fields.Many2one('res.users', readonly=True, copy=False, string='Approved by', tracking=True)
    design_approved_at = fields.Datetime(readonly=True, copy=False, string='Approved on')
    jakh_minimum = fields.Float(string='Make more when stock falls to', digits='Product Unit', copy=False)
    jakh_maximum = fields.Float(string='Fill the stock up to', digits='Product Unit', copy=False)
    jakh_warehouse_id = fields.Many2one('stock.warehouse', string='Kept in store', check_company=True, copy=False)
    can_approve_design = fields.Boolean(compute='_compute_can_approve_design')
    _levels = models.Constraint('CHECK(jakh_minimum >= 0 AND jakh_maximum >= 0)', 'Stock levels cannot be below zero.')
    _free = {'jakh_minimum', 'jakh_maximum', 'jakh_warehouse_id', 'sequence'}
    _guarded = {'design_state', 'design_submitted_by', 'design_approved_by', 'design_approved_at'}

    @api.depends_context('uid')
    @api.depends('design_state', 'design_submitted_by')
    def _compute_can_approve_design(self):
        user = self.env.user
        engineer = user.has_group('jakh_core.group_technical') or user.has_group('jakh_core.group_manager')
        for row in self:
            row.can_approve_design = engineer and row.design_state == 'review' and row.design_submitted_by != user

    @api.constrains('jakh_method', 'jakh_minimum', 'jakh_maximum')
    def _check_levels(self):
        for row in self:
            if row.jakh_method == 'stock' and row.jakh_maximum < row.jakh_minimum:
                raise ValidationError(_('The upper stock level cannot be below the lower one.'))

    def _check_fabrication_edit(self):
        super()._check_fabrication_edit()
        if self.env.context.get('_fabrication_design') is not _DESIGN and self.sudo().filtered(
                lambda row: row.jakh_method in STANDARD and row.design_state != 'draft'):
            raise UserError(_('This standard design is approved or waits for approval. Choose Change the design first.'))

    @api.model_create_multi
    def create(self, vals_list):
        if any(set(vals) & self._guarded for vals in vals_list) or any('default_' + name in self.env.context for name in self._guarded):
            raise AccessError(_('This decision follows its workflow.'))
        return super().create(vals_list)

    def write(self, vals):
        if set(vals) & self._guarded and self.env.context.get('_fabrication_design') is not _DESIGN:
            raise AccessError(_('This decision follows its workflow.'))
        if set(vals) <= self._free | {'message_follower_ids', 'activity_ids', 'message_ids'}:
            # Stock levels follow demand. They are no part of the design.
            result = super(Design, self.with_context(_fabrication_design=_DESIGN)).write(vals)
            if set(vals) & self._free - {'sequence'}:
                self.filtered(lambda row: row.jakh_method == 'stock' and row.design_state == 'approved')._apply_levels()
            return result
        return super().write(vals)

    def _set_design(self, **vals):
        self.sudo().with_context(_fabrication_design=_DESIGN).write(vals)

    @api.model
    def _bom_find_domain(self, products, picking_type=None, company_id=False, bom_type=False):
        """A design for one project never answers an ordinary demand."""
        domain = super()._bom_find_domain(products, picking_type=picking_type, company_id=company_id, bom_type=bom_type)
        return Domain(domain) & Domain('jakh_method', '!=', 'project')

    # ------------------------------------------------------------ approval

    def _check_design(self):
        self.ensure_one()
        if self.jakh_method not in STANDARD:
            raise UserError(_('Only a standard product is approved here. A design for one project is approved with its fabrication batch.'))
        if self.type != 'normal' or not (self.product_id or self.product_tmpl_id.product_variant_id).is_storable:
            raise UserError(_('A standard design makes a product that is kept in stock.'))
        if not self.bom_line_ids:
            raise UserError(_('Add the components first.'))
        if not (self.design_reference or '').strip():
            raise UserError(_('Give the drawing or data sheet that this product is made to.'))
        if self.jakh_method == 'stock' and not self.jakh_maximum:
            raise UserError(_('Give the stock levels between which this product is kept.'))

    def action_submit_design(self):
        row = authorise(self, PLANNERS, 'read')
        lock_records(row, touch=True)
        if row.design_state != 'draft':
            raise UserError(_('This step does not fit the current stage. Refresh the page.'))
        row._check_design()
        row._set_design(design_state='review', design_submitted_by=self.env.uid)
        people = (self.env.ref('jakh_core.group_technical').sudo().user_ids or self.env.ref('jakh_core.group_manager').sudo().user_ids).filtered(
            lambda user: user.active and user != self.env.user and (not row.company_id or row.company_id in user.company_ids))[:10]
        for user in people:
            row.with_context(_fabrication_design=_DESIGN).activity_schedule(
                'mail.mail_activity_data_todo', user_id=user.id, summary=_('Approve a standard design'))
        return True

    def action_approve_design(self):
        row = authorise(self, ['group_technical', 'group_manager'], 'read')
        lock_records(row, touch=True)
        if row.design_state != 'review':
            raise UserError(_('This step does not fit the current stage. Refresh the page.'))
        if row.design_submitted_by == self.env.user:
            raise AccessError(_('Someone else approves this design.'))
        row._check_design()
        row._check_bom_cycle()
        row._set_design(design_state='approved', design_approved_by=self.env.uid, design_approved_at=fields.Datetime.now())
        row.with_context(_fabrication_design=_DESIGN).activity_ids.unlink()
        row._apply_routes()
        if row.jakh_method == 'stock':
            row._apply_levels()
        self.env['jakh.audit.event']._append(row.company_id or self.env.company, 'design.approved', row, {
            'product': row.product_tmpl_id.id, 'method': row.jakh_method, 'reference': row.design_reference,
            'components': [[line.product_id.id, line.product_qty] for line in row.bom_line_ids]})
        return True

    def action_change_design(self):
        """Open the design again. Orders that were confirmed keep the components they started with."""
        row = authorise(self, PLANNERS, 'read')
        lock_records(row, touch=True)
        if row.design_state == 'draft' or row.jakh_method not in STANDARD:
            raise UserError(_('This step does not fit the current stage. Refresh the page.'))
        row._set_design(design_state='draft', design_submitted_by=False, design_approved_by=False, design_approved_at=False)
        row.with_context(_fabrication_design=_DESIGN).activity_ids.unlink()
        self.env['jakh.audit.event']._append(row.company_id or self.env.company, 'design.reopened', row, {'reference': row.design_reference})
        return True

    def _apply_routes(self):
        """The product is made here. When it is made to order, each sale starts its own order."""
        stores = self.env['stock.warehouse'].sudo().search([('company_id', '=', (self.company_id or self.env.company).id)])
        stores.filtered(lambda store: not store.manufacture_to_resupply).manufacture_to_resupply = True
        to_order = self.env.ref('stock.route_warehouse0_mto').sudo().with_context(active_test=False)
        product = self.product_tmpl_id.sudo().with_context(active_test=False)
        if self.jakh_method == 'order':
            if not (to_order.active and to_order.product_selectable):
                to_order.write({'active': True, 'product_selectable': True})  # Its rules are archived with it.
            product.write({'route_ids': [Command.link(to_order.id)]})
            self.env['stock.warehouse.orderpoint'].sudo().search(self._orderpoint_domain()).active = False
        elif to_order in product.route_ids:
            product.write({'route_ids': [Command.unlink(to_order.id)]})

    def _orderpoint_domain(self):
        products = self.product_id or self.product_tmpl_id.product_variant_ids
        return [('product_id', 'in', products.ids), ('bom_id', '=', self.id)]

    def _apply_levels(self):
        """One stock rule for each product made to this design."""
        Rule = self.env['stock.warehouse.orderpoint'].sudo().with_context(active_test=False)
        for row in self.sudo():
            company = row.company_id or self.env.company
            store = row.jakh_warehouse_id or self.env['stock.warehouse'].sudo().search([('company_id', '=', company.id)], limit=1)
            products = row.product_id or row.product_tmpl_id.product_variant_ids
            if len(products) != 1:
                raise UserError(_('Choose the product variant that is kept in stock.'))
            levels = {'product_min_qty': row.jakh_minimum, 'product_max_qty': row.jakh_maximum}
            for rule in Rule.search(row._orderpoint_domain()).filtered(lambda rule: rule.warehouse_id != store):
                rule.active = False
            same = Rule.search([('product_id', '=', products.id), ('location_id', '=', store.lot_stock_id.id), ('company_id', '=', company.id)], limit=1)
            values = {**levels, 'bom_id': row.id, 'route_id': self.env.ref('mrp.route_warehouse0_manufacture').id, 'trigger': 'auto', 'active': True}
            if same:
                same.write(values)
            else:
                Rule.create({**values, 'product_id': products.id, 'warehouse_id': store.id, 'location_id': store.lot_stock_id.id,
                             'company_id': company.id})

    def action_open_orders(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': _('Production orders'), 'res_model': 'mrp.production', 'view_mode': 'list,form',
                'views': [(False, 'list'), (False, 'form')], 'domain': [('bom_id', '=', self.id)], 'context': {'default_bom_id': self.id}}


class DesignRule(models.Model):
    _inherit = 'stock.rule'

    def _should_auto_confirm_procurement_mo(self, p):
        """An order for a design that is not approved is kept as a draft, so the sale or the stock rule does not stop."""
        return not p._design_missing() and super()._should_auto_confirm_procurement_mo(p)


class MadeOrder(models.Model):
    _inherit = 'mrp.production'

    jakh_method = fields.Selection(related='bom_id.jakh_method', string='How it is made', store=True)
    jakh_material_request_id = fields.Many2one('jakh.material.request', string='Site demand', readonly=True, copy=False, index='btree_not_null',
                                               check_company=True, ondelete='restrict')

    def _fabrication_links(self):
        return super()._fabrication_links() | {'jakh_material_request_id'}

    def _quality_project(self):
        self.ensure_one()
        return self.project_id or self.jakh_material_request_id.project_id

    def _design_missing(self):
        """Standard designs that nobody approved yet. A batch of a project has its own approval."""
        orders = self.sudo().filtered(lambda order: order.bom_id.jakh_method in STANDARD and order.bom_id.design_state != 'approved')
        return orders.filtered(lambda order: not order._controlled()) if orders else orders

    def action_confirm(self):
        missing = self._design_missing()
        if missing:
            raise UserError(_('The design of %s is not approved yet. Ask the technical office to approve it.',
                              ', '.join(missing.product_id.mapped('display_name'))))
        return super().action_confirm()


class SiteDemand(models.Model):
    _inherit = 'jakh.material.request'

    production_ids = fields.One2many('mrp.production', 'jakh_material_request_id', readonly=True, string='Production orders',
                                     groups='mrp.group_mrp_user,stock.group_stock_user')
    in_production = fields.Float(compute='_compute_in_production', compute_sudo=True, digits=(16, 6), min_display_digits=2, string='Being made')
    can_be_made = fields.Boolean(compute='_compute_in_production', compute_sudo=True)

    @api.depends('production_ids.state', 'production_ids.product_uom_qty', 'product_id')
    def _compute_in_production(self):
        for row in self:
            row.in_production = sum(row.production_ids.filtered(lambda order: order.state not in ('done', 'cancel')).mapped('product_uom_qty'))
            row.can_be_made = bool(row.product_id and row._design())

    def _design(self):
        """The approved standard design for this product."""
        self.ensure_one()
        found = self.env['mrp.bom'].sudo()._bom_find(self.product_id, company_id=self.company_id.id, bom_type='normal')[self.product_id]
        return found if found.jakh_method in STANDARD and found.design_state == 'approved' else found.browse()

    def action_make(self):
        """Order what the store cannot give from the workshop. The finished goods are kept for this project."""
        self.ensure_one()
        refuse_read_only(self.env)
        require_fabrication(self.env, ['group_production', 'group_project_manager', 'group_procurement', 'group_manager'])
        self.check_access('read')
        row = self.sudo()
        lock_records(row, touch=True)
        row.project_id._jakh_assert_open()
        if row.state != 'approved':
            raise UserError(_('Approve the site demand before it is made in the workshop.'))
        design = row._design()
        if not design:
            raise UserError(_('There is no approved standard design for this product.'))
        row._refresh_quantities()
        needed = row.shortage_quantity - row.in_production
        if row.uom_id.compare(needed, 0) <= 0:
            raise UserError(_('The store and the orders that are open cover this demand.'))
        store = row.source_location_id.warehouse_id
        order = self.env['mrp.production'].sudo().with_company(row.company_id).with_context(_fabrication_link=_LINK).create({
            'product_id': row.product_id.id, 'bom_id': design.id, 'product_qty': row.uom_id._compute_quantity(needed, design.uom_id),
            'uom_id': design.uom_id.id, 'company_id': row.company_id.id, 'origin': row.name, 'jakh_material_request_id': row.id,
            'location_dest_id': row.source_location_id.id, 'date_deadline': row.required_date,
            **({'picking_type_id': store.manu_type_id.id} if store.manu_type_id else {})})
        order.action_confirm()
        order = self.env['mrp.production'].browse(order.id)
        self.env['jakh.audit.event']._append(row.company_id, 'material.made', self, {'order': order.id, 'quantity': needed})
        row.message_post(body=_('%(quantity)s %(unit)s are made in the workshop with order %(order)s.', quantity='%g' % needed,
                                 unit=escape(row.uom_id.name), order=escape(order.sudo().name)))
        return form_action(order) if order.has_access('read') else True

    def action_prepare_shortage(self):
        self.ensure_one()
        if not self.request_id and self.state == 'approved' and self.uom_id.compare(self.in_production, 0) > 0:
            self._refresh_quantities()
            if self.uom_id.compare(self.shortage_quantity, self.in_production) <= 0:
                raise UserError(_('The workshop is making what is missing. Cancel its order before buying the goods.'))
        return super().action_prepare_shortage()

    def action_open_production(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': _('Production orders'), 'res_model': 'mrp.production', 'view_mode': 'list,form',
                'views': [(False, 'list'), (False, 'form')], 'domain': [('jakh_material_request_id', '=', self.id)]}


class MadeStock(models.Model):
    _inherit = 'jakh.project.stock'

    _depends = {'mrp.production': ['jakh_material_request_id', 'product_id'], 'stock.move': ['production_id']}

    def _movements(self):
        """Goods that the workshop made for a site belong to its project."""
        return super()._movements() + [SQL(self._line_columns(13, 'demand.project_id', 'target', '') + """
              FROM stock_move_line line
              JOIN stock_move move ON move.id = line.move_id
              JOIN stock_location source ON source.id = line.location_id
              JOIN stock_location target ON target.id = line.location_dest_id
              JOIN mrp_production made ON made.id = move.production_id AND made.product_id = line.product_id
              JOIN jakh_material_request demand ON demand.id = made.jakh_material_request_id
             WHERE line.state = 'done' AND line.owner_id IS NULL AND source.usage = 'production' AND target.usage = 'internal'""")]
