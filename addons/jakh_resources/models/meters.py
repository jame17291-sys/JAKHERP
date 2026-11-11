"""Hour meters and servicing by usage. Plan: docs/PLANT.md, slice 2.

A machine's readings are a running record: they are never edited or deleted, a
reading below an earlier one is a correction with its reason, and only equipment
managers may correct. Each machine may have a service interval in hours (its
category gives the default). When the meter reaches the next service, less the
notice hours, JAKH opens one preventive request; closing it records the service
at the hours then on the meter. A completed project booking adds its actual hours
to the meter unless the meter was read during or after the booking. From plan E3
(31 October 2026), an approved site diary adds the worked hours of each machine it
names (diary_plant.py), so a long booking keeps the meter and servicing moving; a
completed booking then adds only the hours its approved diaries did not.
"""
import math

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

MANAGER = 'maintenance.group_equipment_manager'
OPEN = [('state', 'not in', ['done', 'cancelled'])]


class MeterReading(models.Model):
    _name = 'jakh.equipment.meter.reading'
    _description = 'Equipment hour-meter reading'
    _order = 'date desc, id desc'
    _check_company_auto = True

    equipment_id = fields.Many2one('maintenance.equipment', string='Equipment', required=True, check_company=True,
                                   ondelete='restrict', index=True)
    company_id = fields.Many2one(related='equipment_id.company_id', store=True)
    date = fields.Date(string='Reading date', required=True, default=fields.Date.context_today)
    hours = fields.Float(string='Hours on the meter', required=True, digits=(16, 1))
    source = fields.Selection([('manual', 'Read on the machine'), ('booking', 'Project booking'), ('diary', 'Approved site diary'),
                               ('correction', 'Correction')],
                              string='Source', required=True, default='manual')
    booking_id = fields.Many2one('jakh.resource.assignment', string='Project booking', readonly=True, index='btree_not_null')
    diary_line_id = fields.Many2one('jakh.site.diary.equipment', string='Site diary line', readonly=True, index='btree_not_null',
                                    ondelete='restrict')
    note = fields.Char(string='Reason')

    _booking_once = models.Constraint('UNIQUE(booking_id)', 'A project booking adds its hours to the meter once.')
    _diary_line_once = models.Constraint('UNIQUE(diary_line_id)', 'A site diary line adds its hours to the meter once.')

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su and any(vals.get('booking_id') or vals.get('diary_line_id') or vals.get('source') in ('booking', 'diary')
                                   for vals in vals_list):
            raise AccessError(self.env._('Readings from project bookings and site diaries are recorded by JAKH.'))
        if any(vals.get('source') == 'correction' for vals in vals_list) and not (self.env.su or self.env.user.has_group(MANAGER)):
            raise AccessError(self.env._('Only an equipment manager can correct a meter reading.'))
        readings = super().create(vals_list)
        readings._check_sequence()
        readings.equipment_id.sudo()._jakh_open_due_services()
        return readings

    def write(self, values):
        if not self.env.su:
            raise UserError(self.env._('Meter readings are not changed. Record a correction with its reason instead.'))
        return super().write(values)

    def unlink(self):
        if not self.env.su:
            raise UserError(self.env._('Meter readings are not deleted. Record a correction with its reason instead.'))
        return super().unlink()

    def _check_sequence(self):
        today = fields.Date.context_today(self)
        for reading in self:
            if not math.isfinite(reading.hours) or reading.hours < 0:
                raise ValidationError(self.env._('Enter the hours shown on the meter, zero or more.'))
            if reading.date > today:
                raise ValidationError(self.env._('A meter reading cannot be dated in the future.'))
            if reading.source == 'correction':
                if not (reading.note or '').strip():
                    raise ValidationError(self.env._('Give the reason for a meter correction.'))
                continue
            others = self.sudo().search([('equipment_id', '=', reading.equipment_id.id), ('id', '!=', reading.id)])
            before = others.filtered(lambda other: (other.date, other.id) < (reading.date, reading.id))[:1]
            after = others.filtered(lambda other: (other.date, other.id) > (reading.date, reading.id))
            if before and reading.hours < before.hours:
                raise ValidationError(self.env._(
                    'The meter cannot go back from %(previous)s hours on %(date)s. Ask an equipment manager to record a correction with its reason.',
                    previous=before.hours, date=before.date))
            if after and reading.hours > min(after.mapped('hours')):
                raise ValidationError(self.env._('A later reading shows fewer hours. Enter the readings in date order, or record a correction.'))


class EquipmentCategory(models.Model):
    _inherit = 'maintenance.equipment.category'

    jakh_service_interval_hours = fields.Float(string='Service every (hours)', digits=(16, 1),
                                               help='Default for the machines in this category; 0 means no servicing by hours.')


class MaintenanceEquipment(models.Model):
    _inherit = 'maintenance.equipment'

    jakh_reading_ids = fields.One2many('jakh.equipment.meter.reading', 'equipment_id', string='Meter readings', readonly=True)
    jakh_meter_hours = fields.Float(string='Hours on the meter', digits=(16, 1), compute='_compute_jakh_meter', store=True)
    jakh_meter_date = fields.Date(string='Last read on', compute='_compute_jakh_meter', store=True)
    jakh_service_interval_hours = fields.Float(
        string='Service every (hours)', digits=(16, 1), compute='_compute_jakh_service_interval', store=True, readonly=False,
        tracking=True, help='Taken from the category; 0 means no servicing by hours.')
    jakh_service_notice_hours = fields.Float(string='Open the service request early by (hours)', digits=(16, 1), tracking=True)
    jakh_last_service_hours = fields.Float(string='Last service at (hours)', digits=(16, 1), tracking=True,
                                           help='Set when an hours-based service request is closed; enter it once when starting.')
    jakh_next_service_hours = fields.Float(string='Next service at (hours)', digits=(16, 1), compute='_compute_jakh_service', store=True)
    jakh_hours_to_service = fields.Float(string='Hours to the next service', digits=(16, 1), compute='_compute_jakh_service', store=True)
    jakh_service_due = fields.Boolean(string='Service due by hours', compute='_compute_jakh_service', store=True)

    @api.depends('jakh_reading_ids.hours', 'jakh_reading_ids.date')
    def _compute_jakh_meter(self):
        for equipment in self:
            latest = equipment.jakh_reading_ids.sorted(lambda reading: (reading.date, reading.id), reverse=True)[:1]
            equipment.jakh_meter_hours = latest.hours
            equipment.jakh_meter_date = latest.date

    @api.depends('category_id')
    def _compute_jakh_service_interval(self):
        for equipment in self:
            equipment.jakh_service_interval_hours = equipment.category_id.jakh_service_interval_hours

    @api.depends('jakh_meter_hours', 'jakh_service_interval_hours', 'jakh_last_service_hours', 'jakh_service_notice_hours')
    def _compute_jakh_service(self):
        for equipment in self:
            interval = equipment.jakh_service_interval_hours
            next_service = interval > 0 and equipment.jakh_last_service_hours + interval or 0
            equipment.jakh_next_service_hours = next_service
            equipment.jakh_hours_to_service = next_service and next_service - equipment.jakh_meter_hours
            equipment.jakh_service_due = bool(next_service) and (
                equipment.jakh_meter_hours >= next_service - max(equipment.jakh_service_notice_hours, 0))

    @api.constrains('jakh_service_interval_hours', 'jakh_service_notice_hours', 'jakh_last_service_hours')
    def _check_jakh_service(self):
        for equipment in self:
            values = (equipment.jakh_service_interval_hours, equipment.jakh_service_notice_hours, equipment.jakh_last_service_hours)
            if not all(math.isfinite(value) and value >= 0 for value in values):
                raise ValidationError(self.env._('Service hours must be zero or more.'))

    def write(self, values):
        result = super().write(values)
        if {'jakh_service_interval_hours', 'jakh_service_notice_hours', 'jakh_last_service_hours', 'category_id'} & values.keys():
            self.sudo()._jakh_open_due_services()
        return result

    def _jakh_open_due_services(self):
        """One preventive request per machine whose service by hours is due; never a second while one is open."""
        Requests = self.env['maintenance.request']
        for equipment in self.filtered(lambda row: row.active and not row.scrap_date and row.jakh_service_due):
            if Requests.search_count([('equipment_id', '=', equipment.id), ('jakh_due_hours', '>', 0)] + OPEN):
                continue
            Requests.create({
                'name': self.env._('%(hours)s-hour service', hours=int(equipment.jakh_service_interval_hours)),
                'equipment_id': equipment.id, 'maintenance_type': 'preventive', 'schedule_date': fields.Datetime.now(),
                'jakh_due_hours': equipment.jakh_next_service_hours,
                'description': self.env._(
                    'Opened by JAKH: the meter reads %(meter)s hours; service every %(interval)s hours, last at %(last)s hours.',
                    meter=equipment.jakh_meter_hours, interval=equipment.jakh_service_interval_hours,
                    last=equipment.jakh_last_service_hours),
            })

    @api.model
    def _cron_jakh_open_due_services(self):
        self.search([('jakh_service_due', '=', True)])._jakh_open_due_services()

    def action_jakh_record_reading(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': self.env._('Record a meter reading'),
                'res_model': 'jakh.equipment.meter.reading', 'view_mode': 'form', 'views': [(False, 'form')], 'target': 'new',
                'context': {'default_equipment_id': self.id, 'default_hours': self.jakh_meter_hours}}


class MaintenanceRequest(models.Model):
    _inherit = 'maintenance.request'

    jakh_due_hours = fields.Float(string='Due at (hours)', digits=(16, 1), readonly=True, copy=False,
                                  help='Opened by JAKH when the hour meter reached this service.')

    def write(self, values):
        closing = self.filtered(lambda request: request.jakh_due_hours and request.state != 'done') if values.get('state') == 'done' else self.browse()
        result = super().write(values)
        for request in closing.filtered(lambda request: request.state == 'done' and request.equipment_id):
            # The service happened at the hours now on the meter; the next one counts from there.
            equipment = request.equipment_id.sudo()
            equipment.write({'jakh_last_service_hours': equipment.jakh_meter_hours})
            equipment.message_post(body=self.env._('Hours-based service %(request)s closed at %(hours)s hours on the meter.',
                                                   request=request.name, hours=equipment.jakh_meter_hours))
        return result


class ResourceAssignment(models.Model):
    _inherit = 'jakh.resource.assignment'

    def action_prepare_actual(self):
        result = super().action_prepare_actual()
        self._jakh_record_meter()
        return result

    def _jakh_record_meter(self):
        """Add a completed booking's actual hours to its machine's meter, once, less the hours approved
        site diaries of the booking added already (plan E3). Skipped when the meter was read on the
        machine during or after the booking: that reading already counts those hours."""
        Readings = self.env['jakh.equipment.meter.reading'].sudo()
        for booking in self.filtered(lambda row: row.state == 'completed' and row.actual_hours > 0):
            equipment = booking.resource_id.sudo().equipment_id
            if not equipment or Readings.search_count([('booking_id', '=', booking.id)]):
                continue
            if Readings.search_count([('equipment_id', '=', equipment.id), ('source', 'in', ('manual', 'correction')),
                                      ('date', '>=', fields.Date.to_date(booking.start_at))]):
                continue
            from_diaries = Readings.search([('diary_line_id.assignment_id', '=', booking.id)]).diary_line_id
            hours = booking.actual_hours - sum(from_diaries.mapped('hours'))
            if hours <= 0:
                continue
            Readings.create({'equipment_id': equipment.id, 'hours': equipment.jakh_meter_hours + hours,
                             'source': 'booking', 'booking_id': booking.id, 'note': booking.completion_reference})
