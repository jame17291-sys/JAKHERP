"""Where each machine is (31 October 2026, plan E1; critique 32 of the plan).

One source of truth: a machine's project and status come from its active project booking (allocated,
started and not yet ended), never from the stock location typed on the equipment. That location is
locked on machines in the plant register: only server flows (transfers, a later slice) move them.

Statuses, the first that applies:
- Scrapped: archived, or with a scrap date.
- Down for repair: an open breakdown request.
- In transit: reserved for transfers between sites (a later slice), which will drive it from the
  transfer document; a transit stock location cannot be the equipment's location (internal only).
- Idle on a project: booked for at least 7 days, and the hour meter has not moved over the last 7
  days although it was read in them. Until site diaries name their units (a later slice), the hour
  meter is the record of a machine's working hours.
- On a project: an active booking.
- Hired in, not booked: a hired-in unit without an active booking (waiting for work or off-hire).
- Available: everything else.

A machine shared by projects at part capacity shows the booking with the largest share. Who sees
what (``jakh.equipment.whereabouts`` access rows): the plant team, Directors, equipment managers and
auditors every machine; project managers and planners only machines on projects they may read; a
project nobody may read is never named. The project, booking and return date on the equipment
form follow the same rows.
"""
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import UserError
from odoo.tools import SQL

from odoo.addons.jakh_operations.models.resource_workflow import OWNERSHIP

from .plant_categories import EQUIPMENT_TRACKING_CLASSES

STATUSES = [
    ('available', 'Available'), ('on_project', 'On a project'), ('idle', 'Idle on a project'), ('in_transit', 'In transit'),
    ('down_for_repair', 'Down for repair'), ('hired_in', 'Hired in, not booked'), ('scrapped', 'Scrapped'),
]
IDLE_DAYS = 7


class EquipmentWhereabouts(models.Model):
    _name = 'jakh.equipment.whereabouts'
    _description = 'Equipment register and where-is'
    _auto = False
    _order = 'status, project_id, equipment_id'
    _rec_name = 'equipment_id'
    _depends = {
        'maintenance.equipment': ['company_id', 'active', 'scrap_date', 'category_id'],
        'maintenance.equipment.category': ['jakh_parent_id', 'jakh_tracking_class'],
        'maintenance.request': ['equipment_id', 'maintenance_type', 'state'],
        'jakh.site.resource': ['equipment_id', 'active', 'ownership', 'owner_partner_id'],
        'jakh.resource.assignment': ['resource_id', 'project_id', 'state', 'start_at', 'end_at', 'capacity_percent'],
        'jakh.equipment.meter.reading': ['equipment_id', 'date', 'hours', 'source'],
    }

    equipment_id = fields.Many2one('maintenance.equipment', string='Equipment', readonly=True)
    company_id = fields.Many2one('res.company', string='Company', readonly=True)
    active = fields.Boolean(readonly=True)
    category_id = fields.Many2one('maintenance.equipment.category', string='Category', readonly=True,
                                  help='The category of the machine\'s type, such as Lifting and material handling.')
    type_id = fields.Many2one('maintenance.equipment.category', string='Type', readonly=True,
                              help='The machine\'s own category or type, such as Mobile cranes.')
    tracking_class = fields.Selection(EQUIPMENT_TRACKING_CLASSES, string='Site tracking', readonly=True)
    resource_id = fields.Many2one('jakh.site.resource', string='Plant register entry', readonly=True)
    registered = fields.Boolean(string='In the plant register', readonly=True)
    ownership = fields.Selection(OWNERSHIP, string='Ownership', readonly=True)
    owner_partner_id = fields.Many2one('res.partner', string='Owner', readonly=True)
    status = fields.Selection(STATUSES, string='Status', readonly=True)
    project_id = fields.Many2one('project.project', string='Project', readonly=True,
                                 help='The project of the machine\'s active booking.')
    assignment_id = fields.Many2one('jakh.resource.assignment', string='Booking', readonly=True,
                                    help='The allocated booking the machine is on now.')
    expected_return = fields.Datetime(string='Booked until', readonly=True,
                                      help='When the active booking ends and the machine is expected back.')
    capabilities = fields.Char(string='Capabilities', compute='_compute_capabilities',
                               help='What the machine can do, such as lifting capacity 60 t, from its Capabilities tab.')

    @property
    def _table_sql(self):
        now = fields.Datetime.now()
        since = now - timedelta(days=IDLE_DAYS)
        flush = [self.env[name]._fields[field] for name, field_names in self._depends.items() for field in field_names]
        return SQL("""(
            WITH booking AS (
                SELECT DISTINCT ON (resource.equipment_id) resource.equipment_id, booking.id AS assignment_id,
                       booking.project_id, booking.start_at, booking.end_at
                  FROM jakh_resource_assignment booking
                  JOIN jakh_site_resource resource ON resource.id = booking.resource_id AND resource.equipment_id IS NOT NULL
                 WHERE booking.state = 'approved' AND booking.start_at <= %(now)s AND booking.end_at > %(now)s
                 ORDER BY resource.equipment_id, booking.capacity_percent DESC, booking.start_at, booking.id
            ), breakdown AS (
                SELECT DISTINCT equipment_id FROM maintenance_request
                 WHERE equipment_id IS NOT NULL AND maintenance_type = 'corrective' AND state NOT IN ('done', 'cancelled')
            ), meter AS (
                SELECT equipment_id,
                       MAX(hours) FILTER (WHERE date >= %(since)s) AS recent_hours,
                       COALESCE(BOOL_OR(source = 'correction') FILTER (WHERE date >= %(since)s), FALSE) AS corrected,
                       (ARRAY_AGG(hours ORDER BY date DESC, id DESC) FILTER (WHERE date < %(since)s))[1] AS earlier_hours
                  FROM jakh_equipment_meter_reading
                 GROUP BY equipment_id
            )
            SELECT e.id, e.id AS equipment_id, e.company_id, e.active,
                   COALESCE(kind.jakh_parent_id, kind.id) AS category_id, e.category_id AS type_id,
                   COALESCE(kind.jakh_tracking_class, parent.jakh_tracking_class) AS tracking_class,
                   resource.id AS resource_id, resource.id IS NOT NULL AS registered,
                   resource.ownership, resource.owner_partner_id,
                   booking.assignment_id, booking.project_id, booking.end_at AS expected_return,
                   CASE WHEN NOT e.active OR e.scrap_date IS NOT NULL THEN 'scrapped'
                        WHEN breakdown.equipment_id IS NOT NULL THEN 'down_for_repair'
                        WHEN booking.assignment_id IS NOT NULL AND booking.start_at <= %(since_at)s
                             AND meter.recent_hours IS NOT NULL AND meter.earlier_hours IS NOT NULL AND NOT meter.corrected
                             AND meter.recent_hours <= meter.earlier_hours THEN 'idle'
                        WHEN booking.assignment_id IS NOT NULL THEN 'on_project'
                        WHEN resource.ownership = 'hired_in' THEN 'hired_in'
                        ELSE 'available' END AS status
              FROM maintenance_equipment e
              LEFT JOIN maintenance_equipment_category kind ON kind.id = e.category_id
              LEFT JOIN maintenance_equipment_category parent ON parent.id = kind.jakh_parent_id
              LEFT JOIN jakh_site_resource resource ON resource.equipment_id = e.id AND resource.active
              LEFT JOIN booking ON booking.equipment_id = e.id
              LEFT JOIN breakdown ON breakdown.equipment_id = e.id
              LEFT JOIN meter ON meter.equipment_id = e.id
        )""", now=now, since=since.date(), since_at=since, to_flush=flush)

    @api.depends('equipment_id')
    def _compute_display_name(self):
        for row in self:
            row.display_name = row.sudo().equipment_id.display_name

    @api.depends('equipment_id')
    def _compute_capabilities(self):
        values = self.env['jakh.equipment.capability.value'].sudo().search([('equipment_id', 'in', self.equipment_id.ids)])
        for row in self:
            row.capabilities = ', '.join(
                '%s %s %s' % (value.capability_id.name, ('%.2f' % value.value).rstrip('0').rstrip('.'), value.unit)
                for value in values if value.equipment_id == row.equipment_id) or False

    def action_open_equipment(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'res_model': 'maintenance.equipment', 'res_id': self.equipment_id.id,
                'views': [(False, 'form')], 'target': 'current'}


class MaintenanceEquipment(models.Model):
    _inherit = 'maintenance.equipment'

    jakh_registered = fields.Boolean(string='In the plant register', compute='_compute_jakh_register', store=True,
                                     help='Booked to projects through its plant register entry. Its location then follows '
                                          'its bookings and transfers and is not typed.')
    jakh_ownership = fields.Selection(OWNERSHIP, string='Ownership', compute='_compute_jakh_register', store=True,
                                      help='From its plant register entry.')
    jakh_status = fields.Selection(STATUSES, string='Where-is status', compute='_compute_jakh_whereabouts',
                                   search='_search_jakh_status', help='From its active booking, open breakdowns and scrapping.')
    jakh_project_id = fields.Many2one('project.project', string='On project', compute='_compute_jakh_whereabouts',
                                      search='_search_jakh_project', help='The project of its active booking.')
    jakh_assignment_id = fields.Many2one('jakh.resource.assignment', string='Active booking', compute='_compute_jakh_whereabouts')
    jakh_expected_return = fields.Datetime(string='Booked until', compute='_compute_jakh_whereabouts',
                                           help='When its active booking ends.')

    @api.depends('jakh_resource_ids', 'jakh_resource_ids.active', 'jakh_resource_ids.ownership')
    def _compute_jakh_register(self):
        for equipment in self:
            entry = equipment.jakh_resource_ids[:1]
            equipment.jakh_registered = bool(entry)
            equipment.jakh_ownership = entry.ownership

    @api.depends('active', 'scrap_date', 'maintenance_ids.state', 'maintenance_ids.maintenance_type',
                 'jakh_resource_ids.assignment_ids.state', 'jakh_resource_ids.assignment_ids.start_at',
                 'jakh_resource_ids.assignment_ids.end_at')
    @api.depends_context('uid')
    def _compute_jakh_whereabouts(self):
        """Status for everyone; the project, booking and return date only where the person may read the
        machine's where-is row (its project's readers, and the plant team)."""
        Where = self.env['jakh.equipment.whereabouts'].with_context(active_test=False)
        ids = [equipment_id for equipment_id in self._origin.ids if equipment_id]
        rows = {row.id: row for row in Where.sudo().search_fetch(
            [('id', 'in', ids)], ['status', 'project_id', 'assignment_id', 'expected_return'])} if ids else {}
        readable = set(Where.search([('id', 'in', ids)]).ids) if ids and Where.has_access('read') else set()
        for equipment in self:
            row = rows.get(equipment._origin.id)
            shown = row if row and row.id in readable else Where.sudo()
            equipment.jakh_status = row.status if row else False
            equipment.jakh_project_id = shown.project_id
            equipment.jakh_assignment_id = shown.assignment_id
            equipment.jakh_expected_return = shown.expected_return

    def _search_jakh_status(self, operator, value):
        Where = self.env['jakh.equipment.whereabouts'].with_context(active_test=False)
        return [('id', 'in', Where.sudo()._search([('status', operator, value)]))]

    def _search_jakh_project(self, operator, value):
        Where = self.env['jakh.equipment.whereabouts'].with_context(active_test=False)
        if not Where.has_access('read'):
            return [('id', 'in', [])]
        return [('id', 'in', Where._search([('project_id', operator, value)]))]

    def write(self, values):
        if 'location_id' in values and not self.env.su:
            moved = self.filtered(lambda equipment: equipment.jakh_registered and equipment.location_id.id != (values['location_id'] or False))
            if moved:
                raise UserError(self.env._(
                    '%(machine)s is in the plant register: its location follows its bookings and transfers and is not typed.',
                    machine=moved[0].display_name))
        return super().write(values)
