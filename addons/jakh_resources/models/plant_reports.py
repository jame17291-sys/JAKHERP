"""Plant reports (1 November 2026, plan E7; design 3.4 Q05, Q06, Q09 and C07; owner decision 2; critique 17).

All read-only SQL reports, under Plant & Equipment › Analysis, with the record rules the documents behind them use.

- Plant utilisation and idle (Q05, ``jakh.plant.utilisation``): one row per machine line of an APPROVED site diary,
  with its worked hours and its idle hours by cause. Utilisation is worked hours over the hours the diaries record
  (worked plus idle), summed before dividing, so a category's utilisation weighs each machine by its hours. Days
  no approved diary covers are not counted. Quantities only: the plant team reads it (decision 2).
- Plant recovery vs ownership cost (Q06, ``jakh.plant.recovery``): one row per machine and month. Recovered is the
  internal hire Finance accepted (by the day it posted, corrections included); ownership cost is the depreciation
  posted on the machine's fixed asset, the repair parts issued to its maintenance requests (less returns) and the
  fuel issued to it inside its rate. It reads those documents, not the plant cost centre's analytic lines, so
  entries posted before the cost centre existed count too. Only owned plant gets an over (under) recovery: the
  lease payments of a leased unit (decision 12) and the hire of a hired-in one are billed on purchase orders that
  name no machine, so they are not in its ownership cost and its net is left empty rather than shown as all
  recovered. Months are the company's local months. Money only: Finance, Directors and auditors read it, never the
  plant team (decision 2, critique 17).
- Plant cost by machine (Q07) is the project-control ledger's facts that name a machine (from 31 October 2026),
  for people with financial data: an action, not a report model.
- Tool and returnable custody (Q09, ``jakh.plant.custody``): one row per project and item lent to it: on site now
  (its returnable location), received and returned on transfers, lost and damaged (write-offs Finance approved),
  and the day it is due back: the earliest "Due back by" of the loans still on site. Returns are not matched to
  receipts, so the loans still on site are taken to be the latest receipts that make up the quantity there now;
  receipts without a "Due back by" (transfers before 1 November 2026 among them) set no day. Items still on site
  after that day are overdue. Quantities only.
- Internal recharge and transfer log (C07, ``jakh.plant.recharge.log``): what each project was charged by internal
  hire (machines and items, every charge Finance did not reject, with its status: accepted charges are the
  project-control ledger's internal hire cost, those waiting for Finance are not yet), what moved in and out of
  it on transfers (on the company's local days), and the haulage it paid for. Amounts are for people with
  financial data; the plant team sees quantities and dates.
"""
from odoo import api, fields, models
from odoo.tools import SQL

from odoo.addons.jakh_operations.models.cost_control import TRACKING_CLASSES
from odoo.addons.jakh_operations.models.resource_workflow import OWNERSHIP

from .diary_plant import IDLE_CAUSES
from .plant_categories import EQUIPMENT_TRACKING_CLASSES
from .resource_charges import CHARGE_BASES

FINANCIAL = 'jakh_core.group_financial'
# The company's local time zone, for days and months of moments stored in UTC (the UAE when none is set).
LOCAL_ZONE = SQL("COALESCE(company.tz, 'Asia/Dubai')")
LOG_KINDS = [('charge', 'Internal hire charge'), ('transfer_out', 'Transferred out'), ('transfer_in', 'Transferred in'),
             ('transport', 'Haulage')]


def flush_fields(model):
    return [model.env[name]._fields[field] for name, field_names in model._depends.items() for field in field_names]


class PlantUtilisation(models.Model):
    _name = 'jakh.plant.utilisation'
    _description = 'Plant utilisation and idle'
    _auto = False
    _order = 'date desc, equipment_id, id'
    _rec_name = 'equipment_id'
    _depends = {
        'jakh.site.diary.equipment': ['diary_id', 'equipment_id', 'hours', 'idle_hours', 'idle_cause', 'standby_hours'],
        'jakh.site.diary': ['project_id', 'company_id', 'date', 'state'],
        'maintenance.equipment': ['category_id'],
        'maintenance.equipment.category': ['jakh_parent_id', 'jakh_tracking_class'],
        'jakh.site.resource': ['equipment_id', 'ownership', 'active'],
    }

    date = fields.Date(readonly=True)
    company_id = fields.Many2one('res.company', string='Company', readonly=True)
    project_id = fields.Many2one('project.project', string='Project', readonly=True)
    diary_id = fields.Many2one('jakh.site.diary', string='Site diary', readonly=True)
    equipment_id = fields.Many2one('maintenance.equipment', string='Machine', readonly=True)
    category_id = fields.Many2one('maintenance.equipment.category', string='Category', readonly=True)
    type_id = fields.Many2one('maintenance.equipment.category', string='Type', readonly=True)
    tracking_class = fields.Selection(EQUIPMENT_TRACKING_CLASSES, string='Site tracking', readonly=True)
    ownership = fields.Selection(OWNERSHIP, string='Ownership', readonly=True)
    worked_hours = fields.Float(string='Worked hours', readonly=True)
    idle_hours = fields.Float(string='Idle hours', readonly=True)
    idle_cause = fields.Selection(IDLE_CAUSES, string='Why idle', readonly=True)
    no_work_hours = fields.Float(string='Idle, no work', readonly=True, help='Stays with the plant department (decision 7).')
    breakdown_hours = fields.Float(string='Idle, breakdown', readonly=True, help='Stays with the plant department.')
    standby_hours = fields.Float(string='Standby hours', readonly=True,
                                 help='Idle for weather, waiting or the client: charged at the standby rate to machines charged by the hour.')
    client_hours = fields.Float(string='Standby caused by the client', readonly=True,
                                help='Recovered from the client through the claims register.')
    recorded_hours = fields.Float(string='Hours recorded', readonly=True, help='Worked plus idle hours on the approved site diary.')
    utilisation = fields.Float(string='Utilisation (%)', readonly=True, digits=(16, 1),
                               help='Worked hours over the hours recorded on approved site diaries. Totals divide the summed hours.')

    @property
    def _table_sql(self):
        return SQL("""(
            SELECT line.id, diary.date, diary.company_id, diary.project_id, line.diary_id, line.equipment_id,
                   COALESCE(kind.jakh_parent_id, kind.id) AS category_id, machine.category_id AS type_id,
                   COALESCE(kind.jakh_tracking_class, parent.jakh_tracking_class) AS tracking_class, resource.ownership,
                   COALESCE(line.hours, 0) AS worked_hours, COALESCE(line.idle_hours, 0) AS idle_hours, line.idle_cause,
                   CASE WHEN line.idle_cause = 'no_work' THEN COALESCE(line.idle_hours, 0) ELSE 0 END AS no_work_hours,
                   CASE WHEN line.idle_cause = 'breakdown' THEN COALESCE(line.idle_hours, 0) ELSE 0 END AS breakdown_hours,
                   COALESCE(line.standby_hours, 0) AS standby_hours,
                   CASE WHEN line.idle_cause = 'client' THEN COALESCE(line.idle_hours, 0) ELSE 0 END AS client_hours,
                   COALESCE(line.hours, 0) + COALESCE(line.idle_hours, 0) AS recorded_hours,
                   CASE WHEN COALESCE(line.hours, 0) + COALESCE(line.idle_hours, 0) > 0
                        THEN 100.0 * COALESCE(line.hours, 0) / (COALESCE(line.hours, 0) + COALESCE(line.idle_hours, 0)) END AS utilisation
              FROM jakh_site_diary_equipment line
              JOIN jakh_site_diary diary ON diary.id = line.diary_id
              JOIN maintenance_equipment machine ON machine.id = line.equipment_id
              LEFT JOIN maintenance_equipment_category kind ON kind.id = machine.category_id
              LEFT JOIN maintenance_equipment_category parent ON parent.id = kind.jakh_parent_id
              LEFT JOIN jakh_site_resource resource ON resource.equipment_id = machine.id
             WHERE diary.state = 'approved'
        )""", to_flush=flush_fields(self))

    def _read_group_select(self, table, aggregate_spec):
        # Utilisation of a group is its worked hours over its recorded hours, not an average of the rows.
        if aggregate_spec in ('utilisation:sum', 'utilisation:avg'):
            return SQL('CASE WHEN SUM(%s) > 0 THEN 100.0 * SUM(%s) / SUM(%s) END', table.recorded_hours, table.worked_hours,
                       table.recorded_hours)
        return super()._read_group_select(table, aggregate_spec)

    @api.model
    def _jakh_utilisation(self, domain):
        """Utilisation (%) of the rows the user may read in ``domain``, or None when they record no hours."""
        [(worked, recorded)] = self._read_group(domain, aggregates=['worked_hours:sum', 'recorded_hours:sum'])
        return 100.0 * worked / recorded if recorded else None


class PlantRecovery(models.Model):
    _name = 'jakh.plant.recovery'
    _description = 'Plant recovery vs ownership cost'
    _auto = False
    _order = 'date desc, equipment_id'
    _rec_name = 'equipment_id'
    _depends = {
        'jakh.resource.charge': ['equipment_id', 'company_id', 'amount', 'posting_date', 'period_end', 'state'],
        'jakh.fixed.asset': ['equipment_id', 'company_id'],
        'jakh.fixed.asset.line': ['asset_id', 'date', 'amount', 'move_id'],
        'jakh.maintenance.part': ['equipment_id'],
        'jakh.plant.fuel.issue': ['equipment_id'],
        'stock.move': ['state', 'date', 'value', 'company_id', 'location_dest_id', 'jakh_maintenance_part_id', 'jakh_fuel_issue_id'],
        'maintenance.equipment': ['category_id'],
        'maintenance.equipment.category': ['jakh_parent_id'],
        'jakh.site.resource': ['equipment_id', 'ownership'],
        'res.company': ['tz'],
    }

    date = fields.Date(string='Month', readonly=True)
    company_id = fields.Many2one('res.company', string='Company', readonly=True)
    currency_id = fields.Many2one(related='company_id.currency_id')
    equipment_id = fields.Many2one('maintenance.equipment', string='Machine', readonly=True)
    category_id = fields.Many2one('maintenance.equipment.category', string='Category', readonly=True)
    type_id = fields.Many2one('maintenance.equipment.category', string='Type', readonly=True)
    ownership = fields.Selection(OWNERSHIP, string='Ownership', readonly=True)
    recovered_amount = fields.Monetary(string='Recovered by internal hire', readonly=True, groups=FINANCIAL,
                                       help='Internal hire charged to projects and accepted by Finance, in the month it posted.')
    depreciation_amount = fields.Monetary(string='Depreciation', readonly=True, groups=FINANCIAL,
                                          help='Posted depreciation of the machine\'s fixed asset.')
    repairs_amount = fields.Monetary(string='Repair parts', readonly=True, groups=FINANCIAL,
                                     help='Stock value of the parts issued to its maintenance requests, less returns.')
    fuel_amount = fields.Monetary(string='Fuel inside the rate', readonly=True, groups=FINANCIAL,
                                  help='Stock value of the fuel issued to it for the plant cost centre.')
    ownership_cost = fields.Monetary(string='Ownership cost', readonly=True, groups=FINANCIAL,
                                     help='Depreciation, repair parts and fuel inside the rate. Lease and hire payments are not '
                                          'included: their orders name no machine.')
    cost_complete = fields.Boolean(string='Ownership cost complete', readonly=True,
                                   help='Owned plant. Leased and hired-in plant are billed on purchase orders that name no machine, so '
                                        'their lease or hire payments are not in the ownership cost.')
    net_recovery = fields.Monetary(string='Over (under) recovery', readonly=True, groups=FINANCIAL,
                                   help='Owned plant: recovered less ownership cost; above zero, the rates recover more than the machine '
                                        'costs. Empty for leased and hired-in plant, whose lease or hire payments are not in its '
                                        'ownership cost.')

    @property
    def _table_sql(self):
        return SQL("""(
            WITH recovered AS (
                SELECT charge.equipment_id, charge.company_id,
                       date_trunc('month', COALESCE(charge.posting_date, charge.period_end))::date AS month, SUM(charge.amount) AS amount
                  FROM jakh_resource_charge charge
                 WHERE charge.equipment_id IS NOT NULL AND charge.state = 'accepted'
                 GROUP BY 1, 2, 3
            ), depreciation AS (
                SELECT asset.equipment_id, asset.company_id, date_trunc('month', line.date)::date AS month, SUM(line.amount) AS amount
                  FROM jakh_fixed_asset_line line
                  JOIN jakh_fixed_asset asset ON asset.id = line.asset_id
                  JOIN account_move entry ON entry.id = line.move_id
                 WHERE asset.equipment_id IS NOT NULL AND entry.state = 'posted'
                 GROUP BY 1, 2, 3
            ), repairs AS (
                SELECT part.equipment_id, move.company_id,
                       date_trunc('month', move.date AT TIME ZONE 'UTC' AT TIME ZONE %(zone)s)::date AS month,
                       SUM(CASE WHEN destination.usage = 'inventory' THEN ABS(COALESCE(move.value, 0))
                                ELSE -ABS(COALESCE(move.value, 0)) END) AS amount
                  FROM stock_move move
                  JOIN res_company company ON company.id = move.company_id
                  JOIN jakh_maintenance_part part ON part.id = move.jakh_maintenance_part_id
                  JOIN stock_location destination ON destination.id = move.location_dest_id
                 WHERE move.state = 'done' AND part.equipment_id IS NOT NULL
                 GROUP BY 1, 2, 3
            ), fuel AS (
                SELECT issue.equipment_id, move.company_id,
                       date_trunc('month', move.date AT TIME ZONE 'UTC' AT TIME ZONE %(zone)s)::date AS month,
                       SUM(ABS(COALESCE(move.value, 0))) AS amount
                  FROM stock_move move
                  JOIN res_company company ON company.id = move.company_id
                  JOIN jakh_plant_fuel_issue issue ON issue.id = move.jakh_fuel_issue_id
                 WHERE move.state = 'done'
                 GROUP BY 1, 2, 3
            ), months AS (
                SELECT equipment_id, company_id, month FROM recovered
                 UNION SELECT equipment_id, company_id, month FROM depreciation
                 UNION SELECT equipment_id, company_id, month FROM repairs
                 UNION SELECT equipment_id, company_id, month FROM fuel
            )
            SELECT months.equipment_id::bigint * 100000 + (EXTRACT(YEAR FROM months.month)::int %% 1000) * 12
                       + EXTRACT(MONTH FROM months.month)::int AS id,
                   months.month AS date, months.company_id, months.equipment_id,
                   COALESCE(kind.jakh_parent_id, kind.id) AS category_id, machine.category_id AS type_id, resource.ownership,
                   COALESCE(recovered.amount, 0) AS recovered_amount, COALESCE(depreciation.amount, 0) AS depreciation_amount,
                   COALESCE(repairs.amount, 0) AS repairs_amount, COALESCE(fuel.amount, 0) AS fuel_amount,
                   COALESCE(depreciation.amount, 0) + COALESCE(repairs.amount, 0) + COALESCE(fuel.amount, 0) AS ownership_cost,
                   COALESCE(resource.ownership, 'owned') = 'owned' AS cost_complete,
                   CASE WHEN COALESCE(resource.ownership, 'owned') = 'owned'
                        THEN COALESCE(recovered.amount, 0) - COALESCE(depreciation.amount, 0) - COALESCE(repairs.amount, 0)
                             - COALESCE(fuel.amount, 0) END AS net_recovery
              FROM months
              JOIN maintenance_equipment machine ON machine.id = months.equipment_id
              LEFT JOIN maintenance_equipment_category kind ON kind.id = machine.category_id
              LEFT JOIN jakh_site_resource resource ON resource.equipment_id = machine.id
              LEFT JOIN recovered ON recovered.equipment_id = months.equipment_id AND recovered.company_id = months.company_id
                                 AND recovered.month = months.month
              LEFT JOIN depreciation ON depreciation.equipment_id = months.equipment_id AND depreciation.company_id = months.company_id
                                    AND depreciation.month = months.month
              LEFT JOIN repairs ON repairs.equipment_id = months.equipment_id AND repairs.company_id = months.company_id
                               AND repairs.month = months.month
              LEFT JOIN fuel ON fuel.equipment_id = months.equipment_id AND fuel.company_id = months.company_id AND fuel.month = months.month
        )""", zone=LOCAL_ZONE, to_flush=flush_fields(self))


class PlantCustody(models.Model):
    _name = 'jakh.plant.custody'
    _description = 'Tool and returnable custody'
    _auto = False
    _order = 'overdue desc, project_id, product_id'
    _rec_name = 'product_id'
    _depends = {
        'stock.quant': ['quantity', 'product_id', 'company_id', 'jakh_returnable_project_id'],
        'jakh.equipment.transfer': ['state', 'from_project_id', 'to_project_id', 'company_id', 'received_at'],
        'jakh.equipment.transfer.line': ['transfer_id', 'product_id', 'quantity', 'return_due'],
        'jakh.returnable.writeoff': ['project_id', 'product_id', 'quantity', 'kind', 'state'],
        'product.product': ['product_tmpl_id'],
        'product.template': ['categ_id', 'uom_id'],
        'product.category': ['jakh_tracking_class', 'parent_path'],
    }

    company_id = fields.Many2one('res.company', string='Company', readonly=True)
    project_id = fields.Many2one('project.project', string='Project', readonly=True)
    product_id = fields.Many2one('product.product', string='Item', readonly=True)
    uom_id = fields.Many2one('uom.uom', string='Unit', readonly=True)
    tracking_class = fields.Selection(TRACKING_CLASSES, string='Site tracking', readonly=True)
    on_site = fields.Float(string='On site', readonly=True, digits='Product Unit', help='In the project\'s returnable location now.')
    received = fields.Float(string='Received', readonly=True, digits='Product Unit', help='Brought to the project on transfers.')
    returned = fields.Float(string='Returned', readonly=True, digits='Product Unit', help='Sent from the project on transfers.')
    lost = fields.Float(string='Lost', readonly=True, digits='Product Unit', help='Written off as lost, approved by Finance.')
    damaged = fields.Float(string='Damaged', readonly=True, digits='Product Unit',
                           help='Damaged beyond fair wear, approved by Finance. Damaged items stay on site until they are returned.')
    due_back = fields.Date(string='Due back by', readonly=True,
                           help='The earliest "Due back by" of the loans still on site: the latest transfers that brought the item, '
                                'as many as make up the quantity on site. Transfers without one set no day.')
    overdue = fields.Boolean(string='Overdue', readonly=True, help='Still on site after the day it was due back.')

    @property
    def _table_sql(self):
        today = fields.Date.context_today(self)
        return SQL("""(
            WITH site AS (
                SELECT quant.jakh_returnable_project_id AS project_id, quant.product_id, quant.company_id, SUM(quant.quantity) AS quantity
                  FROM stock_quant quant
                 WHERE quant.jakh_returnable_project_id IS NOT NULL
                 GROUP BY 1, 2, 3
            ), receipts AS (
                -- Each item line received by the project, with the quantity received after it (newer).
                SELECT transfer.to_project_id AS project_id, line.product_id, transfer.company_id, line.quantity, line.return_due,
                       SUM(line.quantity) OVER (PARTITION BY transfer.to_project_id, line.product_id, transfer.company_id
                                                ORDER BY transfer.received_at DESC, line.id DESC) - line.quantity AS newer
                  FROM jakh_equipment_transfer_line line
                  JOIN jakh_equipment_transfer transfer ON transfer.id = line.transfer_id
                 WHERE line.product_id IS NOT NULL AND transfer.state = 'received' AND transfer.to_project_id IS NOT NULL
            ), received AS (
                SELECT project_id, product_id, company_id, SUM(quantity) AS quantity FROM receipts GROUP BY 1, 2, 3
            ), due AS (
                -- The loans still on site are the latest receipts that make up the quantity there now (returns are not
                -- matched to receipts); the earliest of their "Due back by" days is when items are due back.
                SELECT receipt.project_id, receipt.product_id, receipt.company_id, MIN(receipt.return_due) AS due_back
                  FROM receipts receipt
                  JOIN site ON site.project_id = receipt.project_id AND site.product_id = receipt.product_id
                           AND site.company_id = receipt.company_id
                 WHERE receipt.return_due IS NOT NULL AND receipt.newer < site.quantity
                 GROUP BY 1, 2, 3
            ), returned AS (
                SELECT transfer.from_project_id AS project_id, line.product_id, transfer.company_id, SUM(line.quantity) AS quantity
                  FROM jakh_equipment_transfer_line line
                  JOIN jakh_equipment_transfer transfer ON transfer.id = line.transfer_id
                 WHERE line.product_id IS NOT NULL AND transfer.state IN ('in_transit', 'received') AND transfer.from_project_id IS NOT NULL
                 GROUP BY 1, 2, 3
            ), written AS (
                SELECT writeoff.project_id, writeoff.product_id, project.company_id,
                       SUM(writeoff.quantity) FILTER (WHERE writeoff.kind = 'lost') AS lost,
                       SUM(writeoff.quantity) FILTER (WHERE writeoff.kind = 'damaged') AS damaged
                  FROM jakh_returnable_writeoff writeoff
                  JOIN project_project project ON project.id = writeoff.project_id
                 WHERE writeoff.state = 'done'
                 GROUP BY 1, 2, 3
            ), items AS (
                SELECT project_id, product_id, company_id FROM site
                 UNION SELECT project_id, product_id, company_id FROM received
                 UNION SELECT project_id, product_id, company_id FROM returned
                 UNION SELECT project_id, product_id, company_id FROM written
            )
            SELECT items.project_id::bigint * 100000000 + items.product_id AS id, items.company_id, items.project_id, items.product_id,
                   template.uom_id,
                   (SELECT ancestor.jakh_tracking_class FROM product_category ancestor
                     WHERE category.parent_path LIKE ancestor.parent_path || '%%' AND ancestor.jakh_tracking_class IS NOT NULL
                     ORDER BY LENGTH(ancestor.parent_path) DESC LIMIT 1) AS tracking_class,
                   COALESCE(site.quantity, 0) AS on_site, COALESCE(received.quantity, 0) AS received,
                   COALESCE(returned.quantity, 0) AS returned, COALESCE(written.lost, 0) AS lost, COALESCE(written.damaged, 0) AS damaged,
                   due.due_back,
                   COALESCE(site.quantity, 0) > 0 AND due.due_back IS NOT NULL AND due.due_back < %(today)s AS overdue
              FROM items
              JOIN product_product product ON product.id = items.product_id
              JOIN product_template template ON template.id = product.product_tmpl_id
              LEFT JOIN product_category category ON category.id = template.categ_id
              LEFT JOIN site ON site.project_id = items.project_id AND site.product_id = items.product_id
                            AND site.company_id = items.company_id
              LEFT JOIN received ON received.project_id = items.project_id AND received.product_id = items.product_id
                                AND received.company_id = items.company_id
              LEFT JOIN due ON due.project_id = items.project_id AND due.product_id = items.product_id AND due.company_id = items.company_id
              LEFT JOIN returned ON returned.project_id = items.project_id AND returned.product_id = items.product_id
                                AND returned.company_id = items.company_id
              LEFT JOIN written ON written.project_id = items.project_id AND written.product_id = items.product_id
                               AND written.company_id = items.company_id
        )""", today=today, to_flush=flush_fields(self))


class PlantRechargeLog(models.Model):
    _name = 'jakh.plant.recharge.log'
    _description = 'Internal recharge and transfer log'
    _auto = False
    _order = 'date desc, id desc'
    _rec_name = 'kind'
    _depends = {
        'jakh.resource.charge': ['company_id', 'project_id', 'wbs_id', 'equipment_id', 'product_id', 'period_end', 'basis', 'quantity',
                                 'standby_quantity', 'amount', 'state'],
        'jakh.equipment.transfer': ['state', 'company_id', 'from_project_id', 'to_project_id', 'to_wbs_id', 'dispatched_at', 'received_at',
                                    'transport_project_id', 'transport_purchase_line_id'],
        'jakh.equipment.transfer.line': ['transfer_id', 'equipment_id', 'product_id', 'quantity'],
        'purchase.order.line': ['price_subtotal'],
        'res.company': ['tz'],
    }

    kind = fields.Selection(LOG_KINDS, string='What', readonly=True)
    date = fields.Date(readonly=True)
    company_id = fields.Many2one('res.company', string='Company', readonly=True)
    currency_id = fields.Many2one(related='company_id.currency_id')
    project_id = fields.Many2one('project.project', string='Project', readonly=True)
    other_project_id = fields.Many2one('project.project', string='From or to project', readonly=True,
                                       help='Where a transfer came from or went to. Empty: the plant yard.')
    wbs_id = fields.Many2one('jakh.wbs', string='WBS line', readonly=True)
    equipment_id = fields.Many2one('maintenance.equipment', string='Machine', readonly=True)
    product_id = fields.Many2one('product.product', string='Item', readonly=True)
    quantity = fields.Float(string='Quantity', readonly=True, digits=(16, 4), aggregator=False,
                            help='Charges: the quantity of their rate basis (standby included). Transfers: the units or items moved.')
    basis = fields.Selection(CHARGE_BASES, string='Rate basis', readonly=True)
    amount = fields.Monetary(string='Amount', readonly=True, groups=FINANCIAL,
                             help='Charges: what the project was charged. Haulage: the haulier\'s order line it pays for.')
    charge_state = fields.Selection([('prepared', 'Waiting for Finance'), ('accepted', 'Accepted')], string='Charge status', readonly=True,
                                    help='Accepted charges are the internal hire cost in the project-control ledger and the CVR; those '
                                         'waiting for Finance are not yet.')
    charge_id = fields.Many2one('jakh.resource.charge', string='Internal hire charge', readonly=True)
    transfer_id = fields.Many2one('jakh.equipment.transfer', string='Transfer', readonly=True)

    @property
    def _table_sql(self):
        return SQL("""(
            SELECT charge.id::bigint * 10 + 1 AS id, 'charge' AS kind, charge.period_end AS date, charge.company_id, charge.project_id,
                   NULL::integer AS other_project_id, charge.wbs_id, charge.equipment_id, charge.product_id,
                   COALESCE(charge.quantity, 0) + COALESCE(charge.standby_quantity, 0) AS quantity, charge.basis,
                   charge.amount, charge.state AS charge_state, charge.id AS charge_id, NULL::integer AS transfer_id
              FROM jakh_resource_charge charge
             WHERE charge.state != 'rejected'
            UNION ALL
            SELECT line.id::bigint * 10 + 2, 'transfer_out', (transfer.dispatched_at AT TIME ZONE 'UTC' AT TIME ZONE %(zone)s)::date,
                   transfer.company_id, transfer.from_project_id, transfer.to_project_id, NULL::integer, line.equipment_id, line.product_id,
                   CASE WHEN line.equipment_id IS NOT NULL THEN 1 ELSE line.quantity END, NULL, NULL::numeric, NULL, NULL::integer,
                   transfer.id
              FROM jakh_equipment_transfer_line line
              JOIN jakh_equipment_transfer transfer ON transfer.id = line.transfer_id
              JOIN res_company company ON company.id = transfer.company_id
             WHERE transfer.state IN ('in_transit', 'received') AND transfer.from_project_id IS NOT NULL
            UNION ALL
            SELECT line.id::bigint * 10 + 3, 'transfer_in', (transfer.received_at AT TIME ZONE 'UTC' AT TIME ZONE %(zone)s)::date,
                   transfer.company_id, transfer.to_project_id, transfer.from_project_id, transfer.to_wbs_id, line.equipment_id,
                   line.product_id, CASE WHEN line.equipment_id IS NOT NULL THEN 1 ELSE line.quantity END, NULL, NULL::numeric, NULL,
                   NULL::integer, transfer.id
              FROM jakh_equipment_transfer_line line
              JOIN jakh_equipment_transfer transfer ON transfer.id = line.transfer_id
              JOIN res_company company ON company.id = transfer.company_id
             WHERE transfer.state = 'received' AND transfer.to_project_id IS NOT NULL
            UNION ALL
            SELECT transfer.id::bigint * 10 + 4, 'transport', (transfer.dispatched_at AT TIME ZONE 'UTC' AT TIME ZONE %(zone)s)::date,
                   transfer.company_id, transfer.transport_project_id,
                   CASE WHEN transfer.transport_project_id = transfer.to_project_id THEN transfer.from_project_id
                        ELSE transfer.to_project_id END,
                   NULL::integer, NULL::integer, NULL::integer, NULL::numeric, NULL, haulage.price_subtotal, NULL, NULL::integer, transfer.id
              FROM jakh_equipment_transfer transfer
              JOIN res_company company ON company.id = transfer.company_id
              JOIN purchase_order_line haulage ON haulage.id = transfer.transport_purchase_line_id
             WHERE transfer.state IN ('in_transit', 'received') AND transfer.transport_project_id IS NOT NULL
        )""", zone=LOCAL_ZONE, to_flush=flush_fields(self))
