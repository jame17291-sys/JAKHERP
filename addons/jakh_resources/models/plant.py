"""One machine record: the maintenance register's equipment behind each plant booking.

jakh_operations books plant from its register (jakh.site.resource) without knowing
about Maintenance. Here a plant register entry may name its equipment, one entry per
machine; a booking cannot be allocated while that machine has an open breakdown or is
archived or scrapped; and a breakdown reported on a booked machine is flagged on its
current and future bookings. Plan: docs/PLANT.md, slice 1.
"""
from odoo import api, fields, models
from odoo.exceptions import UserError, ValidationError

OPEN_BREAKDOWN = [('maintenance_type', '=', 'corrective'), ('state', 'not in', ['done', 'cancelled'])]
# Bookings that hold their machine until their end: the allocation capacity check counts the same states.
HOLDING_STATES = ('approved', 'completed')
# The roles that may read plant register entries and bookings (jakh_operations' access rows).
BOOKING_READERS = ('jakh_core.group_manager,jakh_core.group_project_manager,jakh_core.group_finance,'
                   'jakh_core.group_plant,jakh_core.group_planner,jakh_core.group_auditor')
# Who works a machine: requests, bookings, transfers and hire-ins say it (plans E4 and E7).
OPERATOR_MODES = [('none', 'No operator'), ('own', 'Our operator'), ('supplier', 'The supplier\'s operator')]


class SiteResource(models.Model):
    _inherit = 'jakh.site.resource'

    equipment_id = fields.Many2one('maintenance.equipment', string='Equipment', check_company=True, ondelete='restrict',
                                   tracking=True, help='The machine in the maintenance register. One plant register entry per machine.')

    _equipment_once = models.Constraint('UNIQUE(equipment_id)', 'A machine has one plant register entry.')

    @api.constrains('equipment_id', 'kind')
    def _check_equipment_is_plant(self):
        if self.filtered(lambda row: row.equipment_id and row.kind != 'plant'):
            raise ValidationError(self.env._('Only a plant register entry can name a machine from the maintenance register.'))

    @api.onchange('equipment_id')
    def _onchange_equipment_id(self):
        if self.equipment_id:
            self.kind = 'plant'
            self.name = self.name or self.equipment_id.name
            self.source_reference = self.source_reference or self.equipment_id.serial_no

    def write(self, values):
        if 'equipment_id' in values:
            # Joining an unlinked entry to its machine is how existing data is linked; once a
            # booked entry names a machine, its bookings' history keeps that machine.
            linked = self.filtered(lambda row: row.equipment_id and row.equipment_id.id != values['equipment_id'])
            if linked and self.env['jakh.resource.assignment'].sudo().search_count([('resource_id', 'in', linked.ids)]):
                raise UserError(self.env._('A booked plant register entry keeps its machine. Create a new entry for another machine.'))
        return super().write(values)

    def _jakh_booking_obstacle(self):
        """Why this resource cannot be allocated now, or False. Read as superuser: the person
        allocating may have no Maintenance rights, and only the reason is disclosed."""
        self.ensure_one()
        equipment = self.sudo().equipment_id.with_context(active_test=False)
        if not equipment:
            return False
        if not equipment.active or equipment.scrap_date:
            return self.env._('%(machine)s is archived or scrapped in the maintenance register.', machine=equipment.display_name)
        if self.env['maintenance.request'].sudo().search_count([('equipment_id', '=', equipment.id)] + OPEN_BREAKDOWN):
            return self.env._('%(machine)s has an open breakdown request. Close it in Maintenance before allocating the machine.',
                              machine=equipment.display_name)
        return False


class ResourceAssignment(models.Model):
    _inherit = 'jakh.resource.assignment'

    def _jakh_allocate(self, check_budget=True):
        # Allocating by hand and a transfer's arrival (plan E5) both refuse a machine broken down or scrapped.
        for row in self.filtered(lambda booking: booking.state == 'draft'):
            obstacle = row.resource_id._jakh_booking_obstacle()
            if obstacle:
                raise UserError(obstacle)
        return super()._jakh_allocate(check_budget=check_budget)


class MaintenanceEquipment(models.Model):
    _inherit = 'maintenance.equipment'

    jakh_resource_ids = fields.One2many('jakh.site.resource', 'equipment_id', string='Plant register entries', groups=BOOKING_READERS)
    jakh_resource_id = fields.Many2one('jakh.site.resource', string='Plant register entry', compute='_compute_jakh_resource',
                                       groups=BOOKING_READERS)
    jakh_booking_count = fields.Integer(string='Project bookings', compute='_compute_jakh_resource', groups=BOOKING_READERS)

    @api.depends('name', 'serial_no')
    def _compute_display_name(self):
        # A fleet code used as both name and serial number shows once, not "GN-024/GN-024" (finding 27).
        super()._compute_display_name()
        for equipment in self:
            if equipment.serial_no and equipment.serial_no == equipment.name:
                equipment.display_name = equipment.name

    @api.depends('jakh_resource_ids')
    def _compute_jakh_resource(self):
        Bookings = self.env['jakh.resource.assignment']
        readable = Bookings.has_access('read')
        for equipment in self:
            equipment.jakh_resource_id = equipment.jakh_resource_ids[:1]
            equipment.jakh_booking_count = readable and equipment.id and Bookings.search_count(
                [('resource_id.equipment_id', '=', equipment.id), ('state', 'in', ['approved', 'completed'])]) or 0

    def action_jakh_bookings(self):
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id('jakh_operations.action_resource_assignments')
        return action | {'domain': [('resource_id.equipment_id', '=', self.id)], 'context': {}}


class MaintenanceRequest(models.Model):
    _inherit = 'maintenance.request'

    @api.model_create_multi
    def create(self, vals_list):
        requests = super().create(vals_list)
        requests.filtered(lambda request: request.maintenance_type == 'corrective')._jakh_flag_bookings()
        return requests

    def _jakh_flag_bookings(self):
        """A to-do on each current or future allocated booking of a machine that broke down, for the
        person who allocated it. As superuser: whoever reports a breakdown need not see bookings."""
        now = fields.Datetime.now()
        for request in self.filtered('equipment_id'):
            bookings = self.env['jakh.resource.assignment'].sudo().search([
                ('resource_id.equipment_id', '=', request.equipment_id.id), ('state', '=', 'approved'), ('end_at', '>=', now)])
            for booking in bookings:
                booking.activity_schedule(
                    'mail.mail_activity_data_todo', user_id=(booking.approved_by or booking.project_id.user_id or self.env.user).id,
                    summary=self.env._('Plant broken down'),
                    note=self.env._('%(machine)s has a breakdown request: %(request)s. Check this allocation.',
                                    machine=request.equipment_id.display_name, request=request.name))
