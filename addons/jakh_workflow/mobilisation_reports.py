"""Mobilisation reports (1 November 2026, plan M6; design 2.7 and 3.4 M01, M02 and M04), under Projects & Budgets ›
Mobilisation. Preliminaries recovery (M03) reads the ledger and lives with the cost reports (jakh_operations).

- Mobilisation status (M01): the mobilisation plans as a board by status, with their tasks done, the tasks still to do
  and the items not fulfilled yet. Rejected and cancelled plans are left out.
- Mobilisation assets by source and cost (M02, ``jakh.mobilisation.asset``): one row per item of a plan that is not
  rejected or cancelled: what it is, its heading and charge, where it comes from (the source the plant team or stores
  chose when sourcing its request, the plan's preferred source until then, or bought for the site on a requisition),
  how far it has got and its estimated internal cost. The cost is the plan's estimate, for people with financial data;
  the plant team sees quantities. What the raised documents committed is in the cost reports, by cost source.
- Demobilisation returns, off-hire and write-offs (M04, ``jakh.demobilisation.return``): what left each project on
  transfers (machines, and items by serial or lot number), the hire-ins taken off hire, and the items written off as
  lost or damaged, on the company's local days, with whether it happened once the project's demobilisation had
  started. Quantities only: stores and the plant team read it beside project managers.
"""
from odoo import api, fields, models
from odoo.tools import SQL

from odoo.addons.jakh_core.models.foundation import PRELIMS_HEADINGS
from odoo.addons.jakh_operations.models.procurement import FINANCIAL
from odoo.addons.jakh_operations.models.report_datasets import flush_fields
from odoo.addons.jakh_resources.models.equipment_requests import SOURCES
from odoo.addons.jakh_resources.models.plant_reports import LOCAL_ZONE

from .mobilisation import CHARGES, CLOSED, ITEM_STATUS, KINDS, PLAN_STATES

ASSET_SOURCES = SOURCES + [('site_purchase', 'Bought for the site'), ('not_sourced', 'Not sourced yet')]
RETURN_KINDS = [('transfer', 'Sent from the site'), ('material_return', 'Material returned'), ('store_transfer', 'Site stock sent out'), ('off_hire', 'Off hire'), ('lost', 'Lost'), ('damaged', 'Damaged beyond fair wear')]
RETURN_STATUS = [('in_transit', 'In transit'), ('received', 'Received'), ('off_hire_requested', 'Off-hire requested'),
                 ('collected', 'Collected'), ('closed', 'Closed'), ('to_approve', 'Waiting for approval'), ('charged', 'Charged')]


class MobilisationPlanStatus(models.Model):
    _inherit = 'jakh.mobilisation.plan'

    task_open_count = fields.Integer(string='Tasks to do', compute='_compute_status_counts',
                                     help='Pre-mobilisation, site establishment and readiness tasks not done or marked not applicable.')
    item_open_count = fields.Integer(string='Items not fulfilled', compute='_compute_status_counts',
                                     help='Items still to request, or requested and not fulfilled yet. Removal items wait for demobilisation.')

    def _compute_status_counts(self):
        for plan in self:
            tasks = plan.task_ids.filtered(lambda task: task.stage != 'demobilisation')
            plan.task_open_count = len(tasks.filtered(lambda task: task.effective_state == 'todo'))
            plan.item_open_count = len(plan.item_ids.filtered(lambda item: item.status in ('planned', 'requested')))


class MobilisationAsset(models.Model):
    _name = 'jakh.mobilisation.asset'
    _description = 'Mobilisation assets by source and cost'
    _auto = False
    _order = 'mobilisation_date desc, plan_id desc, sequence, id'
    _rec_name = 'item_id'
    _depends = {
        'jakh.mobilisation.item': ['plan_id', 'project_id', 'company_id', 'sequence', 'kind', 'equipment_category_id', 'product_id',
                                   'quantity', 'prelims_heading', 'charge_type', 'months', 'preferred_source', 'wbs_id',
                                   'contract_line_id', 'date_from', 'date_to', 'estimated_cost', 'request_line_id', 'purchase_line_id'],
        'jakh.mobilisation.plan': ['state', 'mobilisation_date'],
        'jakh.equipment.request.line': ['source', 'fulfilled', 'cancelled', 'request_id'],
        'jakh.equipment.request': ['state'],
        'jakh.purchase.request.line': ['request_id'],
        'jakh.purchase.request': ['state'],
    }

    item_id = fields.Many2one('jakh.mobilisation.item', string='Item', readonly=True)
    sequence = fields.Integer(readonly=True)
    plan_id = fields.Many2one('jakh.mobilisation.plan', string='Mobilisation plan', readonly=True)
    plan_state = fields.Selection(PLAN_STATES, string='Plan status', readonly=True)
    mobilisation_date = fields.Date(string='Mobilise on', readonly=True)
    company_id = fields.Many2one('res.company', string='Company', readonly=True)
    currency_id = fields.Many2one(related='company_id.currency_id')
    project_id = fields.Many2one('project.project', string='Project', readonly=True)
    kind = fields.Selection(KINDS, string='Kind', readonly=True)
    equipment_category_id = fields.Many2one('maintenance.equipment.category', string='Equipment category or type', readonly=True)
    product_id = fields.Many2one('product.product', string='Product', readonly=True)
    quantity = fields.Float(string='Quantity', readonly=True, digits='Product Unit')
    prelims_heading = fields.Selection(PRELIMS_HEADINGS, string='Preliminaries heading', readonly=True)
    charge_type = fields.Selection(CHARGES, string='Charge', readonly=True)
    months = fields.Integer(string='Months', readonly=True, aggregator=False)
    wbs_id = fields.Many2one('jakh.wbs', string='WBS line', readonly=True)
    contract_line_id = fields.Many2one('jakh.project.contract.line', string='Client BOQ item', readonly=True)
    date_from = fields.Date(string='From', readonly=True)
    date_to = fields.Date(string='Until', readonly=True)
    preferred_source = fields.Selection(SOURCES, string='Preferred source', readonly=True)
    source = fields.Selection(ASSET_SOURCES, string='Source', readonly=True,
                              help='The source chosen when the request was sourced; bought for the site on a requisition; or not sourced '
                                   'yet, when the preferred source is the plan\'s hint.')
    status = fields.Selection(ITEM_STATUS, string='Progress', readonly=True)
    estimated_cost = fields.Monetary(string='Estimated internal cost', readonly=True, groups=FINANCIAL)

    @property
    def _table_sql(self):
        return SQL("""(
            SELECT item.id, item.id AS item_id, item.sequence, item.plan_id, mplan.state AS plan_state, mplan.mobilisation_date,
                   item.company_id, item.project_id, item.kind, item.equipment_category_id, item.product_id, item.quantity,
                   item.prelims_heading, item.charge_type, item.months, item.wbs_id, item.contract_line_id, item.date_from, item.date_to,
                   item.preferred_source,
                   CASE WHEN line.source IS NOT NULL THEN line.source
                        WHEN item.kind = 'purchase' THEN 'site_purchase'
                        ELSE 'not_sourced' END AS source,
                   CASE WHEN item.request_line_id IS NOT NULL THEN
                            CASE WHEN line.cancelled OR req.state IN ('rejected', 'cancelled') THEN 'cancelled'
                                 WHEN line.fulfilled THEN 'fulfilled' ELSE 'requested' END
                        WHEN item.purchase_line_id IS NOT NULL THEN
                            CASE WHEN requisition.state = 'cancelled' THEN 'cancelled'
                                 WHEN requisition.state IN ('approved', 'released') THEN 'fulfilled' ELSE 'requested' END
                        WHEN item.charge_type = 'removal' THEN 'later'
                        ELSE 'planned' END AS status,
                   item.estimated_cost
              FROM jakh_mobilisation_item item
              JOIN jakh_mobilisation_plan mplan ON mplan.id = item.plan_id
              LEFT JOIN jakh_equipment_request_line line ON line.id = item.request_line_id
              LEFT JOIN jakh_equipment_request req ON req.id = line.request_id
              LEFT JOIN jakh_purchase_request_line purchase ON purchase.id = item.purchase_line_id
              LEFT JOIN jakh_purchase_request requisition ON requisition.id = purchase.request_id
             WHERE mplan.state NOT IN %(closed)s
        )""", closed=CLOSED, to_flush=flush_fields(self))


class DemobilisationReturn(models.Model):
    _name = 'jakh.demobilisation.return'
    _description = 'Demobilisation returns, off-hire and write-offs'
    _auto = False
    _order = 'date desc, id desc'
    _rec_name = 'kind'
    _depends = {
        'jakh.equipment.transfer': ['state', 'company_id', 'from_project_id', 'to_project_id', 'dispatched_at'],
        'jakh.equipment.transfer.line': ['transfer_id', 'equipment_id', 'product_id', 'lot_id', 'quantity'],
        'jakh.hire.order': ['state', 'company_id', 'project_id', 'partner_id', 'product_id', 'units', 'off_hire_at'],
        'jakh.returnable.writeoff': ['state', 'company_id', 'project_id', 'product_id', 'lot_id', 'quantity', 'kind', 'approved_at',
                                     'confirmed_at', 'create_date'],
        'jakh.mobilisation.plan': ['state', 'project_id', 'demobilisation_started_at'],
        'stock.move': ['state', 'date', 'company_id', 'product_id', 'quantity', 'location_id', 'location_dest_id', 'picking_id', 'jakh_transfer_line_id'],
        'stock.picking': ['jakh_material_return_id'],
        'stock.location': ['parent_path', 'usage'],
        'stock.warehouse': ['view_location_id'],
        'project.project': ['jakh_warehouse_id'],
        'jakh.material.return': ['state', 'project_id'],
        'res.company': ['tz'],
    }

    kind = fields.Selection(RETURN_KINDS, string='What', readonly=True)
    status = fields.Selection(RETURN_STATUS, string='Status', readonly=True)
    date = fields.Date(string='Date', readonly=True, help='The day it left the site, went off hire or was written off, in the company\'s time zone.')
    company_id = fields.Many2one('res.company', string='Company', readonly=True)
    project_id = fields.Many2one('project.project', string='Project', readonly=True)
    plan_id = fields.Many2one('jakh.mobilisation.plan', string='Mobilisation plan', readonly=True)
    at_demobilisation = fields.Boolean(string='During demobilisation', readonly=True,
                                       help='On or after the day the project\'s demobilisation started.')
    equipment_id = fields.Many2one('maintenance.equipment', string='Machine', readonly=True)
    product_id = fields.Many2one('product.product', string='Item or product', readonly=True)
    lot_id = fields.Many2one('stock.lot', string='Serial or lot number', readonly=True)
    quantity = fields.Float(string='Quantity', readonly=True, digits='Product Unit', aggregator=False,
                            help='Machines count one each; items their quantity; hire-ins their units.')
    destination_project_id = fields.Many2one('project.project', string='Sent to', readonly=True,
                                             help='The project a transfer took it to. Empty: the plant yard.')
    partner_id = fields.Many2one('res.partner', string='Supplier', readonly=True)
    transfer_id = fields.Many2one('jakh.equipment.transfer', string='Transfer', readonly=True)
    hire_order_id = fields.Many2one('jakh.hire.order', string='Hire-in', readonly=True)
    writeoff_id = fields.Many2one('jakh.returnable.writeoff', string='Write-off', readonly=True)

    @property
    def _table_sql(self):
        local = SQL("AT TIME ZONE 'UTC' AT TIME ZONE %s", LOCAL_ZONE)
        return SQL("""(
            WITH events AS (
                SELECT line.id::bigint * 10 + 1 AS id, 'transfer' AS kind,
                       CASE WHEN transfer.state = 'received' THEN 'received' ELSE 'in_transit' END AS status,
                       transfer.dispatched_at AS moment, (transfer.dispatched_at %(local)s)::date AS date, transfer.company_id,
                       transfer.from_project_id AS project_id, line.equipment_id, line.product_id, line.lot_id,
                       CASE WHEN line.equipment_id IS NOT NULL THEN 1 ELSE line.quantity END AS quantity,
                       transfer.to_project_id AS destination_project_id, NULL::integer AS partner_id, transfer.id AS transfer_id,
                       NULL::integer AS hire_order_id, NULL::integer AS writeoff_id
                  FROM jakh_equipment_transfer_line line
                  JOIN jakh_equipment_transfer transfer ON transfer.id = line.transfer_id
                  JOIN res_company company ON company.id = transfer.company_id
                 WHERE transfer.state IN ('in_transit', 'received') AND transfer.from_project_id IS NOT NULL
                UNION ALL
                SELECT hire.id::bigint * 10 + 2, 'off_hire', hire.state, hire.off_hire_at, (hire.off_hire_at %(local)s)::date,
                       hire.company_id, hire.project_id, NULL::integer, hire.product_id, NULL::integer, hire.units, NULL::integer,
                       hire.partner_id, NULL::integer, hire.id, NULL::integer
                  FROM jakh_hire_order hire
                  JOIN res_company company ON company.id = hire.company_id
                 WHERE hire.state IN ('off_hire_requested', 'collected', 'closed') AND hire.off_hire_at IS NOT NULL
                UNION ALL
                SELECT writeoff.id::bigint * 10 + 3, writeoff.kind, CASE WHEN writeoff.state = 'done' THEN 'charged' ELSE 'to_approve' END,
                       COALESCE(writeoff.approved_at, writeoff.confirmed_at, writeoff.create_date),
                       (COALESCE(writeoff.approved_at, writeoff.confirmed_at, writeoff.create_date) %(local)s)::date,
                       writeoff.company_id, writeoff.project_id, NULL::integer, writeoff.product_id, writeoff.lot_id, writeoff.quantity,
                       NULL::integer, NULL::integer, NULL::integer, NULL::integer, writeoff.id
                  FROM jakh_returnable_writeoff writeoff
                  JOIN res_company company ON company.id = writeoff.company_id
                 WHERE writeoff.state IN ('submitted', 'confirmed', 'done')
                UNION ALL
                SELECT move.id::bigint * 10 + 4, 'material_return', 'received', move.date,
                       (move.date %(local)s)::date, move.company_id, returned.project_id,
                       NULL::integer, move.product_id, NULL::integer, move.quantity,
                       NULL::integer, NULL::integer, NULL::integer, NULL::integer, NULL::integer
                  FROM stock_move move
                  JOIN stock_picking picking ON picking.id = move.picking_id
                  JOIN jakh_material_return returned ON returned.id = picking.jakh_material_return_id
                  JOIN res_company company ON company.id = move.company_id
                 WHERE move.state = 'done' AND returned.state = 'done'
                UNION ALL
                SELECT move.id::bigint * 10 + 5, 'store_transfer', 'received', move.date,
                       (move.date %(local)s)::date, move.company_id, project.id,
                       NULL::integer, move.product_id, NULL::integer, move.quantity,
                       NULL::integer, NULL::integer, NULL::integer, NULL::integer, NULL::integer
                  FROM stock_move move
                  JOIN stock_location source ON source.id = move.location_id
                  JOIN stock_location destination ON destination.id = move.location_dest_id
                  JOIN project_project project ON project.company_id = move.company_id
                  JOIN stock_warehouse warehouse ON warehouse.id = project.jakh_warehouse_id
                  JOIN stock_location root ON root.id = warehouse.view_location_id
                  JOIN res_company company ON company.id = move.company_id
                  LEFT JOIN stock_picking picking ON picking.id = move.picking_id
                 WHERE move.state = 'done' AND source.usage = 'internal' AND destination.usage = 'internal'
                   AND source.parent_path LIKE root.parent_path || '%%'
                   AND destination.parent_path NOT LIKE root.parent_path || '%%'
                   AND move.jakh_transfer_line_id IS NULL AND picking.jakh_material_return_id IS NULL
            ), plans AS (
                SELECT DISTINCT ON (project_id) id, project_id, demobilisation_started_at
                  FROM jakh_mobilisation_plan
                 WHERE state NOT IN %(closed)s
                 ORDER BY project_id, id DESC
            )
            SELECT events.id, events.kind, events.status, events.date, events.company_id, events.project_id, plans.id AS plan_id,
                   COALESCE(plans.demobilisation_started_at <= events.moment, FALSE) AS at_demobilisation,
                   events.equipment_id, events.product_id, events.lot_id, events.quantity, events.destination_project_id,
                   events.partner_id, events.transfer_id, events.hire_order_id, events.writeoff_id
              FROM events
              LEFT JOIN plans ON plans.project_id = events.project_id
        )""", local=local, closed=CLOSED, to_flush=flush_fields(self))
