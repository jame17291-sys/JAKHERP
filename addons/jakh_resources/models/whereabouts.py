"""Where each machine is (31 October 2026, plan E1; critique 32 of the plan).

One source of truth: a machine's project and status come from the bookings that hold it now, never
from the stock location typed on the equipment. A booking holds its machine by the allocation
capacity check's own rule: allocated or with actuals prepared, from its start until its end. That
location is locked on machines in the plant register (hidden on their form): only server flows
(transfers, a later slice) move them.

One row per machine and booking that holds it, so a machine shared by projects at part capacity
shows once for each project, with its share. A machine nothing holds has one row. Its main row (the
largest share) gives the status and project on the machine's own form.

Statuses, the first that applies:
- Scrapped: archived, or with a scrap date.
- Down for repair: an open breakdown request.
- In transit: dispatched on a transfer between sites and not received yet (plan E5). The transfer
  document drives it, not a transit stock location (the equipment's location is internal only); the
  releasing booking ended at dispatch, so the machine is on no project until it arrives.
- Overdue return: nothing holds the machine now, and the booking that ended last is still allocated
  (its actuals not prepared, nor cancelled), so it has not been confirmed back from that project.
- Idle on a project: booked for at least 7 days, and approved site diaries of the last 7 days name
  the machine with no hours worked, while no diary of those days still waiting for approval names it
  (plan E3). A machine whose diaries of those days do not decide it is idle when the hour meter has
  not moved over the last 7 days although it was read in them.
- On a project: a booking holds it.
- Hired in, not booked: a hired-in unit nothing holds (waiting for work or off-hire).
- Available: everything else.

Who sees what (``jakh.equipment.whereabouts`` access rows). The plant team, Directors and auditors see
every machine; project managers and planners only the rows of projects they may read. A project is
never named to someone who may not read it: each booking row has a twin without its project, booking
or name, and a reader sees the named row when they may read the project and the twin otherwise. So the
plant team still finds a machine booked to a project open to its members only. Equipment managers
(the workshop, and the HR and fleet officers upstream Odoo makes equipment managers) do not read
bookings and see only the status on the machine's form.
"""
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools import SQL

from odoo.addons.jakh_operations.models.resource_workflow import OWNERSHIP

from .plant import HOLDING_STATES
from .plant_categories import EQUIPMENT_TRACKING_CLASSES

STATUSES = [
    ('available', 'Available'), ('on_project', 'On a project'), ('idle', 'Idle on a project'), ('in_transit', 'In transit'),
    ('overdue', 'Overdue return'), ('down_for_repair', 'Down for repair'), ('hired_in', 'Hired in, not booked'),
    ('scrapped', 'Scrapped'),
]
IDLE_DAYS = 7


class EquipmentWhereabouts(models.Model):
    _name = 'jakh.equipment.whereabouts'
    _description = 'Equipment register and where-is'
    _auto = False
    _order = 'status, project_id, equipment_id, share desc'
    _rec_name = 'equipment_id'
    _depends = {
        'maintenance.equipment': ['company_id', 'active', 'scrap_date', 'category_id'],
        'maintenance.equipment.category': ['jakh_parent_id', 'jakh_tracking_class'],
        'maintenance.request': ['equipment_id', 'maintenance_type', 'state'],
        'jakh.site.resource': ['equipment_id', 'active', 'ownership', 'owner_partner_id'],
        'jakh.resource.assignment': ['resource_id', 'project_id', 'state', 'start_at', 'end_at', 'capacity_percent'],
        'jakh.equipment.meter.reading': ['equipment_id', 'date', 'hours', 'source'],
        'jakh.site.diary.equipment': ['diary_id', 'equipment_id', 'hours'],
        'jakh.site.diary': ['date', 'state'],
        'jakh.equipment.transfer': ['state'],
        'jakh.equipment.transfer.line': ['transfer_id', 'equipment_id'],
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
                                 help='The project of the booking that holds the machine.')
    # The project of the row's booking, also on its twin without the project. Only the access rows read
    # it, to show the twin to people who may not read that project.
    booked_project_id = fields.Many2one('project.project', string='Booked project', readonly=True, groups='base.group_system')
    project_withheld = fields.Boolean(string='Project not shown', readonly=True,
                                      help='Booked to a project you may not open, so its name is not shown.')
    assignment_id = fields.Many2one('jakh.resource.assignment', string='Booking', readonly=True,
                                    help='The allocated booking that holds the machine.')
    share = fields.Float(string='Share of its time (%)', readonly=True, aggregator=False,
                         help='The share of the machine\'s time this booking holds. A machine shared by projects shows once for each.')
    headline = fields.Boolean(string='Main row', readonly=True,
                              help='The machine\'s booking with the largest share, or its only row.')
    expected_return = fields.Datetime(string='Booked until', readonly=True,
                                      help='When the booking ends and the machine is expected back.')
    capabilities = fields.Char(string='Capabilities', compute='_compute_capabilities',
                               help='What the machine can do, such as lifting capacity 60 t, from its Capabilities tab.')

    @property
    def _table_sql(self):
        now = fields.Datetime.now()
        since = now - timedelta(days=IDLE_DAYS)
        flush = [self.env[name]._fields[field] for name, field_names in self._depends.items() for field in field_names]
        return SQL("""(
            WITH held AS (
                SELECT resource.equipment_id, booking.id AS assignment_id, booking.project_id, booking.start_at,
                       booking.end_at, booking.capacity_percent, FALSE AS overdue
                  FROM jakh_resource_assignment booking
                  JOIN jakh_site_resource resource ON resource.id = booking.resource_id AND resource.equipment_id IS NOT NULL
                 WHERE booking.state IN %(holding)s AND booking.start_at <= %(now)s AND booking.end_at > %(now)s
            ), last_ended AS (
                SELECT DISTINCT ON (resource.equipment_id) resource.equipment_id, booking.id AS assignment_id,
                       booking.project_id, booking.start_at, booking.end_at, booking.capacity_percent,
                       booking.state = 'approved' AS overdue
                  FROM jakh_resource_assignment booking
                  JOIN jakh_site_resource resource ON resource.id = booking.resource_id AND resource.equipment_id IS NOT NULL
                 WHERE booking.state IN %(holding)s AND booking.end_at <= %(now)s
                   AND NOT EXISTS (SELECT 1 FROM held WHERE held.equipment_id = resource.equipment_id)
                 ORDER BY resource.equipment_id, booking.end_at DESC, booking.id DESC
            ), booking AS (
                SELECT holding.*, ROW_NUMBER() OVER (PARTITION BY holding.equipment_id
                                                     ORDER BY holding.capacity_percent DESC, holding.start_at, holding.assignment_id) = 1 AS headline
                  FROM (SELECT * FROM held UNION ALL SELECT * FROM last_ended WHERE overdue) holding
            ), transit AS (
                SELECT DISTINCT line.equipment_id
                  FROM jakh_equipment_transfer_line line
                  JOIN jakh_equipment_transfer transfer ON transfer.id = line.transfer_id
                 WHERE line.equipment_id IS NOT NULL AND transfer.state = 'in_transit'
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
            ), diary AS (
                -- Approved diaries decide only when none of the same days still waits for approval.
                SELECT line.equipment_id, SUM(line.hours) AS worked
                  FROM jakh_site_diary_equipment line
                  JOIN jakh_site_diary sheet ON sheet.id = line.diary_id
                 WHERE line.equipment_id IS NOT NULL AND sheet.date >= %(since)s
                 GROUP BY line.equipment_id
                HAVING BOOL_AND(sheet.state = 'approved')
            )
            SELECT CASE WHEN booking.assignment_id IS NULL THEN e.id * 4
                        WHEN twin.withheld THEN booking.assignment_id * 4 + 2
                        ELSE booking.assignment_id * 4 + 1 END AS id,
                   e.id AS equipment_id, e.company_id, e.active,
                   COALESCE(kind.jakh_parent_id, kind.id) AS category_id, e.category_id AS type_id,
                   COALESCE(kind.jakh_tracking_class, parent.jakh_tracking_class) AS tracking_class,
                   resource.id AS resource_id, resource.id IS NOT NULL AS registered,
                   resource.ownership, resource.owner_partner_id,
                   CASE WHEN NOT twin.withheld THEN booking.project_id END AS project_id,
                   booking.project_id AS booked_project_id, twin.withheld AS project_withheld,
                   CASE WHEN NOT twin.withheld THEN booking.assignment_id END AS assignment_id,
                   booking.capacity_percent AS share, COALESCE(booking.headline, TRUE) AS headline,
                   booking.end_at AS expected_return,
                   CASE WHEN NOT e.active OR e.scrap_date IS NOT NULL THEN 'scrapped'
                        WHEN breakdown.equipment_id IS NOT NULL THEN 'down_for_repair'
                        WHEN transit.equipment_id IS NOT NULL THEN 'in_transit'
                        WHEN booking.overdue THEN 'overdue'
                        WHEN booking.assignment_id IS NOT NULL AND booking.start_at <= %(since_at)s
                             AND (diary.worked <= 0
                                  OR (diary.equipment_id IS NULL AND meter.recent_hours IS NOT NULL AND meter.earlier_hours IS NOT NULL
                                      AND NOT meter.corrected AND meter.recent_hours <= meter.earlier_hours)) THEN 'idle'
                        WHEN booking.assignment_id IS NOT NULL THEN 'on_project'
                        WHEN resource.ownership = 'hired_in' THEN 'hired_in'
                        ELSE 'available' END AS status
              FROM maintenance_equipment e
              LEFT JOIN maintenance_equipment_category kind ON kind.id = e.category_id
              LEFT JOIN maintenance_equipment_category parent ON parent.id = kind.jakh_parent_id
              LEFT JOIN jakh_site_resource resource ON resource.equipment_id = e.id AND resource.active
              LEFT JOIN booking ON booking.equipment_id = e.id
              JOIN LATERAL (SELECT FALSE AS withheld UNION ALL SELECT TRUE WHERE booking.assignment_id IS NOT NULL) twin ON TRUE
              LEFT JOIN breakdown ON breakdown.equipment_id = e.id
              LEFT JOIN transit ON transit.equipment_id = e.id
              LEFT JOIN meter ON meter.equipment_id = e.id
              LEFT JOIN diary ON diary.equipment_id = e.id
        )""", now=now, since=since.date(), since_at=since, holding=HOLDING_STATES, to_flush=flush)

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
                                     help='Booked to projects through its plant register entry. Where it is then comes from its '
                                          'bookings, and its stock location is locked: only server flows such as transfers move it.')
    jakh_ownership = fields.Selection(OWNERSHIP, string='Ownership', compute='_compute_jakh_register', store=True,
                                      help='From its plant register entry.')
    jakh_status = fields.Selection(STATUSES, string='Where-is status', compute='_compute_jakh_whereabouts',
                                   search='_search_jakh_status', help='From the bookings that hold it, open breakdowns and scrapping.')
    jakh_project_id = fields.Many2one('project.project', string='On project', compute='_compute_jakh_whereabouts',
                                      search='_search_jakh_project', help='The project of the booking that holds it.')
    jakh_assignment_id = fields.Many2one('jakh.resource.assignment', string='Active booking', compute='_compute_jakh_whereabouts')
    jakh_expected_return = fields.Datetime(string='Booked until', compute='_compute_jakh_whereabouts',
                                           help='When the booking that holds it ends.')

    @api.depends('jakh_resource_ids', 'jakh_resource_ids.active', 'jakh_resource_ids.ownership')
    def _compute_jakh_register(self):
        for equipment in self:
            entry = equipment.jakh_resource_ids[:1]
            equipment.jakh_registered = bool(entry)
            equipment.jakh_ownership = entry.ownership

    @api.depends('active', 'scrap_date', 'maintenance_ids.state', 'maintenance_ids.maintenance_type',
                 'jakh_resource_ids.assignment_ids.state', 'jakh_resource_ids.assignment_ids.start_at',
                 'jakh_resource_ids.assignment_ids.end_at', 'jakh_resource_ids.assignment_ids.capacity_percent')
    @api.depends_context('uid')
    def _compute_jakh_whereabouts(self):
        """The status for everyone, from the machine's main row. The project, booking and return date only
        from where-is rows the person may read: a project manager sees their own project's share, the
        plant team the largest share of a project they may read (or only the return date)."""
        Where = self.env['jakh.equipment.whereabouts'].with_context(active_test=False)
        ids = [equipment_id for equipment_id in self._origin.ids if equipment_id]
        statuses = {row.equipment_id.id: row.status for row in Where.sudo().search_fetch(
            [('equipment_id', 'in', ids), ('headline', '=', True), ('project_withheld', '=', False)],
            ['equipment_id', 'status'])} if ids else {}
        shown = {}
        if ids and Where.has_access('read'):
            for row in Where.search_fetch([('equipment_id', 'in', ids)], ['equipment_id', 'project_id', 'assignment_id', 'expected_return'],
                                          order='project_withheld, headline desc, share desc, id'):
                shown.setdefault(row.equipment_id.id, row)
        for equipment in self:
            row = shown.get(equipment._origin.id, Where)
            equipment.jakh_status = statuses.get(equipment._origin.id, False)
            equipment.jakh_project_id = row.project_id
            equipment.jakh_assignment_id = row.assignment_id
            equipment.jakh_expected_return = row.expected_return

    def _search_jakh_status(self, operator, value):
        Where = self.env['jakh.equipment.whereabouts'].sudo().with_context(active_test=False)
        query = Where._search([('headline', '=', True), ('project_withheld', '=', False), ('status', operator, value)])
        return [('id', 'in', query.subselect(query.table['equipment_id']))]

    def _search_jakh_project(self, operator, value):
        Where = self.env['jakh.equipment.whereabouts'].with_context(active_test=False)
        if not Where.has_access('read'):
            return [('id', 'in', [])]
        query = Where._search([('project_id', operator, value)])
        return [('id', 'in', query.subselect(query.table['equipment_id']))]

    def write(self, values):
        if not self.env.su:
            if {'jakh_registered', 'jakh_ownership'} & set(values):
                raise AccessError(self.env._('Whether a machine is in the plant register, and who owns it, come from its plant '
                                             'register entry.'))
            if 'location_id' in values:
                # Read from the plant register itself, not from the stored flag on the machine.
                registered = set(self.env['jakh.site.resource'].sudo().search([('equipment_id', 'in', self.ids)]).equipment_id.ids)
                moved = self.filtered(lambda equipment: equipment.id in registered
                                      and equipment.location_id.id != (values['location_id'] or False))
                if moved:
                    raise UserError(self.env._(
                        '%(machine)s is in the plant register: its stock location is locked, and where it is comes from its '
                        'bookings. Only server flows such as transfers move it.', machine=moved[0].display_name))
        return super().write(values)
