"""Site stores and material quantities (30 October 2026).

- A project can have its own store: a native Odoo warehouse. Purchase orders released from
  its requisitions receive into it, its material requests issue from it, and stock, transfers
  between sites, counts and reordering use the native warehouse features.
- A material request batch asks for several products at once; submitting it creates the
  controlled one-product material requests that stores issue against.
- Material budget lines with a product compare the budgeted quantity with what was issued
  (net of returns) to that WBS line.

Returnable items on site (31 October 2026, plan E5; critique 33). With its store, a project gets a
"Returnable items on site" location: scaffold, props, fence panels and tools lent to the project stay
company stock there, outside the store's stock location, so material requests never count them as stock
to issue. Returnable and serialised products are lent (jakh_resources: transfers), never issued.
"""
import re

from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError, ValidationError

from .procurement import require_role

# Who raises site material requests (the same roles that create single-product material requests).
REQUESTERS = ['group_manager', 'group_project_manager', 'group_procurement', 'group_material_requester']
# Products of these site tracking classes are lent to projects, not issued (plan E5).
LENT_CLASSES = ('returnable', 'serialised')


def lent_product(product):
    """Whether a product is lent to projects rather than issued: its category, or its parent's, says
    returnable or tracked by serial number."""
    return product.sudo().categ_id._jakh_tracking_class() in LENT_CLASSES


class Project(models.Model):
    _inherit = 'project.project'

    jakh_warehouse_id = fields.Many2one('stock.warehouse', string='Site store', check_company=True, copy=False,
                                        help="The project's own store. Requisitioned goods are received into it and site materials are issued from it.")
    jakh_returnable_location_id = fields.Many2one('stock.location', string='Returnable items on site', readonly=True, copy=False,
                                                  check_company=True,
                                                  help='Where items lent to the project are held: company stock outside the site store\'s '
                                                       'stock, so material requests never issue them. Created with the site store.')
    jakh_returnable_wbs_id = fields.Many2one('jakh.wbs', string='WBS line for returnable items', copy=False, check_company=True,
                                             domain="[('project_id', '=', id), ('state', '=', 'released')]",
                                             help='The WBS line charged for returnable items and tools lent to the project, such as a '
                                                  'preliminaries line.')

    @api.constrains('jakh_returnable_wbs_id')
    def _check_returnable_wbs(self):
        if self.filtered(lambda project: project.jakh_returnable_wbs_id and project.jakh_returnable_wbs_id.project_id != project):
            raise ValidationError(_('Choose a WBS line of this project for its returnable items.'))

    @api.constrains('jakh_warehouse_id')
    def _check_site_store(self):
        """A site store is one project's (plan M4): what it holds is that project's to clear before demobilisation and final
        closure. Stores older projects already share stay as they are until one of them leaves."""
        Project = self.sudo().with_context(active_test=False)
        for project in self.filtered('jakh_warehouse_id'):
            other = Project.search([('jakh_warehouse_id', '=', project.jakh_warehouse_id.id), ('id', '!=', project.id)], limit=1)
            if other:
                raise ValidationError(_('%(store)s is the site store of %(project)s: each project has its own site store.',
                                        store=project.jakh_warehouse_id.display_name, project=other.display_name))

    def write(self, values):
        if 'jakh_warehouse_id' in values:
            for project in self.filtered(lambda project: project.jakh_warehouse_id.id != (values['jakh_warehouse_id'] or False)):
                project._jakh_check_store_empty()
        return super().write(values)

    def _jakh_check_store_empty(self):
        """A project's site store is changed or cleared only once it holds nothing (plan M4), so stock is never left in a
        store no project answers for. A store the project shares with another (older data) stays with that one."""
        self.ensure_one()
        project = self.sudo()
        store = project.jakh_warehouse_id
        if not store or project.with_context(active_test=False).search_count(
                [('jakh_warehouse_id', '=', store.id), ('id', '!=', project.id)], limit=1):
            return
        locations, _returnable = self._jakh_site_locations()
        if locations and self.env['stock.quant'].sudo().search_count([('location_id', 'in', locations.ids), ('quantity', '>', 0)], limit=1):
            raise UserError(_('%(store)s still holds stock of %(project)s: move it, return it to its supplier or issue it on a material '
                              'request before the project changes its site store.', store=store.display_name, project=project.display_name))

    def action_jakh_create_store(self):
        require_role(self.env, ['group_manager', 'group_project_manager', 'group_storekeeper'])
        return self._jakh_create_store()

    def _jakh_create_store(self):
        """Create the site store of these projects, with their location for returnable items. Callers
        check the role; written as superuser."""
        # Archived warehouses keep their names and codes, so they count too.
        Warehouse = self.env['stock.warehouse'].sudo().with_context(active_test=False)
        for project in self:
            if project.jakh_warehouse_id:
                project._jakh_returnable_location()
                continue
            company = project.company_id or self.env.company
            base = re.sub(r'[^A-Z0-9]', '', (project.name or 'SITE').upper())[:3] or 'S'
            code, number = base, 1
            while Warehouse.search_count([('code', '=', code), ('company_id', '=', company.id)]):
                number += 1
                code = ('%s%d' % (base[:5 - len(str(number))], number))[:5]
            name = _('%s store', project.name)[:60]
            if Warehouse.search_count([('name', '=', name), ('company_id', '=', company.id)]):
                name = '%s (%s)' % (name[:52], code)
            warehouse = Warehouse.with_company(company).create({'name': name, 'code': code, 'company_id': company.id})
            project.sudo().jakh_warehouse_id = warehouse
            project.sudo().message_post(body=_('Site store %(store)s created (code %(code)s).', store=warehouse.name, code=code),
                                        author_id=self.env.user.partner_id.id)
            project._jakh_returnable_location()
        return True

    def _jakh_returnable_location(self):
        """The project's location for returnable items on site, created on first use for a project whose
        store existed before 31 October 2026. It sits in the store's warehouse beside its stock location,
        never inside it (critique 33), so it is company stock that material requests do not count."""
        self.ensure_one()
        project = self.sudo()
        if project.jakh_returnable_location_id:
            return project.jakh_returnable_location_id
        warehouse = project.jakh_warehouse_id
        if not warehouse:
            raise UserError(_('Create the site store of %s first: items lent to it are held beside it.', project.display_name))
        location = self.env['stock.location'].sudo().create({
            'name': _('Returnable items on site'), 'usage': 'internal', 'location_id': warehouse.view_location_id.id,
            'company_id': warehouse.company_id.id, 'jakh_returnable_project_id': project.id})
        project.jakh_returnable_location_id = location
        return location

    def action_jakh_store_stock(self):
        self.ensure_one()
        if not self.jakh_warehouse_id:
            raise UserError(_('Create the site store first.'))
        return {'type': 'ir.actions.act_window', 'res_model': 'stock.quant', 'view_mode': 'list', 'views': [(False, 'list')], 'name': _('Stock in %s', self.jakh_warehouse_id.name),
                'domain': [('location_id', 'child_of', self.jakh_warehouse_id.view_location_id.id), ('location_id.usage', '=', 'internal'),
                           ('location_id.jakh_returnable_project_id', '=', False)]}


class StockLocation(models.Model):
    _inherit = 'stock.location'

    jakh_returnable_project_id = fields.Many2one('project.project', string='Returnable items of project', readonly=True, index='btree_not_null',
                                                 copy=False, help='Set on the location that holds items lent to this project.')


class Warehouse(models.Model):
    _inherit = 'stock.warehouse'

    jakh_project_ids = fields.One2many('project.project', 'jakh_warehouse_id', string='Projects')


class PurchaseRequest(models.Model):
    _inherit = 'jakh.purchase.request'

    def action_release(self):
        result = super().action_release()
        # Receive into the project's site store when it has one (before anything is received).
        for request in self:
            store = request.project_id.jakh_warehouse_id
            order = request.purchase_order_id
            if store and order and order.state in ('draft', 'sent') and order.picking_type_id != store.in_type_id:
                order.sudo().picking_type_id = store.in_type_id
        return result


class MaterialRequest(models.Model):
    _inherit = 'jakh.material.request'

    batch_id = fields.Many2one('jakh.material.request.batch', string='Site request', readonly=True, copy=False, index=True)

    @api.model_create_multi
    def create(self, values_list):
        if not self.env.su and any(values.get('batch_id') for values in values_list):
            raise AccessError(_('Material requests are linked to a site request when it is submitted.'))
        return super().create(values_list)

    def write(self, values):
        if 'batch_id' in values and not self.env.su:
            raise AccessError(_('Material requests are linked to a site request when it is submitted.'))
        return super().write(values)

    @api.onchange('project_id')
    def _onchange_project_store(self):
        store = self.project_id.jakh_warehouse_id
        if store and not self.source_location_id:
            self.source_location_id = store.lot_stock_id

    @api.constrains('product_id', 'source_location_id')
    def _check_not_lent(self):
        # Returnable and serialised items are lent through transfers and stay company stock; issuing
        # them would expense them in full (critique 33 of the plant plan).
        for row in self:
            if row.product_id and lent_product(row.product_id):
                raise ValidationError(_('%s is lent to projects, not issued: transfer it to the project\'s returnable items on site.',
                                        row.product_id.display_name))
            if row.source_location_id.sudo().jakh_returnable_project_id:
                raise ValidationError(_('Items on loan to a project are not issued from its returnable items on site.'))


class MaterialRequestBatch(models.Model):
    _name = 'jakh.material.request.batch'
    _description = 'Site material request (several products)'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _check_company_auto = True
    _order = 'required_date desc, id desc'

    name = fields.Char(string='Number', required=True, readonly=True, copy=False, default=lambda self: _('New'))
    project_id = fields.Many2one('project.project', required=True, index=True)
    company_id = fields.Many2one(related='project_id.company_id', store=True, index=True)
    wbs_id = fields.Many2one('jakh.wbs', string='WBS line', required=True, check_company=True, domain="[('project_id', '=', project_id), ('state', '=', 'released')]")
    # Optional on a preliminaries WBS line only (critique 54 of the plant plan), unless it carries a BOQ item
    # (a priced preliminaries item: filled in when it is the only one); each request checks it.
    wbs_is_prelims = fields.Boolean(related='wbs_id.jakh_is_prelims', string='Preliminaries WBS line')
    contract_line_id = fields.Many2one('jakh.project.contract.line', string='BOQ item', check_company=True,
                                       domain="[('wbs_id', '=', wbs_id)]")
    location_id = fields.Many2one('jakh.project.location', string='Building / zone', check_company=True)
    discipline_id = fields.Many2one('jakh.discipline', check_company=True)
    required_date = fields.Date(required=True, default=fields.Date.context_today)
    source_location_id = fields.Many2one('stock.location', string='Issue from', required=True, check_company=True,
                                         domain="[('usage', '=', 'internal')]")
    consumption_location_id = fields.Many2one('stock.location', string='Consumed at', required=True, check_company=True,
                                              domain="[('usage', '=', 'inventory')]")
    reason = fields.Text(required=True, help='What the material is for.')
    line_ids = fields.One2many('jakh.material.request.batch.line', 'batch_id', string='Materials', copy=True)
    request_ids = fields.One2many('jakh.material.request', 'batch_id', string='Material requests', readonly=True)
    state = fields.Selection([('draft', 'Draft'), ('submitted', 'Submitted'), ('done', 'Fully issued'), ('cancelled', 'Cancelled')],
                             compute='_compute_state', store=True, tracking=True, string='Status')

    @api.depends('request_ids.state')
    def _compute_state(self):
        for batch in self:
            states = set(batch.request_ids.mapped('state'))
            if not states:
                batch.state = 'draft'
            elif states <= {'cancelled'}:
                batch.state = 'cancelled'
            elif states <= {'done', 'cancelled'}:
                batch.state = 'done'
            else:
                batch.state = 'submitted'

    @api.onchange('project_id')
    def _onchange_project_store(self):
        store = self.project_id.jakh_warehouse_id
        if store and not self.source_location_id:
            self.source_location_id = store.lot_stock_id

    @api.model_create_multi
    def create(self, values_list):
        require_role(self.env, REQUESTERS)
        for values in values_list:
            if values.get('name', _('New')) in (_('New'), 'New', False):
                values['name'] = self.env['ir.sequence'].next_by_code('jakh.material.request.batch') or _('New')
            self.env['jakh.wbs']._jakh_default_boq_item(values)
        return super().create(values_list)

    @api.onchange('wbs_id')
    def _onchange_wbs_boq_item(self):
        for batch in self.filtered(lambda batch: batch.wbs_id and not batch.contract_line_id):
            batch.contract_line_id = self.env['jakh.wbs']._jakh_default_boq_item({'wbs_id': batch.wbs_id.id}).get('contract_line_id', False)

    def write(self, values):
        require_role(self.env, REQUESTERS)
        if self.filtered('request_ids') and set(values) - {'message_main_attachment_id'}:
            raise AccessError(_('A submitted material request is changed through its individual requests.'))
        return super().write(values)

    @api.constrains('wbs_id', 'contract_line_id', 'location_id')
    def _check_dimensions(self):
        if self.filtered(lambda batch: not (batch.contract_line_id and batch.location_id) and not batch.wbs_id.jakh_is_prelims):
            raise ValidationError(_('Give the BOQ item and the building or zone. Only a preliminaries WBS line may go without them.'))
        for batch in self.filtered(lambda batch: not batch.contract_line_id and batch.wbs_id.jakh_is_prelims and batch.wbs_id._jakh_boq_items()):
            raise ValidationError(_('Give the BOQ item: %s carries an item of the client\'s BOQ, and what is charged to it belongs to that item.',
                                    batch.wbs_id.display_name))

    def action_submit(self):
        Request = self.env['jakh.material.request']
        for batch in self:
            if batch.request_ids:
                continue
            if not batch.line_ids:
                raise UserError(_('Add at least one material to %s.', batch.name))
            requests = Request.create([{
                'name': '%s/%02d' % (batch.name, number), 'project_id': batch.project_id.id, 'wbs_id': batch.wbs_id.id, 'contract_line_id': batch.contract_line_id.id,
                'location_id': batch.location_id.id, 'discipline_id': batch.discipline_id.id, 'product_id': line.product_id.id,
                'quantity': line.quantity, 'required_date': batch.required_date, 'source_location_id': batch.source_location_id.id,
                'consumption_location_id': batch.consumption_location_id.id,
                'reason': '%s\n%s' % (batch.reason, line.note) if line.note else batch.reason,
            } for number, line in enumerate(batch.line_ids, 1)])
            requests.sudo().write({'batch_id': batch.id})
            requests.action_submit()
            batch.message_post(body=_('%s material requests submitted.', len(requests)))
        return True

    def action_open_requests(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'res_model': 'jakh.material.request', 'view_mode': 'list,form', 'views': [(False, 'list'), (False, 'form')],
                'name': _('Material requests of %s', self.name), 'domain': [('batch_id', '=', self.id)]}


class MaterialRequestBatchLine(models.Model):
    _name = 'jakh.material.request.batch.line'
    _description = 'Material on a site material request'
    _order = 'batch_id, sequence, id'

    @api.model_create_multi
    def create(self, values_list):
        batches = self.env['jakh.material.request.batch'].browse([values.get('batch_id') for values in values_list if values.get('batch_id')])
        if batches.filtered('request_ids'):
            raise AccessError(_('A submitted material request is changed through its individual requests.'))
        return super().create(values_list)

    def write(self, values):
        if self.batch_id.filtered('request_ids'):
            raise AccessError(_('A submitted material request is changed through its individual requests.'))
        return super().write(values)

    def unlink(self):
        if self.batch_id.filtered('request_ids'):
            raise AccessError(_('A submitted material request is changed through its individual requests.'))
        return super().unlink()

    @api.constrains('product_id')
    def _check_not_lent(self):
        for line in self:
            if line.product_id and lent_product(line.product_id):
                raise ValidationError(_('%s is lent to projects, not issued: transfer it to the project\'s returnable items on site.',
                                        line.product_id.display_name))

    batch_id = fields.Many2one('jakh.material.request.batch', required=True, ondelete='cascade', index=True)
    company_id = fields.Many2one(related='batch_id.company_id', store=True)
    sequence = fields.Integer(default=10)
    product_id = fields.Many2one('product.product', required=True, check_company=True, domain=[('is_storable', '=', True)])
    uom_id = fields.Many2one(related='product_id.uom_id')
    quantity = fields.Float(required=True, default=1, digits='Product Unit')
    note = fields.Char()


class WbsBudgetLine(models.Model):
    _inherit = 'jakh.wbs.budget.line'

    issued_quantity = fields.Float(compute='_compute_material_use', digits='Product Unit', help='Issued to this WBS line, net of returns.')
    remaining_quantity = fields.Float(compute='_compute_material_use', digits='Product Unit')
    usage_percent = fields.Float(string='% used', compute='_compute_material_use')
    over_budget = fields.Boolean(compute='_compute_material_use', help='More issued than budgeted, beyond the wastage allowance.')
    wastage_percent = fields.Float(string='Wastage allowance (%)', default=5.0,
                                   help='How far issues may exceed the budgeted quantity before the line is flagged.')

    def _jakh_mapping_fields(self):
        return super()._jakh_mapping_fields() | {'wastage_percent'}

    def _compute_material_use(self):
        Request = self.env['jakh.material.request'].sudo()
        for line in self:
            if line.cost_type != 'material' or not line.product_id:
                line.issued_quantity = line.remaining_quantity = line.usage_percent = 0.0
                line.over_budget = False
                continue
            requests = Request.search([('wbs_id', '=', line.wbs_id.id), ('product_id', '=', line.product_id.id)])
            issued = sum(requests.mapped('issued_quantity'))
            unit = line.uom_id or line.product_id.uom_id
            if unit != line.product_id.uom_id:
                issued = line.product_id.uom_id._compute_quantity(issued, unit, raise_if_failure=False)
            line.issued_quantity = issued
            line.remaining_quantity = line.quantity - issued
            line.usage_percent = issued / line.quantity * 100 if line.quantity else 0.0
            line.over_budget = bool(line.quantity) and issued > line.quantity * (1 + (line.wastage_percent or 0) / 100)
