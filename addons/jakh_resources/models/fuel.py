"""Fuel issued to plant whose rate includes it (1 November 2026, plan E7; critique 42).

When a machine's internal rate includes fuel (its rate card says so), the project pays for the fuel through the
rate and the plant cost centre buys it. A site material request, which needs a project, a WBS line and a BOQ item,
is the wrong route for that fuel. Stores issue it to the machine instead: from a store to the company's
plant-repairs consumption location (plan slice 3), as one valued stock move with no project or WBS line, so the
stock journal debits the location's expense account, where repair parts go too. No project-control fact is
recorded. The issue names the project the machine was booked to then, for information only.

Fuel a project pays for (a booking whose rate card leaves fuel out) goes through the site material request as
before, so an issue is refused while such a booking holds the machine. Hired-in and borrowed machines are fuelled
under their hire terms (by the supplier, or by the project on a material request), never by the plant cost
centre, so they are refused too. Stores (stock users) record and issue fuel; everyone reads the quantities, and
people with financial data the cost. "Plant recovery vs ownership cost" (Q06) counts it with depreciation and
repair parts.
"""
from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

from odoo.addons.jakh_operations.models.procurement import FINANCIAL, lock_records

from .diary_plant import refuse_read_only
from .operators import COMPANY_UNITS
from .plant import BOOKING_READERS, HOLDING_STATES
from .transfers import reserve_items

STORES = 'stock.group_stock_user'


class PlantFuelIssue(models.Model):
    _name = 'jakh.plant.fuel.issue'
    _description = 'Fuel issued to plant'
    _inherit = ['mail.thread']
    _order = 'issued_at desc, id desc'
    _check_company_auto = True

    name = fields.Char(string='Number', required=True, readonly=True, copy=False, default=lambda self: self.env._('New'))
    company_id = fields.Many2one('res.company', string='Company', required=True, default=lambda self: self.env.company, index=True)
    currency_id = fields.Many2one(related='company_id.currency_id')
    equipment_id = fields.Many2one('maintenance.equipment', string='Machine', required=True, check_company=True, index=True,
                                   domain="[('jakh_registered', '=', True)]", tracking=True,
                                   help='A company-owned or leased machine of the plant register whose rate includes fuel.')
    product_id = fields.Many2one('product.product', string='Fuel', required=True, check_company=True, tracking=True,
                                 domain=[('is_storable', '=', True)])
    uom_id = fields.Many2one(related='product_id.uom_id', string='Unit')
    quantity = fields.Float(string='Quantity', required=True, default=1, digits='Product Unit', tracking=True)
    location_id = fields.Many2one('stock.location', string='Issue from', check_company=True, domain=[('usage', '=', 'internal')],
                                  groups=STORES, help="Empty: the company's main warehouse stock.")
    note = fields.Text(string='Note')
    state = fields.Selection([('draft', 'Draft'), ('issued', 'Issued')], string='Status', default='draft', required=True, readonly=True,
                             tracking=True, copy=False)
    issued_at = fields.Datetime(string='Issued on', readonly=True, copy=False)
    issued_by = fields.Many2one('res.users', string='Issued by', readonly=True, copy=False)
    project_id = fields.Many2one('project.project', string='Booked to', readonly=True, copy=False,
                                 help='The project the machine was booked to when the fuel was issued. Information only: the plant '
                                      'cost centre pays for the fuel, and the project through the rate.')
    assignment_id = fields.Many2one('jakh.resource.assignment', string='Booking', readonly=True, copy=False, groups=BOOKING_READERS)
    move_id = fields.Many2one('stock.move', string='Stock move', readonly=True, copy=False, groups=STORES)
    cost = fields.Monetary(string='Cost', readonly=True, copy=False, groups=FINANCIAL, help='Stock value of the fuel issued.')

    _server_fields = {'name', 'state', 'issued_at', 'issued_by', 'project_id', 'assignment_id', 'move_id', 'cost'}

    @api.model_create_multi
    def create(self, values_list):
        if not self.env.su:
            refuse_read_only(self.env)
            if any(set(values) & self._server_fields for values in values_list):
                raise AccessError(self.env._('Fuel issues are numbered and issued by their action.'))
        for values in values_list:
            values['name'] = self.env['ir.sequence'].next_by_code('jakh.plant.fuel.issue') or self.env._('New')
        return super().create(values_list)

    def write(self, values):
        if not self.env.su:
            refuse_read_only(self.env)
            if set(values) & self._server_fields:
                raise AccessError(self.env._('Fuel issues are numbered and issued by their action.'))
            if self.filtered(lambda issue: issue.state != 'draft') and set(values) - {'note', 'message_main_attachment_id'}:
                raise UserError(self.env._('Issued fuel keeps its machine, fuel and quantity.'))
        return super().write(values)

    def unlink(self):
        if self.filtered(lambda issue: issue.state != 'draft'):
            raise UserError(self.env._('Issued fuel stays as the record of the issue.'))
        return super().unlink()

    @api.constrains('quantity')
    def _check_quantity(self):
        if self.filtered(lambda issue: issue.quantity <= 0):
            raise ValidationError(self.env._('Issue a quantity above zero.'))

    def _jakh_holding_booking(self, moment):
        """The allocated booking that holds the machine at ``moment``: its largest share."""
        self.ensure_one()
        resource = self.sudo().equipment_id.jakh_resource_ids.filtered('active')[:1]
        return self.env['jakh.resource.assignment'].sudo().search([
            ('resource_id', '=', resource.id), ('state', 'in', HOLDING_STATES), ('start_at', '<=', moment), ('end_at', '>', moment)],
            order='capacity_percent desc, start_at, id', limit=1) if resource else self.env['jakh.resource.assignment']

    def _jakh_check_route(self, booking):
        """Refuse fuel the plant cost centre does not pay for: a hired-in or borrowed unit's, or a booking's whose rate
        card leaves fuel out (the project pays it, through a site material request)."""
        self.ensure_one()
        _ = self.env._
        resource = self.sudo().equipment_id.jakh_resource_ids.filtered('active')[:1]
        machine = self.equipment_id.display_name
        if not resource:
            raise UserError(_('%s is not in the plant register: fuel is issued to registered plant only.', machine))
        if resource.ownership not in COMPANY_UNITS:
            raise UserError(_('%s is not company plant: it is fuelled under its hire terms, by the supplier or by the project on a site '
                              'material request.', machine))
        rate = booking.sudo().rate_id
        if rate and not rate.includes_fuel:
            raise UserError(_('%(machine)s is booked to %(project)s at a rate without fuel: the project pays for its fuel, so issue it on a '
                              'site material request.', machine=machine, project=booking.sudo().project_id.display_name))

    def action_jakh_issue(self):
        """Stores issue the fuel to the plant-repairs consumption location, as a valued stock move."""
        if not self.env.user.has_group(STORES):
            raise AccessError(self.env._('Stores issue fuel to plant.'))
        refuse_read_only(self.env)
        _ = self.env._
        now = fields.Datetime.now()
        for issue in self:
            lock_records(issue)
            if issue.state != 'draft':
                raise UserError(_('%s is issued already.', issue.name))
            company = issue.company_id.sudo()
            booking = issue._jakh_holding_booking(now)
            issue._jakh_check_route(booking)
            repairs = self.env['stock.location'].sudo().search([('jakh_plant_repairs', '=', True), ('company_id', '=', company.id)], limit=1)
            account = repairs.valuation_account_id
            if not repairs or not account or account.account_type not in ('expense', 'expense_direct_cost') or not company.account_stock_journal_id:
                raise UserError(_('Finance must set up the plant repairs consumption location with an expense account, and the stock journal.'))
            product = issue.product_id.with_company(company)
            if product.valuation != 'real_time' or not product._get_product_accounts().get('stock_valuation'):
                raise UserError(_('%s needs perpetual stock valuation with an inventory account.', product.display_name))
            source = issue.sudo().location_id or self.env['stock.warehouse'].sudo().search([('company_id', '=', company.id)], limit=1).lot_stock_id
            move = self.env['stock.move'].sudo().with_company(company).create({
                'product_id': product.id, 'product_uom_qty': issue.quantity, 'uom_id': product.uom_id.id, 'location_id': source.id,
                'location_dest_id': repairs.id, 'company_id': company.id, 'origin': issue.name, 'reference': issue.name,
                'jakh_fuel_issue_id': issue.id})
            move._action_confirm()
            reserve_items(move, issue.quantity, source, False)
            move.picked = True
            move._action_done()
            if move.state != 'done':
                raise UserError(_('The fuel could not be issued.'))
            super(PlantFuelIssue, issue.sudo()).write({
                'state': 'issued', 'issued_at': now, 'issued_by': self.env.user.id, 'project_id': booking.project_id.id,
                'assignment_id': booking.id, 'move_id': move.id, 'cost': abs(move.value)})
            self.env['jakh.audit.event']._append(company, 'plant_fuel.issued', issue, {
                'machine': issue.equipment_id.id, 'quantity': issue.quantity, 'booking': booking.id, 'move': move.id})
            issue.message_post(body=_('Issued by %(user)s from %(place)s.', user=self.env.user.name, place=source.display_name))
        return True


class StockMove(models.Model):
    _inherit = 'stock.move'

    jakh_fuel_issue_id = fields.Many2one('jakh.plant.fuel.issue', string='Fuel issue', readonly=True, index='btree_not_null', copy=False)

    @api.model_create_multi
    def create(self, values_list):
        if not self.env.su and any(values.get('jakh_fuel_issue_id') for values in values_list):
            raise AccessError(self.env._('Fuel issues move their fuel themselves.'))
        return super().create(values_list)


class MaintenanceEquipment(models.Model):
    _inherit = 'maintenance.equipment'

    jakh_fuel_issue_ids = fields.One2many('jakh.plant.fuel.issue', 'equipment_id', string='Fuel issued')
