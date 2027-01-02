"""Spare parts on repairs. Plan: docs/PLANT.md, slice 3.

A maintenance request lists the parts it needs. Stores (stock users: Storekeeper,
Inventory Manager, Procurement) issue them in one step from a warehouse to the
company's plant-repairs consumption location, valued by the normal perpetual stock
valuation, and take unused parts back the same way. Technicians list parts but never
move stock or buy: a shortage goes through the normal purchase requisition. A part's
cost is the value of its issues less its returns; equipment managers and finance see
it per request and per machine.
"""
from odoo import Command, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.addons.jakh_operations.models.procurement import refuse_read_only

COST_READERS = 'maintenance.group_equipment_manager,jakh_core.group_financial'
STORES = 'stock.group_stock_user'
# Only this module's issue and return actions may link stock moves to parts.
_PARTS_FLOW = object()


class StockLocation(models.Model):
    _inherit = 'stock.location'

    jakh_plant_repairs = fields.Boolean(string='Plant repairs consumption',
                                        help='Where repair parts go when stores issue them. One per company; finance sets its expense account.')

    @api.constrains('jakh_plant_repairs', 'usage', 'company_id')
    def _check_jakh_plant_repairs(self):
        for location in self.filtered('jakh_plant_repairs'):
            if location.usage != 'inventory' or not location.company_id:
                raise ValidationError(self.env._('The plant repairs location must be a consumption location of one company.'))
            if self.search_count([('jakh_plant_repairs', '=', True), ('company_id', '=', location.company_id.id), ('id', '!=', location.id)]):
                raise ValidationError(self.env._('A company has one plant repairs location.'))


class StockMove(models.Model):
    _inherit = 'stock.move'

    jakh_maintenance_part_id = fields.Many2one('jakh.maintenance.part', string='Repair part', readonly=True, copy=False,
                                               index='btree_not_null', ondelete='restrict')

    @api.model_create_multi
    def create(self, vals_list):
        if any(vals.get('jakh_maintenance_part_id') for vals in vals_list) and self.env.context.get('_jakh_parts_flow') is not _PARTS_FLOW:
            raise AccessError(self.env._('Repair parts move only through the issue and return actions on their maintenance request.'))
        return super().create(vals_list)

    def write(self, values):
        if 'jakh_maintenance_part_id' in values and self.env.context.get('_jakh_parts_flow') is not _PARTS_FLOW:
            raise AccessError(self.env._('A stock move keeps the repair part it was issued for.'))
        return super().write(values)


class MaintenancePart(models.Model):
    _name = 'jakh.maintenance.part'
    _description = 'Spare part on a maintenance request'
    _order = 'request_id, id'
    _check_company_auto = True

    request_id = fields.Many2one('maintenance.request', string='Maintenance request', required=True, index=True, ondelete='cascade')
    equipment_id = fields.Many2one(related='request_id.equipment_id', store=True)
    company_id = fields.Many2one(related='request_id.company_id', store=True)
    currency_id = fields.Many2one(related='company_id.currency_id')
    product_id = fields.Many2one('product.product', string='Part', required=True, check_company=True, domain=[('is_storable', '=', True)])
    uom_id = fields.Many2one(related='product_id.uom_id', string='Unit')
    quantity = fields.Float(string='Quantity needed', required=True, default=1)
    move_ids = fields.One2many('stock.move', 'jakh_maintenance_part_id', string='Stock moves', readonly=True)
    # Readable without stock rights: technicians and plant managers see whether stores moved it.
    is_moved = fields.Boolean(string='Moved by stores', compute='_compute_quantities', store=True)
    issued_quantity = fields.Float(string='Issued', compute='_compute_quantities', store=True)
    returned_quantity = fields.Float(string='Returned', compute='_compute_quantities', store=True)
    remaining_quantity = fields.Float(string='Still to issue', compute='_compute_quantities', store=True)
    return_quantity = fields.Float(string='Return now', help='Unused quantity for stores to take back.')
    return_lot_id = fields.Many2one('stock.lot', string='Lot / serial to return', check_company=True, groups=STORES,
        domain="[('product_id', '=', product_id)]", help='Choose the original issued lot when more than one lot was issued.')
    cost = fields.Monetary(string='Cost', compute='_compute_quantities', store=True, groups=COST_READERS,
                           help='Stock value of the parts issued, less the parts returned.')

    @api.depends('quantity', 'move_ids.state', 'move_ids.quantity', 'move_ids.value')
    def _compute_quantities(self):
        for part in self:
            done = part.move_ids.filtered(lambda move: move.state == 'done')
            issues = done.filtered(lambda move: move.location_dest_id.usage == 'inventory')
            returns = done - issues
            part.issued_quantity = sum(issues.mapped('quantity'))
            part.returned_quantity = sum(returns.mapped('quantity'))
            # Returned parts were not needed: they do not wait to be issued again.
            part.remaining_quantity = max(part.quantity - part.issued_quantity, 0)
            part.cost = sum(abs(value) for value in issues.mapped('value')) - sum(abs(value) for value in returns.mapped('value'))
            part.is_moved = bool(part.move_ids)

    @api.constrains('quantity', 'return_quantity', 'product_id')
    def _check_quantities(self):
        for part in self:
            if part.quantity <= 0 or part.return_quantity < 0:
                raise ValidationError(self.env._('Enter a quantity above zero, and a return quantity of zero or more.'))
            if not part.product_id.is_storable:
                raise ValidationError(self.env._('List stocked parts only; services and consumables are not issued from stores.'))

    def write(self, values):
        moved = self.filtered('is_moved')
        if moved and 'product_id' in values and any(part.product_id.id != values['product_id'] for part in moved):
            raise UserError(self.env._('A part already issued keeps its product. Add another line for a different part.'))
        result = super().write(values)
        if moved.filtered(lambda part: part.uom_id.compare(part.quantity, part.issued_quantity - part.returned_quantity) < 0):
            raise UserError(self.env._('The quantity needed cannot fall below what has been issued and not returned.'))
        return result

    def unlink(self):
        if self.filtered('is_moved'):
            raise UserError(self.env._('A part with stock moves stays on its request. Return the unused quantity instead.'))
        return super().unlink()


class MaintenanceRequest(models.Model):
    _inherit = 'maintenance.request'

    jakh_part_ids = fields.One2many('jakh.maintenance.part', 'request_id', string='Spare parts')
    # Not copied: closing a recurring request copies it for the next service, and the people
    # closing it (workshop, technicians) may not read this stores-only field.
    jakh_parts_location_id = fields.Many2one('stock.location', string='Issue parts from', check_company=True, copy=False,
                                             domain=[('usage', '=', 'internal')], groups=STORES,
                                             help="Empty: the company's main warehouse stock.")
    jakh_parts_to_issue = fields.Boolean(string='Parts waiting for stores', compute='_compute_jakh_parts_to_issue', store=True)
    jakh_currency_id = fields.Many2one(related='company_id.currency_id', string='Currency')
    jakh_parts_cost = fields.Monetary(string='Parts cost', compute='_compute_jakh_parts_cost', currency_field='jakh_currency_id',
                                      compute_sudo=True, groups=COST_READERS)

    def write(self, values):
        """Stores read requests, and on them record only what they take back and where parts come from. The form saves both
        through the request, which stores may not edit: until January 2027 typing "Return now" ended in an access error."""
        stores = {'jakh_part_ids', 'jakh_parts_location_id'}
        if (self.env.su or not values or set(values) - stores or not self.env.user.has_group(STORES)
                or len(self._filtered_access('write')) == len(self)):
            return super().write(values)
        self.check_access('read')
        refuse_read_only(self.env)
        returns = {'return_quantity', 'return_lot_id'}
        for command in values.get('jakh_part_ids') or []:
            if command[0] == Command.LINK:
                continue
            part = self.env['jakh.maintenance.part'].browse(command[1])
            if command[0] != Command.UPDATE or set(command[2]) - returns or part.request_id not in self:
                raise AccessError(self.env._('Stores record the quantity they take back. The workshop lists the parts it needs.'))
            part.write(command[2])  # with their own right to the part
        if 'jakh_parts_location_id' in values:
            super(MaintenanceRequest, self.sudo()).write({'jakh_parts_location_id': values['jakh_parts_location_id']})
        return True

    @api.depends('jakh_part_ids.remaining_quantity')
    def _compute_jakh_parts_to_issue(self):
        for request in self:
            request.jakh_parts_to_issue = any(part.remaining_quantity > 0 for part in request.jakh_part_ids)

    @api.depends('jakh_part_ids.cost')
    def _compute_jakh_parts_cost(self):
        for request in self:
            request.jakh_parts_cost = sum(request.jakh_part_ids.mapped('cost'))

    def unlink(self):
        if self.sudo().jakh_part_ids.filtered('is_moved'):
            raise UserError(self.env._('A request whose parts were issued stays as the record of that repair.'))
        return super().unlink()

    def _jakh_stores(self):
        self.ensure_one()
        if not self.env.user.has_group(STORES):
            raise AccessError(self.env._('Stores issue and take back repair parts.'))
        self.check_access('read')
        company = self.company_id or self.env.company
        repairs = self.env['stock.location'].search([('jakh_plant_repairs', '=', True), ('company_id', '=', company.id)], limit=1)
        account = repairs.sudo().valuation_account_id
        if (not repairs or not account or account.account_type not in ('expense', 'expense_direct_cost')
                or not company.sudo().account_stock_journal_id):
            raise UserError(self.env._('Finance must set up the plant repairs consumption location with an expense account, and the stock journal.'))
        return company, repairs

    def _jakh_parts_picking(self, company, source, destination, moves):
        warehouse = (source if source.usage == 'internal' else destination).warehouse_id
        operation = warehouse.int_type_id
        if not operation or not operation.active or operation.company_id != company:
            raise UserError(self.env._("Activate the warehouse's internal transfer operation to move repair parts."))
        Picking = self.env['stock.picking'].with_context(_jakh_parts_flow=_PARTS_FLOW)
        picking = Picking.create({
            'picking_type_id': operation.id, 'company_id': company.id, 'location_id': source.id,
            'location_dest_id': destination.id, 'origin': self.name,
            'move_ids': [Command.create({**move, 'company_id': company.id, 'origin': self.name,
                                         'location_id': source.id, 'location_dest_id': destination.id}) for move in moves]})
        picking.action_confirm()
        picking.action_assign()
        if picking.state != 'assigned':
            raise UserError(self.env._('The parts could not be reserved. Refresh availability and try again.'))
        for move in picking.move_ids:
            move.write({'quantity': move.product_uom_qty, 'picked': True})
        picking.with_context(skip_backorder=True).button_validate()
        if picking.state != 'done':
            raise UserError(self.env._('The parts move could not be completed.'))
        return picking

    def action_jakh_issue_parts(self):
        self.ensure_one()
        company, repairs = self._jakh_stores()
        if self.state in ('done', 'cancelled'):
            raise UserError(self.env._('Issue parts to an open maintenance request.'))
        parts = self.jakh_part_ids.filtered(lambda part: part.remaining_quantity > 0)
        if not parts:
            raise UserError(self.env._('No parts are waiting to be issued.'))
        source = self.sudo().jakh_parts_location_id or self.env['stock.warehouse'].search(
            [('company_id', '=', company.id)], limit=1).lot_stock_id
        Quants = self.env['stock.quant']
        for part in parts:
            product = part.product_id.with_company(company)
            if product.valuation != 'real_time' or not product._get_product_accounts().get('stock_valuation'):
                raise UserError(self.env._('%(part)s needs perpetual stock valuation with an inventory account.', part=product.display_name))
            available = Quants._get_available_quantity(product, source)
            if part.uom_id.compare(part.remaining_quantity, available) > 0:
                raise UserError(self.env._(
                    'Not enough %(part)s in %(location)s: %(available)s available, %(needed)s needed. Raise a purchase requisition for the shortage.',
                    part=product.display_name, location=source.display_name, available=available, needed=part.remaining_quantity))
        picking = self._jakh_parts_picking(company, source, repairs, [
            {'product_id': part.product_id.id, 'product_uom_qty': part.remaining_quantity, 'uom_id': part.uom_id.id,
             'jakh_maintenance_part_id': part.id} for part in parts])
        # Stores read requests but do not edit them; the note is theirs all the same.
        self.sudo().message_post(body=self.env._('Parts issued by stores: %(picking)s.', picking=picking.name),
                                 author_id=self.env.user.partner_id.id)
        return True

    def action_jakh_return_parts(self):
        self.ensure_one()
        company, repairs = self._jakh_stores()
        parts = self.jakh_part_ids.filtered(lambda part: part.return_quantity > 0)
        if not parts:
            raise UserError(self.env._('Enter the unused quantity to return on the parts first.'))
        moves, destination = [], self.env['stock.location']
        for part in parts:
            if part.uom_id.compare(part.return_quantity, part.issued_quantity - part.returned_quantity) > 0:
                raise UserError(self.env._('Return no more %(part)s than was issued and not yet returned.', part=part.product_id.display_name))
            issue = part.move_ids.filtered(lambda move: move.state == 'done' and move.location_dest_id.usage == 'inventory')[-1:]
            if destination and issue.location_id != destination:
                raise UserError(self.env._('Return parts issued from different stores separately.'))
            destination = issue.location_id
            move_values = {'product_id': part.product_id.id, 'product_uom_qty': part.return_quantity, 'uom_id': part.uom_id.id,
                           'origin_returned_move_id': issue.id, 'to_refund': False, 'jakh_maintenance_part_id': part.id}
            if part.product_id.tracking in ('lot', 'serial'):
                issued_lots = issue.move_line_ids.lot_id
                lot = part.return_lot_id or (issued_lots if len(issued_lots) == 1 else issued_lots.browse())
                if len(lot) != 1 or lot not in issued_lots:
                    raise UserError(self.env._('Choose an original issued lot or serial number for the repair-part return.'))
                issued = sum(issue.move_line_ids.filtered(lambda line: line.lot_id == lot).mapped('quantity_product_uom'))
                returned = sum(part.move_ids.filtered(lambda move: move.state == 'done' and move.origin_returned_move_id == issue)
                               .move_line_ids.filtered(lambda line: line.lot_id == lot).mapped('quantity_product_uom'))
                if part.uom_id.compare(part.return_quantity, issued - returned) > 0:
                    raise UserError(self.env._('Return no more than the unused quantity from the selected issued lot or serial.'))
                move_values['move_line_ids'] = [Command.create({'product_id': part.product_id.id, 'uom_id': part.uom_id.id,
                    'quantity': part.return_quantity, 'lot_id': lot.id, 'location_id': issue.location_dest_id.id,
                    'location_dest_id': destination.id})]
            moves.append(move_values)
        picking = self._jakh_parts_picking(company, issue.location_dest_id, destination, moves)
        parts.write({'return_quantity': 0, 'return_lot_id': False})
        self.sudo().message_post(body=self.env._('Unused parts returned to stores: %(picking)s.', picking=picking.name),
                                 author_id=self.env.user.partner_id.id)
        return True


class MaintenanceEquipment(models.Model):
    _inherit = 'maintenance.equipment'

    jakh_parts_cost = fields.Monetary(string='Repair parts cost', compute='_compute_jakh_parts_cost', compute_sudo=True,
                                      currency_field='jakh_currency_id', groups=COST_READERS)
    jakh_currency_id = fields.Many2one('res.currency', string='Currency', compute='_compute_jakh_parts_cost', compute_sudo=True)

    def _compute_jakh_parts_cost(self):
        Parts = self.env['jakh.maintenance.part']
        for equipment in self:
            parts = Parts.search([('equipment_id', '=', equipment.id)]) if equipment.id else Parts
            equipment.jakh_parts_cost = sum(parts.mapped('cost'))
            equipment.jakh_currency_id = (equipment.company_id or self.env.company).currency_id

    def action_jakh_parts(self):
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id('jakh_resources.action_equipment_parts')
        return action | {'domain': [('equipment_id', '=', self.id)]}
