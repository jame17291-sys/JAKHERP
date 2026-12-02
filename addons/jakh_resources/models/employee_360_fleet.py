"""Employee 360 (R45): the person's vehicles' history, fines and tolls, accidents and recharges.

Read with the viewer's own access like every other part of the overview (employee_360.py): fleet users see the
driver history; fleet and HR users see fines, accidents and recharges; HR managers see recharges waiting for
their approval.
"""
from odoo import api, fields, models

from .fleet_history import DUE


class Employee(models.Model):
    _inherit = 'hr.employee'

    jakh_fine_count = fields.Integer(string='Fines and tolls', compute='_compute_jakh_360_counts')
    jakh_accident_count = fields.Integer(string='Accidents', compute='_compute_jakh_360_counts')
    jakh_recharge_count = fields.Integer(string='Deductions from salary', compute='_compute_jakh_360_counts')

    def _jakh_360_count_specs(self):
        specs = super()._jakh_360_count_specs()
        specs.update({
            'jakh_fine_count': ('jakh.fleet.fine', 'driver_employee_id', [('state', '!=', 'cancel')]),
            'jakh_accident_count': ('jakh.fleet.accident', 'driver_employee_id', [('state', '!=', 'cancel')]),
            'jakh_recharge_count': ('jakh.employee.recharge', 'employee_id', [('state', '!=', 'cancel')]),
        })
        return specs

    def action_open_employee_cars(self):
        # The engine names this window in hr_fleet's Python, whose Arabic file leaves it empty (and a Python
        # translation is read only from the calling module's files): name it here, translated with JAKH's Arabic.
        action = super().action_open_employee_cars()
        action['name'] = self.env._('Cars History')
        return action

    def action_jakh_open_fines(self):
        return self._jakh_360_open('jakh.fleet.fine', 'driver_employee_id', self.env._('Fines and tolls · %(name)s', name=self.name))

    def action_jakh_open_accidents(self):
        return self._jakh_360_open('jakh.fleet.accident', 'driver_employee_id', self.env._('Accidents · %(name)s', name=self.name))

    def action_jakh_open_recharges(self):
        return self._jakh_360_open('jakh.employee.recharge', 'employee_id',
                                   self.env._('Deductions from salary · %(name)s', name=self.name))


class Employee360(models.AbstractModel):
    _inherit = 'jakh.employee.360'

    @api.model
    def _jakh_waiting_specs(self):
        return super()._jakh_waiting_specs() + [('jakh.employee.recharge', [('state', '=', 'submitted')])]

    def _jakh_waiting_names(self, employee):
        names = super()._jakh_waiting_names(employee)
        names['jakh.employee.recharge'] = (self.env._('Deductions waiting for approval · %(name)s', name=employee.name), None)
        return names

    def _jakh_waiting_labels(self):
        labels = super()._jakh_waiting_labels()
        labels['jakh.employee.recharge'] = self.env._('Deductions: %(count)s')
        return labels

    def _jakh_360_parts(self):
        parts = super()._jakh_360_parts()
        fleet = [(key, self._jakh_fleet_reader(key)) for key in ('vehicle_history', 'fines', 'accidents', 'recharges')]
        at = next((index for index, (key, _read) in enumerate(parts) if key == 'vehicles'), len(parts) - 1) + 1
        return parts[:at] + fleet + parts[at:]

    def _jakh_fleet_reader(self, key):
        def read(employee, person, today):
            return getattr(self, '_jakh_360_part_%s' % key)(employee, today)
        return read

    def _jakh_target(self, model, domain, name, action=None):
        return self.env['jakh.my.team']._jakh_target(model, domain, name, action)

    def _jakh_360_part_vehicle_history(self, employee, today):
        """Who drove what when: the engine's driver history for this person (fleet users)."""
        Log = self.env['fleet.vehicle.assignation.log']
        if not Log.has_access('read'):
            return None
        _ = self.env._
        rows = Log.search([('driver_employee_id', '=', employee.id)], order='date_start desc, id desc')
        if not rows:
            return None
        current = rows.filtered(lambda row: not row.date_end or row.date_end >= today)
        parts = []
        if current:
            parts.append(_('Drives %(vehicles)s', vehicles=', '.join(row.vehicle_id.license_plate or row.vehicle_id.name for row in current)))
        parts.append(_('Assignments: %(count)s', count=len(rows)))
        section = self._jakh_section('vehicle_history', _('Vehicle history'), ' · '.join(parts), rows,
                                     self._jakh_target('fleet.vehicle.assignation.log', [('driver_employee_id', '=', employee.id)],
                                                       _('Vehicle history · %(name)s', name=employee.name)))
        events = [(row.date_start, _('Started driving %(vehicle)s', vehicle=row.vehicle_id.license_plate or row.vehicle_id.name))
                  for row in rows if row.date_start and row.date_start <= today]
        return {'section': section, 'events': events}

    def _jakh_360_part_fines(self, employee, today):
        """Fines and tolls on the vehicles this person drove at the time."""
        Fine = self.env['jakh.fleet.fine']
        if not Fine.has_access('read'):
            return None
        _ = self.env._
        rows = Fine.search([('driver_employee_id', '=', employee.id), ('state', '!=', 'cancel')], order='date desc, id desc')
        if not rows:
            return None
        money = self.env['jakh.my.team']._jakh_money
        fines = rows.filtered(lambda row: row.kind in ('traffic', 'parking'))
        tolls = rows - fines
        parts = []
        if fines:
            parts.append(_('Fines: %(count)s, %(amount)s', count=len(fines), amount=money(sum(fines.mapped('amount')))))
            points = sum(fines.mapped('black_points'))
            if points:
                parts.append(_('Black points: %(points)s', points=points))
        if tolls:
            parts.append(_('Tolls: %(amount)s', amount=money(sum(tolls.mapped('amount')))))
        unrecharged = fines.filtered(lambda row: row.responsibility == 'driver' and not row.recharge_id)
        if unrecharged:
            parts.append(_('Not recharged yet: %(count)s', count=len(unrecharged)))
        section = self._jakh_section('fines', _('Fines and tolls'), ' · '.join(parts), rows,
                                     self._jakh_target('jakh.fleet.fine', [('driver_employee_id', '=', employee.id)],
                                                       _('Fines and tolls · %(name)s', name=employee.name)),
                                     attention=unrecharged, tone='warning' if unrecharged else '')
        events = [(fields.Date.to_date(row.date), _('Fine %(number)s: %(offence)s, %(amount)s', number=row.name,
                                                     offence=row.description or row.location or '', amount=money(row.amount)))
                  for row in fines if row.date and fields.Date.to_date(row.date) <= today]
        return {'section': section, 'events': events}

    def _jakh_360_part_accidents(self, employee, today):
        """Accidents with this person driving, their net cost and claims."""
        Accident = self.env['jakh.fleet.accident']
        if not Accident.has_access('read'):
            return None
        _ = self.env._
        rows = Accident.search([('driver_employee_id', '=', employee.id), ('state', '!=', 'cancel')], order='date desc, id desc')
        if not rows:
            return None
        money = self.env['jakh.my.team']._jakh_money
        parts = [_('Accidents: %(count)s', count=len(rows)),
                 _('Net cost to the company: %(amount)s', amount=money(sum(rows.mapped('company_cost'))))]
        at_fault = rows.filtered(lambda row: row.fault in ('driver', 'shared'))
        if at_fault:
            parts.append(_('At fault: %(count)s', count=len(at_fault)))
        open_claims = rows.filtered(lambda row: row.claim_state in ('submitted', 'approved'))
        if open_claims:
            parts.append(_('Open claims: %(count)s', count=len(open_claims)))
        section = self._jakh_section('accidents', _('Accidents and claims'), ' · '.join(parts), rows,
                                     self._jakh_target('jakh.fleet.accident', [('driver_employee_id', '=', employee.id)],
                                                       _('Accidents · %(name)s', name=employee.name)))
        events = [(fields.Date.to_date(row.date), _('Accident %(number)s with %(vehicle)s', number=row.name,
                                                     vehicle=row.vehicle_id.license_plate or row.vehicle_id.name))
                  for row in rows if row.date and fields.Date.to_date(row.date) <= today]
        return {'section': section, 'events': events}

    def _jakh_360_part_recharges(self, employee, today):
        """Recharges, advances and loans to this person: due from salary, waiting for approval, deducted."""
        Recharge = self.env['jakh.employee.recharge']
        if not Recharge.has_access('read'):
            return None
        _ = self.env._
        rows = Recharge.search([('employee_id', '=', employee.id), ('state', '!=', 'cancel')], order='date desc, id desc')
        if not rows:
            return None
        money = self.env['jakh.my.team']._jakh_money
        due = rows.filtered(lambda row: row.state in DUE)
        waiting = rows.filtered(lambda row: row.state == 'submitted')
        parts = []
        if due:
            parts.append(_('Due from salary: %(amount)s', amount=money(sum(due.mapped('balance')))))
        if waiting:
            parts.append(_('Waiting for approval: %(count)s', count=len(waiting)))
        deducted = sum(rows.mapped('amount_deducted'))
        if deducted:
            parts.append(_('Deducted: %(amount)s', amount=money(deducted)))
        if not parts:
            parts.append(_('Deductions: %(count)s', count=len(rows)))
        section = self._jakh_section('recharges', _('Deductions from salary'), ' · '.join(parts), rows,
                                     self._jakh_target('jakh.employee.recharge', [('employee_id', '=', employee.id)],
                                                       _('Deductions from salary · %(name)s', name=employee.name)),
                                     attention=waiting, tone='warning' if waiting else '')
        events = [(row.approved_date.date(), _('%(number)s approved: %(amount)s', number=row.name, amount=money(row.amount)))
                  for row in rows if row.approved_date and row.approved_date.date() <= today]
        return {'section': section, 'events': events}
