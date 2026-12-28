"""Workshop hours are already in the cost of the units they made. Payroll must not charge them to a project again.

The ERP spreads the rest of a month's payroll over each employee's work packages by hours. Someone who also
works in the workshop has part of that pay in stock already. Their workshop hours therefore keep their share.
"""
from odoo import api, fields, models
from odoo.tools import SQL
from odoo.addons.jakh_resources.models import labour_trueup


class LabourTrueUp(models.TransientModel):
    _inherit = 'jakh.labour.trueup'

    def _workshop_hours(self, employees):
        """{employee: hours on work orders in the month}, by calendar day in the company's time zone."""
        first, last = self._period()
        self.env['mrp.workcenter.productivity'].flush_model(['user_id', 'company_id', 'date_start', 'duration'])
        self.env['hr.employee'].flush_model(['user_id', 'company_id'])
        self.env.cr.execute(SQL("""
            SELECT worker.id, SUM(spent.duration) / 60
              FROM mrp_workcenter_productivity spent
              JOIN hr_employee worker ON worker.user_id = spent.user_id AND worker.company_id = spent.company_id
             WHERE worker.id = ANY(%s) AND spent.company_id = %s
               AND (spent.date_start AT TIME ZONE 'UTC' AT TIME ZONE %s)::date BETWEEN %s AND %s
             GROUP BY worker.id HAVING SUM(spent.duration) > 0
        """, [employee.id for employee in employees], self.company_id.id, self.company_id.tz or 'UTC', first, last))
        return {self.env['hr.employee'].browse(worker): float(hours) for worker, hours in self.env.cr.fetchall()}

    def _plan(self):
        payroll, results, hours, held, found = super()._plan()
        spent = self._workshop_hours(results) if results else {}
        if spent:
            first, last = self._period()
            loose = {employee: total for employee, total in self.env['account.analytic.line'].sudo()._read_group([
                ('company_id', '=', self.company_id.id), ('project_id', '!=', False), ('jakh_wbs_id', '=', False),
                ('employee_id', 'in', [employee.id for employee in spent]), ('date', '>=', first), ('date', '<=', last)],
                ['employee_id'], ['unit_amount:sum'])}
            for employee, workshop in spent.items():
                known = results[employee]
                results[employee] = labour_trueup.true_up(
                    known.payroll_cost, hours[employee], loose.get(employee, 0) + workshop, known.in_project)
        return payroll, results, hours, held, found


class WorkshopQuality(models.Model):
    _inherit = 'jakh.data.quality.issue'

    kind = fields.Selection(selection_add=[('workshop_time_twice', 'Workshop time also booked on a site timesheet')])

    @api.model
    def _jakh_quality_queries(self):
        """A person cannot work the same hours in the workshop and on site. Compare both with the day's
        attendance, or with a normal working day where no attendance was recorded."""
        return super()._jakh_quality_queries() + [SQL("""
            SELECT site.line_id::bigint * 100 + 22, 'workshop_time_twice', site.company_id, site.project_id, site.wbs_id, site.date,
                   worker.name::varchar, 'account.analytic.line'::varchar, site.line_id,
                   (site.cost * LEAST(1, (site.hours + shop.hours - COALESCE(present.hours, normal.hours_per_day::float, 8)) / site.hours)::numeric)
              FROM (SELECT line.employee_id, line.company_id, line.date, SUM(line.unit_amount) AS hours, -SUM(line.amount) AS cost,
                           MIN(line.id) AS line_id, MIN(line.project_id) AS project_id, MIN(line.jakh_wbs_id) AS wbs_id
                      FROM account_analytic_line line
                     WHERE line.jakh_wbs_id IS NOT NULL AND line.employee_id IS NOT NULL
                     GROUP BY line.employee_id, line.company_id, line.date HAVING SUM(line.unit_amount) > 0) site
              JOIN hr_employee worker ON worker.id = site.employee_id
              JOIN res_company company ON company.id = site.company_id
              LEFT JOIN resource_calendar normal ON normal.id = company.resource_calendar_id
              JOIN (SELECT spent.user_id, spent.company_id, SUM(spent.duration) / 60 AS hours,
                           (spent.date_start AT TIME ZONE 'UTC' AT TIME ZONE COALESCE(owner.tz, 'UTC'))::date AS date
                      FROM mrp_workcenter_productivity spent
                      JOIN res_company owner ON owner.id = spent.company_id
                     GROUP BY spent.user_id, spent.company_id, 4) shop
                ON shop.user_id = worker.user_id AND shop.company_id = site.company_id AND shop.date = site.date
              LEFT JOIN (SELECT employee_id, date, SUM(worked_hours) AS hours FROM hr_attendance GROUP BY employee_id, date) present
                ON present.employee_id = site.employee_id AND present.date = site.date
             WHERE site.hours + shop.hours > COALESCE(present.hours, normal.hours_per_day::float, 8) + 0.25""")]
